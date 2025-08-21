import os
import subprocess
import zipfile
import boto3
import shutil
import json

# ----------------------------
# Config
# ----------------------------
LAYER_NAME = "lambda_common_layer"
PYTHON_VERSION = "python3.11"
REGION = "us-east-1"
ACCOUNT_IDS = ["111111111111", "222222222222"]  # Target accounts to share

# ----------------------------
# AWS Clients
# ----------------------------
lambda_client = boto3.client("lambda", region_name=REGION)

# ----------------------------
# Helper Functions
# ----------------------------

def build_layer(layer_name: str, package: str = "requests") -> str:
    """
    Build a Lambda layer zip containing the specified package.
    Returns the path to the zip file.
    """
    build_dir = "python"
    zip_file = f"{layer_name}.zip"

    # Cleanup previous builds
    if os.path.exists(build_dir):
        shutil.rmtree(build_dir)
    if os.path.exists(zip_file):
        os.remove(zip_file)

    os.makedirs(build_dir, exist_ok=True)

    # Install package
    print(f"📦 Installing {package} into {build_dir} ...")
    subprocess.run(["pip", "install", package, "-t", build_dir], check=True)

    # Zip the layer
    print(f"📦 Creating zip package {zip_file} ...")
    with zipfile.ZipFile(zip_file, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(build_dir):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, ".")
                z.write(file_path, arcname)

    print(f"✅ Built layer package: {zip_file}")
    return zip_file


def publish_layer(layer_name: str, zip_file: str, runtime="python3.11") -> str:
    """
    Publish Lambda layer and return the LayerVersionArn.
    """
    with open(zip_file, "rb") as f:
        zip_bytes = f.read()

    response = lambda_client.publish_layer_version(
        LayerName=layer_name,
        Description=f"{layer_name} layer with requests",
        Content={"ZipFile": zip_bytes},
        CompatibleRuntimes=[runtime],
    )

    layer_arn = response["LayerVersionArn"]
    version_number = response["Version"]
    print(f"✅ Published layer: {layer_arn} (version {version_number})")
    return layer_arn, version_number


def share_layer_with_accounts(layer_name: str, version_number: int, account_ids: list[str]):
    """
    Share Lambda layer with specific AWS accounts.
    """
    for account_id in account_ids:
        statement_id = f"GrantAccess-{account_id}"
        try:
            lambda_client.add_layer_version_permission(
                LayerName=layer_name,
                VersionNumber=version_number,
                StatementId=statement_id,
                Action="lambda:GetLayerVersion",
                Principal=account_id,
            )
            print(f"✅ Shared layer version {version_number} with account {account_id}")
        except lambda_client.exceptions.ResourceConflictException:
            print(f"⚠️ Permission already exists for account {account_id}, skipping.")


# ----------------------------
# Main Workflow
# ----------------------------
if __name__ == "__main__":
    # 1. Build layer zip with requests
    zip_file = build_layer(LAYER_NAME, "requests")

    # # 2. Publish the Lambda layer
    # layer_arn, version_number = publish_layer(LAYER_NAME, zip_file, PYTHON_VERSION)

    # # 3. Share the layer with specific accounts
    # share_layer_with_accounts(LAYER_NAME, version_number, ACCOUNT_IDS)
