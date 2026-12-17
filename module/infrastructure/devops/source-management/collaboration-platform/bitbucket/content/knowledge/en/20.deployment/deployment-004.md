# Using OIDC to Access Cloud Services with Temporary Credentials

## 1. Objectives and Context

In **Bitbucket Cloud**, a team can build applications with Git, create pull requests (PRs), run Bitbucket Pipelines, review code, and deploy after merging. For a pipeline to access **AWS S3, ECR, ECS**, **Google Cloud**, a secret manager, or an internal service, the team usually needs to grant permissions to CI/CD jobs. A simple yet risky approach is storing **long-lived access keys** in repository/workspace variables and passing them into every step. If a secret leaks in logs, artifacts, caches, images, or untrusted PR scripts, someone else can keep using that credential until it is revoked.

**OpenID Connect (OIDC) in Bitbucket Pipelines** lets a step receive an **ID token signed by Bitbucket** to prove workload identity. The cloud service verifies the token and, when policy permits, exchanges it for **temporary, scoped credentials**. For example on AWS, the `AssumeRoleWithWebIdentity` API of **AWS Security Token Service (STS)** issues a time-limited IAM role session instead of requiring long-lived `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` stored in Bitbucket.

This lesson belongs to the **Deployment** chapter of the **COLLABORATION_BITBUCKET** module, connecting workspace/repository governance, branching, PRs, code reviews, merge checks, deployment environments, Pipelines, webhooks, runners, and release security.

After this lesson, you will be able to:

1. Distinguish an **OIDC ID token**, **AWS STS temporary credentials**, an **IAM role trust policy**, and an **IAM permissions policy**.
2. Locate the **Identity provider URL**, **Audience**, and UUIDs of workspace/repository/deployment environment in Bitbucket Cloud.
3. Enable `oidc: true` on the **step** requiring cloud access; use `BITBUCKET_STEP_OIDC_TOKEN` **without printing or archiving the token into artifacts**.
4. Set up an **AWS IAM OIDC provider** and a role **exclusive to a specific repository + staging environment** with appropriate `aud` and `sub` conditions.
5. Write `bitbucket-pipelines.yml` so the AWS CLI obtains temporary credentials via the **web identity provider chain**, then verify using a **read-only** command.
6. Understand why **Bitbucket deployment permissions, branch restrictions, and cloud IAM** are all needed: **`oidc: true` does not by itself restrict production access**.
7. Apply this principle to GCP Workload Identity Federation, Azure federated credentials, or Vault per provider documentation, rather than copying AWS trust policies.
8. Diagnose `AccessDenied`, `InvalidIdentityToken`, audience mismatches, `sub` mismatches, or the credential provider chain picking up stale keys.
9. Practice in a sandbox repository/cloud environment with a **read-only role** and produce an evidence report without deploying to production.

> **Scope:** This guide targets **Bitbucket Cloud Pipelines** and does not apply verbatim to Bitbucket Data Center. All workspace names, AWS accounts, buckets, roles, and UUIDs in examples are **placeholders**, not real systems or credentials. Do not create IAM trusts/roles on production accounts without administrator authorization.

## 2. The Problem OIDC Solves: Removing Long-Lived Keys from Pipelines

### 2.1. Comparing Two Approaches

| Criterion | Long-lived access keys in variables | OIDC + STS/Workload Identity |
| --- | --- | --- |
| Information stored in Bitbucket | Usually contains long-lived cloud access secrets. | Primarily stores **non-secret role ARN/identifiers**; ID token is issued per step. |
| Lifetime | Depends on manual rotation/expiration, often long. | **OIDC token and exchanged credentials have expirations** controlled by issuer/cloud. |
| Permission scope | Tied to service user/key, easily reused across multiple repos. | Tied to **trust conditions** + **role permissions** and session scope. |
| On exposure | Can be abused until revoked/expired. | Exploitation window is usually shorter, **yet still dangerous while valid**. |
| Access management | Rotate/replace keys, update variables. | Configure identity provider, audience, IAM trust, and role policy. |
| Traceability | Audited by key/service principal. | Audited by assumed role/session and cloud events. |
| Remaining risks | Secret exfiltration, overly broad permissions. | Stolen short-lived token, over-privileged role, overly broad trust policy. |

**OIDC does not make CI/CD "credential-less".** The step still receives a **sensitive ID token**, and after exchange receives **temporary credentials** capable of calling APIs. OIDC reduces the need to **store, share, and rotate long-lived keys**, but does not replace protecting code, tokens, logs, runners, or cloud permissions.

### 2.2. Before and After Example

**Old design (replace):** The pipeline reads `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` from repository variables even when it only needs to inspect a sandbox bucket. PR code could be edited to misuse those variables if the step receives the secrets.

**New design:** A post-merge step on `main`, with `deployment: staging`, receives an OIDC ID token. AWS accepts the token **only when** issuer/audience/repository/deployment environment match; the role only holds `s3:ListBucket` on a lab bucket. Once the step ends and credentials expire, no long-lived IAM user keys remain in YAML.

**Note:** If untrusted script code runs inside a step that already has an AWS role, it **can still exercise those temporary permissions**. Thus any change to YAML, dependencies, or runners can be a security-relevant change requiring review.

## 3. Three Identity Components and One Cloud Session

~~~mermaid
sequenceDiagram
    participant Dev as Developer / Reviewer
    participant BB as Bitbucket Pipelines
    participant IDP as Bitbucket OIDC issuer
    participant AWS as AWS IAM / STS
    participant S3 as AWS Resource
    Dev->>BB: Merge / run authorized deployment step
    BB->>IDP: Request ID token for step with oidc: true
    IDP-->>BB: Signed JWT: iss, aud, sub, exp...
    BB->>AWS: AssumeRoleWithWebIdentity + token
    AWS->>AWS: Verify issuer, signature/JWKS, aud, sub, expiration, and trust policy
    alt Valid and trusted
        AWS-->>BB: Temporary IAM role session credentials
        BB->>S3: Call API using session credentials
        S3-->>BB: Result per permissions policy
    else Trust not satisfied
        AWS-->>BB: AccessDenied / InvalidIdentityToken
    end
~~~

| Component | Created / Managed by | Role |
| --- | --- | --- |
| **OIDC issuer / identity provider** | Bitbucket Cloud. | Issues JWT ID tokens, publishes issuer/discovery/JWKS for target verification. |
| **OIDC ID token** | Issued by Bitbucket **per step** with OIDC enabled. | Proves identity and execution context (`iss`, `aud`, `sub`, `exp`...). |
| **IAM OIDC provider** | Configured by AWS administrator. | Tells AWS **which issuer** and **which audience** are trusted. |
| **IAM role trust policy** | Configured by AWS administrator. | Defines **who can assume the role** via `sts:AssumeRoleWithWebIdentity`. |
| **IAM permissions policy** | Configured by AWS administrator. | Defines **what the role can do** once assumed, e.g., `s3:ListBucket` only. |
| **STS session credentials** | Issued by AWS STS upon successful exchange. | Typically includes access key ID, secret access key, and expiring session token. |
| **AWS resource policy** | Target service/bucket/resource store. | Can enforce additional resource constraints; IAM allow does not always guarantee acceptance. |

**Do not collapse two separate questions into one:** "Which step can assume the role?" is the **trust policy**; "Once assumed, which APIs can the step call?" is the **permissions policy/resource policy**. Even a tight trust policy is dangerous if the role has `AdministratorAccess` and code inside the step is compromised.

Official sources: [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/) and [AWS — AssumeRoleWithWebIdentity](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRoleWithWebIdentity.html).

## 4. Understanding JWT Claims Issued by Bitbucket

### 4.1. Key Claim Groups

| Claim | Meaning | Where it is checked |
| --- | --- | --- |
| `iss` | Issuer URL of the Bitbucket workspace. | Matches the OIDC provider registered on the cloud. |
| `aud` | Intended audience of the token; custom audiences can be configured. | Matches the client ID/audience required by cloud trust. |
| `sub` | Subject bound to repository, optional environment, and step UUID. | **Trust condition** to avoid granting the role to every repo/step. |
| `iat` | Time the token was issued. | Temporal validity check. |
| `exp` | Time the token expires. | Never reuse a token past expiration. |
| `repositoryUuid` | Repository UUID. | Identifies the repo reliably, unlike mutable slug/name. |
| `workspaceUuid` | Workspace UUID. | Distinguishes the workspace in the identity. |
| `stepUuid` / `pipelineUuid` | Step/run identifiers. | Used for investigation and audit when supported by target. |
| `deploymentEnvironment` | Environment name if the step is a deployment. | Useful metadata, though **AWS IAM does not arbitrarily support every claim as a condition key**. |
| `branchName` | Branch associated with token context. | Not available by default as an AWS IAM role trust condition. |

**An ID token is a signed JWT**, not an unprotected JSON blob. Simply Base64-decoding the payload to inspect claims **is not signature verification**. Resource servers must verify issuer, audience, signature via JWKS, expiration, and subject policy. **Never upload a real token to a third-party JWT decoder website** to debug.

### 4.2. Bitbucket `sub` Structure

Atlassian documents two subject formats:

~~~text
Non-deployment step:
  {REPOSITORY_UUID}:{STEP_UUID}

Deployment step:
  {REPOSITORY_UUID}:{ENVIRONMENT_UUID}:{STEP_UUID}
~~~

**The curly braces `{ }` above reflect how UUIDs appear in Bitbucket's sample values.** When writing a real IAM trust policy, copy the exact UUID/subject format published by Bitbucket—do not strip braces or substitute a name like `production`.

**Why does environment UUID matter?** If a role only accepts subjects matching `{repo}:{environment}:*`, a step in **that repository without the corresponding deployment environment** will not match. This helps separate staging and prod roles. However, if any developer can add `deployment: production` without restriction, that UUID alone **is not enough** to prevent unauthorized production access. You still need deployment permissions, branch restrictions, and reviews.

### 4.3. Example Token — Hypothetical Metadata Only

~~~json
{
  "iss": "https://api.bitbucket.org/2.0/workspaces/example-workspace/pipelines-config/identity/oidc",
  "aud": "ari:cloud:bitbucket::workspace/EXAMPLE_WORKSPACE_UUID",
  "sub": "{EXAMPLE_REPOSITORY_UUID}:{EXAMPLE_ENVIRONMENT_UUID}:{EXAMPLE_STEP_UUID}",
  "repositoryUuid": "{EXAMPLE_REPOSITORY_UUID}",
  "workspaceUuid": "{EXAMPLE_WORKSPACE_UUID}",
  "deploymentEnvironment": "staging",
  "branchName": "main",
  "iat": 1700000000,
  "exp": 1700000900
}
~~~

This is **illustrative JSON**, not a valid JWT. Timestamps, UUIDs, workspace URL, and signature are all hypothetical; **do not** use this JSON in place of a Bitbucket-issued token. Obtain real configuration values from your repository's OIDC settings page and cloud console rather than copying from examples.

### 4.4. Custom Audiences

Bitbucket Cloud allows configuring **OIDC audiences** in step/global options per documentation. If you change the audience, **the AWS IAM OIDC provider client ID/trust policy or WIF/Vault configuration must match the actual value issued**. Never invent an audience in YAML and expect AWS to keep accepting the default audience.

Some resource servers limit the number or length of audiences; Atlassian documentation describes limits when customizing. The lab uses the **audience displayed on Bitbucket's OIDC page**, avoiding unnecessary extra audiences.

Sources: [Atlassian — Bitbucket OIDC configuration and claims](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/) and [Atlassian — Deploy on AWS with OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/).

## 5. Preparation Before Connecting Cloud

### 5.1. Role Assignment Checklist

| Role | Permissions and Responsibilities | What NOT to do |
| --- | --- | --- |
| **Bitbucket repository admin/CI owner** | Enable Pipelines, view OIDC identity, configure deployment environments and YAML per process. | Expose registration tokens or grant overly broad write rights. |
| **AWS IAM administrator** | Create OIDC provider, trust policy, IAM role, and resource-scoped permissions policy. | Create a single shared role for all repos/steps when only one pipeline needs it. |
| **Reviewer/security owner** | Review YAML changes, trust conditions, scopes, branch rules, and test evidence. | Approve solely on a green build without inspecting trust policies. |
| **Deployment operator** | Operate staging/prod per runbook, monitor rollbacks, audit. | Use long-lived personal credentials in CI. |
| **Developer/learner** | Run read-only lab, collect evidence, report configuration issues. | Self-grant production permissions or attempt to escalate role scope. |

### 5.2. Prerequisites

1. A **Bitbucket Cloud** repository with Pipelines enabled and reviewed `bitbucket-pipelines.yml`.
2. A **deployment environment** (e.g., `staging`) configured under **Repository settings → Pipelines → Deployments** if scoping the role by environment UUID.
3. Permission to view **Repository settings → Pipelines → OpenID Connect** to retrieve the **Identity provider URL** and **Audience**.
4. An **AWS sandbox account** or experimental cloud project; an IAM owner authorized to create roles/identity federation.
5. A **read-only** IAM role, e.g., checking caller identity or listing a test bucket.
6. A CI step using an image with **AWS CLI**, controlled logging, and no long-lived AWS credentials.
7. Branch restrictions/merge checks/deployment permissions matching trust boundaries, especially if PRs come from forks or untrusted contributors.
8. Cloud audit logs and an owner responsible for fixing trust policies on denials.

No AWS private key login is needed inside `bitbucket-pipelines.yml`. If your team lacks AWS admin access, complete the exercise by **analyzing a simulated trust policy** and marking `NOT RUN` for live execution.

## 6. Retrieving Issuer, Audience, and UUIDs in Bitbucket

### 6.1. UI Steps

1. Sign in with an authorized account to the **exact repository**.
2. Open **Repository settings**.
3. Under **Pipelines**, select **OpenID Connect**.
4. Copy the **Identity provider URL** and **Audience** into an organization-approved configuration channel.
5. Inspect the **sample UUIDs/claims** for the workspace, repository, and deployment environments on this page.
6. When distinguishing staging vs. production, select the right deployment environment in the sample payload section and verify the **environment UUID**—do not confuse it with the display name.
7. Record the issuer/audience/UUIDs used in the IAM change request; although these identifiers **are not access tokens**, they remain internal metadata whose sharing should be controlled.

The issuer URL typically looks like:

~~~text
https://api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc
~~~

**Do not guess the issuer from the workspace name alone.** Copy the **exact URL** displayed by Bitbucket and use it verbatim in the cloud setup. If the workspace slug changes or configuration changes, re-verify the provider/trust.

### 6.2. Two Names to Distinguish

| Value | Illustrative Example | Purpose |
| --- | --- | --- |
| **Full Issuer URL** | `https://api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc` | Used when registering the AWS IAM OIDC provider and checking issuer. |
| **Provider path without https://** | `api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc` | Appears in AWS provider ARN and **condition-key prefixes**. |
| **Audience** | Real `ari:cloud:bitbucket::workspace/...` value from Bitbucket. | Used as IAM OIDC provider client ID and `:aud` condition. |
| **Repository UUID** | `{REPOSITORY_UUID}`. | First part of `sub`. |
| **Environment UUID** | `{ENVIRONMENT_UUID}`. | Middle part of `sub` in deployment steps. |

In AWS policies, **the provider ARN omits the `https://` prefix**, whereas the issuer field when creating an Identity provider is the full HTTPS URL. Mixing up these two formats is a common cause of cloud authentication failures.

### 6.3. Do Not Store Real Tokens as Config Data

The OpenID Connect page may display an **example payload** of claims. Save only allowed UUIDs/identifiers. Never print `BITBUCKET_STEP_OIDC_TOKEN` in logs, PR comments, Jira, or online JWT decoders. **An expiring ID token is still a credential** and can be exploited within its validity window.

## 7. Creating an AWS IAM OIDC Provider and Secure Role

> **Only personnel with IAM permissions on an AWS sandbox may perform the configuration changes below.** Learners without IAM permissions should read and explain the policies without requesting admin tokens or applying them to production.

### 7.1. Registering the Provider

In the AWS console:

1. Go to **IAM → Identity providers → Add provider**.
2. Choose **OpenID Connect**.
3. Enter the **Provider URL** from Bitbucket's OIDC page; preserve the exact issuer/workspace.
4. Enter the **Audience** from Bitbucket as the client ID.
5. Create the provider and verify its ARN:

~~~text
arn:aws:iam::123456789012:oidc-provider/api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc
~~~

`123456789012` is a hypothetical account ID; `WORKSPACE_SLUG` is a placeholder. Do not replace `pipelines-config/identity/oidc` with a generic API URL. For TLS/trust certificates, follow current AWS/Atlassian guidance; do not copy a static thumbprint from a tutorial into production and skip provider verification.

### 7.2. Creating an IAM Role and Two Separate Policies

Create a role such as `bb-lab-staging-readonly`. When creating it, set trusted entity to **Web identity**, choose the right OIDC provider and audience, and attach a **least-privilege permissions policy**. Then tighten the role's **trust relationship**. Each role should serve one clear scope, such as staging read-only, rather than a shared role covering both test and production deployments.

The **Trust policy** answers "which step can assume the role?". The **Permissions policy** answers "which APIs can the role call?". The following sections illustrate each separately.

### 7.3. Example Trust Policy: Only One Repository and Staging Environment

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc:aud": "BITBUCKET_AUDIENCE_FROM_UI"
        },
        "StringLike": {
          "api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc:sub": "{REPOSITORY_UUID}:{STAGING_ENVIRONMENT_UUID}:*"
        }
      }
    }
  ]
}
~~~

**Do not copy this JSON verbatim into AWS**: replace all placeholders with your actual account ID, workspace slug, audience, **real UUIDs including curly braces**, and environment UUID from Bitbucket. This is a **repository + environment restricted policy template**, not an audited production role.

How to read it:

- `Principal.Federated` trusts **only the registered OIDC provider of the specific workspace**.
- `Action=sts:AssumeRoleWithWebIdentity` allows exchanging the ID token for an STS session when conditions match.
- `StringEquals ...:aud` enforces the exact audience.
- `StringLike ...:sub` requires the exact **repository UUID and staging environment UUID**; `*` represents only the **step UUID**, without arbitrarily broadening to other repositories or environments.

**Never use `sub: "*"` or check only `aud`** allowing every repo with the same audience to assume the role. And do not assume you can arbitrarily write `...:branchName` in an AWS condition: AWS IAM only supports a **specific set of claims as condition keys**. For Bitbucket, Atlassian structured `sub` to encode repo/environment for AWS-compatible constraints.

### 7.4. Role of Deployment UUID in the Trust Policy

Suppose:

~~~text
Repo: checkout-api
Repo UUID: {R}
Staging environment UUID: {S}
Production environment UUID: {P}

sub of staging step:    {R}:{S}:{STEP1}
sub of production step: {R}:{P}:{STEP2}
sub of regular step:    {R}:{STEP3}
~~~

The trust pattern `{R}:{S}:*` matches only the **staging step** in this example. It does not match regular steps or production steps, even from the same repository. A `{R}:*` pattern is **broader** and accepts other deployment environments in the repo; hence it is **unsuitable for protecting production roles** when environment binding is available.

**Important:** Requiring `deployment: staging` in YAML is not secure on its own if anyone with edit/run permissions can add a staging step. AWS `sub` restrictions must be paired with **Bitbucket deployment permissions/branch restrictions** and controls over who can edit YAML. **Do not equate an environment UUID with human authorization.**

### 7.5. Example Permissions Policy: Listing Only One Lab Bucket

A staging read-only role can attach:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListLabBucketOnly",
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::training-oidc-lab-bucket"
    }
  ]
}
~~~

This is an **illustrative policy**, and the bucket is hypothetical. It does not allow `s3:PutObject`, `s3:DeleteObject`, or `iam:*`; nor does it allow reading objects via `s3:GetObject`. In real setups, specific technical requirements may need additional permissions/resource conditions, which must be independently reviewed—never default to `s3:*` or `AdministratorAccess`.

### 7.6. Notes on Multiple Policy Layers in AWS

An STS role session is also subject to **AWS Organizations SCPs, permission boundaries, session policies, resource-based policies, explicit denies**, and service conditions. Therefore:

- **Assume role succeeds but S3 returns `AccessDenied`** is usually an **authorization/resource** issue—distinct from OIDC trust errors.
- **Assume role returns `AccessDenied`** usually means checking **trusted principal/issuer/aud/sub** first.
- CloudTrail/AWS audit logs help identify the assumed role/session and APIs invoked.
- Session duration is capped by AWS role/STS limits; do not request durations exceeding policy or copy credentials into longer-running jobs.

Sources: [Atlassian — Deploy on AWS using Bitbucket Pipelines OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/), [AWS — IAM role trust policies](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles.html), [AWS — IAM permissions](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies.html).

## 8. Configuring Bitbucket Pipelines to Use AWS Web Identity

### 8.1. `oidc: true` Belongs to the **Step**, Not a Secret Variable

To have Bitbucket issue an OIDC token for a step, declare:

~~~yaml
pipelines:
  custom:
    oidc-lab:
      - step:
          name: OIDC enabled for this step
          oidc: true
          script:
            - test -n "$BITBUCKET_STEP_OIDC_TOKEN"
            - echo "OIDC token is present; its value was not printed"
~~~

In basic examples, **explicitly declare `oidc: true`** on each step that actually needs a token. Without OIDC enabled on the step, `BITBUCKET_STEP_OIDC_TOKEN` may be absent and token exchange will fail. Never use `echo "$BITBUCKET_STEP_OIDC_TOKEN"` to check results; **`test -n` only confirms the token exists**, not whether AWS accepts it.

**Key distinction:** This token is **not an AWS credential**. Calling AWS APIs requires configuring an OIDC provider and IAM role in AWS, then exchanging the token for an STS session via the SDK/CLI.

### 8.2. Read-Only Practice YAML in an AWS Sandbox

The `bitbucket-pipelines.yml` below is a **complete configuration** for a test repository. It uses an image with **AWS CLI**, branch `main`, and deployment environment `staging`. It performs no deployment and modifies no cloud resources.

~~~yaml
image: amazon/aws-cli

pipelines:
  branches:
    main:
      - step:
          name: Verify staging OIDC role
          deployment: staging
          oidc: true
          max-time: 5
          script:
            - export AWS_DEFAULT_REGION="ap-southeast-1"
            - export AWS_REGION="$AWS_DEFAULT_REGION"
            - export AWS_ROLE_ARN="arn:aws:iam::123456789012:role/bb-lab-staging-readonly"
            - umask 077
            - export AWS_WEB_IDENTITY_TOKEN_FILE="$(mktemp)"
            - trap 'rm -f "$AWS_WEB_IDENTITY_TOKEN_FILE"' EXIT
            - printf '%s' "$BITBUCKET_STEP_OIDC_TOKEN" > "$AWS_WEB_IDENTITY_TOKEN_FILE"
            - aws sts get-caller-identity --query Arn --output text
~~~

**You must replace** `123456789012` and the role name with an **administrator-approved AWS sandbox**; `ap-southeast-1` is an illustrative region. To run successfully, Bitbucket must have the `staging` environment, the AWS role must trust **repo + staging UUID**, and the runner/image must support AWS CLI and network access to AWS STS.

**There are no long-lived AWS keys in the YAML.** `AWS_ROLE_ARN` is merely a role identifier; it is **not a secret**. Which role is assumed depends on the ID token and trust policy—simply writing an ARN in a script does not make AWS grant permissions.

### 8.3. Why Use a Temporary Token File?

AWS CLI/SDK supports the **web identity provider** when given:

~~~text
AWS_ROLE_ARN
AWS_WEB_IDENTITY_TOKEN_FILE
AWS_DEFAULT_REGION / AWS_REGION when required by the service
~~~

The CLI reads the **OIDC ID token from the file**, calls STS AssumeRoleWithWebIdentity to obtain session credentials, and signs subsequent API requests automatically. This avoids printing `AssumeRoleWithWebIdentity` responses containing `SecretAccessKey`/`SessionToken`.

In the YAML:

- `mktemp` creates a temporary file; `umask 077` restricts file permissions.
- `printf '%s'` writes the token to the file **without printing to build logs**; do not enable shell tracing.
- `trap ... EXIT` deletes the file on normal shell exit. **Do not treat trap as guaranteed disk erasure under crashes/kill -9/host compromise.**
- The temp file is created in the OS temp directory, **not declared in artifacts/caches**.
- The AWS SDK/CLI may read the file multiple times for refreshes/retries; do not delete it before all AWS commands complete.

**Important precedence warning:** If legacy `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, or `AWS_SESSION_TOKEN` variables remain in the environment, the AWS credential provider chain may pick **non-OIDC credentials**. **Remove long-lived key variables from step/repository/workspace scope** so you do not falsely conclude OIDC works just because `aws sts get-caller-identity` succeeds.

### 8.4. Appropriate Verification Command

~~~bash
aws sts get-caller-identity --query Arn --output text
~~~

This command shows the **ARN of the current AWS identity session**, typically containing `assumed-role/bb-lab-staging-readonly/...` when web identity succeeds. An ARN is an identifier, **not a secret key**, though it can still be internal metadata so print it only in authorized lab logs. Never run:

~~~text
Do NOT print:
- aws sts assume-role-with-web-identity (full JSON response)
- env or printenv dumping all variables
- cat on the file containing the ID token
- Debug/verbose SDK flags that may expose request headers or credentials
~~~

**To prove least privilege**, the IAM owner can allow the lab to call `aws s3 ls s3://training-oidc-lab-bucket` if the test bucket exists and the policy grants `s3:ListBucket`. Do not test against customer or production buckets; writing objects is not needed to complete this lesson.

### 8.5. Calling STS Directly and When to Avoid It

Atlassian also illustrates:

~~~bash
aws sts assume-role-with-web-identity \
  --role-arn "arn:aws:iam::123456789012:role/bb-lab-staging-readonly" \
  --role-session-name "bitbucket-lab" \
  --web-identity-token "$BITBUCKET_STEP_OIDC_TOKEN" \
  --duration-seconds 900
~~~

**Note that this is illustrative syntax, not a command to execute in the lab.** Calling STS directly returns **temporary access key, secret key, and session token**: if run in CI and the CLI prints JSON, those credentials enter the build log. Therefore, **prefer the web identity provider chain via token file** as in Section 8.2, or handle the response inside a secure program that never logs credentials.

`--duration-seconds` must comply with actual STS/role limits. Temporary credentials remain sensitive while valid; never place them in artifacts/caches, Docker layers, or external logs.

Sources: [Atlassian — Deploy on AWS using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/), [AWS CLI — Credential provider chain](https://docs.aws.amazon.com/cli/latest/userguide/cli-chap-configure.html), [AWS CLI — AssumeRoleWithWebIdentity](https://docs.aws.amazon.com/cli/latest/reference/sts/assume-role-with-web-identity.html).

## 9. Protecting Staging and Production Environments

### 9.1. OIDC Trust Is Only **One Layer** of Access Control

A pipeline with `oidc: true` does not automatically gain AWS access. However, **if an IAM trust policy is overly permissive**, an unintended step could assume the role. Combine:

| Layer | Responsibility | What it cannot do alone |
| --- | --- | --- |
| **Bitbucket branch restrictions** | Restrict pushes/merges to `main`, `release/*`. | Does not control cloud APIs if role trust is broad. |
| **Pull request review/merge checks** | Enforce tests, approvals, tasks before merge. | Does not protect secrets if a PR step already runs with a role. |
| **Deployment environment** | Distinguish `testing`, `staging`, `production` and embed UUID into OIDC `sub`. | Environment name alone does not replace IAM/ACL. |
| **Deployment permissions** | Restrict actor/branch allowed to deploy per plan capabilities. | Does not automatically restrict cloud permissions. |
| **AWS IAM trust** | Restrict which provider, audience, repository, and environment can assume the role. | Does not specify granular target service APIs. |
| **AWS IAM permissions** | Grant only strictly needed actions/resources. | Does not control who edits YAML in Bitbucket. |
| **Runner and network policy** | Isolate hosts, secrets, egress, and build contexts. | Does not verify the deployer's business intent. |
| **Cloud audit and monitoring** | Record role sessions and suspicious actions. | Does not replace preventive access controls. |

### 9.2. Staging and Production Use **Two Separate Roles**

Example convention:

| Environment | AWS role | Permissions | Who can run? |
| --- | --- | --- | --- |
| `staging` | `bb-checkout-staging-readonly` | Read test bucket, verify identity. | CI actors authorized for staging. |
| `production` | `bb-checkout-production-deploy` | Deploy only approved production artifacts/resources. | Authorized operators/groups per deployment policy. |

**Never** use a production role to test a read-only lab. Each role must trust **its corresponding environment UUID**, have its own permissions policy, and be reviewed by the environment owner.

### 9.3. Manual Deployment Step — Structural Example Only

In a repository with an approved release workflow, a pipeline might be structured as:

~~~yaml
image: amazon/aws-cli

pipelines:
  branches:
    main:
      - step:
          name: Validate merged main
          script:
            - echo "Run approved build and tests here"

      - step:
          name: Manually verify production identity
          trigger: manual
          deployment: production
          oidc: true
          script:
            - echo "This is an illustrative protected step"
            - echo "No deployment or token exchange is performed"
~~~

This example **does not deploy to production**: it only illustrates the **placement** of a manual step, deployment context, and OIDC. Running against real cloud requires separate roles, trust policies, credential handling, artifact integrity, environment permissions, rollback, and security review.

**A manual step cannot be the first step of an automatic pipeline**; an entirely manual pipeline should be defined under `pipelines.custom`. And a manual trigger **does not replace permissions**: who can click, which policies block, whether approval is required, and which environment actually receives the role must be configured outside YAML according to active features.

### 9.4. Premium Deployment Permissions and Limits

Atlassian documentation states that **custom deployment permissions by users/groups** are a **Premium** feature. When enabled, teams can specify who may initiate deployments in a given environment; automatic pipelines may be **paused** awaiting an authorized person to continue per configuration. Check your active plan before relying on this feature as a mandatory policy.

On plans or configurations without full support, rely on **cloud-side IAM trust/permissions**, branch restrictions, and approved release workflows; do not assume every UI warning blocks deployment.

Sources: [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/) and [Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/).

## 10. Protecting from PRs to Runners and Source Code

### 10.1. OIDC Does Not Distinguish Good Code from Malicious Code

Bitbucket issues tokens describing the **step's identity/context**; it does not evaluate whether the executed code is safe functionally or from a supply-chain standpoint. If YAML or a dependency is modified to call an external endpoint, a step that already assumed a role can still use temporary credentials within the role policy's bounds.

**Do NOT:**

- Enable `oidc: true` and grant a production role to `pull-requests: '**'`.
- Run PRs from forks or untrusted sources on self-hosted runners with network paths to production.
- Make a cloud role overly broad just to avoid adding one specific read permission.
- Believe the environment UUID in `sub` prevents anyone from declaring a deployment step.
- Check only green build status without reviewing changes to `bitbucket-pipelines.yml`, Docker images, external pipes, and invoked scripts.

### 10.2. PR Pipelines and Merge Results

Per Bitbucket Cloud documentation, PR pipelines typically test **code after simulating a merge of destination into source**. Therefore:

- `BITBUCKET_COMMIT` is the commit that triggered the pipeline.
- `git rev-parse HEAD` inside the job may reflect the merge result rather than just the source tip.
- `BITBUCKET_PR_DESTINATION_COMMIT` records the destination used in PR context.
- A PR scan report **must not be misattributed** to a different source SHA/tree when published.

For deployments, typically select an **artifact built/verified from an approved commit**, avoiding recompiling uncontrolled code right before production. OIDC solves **cloud authentication**, not **artifact provenance**, so separate CI tests, release tags/commit SHAs, approvals, and integrity checks are still required.

### 10.3. Runners, Logs, and Token Paths

| Leak Vector | Risk | Control |
| --- | --- | --- |
| `BITBUCKET_STEP_OIDC_TOKEN` printed in logs | ID token can be abused while valid. | Never `echo` token; disable `set -x`/verbose auth logging. |
| Token file included in artifacts | Anyone with artifact access can read it. | Use temp file outside clone dir, never upload, delete after use. |
| STS JSON printed to output | Session credentials exposed. | Use credential provider chain; print only non-sensitive ARN/status. |
| Docker build args/layers | Secrets/sessions may persist in image history/cache. | Never pass tokens via `ARG` or copy into build context. |
| Shared output variables | Credentials could cross into other steps. | Share only non-secret metadata, never JWTs/sessions. |
| Self-hosted runner with host access | Step code could read host/env/sensitive networks. | Isolate runners/tenants, restrict egress, credentials, and host privileges. |
| Webhook/notification bots | Bots copy logs/headers elsewhere. | Send only run IDs, permission-gated links, and statuses. |
| Legacy AWS keys still present | SDK chooses long-lived credentials over OIDC. | Delete/rotate old keys, verify assumed role via STS. |

**Treat temporary credentials as real secrets.** Even with a short lifetime, credentials can last long enough to exfiltrate data or perform destructive actions if IAM permissions are broad.

### 10.4. Temp Token Files and Step Lifecycle

`trap` cleans up on normal step exit, but cannot guarantee deletion after **kill -9**, host crashes, backups, or runner compromise. For self-hosted runners:

- Use managed hosts/workers with policy-driven cleanup.
- Restrict `/tmp` and filesystem reads across tenants/jobs.
- Do not retain credentials in the workspace after builds.
- Do not open shared debug shells into steps holding secrets.
- Consider ephemeral runners or appropriate isolation for high-risk workloads.

Sources: [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/), [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/).

## 11. Beyond AWS: Mapping OIDC to GCP, Azure, and Vault

OIDC is a shared standard; **how tokens are exchanged and permissions configured depends on the target service**. Do not copy AWS IAM JSON directly into GCP or Azure.

| Service | Target federation components | High-level flow | Points to restrict |
| --- | --- | --- | --- |
| **AWS** | IAM OIDC provider, IAM role, STS. | ID token → `AssumeRoleWithWebIdentity` → temporary AWS session. | `iss`, `aud`, repo/environment `sub`, IAM permissions. |
| **Google Cloud** | Workload Identity Pool/Provider, service account or direct resource access. | OIDC token → Google STS/WIF → expiring credential via SDK/CLI. | Issuer, audience, attribute mappings/conditions, resource/service account IAM. |
| **Microsoft Azure / Entra ID** | Federated identity credential on app/service principal or eligible managed identity. | OIDC assertion → token endpoint/federation → Azure access token. | Issuer, subject, audience, app/role/RBAC, and deploy permissions. |
| **HashiCorp Vault** | JWT/OIDC auth method with role and policy. | Bitbucket JWT → Vault JWT auth → expiring Vault token. | Bound issuer/audience/claims, Vault policies, TTL, secret paths. |

### 11.1. Google Cloud Workload Identity Federation

In GCP, an administrator sets up a **Workload Identity Pool/Provider** trusting the Bitbucket issuer, configuring **attribute mappings** for claims and appropriate **attribute conditions**. Workloads can be granted direct resource access or impersonate a service account if policy allows.

Items to verify:

1. `issuer_uri` matches the Bitbucket OIDC issuer exactly.
2. Audience/token exchange follows provider requirements.
3. Repository identity, environment, and provenance are mapped explicitly, preventing workspace-wide arbitrary access.
4. Service account holds least-privilege IAM roles; never use `Owner` just to upload artifacts.
5. Credential config files contain no long-lived private keys, though any resulting tokens/short-lived outputs still require protection.

Do not assume every Bitbucket claim works identically in every **Google IAM condition**: attribute mapping and policy syntax differ. Consult current GCP documentation for exact setup.

### 11.2. Azure / Entra Federated Credentials

In Azure, configure a **federated identity credential** binding issuer, subject, and audience to the app identity or eligible managed identity; RBAC then governs subscription/resource group permissions. Verify that Azure supports the exact **Bitbucket subject format** chosen and how workload token exchange is configured. Do not fall back to a long-lived client secret just because initial federation fails.

### 11.3. HashiCorp Vault JWT Authentication

In Vault, a role checks JWT issuer/audience/bound claims, then issues a Vault token with a TTL and policies scoping secret paths. The issued Vault token **is still a secret**; never print it to logs or artifacts. This pattern works well when teams use Vault to generate **dynamic credentials** for databases, clouds, or service APIs.

**Common pattern:** Identity proof (`iss/aud/sub`) → federation policy → short-lived credential → resource permission. All four platforms differ in syntax and lifecycle, and none makes an **over-privileged role** safe solely through OIDC.

Sources: [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/), [Google Cloud — Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation), [Microsoft — Workload identity federation](https://learn.microsoft.com/entra/workload-id/workload-identity-federation), [Vault — JWT/OIDC auth](https://developer.hashicorp.com/vault/docs/auth/jwt).

## 12. Layered Troubleshooting for OIDC and AWS STS

### 12.1. Safe Diagnostic Steps

When an `oidc: true` job fails, **do not turn on verbose output that exposes tokens or temporary credentials**. Verify from the outside in:

1. **Trigger/step:** Did the job run on the right branch, repository, and deployment environment? Does the step have `oidc: true` and deployment execution permissions?
2. **OIDC token existence:** Does `BITBUCKET_STEP_OIDC_TOKEN` exist in the step? No need to inspect its value.
3. **Issuer/audience:** Do Bitbucket's Identity provider URL and Audience match the AWS IAM OIDC provider?
4. **Trust conditions:** Does the deployment step's `sub` match **repo UUID + environment UUID + step UUID**? Does the pattern include curly braces?
5. **Role identity:** Does `AWS_ROLE_ARN` point to the right account/role, and `AWS_WEB_IDENTITY_TOKEN_FILE` to a readable file?
6. **Credential provider chain:** Is AWS CLI picking up **leftover static keys**, profiles, or instance credentials instead of web identity?
7. **STS success:** If the role was assumed, does `aws sts get-caller-identity` return the expected **assumed role**?
8. **Resource permission:** If STS succeeds but resource APIs fail, inspect permissions policies, resource policies, SCPs/explicit denies, and region.
9. **Network/tooling:** Can the runner, image, DNS/TLS, proxy, and AWS CLI/SDK reach required endpoints?
10. **Audit:** Contact the IAM owner to inspect CloudTrail; record pipeline ID, step ID, timestamp, role ARN, and error category **without attaching JWTs or temporary secrets**.

### 12.2. Common Error Table

| Symptom | Possible Cause | Check / Remediation |
| --- | --- | --- |
| `BITBUCKET_STEP_OIDC_TOKEN` empty | Step lacks OIDC enabled, wrong YAML indentation, or not running in a Pipelines step. | Verify `oidc: true` on the step, trigger, and YAML of the actual commit. |
| AWS returns `InvalidIdentityToken: Incorrect token audience` | Token audience does not match AWS IAM OIDC provider client ID. | Copy **Audience from Bitbucket OIDC page**; check custom audiences. |
| Other `InvalidIdentityToken` errors | Wrong issuer, expired token, unverified signature/JWKS/TLS. | Check provider URL, clock/expiration, endpoints, and AWS errors; never decode tokens on public websites. |
| `AccessDenied` on `AssumeRoleWithWebIdentity` | `sub`/`aud`/principal fails trust conditions, or explicit policy deny. | Compare repository/environment UUIDs and role trust; never relax `sub` to `*` just to "make it work". |
| Role has staging UUID but step lacks `deployment: staging` | Token subject lacks the environment UUID segment, so it does not match. | Attach the right deployment step and restrict actor permissions. |
| `deployment: production` set yet staging role assumed | `AWS_ROLE_ARN` or trust policy/env variable points to the wrong role. | Check role ARN and environment scope; use separate roles per environment. |
| `NoCredentialProviders` / `Unable to locate credentials` | Missing token file/role ARN or unsupported/misconfigured SDK. | Check variables with `test -n`, file path, AWS CLI/SDK, and config. |
| `AWS_WEB_IDENTITY_TOKEN_FILE` unreadable | Wrong path, deleted file, wrong permissions, or different shell. | Use `mktemp`, appropriate permissions, and keep the file until all AWS commands finish. |
| AWS CLI runs but principal is an old IAM user | SDK/CLI picked leftover `AWS_ACCESS_KEY_ID`/profile. | Remove legacy static creds from CI and verify assumed-role identity. |
| `aws sts get-caller-identity` shows right role, `aws s3 ls` denied | Assume succeeded, **IAM/resource permissions disallow action**. | Check `s3:ListBucket` and bucket ARN/policy; do not blindly edit trust. |
| Wrong account in AWS role ARN | Copied role from another environment. | Verify with IAM owner, account ID, and role namespace. |
| `ExpiredToken` / invalid token on long job | Token/STS credentials expired or insufficient TTL. | Keep steps short, use supported SDK refresh; never cache tokens across steps. |
| OIDC token exchange fails on self-hosted runner | DNS/proxy/firewall/TLS issues reaching AWS/Bitbucket. | Check network routing to required domains; never disable TLS certificate verification. |
| `aws: command not found` | Image/runner lacks AWS CLI. | Use an approved image containing AWS CLI or install per policy. |
| Pipeline green without assuming role | Step only echoed/checked presence without calling STS. | Run `get-caller-identity` in lab to verify real AWS principal. |
| Production role assumed from unintended step | Overly broad trust, actor able to declare deployment step. | Tighten `sub`/`aud`, deployment permissions, and branch reviews; open incident if needed. |
| Added new audience and only AWS fails | Cloud provider client ID does not match actual OIDC `aud`. | Review issuer, audience, and AWS reconfiguration. |
| Temp credential leaked via artifact | Token file/STS output captured by artifact/cache/log collector. | Isolate, reduce permissions, purge copies per policy, and evaluate active sessions. |

**Never "fix" `AccessDenied` by** attaching `AdministratorAccess` or replacing conditions with wildcards. It indicates a trust/configuration mismatch to diagnose, not a signal that the role needs broader powers.

Sources: [Atlassian — OIDC authentication issues troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/oidc-authentication-issues-troubleshooting/) and [Atlassian — Incorrect token audience](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-pipeline-build-failing-with-an-error-occurred-invalididentitytoken-when-calling-the-assumerolewithwebidentity-operation-incorrect-token-audience/).

## 13. Verifying and Observing a Successful Assume Role

### 13.1. Minimum Evidence from Bitbucket

After running an **authorized lab repository**:

~~~text
Workspace/repository: training-team/checkout-oidc-lab
Trigger: branches.main
Deployment environment: staging
Pipeline run/build number: ...
Commit SHA: ...
Step OIDC enabled: Yes
OIDC token printed: No
Cloud provider: AWS
Expected IAM role: bb-lab-staging-readonly
AWS get-caller-identity result: assumed-role/... (redacted if needed)
Resource operation: read-only / NOT RUN
Runner/image used: ...
Final status and evidence link: ...
~~~

`run ID`, `source/merge commit`, `deployment environment`, and assumed-role ARN distinguish a verified run on the right version from a stale build. Never record `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`, the OIDC JWT, or full HTTP headers in reports.

### 13.2. Minimum Evidence from AWS

The IAM/cloud owner can verify:

- OIDC identity provider registered with exact issuer/audience.
- Role trust includes a specific `sub` condition rather than a broad wildcard.
- IAM role permissions allow only the intended sandbox resources.
- CloudTrail or equivalent audit mechanism logs the **STS role assumption** and resulting API calls.
- No long-lived IAM access keys remain in use from the lab repo for the same task.
- No API writes or privilege escalations occurred during the read-only test.

CloudTrail delivery latency and visibility vary by configuration; do not promise all events appear instantaneously on a single console screen.

### 13.3. When Identity Shows the Right Role Yet the Test Fails

`get-caller-identity` can succeed without implying the role can access S3/ECR. Conversely, an S3 `AccessDenied` error does not mean OIDC failed. Report each separately:

~~~text
IDENTITY_EXCHANGE = PASS / FAIL / NOT RUN
ROLE_MATCH = PASS / FAIL / NOT RUN
RESOURCE_PERMISSION = PASS / FAIL / NOT RUN
ENVIRONMENT_RESTRICTION = PASS / FAIL / NOT RUN
CI_MERGE_CHECKS = PASS / FAIL / NOT RUN
~~~

These are **lab evaluation statuses**, not official Bitbucket/AWS API result codes.

## 14. Lifecycle Management and Incident Response for Temporary Credentials

### 14.1. Short-Lived Credentials Still Require Incident Response

An OIDC token or STS session credential can leak via:

- `echo`/`printenv`/shell tracing/debug logs.
- Direct STS calls printing JSON containing `SecretAccessKey` and `SessionToken`.
- `AWS_WEB_IDENTITY_TOKEN_FILE` stored inside artifacts/caches or shared directories.
- Untrusted dependencies/pipeline scripts/third-party pipes running with cloud access.
- Compromised runner hosts or external log collectors.
- Pipelines triggered at a different SHA after trust policies were overly broadened.

Short lifetimes **shrink the window of abuse**; they do not eliminate risk. If a production role may have been mis-issued or a token leaked, act immediately instead of silently waiting for expiration.

### 14.2. Response Procedure

1. **Report the incident through an approved internal channel:** build ID, role ARN, timestamp, environment, detection source; **never send real tokens**.
2. **Isolate the source:** stop the pipeline/runner or temporarily disable triggers generating unexpected tokens per authority.
3. **Narrow or temporarily block role/trust:** IAM owners can update trust/permissions, add an explicit deny, or use AWS-supported **revoke role sessions** mechanisms per cloud runbook.
4. **Check active sessions:** do not assume deleting a variable or editing YAML immediately revokes an already issued STS session; verify actual AWS session revocation behavior.
5. **Review audit logs:** CloudTrail, build logs, artifacts, caches, runner hosts, external collectors, API calls, object changes, and resource permissions.
6. **Fix root cause:** tighten `sub/aud` trust, deployment permissions, branch policies, CI YAML, runner isolation, and token file handling.
7. **Controlled recovery:** retest with a sandbox/read-only role first, run negative tests, then restore required deployment permissions.
8. **Postmortem:** owner, detection/resolution timeline, impact, evidence, preventive actions, and old credential status.

**Difference from static IAM access keys:** With long-lived keys, you typically **deactivate/delete the key** directly at the source. With STS credentials, already-issued sessions may stay valid until expiration and require **separate revoke/deny measures**; never claim that simply setting `oidc: false` in YAML invalidated existing credentials.

### 14.3. Periodic Access Hygiene

| Area to Review | Question |
| --- | --- |
| **OIDC providers** | Are there obsolete issuers/audiences or retired workspaces? |
| **Trust policies** | Do any wildcards span all repos or all environments? |
| **IAM roles** | Do staging roles hold unnecessary write/delete/production rights? |
| **Cloud audit** | Are there role assumptions outside expected branches/hours/workflows? |
| **Legacy variables** | Have old static AWS keys been deleted/rotated at source? |
| **Deployment permissions** | Do departed team members still hold deploy rights? |
| **YAML/runner changes** | Are new images, scripts, pipes, or runners reviewed? |
| **Token handling** | Are debug/print statements or token files still landing in artifacts? |
| **Branch/PR gates** | Do all cloud deployment changes pass owner review? |

OIDC should be implemented as **part of a least-privilege CI/CD architecture**, not merely swapping one environment variable.

Sources: [AWS — Revoke IAM role temporary security credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html) and [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 15. Hands-On Lab: Using OIDC to Assume a **Read-Only** AWS Role

### 15.1. Environment and Rules

Use the hypothetical **private lab** repository `training-team/checkout-oidc-lab`, branch `main`, environment `staging`, and an AWS sandbox account. Learners have permissions to view Bitbucket settings, run approved pipelines, and view logs; the IAM owner configures the provider/role.

**Do NOT:**

- Use a production cloud account or `AdministratorAccess` role for the lab.
- Create long-lived `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` variables as a "shortcut".
- Print the OIDC ID token or STS session JSON into logs.
- Paste tokens into public JWT decoder websites or tickets.
- Delete or broaden production trust policies just to demonstrate a negative test.
- Perform real deployments to staging/prod if the lab only asks to verify identity.

If you lack permission to modify IAM providers/roles, complete the exercise by **analyzing the policy as illustrative JSON**, finish the read-only steps you can, and record `NOT RUN — no authorized AWS IAM sandbox` for live execution.

### 15.2. Part A — Gathering Bitbucket Identifiers

1. Open the lab repository and navigate to **Repository settings → Pipelines → OpenID Connect**.
2. Record the **Issuer URL**, **Audience**, repository UUID, and staging environment UUID via an approved channel.
3. Distinguish the **workspace slug** in the URL from the **UUIDs** in subject/audience.
4. Under **Repository settings → Pipelines → Deployments**, verify the staging environment exists.
5. Note which code sources can modify `bitbucket-pipelines.yml` and who can run deployment steps.

**Evidence:** URLs/UUIDs recorded securely without copying a JWT.

### 15.3. Part B — Reviewing Policy Before Execution

Learner and IAM owner cross-check the trust policy:

| Condition | Expected | Why is it needed? |
| --- | --- | --- |
| `Principal.Federated` | OIDC provider of the lab workspace. | Prevents trusting other issuers. |
| `aud` | Exact Audience from Bitbucket. | Ensures token was issued for the intended resource server. |
| `sub` | `{REPO_UUID}:{STAGING_UUID}:*`. | Restricts to staging steps of the lab repo. |
| Role permissions | Read-only on the designated test bucket/resource. | No deploy/write/delete rights. |
| Branch/actor | Runs only from approved branches/actors. | Prevents arbitrary users from declaring staging steps to obtain the role. |

**Do not proceed if any condition is unmet.** If you lack permission to inspect the policy, record `BLOCKED — IAM policy not reviewed`.

### 15.4. Part C — Running the OIDC Pipeline

1. Create/edit `bitbucket-pipelines.yml` in the lab repo per Section 8.2 YAML and review the change.
2. Have the IAM owner substitute the approved sandbox AWS account/role.
3. Verify the YAML sets `deployment: staging` and `oidc: true` **on the same step assuming the role**.
4. Confirm **no long-lived AWS credentials** exist in workspace/repository/deployment variables that could override web identity.
5. After merging per lab policy/permissions, run/observe the `main` branch pipeline.
6. Confirm the step creates the temp token file, AWS CLI assumes the role, and `get-caller-identity` returns the expected assumed-role ARN.
7. Inspect logs: no ID token, SecretAccessKey, SessionToken, full environment dump, or unfiltered STS response appears.
8. If the run fails, consult Section 12 diagnostics; **never unconditionally relax trust policies**.

### 15.5. Part D — Verifying Least Privilege and Negative Cases

**Positive checks (permitted):**

- `get-caller-identity` returns the expected staging role.
- If the IAM owner grants `s3:ListBucket` on the lab bucket, run one read-only listing on that bucket.
- Build logs confirm the operation ran on the expected source commit/step.

**Negative checks (safely conducted):**

- On paper, show that a production step subject `{REPO_UUID}:{PROD_UUID}:*` does not match staging trust `{REPO_UUID}:{STAGING_UUID}:*`.
- On paper, show that a different repository `{OTHER_REPO_UUID}:...` does not match trust.
- If the IAM owner allows testing in the **AWS sandbox**, verify with an unauthorized test step targeting the role; **never target a production role** or create jobs attempting to exploit out-of-scope permissions.
- Record expected `AccessDenied`, and if not executed live, mark **EXPECTED ONLY**—do not claim you observed the error live.

**Key criterion:** A negative test succeeds when **the cloud denies the role to an unauthorized identity**, not when a pipeline fakes a `PASSED` result.

### 15.6. Part E — Assessing Production Readiness Without Deploying

Answer:

1. If a contributor edits YAML to add `deployment: production`, which policies block them from running it?
2. Does the IAM production role's `sub` restrict **repo + production env**?
3. Is the production role isolated from the staging role?
4. Who approves releases, built artifacts, and IAM/YAML changes?
5. Does the pipeline run on Bitbucket-hosted or self-hosted runners? What network/secret risks exist?
6. How are tokens/sessions prevented from leaking into logs, artifacts, caches, and webhooks?
7. If AWS session credentials leak, who has authority to block/revoke sessions and audit CloudTrail?
8. Do merge checks verify the build on the right commit before deployment?

### 15.7. Lab Report Template

~~~text
Workspace/repository: ...
Branch / PR / source SHA: ...
Pipelines build ID / step ID: ...
Deployment environment: staging
OIDC issuer/audience source: Bitbucket repository settings
Repository UUID / environment UUID: ... (metadata only)
IAM OIDC provider / role ARN: ... (metadata allowed by policy)
Trust aud restricted: PASS / FAIL / NOT RUN
Trust repo + env sub restricted: PASS / FAIL / NOT RUN
Role permissions least-privilege: PASS / FAIL / NOT RUN
OIDC step enabled: PASS / FAIL / NOT RUN
get-caller-identity result: ... (ARN only / NOT RUN)
Read-only resource operation: PASS / FAIL / NOT RUN
Unexpected AWS static keys removed: PASS / FAIL / NOT RUN
Logs/artifacts do not expose credentials: PASS / FAIL / NOT RUN
Negative test: DENIED / EXPECTED ONLY / NOT RUN
Branch/deployment/merge checks: ...
CloudTrail/audit reviewed: PASS / FAIL / NOT RUN
Blockers and owner: ...
Decision: sandbox proof complete / remediation required
~~~

### 15.8. Evaluation Criteria

| Criterion | Passed when |
| --- | --- |
| **Flow comprehension** | Distinguishes Bitbucket ID token → STS exchange → temporary AWS session. |
| **Accurate claims** | Understands `iss`, `aud`, `sub`, and repo/environment/step UUIDs. |
| **Proper IAM** | Trust policy restricts repo + staging env; permissions are lab read-only. |
| **Proper YAML** | `oidc: true` in the right deployment step and token handled via temp file. |
| **No secret leakage** | No JWT/STS JSON printed; token file not cached/archived. |
| **No credential confusion** | Verifies CLI uses assumed role rather than legacy static keys. |
| **Deployment protection** | Branch/review/deployment gates exist beyond AWS trust. |
| **Negative check** | Demonstrates policy denies other repos/envs without faking live execution. |
| **Evidence** | Honest build ID, SHA, role metadata, and PASS/FAIL/NOT RUN status. |

## 16. Migrating from Long-Lived Access Keys to OIDC in Real Projects

Do not delete every old secret before planning rollback; perform a **controlled migration**, while avoiding keeping two high-privilege mechanisms active longer than needed.

### 16.1. Eight-Step Plan

1. **Inventory:** List variable names, owners, service permissions, consuming steps, and linked IAM users/keys; never copy secret values into docs.
2. **Classify environments:** Which permissions do PR tests, staging, production, packaging, and release jobs need?
3. **Design federation:** Choose issuer/audience, repo/env subject constraints, and separate roles per environment.
4. **Apply least privilege:** Create cloud roles in sandbox, verify with read-only operations and security review.
5. **Roll out to staging:** Switch staging steps to OIDC, verify assumed-role identity and logs.
6. **Prevent old key usage:** Remove legacy AWS environment variables/profiles from steps and verify cloud audits show the new role session.
7. **Revoke static keys:** Have the IAM owner deactivate/revoke old keys once the new flow stabilizes; confirm no valid consumers remain, handling rollback via IAM change control.
8. **Migrate production with approval:** Use dedicated IAM roles/permissions, branch/deployment checks, artifact provenance, and rollback runbooks.

### 16.2. Anti-Patterns During Migration

- Using one `AdministratorAccess` role for both staging and production to migrate "faster".
- Keeping old AWS access keys as permanent fallback on every step if OIDC fails.
- Believing `aws sts get-caller-identity` succeeded via OIDC while the CLI is actually reading static environment keys.
- Printing JWTs to logs to debug audience mismatches.
- Enabling OIDC on all PR pipelines and letting them assume production roles under repo-only trust.
- Treating `max-time: 5` as a guarantee that STS credentials expire in exactly 5 minutes.
- Dropping branch restrictions/merge checks when asked to separate OIDC environments.

### 16.3. When Is Migration Complete?

| Check | Evidence |
| --- | --- |
| Staging pipeline uses web identity | AWS CLI assumed-role identity, AWS audit logs, and YAML `oidc: true`. |
| No static AWS key dependency | No IAM user keys in related CI variables/profiles; old keys revoked. |
| Narrow trust | Issuer/audience/sub match repo/env; out-of-scope attempts denied. |
| Narrow permissions | Only necessary resources/actions; no overly broad shared role. |
| Production guards in place | Reviews, release approvals, deployment permissions, branch policy, and runner isolation. |
| Recoverability | Clear cloud IAM owner, rollback, audit, and incident response. |

## 17. Pre-Deployment OIDC Review Checklist

- [ ] Repository and workspace on Bitbucket Cloud accurately confirmed.
- [ ] **Issuer URL** and **Audience** retrieved from the real OIDC page, not guessed.
- [ ] Repository UUID and environment UUID obtained, and `sub` format understood.
- [ ] AWS IAM OIDC provider matches issuer/audience, not using another workspace's provider.
- [ ] Role trust enforces `sts:AssumeRoleWithWebIdentity` with exact `aud` and `sub` scoped to repo + environment.
- [ ] No arbitrary wildcards spanning all repositories or all environments.
- [ ] Trust does not assume AWS IAM supports `branchName` as an arbitrary condition key.
- [ ] IAM permissions allow only required resources/actions; explicit denies and resource policies checked.
- [ ] Staging/production use **separate IAM roles** with appropriate permissions.
- [ ] Step has `oidc: true` and `deployment` in the right place; production OIDC role not enabled on all PRs.
- [ ] AWS CLI/SDK configured properly with `AWS_ROLE_ARN` and `AWS_WEB_IDENTITY_TOKEN_FILE`.
- [ ] No leftover static keys/profiles causing the credential chain to pick the wrong identity.
- [ ] Token file placed outside artifacts/caches, permissions restricted, cleaned up per step.
- [ ] JWTs, STS temporary keys, full env, or verbose auth headers never logged.
- [ ] Pipeline uses reviewed images/runners; untrusted code never runs with production roles.
- [ ] PR reviews, branch restrictions, merge checks, and deployment permissions configured and verified.
- [ ] Cloud audit/CloudTrail has an owner who knows how to spot abnormal role assumptions.
- [ ] Runbook exists for leaked/out-of-scope tokens, sessions, or role assumptions.
- [ ] At least one **positive sandbox read-only check** executed, negative check planned, and results honestly recorded.
- [ ] Designated owner ready to revert safely if migration fails.

## 18. Key Takeaways

- **OIDC proves a Pipeline step's identity**; it is not an IAM permission and does not verify source code safety.
- Steps need `oidc: true` to receive `BITBUCKET_STEP_OIDC_TOKEN`; **never print the token** or put it in artifacts/caches.
- **Bitbucket JWTs and AWS STS credentials are two distinct things**: the auth token is exchanged for an **expiring IAM role session**.
- AWS trust policies verify **issuer, audience, and subject**; in Bitbucket, `sub` contains **repository UUID**, plus **environment UUID** for deployment steps.
- **Staging/prod roles must be separate** and grant only genuinely needed cloud permissions. Never use repo/env wildcards or `AdministratorAccess` to work around federation errors.
- AWS CLI can use `AWS_ROLE_ARN` + `AWS_WEB_IDENTITY_TOKEN_FILE` to assume roles automatically; no static `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` storage needed.
- `get-caller-identity` verifies AWS identity, **not** whether the role has service permissions; assume errors and resource permission errors must be investigated separately.
- **Deployment permissions, branch restrictions, merge checks, reviews, and runner isolation** remain mandatory based on risk; environment UUIDs do not replace human approval.
- OIDC integrates with AWS, GCP, Azure, or Vault, though **federation policies and token exchange syntax differ**.
- Temporary credentials can still be abused while valid. On suspected leak, **isolate workloads, block/revoke sessions per cloud policy, inspect audit logs, and fix the root cause**.

## Official References

- [Atlassian — Integrate Pipelines with resource servers using OpenID Connect](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Atlassian — Deploy on AWS using Bitbucket Pipelines OpenID Connect](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/)
- [Atlassian — OIDC authentication issues troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/oidc-authentication-issues-troubleshooting/)
- [Atlassian — OIDC incorrect audience troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-pipeline-build-failing-with-an-error-occurred-invalididentitytoken-when-calling-the-assumerolewithwebidentity-operation-incorrect-token-audience/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Step options, including oidc](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [AWS — AssumeRoleWithWebIdentity API](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRoleWithWebIdentity.html)
- [AWS CLI — Web identity and credentials](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-role.html)
- [AWS — IAM roles and trust](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles.html)
- [AWS — Revoke temporary IAM role credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html)
- [Google Cloud — Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation)
- [Microsoft — Workload identity federation](https://learn.microsoft.com/entra/workload-id/workload-identity-federation)
- [HashiCorp Vault — JWT/OIDC authentication](https://developer.hashicorp.com/vault/docs/auth/jwt)
