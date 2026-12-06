# Verifying the Target Environment Before Allowing Changes

A single IaC command can create, update, replace, or delete many resources in one run. If a pipeline uses the wrong cloud account, subscription, project, region, workspace, or state backend, a valid configuration can still impact an unintended environment. For example, a pull request meant only to update staging might run on a runner that received production credentials; `terraform apply` could then modify production resources.

Therefore, before allowing infrastructure changes, teams must explicitly verify the **target environment**, **execution identity**, **state scope**, and **granted permissions**. Verification should be automated as a preflight gate in the CI/CD pipeline and must fail immediately upon any mismatch.

## 1. What Makes Up a Target Environment?

"Target environment" is not merely a label like `dev`, `staging`, or `prod`. An IaC execution typically depends on multiple details simultaneously:

| Component | Must verify | Example |
|---|---|---|
| Platform and tenant | Approved organization or tenant | AWS account, Azure tenant |
| Account, subscription, or project | Correct resource ownership boundary | AWS account ID, Azure subscription ID, GCP project ID |
| Region or zone | Correct deployment area | `ap-southeast-1` |
| Execution identity | Correct user, role, or service account | IAM role dedicated to the staging pipeline |
| Workspace or stack | Correct managed resource set | Terraform workspace `staging`, Pulumi stack `orders/staging` |
| Backend and state | Correct environment state location | Dedicated bucket and object key for staging |
| Input variable set | Correct variable files, secrets, and environment config | `staging.tfvars` |
| Execution permissions | Correct permissions and approval level for the action | Role permitted only to modify staging resources |

These values must be consistent with one another. For instance, a workspace named `staging` paired with AWS credentials belonging to the production account remains a dangerous setup. Likewise, the right account paired with a backend state pointing to another environment's state can cause the tool to plan against the wrong scope.

## 2. Verifying Identity and Cloud Scope

Before running plan or apply, the pipeline must confirm the identity actually in use by the CLI or provider. Never rely solely on profile names, variable names, or environment labels supplied by the caller.

### 2.1. AWS

In AWS, `sts get-caller-identity` returns the account ID and ARN of the current identity. The pipeline can compare the account ID and role against expected values:

```bash
aws sts get-caller-identity
```

The output may look like:

```json
{
  "UserId": "AROAEXAMPLE:ci-session",
  "Account": "123456789012",
  "Arn": "arn:aws:sts::123456789012:assumed-role/iac-deployer-staging/ci-session"
}
```

The account ID shows which account the command runs in; the ARN shows which identity or role is assumed. Teams should compare both to prevent scenarios where a pipeline hits the right account while assuming a broader role than intended.

### 2.2. Azure and Google Cloud

With the Azure CLI, inspect the currently selected subscription and tenant:

```bash
az account show --query "{subscription:id, tenant:tenantId, name:name}" -o json
```

With the Google Cloud CLI, inspect the active project and account:

```bash
gcloud config get-value project
gcloud auth list --filter=status:ACTIVE
```

These commands are only observational steps. The pipeline must still compare results against expected IDs stored in protected environment settings. Display names of subscriptions or projects can collide; prefer stable IDs over checking names alone.

## 3. Verifying Region, Workspace, Stack, and Backend

Even with the right identity, the pipeline must verify where the tool will manage resources and where state is stored.

### 3.1. Region or Location

Region can be configured in providers, input variables, environment variables, or pipeline parameters. If configuration sources conflict, the tool may deploy to an unexpected region.

Choose one authoritative configuration source per environment, pass that value explicitly to the provider, and verify it before planning. Example with Terraform:

```hcl
variable "aws_region" {
  type = string
}

provider "aws" {
  region = var.aws_region
}
```

The staging pipeline passes `aws_region=ap-southeast-1`; the production pipeline uses the value approved for production. Do not let the region rely implicitly on personal settings on the runner machine.

### 3.2. Terraform Workspaces

Terraform workspaces allow one configuration to manage multiple isolated states. View the current workspace with:

```bash
terraform workspace show
```

Before running plan, the pipeline must compare the workspace name against the selected environment. On mismatch, the pipeline must halt and require configuration fixes.

However, workspaces are merely a state-splitting mechanism inside one backend. Workspaces do not establish strong security boundaries between environments by themselves. For production, consider dedicated backends, permissions, and pipelines to reduce the chance of staging actions affecting production.

### 3.3. Pulumi Stacks and CloudFormation Stacks

Pulumi can identify the selected stack using:

```bash
pulumi stack
```

Stack names should clearly include project and environment, such as `orders/staging` or `orders/production`. Pipelines must verify the active stack before running `pulumi preview` or `pulumi up`.

For CloudFormation, verify the AWS account, region, and stack name before creating or updating. Stacks sharing the same name in two regions or two accounts are still two separate resource scopes. Explicitly pass region and stack name in the pipeline, then confirm the existing stack belongs to the intended account and region.

### 3.4. Backend and State

The state backend must be verified independently of providers. In Terraform, the backend may reside in a different bucket or state service, even in a separate tooling account. Thus, confirming the AWS account used for resource provisioning does not prove the backend points to the right state.

Teams should control:

- Backend name and state storage location.
- Bucket/container, key, or prefix per environment.
- Workspace mapping and locking mechanism.
- Account or role permitted to read and write state.
- Encryption, backups, version history, and recovery permissions.

Never embed credentials or backend secrets directly into source code. Use secure runner credential provisioning or a secret manager. Never print state to public logs; state can contain sensitive resource attributes.

## 4. Preflight Example for Terraform on AWS

The following example checks account, role, region, and workspace before generating a plan. Expected values are passed from protected pipeline configuration. The script stops if any condition fails.

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${EXPECTED_AWS_ACCOUNT_ID:?EXPECTED_AWS_ACCOUNT_ID is required}"
: "${EXPECTED_IAC_ROLE_NAME:?EXPECTED_IAC_ROLE_NAME is required}"
: "${EXPECTED_AWS_REGION:?EXPECTED_AWS_REGION is required}"
: "${EXPECTED_TF_WORKSPACE:?EXPECTED_TF_WORKSPACE is required}"
: "${TF_VAR_FILE:?TF_VAR_FILE is required}"
: "${AWS_REGION:?AWS_REGION is required}"

ACTUAL_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
ACTUAL_ARN="$(aws sts get-caller-identity --query Arn --output text)"

if [[ "$ACTUAL_ACCOUNT_ID" != "$EXPECTED_AWS_ACCOUNT_ID" ]]; then
  echo "Preflight failed: unexpected AWS account." >&2
  exit 1
fi

case "$ACTUAL_ARN" in
  "arn:aws:sts::${EXPECTED_AWS_ACCOUNT_ID}:assumed-role/${EXPECTED_IAC_ROLE_NAME}/"*)
    ;;
  *)
    echo "Preflight failed: unexpected IAM role." >&2
    exit 1
    ;;
esac

if [[ "$AWS_REGION" != "$EXPECTED_AWS_REGION" ]]; then
  echo "Preflight failed: unexpected AWS region." >&2
  exit 1
fi

terraform init -input=false

ACTUAL_WORKSPACE="$(terraform workspace show)"
if [[ "$ACTUAL_WORKSPACE" != "$EXPECTED_TF_WORKSPACE" ]]; then
  echo "Preflight failed: unexpected Terraform workspace." >&2
  exit 1
fi

terraform validate
terraform plan \
  -input=false \
  -var-file="$TF_VAR_FILE" \
  -var="aws_region=$EXPECTED_AWS_REGION" \
  -out=tfplan
```

This example assumes the runner already received AWS credentials and expected environment variables from protected configuration, and that the AWS CLI and Terraform provider use the same credential chain. If providers use `assume_role`, separate profiles, or provider aliases targeting other accounts, verify the effective identity of each target provider. `AWS_REGION` must be set explicitly before running the script. In a complete pipeline, the team must also verify the backend bucket/key or workspace mapping per environment before permitting state operations; the backend may use a different identity from the provider.

The script only creates a plan. Afterward, the pipeline can store the plan in an access-restricted location, present the results to reviewers, and require approval per environment policy. Only protected deployment stages should be allowed to apply the exact approved plan. If configuration or inputs change after plan generation, generate and review a new plan.

## 5. Embedding Preflight into CI/CD Pipelines

Preflight checks should run at the start of deployment jobs, before steps that can alter infrastructure. A pipeline can follow this sequence:

```mermaid
flowchart TD
    A["Pull request or deployment request"] --> B["Select environment from protected config"]
    B --> C["Provision credentials per environment"]
    C --> D["Verify account, tenant, or project"]
    D --> E["Verify region and execution identity"]
    E --> F["Verify workspace, stack, and backend state"]
    F --> G["Validate and generate plan / preview"]
    G --> H["Review impact and approve"]
    H --> I["Apply changes"]
    I --> J["Post-deployment checks"]
```

Checks must be able to fail the pipeline. If a script merely prints a warning and proceeds, it provides no real protective gate.

Deployment principles:

- Derive the environment from branch, tag, release, or pipeline-restricted choices; never allow arbitrary user inputs to select a production role.
- Use short-lived credentials and environment-specific roles when supported by the platform.
- Configure expected account ID, tenant ID, project ID, region, workspace, and backend as protected variables or reviewed configurations.
- Include preflight checks on every deployment path, including manual triggers via workflow dispatch.
- Block apply whenever account, role, workspace, or state fails to match.
- Require extra approval for production and for actions that replace or delete resources.
- Retain check results alongside the commit, plan, approver, and deployment run for traceability.

## 6. Least-Privilege Permissions by Environment

Environment verification catches misconfigurations, whereas permissions limit blast radius if a check is missing or misconfigured.

Grant least privilege by purpose:

| Environment | Pipeline identity | Suggested permission scope |
|---|---|---|
| Development | Dev role | Create and update resources in dev account/project |
| Staging | Staging role | Modify staging resources, no production access |
| Production | Production deploy role | Issued only to protected workflows and after approval |

Do not reuse one access key or organization-wide admin role across all environments. Whenever possible, use federation or OIDC so runners receive short-lived credentials; restrict trust policies by repository, branch, workflow, or approved environment.

For production, read permissions for planning can be separated from write permissions for applying. Design this separation based on provider and tool capabilities, as planning sometimes requires extra read permissions or auxiliary operations. Regardless of the model chosen, production write permissions should be restricted to reviewed and approved jobs.

## 7. Handling Verification Failures

A failed preflight check signals the pipeline must stop before modifying infrastructure. Operators need to read the cause and determine which configuration layer mismatched.

| Scenario | Possible cause | Remediation |
|---|---|---|
| Wrong account or project | Runner received wrong credentials or environment config | Check identity, role assumption, and protected variables |
| Wrong region | Input variable, provider, or CLI config inconsistent | Establish an authoritative region source and pass it explicitly |
| Wrong workspace/stack | Job selected wrong state or stack | Stop job, verify scope, and re-select via controlled workflow |
| Wrong backend or state key | Backend config or environment mapping misconfigured | Inspect bucket/key/prefix, permissions, and state history |
| Incorrect role | Trust policy or assume-role config wrong | Fix credential provisioning and verify permissions |
| Missing input variables | Variable file or secret not attached to environment | Supply via secret manager or protected pipeline config |
| Plan shows unexpected changes | Drift, dependency, or wrong inputs | Do not apply; investigate plan and live state |

Never fix failures by skipping the check or altering expected values just to make the pipeline pass. Any adjustments to target environment parameters must be confirmed against approved deployment configurations.

## 8. Re-Verifying After Changes

Preflight confirms the deployment's starting point. After apply, teams still need to confirm resources were created or updated in the right environment.

Post-deployment checks can include:

- Querying the account, project, region, and identity used during the job.
- Confirming resources have the required IDs, names, tags, and attributes.
- Checking application status, network connectivity, permissions, and dependent services.
- Verifying state updated cleanly without locking or write errors.
- Saving the plan, apply outcome, commit, and approval details per retention policy.
- Setting up monitoring to detect out-of-band changes and configuration drift.

If post-deployment checks fail, evaluate the impact before retrying or rolling back. Infrastructure rollback does not always restore data; databases, object storage, and stateful resources require dedicated recovery procedures.

## 9. Mistakes to Avoid

- **Checking only the environment name:** a variable `ENV=staging` does not prove credentials, provider, and backend belong to staging.
- **Checking only the account ID:** within the same account, a wrong role or overly broad permissions can still be used.
- **Treating workspaces as security boundaries:** workspaces separate state, but do not replace dedicated accounts, roles, backends, and permissions.
- **Ignoring the backend:** the provider may point to the right environment while state belongs to another.
- **Relying on leftover runner settings:** leftover profiles, regions, or contexts from previous runs can shift deployment targets.
- **Auto-switching workspaces on mismatch:** selecting the wrong workspace can cause the pipeline to act on unintended state; stop and verify instead.
- **Allowing preflight bypasses:** skip flags or special execution paths can disable critical protections.
- **Sharing credentials across all environments:** a single misconfiguration can widen impact to production.
- **Re-applying stale plans after inputs change:** regenerate and re-review plans whenever configurations or environment state change.

## Conclusion

Verifying the target environment is an essential protective gate before IaC is permitted to modify infrastructure. Teams must verify the account or project, region, identity and role, workspace or stack, state backend, input variables, and execution permissions. Automated in CI/CD, preflight checks catch misconfigurations early, prevent deploying to the wrong environment, and establish traceable evidence. Combining these checks with least privilege, production approvals, plan reviews, and post-deployment verification keeps IaC workflows safe and predictable.
