# Using Short-Lived Credentials and Identity Federation

Infrastructure as Code (IaC) often runs on developer workstations, in CI/CD pipelines, or in automated workloads. These processes must authenticate with cloud providers, registries, state backends, and related services. If long-lived access keys or passwords are stored in environment variables, configuration files, or CI systems, credentials can be copied, forgotten during revocation, or exposed in logs and artifacts.

A safer approach is using **short-lived credentials** combined with **identity federation**. A process proves its identity to a trusted Identity Provider (IdP), then exchanges the identity token for temporary access at the target platform. Teams can constrain permissions by repository, branch, environment, workload, or user identity without issuing a fixed cloud key per pipeline.

## 1. Identity, Authentication, and Authorization

Three concepts to distinguish:

- **Identity:** identifies who or what process is requesting access, such as a user, service account, workload, or pipeline.
- **Authentication:** proves identity via a password, key, certificate, or token issued by an IdP.
- **Authorization:** determines which actions an authenticated identity is permitted to perform on which resources.

Identity tokens and access credentials are not the same thing:

| Component | Purpose | Directly Grants Cloud API Access? |
|---|---|---|
| OIDC ID token | Proves identity and claims to a relying party | Usually no; the token is used to federate or exchange for access credentials |
| SAML assertion | Transfers authentication information between an IdP and receiving service | Not a cloud access key by itself |
| OAuth access token | Authorizes API calls to a resource server per audience and scope | Possibly, if accepted by the target service |
| Temporary cloud credentials | Temporary credentials issued by a cloud security token service | Yes, within the granted lifetime and permission scope |
| Static access key | Long-lived credential tied to an identity or account | Yes, until disabled or revoked |

An OIDC ID token typically contains claims such as issuer, subject, audience, issued-at time, and expiration time. The cloud provider verifies the signature, issuer, audience, and trust conditions before allowing the token to be exchanged for session credentials or to impersonate a service identity.

A token proving which repository a pipeline originated from does not mean the pipeline is allowed to do everything. Actual permissions are still governed by roles, policies, and constraints on the target platform.

## 2. Risks of Long-Lived Credentials

Long-lived access keys are convenient for starting automation, but they expand the risk surface:

- Keys can remain in repositories, `.env` files, pipeline variables, or backups.
- A single key leak can enable access long after a pipeline finishes.
- Multiple teams may share a single key, making it hard to attribute who performed an action.
- Rotating keys requires updating multiple systems and can cause outages.
- Keys can accidentally appear in logs, debug output, plan artifacts, or state.
- Revoking a shared key can disrupt multiple workloads at once.

Short-lived credentials reduce the time window during which an exposed credential remains usable. However, short lifetimes do not replace least privilege, token source controls, and activity monitoring. A stolen token can still be abused while it remains valid.

If legacy systems require long-lived keys, restrict permissions, store them in a secret manager, rotate them on schedule, never share them across environments, and establish a revocation process for suspected exposure. Plan to migrate to federation where supported by the platform.

## 3. Lifecycle of Short-Lived Credentials

A typical identity federation flow:

1. A user or workload starts a defined process, such as a deployment job from an authorized branch.
2. The IdP authenticates the process and issues a signed token with an expiration and appropriate claims.
3. The process sends the token to the federation service or cloud Security Token Service.
4. The cloud verifies the issuer, audience, subject, signature, expiration, and trust policy.
5. If conditions pass, the cloud issues temporary credentials or allows impersonating a role/service account.
6. IaC uses the temporary credentials to call APIs and perform authorized operations.
7. When the session expires, the SDK or tool acquires a new session via the configured mechanism; if it cannot refresh, subsequent operations must re-authenticate.

~~~mermaid
sequenceDiagram
    participant W as Pipeline / Workload
    participant I as Identity Provider
    participant F as Federation / STS
    participant C as Cloud API
    W->>I: Request ID token
    I-->>W: Token with issuer, subject, audience, expiry
    W->>F: Exchange token for access
    F->>F: Verify signature and trust conditions
    F-->>W: Temporary credentials / session
    W->>C: Call API with session credentials
    C-->>W: Result per role policy
~~~

Temporary credentials typically consist of a temporary access key, corresponding secret, and a session token or equivalent access token depending on the platform. They have a finite lifetime and are bound to a specific identity/role. Never write them into source code, outputs, state, artifacts, or logs.

## 4. Identity Federation Using OIDC for CI/CD

OpenID Connect (OIDC) is an identity layer built on OAuth 2.0. In CI/CD, a runner can request the CI platform's IdP to issue an ID token for a job. The cloud provider is configured to trust that issuer and accept only claims matching a trust policy.

Claims to pay attention to:

- **iss (issuer):** the IdP that issued the token.
- **sub (subject):** the specific identity or context, such as repository, branch, environment, or workload.
- **aud (audience):** the intended recipient of the token; prevents token misuse across targets.
- **exp (expiration):** when the token expires.
- **iat (issued at):** when the token was issued.
- **nbf (not before):** when the token becomes valid if provided.

Trust policies should specifically constrain issuer, audience, and subject. Never trust every repository or every branch in an organization if only one production deployment pipeline needs access. The broader the conditions, the more jobs can attempt to assume the role.

### Example Flow: GitHub Actions and AWS

A job can request an OIDC token and use an authentication action to obtain an AWS role:

~~~yaml
name: Deploy infrastructure

on:
  push:
    branches:
      - main

permissions:
  contents: read
  id-token: write

jobs:
  deploy:
    environment: production
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Obtain temporary AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::123456789012:role/iac-production-deploy
          aws-region: ap-southeast-1
          role-session-name: iac-pipeline-run

      - name: Verify caller identity
        run: aws sts get-caller-identity

      - name: Plan infrastructure
        run: terraform plan
~~~

This example illustrates the mechanism; in strictly protected pipelines, pin third-party actions to reviewed commit SHAs rather than relying solely on mutable tags. The job is granted permission to request an ID token via `id-token: write`. The action fetches the token from GitHub and exchanges it for session credentials through AWS STS.

The AWS IAM role's trust relationship must trust the corresponding OIDC provider and restrict audience and subject. Illustrative policy example:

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
          "token.actions.githubusercontent.com:sub": "repo:ORG/REPO:environment:production"
        }
      }
    }
  ]
}
~~~

Account, organization, and repository values here are placeholders. The actual subject depends on how the workflow is triggered; a job using a GitHub Environment has a different subject than one bound only to a branch. Inspect actual claims and configure the exact string rather than blindly copying example conditions.

The trusted role also needs a permission policy defining which resources and actions the pipeline may perform. The trust policy answers "who can assume the role"; the permission policy answers "what can that role do".

## 5. Workload Identity Federation Across Clouds

Cloud platforms have different names and configurations, yet share the goal of using an identity from an IdP instead of long-lived service keys.

| Platform | Common Mechanism | Result |
|---|---|---|
| AWS | IAM OIDC provider and STS AssumeRoleWithWebIdentity | Session credentials tied to an IAM role |
| Microsoft Azure | Workload identity federation with Microsoft Entra ID | Token to sign in as a service principal or managed identity per federated configuration |
| Google Cloud | Workload Identity Federation and service account impersonation | Short-lived tokens or credentials representing a service account |

### Microsoft Azure

In Azure, a federated identity credential links an external IdP's issuer and subject to an application registration or managed identity. The CI job uses the OIDC token to sign in via federation, then accesses resources according to granted role assignments.

Values such as tenant ID, client ID, and subscription ID are generally identifiers, not secrets. The secrets that must be protected are the tokens and credentials granting access. Do not place long-lived client secrets into pipelines when workload identity federation can be used.

Subjects should be restricted by repository, branch, or environment as appropriate. Role assignments should be scoped to the required resource group or resource rather than granting subscription-wide administrative privileges.

### Google Cloud

Google Cloud Workload Identity Federation lets external workloads exchange tokens from a trusted IdP to receive Google Cloud access. Teams configure a workload identity pool and provider, map claims to attributes, and set attribute conditions to accept only authorized workloads.

Federated principals can be granted direct access to resources or allowed to impersonate a service account. If using a service account, restrict who can impersonate it and grant only necessary roles to that service account.

### AWS

An AWS IAM OIDC provider trusts an external issuer. The role trust policy specifies the audience and subject permitted to call `AssumeRoleWithWebIdentity`. STS issues session credentials governed by the role's permission policy and corresponding session limits.

Across all three platforms, manage two layers separately: identity trust configuration and resource permissions. An overly broad trust policy can allow unintended workloads to assume the role; an overly broad permission policy increases blast radius if the role is abused.

## 6. Identity Federation for Workloads in Kubernetes

Applications running in Kubernetes sometimes need to call cloud APIs to read secrets, write objects, fetch configuration, or manage services. Older approaches often placed long-lived access keys into a Kubernetes Secret and mounted them into Pods. If the cluster, namespace, or Pod is compromised, the key can be extracted and used outside the cluster.

Workload identity binds a Kubernetes identity to a cloud identity:

- AWS EKS can use IAM Roles for Service Accounts (IRSA) or EKS Pod Identity depending on architecture.
- Google Kubernetes Engine supports Workload Identity Federation for workloads.
- Azure Kubernetes Service supports Microsoft Entra Workload ID.

General flow:

1. The Pod runs with a designated Kubernetes ServiceAccount.
2. Kubernetes or the integration layer issues a projected token to the workload.
3. The cloud provider verifies the token and maps the ServiceAccount to a cloud role or service account.
4. The workload receives short-lived credentials and calls APIs according to granted permissions.

Example Kubernetes manifest specifying a ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-worker
  namespace: production
~~~

The cloud identity is linked via platform-specific configuration, such as annotations or trust mappings. The manifest above does not grant cloud permissions on its own; corresponding federation, role bindings, and permission policies must be configured.

Create separate identities for individual workloads or groups sharing the same permission needs. Avoid using a single overly permissive ServiceAccount for all Pods in a namespace. Also control who can create Pods or modify ServiceAccounts, as permission to create workloads can indirectly allow using linked identities.

## 7. Authentication for Operators

Developers and operators should also use federated identities instead of personal long-lived access keys:

- Sign in through the organization's SSO or identity center.
- Enable MFA per policy.
- Assume temporary roles scoped by task and environment.
- Use CLI profiles or credential processes to obtain and refresh sessions via platform mechanisms.
- Separate read/plan permissions from apply or administrative permissions.
- Use dedicated break-glass accounts with strict controls and auditing for emergency access.

For example, an engineer can sign in via AWS IAM Identity Center using the CLI, then run Terraform with temporary credentials from that profile. With Azure CLI or Google Cloud CLI, users can authenticate via organizational accounts and use short-lived tokens. Sign-in methods and session durations depend on organizational configuration.

Never share session tokens between users. Do not store tokens in shell history, committed configuration files, or shared guides.

## 8. Configuring Terraform to Use Federated Identities

Terraform can obtain credentials through standard SDK/provider authentication chains, such as environment variables, login profiles, web identity tokens, or role assumption. Configuration depends on the provider and backend.

Example AWS provider assuming a target role:

~~~hcl
variable "aws_region" {
  type = string
}

variable "deployment_role_arn" {
  type = string
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
~~~

In a pipeline, the runner identity can be federated via OIDC to obtain temporary source credentials; the provider then assumes the deployment role per configuration. The role ARN and region are configuration details, not secrets. Tokens and session credentials must be provided through the authentication mechanism, never put into Terraform variables or `.tfvars` files.

With the AWS SDK, web identity can often be configured via environment variables such as `AWS_ROLE_ARN` and `AWS_WEB_IDENTITY_TOKEN_FILE` when the runner or action creates an appropriate token file. The provider uses the SDK to exchange the token for session credentials. Exact implementation must match provider, SDK, and CI environment versions.

### Backend and Provider Are Two Separate Authentication Paths

The Terraform backend is initialized during the `init` stage, before configuration providers are used to manage resources. Therefore:

- Credentials for reading/writing the state backend must be configured separately according to backend-supported mechanisms.
- Credentials for resource management providers are configured according to their respective providers and SDKs.
- Do not assume that if a provider assumes a role, the backend automatically uses the same role.
- Do not assume Terraform variables or outputs can be used to configure the backend.

For example, an S3 backend requires permissions to read/write the state object and may require state locking permissions depending on the backend mechanism used. The IAM role for the provider may need permissions to create VPCs or servers. The two permission sets may differ and should be designed separately if the workflow supports it.

## 9. Designing Strict Trust Policies

Federation shifts part of the security boundary to the trust relationship between the IdP and the cloud. Constrain identity conditions specifically:

- Trust only exact issuers with HTTPS and valid metadata/JWKS.
- Verify the audience matches the token-receiving service.
- Restrict the subject by repository, branch, environment, namespace, or ServiceAccount.
- Prefer exact match conditions over broad wildcards.
- Separate roles for development, staging, and production.
- Require approvals or protected environments before production deployment jobs.
- Review claim mappings and attribute conditions whenever repository or pipeline structures change.
- Revoke federation providers or trust mappings when an IdP, repository, or workload is no longer trusted.

Do not check only the repository name if the same repository has branches with different trust levels. For example, jobs triggered from fork pull requests should not receive production roles. For workflows using environments, protect permissions to modify environments and control who can approve deployments.

## 10. Least Privilege and Role Separation

After successful authentication, the role or service account requires least privilege:

| Role | Typical Required Permissions | Restrictions to Apply |
|---|---|---|
| Validate/lint | Read repository and necessary dependencies | No permissions to modify cloud resources |
| Plan | Read resources, read state, and generate plans | Restrict write/delete permissions; may need API read access for refresh |
| Apply | Create or update resources within deployment scope | Grant only for target environment and required resources |
| Cleanup test | Delete test resources created by the run | Restrict by test account, tag, or namespace |
| Workload runtime | Call APIs required for application function | Do not grant infrastructure deployment permissions unless needed |

Plan does not always need strictly read-only permissions: some providers or workflows may need additional permissions to read metadata or query services. Check actual permissions for each provider and restrict by appropriate resource/action.

Separate roles can be used for plan and apply. If using the same role, ensure the pipeline executes apply only after the plan has been reviewed and approved per process. For production, the apply identity should be restricted to protected branches/environments and audited.

## 11. Expiration, Token Refresh, and Authentication Failures

Temporary credentials have an expiration time. Pipelines or workloads must complete operations within the session duration or be able to obtain fresh credentials via a supported mechanism.

Common scenarios:

- The IdP token expired before being exchanged for a session.
- The cloud session expired mid-way through a long deployment.
- The runner no longer has the token file or cannot reach the token endpoint.
- Audience or subject does not match the trust policy.
- System clock skew causes the token to be treated as not yet valid or expired.
- Role trust is valid, but the permission policy lacks resource permissions.
- The source credential can assume the role, but the target role or trust relationship was changed.

When troubleshooting failures:

1. Identify whether the failure occurred at obtaining the ID token, exchanging the token, assuming the role, or calling the resource API.
2. Inspect issuer, audience, subject, and token expiration without printing the full token to logs.
3. Verify the role trust policy and permission policy separately.
4. Check whether the runner has permission to request tokens and reach the federation endpoint.
5. Check session duration and the SDK's ability to refresh credentials.
6. If the session expired, re-authenticate and generate a new plan if state may have changed.

Do not solve failures by extending token lifetimes indefinitely or switching to broad long-lived keys. Identify the root cause in trust, claims, permissions, and refresh mechanisms.

## 12. Protecting Tokens and Sessions in Pipelines

Short-lived tokens are still secrets while valid. Practices to enforce:

- Never print JWTs, access keys, secret keys, or session tokens to logs.
- Never store tokens in shared artifacts or caches.
- Restrict runner access and isolate jobs running untrusted code.
- Prevent pull requests from forks from accessing secrets or sensitive deployment roles.
- Use reviewed actions/plugins and pin versions or commits.
- Avoid sharing workspaces or filesystems across jobs of differing trust levels when avoidable.
- Use session names or source identities to trace pipelines, commits, and runs.
- Revoke trust or roles when a repository, runner, or workload is compromised.

If a token is exposed, identify its issuer, subject, audience, expiration, and assumable roles. Revoke or disable the trust mapping when necessary, restrict role policies, inspect audit logs, and investigate actions taken. Imminent token expiration does not replace incident investigation.

## 13. Logging and Auditing Activity

Federated identities make audit logs clearer about which workload or pipeline performed an action. Set session names or source identities with traceable metadata such as:

- Repository and workflow name.
- Commit or release ID.
- Pipeline run ID.
- Deployment environment.
- Workload name or Kubernetes ServiceAccount.

Avoid putting sensitive data or tokens into session names. Logs such as AWS CloudTrail, Azure Activity Log, and Google Cloud Audit Logs can record role assumptions and subsequent API operations. Correlate federation events with resource actions to investigate the entire chain.

Review periodically:

- Which roles are no longer used?
- Do trust policies contain wildcards or overly broad subjects?
- Do roles hold permissions exceeding pipeline needs?
- Are any identities shared between production and non-production?
- Are there role assumptions outside expected branches, repositories, or workloads?
- Do session names and audit logs contain enough data for traceability?

## 14. Example IaC Deployment Architecture Using Federation

A CI/CD workflow can be structured as follows:

~~~mermaid
flowchart TD
    A["Commit to protected branch"] --> B["CI runner"]
    B --> C["IdP issues OIDC token"]
    C --> D["Cloud verifies issuer, audience, subject"]
    D --> E["Issues short-lived session"]
    E --> F["Terraform init: backend identity"]
    E --> G["Terraform provider: deployment role"]
    F --> H["Read / write state per backend permissions"]
    G --> I["Plan and apply per permission policy"]
    I --> J["Cloud audit logs"]
~~~

In this architecture, the CI runner stores no long-lived cloud access keys. The trust policy limits which repositories and environments can assume the role. The backend has separate state access permissions; the provider has resource management permissions. Plans are reviewed before apply, and audit logs record sessions along with operations.

If the runner needs two different roles for backend and provider, explicitly configure each component's authentication path. A single role with separated permissions can be used per organizational design, but avoid merging broad permissions merely to reduce configuration steps.

## 15. Roadmap for Migrating from Long-Lived Keys to Federation

Migration should be executed workload by workload:

1. **Inventory:** identify pipelines, users, and workloads currently using long-lived access keys or secrets.
2. **Determine current permissions:** record the exact APIs, resources, and actions each identity needs.
3. **Create trust providers:** configure issuer, audience, and claim mappings for the chosen IdP.
4. **Create dedicated roles:** build strict trust policies and least-privilege permission policies per environment.
5. **Test:** run test pipelines or workloads, verifying the assumed identity and API operations.
6. **Cut over:** switch credential acquisition in the pipeline; remove long-lived keys from runtime configurations.
7. **Monitor:** inspect audit logs, expiration errors, missing permissions, and unexpected activity.
8. **Revoke:** disable old access keys after confirming no consumers still depend on them.
9. **Audit periodically:** check trust policies, roles, lifetimes, and unused identities.

Do not delete old keys before knowing which pipelines still depend on them, nor leave old keys with broad permissions active after successful migration. Transition periods must have clear deadlines and owners.

## 16. Principles for Using Short-Lived Credentials

- Prefer OIDC/SAML federation or platform-supported workload identity mechanisms.
- Distinguish ID tokens, access tokens, and temporary cloud credentials.
- Constrain trust by issuer, audience, subject, repository, branch, environment, or workload.
- Separate trust policies from permission policies; valid authentication does not imply broad authorization.
- Use separate roles/service accounts by environment and responsibility.
- Configure Terraform backend and provider authentication paths individually.
- Never store tokens or session credentials in source code, state, outputs, artifacts, or logs.
- Ensure SDKs can refresh sessions or pipelines can re-authenticate when required.
- Tag sessions with traceable metadata and monitor via audit logs.
- Migrate and revoke long-lived keys on a controlled schedule.

Short-lived credentials combined with identity federation enable IaC and CI/CD to access the cloud without distributing long-lived keys to every process. When trust policies are tightly constrained, roles enforce least privilege, and activity is thoroughly logged, teams reduce credential exposure risk and maintain clear visibility into which identities are authorized to modify infrastructure.
