# Restricting OIDC Trust Relationships by Repository and Environment

**OpenID Connect (OIDC)** enables a **Bitbucket Pipelines** step to prove its identity to an external system to obtain **short-lived** access instead of storing long-lived cloud access keys in repository variables or runner hosts. However, **enabling OIDC does not automatically restrict permissions**: if a cloud IAM role accepts every token issued by an entire workspace's OIDC provider, a pipeline in another repository can request the permissions that role grants. Similarly, if restricted only by repository, a step intended for testing might be allowed to assume a production deployment role when **deployment environment** checks are missing.

This lesson belongs to the **Deployment** chapter of the **`COLLABORATION_BITBUCKET`** module. Within collaborative workflows across workspaces, Git repositories, permissions, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, self-hosted runners, and security, the goal is to design **OIDC trust relationships scoped to the exact repository and deployment environment**, upholding the *principle of least privilege* and verifying denied-access test cases.

> **Scope:** Focused on **Bitbucket Cloud Pipelines OIDC** using **AWS IAM/STS** as the concrete example. GCP Workload Identity Federation, Vault JWT auth, and other resource servers use their own claim mapping mechanisms; do not copy AWS IAM JSON into other products. All account IDs, workspaces, UUIDs, buckets, and roles in this lesson are **illustrative** data, not configurations ready for verbatim use. Granting production deployment permissions must follow organizational approvals and policies.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe the flow in which Bitbucket Pipelines creates an OIDC ID token and a resource server verifies it and issues temporary credentials.
2. Distinguish **issuer**, **audience**, **subject**, **repository UUID**, **deployment environment UUID**, **step UUID**, and **branch name**.
3. Explain why an AWS IAM role trusting a workspace-level OIDC provider is **not enough** to restrict access to a single repository.
4. Design a trust policy allowing **only one specific repository** to use a staging or production role.
5. Narrow the policy one step further: the production role accepts tokens only from the **production deployment environment** identified by UUID.
6. Distinguish **role trust policy** (who may assume the role) from **role permission policy** (what is allowed once assumed).
7. Write `bitbucket-pipelines.yml` with `oidc: true`, `deployment`, and short-lived credential handling.
8. Understand the limits of `sub` constraints: this policy **does not by itself prove a PR was reviewed**, a branch is protected, or an artifact was tested.
9. Test positive/negative cases, handle `AccessDenied`, token expiration, and UUID/environment updates.
10. Protect runners, secrets, pipeline logs, and artifacts during deployment.

## 2. What Problem Does OIDC Solve in CI/CD?

### 2.1. Before OIDC: Static Credentials

The traditional approach commonly used:

~~~text
Bitbucket Pipelines variable:
  AWS_ACCESS_KEY_ID
  AWS_SECRET_ACCESS_KEY

Pipelines step --> uses keys --> AWS API
~~~

Problems:
- Keys can persist for months and require manual rotation.
- If repo variables are exposed to multiple steps, modified PR scripts or dependencies can try reading them.
- Runners or logs may accidentally capture credentials.
- A broadly scoped key is hard to bind to a specific run, repository, and environment.
- Revoking a leaked key can disrupt multiple pipelines sharing it.

### 2.2. With OIDC: Workload Identity Authentication

~~~mermaid
sequenceDiagram
    participant P as "Bitbucket Pipelines step"
    participant O as "Bitbucket OIDC IdP"
    participant S as "AWS STS / Resource server"
    participant A as "AWS Resource"
    O->>P: "ID token for step (JWT)"
    P->>S: "AssumeRoleWithWebIdentity + ID token"
    S->>S: "Verify signature, iss, aud, sub, exp"
    alt "Correct repository + environment"
        S-->>P: "Temporary role credentials"
        P->>A: "Call API within role permissions"
        A-->>P: "Operation result"
    else "Wrong trust boundary"
        S-->>P: "AccessDenied / InvalidIdentityToken"
    end
~~~

Key steps:
1. A pipeline step configured for OIDC receives an **ID token** issued by Bitbucket.
2. The token is a **signed JWT** containing claims describing issuer, audience, subject, timestamps, and context.
3. AWS IAM already has the **Bitbucket OIDC provider** registered with the matching Identity provider URL and Audience.
4. The step calls **AWS STS AssumeRoleWithWebIdentity**; AWS validates the token and trust relationship.
5. If **all trust policy conditions** match, AWS issues temporary IAM role credentials.
6. Those credentials carry only the permissions granted to the IAM role, which can be restricted to specific resources and actions.
7. Credentials expire with the role session; no long-lived AWS access keys need to be stored in Bitbucket.

**OIDC is an identity proof mechanism, not an automatic authorization mechanism.** The external server decides which repository/environment tokens may exchange for which permissions.

Source: [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/).

## 3. Distinguishing Issuer, Audience, Subject, and UUIDs

### 3.1. Common ID Token Claims

Abbreviated illustrative JWT payload; all UUIDs are mocked:

~~~json
{
  "iss": "https://api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc",
  "aud": "ari:cloud:bitbucket::workspace/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  "sub": "{11111111-1111-4111-8111-111111111111}:{22222222-2222-4222-8222-222222222222}:{33333333-3333-4333-8333-333333333333}",
  "repositoryUuid": "{11111111-1111-4111-8111-111111111111}",
  "workspaceUuid": "{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa}",
  "deploymentEnvironment": "production",
  "branchName": "main",
  "stepUuid": "{33333333-3333-4333-8333-333333333333}",
  "pipelineUuid": "{44444444-4444-4444-8444-444444444444}",
  "iat": 1700000000,
  "exp": 1700001800
}
~~~

This is an **illustrative payload** for learning syntax, not a real token. `iat`/`exp` values only illustrate timestamps, not the current time. **Do not** create real tokens by copying this JSON: JWT signatures are issued by Bitbucket's OIDC provider and verified by the resource server.

| Claim | Meaning | Role in Trust |
| --- | --- | --- |
| **`iss`** | OIDC issuer address of the Bitbucket workspace. | Registers the right Identity provider on the resource server. |
| **`aud`** | Audience the token targets. | Must match the audience accepted by the provider/resource server. |
| **`sub`** | Step subject, constructed by Bitbucket from repository and optionally environment UUID and step UUID. | **Primary key** to scope an AWS role by repository and environment. |
| **`repositoryUuid`** | Bitbucket's stable repository UUID. | Identifies the repo; placed at the start of `sub`. |
| **`workspaceUuid`** | Workspace UUID. | Identifies issuer/audience scope. |
| **`deploymentEnvironment`** | Deployment environment name such as `production`. | Useful for inspection, but **does not replace UUID in `sub`** in the sample AWS policy. |
| **`branchName`** | Branch name associated with the step. | Not available by default as an AWS IAM condition key. |
| **`stepUuid`** | Step-specific UUID. | Final segment of `sub`; changes between steps. |
| **`pipelineUuid`** | Pipeline run UUID. | Audit/correlation, not the environment boundary in sample policies. |
| **`iat` / `exp`** | ID token issue/expiration timestamps. | Resource server must validate time bounds. |

**Do not use repository name or environment name as the sole identifier when policies require UUIDs.** Names can change, collide, or appear in other contexts. UUIDs and issuer/audience provide stable anchors, though **UUIDs must still be copied from the exact Bitbucket UI** rather than guessed.

### 3.2. Shape of `sub`

Per Atlassian documentation for AWS, `sub` follows the pattern:

~~~text
{REPOSITORY_UUID}[:{ENVIRONMENT_UUID}]:{STEP_UUID}
~~~

Square brackets indicate the **environment UUID segment is optional**—they are **not** literal characters in the JWT.

Two cases:

~~~text
# Regular step (not tied to a deployment environment):
{REPO_UUID}:{STEP_UUID}

# Step tied to a deployment environment:
{REPO_UUID}:{ENVIRONMENT_UUID}:{STEP_UUID}
~~~

Examples:

~~~text
# Non-deployment PR lint:
{11111111-1111-4111-8111-111111111111}:{33333333-3333-4333-8333-333333333333}

# Production deployment:
{11111111-1111-4111-8111-111111111111}:{22222222-2222-4222-8222-222222222222}:{33333333-3333-4333-8333-333333333333}
~~~

It is this **middle environment UUID segment** that distinguishes a production deployment step from an ordinary build step or a staging deployment.

Source: [Atlassian — Deploy on AWS using Bitbucket Pipelines OpenID Connect, Using claims](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/).

### 3.3. Why Not Lock to a Single Step UUID?

Step UUIDs can differ across subsequent runs. If a role trust policy requires the exact step UUID of the first run, valid future pipeline runs would be denied. Therefore, AWS examples use:

~~~text
{REPO_UUID}:{ENVIRONMENT_UUID}:*
~~~

Where:
- **Repo UUID must match exactly**.
- **Environment UUID must match exactly**.
- The `*` wildcards only the trailing **step UUID**.

This is an **intentional relaxation**, not "any repository or any environment is allowed". Still, multiple valid steps in the **same repository and same deployment environment** can match; hence you must protect who can author/trigger deployment steps in Bitbucket.

## 4. Defining a Secure OIDC Trust Relationship

### 4.1. Decisions to Answer Before Configuring

| Question | Payments Team Example | Significance |
| --- | --- | --- |
| Which token source is trusted? | Bitbucket OIDC provider of `acme-engineering`. | Selects `iss` for the right workspace. |
| Who is the token intended for? | Audience provided by Bitbucket for the workspace. | Selects matching `aud`. |
| Which repo may deploy? | Repository `payments-api` with UUID `{1111...}`. | Locks the first part of `sub`. |
| Which environment? | Deployment `production` with UUID `{2222...}`. | Locks the middle part of `sub`. |
| Which step? | Any permitted step in the right deployment environment. | Wildcards only the trailing step UUID. |
| What is allowed? | Write artifacts to the designated release bucket/prefix or call the designated deployment API. | Uses a separate **role permission policy**. |
| Who can trigger? | Approved release group, protected branch. | Uses Bitbucket deployment permissions, branch policies, and review processes. |

**Never rely solely on "the role belongs to our company AWS account" as a security control.** You must restrict both **who can assume the role** and **what permissions the role can exercise**.

### 4.2. Three Levels of Trust Policy

| Level | Conditions | Remaining Risk |
| --- | --- | --- |
| **L0 — OIDC Provider/Audience only** | Trusts workspace issuer and audience. | Any repo in the workspace can assume the role. |
| **L1 — Provider + repo UUID** | `sub` starts with repo UUID. | Build/test steps in the same repo can assume the role, even non-deployment steps. |
| **L2 — Provider + repo UUID + environment UUID** | `sub` matches `{REPO}:{ENV}:*`. | Only steps attached to the exact environment match, yet **still does not guarantee** branch/PR/approvals or trustworthy script content. |

**L2 is the core configuration of this lesson.** It sharply shrinks the attack surface compared to L0/L1, yet **still requires** protecting deployment environments and Git workflows.

## 5. Step 1 — Retrieve Issuer, Audience, and UUIDs from Bitbucket

### 5.1. Preparation in Bitbucket Cloud

1. Sign in to the repository with appropriate admin permissions.
2. Open **Repository settings → Pipelines → OpenID Connect** (menu labels may vary slightly across UI updates).
3. Copy **Identity provider URL** and **Audience** from the UI; do not guess strings from workspace names.
4. Under **Example payload / Deployment environments**, obtain the **repository UUID** and select environment `production` to obtain the **deployment environment UUID**.
5. Record **workspace**, **repository slug**, **repository UUID**, **environment name**, and **environment UUID** in internal configuration records.
6. Verify the `production` environment is the right governed object and not confused with `staging` or `testing`.
7. If the environment does not exist yet, create it and configure proper permissions before granting IAM access.

**Note:** API/UI may display UUIDs enclosed in `{ }`. In Atlassian's `sub` examples, they appear with curly braces intact. When placing them in IAM conditions, use the exact string format from real tokens/current docs—do not strip braces or truncate UUIDs.

### 5.2. Sample Configuration Record

~~~yaml
# ILLUSTRATIVE record, not a file to import into Bitbucket or AWS.
owner: payments-platform
bitbucket:
  workspace: acme-engineering
  repository: payments-api
  issuer: https://api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc
  audience: ari:cloud:bitbucket::workspace/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
  repository_uuid: "{11111111-1111-4111-8111-111111111111}"
  environment_name: production
  environment_uuid: "{22222222-2222-4222-8222-222222222222}"
aws:
  account: "123456789012"
  role: payments-production-deployer
  allow_only_repository_and_environment: true
review:
  owner: security-and-platform
  requires_deployment_permission: true
  protected_branch: main
~~~

Never store **real OIDC tokens, access tokens, secrets, or AWS session credentials** in configuration records. Issuer/audience/UUIDs are configuration metadata, though infrastructure details should still not be exposed publicly unnecessarily.

## 6. Step 2 — Register the OIDC Identity Provider in AWS

On an **authorized** AWS account:

1. Go to **IAM → Identity providers → Add provider**.
2. Select **OpenID Connect**.
3. Paste the exact **Provider URL** obtained from Bitbucket in Step 1.
4. Paste the **Audience** provided by Bitbucket. If using a custom audience, configure it consistently on both sides and check IAM audience support.
5. Create the provider; verify the AWS identifier matches the issuer (without the `https://` prefix in the provider ARN).
6. Create an **IAM role** trusting **Web identity** with this provider.
7. Before granting production permissions, apply the **repo + environment** trust policy as shown next.

Example provider ARN using mock data:

~~~text
arn:aws:iam::123456789012:oidc-provider/api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc
~~~

**Do not create duplicate OIDC providers just while troubleshooting**; maintaining multiple providers for the same purpose invites misconfigured trust. The creator must understand IAM and hold appropriate AWS authority. This operation should be reviewed or deployed via approved IaC.

### 6.1. Three Values That Must Match

- Issuer in JWT: the real HTTPS URL of the Bitbucket provider.
- Provider ARN in AWS: describes the exact registered identity provider.
- Audience in role trust policy: matches the `aud` claim accepted by AWS.

If any of the three fails to match, assuming the role can fail even when repository and environment UUIDs are right.

## 7. Step 3 — AWS Trust Policy Restricted by Repository and Environment

### 7.1. Sample Policy with Both `aud` and `sub`

The AWS IAM role trust policy below is **a structural template only**; UUIDs and account ID are mocked. Before using, replace **every** value with real data and test in a non-production account.

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc:aud": "ari:cloud:bitbucket::workspace/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        },
        "StringLike": {
          "api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc:sub": "{11111111-1111-4111-8111-111111111111}:{22222222-2222-4222-8222-222222222222}:*"
        }
      }
    }
  ]
}
~~~

Explanation:

| Component | Value | Why it is needed |
| --- | --- | --- |
| `Principal.Federated` | Bitbucket OIDC provider ARN in the right AWS account. | Only tokens from the trusted provider are evaluated further. |
| `Action` | `sts:AssumeRoleWithWebIdentity`. | Allows exchanging a web identity token for role credentials when conditions match. |
| `StringEquals(...:aud)` | Bitbucket provider's audience. | Prevents accepting tokens meant for another target. |
| `StringLike(...:sub)` | `{repoUuid}:{environmentUuid}:*`. | Accepts only steps in the **exact repo and deployment environment**. |
| Wildcard `*` | Trailing step UUID. | Allows multiple valid runs without expanding repo/environment scope. |

This is a **role trust relationship**, not a role permission policy. The trust policy **does not require** full AWS admin privileges to deploy an artifact.

**Risks avoided:** Using only `StringLike ...:sub = "{repoUuid}:*"` lets tokens from **non-deployment steps** or other deployment environments in the same repo match. Checking only issuer/audience lets **other repositories in the workspace** request the role.

### 7.2. Repository-Only Trust Policy (for Comparison)

For a **read-only test role** with no production access, a team might use a repo-only condition:

~~~json
{
  "StringLike": {
    "api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc:sub": "{11111111-1111-4111-8111-111111111111}:*"
  }
}
~~~

This is a **`Condition` fragment**, **not a complete IAM document**. It permits both `{REPO}:{STEP}` and `{REPO}:{ENV}:{STEP}` subjects. Do not use repo-only conditions for production permissions when the organization needs to separate staging and production.

### 7.3. Why Not Use `repositoryUuid` and `deploymentEnvironment` as Arbitrary IAM Keys?

Bitbucket JWTs include claims like `repositoryUuid`, `branchName`, and `deploymentEnvironment`. However, AWS IAM **does not guarantee that arbitrary custom JWT claims are mapped into condition keys** for trust policies. Atlassian specifically encodes repository UUID and environment UUID into `sub` to leverage OIDC condition keys supported by AWS.

Therefore, **do not invent keys like**:

~~~text
api.bitbucket.org/.../oidc:repositoryUuid
api.bitbucket.org/.../oidc:deploymentEnvironment
api.bitbucket.org/.../oidc:branchName
~~~

inside an IAM policy and assume they are enforced. If you need branch-level enforcement, use **Bitbucket branch restrictions + deployment permissions** or a broker designed to verify full JWT claims in a compatible way. Never rely on AWS evaluating claims it has not documented support for.

Sources: [Atlassian — Deploy on AWS using Bitbucket Pipelines OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/), [AWS — IAM and STS condition context keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_iam-condition-keys.html).

## 8. Step 4 — Role Permission Policy Must Restrict Resources

Even a strict trust policy is dangerous if the IAM role has `AdministratorAccess`. Once STS allows assuming the role, any action permitted to that role can be called for the session duration.

### 8.1. Least-Privilege Example

Suppose deployment needs **write-only** access for verified packages to a specific S3 prefix:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "WriteApprovedReleaseObjects",
      "Effect": "Allow",
      "Action": [
        "s3:PutObject"
      ],
      "Resource": [
        "arn:aws:s3:::payments-release-example/releases/payments-api/*"
      ]
    }
  ]
}
~~~

This only illustrates **object upload** permissions. Real deployments to ECS, EKS, Lambda, or other services require different actions; scope by workload, account, resource tags, KMS, IAM PassRole, and related policies. Never add `"*": "*"` wildcards to "fix" `AccessDenied`.

### 8.2. Two Mandatory Control Layers

~~~text
OIDC TRUST POLICY                ROLE PERMISSION POLICY
Who can AssumeRole?              Once assumed, what can it do?
- exact issuer                   - specific service/actions
- exact audience                 - specific resource ARNs
- exact repo UUID                - conditions/time/resource tags
- exact env UUID                 - no default admin
            \                  /
             \                /
              Temporary role session
~~~

Also account for **permission boundaries, SCPs, resource policies, and explicit denies** in AWS if using AWS Organizations. Successfully assuming a role does not guarantee subsequent AWS calls will succeed.

## 9. Step 5 — Enabling OIDC on the Right Deployment Step

### 9.1. Illustrative Pipeline with Staging and Production

~~~yaml
# LEARNING TEMPLATE: scripts are project-authored files.
# Production image should pin an approved digest instead of a floating tag.
image: amazon/aws-cli:2

pipelines:
  pull-requests:
    '**':
      - step:
          name: PR validation (no production OIDC)
          script:
            - ./scripts/ci/validate-pr.sh

  branches:
    main:
      - step:
          name: Build and test
          script:
            - ./scripts/ci/build-and-test.sh
          artifacts:
            - "dist/**"
      - step:
          name: Deploy to staging
          deployment: staging
          oidc: true
          script:
            - ./scripts/ci/deploy-staging.sh

  custom:
    release-production:
      - step:
          name: Deploy approved artifact to production
          deployment: production
          oidc: true
          trigger: manual
          script:
            - test "$BITBUCKET_BRANCH" = "main"
            - ./scripts/ci/deploy-production.sh
~~~

**Conditions that must be enforced outside YAML:**

1. `deployment: production` must point to the exact **Bitbucket deployment environment** whose UUID is in the AWS trust policy.
2. `staging` and `production` must use **two distinct AWS roles/permission sets**, each trusting only its own environment UUID.
3. The repository must have **branch restrictions**, code review, and merge checks actively enforced.
4. Restrict who can execute production deployments via **deployment permissions** if your plan supports it; custom deployment permissions belong to Bitbucket Cloud **Premium**.
5. The production step must run only against an approved revision/artifact. `test "$BITBUCKET_BRANCH" = "main"` is only **defense-in-depth inside the script** and can be bypassed if an author can edit the script.
6. The scripts and `dist/**` directory are examples. The config works only once the repository provides valid scripts verifying artifacts from the same commit.
7. Production deployments must have organizational review/approval mechanisms rather than relying solely on `trigger: manual`.

**Syntax note:** `trigger: manual` marks a manually triggered step in Pipelines; exact interactions between custom pipelines and manual steps should be verified against current configuration. Never treat "manual" as an IAM check or automatic security approval.

### 9.2. Why Declare `oidc: true` Explicitly?

Setting `oidc: true` on a step tells Bitbucket to issue an ID token for that step. Variable:

~~~text
BITBUCKET_STEP_OIDC_TOKEN
~~~

holds the OIDC token used to connect to resource servers. For steps that do not need cloud identity, **do not enable OIDC needlessly**. This reduces the surface area where scripts could attempt to request cloud roles.

In a step with `deployment: production`, the subject includes the matching environment UUID segment. In a step without a deployment environment, do not assume the token has the same three-part subject. When production policy requires repo + env, non-deployment steps must be denied.

Sources: [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/), [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 10. Step 6 — Using AWS STS with Short-Lived Tokens

### 10.1. Letting AWS CLI/SDK Consume Web Identity Automatically

AWS CLI can read `AWS_ROLE_ARN` and `AWS_WEB_IDENTITY_TOKEN_FILE` to retrieve session credentials via STS automatically. Example inside an **`oidc: true` step**:

~~~bash
set -eu

umask 077
TOKEN_FILE="$(mktemp)"
trap 'rm -f "$TOKEN_FILE"' EXIT

# Write token only to a tightly restricted file; never echo to stdout.
printf '%s' "$BITBUCKET_STEP_OIDC_TOKEN" > "$TOKEN_FILE"

export AWS_ROLE_ARN="arn:aws:iam::123456789012:role/payments-production-deployer"
export AWS_WEB_IDENTITY_TOKEN_FILE="$TOKEN_FILE"
export AWS_DEFAULT_REGION="ap-southeast-1"

# Read-only check: confirm whether AWS accepted the role/session.
aws sts get-caller-identity

# Only after role and artifact are approved should a dedicated deploy script mutate state.
# ./scripts/ci/deploy-approved-artifact.sh
~~~

**`aws sts get-caller-identity`** only confirms the AWS caller after credentials are issued; it **does not deploy** and does not prove the permission policy allows only intended actions. Test permissions separately using IAM tooling and staging/test environments.

In real usage:
- Keep the token file scoped to the step and delete it when done.
- Never place the token file in `artifacts`, `caches`, Docker layers, or logs.
- Never run `set -x` while handling tokens/credentials.
- If the script spawns child processes, ensure the token is passed only to processes that need it.
- Set session duration appropriately for the task within AWS role/STS limits.
- Never send the ID token to services not covered by the accepted audience/resource server.

### 10.2. Calling `AssumeRoleWithWebIdentity` Directly When Needed

Atlassian also illustrates calling `aws sts assume-role-with-web-identity` with the ID token. This returns temporary access key, secret key, and session token. If you must call it directly:
- Never print the credential JSON to logs.
- Never store it in artifacts or environment variables broader than necessary.
- Use credentials only within the intended step and clear them upon completion.
- Track expiration time and avoid infinite retries with expired tokens.

Prefer letting the AWS SDK/CLI handle credential exchange and refresh through supported mechanisms, reducing custom secret-handling code.

Source: [Atlassian — Deploy on AWS using Pipelines OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/).

## 11. Environment-Scoped OIDC Trust Does Not Replace Branch Protection

### 11.1. Common Misconception

Mistake:

> "The AWS role only accepts `{repoUuid}:{productionEnvUuid}:*`, so surely only code merged into `main` can deploy."

**Incorrect.** The sample trust policy only checks **repository and deployment environment**. It **does not verify**:
- Whether the current branch is `main`.
- How many approvals the pull request had.
- Whether CI/security scans passed.
- Whether the user triggering the step is authorized under organizational policy.
- Whether the deployed artifact is the tested artifact.
- Whether the script inside `bitbucket-pipelines.yml` was modified by a contributor.

An actor able to modify YAML and start a deployment step targeting a valid environment can obtain a token containing the **right repository UUID and environment UUID**. AWS evaluates the token against the trust policy, making **Bitbucket deployment permissions and branch restrictions** essential protective layers.

### 11.2. Four-Layer Defense in Depth

| Layer | Answers the Question | Example |
| --- | --- | --- |
| **Git/PR controls** | Who can change scripts/deployment configs in release branches? | Branch restrictions, reviewer approvals, merge checks, CODEOWNERS if adopted. |
| **Bitbucket Deployments** | Who can trigger a step targeting production? | Deployment permissions, branch allowlists, plan-level approvals. |
| **AWS trust policy** | Which repo/env token can assume the role? | `iss`, `aud`, `sub = repo:env:*`. |
| **AWS IAM permission policy** | Which resources can the role access? | Upload only to approved release prefixes or deploy approved resources. |

Add **provenance/verification**: signed artifacts or checksums tied to source commits, image digests, build/test results, and deployment-target policies.

**Do not grant blanket deployment rights to a bot just because the OIDC role is scoped by repo/environment.** Bot permissions can nullify approval gates if misconfigured.

### 11.3. Custom Deployment Permissions by Plan Tier

Current Atlassian documentation states that **custom deployment permissions are available only in Bitbucket Cloud Premium**. Repository admins can restrict which users/groups can deploy to each environment. Users with read-only access cannot deploy merely by being listed; appropriate write access is also required.

In organizations without Premium features, **never assume custom deployment permissions are enforced**. Use equivalent external controls—such as a release approval system or deployment broker—combined with branch restrictions/IAM trust and test unauthorized attempts.

Source: [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/).

## 12. Separating Staging and Production with Independent Roles

### 12.1. Separation Pattern

| Attribute | Staging | Production |
| --- | --- | --- |
| Bitbucket environment | `staging` | `production` |
| Environment UUID | `{STAGING_UUID}` | `{PRODUCTION_UUID}` |
| AWS role | `payments-staging-deployer` | `payments-production-deployer` |
| AWS account / resources | Test/staging account or isolated resources | Production account/resources |
| Trust `sub` | `{REPO}:{STAGING}:*` | `{REPO}:{PRODUCTION}:*` |
| Permissions | Staging APIs and resources only | Production APIs and resources only |
| Who can trigger | Dev team per policy | Release group / approved operators |
| Credential lifespan | Short-lived | Short-lived, tightly reviewed |
| Audit | Build, deploy, role session | Build, approval, artifact, AWS event logs |

You can separate **AWS accounts** for staging vs. production to shrink the blast radius. Even within the same AWS account, maintain separate resource policies and IAM roles per environment.

### 12.2. Do Not Use One Broad Role and Check Environment in a Script

An unsafe design is:

~~~text
Trust policy = repo-only
Role permissions = both staging + production
Shell script = if environment == production then...
~~~

Scripts in the repository can be modified or conditions misconfigured. **The production role must check the environment UUID directly in its trust relationship**; script checks are only an auxiliary layer. Each role should hold permissions solely for its target environment.

### 12.3. If an Environment Is Deleted and Recreated

The display name `production` may stay the same, yet the **new environment UUID** can differ. When that happens:
1. The old trust policy will reject new tokens.
2. Do not "fix" it by switching to an environment wildcard.
3. Verify the current environment in the Bitbucket UI.
4. Update the exact repo/env UUID via approved IaC/pull request.
5. Re-test staging and production positive/negative cases.
6. Record the reason and keep an audit trail of the IAM policy change.

Similarly, moving, recreating, or forking a repository can change its UUID; **do not treat repos with the same slug as the same identity**.

## 13. Testing Trust Policies Before Granting Production Access

### 13.1. Test Environment

Use an AWS **test account or test role without production mutation rights**, an authorized test repository, and test environments mimicking staging/production. Never cause a production incident just to prove a role trust policy works.

### 13.2. Positive / Negative Matrix

| Case | Where the token comes from | Assumed trust policy | Expected |
| --- | --- | --- | --- |
| **T1** | Right repository, right production environment. | L2 repo+env, matching issuer/aud. | **Allows assuming** corresponding test role. |
| **T2** | Different repo in same workspace, same environment name. | L2 requiring source repo UUID. | **Denied**. |
| **T3** | Right repo, but staging environment. | L2 requiring production UUID. | **Denied**. |
| **T4** | Right repo, step without deployment environment. | L2 requiring three-part `sub`. | **Denied**. |
| **T5** | Right repo/env, but issuer from another workspace. | Federated Principal mismatch. | **Denied**. |
| **T6** | Right repo/env, but different audience. | `StringEquals(...:aud)`. | **Denied**. |
| **T7** | Expired token / invalid signature. | STS JWT verification. | **Denied**. |
| **T8** | Different step in right repo/env. | Wildcard step UUID. | May be **allowed**, if Bitbucket permits executing that deployment. |
| **T9** | Actor lacks deployment permission. | Bitbucket environment policy. | **Cannot trigger/continue** deployment per applicable policy. |
| **T10** | Role assumed, calls resource outside allowed prefix. | IAM permission policy. | **Denied** at resource API. |
| **T11** | Token from forked/cloned repo. | Different Repo UUID despite similar name. | **Denied**. |
| **T12** | Environment recreated, UUID changed. | Policy still holds old UUID. | **Denied** until reviewed and updated accurately. |

**T8 is crucial:** The role trust policy **cannot distinguish steps in the same repo/environment via this `sub` pattern alone**. Safeguards must include deployment policies and script/branch controls.

### 13.3. Verification Steps

1. Confirm the IAM role trust relationship has the **right issuer provider**, **exact audience**, and three-part `sub`.
2. Confirm the IAM role permission policy stays within test resource boundaries.
3. Use a test step with `oidc: true` and the appropriate `deployment`.
4. Inside the step, run only `aws sts get-caller-identity` after exchanging the token; check the caller ARN.
5. In the test environment, run negative cases using authorized test repositories/environments.
6. Record HTTP/CLI error codes safely without logging ID tokens or temporary credentials.
7. Check AWS CloudTrail for STS and API events, correlating pipeline ID/commit where metadata exists.
8. Test deployment permissions using an unauthorized test account.
9. Confirm only approved artifact source commits/digests enter the release flow.
10. Only after all critical cases pass should the policy go through review for production adoption.

**Distinguish two outcomes:** Failing to assume a role is a **trust/authentication** issue; succeeding at assume role while an S3/ECS call returns `AccessDenied` is a **role permission/resource policy** issue.

## 14. Reading and Verifying Tokens Safely

### 14.1. Never Paste Real JWTs onto Public Websites

An OIDC ID token is a **time-limited bearer credential**. Even though its payload can be base64url-decoded for inspection, pasting a real token into a public decoder website can expose an active credential. Never paste tokens into tickets, PR comments, chat, screenshots, or job artifacts.

Prefer:
- Viewing the **Example payload** under Bitbucket Repository settings → Pipelines → OpenID Connect.
- Comparing necessary claims against provider and IAM trust configurations.
- If debugging a real JWT is unavoidable, use an **approved offline tool** and print only **redacted claims**, never signatures or raw tokens.
- Letting the resource server verify the **JWT signature via JWKS**, never trusting unverified decoded strings.
- Checking `iss`, `aud`, `sub`, `exp`, and algorithm/token-type restrictions on the receiving system.
- Never hardcoding public keys permanently; providers can rotate signing keys.

### 14.2. Do Not Confuse the IAM Policy Key with the Real URL

In an AWS condition key:

~~~text
api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc:sub
~~~

the prefix **omits `https://`** because AWS uses the OIDC provider name as the condition key prefix. In the JWT, `iss` remains the full HTTPS URL:

~~~text
https://api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc
~~~

A single character typo in the workspace/provider path can stop AWS from matching the condition or trusting the role. **Never tune IAM by trying wildcard domains/providers**; use the official URL and match it precisely.

## 15. Integrating Runners, Artifacts, and Supply-Chain Protection

OIDC removes the need to store static AWS keys, but does not make scripts trustworthy. A self-hosted runner exposing a Docker socket, private network, or credential-laden filesystem still poses risks unrelated to IAM OIDC.

### 15.1. Additional Protective Layers

| Component | Risk | Mitigation |
| --- | --- | --- |
| **PR/fork code** | Script edited to call AWS STS or exfiltrate data. | Never issue production environment tokens to unreviewed PRs; review YAML/scripts. |
| **Self-hosted runner** | Host already holds secrets or production network access. | Isolate runners by trust zone, least-privilege service accounts, restrict sockets/mounts/egress. |
| **Dependency install** | Package install scripts can execute arbitrary commands. | Pin lockfiles, verify sources/registries, and scan. |
| **Docker image** | Floating image tags or malicious images. | Pin digests and patch under change control. |
| **Artifact** | Deploying something different from what was tested. | Record SHA, checksum/signature, digest, and provenance. |
| **Deployment logs** | OIDC JWT/STS credentials printed out. | Disable shell tracing, mask, and avoid dumping env. |
| **IAM policy** | Broad roles or wildcard resources. | Allow only needed actions/resources; review IAM/SCPs. |
| **Deployment config** | Edited to target production environment from wrong flow. | Repo permissions, branch restrictions, deployment permissions, approvals. |

### 15.2. Build Once, Deploy the Verified Artifact

Good practice:

~~~text
Approved commit SHA
   -> build/test/scan (no production permissions)
   -> artifact + checksum/digest + provenance
   -> review/approval
   -> production deployment step (OIDC scoped to repo+env)
   -> verify artifact digest at target
   -> audit deployment
~~~

Do not re-run `npm install` and rebuild from source inside a step holding production permissions when you can deploy a **verified artifact**. Repository/environment OIDC scoping and artifact provenance must work together to prevent **code swapping between testing and deployment**.

## 16. Diagnosing OIDC and AWS Permission Failures

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `BITBUCKET_STEP_OIDC_TOKEN` missing. | Step lacks `oidc: true` or runs in an unsupported environment. | Check step/runner configuration and OIDC docs. |
| `InvalidIdentityToken` | Expired token, issuer/JWKS/audience mismatch, or malformed token. | Check provider URL, audience, token lifetime, and resource-server trust. |
| `AccessDenied` on `AssumeRoleWithWebIdentity` | `sub` mismatches repo UUID or env UUID, or provider/aud mismatch. | Compare AWS trust and Bitbucket Example payload; use a test role. |
| Staging can assume the production role. | IAM trust restricts only repo or uses overly broad wildcard. | Tighten `sub` to `{repo}:{productionEnv}:*`. |
| Another repo in workspace assumes role. | Only issuer/aud checked, missing `sub` repo condition. | Add exact repository UUID condition. |
| Non-deployment step assumes production role. | Condition is repo-only. | Require environment UUID in `sub`. |
| Role assumed, yet `aws s3 cp` gets AccessDenied. | IAM permission policy, S3 bucket policy, KMS, or SCP denies it. | Check action/resource/context; do not broaden permissions blindly. |
| Policy has right environment name yet token fails. | Policy used name instead of UUID, or environment was recreated. | Fetch new UUID from Bitbucket UI and update via review. |
| Role works only on first pipeline run. | Policy pinned a specific step UUID. | Wildcard **only the trailing step segment** of `sub`. |
| Tried locking role by branch with `:branchName` and failed. | Claim is not among supported IAM OIDC condition keys. | Use branch/deployment permissions; consider a claim-verifying broker. |
| Unapproved person still deploys. | Deployment permissions unconfigured, unsupported plan, or workflow gap. | Check users/groups, branch policy, triggers, and IAM roles. |
| OIDC token leaked in pipeline log. | Script printed env/token, shell trace, or artifact. | Revoke related access, limit sessions, run incident response, never log tokens. |
| Pipeline runs on privileged runner. | Wrong `runs-on`/runner scope or shared trust zone. | Isolate hosts, network rights, and credentials independently of OIDC. |
| Role stops working after workspace/repo change. | Issuer/audience or repository UUID changed. | Check updated configuration and update IAM via IaC/approval. |

### 16.1. Proper Diagnostic Order

1. **Was the token issued?** — OIDC enabled on the right step.
2. **Is the provider right?** — issuer, URL, audience, AWS Identity provider ARN.
3. **Is the subject right?** — repo UUID, environment UUID, segment count in `sub`.
4. **Did STS grant a session?** — separate `AccessDenied` at AssumeRole from subsequent API calls.
5. **Does the role have needed permissions?** — permission policy, bucket/resource policy, permission boundaries, SCPs.
6. **Are deployment policies enforced?** — trigger user, branch, pipeline YAML, approvals.
7. **Are runners and artifacts secure?** — host, token file, logs, cache, checksums, and provenance.

Do not change multiple policies simultaneously while troubleshooting; otherwise it becomes hard to tell which condition was accidentally weakened.

## 17. Operations and Incident Handling

### 17.1. Controlled Policy Changes

Every IAM trust/permission change needs:
- Role owner and change approver.
- Jira issue/change ticket and IaC PR reference.
- Exact UUIDs/issuer/audience in use and verification method.
- Negative tests proving other repos/staging/non-deployment steps cannot assume the role.
- Impact assessment for staging and production pipelines.
- Rollback plan to the previously reviewed trust policy.
- CloudTrail/Bitbucket audit monitoring per policy.

Never change IAM trust to `"*": "*"` or remove `sub` just to resolve an urgent production outage. Doing so can let **every repository sharing the issuer** request the production role.

### 17.2. When Token or Role Abuse Is Suspected

1. Stop/isolate the suspect pipeline or runner.
2. Narrow or temporarily disable the trust relationship/role per incident response procedures.
3. Record pipeline ID, source commit, environment, role session, and CloudTrail events.
4. Check **already-issued temporary sessions**: changing a trust policy does not automatically revoke existing credentials; use AWS session revocation/deny mechanisms and expiration appropriately.
5. Revoke secondary credentials, static keys, or exposed secrets if any.
6. Check artifacts, registries, logs, and resources for unauthorized modifications.
7. Rebuild self-hosted runners if host integrity is no longer trusted.
8. Fix boundaries: scopes, environment permissions, branch restrictions, IAM role permissions, artifact verification.
9. Re-run negative tests before reopening deployments.

**Never paste OIDC JWTs, AWS temporary keys, or real secrets into investigation tickets.** Use metadata, ARNs, IDs, and redacted logs.

## 18. Hands-On Exercise: Payments API Staging and Production Deployment

### 18.1. Context

The Payments team has:
- Bitbucket workspace `acme-engineering`.
- Repository `payments-api`.
- `staging` and `production` environments in Bitbucket Deployments.
- An AWS test account or authorized sandbox account to simulate both environments.
- A pipeline with build/test/scan steps and an approved release step.

Goal: **Only the production deployment step of `payments-api` can assume the production role**, while PR validation, staging deployments, and other repositories must be denied.

### 18.2. Tasks

1. Diagram issuer → token claims → AWS IAM provider → role trust → role permissions → resource.
2. Record issuer/audience and repo/environment UUIDs from Bitbucket OpenID Connect settings in an authorized environment.
3. Create a test trust policy with `StringEquals(...:aud)` and `StringLike(...:sub)` matching `{repo}:{productionEnv}:*`.
4. Create role permissions for one test resource only—do not grant `AdministratorAccess`.
5. Create an `oidc: true` step with `deployment: production` in the test repository.
6. Exchange the token via AWS CLI/SDK and call `sts get-caller-identity`; do not run a real deployment.
7. Create a test step in `staging` and confirm it cannot assume the production role.
8. Test the role trust from another authorized repository and confirm denial.
9. Test a step without a deployment environment; confirm the missing env UUID segment causes denial.
10. Verify deployment permissions block unauthorized users from triggering the production step, not relying on AWS alone.
11. Check branch restrictions/merge checks, YAML edit permissions, and approval workflows.
12. Record evidence: configuration with **sensitive metadata masked**, STS pass/fail outcomes, caller ARN, and test matrix.
13. Test updating an environment UUID in the **test** config and restoring the reviewed value; never broaden to an environment wildcard.
14. Describe how to revoke roles/sessions and recover if a token is suspected leaked.

### 18.3. Evaluation Criteria

| Criterion | Required Outcome |
| --- | --- |
| **Right identity provider** | Issuer/Audience/ARN taken from Bitbucket and matching AWS. |
| **Right repo** | `sub` locks the exact repository UUID. |
| **Right environment** | `sub` includes the production environment UUID, not just the environment name. |
| **Flexible step** | Wildcard applies only to step UUID, not repo/env. |
| **Separated permissions** | Trust relationship and role permissions are two separate policies. |
| **Negative tests** | Wrong repo, wrong env, non-deployment, wrong aud/issuer are denied. |
| **Bitbucket controls** | Branch permissions, reviewers, merge checks, and deployment permissions verified. |
| **Token safety** | Tokens never enter logs, artifacts, caches, tickets, or public websites. |
| **Artifact provenance** | Releases reference tested commit SHAs/digests. |
| **Operability** | Clear owner, audit, rollback, and incident response. |

## 19. Pre-Production OIDC Authorization Checklist

**Identification**
- [ ] Confirmed using **Bitbucket Cloud Pipelines OIDC**, not API tokens or Jira OIDC.
- [ ] Retrieved Identity provider URL and Audience from the Bitbucket UI.
- [ ] Retrieved real repository UUID and deployment environment UUID.
- [ ] Did not substitute repository slug or the word `production` for UUIDs in policies.
- [ ] Confirmed the environment is created and governed in the right repository.

**AWS Trust Relationship**
- [ ] Principal Federated references the exact OIDC provider ARN.
- [ ] `aud` matches the audience accepted by AWS.
- [ ] `sub` uses exact pattern **`{REPO_UUID}:{ENV_UUID}:*`**.
- [ ] No repo-only subject used for the production role.
- [ ] No wildcards on workspace, repository, or environment UUID.
- [ ] Does not assume AWS evaluates arbitrary `branchName` or `deploymentEnvironment` claims.

**Authorization**
- [ ] Role permission policy includes only required actions/resources.
- [ ] Staging/production use distinct roles and separate accounts if possible.
- [ ] Branch restrictions and code review/merge checks enforced.
- [ ] Deployment permissions verified; if custom permissions are needed, confirmed Premium plan or equivalent control.
- [ ] No static admin credentials on runners or in repository variables.

**Pipeline and Security**
- [ ] OIDC enabled only on steps requiring it.
- [ ] Deployment steps bind to the proper environment rather than naming it only in scripts.
- [ ] Branch check present, without treating a shell check as an IAM boundary.
- [ ] JWTs and temporary credentials never written to stdout/logs/artifacts/caches.
- [ ] Images, dependencies, artifacts, checksums, and SHAs verified.
- [ ] Self-hosted runners isolated in trust zones with least privilege.
- [ ] Rotation, session limits, audit, and incident response policies exist.

**Testing**
- [ ] Positive: right repo + right env can assume the test role.
- [ ] Negative: wrong repo, staging, non-deployment, wrong issuer/audience all denied.
- [ ] Unauthorized actors cannot deploy under Bitbucket policy.
- [ ] Assuming the role does not grant out-of-scope resource permissions.
- [ ] Environment/repository UUID changes go through review before updating IAM.
- [ ] Rollback plan and active STS session handling prepared.

## 20. References

1. [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/): enabling OIDC, finding issuer/audience, obtaining UUIDs, and designing repo/environment access policies.
2. [Atlassian — Deploy on AWS using Bitbucket Pipelines OpenID Connect](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/): AWS IAM IdP, `AssumeRoleWithWebIdentity`, `sub` claim, and repo/environment trust policy examples.
3. [Atlassian — Bitbucket Pipelines step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `oidc: true`, deployment, and step properties.
4. [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): `BITBUCKET_STEP_OIDC_TOKEN`, repo/env UUIDs, deployment variables, and secret storage risks.
5. [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): creating staging/production environments and configuring deployments.
6. [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): restricting who can deploy, Premium plan requirement.
7. [Atlassian — OIDC authentication issues troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/oidc-authentication-issues-troubleshooting/): diagnosing missing tokens, AWS roles/credentials, and `AccessDenied`.
8. [AWS — IAM and AWS STS condition context keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_iam-condition-keys.html): `aud`, `sub`, and supported condition keys.
9. [AWS — Roles for OIDC federation](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_create_oidc.html): creating OIDC identity providers and role trust in IAM.
10. [AWS — Temporary credentials and STS](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp.html): short-lived credentials, IAM permissions, and session limits.

## 21. Key Takeaways

**OIDC does not mean "every pipeline in the workspace can deploy".** Register the **exact Bitbucket issuer**, validate the **audience**, and in your AWS IAM role trust policy restrict **`sub = {REPOSITORY_UUID}:{DEPLOYMENT_ENVIRONMENT_UUID}:*`**. This condition permits only tokens from steps belonging to the exact repository and deployment environment to request the role; the wildcard covers only the dynamic step UUID. The **role trust policy** decides who may assume the role, whereas the **role permission policy** decides what the role may do. Because `sub` does not verify branches, approvals, or artifact quality, you must complement it with **branch restrictions, code review, merge checks, deployment permissions, runner isolation, and artifact provenance**. Finally, use short-lived credentials, never log JWTs, and always test that **wrong repo, wrong environment, and non-deployment steps are denied** before granting real production access.
