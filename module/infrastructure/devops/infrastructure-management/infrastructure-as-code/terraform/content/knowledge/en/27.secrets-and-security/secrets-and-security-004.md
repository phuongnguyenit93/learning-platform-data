# Preferring Short-Lived Credentials and Limiting Execution Scope

## 1. Why Does Terraform Need Time-Limited Identities and Least Privilege?

Terraform routinely runs with permissions to read and modify infrastructure: creating networks, updating IAM, deploying servers, managing databases, or deleting resources. If a broadly privileged access key or token leaks in a repository, CI log, or developer machine, someone else can use it to impact environments over a long period.

Two principles mitigate this risk:

- **Short-lived credentials:** grant permissions for a bounded duration, after which the credential automatically expires or must be reissued.
- **Least privilege:** grant only the exact actions and resource scopes an identity needs for a specific task.

Combining both principles limits both the duration and blast radius of credential misuse if a runner, developer workstation, or pipeline is compromised.

In Terraform, distinguish the identity used to access cloud providers from the identity used to access the state backend. These can be two separate roles with different permissions and lifecycles. Configuring a provider does not automatically grant permissions for the backend.

## 2. Long-Lived vs. Short-Lived Credentials

Long-lived credentials are typically access keys, secret keys, or tokens that remain valid until revoked or rotated. They are often stored on developer machines, in secret stores, or in CI variables.

Short-lived credentials are typically issued by an identity system after verifying a user, workload, or pipeline. The credential has an explicit expiration and is usually bound to a specific session or role.

| Criterion | Long-Lived Credentials | Short-Lived Credentials |
|---|---|---|
| Lifetime | May persist indefinitely until rotated/revoked | Expires after session duration |
| Issuance | Usually created manually or via key management | Issued dynamically after identity verification |
| Exposure risk | Can be abused for an extended period | Typically has a shorter exposure window |
| Operations | Requires proactive rotation and revocation | Requires re-issuance or refresh mechanisms |
| Example | Static cloud access key | STS session, OIDC federation, workload identity |
| Best suited for | Only when legacy systems lack federation and have compensating controls | CI/CD, workloads, developer sessions, and automation |

Short-lived credentials are not automatically secure. If a trust policy lets any repository or workload assume an administrative role, a short lifetime does not fix overly broad permissions.

The goal is to verify the right identity, issue the right role, bound the lifetime, and revoke access when no longer needed.

## 3. Distinguishing Identity, Credential, Role, and Permission

These terms often appear together but carry distinct meanings:

- **Identity:** an entity recognized by the system, such as a developer, CI job, service account, or workload.
- **Credential:** proof used to verify identity, such as an OIDC token, certificate, or session credential.
- **Role:** a set of permissions an identity can assume within a defined scope and duration.
- **Permission/policy:** rules specifying allowed actions on specific resources.
- **Session:** a working session granted after an identity is verified and assumes a role.

A pipeline can receive an OIDC token from the CI platform, exchange it for a cloud role session, and then use that session to run Terraform.

General flow:

~~~mermaid
sequenceDiagram
    participant CI as CI runner
    participant IDP as Identity Provider
    participant STS as Cloud STS / Federation
    participant TF as Terraform
    participant API as Cloud API
    CI->>IDP: Request OIDC token
    IDP-->>CI: Token with issuer, audience, and claims
    CI->>STS: Exchange token for session
    STS->>STS: Verify trust policy and conditions
    STS-->>CI: Short-lived credentials
    CI->>TF: Run Terraform with credentials
    TF->>API: Call API per role permissions
    API-->>TF: Permitted result
~~~

Terraform does not decide which pipelines are trusted. Verification of issuer, audience, subject, and claims takes place in the identity/federation system and the cloud trust policy.

## 4. OIDC and Workload Identity Federation

OpenID Connect (OIDC) allows a workload to receive a token containing issuer and identity claims. A cloud provider can trust that issuer and exchange the token for credentials of a role or service account.

Workload identity federation connects an identity from an external platform to a cloud-trusted identity without storing long-lived access keys in CI.

Example CI flow:

1. A job runs inside an authorized repository.
2. The CI platform issues an OIDC token to the job.
3. The token contains claims describing the repository, branch, environment, or workflow.
4. The cloud identity provider verifies the issuer and audience.
5. The trust policy checks whether the subject/claims are permitted.
6. The cloud issues session credentials with a bounded lifetime.
7. Terraform uses those credentials to call provider APIs.
8. The session expires after its granted duration.

Trust conditions should specify the exact repository and execution source. Checking only a general issuer is insufficient if multiple repositories or branches can request tokens from that same issuer.

## 5. Constraining Trust Policies by Repository and Environment

Trust policies determine which workloads may assume a role. Restrict multiple attributes when supported by the platform:

- Issuer must match the registered identity provider.
- Audience must match the service receiving the token.
- Subject must match the repository, branch, or environment.
- Workflow or ref must fall within approved scope.
- Production roles must only be issued to protected deployment environments.
- Pull requests from forks or untrusted code must never receive production credentials.

For example, with GitHub Actions and AWS, the trust relationship can constrain audience and subject to one repository and branch:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:acme/platform-infra:ref:refs/heads/main"
        }
      }
    }
  ]
}
~~~

This is an illustrative example. Replace account, repository, and conditions according to your real environment. When using GitHub Environments, the subject claim takes a different form; the trust policy must match the exact claims issued by CI.

Do not use broad wildcards such as every repository in an organization for production roles unless strictly necessary and accompanied by corresponding controls.

## 6. Distinguishing Trust Policy and Permission Policy

The trust policy answers: **Who is allowed to assume the role?**

The permission policy answers: **Once the role is assumed, what is that identity allowed to do?**

Both layers must be controlled independently.

Example:

- Trust policy permits only deployment workflows from a protected release branch to receive the role.
- Permission policy allows the role only to create or update resources within the designated account and application scope.
- Permission boundaries or organization policies can further cap maximum allowed permissions.
- Resource policies can restrict which principals can access a specific service.

If the trust policy is too broad, unintended actors can obtain the role. If the permission policy is too broad, even a legitimate workflow can cause excessive impact if exploited.

## 7. Using AWS STS Session Credentials

AWS Security Token Service (STS) issues temporary session credentials when an identity assumes an IAM role or exchanges an OIDC token.

Session credentials typically include:

- Temporary access key ID.
- Temporary secret access key.
- Session token.
- Expiration timestamp.

The Terraform AWS provider can use the AWS SDK credential chain. In CI, after the job performs OIDC federation and receives a role session, the provider uses credentials from the runner environment:

~~~hcl
provider "aws" {
  region = var.aws_region
}
~~~

There is no need to write access keys or secret keys in the provider block. The runner and AWS credential chain supply the session credentials.

If using provider `assume_role` to pivot from a source role to a target role, the source role needs permission to assume the role and the target role's trust policy must allow that principal. This is an extra delegation step distinct from directly using OIDC web identity.

### Session Duration

Choose the shortest duration that still accommodates the job. A long-running plan/apply can exceed the session limit if configured too tightly and refresh does not occur.

Consider:

- Actual pipeline runtime.
- Minimum/maximum session durations supported by the service.
- SDK/provider credential refresh capabilities.
- Whether Terraform performs multiple API calls across a long session.
- Re-issuance workflows if a job must run longer.

Do not set the maximum session duration merely to avoid handling refreshes. Measure job durations, verify refresh behavior, and bound sessions by risk.

## 8. Azure and Google Cloud Also Support Federation

Similar models apply across other clouds:

| Platform | Common Mechanism | Result |
|---|---|---|
| AWS | IAM OIDC provider and STS `AssumeRoleWithWebIdentity` | Temporary role session |
| Microsoft Azure | Entra ID federated identity credential and workload identity | Access token for service principal/managed identity |
| Google Cloud | Workload Identity Federation | Short-lived access token or service account impersonation |
| HCP Terraform | Dynamic provider credentials/OIDC integration depending on provider and config | Credentials issued dynamically for the run |

Exact names and configurations depend on the platform, provider version, and execution environment. Verify issuer, audience, subject, token lifetime, and service identity permissions.

On Azure, federated identity credentials must bind the exact issuer, subject, and audience. On Google Cloud, the workload identity pool/provider needs accurate attribute mappings/conditions, and the service account should only be impersonated by designated principals.

Do not copy trust configurations from another repository or environment into production without verifying the actual claims.

## 9. Terraform Provider Credentials and Backend Credentials Are Two Separate Flows

This is a frequent source of errors when deploying Terraform in CI.

- **Provider credentials** allow Terraform to call APIs to read, create, update, or delete resources.
- **Backend credentials** allow Terraform to read/write state, acquire locks, and release locks per backend mechanics.

The backend is initialized during `terraform init`. Terraform cannot obtain backend credentials from a resource created by a provider in the same run. Provider configuration also does not automatically grant permissions for the backend.

For instance, a root module might use the AWS provider to manage AWS resources while storing state in S3. Distinguish:

- Permissions to read/write state objects and locking on the bucket/table.
- Permissions to manage VPC, EC2, IAM, or other resources.
- Which role/session is used for each flow.
- Whether these permissions belong to the same account or different accounts.

If the same role is used for both flows, still identify which permissions serve state versus infrastructure. If separate roles are used, ensure both receive credentials at the right time.

## 10. Least Privilege for the State Backend

State backends typically store resource mappings, configuration attributes, and potentially sensitive data. State read permissions must therefore be protected like sensitive data access.

A backend role may need to:

- Read the state object.
- Write the state object during apply or state updates.
- List or access the exact key/prefix per backend requirements.
- Create, read, and delete lock records if the backend uses a dedicated locking mechanism.
- Access the encryption key if the backend encrypts with a customer-managed key.

Do not grant admin rights over an entire bucket or storage account when only a single prefix or workspace is needed. Scope permissions by state key, project, or environment where supported by the backend.

Example separation:

| Identity | State Scope |
|---|---|
| Dev plan role | Read and lock dev state per backend requirements |
| Dev apply role | Read/write dev state and lock operations |
| Prod apply role | Read/write assigned production state and lock operations |
| Auditor | Read required metadata or audit records; restrict raw state reads |

Some backends require lock or state write permissions even during a plan. Therefore, never assume a plan role can always have strict read-only backend permissions. Verify the actual permission requirements of the backend and Terraform version in use.

## 11. Separating Plan and Apply Permissions

Plan and apply have different permission needs:

- Plan usually needs to read state, refresh resources, and query data sources.
- Apply additionally needs create/update/delete permissions for resources in the plan.
- Both may require locking operations and writing backend metadata depending on the backend.
- A plan may contain major changes; a successful plan does not mean the apply identity is approved yet.

Two separate roles can be designed:

| Role | Purpose | Cloud Permissions |
|---|---|---|
| Terraform plan | Generate plans and read required state | Primarily read/list/describe, plus any genuinely required extra rights |
| Terraform apply | Execute approved changes | Only create/update/delete within assigned scope |
| Terraform break-glass | Separately approved incident handling | Emergency rights, short-lived, audited |

Not every provider can run a plan with strictly read-only rights. Some validation APIs or data sources may need additional permissions. Observe API calls and adjust based on actual behavior rather than granting broad admin rights.

In pipelines using saved plans, the apply job must receive the exact reviewed plan artifact and hold corresponding backend/provider permissions. Saved plans must also be protected because they can contain sensitive data and infrastructure details.

## 12. Designing Permissions by Resource and Action

Least privilege is not merely picking a role named `TerraformReadOnly` or `TerraformAdmin`. Identify the actual actions required by the module and pipeline.

A design process:

1. List the resource types managed by the root module.
2. List the provider API actions needed for plan/refresh.
3. List the create/update/delete actions apply may execute.
4. Identify ARNs, resource IDs, projects, subscriptions, regions, or tags that can be scoped.
5. Separate state backend permissions from cloud resource permissions.
6. Identify auxiliary permissions for KMS, secrets manager, registries, or artifact stores.
7. Test the pipeline with a narrow policy.
8. Monitor `AccessDenied` errors and add only justified permissions.

Not every API action supports resource-level permissions. For actions that only support `*`, constrain them using conditions, account boundaries, permission boundaries, or organization-level policies whenever possible.

Avoid creating overly broad policies just to bypass the first permission error. Identify the denied action and why the provider needed it.

## 13. Separating Permissions by Environment

Dev, staging, and production usually carry different risk levels. Never use one credential capable of modifying every environment across all pipelines.

Example:

~~~text
CI job for dev
  -> OIDC subject of development branch
  -> role terraform-dev
  -> dev account/project
  -> dev state

CI job for staging
  -> OIDC subject of release candidate branch
  -> role terraform-staging
  -> staging account/project
  -> staging state

CI job for production
  -> OIDC subject of protected environment
  -> role terraform-prod
  -> production account/project
  -> production state
~~~

Production roles should enforce stronger controls such as protected branches, protected environments, approvals, and trusted runners.

Never allow pull request jobs from forks to receive credentials capable of reading or writing production state. Check event type, branch/ref, environment protection, and workflow OIDC token permissions.

## 14. Restricting Permissions in CI/CD Workflows

A workflow may have permission to request an OIDC token. Grant that permission only at the job level where needed rather than enabling it workflow-wide.

Illustrative GitHub Actions example:

~~~yaml
jobs:
  terraform-plan:
    runs-on: ubuntu-latest
    environment: staging
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      # Steps to configure OIDC and run Terraform
~~~

This example shows the job needs repository read access and permission to request an OIDC token. It is not a complete workflow; actions must be pinned per organizational policy, role trust configured appropriately, and environments controlled.

Practices:

- Grant `id-token: write` only to jobs that genuinely require federation.
- Do not use `pull_request_target` to run untrusted code with secrets or production credentials.
- Protect branches and environments.
- Separate the plan job from the apply job.
- Require approval before production apply.
- Limit runner permissions and artifact access.
- Do not run Terraform on unreviewed PR code using production credentials.

If a plan is needed for a pull request from a fork, use a mock provider or a pipeline without cloud credentials, or design isolated read access after evaluating risk. Never let untrusted code read sensitive state just to produce a plan.

## 15. Never Put Credentials in HCL or tfvars

Do not hardcode access keys, secret keys, passwords, or bearer tokens in:

- Provider blocks.
- Backend blocks.
- Variable defaults.
- `.tfvars` or `.auto.tfvars` files.
- Module source URLs containing tokens.
- Provisioners or `user_data`.
- Scripts called via `local-exec`.
- Test fixtures or documentation examples.

Example to avoid:

~~~hcl
provider "aws" {
  region     = "ap-southeast-1"
  access_key = "AKIA_EXAMPLE_STATIC_KEY"
  secret_key = "example-secret"
}
~~~

Instead, let the SDK credential chain or federation supply credentials from the runner environment:

~~~hcl
provider "aws" {
  region = var.aws_region
}
~~~

Do not pass credentials through input variables solely for a module to forward to a provider. Modules should receive necessary configuration, while authentication should be managed by the execution environment or appropriate credential chain.

If an application secret must be supplied to a resource, use a secret manager or protected secret injection mechanism. Do not confuse application secrets with the credentials Terraform uses to authenticate to cloud APIs.

## 16. Credentials in Backend Configuration

Backend configuration can be initialized before providers are configured. Therefore, `var`, `local`, or provider outputs cannot be used inside a backend block to obtain credentials.

Example:

~~~hcl
terraform {
  backend "s3" {
    bucket = "company-terraform-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}
~~~

The backend should receive credentials from AWS SDK authentication mechanisms, the environment, or the execution platform. Do not place secrets directly inside the backend block or committed backend config files.

Do not pass tokens via command-line arguments if they could appear in shell history, process lists, or CI logs. Prefer identity federation, protected environment injection, or the backend's native authentication mechanism.

Also remember that provider `assume_role` does not automatically apply to the S3 backend. The backend must be authenticated separately and may require its own role.

## 17. Local Development: Use SSO or the Credential Chain

On developer machines, prefer MFA-backed logins and expiring sessions instead of creating long-lived access keys.

Options include:

- Cloud CLI SSO or organization-managed login.
- Credential processes managed by an identity tool.
- Workload identity when developing in supported environments.
- Session roles issued via an identity center.
- Default SDK/provider credential chains.

For example, an AWS CLI profile using SSO can be configured outside the repository. The Terraform AWS provider can use that profile or the SDK credential chain per local machine configuration.

Do not commit personal credential files to Git. Do not share profiles or tokens between developers. When changing teams or leaving a project, revoke associated sessions and permissions per organizational procedure.

## 18. Prevent Credentials from Persisting in Artifacts and Logs

Even when credentials are initially short-lived, pipelines can accidentally persist them into artifacts or logs.

Locations to inspect:

- Terraform debug logs via `TF_LOG`.
- Shell tracing such as `set -x`.
- Output of CLI login or federation actions.
- Environment dumps.
- Saved plans and JSON plans.
- State files and backups.
- Runner caches.
- Job artifacts.
- Crash logs or diagnostic bundles.

Do not upload state, plans, or debug logs to public locations. Restrict retention, encryption, and artifact read access. When sharing for debugging, strip tokens, secrets, sensitive account metadata, and personal information per procedure.

`sensitive = true` instructs Terraform to mask values in some display outputs, but is not a state encryption mechanism. Sensitive data can still be stored in state or plans.

## 19. Secret Manager Access Permissions

Terraform can read secrets from a secrets management service via data sources or provider integrations. Distinguish:

- Credentials for Terraform to call the secret manager.
- Application secrets the workload will use.
- Secrets passed through resource configurations.
- Secrets that may appear in state or plans.

If Terraform reads a secret and assigns it to a resource attribute, that value may be written to state depending on the resource/provider. Using a data source does not automatically exclude the secret from state.

Prefer letting workloads fetch secrets themselves at runtime using their own identities when architecture allows. When Terraform must interact with secrets, scope read permissions to exact secret paths/ARNs/versions and protect the corresponding state.

Do not grant read access to the entire secret store to every plan/apply role just because one module needs a single secret.

## 20. Session Duration, Refresh, and Long-Running Jobs

Short-lived credentials need enough lifetime to complete the task without being longer than necessary.

If a session expires mid-apply, subsequent API calls can fail. This does not necessarily mean the entire apply rolls back; some resources may have already been created or updated beforehand.

Design for:

- Session durations matching job duration.
- SDK/provider refresh capabilities where needed.
- CI capability to re-issue credentials properly.
- Controlled retries for transient errors.
- Safe handling of state and locks if a job is interrupted.
- Resume procedures based on state and a fresh plan, rather than blind re-runs.

Do not assume every provider or execution environment automatically refreshes every token type. Verify the behavior of your credential source and test with realistic job durations.

## 21. Revoking and Responding to Exposed Credentials

When a credential leak is detected:

1. Identify the credential type and associated identity/role.
2. Revoke or disable the credential/session using platform capabilities.
3. Disable the trust relationship or federation permissions if the issuing source was compromised.
4. Inspect audit logs for anomalous activity.
5. Identify resources, state, or backends that may have been accessed.
6. Restore safe trust and permission configurations.
7. Issue new credentials if still needed.
8. Inspect pipelines, runners, logs, and artifacts to eliminate the leak source.
9. Document the incident and update procedures.

For already-issued session credentials, deleting the source key does not always immediately terminate active sessions. Use session revocation mechanisms, deny policies, or trust revocation as supported by the cloud. Verify audit logs and actual expiration timestamps.

Short-lived credentials reduce exposure windows, yet an incident response process is still required.

## 22. Auditing and Observing Terraform Identity Activity

Every pipeline role assumption and API call should be traceable:

- Repository, workflow, and commit.
- Branch or protected environment.
- Assumed identity/role.
- Session name or source identity.
- Target account/project/subscription.
- Start/end timestamps.
- Critical API actions.
- Terraform run or deployment record.
- Apply approver, if applicable.

Use session names or session tags to correlate cloud activity with CI jobs. Do not embed secrets or tokens in session names, tags, or logs.

Auditing answers who or which workload made a change, from where, and when. Enable appropriate logging on cloud and CI platforms, restrict log read permissions, and enforce policy-based retention.

## 23. Recommended Permission Model for a Terraform Pipeline

Reference model:

~~~mermaid
flowchart TD
    A["Protected CI workflow"] --> B["OIDC token"]
    B --> C["Federation trust checks"]
    C --> D["Short-lived plan identity"]
    D --> E["Read cloud + state access"]
    E --> F["Protected plan artifact"]
    F --> G{"Approval"}
    G -->|Approved| H["Short-lived apply identity"]
    H --> I["Narrow write permissions"]
    I --> J["Apply to target environment"]
    J --> K["Audit + state update"]
    G -->|Rejected| L["Do not apply"]
~~~

Control points:

- OIDC trust limits repository/ref/environment.
- Plan identity holds cloud read permissions and required backend access.
- Saved plan is encrypted and download-restricted.
- Approval is bound to the environment.
- Apply identity holds permissions only to modify the assigned scope.
- Audit records link commit, plan, approval, and session.

Depending on the pipeline, plan and apply may use the same role provided trust conditions and approvals are designed appropriately. Separating roles clarifies permission boundaries, though it increases the number of identities and policies to operate. Choose the model suited to your risk level and operational control capacity.

## 24. Common Anti-Patterns

| Anti-Pattern | Risk | Improvement |
|---|---|---|
| Using static access keys in CI | Keys can leak and stay valid long-term | Use OIDC/workload identity |
| One admin role across all environments | Huge blast radius | Separate roles by environment and duty |
| Trust policy allowing all repositories | Untrusted code can obtain the role | Constrain issuer, audience, subject, and protected refs |
| Limiting session length while keeping admin rights | Short-lived credentials can still cause severe damage | Narrow permissions by resource and action |
| Using provider role for backend without checking | `terraform init` may fail to authenticate | Design backend credentials separately |
| Plan role has read-only backend rights when locking is needed | Plan fails when backend needs to write lock | Grant accurate state/locking rights per backend |
| Allowing fork pull requests to use production OIDC | Untrusted code could obtain credentials | Block OIDC/secrets and use protected workflows |
| Printing the entire environment to logs | Tokens can leak | Never dump environment; mask and filter logs |
| Letting every module read the entire secret store | Out-of-scope secret leaks | Scope secret paths and identities |
| Thinking `sensitive` means encrypted | State/plans may still store values | Encrypt backend and restrict permissions |
| Session too short without refresh | Apply may fail partway through | Verify duration and refresh behavior |
| No auditing of role assumption | Hard to trace changes | Enable cloud auditing and attach session metadata |

## 25. Short-Lived Credentials and Least Privilege Implementation Checklist

**Identity and federation**

- Does the CI/workload have a trusted issuer?
- Does the audience match the token-receiving service?
- Does the subject restrict repository, branch, or environment?
- Are pull requests from forks blocked from production credentials?
- Are role trusts clearly conditioned and reviewed?

**Lifetime**

- Do credentials have an explicit expiration?
- Is session duration sufficient for the job yet still bounded?
- Can the SDK/provider refresh credentials?
- Is there a procedure for handling session expiration mid-apply?

**Permissions**

- Does the provider role have accurate resource/action scopes?
- Should plan and apply roles be separated?
- Does the backend identity have state/lock rights scoped properly?
- Are secret manager read permissions scoped to required secrets?
- Are wildcards and broad admin rights avoided?

**CI/CD and data security**

- Are credentials obtained from federation/credential chains?
- Are hardcoding in HCL, tfvars, URLs, and scripts avoided?
- Are saved plans, state, logs, and artifacts protected?
- Do workflows enforce protected branches/environments and approvals?
- Do audit logs link CI runs to cloud sessions?

## 26. Key Takeaways

Terraform requires two layers of defense: identities receive credentials only for the required duration, and permissions allow actions only within the assigned scope. OIDC/workload identity federation lets CI or workloads receive session credentials without storing static access keys. Trust policies must restrict issuer, audience, repository/ref, or environment; permission policies must restrict resources and actions.

Provider credentials and backend credentials are two separate flows. Plan typically needs cloud read rights alongside backend state access/locking; apply additionally needs resource modification rights. Separate roles by environment and duty when warranted by risk, protect saved plans/state/logs, scope secret manager access narrowly, and audit every role assumption.

Short-lived credentials narrow the exploitation window on exposure, but do not replace tight trust policies, least privilege, runner protection, and revocation procedures. A secure pipeline controls who can obtain a role, what that role can do, how long the credential lives, and how activity is traced.
