# Using OIDC or Federated Identity Mechanisms for Short-Lived Credentials

Terraform in CI/CD needs to authenticate with cloud providers to read and manage resources, and may also need to authenticate with a backend to read, write, and lock state. Storing long-lived access keys or service principal secrets in repositories and CI variables introduces leakage risks, rotation overhead, and difficulty scoping credentials per workflow.

OpenID Connect (OIDC) and workload identity federation mechanisms let runners prove a workflow's identity to a cloud identity provider. A Cloud Security Token Service (STS) or equivalent system verifies the token and issues short-lived credentials for an authorized role or service account. The pipeline can then run `terraform init`, `plan`, and `apply` without storing a single long-lived cloud secret in the repository.

A secure configuration must precisely constrain issuer, audience, subject, repository, branch, or protected environment; scope roles by environment and task; and protect plan artifacts, state, and logs. OIDC does not grant administrative permissions on its own: the trust policy decides which workflow receives credentials, while IAM/RBAC policies decide what those credentials can do.

After this lesson, learners can:

- Explain the OIDC token exchange flow and the difference between ID tokens and cloud access credentials.
- Configure trust policies by issuer, audience, and subject claims.
- Use workload identity federation in GitHub Actions or equivalent CI platforms.
- Design separate roles for dev, staging, production, and individual tasks.
- Configure Terraform providers and backends to use short-lived credentials.
- Distinguish OIDC token request permissions from cloud resource access permissions.
- Protect plans, state, logs, and workflows from credential leakage.
- Test trust conditions, credential lifetimes, and out-of-scope permission denials.
- Troubleshoot token, audience, subject, role assumption, and backend authentication errors.

## 1. Why Use Short-Lived Credentials?

Long-lived credentials like access keys or client secrets can persist for months without rotation. Stored in a CI secret store, credentials may be accessible across multiple workflows; if one workflow is compromised, an attacker gains extended time to reuse those credentials outside the original job.

Short-lived credentials shrink the window during which exposed credentials can be used. With OIDC federation, the runner receives a token tied to the running workflow's identity. The cloud validates the token and issues credentials only for the configured duration.

Key benefits:

- **No long-lived cloud secrets stored:** workflows receive tokens from the CI identity provider.
- **Workflow-scoped binding:** trust policies can restrict repository, branch, environment, or workload.
- **Short lifetime:** credentials automatically expire after the session duration.
- **Task-based separation of permissions:** dev, staging, production, and backends can use distinct roles.
- **Better auditing:** cloud logs record role sessions, principals, and access timestamps.
- **Revocation via trust policy:** workflows can be blocked from new sessions by updating trust conditions or disabling the role.

OIDC does not eliminate all risks. If a trusted workflow can execute unsafe code, the token can still be abused during its validity window. Protect branches, pull request workflows, action dependencies, and runner permissions.

## 2. How Do OIDC and Workload Identity Federation Work?

OIDC is a token-based authentication protocol. In CI/CD, the runner platform's identity provider issues an ID token containing claims describing the workflow or workload. The cloud identity provider verifies the signature and claims, then allows exchanging the token for temporary credentials.

```mermaid
sequenceDiagram
    participant W as CI workflow
    participant I as CI OIDC issuer
    participant C as Cloud STS / federation
    participant R as Cloud role
    participant T as Terraform
    W->>I: Request OIDC ID token
    I-->>W: Token with issuer, audience, subject, and claims
    W->>C: Send token to exchange for credentials
    C->>C: Verify signature and trust conditions
    C->>R: Check allowed role / service account
    R-->>C: IAM/RBAC permissions bound to identity
    C-->>W: Short-lived credentials
    W->>T: Run init, plan, or apply
    T->>C: Call APIs using temporary credentials
```

Details vary slightly across AWS, Azure, Google Cloud, and CI platforms, but the core concepts match: trusted issuer, valid token, right audience, authorized subject, and scoped cloud permissions.

### An ID Token Is Not a Cloud Access Key

An ID token proves the workload's identity to the token recipient. It does not automatically grant permission to create VPCs or delete databases. Cloud STS verifies the token and issues credentials or access tokens for the trusted role/service account.

Do not confuse:

- **OIDC ID token:** proof of identity issued by the CI identity provider.
- **Federated credential:** configuration trusting token issuer/subject in the cloud identity platform.
- **Cloud access credential:** temporary token/key used by SDKs/providers to call APIs after exchange.
- **IAM/RBAC policy:** permissions attached to the role or service account.

### Key Claims

| Claim | Meaning | Use in Trust Policy |
| --- | --- | --- |
| `iss` | Issuer generating the token. | Trust only the exact CI platform's OIDC issuer. |
| `aud` | Audience, intended recipient of the token. | Accept only the audience configured for cloud STS. |
| `sub` | Subject, workload or workflow identity. | Restrict repository, branch, tag, or environment. |
| `exp` | Token expiration timestamp. | Reject expired tokens. |
| `iat` | Token issuance timestamp. | Support token freshness checks. |
| Additional claims | Organization, repository, workflow, ref, environment, or project. | Tighten trust conditions when provided by the platform. |

Claim names and formats depend on the identity provider. Inspect the actual token claims issued by your platform and configure the trust policy for the exact issuer, audience, and subject; never guess `sub` strings.

## 3. Trust Policy and Permission Policy Are Two Separate Layers

An OIDC-federated role requires at least two independent decisions:

1. **Trust policy:** which principal/workload is allowed to assume the role or exchange a token for a role session?
2. **Permission policy:** once assumed, which APIs and resources can the principal call?

For example, a trust policy may allow only a repository's production workflow to assume a role. That role's permission policy must still limit access to the production resources managed by that workflow.

If the trust policy is too broad, unwanted workflows can obtain the role. If the permission policy is too broad, even a valid workflow can cause out-of-scope impact. Both must be reviewed.

### Trust Design Principles

- Pin the issuer to the exact OIDC provider.
- Pin the audience to the expected cloud STS value.
- Restrict subject by repository and branch or protected environment.
- Never use organization-wide wildcards when only one repository needs access.
- Use a dedicated role for production and require a protected environment/approval.
- Consider workflow/ref claims if provided and constrainable by the platform.
- Never allow pull requests from forks to receive production credentials.

### Permission Design Principles

- Grant only the API permissions needed by the module.
- Restrict resource ARNs, projects, subscriptions, accounts, or regions where supported.
- Separate read/plan permissions from mutate/apply permissions when beneficial.
- Separate backend state access from provider resource access.
- Restrict `PassRole`, service account impersonation, and IAM administration permissions.
- Set short session durations matching job needs.

## 4. Configuring OIDC in GitHub Actions

GitHub Actions can issue an OIDC ID token to a workflow when granted the `id-token: write` permission. This permission lets the job request a token from GitHub; it neither grants repository write access nor grants cloud permissions directly.

Minimal workflow example for AWS:

```yaml
name: Terraform plan

on:
  pull_request:
    branches: [main]

permissions:
  contents: read
  id-token: write

jobs:
  plan:
    runs-on: ubuntu-latest
    environment: staging
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure AWS credentials through OIDC
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::111122223333:role/terraform-staging-ci-entry
          aws-region: ap-southeast-1

      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3

      - name: Terraform init
        working-directory: infrastructure/staging
        run: terraform init -lockfile=readonly

      - name: Terraform plan
        working-directory: infrastructure/staging
        run: terraform plan -input=false
```

This is a structural example. Real workflows should pin actions by commit SHA or per organizational dependency policy, specify Terraform versions, configure backends, and scope provider permissions to the right environment. The AWS role's trust policy must match GitHub's OIDC issuer, audience, and the workflow's actual subject.

### `id-token: write` Is Not Cloud Permission

A workflow can request an ID token, yet the cloud must still verify the trust policy. If subject or audience mismatches, cloud STS rejects the exchange. If the exchange succeeds but the permission policy disallows an operation, resource APIs still return AccessDenied.

### Protecting Pull Requests

Workflows triggered by untrusted pull requests must not receive production credentials. For fork pull requests, do not grant permission to assume production roles. Use static check jobs and mock providers for pull requests; only post-approval jobs on protected branches/environments should receive credentials to plan/apply against the cloud.

## 5. Example AWS Trust Policy for GitHub OIDC

AWS requires an OIDC identity provider pointing to the GitHub Actions issuer. The role trust policy checks audience and subject.

Example subject bound to the protected `production` environment:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:example-org/infrastructure:environment:production"
        }
      }
    }
  ]
}
```

If a workflow uses a branch subject rather than an environment subject, `sub` takes a different form, such as `repo:example-org/infrastructure:ref:refs/heads/main`. Do not copy this example verbatim if your repository, environment, or subject format differs.

### Branch vs. Environment Subjects

Two common binding methods:

- **Branch:** allows only workflows from a designated branch, such as a protected release branch.
- **Environment:** allows only jobs bound to a protected GitHub Environment; environments can require reviewers and restrict deployable branches.

Environment subjects help combine trust policies with approval gates. Protect environment settings in repository settings and restrict who can modify workflows.

### Role Permission Policies

The trust policy only allows the workflow to assume the role. The role still requires separate permission policies to read or modify resources. For instance, a staging plan role may only read resources needed for refresh and data sources; a staging apply role holds mutation permissions for that exact resource scope.

Never attach `AdministratorAccess` to a role just because the trust policy restricts the repository. Even a trusted repository can be compromised via dependencies, workflow injection, or users with branch edit access.

## 6. Separating Identities for Backend and Provider with OIDC

Terraform has two authentication planes:

- The backend uses credentials to access state and locks.
- Providers use credentials to call cloud APIs managing resources.

With the S3 backend and AWS provider, an initial CI identity can hold only `sts:AssumeRole` permission into two separate target roles: a backend assume role for state and a provider assume role for resources.

Backend example:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/staging/application/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true

    assume_role {
      role_arn = "arn:aws:iam::111122223333:role/terraform-staging-state"
    }
  }
}
```

Provider:

```hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn     = var.provider_role_arn
    session_name = "terraform-staging-application"
  }
}
```

The CI entry role issued by OIDC must be allowed to assume both target roles. The backend assume role is configured in the backend block; the provider assume role is configured in the provider block. Both target policies remain independent.

### Why Not Configure Only Provider `assume_role`?

The provider block does not configure backend authentication. `terraform init` must access the backend before providers are used to refresh or generate plans. Thus, provider `assume_role` does not automatically grant permission to read S3 state.

If a CI action directly assumes the backend role and exports credentials into the environment, the provider could inherit those credentials via the default chain. To separate roles, explicitly design credential sources and role assumptions for both layers; avoid accidentally letting the provider use a broad state role or letting the backend use a provider role lacking state permissions.

### What Permissions Does a Backend Role Need?

With S3 native lock files, the backend role typically needs read/write access on the exact state object and read/create/delete access on the exact `.tflock` object, plus required KMS permissions if using SSE-KMS. Never grant VPC creation or IAM modification permissions just because Terraform uses the role.

## 7. Using OIDC with the AWS SDK Credential Chain

The AWS SDK supports web identity credentials. In certain runner or workload environments, the SDK can read a token from a file and use a role ARN to call `AssumeRoleWithWebIdentity`. Common environment variables include:

```text
AWS_ROLE_ARN
AWS_WEB_IDENTITY_TOKEN_FILE
AWS_ROLE_SESSION_NAME
```

The CI platform or auth action can handle fetching tokens and exchanging credentials instead of manually setting these variables. Prefer official platform actions or mechanisms, avoiding custom JWT-handling scripts unless needed.

The Terraform AWS provider and S3 backend use the AWS SDK credential chain according to each version's implementation. Verify which identity the backend/provider receives via logs/audits in a test environment. Never print tokens or secrets to logs for inspection.

### Do Not Store Token Files as Artifacts

OIDC tokens are short-lived, yet remain bearer tokens while valid. Never upload token files as artifacts, cache them, or print token contents in debug logs. Pass tokens only to the authenticating component and let credentials expire by TTL.

## 8. Workload Identity Federation on Azure

Azure workload identity federation allows an external identity, such as GitHub Actions, to link with a Microsoft Entra application or managed identity without storing a long-lived client secret.

General flow:

1. Create a federated identity credential in Entra ID.
2. Select the GitHub Actions or CI platform issuer.
3. Configure the subject matching repository/branch/environment.
4. Configure the audience required by the federation endpoint.
5. Grant Azure RBAC roles to the identity on the needed subscription/resource group/resource scope.
6. The workflow retrieves an OIDC token and performs federated login.
7. The Terraform AzureRM provider uses OIDC to obtain access tokens.

Workflow example:

```yaml
permissions:
  contents: read
  id-token: write

steps:
  - uses: actions/checkout@v4

  - name: Azure login with federated identity
    uses: azure/login@v2
    with:
      client-id: ${{ vars.AZURE_CLIENT_ID }}
      tenant-id: ${{ vars.AZURE_TENANT_ID }}
      subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
```

These IDs are identifiers, not client secrets. Production workflows must configure accurate federated credentials and pin action versions per organizational policy.

### Terraform AzureRM Provider

The AzureRM provider supports OIDC/workload identity via provider configuration and environment variables. Conceptual configuration:

```hcl
provider "azurerm" {
  features {}

  subscription_id = var.subscription_id
  tenant_id       = var.tenant_id
  client_id       = var.client_id
  use_oidc        = true
}
```

In CI, the identity provider/action supplies tokens via supported mechanisms. Confirm environment variables or token sources matching your pinned AzureRM provider version. Do not add `client_secret` when using federation.

### Azure Backend and Provider

When using the Azure Storage backend, backend authentication must also be configured separately via mechanisms supported by the AzureRM backend, such as OIDC/workload identity. Logging into Azure for the provider does not automatically prove the backend has read/write permissions on the state container. Grant appropriate data-plane permissions on the storage container for the backend identity and separate Azure RBAC/resource permissions for the provider identity.

## 9. Workload Identity Federation on Google Cloud

Google Cloud Workload Identity Federation lets external workloads access Google Cloud without long-lived JSON service account keys. The CI identity provider is configured inside a Workload Identity Pool/Provider; subject and attribute mappings restrict which workloads may impersonate a service account.

General flow:

1. Create a Workload Identity Pool and OIDC Provider.
2. Configure the issuer and allowed audience.
3. Map claims like repository, branch, or environment to attributes.
4. Create an attribute condition permitting only approved workloads.
5. Allow the federated principal to impersonate the designated service account.
6. Grant IAM roles to the service account on target projects/resources.
7. CI exchanges the OIDC token via STS and uses short-lived credentials.

Example GitHub Actions with the Google auth action:

```yaml
permissions:
  contents: read
  id-token: write

steps:
  - uses: actions/checkout@v4

  - id: auth
    uses: google-github-actions/auth@v2
    with:
      workload_identity_provider: projects/123456789/locations/global/workloadIdentityPools/ci/providers/github
      service_account: terraform-staging@example-project.iam.gserviceaccount.com
```

This is an illustrative example. Configure provider attribute conditions, impersonation rights, and IAM roles for your exact repository/environment. Never create or store JSON service account keys if federation satisfies requirements.

### Terraform Google Provider

The Google provider can use Application Default Credentials (ADC) generated by the federation action or appropriate external account credential configs. Secret-free provider example:

```hcl
provider "google" {
  project = var.project_id
  region  = var.region
}
```

Credentials are supplied from the CI environment. Verify the principal in audit logs and ensure the service account holds permissions strictly to manage resources belonging to the module.

## 10. Constraining Subject by Repository, Branch, and Environment

Trust policies should accept only workloads with explicit identities. If a repository contains multiple workflows, not every workflow should obtain the production role.

Options:

- **Repository scope:** restrict to the exact organization/repository.
- **Branch scope:** allow only protected branches or release tags.
- **Environment scope:** require workflows bound to an environment with configured reviewers.
- **Workflow scope:** if the issuer includes a workflow claim, bind to allowed workflow files.
- **Ref scope:** restrict refs or events aligned with the release process.

### Avoid Wildcard Subjects

A trust condition like `repo:example-org/*` can allow many repositories to assume the role. If the role manages production, this scope is generally too wide. Prefer explicit subjects and matching attribute conditions.

### Protecting Workflow Files

An OIDC trust policy may be strict while workflow files remain editable by unauthorized users. Protect:

- Branch protection and required reviews.
- CODEOWNERS for workflows and Terraform root modules.
- Protected environments and required reviewers.
- Action pinning by commit SHA.
- Never run untrusted code prior to credential acquisition steps.
- Restrict default workflow token permissions.

## 11. Separating Plan and Apply Permissions

A CI/CD pipeline can use distinct identities for plan and apply:

| Stage | Identity | Suggested Permissions |
| --- | --- | --- |
| Static checks / mock tests | No cloud identity needed | Grant no cloud permissions. |
| Pull request plan | Plan role | Read resources for refresh/data sources; backend read state and lock. |
| Post-approval apply | Apply role | Mutate permissions within resource scope; backend write state and lock. |
| Audit/drift read | Read-only role | Read resources and state within audit scope. |

A plan role may still require broader read APIs than expected due to provider refreshes. Some `List`/`Describe` APIs do not support resource-level scoping. Test actual policies in a test account.

### Saved Plans and Apply Identity

A saved plan is tied to the configuration, state, and context that generated it. At apply time, Terraform still needs valid credentials to call providers and backends. Apply identity can be more privileged than plan identity, provided you:

- Tie the plan artifact to commit, environment, root module, and state identity.
- Protect the artifact since it can hold sensitive data.
- Apply only after approval and from a trusted workflow.
- Never alter configuration or inputs after generating the plan.
- Generate a new plan if state or environmental assumptions change.
- Ensure the apply role holds only permissions needed for reviewed actions.

Never treat user approval of an artifact as proof that credentials are safe; trust policies and permission policies must still stay constrained.

## 12. Managing Credential Lifetimes and Sessions

Short-lived credentials must last long enough for the job without outliving necessity. A large Terraform apply can take significant time; if the session expires mid-run, the provider or backend may fail subsequent API calls.

Lifetime design must consider:

- Typical plan/apply duration.
- Approval wait times between plan and apply.
- Maximum session duration of the role/service account.
- SDK ability to auto-refresh credentials from OIDC sources.
- How the backend retains and refreshes credentials during execution.
- Recovery procedures if a token expires mid-operation.

Do not extend credentials indefinitely just to avoid expiry errors. If a workflow needs extended runtime, use supported refresh mechanisms or split work into cleanly bounded steps.

### Do Not Save Credentials for Reuse in Later Jobs

Temporary credentials should not be serialized into artifacts or caches. The apply job should request a fresh token under the trust policy when it executes. If a plan artifact must wait for approval, store only the protected plan, never the OIDC token or cloud credentials.

## 13. Protecting State, Plans, and Logs in Pipelines

OIDC removes the need to store long-lived cloud secrets, yet does not make state or plans public.

State can contain:

- Secret values saved by providers/resources.
- Database endpoints, internal hostnames, and resource metadata.
- IAM role ARNs, policy documents, and network configs.
- Sensitive variable or output values.

Saved plans and JSON plans can also hold sensitive values. Therefore:

- Use a remote backend with encryption, versioning, and locking.
- Restrict state read permissions by key and environment.
- Store plan artifacts privately with retention.
- Never upload raw state or plan JSON to public pull requests.
- Never print OIDC JWTs, cloud tokens, or credential-bearing environment variables.
- Avoid leaving `TF_LOG=TRACE` enabled in CI; if debugging is needed, run in a controlled setting and sanitize logs.
- Use a secret manager for runtime secrets and avoid passing secrets through outputs unnecessarily.
- Clean up temporary credential files per runner lifecycle after job completion.

## 14. Environment-Specific CI Workflows

Dev, staging, and production should have separate trust conditions, roles, and approvals. Example:

| Environment | Subject/Trust | Provider Role | Approval |
| --- | --- | --- | --- |
| Dev | Repository + development branch | Dev provider role | Can be automatic within bounded scope. |
| Staging | Repository + protected staging environment | Staging provider role | Review or release gate. |
| Production | Repository + protected production environment | Production apply role | Required reviewers and protected deployment. |

Never rely solely on a Terraform variable `environment=production` to decide permissions. The trust policy must enforce workflow identity and cloud role binding.

### A Reference Pipeline

```mermaid
flowchart TD
    A[Pull request] --> B[fmt, validate, mock tests]
    B --> C[Plan with staging identity]
    C --> D[Protected plan artifact]
    D --> E[Review and approval]
    E --> F[Fresh OIDC token]
    F --> G[Assume apply role]
    G --> H[Apply reviewed plan]
    H --> I[Post-deployment checks]
    I --> J[Audit record]
```

Production workflows should use a protected environment. Once the job is approved, the runner obtains a fresh OIDC token under the environment subject, then assumes the production role. Never pass credentials from the plan job to the apply job via artifacts.

## 15. Handling Forks, Reusable Workflows, and Self-Hosted Runners

### Pull Requests from Forks

Never grant production OIDC roles to workflows executing fork code. Run static checks and mock tests without cloud identity. If integration planning is needed, use a test environment and non-sensitive data with tightly restricted permissions.

### Reusable Workflows

When using reusable workflows, subjects/claims may reflect the caller repository, the called workflow, or additional platform-specific claims. Inspect actual token claims so trust policies do not inadvertently trust any caller able to invoke the shared workflow.

Reusable workflows should:

- Be pinned by version or specific commit.
- Expose explicit input interfaces.
- Never accept arbitrary secrets/tokens and log them.
- Restrict caller repositories via policy.
- Enforce environments/approvals appropriate to the operation.

### Self-Hosted Runners

Self-hosted runners can outlive a single job and retain leftover files, processes, or credentials. Use ephemeral runners or rigorous cleanup, isolate jobs, harden host permissions, and never run untrusted workloads on runners capable of obtaining production identities.

OIDC tokens can still be stolen if another process on the same runner accesses token request endpoints/contexts. Runner isolation is part of the identity protection model.

## 16. Testing and Auditing Federation

One successful authentication does not prove the trust policy is sound. Test both positive and negative cases.

### Positive Checks

- Workflows from the exact repository/branch/environment receive tokens.
- Audience matches cloud STS.
- Role assumption succeeds.
- Providers read required resources.
- Backend reads state and manages locks for the exact key.
- Apply role performs approved operations.

### Negative Checks

- Other repositories cannot assume the role.
- Unprotected branches cannot obtain the production role.
- Workflows outside the protected environment are rejected.
- Wrong audiences fail exchange.
- Expired or invalid-signature tokens are rejected.
- Roles cannot read state keys outside scope.
- Provider roles have no backend admin permissions.
- Plan roles cannot mutate resources if designed as read-only.

### Audit Records to Retain

- Authenticated repository, workflow, ref, and environment.
- OIDC issuer/audience/subject or principal attributes.
- Assumed role/service account.
- Session name, session duration, and timestamp.
- Accessed APIs/resources.
- State key/backend operations if supported by logs.
- Commit SHA, pull request/change request, and plan artifact reference.
- Approver and apply executor.

Never record ID token or cloud access token contents in audit records. Retain sanitized required claims or principal/session identifiers.

## 17. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| CI fails to obtain OIDC token | Missing `id-token: write` or job lacks OIDC support. | Check workflow permissions and CI platform config. |
| STS rejects token | Issuer, audience, subject, or signature mismatch. | Compare token claims against trust policy and provider registration. |
| Role assumption succeeds but Terraform hits AccessDenied | Role permission policy lacks provider/backend rights. | Identify principal and denied API; grant narrow, scoped permissions. |
| `terraform init` fails despite successful provider login | Backend authentication is independent and unconfigured. | Configure separate backend OIDC/role and verify state/lock permissions. |
| Plan succeeds but apply credentials expire | Session TTL too short or unable to refresh. | Use supported token/credential refresh and configure proper duration. |
| Fork workflow obtains role | Trust subject or workflow permissions too broad. | Narrow subject, protect environments, and deny credentials to forks. |
| Production role assumed from arbitrary branch | Trust policy constrains repository without ref/environment. | Bind to specific branch or protected environment. |
| Reusable workflow usable by untrusted callers | Trust condition does not constrain caller claims. | Inspect claims and restrict caller repositories. |
| Plan artifact leaked | Artifact stored publicly or overly broad retention/permissions. | Move to private artifact store and restrict read access. |
| Provider uses wrong backend role | Credential chain and role assumption not clearly separated. | Verify role sessions per layer and configure provider/backend independently. |
| Self-hosted runner retains old credentials | Runner not cleaned or reused across workloads. | Use ephemeral runners, cleanup, and job isolation. |

## 18. Implementing OIDC for a Terraform Root Module

1. **Define scope:** root module, environment, backend key, and resource ownership.
2. **Choose issuer:** GitHub Actions, Azure DevOps, or organization-supported CI identity provider.
3. **Inspect claims:** verify actual `iss`, `aud`, `sub`, and supplementary claims.
4. **Register federation:** create the OIDC provider/federated credential/workload identity provider in the cloud.
5. **Write trust policy:** allow only approved repositories, branches, workflows, or protected environments.
6. **Create roles/service accounts:** separate provider, backend, plan, and apply as needed.
7. **Attach permission policies:** restrict APIs, resources, accounts/projects, state keys, lock files, and KMS.
8. **Configure CI permissions:** grant OIDC token request rights only to required jobs.
9. **Configure Terraform:** point providers and backends to the right credential sources/roles.
10. **Test plan:** confirm the role reads resources and backend accesses state strictly within scope.
11. **Test negative cases:** confirm out-of-scope branches/repositories/states/resources are denied.
12. **Protect apply:** use protected environments, approvals, and fresh credentials for apply.
13. **Protect artifacts:** restrict plans/state/logs and never store tokens.
14. **Audit:** record principals, sessions, commits, plans, and outcomes.
15. **Review periodically:** audit trust conditions, action pinning, role permissions, and credential TTLs.

## 19. Review Checklist

**Identity and trust**

- Does the OIDC issuer match the exact CI platform?
- Does the audience match what cloud STS expects?
- Does the subject restrict repository and branch/environment?
- Are workflows from forks or other repositories denied?
- Are reusable workflows and self-hosted runners protected?

**Credentials**

- Are credentials short-lived and refreshed via supported mechanisms?
- Are OIDC tokens/cloud tokens kept out of artifacts, caches, and logs?
- Has CI eliminated the need for long-lived client secrets/access keys?
- Does session duration fit plan/apply execution times?

**Terraform**

- Do backend and provider use separate, proper identities?
- Does the backend role have state/lock/KMS permissions for the exact key?
- Does the provider role hold minimal API permissions?
- Are plan and apply identities gated behind approval?
- Are saved plans bound to commit, environment, and state identity?

**Operations**

- Are positive and negative trust tests in place?
- Are principal/session details and change references audited?
- Are protected branches, environments, and action pinning enabled?
- Are runners and temporary credentials cleaned up?
- Are trust revocation and incident response procedures defined?

## Conclusion

OIDC and workload identity federation enable Terraform in CI/CD to receive short-lived cloud credentials based on workflow identity instead of storing long-lived access keys or client secrets. Trust policies must constrain issuer, audience, subject, and environment; permission policies must constrain actions on resources and state. Providers and backends must authenticate within proper scopes, while plan/apply must remain bound to trusted workflows, approvals, and protected artifacts. By testing both allowed and denied paths, maintaining audit logs, and isolating runners, teams can automate Terraform deployments with short-lived credentials and controlled blast radii.
