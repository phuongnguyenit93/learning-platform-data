# Deploying Staging via OIDC and Verifying Production Permissions

A development team already has a build/test pipeline on Bitbucket Cloud. The team wants to automatically deploy tested builds to the **Staging** environment, while allowing only a release group to proceed with deployments to **Production**. Cloud account credentials must not be stored as long-lived access keys in repository variables; the pipeline needs temporary cloud access whose issuer can be verified and scoped by environment.

This practice lab builds a deployment flow via **OpenID Connect (OIDC)** in Bitbucket Pipelines. Each step requiring AWS access receives an OIDC token from Bitbucket and exchanges it to assume an IAM role. The AWS trust policy restricts the role by repository and deployment environment UUID. On the Bitbucket side, Deployment permissions, branch restrictions, and a manual step protect the production flow. These two control layers complement each other: Bitbucket determines who/which branch may initiate a deployment; AWS determines which repository/environment token may assume a role and act on cloud resources.

This lab belongs to the **Practice** chapter of the **COLLABORATION_BITBUCKET** module. The module teaches collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and security. Content focuses on **Bitbucket Cloud Pipelines** integrated with AWS; if using Data Center/Server, OIDC must be implemented from an external CI provider with its own architecture—do not assume `BITBUCKET_STEP_OIDC_TOKEN` exists.

## 1. Practice Objectives

After completing this lab, learners will be able to:

1. Create deployment environments for Staging and Production in Bitbucket Cloud.
2. Locate the Identity Provider URL, Audience, Workspace UUID, Repository UUID, and Environment UUID.
3. Configure Bitbucket Cloud as an OIDC identity provider in AWS IAM.
4. Create two separate IAM roles for Staging and Production with least-privilege permissions.
5. Restrict AWS trust policies using the OIDC token's `aud` and `sub` claims.
6. Understand the `sub` structure containing repository UUID, environment UUID, and step UUID.
7. Enable `oidc: true` on the exact deployment steps.
8. Use `BITBUCKET_STEP_OIDC_TOKEN` to obtain temporary AWS credentials without storing long-lived access keys.
9. Separate staging deployment variables from production deployment variables.
10. Configure branch restrictions, a manual production step, and deployment permissions.
11. Prove that unauthorized users, wrong branches, or staging tokens cannot assume the production role.
12. Verify CloudTrail/STS caller identity and capture deployment evidence.
13. Troubleshoot OIDC issuer, audience, subject, role trust policy, and environment mapping errors.
14. Complete a change record with a Go/No-Go decision.

## 2. Lab Context and Architecture

### 2.1. Simulated Scenario

A repository `orders-api` lives in workspace `acme-platform`. The team uses:

- `main`: integration branch that has passed pull requests and merge checks.
- `Staging`: integration testing environment, allowing pipelines from `main` to deploy automatically.
- `Production`: customer environment where only Release Managers are permitted to proceed with deployments.
- A dedicated AWS account for the application, with S3 buckets or corresponding deployment resources.

The values `acme-platform`, `orders-api`, UUIDs, AWS account ID, role ARNs, and buckets in this lab are placeholders. Replace them with your sandbox values; never copy literal placeholders into a real environment.

### 2.2. Deployment Flow

```mermaid
flowchart TD
    A["Developer pushes feature branch"] --> B["Pull request + review"]
    B --> C["Merge checks pass"]
    C --> D["Merge into main"]
    D --> E["Build and test"]
    E --> F["Staging deployment step"]
    F --> G["OIDC token: repo UUID + staging UUID"]
    G --> H["AWS STS assumes Staging role"]
    H --> I["Deploy to Staging"]
    I --> J["Smoke / acceptance tests"]
    J --> K["Manual Production step"]
    K --> L["Bitbucket Production permission gate"]
    L --> M["OIDC token: repo UUID + production UUID"]
    M --> N["AWS STS assumes Production role"]
    N --> O["Deploy to Production"]
    O --> P["Verify deployment + audit evidence"]
```

If Staging tests fail, the pipeline stops before Production. If the acting user is unauthorized to deploy to Production, the Production step is blocked or paused waiting for an authorized user to resume. If a Staging token attempts to assume the Production role, the AWS trust policy must reject it because the environment UUID does not match.

### 2.3. Two Layers of Authorization

| Layer | Question Answered | Example |
| --- | --- | --- |
| Bitbucket deployment permission | Who can trigger/resume deployments in the environment? | Only group `release-managers` can proceed with Production. |
| Bitbucket branch restriction | Which branch may run deployments? | Production accepts deployments only from `main`. |
| AWS OIDC trust policy | Which repository/environment token can assume the role? | Only repository `orders-api` and environment Production. |
| AWS IAM permission policy | What can the role do on AWS? | Write only to the Production bucket or update a specific stack. |

Do not use one layer as a substitute for the other. Allowing a user to deploy in Bitbucket does not grant AWS permissions by itself; a valid AWS role trust policy also does not grant a user permission to click the Production button in Bitbucket.

## 3. Preparation Before Configuration

### 3.1. Required Permissions and Resources

The practitioner needs:

- Repository admin permission to configure Pipelines, deployments, and variables.
- Permission to manage deployment permissions if using custom user/group allowlists.
- AWS IAM admin permissions to create an OIDC provider, role trust relationships, and permission policies.
- A Bitbucket Cloud repository with Pipelines enabled.
- A `main` branch capable of running builds/tests.
- Two deployment environments: Staging and Production.
- Two separate target resources, e.g., buckets `orders-staging` and `orders-production`.
- Simulated Developers and Release Managers user groups.

**Custom deployment permissions in Bitbucket Cloud require the Premium plan.** Users need at least Repository Write to run pipelines; the deployment permissions list adds control over who may deploy to an environment. If the workspace lacks this feature, use existing admin-only deployment controls or an equivalent approval workflow while still keeping AWS IAM trust policies independent.

### 3.2. Placeholder Conventions

| Placeholder | Replace With |
| --- | --- |
| `<WORKSPACE_SLUG>` | Workspace slug in the OIDC issuer URL. |
| `<WORKSPACE_UUID>` | Workspace UUID in the example token payload. |
| `<REPOSITORY_UUID>` | Repository UUID, keeping curly braces if displayed with them. |
| `<STAGING_ENV_UUID>` | UUID of the Staging deployment environment. |
| `<PRODUCTION_ENV_UUID>` | UUID of the Production deployment environment. |
| `<OIDC_ISSUER_URL>` | Identity provider URL displayed in Bitbucket. |
| `<OIDC_AUDIENCE>` | Audience displayed in Bitbucket. |
| `<AWS_ACCOUNT_ID>` | Sandbox AWS account ID. |
| `<STAGING_ROLE_ARN>` | ARN of the Staging IAM role. |
| `<PRODUCTION_ROLE_ARN>` | ARN of the Production IAM role. |

Never construct UUIDs, issuers, or audiences manually from workspace names. Copy exact values from the repository's OpenID Connect settings and example payload.

### 3.3. Never Use Long-Lived Credentials

OIDC enables pipelines to obtain temporary credentials via federation. Never add long-lived `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` values to YAML, commits, artifacts, or logs. If the repository previously stored such keys, revoke/rotate them per secret management procedures after confirming all other consumers have migrated.

## 4. Creating Deployment Environments in Bitbucket

### 4.1. Opening Deployments

1. Open repository `orders-api`.
2. Select the More actions (…) menu next to the repository name.
3. Open **Settings → Pipelines → Deployments**.
4. Confirm `Staging` and `Production` environments exist.
5. If missing, create the environments and choose the right Staging or Production tier.
6. Record the exact environment names used in YAML.

When Pipelines is enabled, Bitbucket Cloud typically creates basic Test, Staging, and Production environments by default. They can be renamed or added as needed. In YAML, the `deployment` field must reference the exact configured environment name; default names commonly used are `test`, `staging`, and `production`.

### 4.2. Configuring Branch Restrictions

If your plan supports environment branch restrictions:

- Staging: allow `main` or the team's designated integration branch.
- Production: allow only `main`.
- Never allow feature branches or pull request branches to deploy directly to Production.

Branch restrictions on deployment environments provide an extra control layer. Simply declaring a pipeline only for `main` in YAML does not replace enforcing branch checks in environment settings when organization-level Bitbucket enforcement is needed.

### 4.3. Configuring Deployment Permissions for Production

With the Premium plan:

1. Select the **Production** environment under Deployments settings.
2. Open **Deployment permissions**.
3. Choose to restrict deployments to specified users/groups.
4. Add group `release-managers`.
5. Confirm and save.
6. Verify `Developers` is not in the Production allowlist.
7. Keep Staging configured per appropriate policy; automated pipeline deployment can remain enabled if human approval is not required there.

Key limits to remember:

- Each environment supports at most 100 users and groups combined.
- You can use existing admin-only deployment behavior or custom deployment permissions; do not combine both modes as two independent allowlists.
- A user with only Read access cannot trigger deployments even if added to the permission list; at least Write access on the repository is required.
- When deployment permissions are configured, scheduled or automatically triggered deployments to that environment may also halt/pause and require an authorized user to resume.

That last point is critical in this lab: if Production is guarded by deployment permissions, an automated pipeline may pause at the Production gate. This is protective behavior, not necessarily a YAML or OIDC bug.

## 5. Obtaining the OIDC Issuer, Audience, and UUIDs

### 5.1. Opening the OpenID Connect Page

1. Open the repository in Bitbucket Cloud.
2. Select More actions (…) → **Settings**.
3. Under Pipelines, open **OpenID Connect**.
4. Copy **Identity provider URL**.
5. Copy **Audience**.
6. Select each deployment environment from the dropdown to inspect its corresponding example payload.
7. Record the repository UUID, workspace UUID, and environment UUIDs from the payloads.

Atlassian displays UUIDs directly beneath the Example payload for configuring resource servers. Selecting different environments updates the payload accordingly. Use the Staging payload for the Staging UUID and the Production payload for the Production UUID.

### 5.2. Understanding Key OIDC Claims

Abbreviated example payload:

```json
{
  "sub": "{REPOSITORY_UUID}:{ENVIRONMENT_UUID}:{STEP_UUID}",
  "aud": "ari:cloud:bitbucket::workspace/WORKSPACE_UUID",
  "iss": "https://api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc",
  "repositoryUuid": "{REPOSITORY_UUID}",
  "workspaceUuid": "{WORKSPACE_UUID}",
  "deploymentEnvironment": "production",
  "branchName": "main",
  "stepUuid": "{STEP_UUID}"
}
```

The payload above is abbreviated; real tokens carry additional claims and actual values. In particular:

- `iss`: identity provider URL.
- `aud`: token audience.
- `repositoryUuid`: repository UUID.
- `workspaceUuid`: workspace UUID.
- `deploymentEnvironment`: environment name.
- `branchName`: pipeline branch.
- `sub`: subject evaluated by AWS in trust policies.

As documented by Atlassian, `sub` takes the form:

```text
{REPOSITORY_UUID}[:{ENVIRONMENT_UUID}]:{STEP_UUID}
```

If a step is not bound to a deployment environment, the Environment UUID portion is omitted. Consequently, to restrict an AWS role to Production, the step must specify `deployment: production`; enabling `oidc: true` without attaching an environment will not produce an environment-scoped subject.

### 5.3. Protecting the Token

An OIDC token is a bearer credential while valid. Never:

- Print `BITBUCKET_STEP_OIDC_TOKEN` to logs.
- Save the token into artifacts or caches.
- Commit the token to Git.
- Paste real tokens into public JWT decoding websites.
- Share tokens in tickets/chat.

To inspect claims, use the Example payload in Bitbucket or an approved internal tool. There is no need to expose real tokens to validate role configurations.

## 6. Creating the AWS OIDC Identity Provider

### 6.1. Adding the Provider in IAM

1. Sign in to the AWS console as an authorized administrator.
2. Open **IAM → Identity providers**.
3. Select **Add provider**.
4. Choose provider type **OpenID Connect**.
5. Paste the Provider URL copied from Bitbucket.
6. Paste the exact Audience copied from Bitbucket.
7. Complete provider creation.
8. Verify the provider URL and audience display accurately.

Do not type the issuer from memory or reuse another repository/workspace's audience. If an OIDC provider already exists, verify its issuer and audience match the current workspace/repository before reusing it.

### 6.2. Verifying the Provider

Cross-check:

| AWS Value | Bitbucket Source |
| --- | --- |
| Provider URL | Identity provider URL |
| Client ID/Audience | Audience |
| Workspace path in provider ARN | Workspace slug in issuer URL |
| Repository UUID | Example payload |
| Environment UUID | Staging/Production Example payload |

AWS must trust the exact issuer and audience. Even a single mismatched character causes `AssumeRoleWithWebIdentity` to fail with AccessDenied.

## 7. Creating Two Separate IAM Roles

### 7.1. Why Separate Roles?

Create:

- `BitbucketOrdersStagingDeployRole`: acts only on Staging resources.
- `BitbucketOrdersProductionDeployRole`: acts only on Production resources.

Separating roles ensures:

- Staging tokens cannot assume the Production role.
- Staging IAM permissions can differ from production as needed while remaining scoped.
- CloudTrail clearly identifies which role was assumed.
- Production permissions can be revoked or adjusted without disrupting staging.

Never share a single role with `AdministratorAccess` across both environments. IAM permission policies must restrict exact resource ARNs and required actions, e.g., uploading objects only to a designated bucket or updating a specific stack.

### 7.2. Staging Permission Policy

Example role deploying static assets that only needs to write to the Staging bucket:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::orders-staging"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::orders-staging/*"
    }
  ]
}
```

This illustrates a simple S3 use case. If deployments require CloudFormation, ECS, ECR, Lambda, or other services, add only the specific required actions and resources; never attach account-wide admin rights.

### 7.3. Production Permission Policy

The Production role targets dedicated resources:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::orders-production"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::orders-production/*"
    }
  ]
}
```

Do not grant access to the Staging bucket in the Production role unless explicitly required. If production needs to pull rollback artifacts, scope read access strictly to the artifact repository/bucket.

## 8. Restricting Roles with OIDC Trust Policies

### 8.1. Why Check Both Audience and Subject?

- **aud** confirms the token was issued for the intended audience/resource server.
- **sub** identifies the exact token subject; Bitbucket Cloud embeds the repository UUID and, when bound to an environment, the environment UUID.
- AWS allows role assumption only when the token is valid and all conditions in the trust policy hold.

Never leave a trust policy trusting an entire workspace if the role holds Production privileges. Atlassian notes that an initial trust policy might allow every repository in a workspace to assume a role; you must constrain **sub** further to accept only the intended repository/environment.

### 8.2. Trust Policy for Staging

Example trust relationship for the Staging role:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<AWS_ACCOUNT_ID>:oidc-provider/api.bitbucket.org/2.0/workspaces/<WORKSPACE_SLUG>/pipelines-config/identity/oidc"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "api.bitbucket.org/2.0/workspaces/<WORKSPACE_SLUG>/pipelines-config/identity/oidc:aud": "<OIDC_AUDIENCE>"
        },
        "StringLike": {
          "api.bitbucket.org/2.0/workspaces/<WORKSPACE_SLUG>/pipelines-config/identity/oidc:sub": "<REPOSITORY_UUID>:<STAGING_ENV_UUID>:*"
        }
      }
    }
  ]
}
```

Replace placeholders with actual values. For `REPOSITORY_UUID` and `STAGING_ENV_UUID`, use exact values from the example payload, including UUID curly braces if present. The trailing wildcard allows the step UUID to vary across runs while keeping the repository and environment locked.

### 8.3. Trust Policy for Production

The Production role uses the same issuer and audience, replacing the environment UUID with the Production UUID:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<AWS_ACCOUNT_ID>:oidc-provider/api.bitbucket.org/2.0/workspaces/<WORKSPACE_SLUG>/pipelines-config/identity/oidc"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "api.bitbucket.org/2.0/workspaces/<WORKSPACE_SLUG>/pipelines-config/identity/oidc:aud": "<OIDC_AUDIENCE>"
        },
        "StringLike": {
          "api.bitbucket.org/2.0/workspaces/<WORKSPACE_SLUG>/pipelines-config/identity/oidc:sub": "<REPOSITORY_UUID>:<PRODUCTION_ENV_UUID>:*"
        }
      }
    }
  ]
}
```

Both roles must have distinct subject patterns. If someone takes a Staging token and attempts to assume the Production role, the subject contains the Staging UUID and fails to match the Production trust policy.

### 8.4. Understanding Subject Limitations

The subject lets you scope by repository and deployment environment. Do not assume AWS can evaluate every claim visible in the payload—such as `branchName` or `deploymentEnvironment`—as condition keys. Atlassian notes that AWS supports only a specific set of claims in trust policies and embeds repository/environment identity into `sub` so AWS can enforce it.

Therefore:

- Use AWS trust policies to restrict repository + environment.
- Use Bitbucket environment branch restrictions to restrict branches.
- Use Bitbucket Deployment permissions to restrict who can trigger/resume.
- Use AWS permission policies to restrict actions/resources after assuming the role.

If a repository moves workspaces, an environment is deleted/recreated, or the OIDC provider changes, retrieve updated UUIDs/issuer/audience and update trust policies. Never rely on stale UUIDs after identity resources change.

## 9. Configuring the Pipeline YAML

### 9.1. Preparing Deployment Variables

Under **Repository settings → Pipelines → Deployments**, select each environment and create variables:

| Environment | Variable | Example Value |
| --- | --- | --- |
| Staging | `AWS_STAGING_ROLE_ARN` | ARN of Staging IAM role |
| Staging | `AWS_REGION` | `ap-southeast-1` |
| Staging | `STAGING_BUCKET` | `orders-staging` |
| Production | `AWS_PRODUCTION_ROLE_ARN` | ARN of Production IAM role |
| Production | `AWS_REGION` | `ap-southeast-1` |
| Production | `PRODUCTION_BUCKET` | `orders-production` |

Deployment variables are available only in steps/stages attached to the corresponding environment. They override repository and workspace variables. Never define the same role ARN name at the workspace level when Staging and Production roles must remain cleanly separated.

### 9.2. Example bitbucket-pipelines.yml

The following example:

- Runs the release flow only on pushes to `main`.
- Builds/tests and produces the `dist/` artifact.
- Deploys to Staging automatically via OIDC.
- Deploys to Production as a manual step, also via OIDC but assuming a different role.

```yaml
image: amazon/aws-cli:latest

pipelines:
  branches:
    main:
      - step:
          name: Build and test
          image: node:20
          script:
            - npm ci
            - npm test
            - npm run build
          artifacts:
            - dist/**

      - step:
          name: Deploy to Staging
          deployment: staging
          oidc: true
          script:
            - |
              set -eu
              umask 077
              token_file="$(mktemp)"
              trap 'rm -f "$token_file"' EXIT
              printf '%s' "$BITBUCKET_STEP_OIDC_TOKEN" > "$token_file"
              export AWS_ROLE_ARN="$AWS_STAGING_ROLE_ARN"
              export AWS_WEB_IDENTITY_TOKEN_FILE="$token_file"
              export AWS_ROLE_SESSION_NAME="bb-staging-$BITBUCKET_BUILD_NUMBER"
              export AWS_DEFAULT_REGION="$AWS_REGION"
              aws sts get-caller-identity
              aws s3 sync dist/ "s3://$STAGING_BUCKET/"

      - step:
          name: Deploy to Production
          deployment: production
          trigger: manual
          oidc: true
          script:
            - |
              set -eu
              umask 077
              token_file="$(mktemp)"
              trap 'rm -f "$token_file"' EXIT
              printf '%s' "$BITBUCKET_STEP_OIDC_TOKEN" > "$token_file"
              export AWS_ROLE_ARN="$AWS_PRODUCTION_ROLE_ARN"
              export AWS_WEB_IDENTITY_TOKEN_FILE="$token_file"
              export AWS_ROLE_SESSION_NAME="bb-production-$BITBUCKET_BUILD_NUMBER"
              export AWS_DEFAULT_REGION="$AWS_REGION"
              aws sts get-caller-identity
              aws s3 sync dist/ "s3://$PRODUCTION_BUCKET/"
```

This is a skeleton for practicing the flow; swap the `npm` commands and deploy commands to match your application. `amazon/aws-cli:latest` is illustrative; in real environments, pin verified image tags/digests and manage upgrades carefully.

### 9.3. Why Does a Step Need Both deployment and oidc?

- `deployment: staging` or `deployment: production` binds the step to the deployment environment and supplies the corresponding deployment variables/metadata.
- `oidc: true` enables OIDC for the step and populates `BITBUCKET_STEP_OIDC_TOKEN`.
- When a step binds to a deployment environment, the token subject includes the environment UUID so AWS trust policies can distinguish Staging from Production.
- `trigger: manual` requires a user to actively initiate the Production step after Staging finishes.

If `deployment` is omitted, the AWS token lacks the environment UUID in `sub`, so the Production trust policy in section 8 will fail to match. If `oidc: true` is omitted, the token variable is not injected and AWS CLI cannot assume the role via this flow.

### 9.4. Why Write a Temporary Token File?

AWS CLI supports web identity federation via these environment variables:

- `AWS_ROLE_ARN`
- `AWS_WEB_IDENTITY_TOKEN_FILE`
- `AWS_ROLE_SESSION_NAME`
- `AWS_DEFAULT_REGION`

The pipeline writes the token to a temporary file with restrictive permissions (`umask 077`) for AWS CLI to read, then deletes the file when the step exits. Never print the token to logs and never upload the token file as an artifact.

`aws sts get-caller-identity` verifies the assumed role identity. Cross-check the returned ARN against the expected Staging or Production role before running deployment commands.

## 10. Verifying Production Deployment Permissions in Bitbucket

### 10.1. Checking the User/Group Allowlist

Under **Repository settings → Pipelines → Deployments → Production**:

1. Confirm Deployment permissions are enabled.
2. Confirm group `release-managers` is in the list.
3. Confirm group `Developers` is not in the list.
4. Confirm practitioners hold at least Repository Write if they need to run pipelines.
5. Verify the environment's branch restriction permits only `main`.

Deployment permissions act as the user gate. They do not alter IAM trust policies and do not independently constrain AWS role permissions.

### 10.2. Testing with an Authorized User

1. Merge a reviewed PR into `main`.
2. Wait for build/test and Staging deployment to finish.
3. Open the Production manual step.
4. Sign in as a member of `release-managers`.
5. Select Run/Resume depending on pipeline state.
6. Confirm the production step proceeds.
7. Confirm `aws sts get-caller-identity` returns the Production role ARN.

### 10.3. Testing with an Unauthorized User

1. Use a `Developers` user not listed in the Production allowlist.
2. Open the same pipeline and attempt to proceed with the Production step.
3. Confirm Bitbucket prevents that user from triggering/resuming the deployment.
4. Record the blocked/paused state and environment name.
5. Do not add the user to the allowlist just to make the lab pass.

When Deployment permissions are configured, automated/scheduled deployments may also pause and require an authorized user to resume. This is documented Atlassian behavior; distinguish it from an AWS `AccessDenied` error.

## 11. Verifying Branch, PR, and Merge Permissions

### 11.1. Allow Only main to Deploy

Configure branch restrictions:

- Feature branches can push and open PRs per repository policy.
- `main` accepts changes only via PRs.
- PRs require approvals and passing build status per merge checks.
- The Production environment permits deployments only from `main`.

Merge checks verify PR conditions; deployment permissions verify who may deploy; AWS trust policies verify whether the token can assume the role. Never conflate these three mechanisms into a single policy.

### 11.2. Positive and Negative Branch Tests

- **Positive:** PR from `feature/login` to `main` with required approvals/build status merges cleanly and runs the staging pipeline.
- **Negative:** attempting to run Production from `feature/login`; branch/environment restrictions must block it.
- **Negative:** PR missing approvals or failing builds; merge checks must prevent merging as configured.

### 11.3. Never Place the AWS Production Role in Workspace Variables

Do not put the Production role ARN or production deploy secrets at workspace scope unnecessarily. Place the role ARN and bucket inside the Production environment's Deployment variables so steps not bound to Production cannot access them.

## 12. Executing the Lab Step by Step

### Phase A — Prepare Bitbucket

1. Enable Pipelines for the repository.
2. Confirm `bitbucket-pipelines.yml` is at the root.
3. Create Staging and Production environments.
4. Set branch restrictions so Production accepts only `main`.
5. Add `release-managers` to Production deployment permissions if using Premium.
6. Create separate deployment variables for each environment.

**Checkpoint A:** Both environments are visible and Staging/Production variables are cleanly separated.

### Phase B — Configure OIDC/AWS

1. Open OpenID Connect settings in Bitbucket.
2. Copy the issuer URL and audience.
3. Record the repository UUID, Staging UUID, and Production UUID from example payloads.
4. Create the AWS IAM OIDC provider.
5. Create the Staging role with the Staging trust policy and least-privilege S3 permissions.
6. Create the Production role with the Production trust policy and least-privilege Production permissions.
7. Store both role ARNs in the deployment variables of their respective environments.

**Checkpoint B:** Staging and Production have two separate IAM roles; the two subject patterns differ in Environment UUID.

### Phase C — Configure the Pipeline

1. Add the build/test step.
2. Add the Staging deployment step with `deployment: staging` and `oidc: true`.
3. Add the Production step with `deployment: production`, `trigger: manual`, and `oidc: true`.
4. Commit YAML to a test branch or `main` via the review workflow.
5. Confirm YAML passes Bitbucket's validator.

**Checkpoint C:** Pipeline displays Staging and Production in order; Production is a manual step.

### Phase D — Run Staging

1. Merge changes into `main`.
2. Observe build/test.
3. Observe Staging deployment.
4. Open logs and confirm no token value appears.
5. Verify `aws sts get-caller-identity` returns the Staging role.
6. Verify Staging target contents updated.

**Checkpoint D:** Staging deployment passes and CloudTrail logs the Staging role assumption.

### Phase E — Verify Production

1. Attempt to resume Production as an unauthorized user; confirm it is blocked.
2. Resume as a `release-managers` user.
3. Confirm the Production step assumes the Production role.
4. Confirm the AWS role writes only to Production resources.
5. Attempt to use the Staging token/subject against the Production trust policy in an IAM test; confirm `AccessDenied`.

**Checkpoint E:** Bitbucket blocks unauthorized users; AWS blocks wrong-environment tokens; Production deployment succeeds with valid user/branch/role.

## 13. Troubleshooting OIDC and Production Permissions

### 13.1. Common Errors Table

| Symptom | Possible Cause | Inspection/Fix |
| --- | --- | --- |
| Missing `BITBUCKET_STEP_OIDC_TOKEN` variable | Step lacks `oidc: true` or not running on Bitbucket Cloud Pipelines | Verify exact product and step OIDC option. |
| AWS reports AccessDenied on AssumeRoleWithWebIdentity | Trust policy mismatches issuer, audience, or subject | Compare issuer URL, `aud`, and `sub` against OIDC settings/example payload. |
| Staging assumes role, Production is rejected | Wrong Production UUID, subject pattern uses Staging UUID, or step lacks `deployment: production` | Select right Production payload; check `deployment` field and trust policy. |
| Both Staging and Production rejected | Wrong AWS OIDC provider URL/audience or wrong provider ARN in Principal | Verify provider URL, audience, workspace slug, and AWS account ID. |
| Token valid but role lacks deploy permissions | IAM permission policy missing action or wrong resource ARN | Inspect role policy and bucket/stack ARN. |
| `aws sts get-caller-identity` returns unexpected role | `AWS_ROLE_ARN` overridden or deployment variable in wrong scope | Check Deployment variables, Repository variables, and Workspace variables. |
| Production step cannot run/resume | User not in deployment allowlist or branch not permitted | Check Deployment permissions, Repository Write, and branch restrictions. |
| Pipeline pauses at Production despite auto trigger | Deployment permissions pause automated/scheduled deployments waiting for authorized resume | Verify permission gate behavior; authorized user resumes. |
| AWS CLI cannot find credentials | `AWS_WEB_IDENTITY_TOKEN_FILE` missing/unreadable or missing role env vars | Check temp file, permissions, `AWS_ROLE_ARN`, and `AWS_DEFAULT_REGION`. |
| Token expires mid-deployment | Step runs too long or token expired before STS call | Shorten step; obtain a fresh token in a new step if needed. |
| Pipeline targets wrong bucket | Missing deployment variables or overwritten by same-named variable | Check variable scope/precedence and verify bucket before write commands. |
| Production role assumed from unexpected branch | Branch/environment gate unconfigured or pipeline YAML defines deployment step on another branch | Restrict environment by branch and declare Production deployment only on approved branches. |

### 13.2. Distinguishing Bitbucket Errors from AWS Errors

| Error | Origin Layer | Signal |
| --- | --- | --- |
| User cannot trigger/resume | Bitbucket Deployment permissions | Pipeline step blocked/paused before script runs. |
| Branch cannot deploy | Bitbucket environment branch restriction | Deployment step disallowed from that branch. |
| Missing OIDC token | Pipeline step config/runtime | `BITBUCKET_STEP_OIDC_TOKEN` does not exist. |
| AssumeRoleWithWebIdentity AccessDenied | AWS trust policy | AWS STS rejects token before issuing credentials. |
| AccessDenied calling S3/CloudFormation | AWS permission policy or resource policy | Role assumed, but resource API operation denied. |

Never edit an IAM permission policy if the actual error is Bitbucket blocking the user from resuming a deployment. Never add a user to the allowlist if AWS is rejecting a subject for the wrong environment.

### 13.3. OIDC Claim Verification Checklist

1. Open Bitbucket Repository settings → Pipelines → OpenID Connect.
2. Confirm issuer URL and audience.
3. Select the exact deployment environment in the list.
4. Record repository UUID and environment UUID from the Example payload.
5. Confirm step YAML uses the exact deployment name.
6. Confirm `oidc: true` is on the exact step calling AWS.
7. Cross-check the subject pattern in the AWS trust policy.
8. Confirm the role ARN in the deployment variable matches the right environment.
9. Re-run in the sandbox and inspect caller identity.

Never paste real tokens into logs for debugging. UUIDs, issuer, and audience from the Example payload are sufficient to cross-check configuration.

## 14. Auditing and Deployment Evidence

### 14.1. Bitbucket Evidence

Save:

- Repository, branch, and commit SHA.
- Pull request URL, reviewers/approvals, and merge check results.
- Pipeline run URL and step names.
- Deployment environments and Staging/Production statuses.
- User who triggered/resumed Production.
- Deployment variable names and scopes; never record secret values in the change record.
- Branch/environment restriction results.

### 14.2. AWS Evidence

Save:

- IAM OIDC provider URL and audience.
- Staging/Production role ARNs.
- Deployed trust policy versions.
- Permission policies and allowed resource ARNs.
- CloudTrail events related to `AssumeRoleWithWebIdentity`.
- Role session name and caller identity.
- Timestamps of role assumption and deployment.
- Post-deployment resource verification results.

AWS STS returns temporary credentials; CloudTrail can record the web identity token subject. In this lab, the subject uses workspace/repository/environment/step UUIDs without embedding personal data into tokens or session names.

### 14.3. Sample Change Record

```yaml
change:
  repository: orders-api
  branch: main
  commit: "<COMMIT_SHA>"
  deployment:
    staging:
      environment: staging
      role: "<STAGING_ROLE_ARN>"
      result: pass
      caller_identity_verified: true
    production:
      environment: production
      role: "<PRODUCTION_ROLE_ARN>"
      approval_group: release-managers
      result: pass
      caller_identity_verified: true
  negative_tests:
    unauthorized_user: blocked_by_bitbucket
    staging_subject_to_production_role: denied_by_aws
    non_main_branch_to_production: blocked_by_branch_policy
  rollback:
    tested: true
    owner: platform-on-call
```

This is a simulated record for practice. In real environments, record the actual commit, run URL, event ID, and approvers for that deployment.

## 15. Rollback and Recovery

### 15.1. Staging Rollback

If Staging deployment fails:

1. Halt subsequent steps; do not proceed to Production.
2. Preserve pipeline logs and caller identity.
3. Restore the previous Staging artifact or configuration per runbook.
4. Run smoke tests.
5. Document root cause and open a fix PR.

### 15.2. Production Rollback

If Production deployment fails:

1. Trigger the organization's incident/change procedure.
2. Use the approved Production role to roll back per runbook.
3. Verify running version and health checks.
4. Inspect logs, metrics, and CloudTrail.
5. Notify owners per internal process.
6. Lock further deployments until a go-ahead decision is made.

Never use the Staging role to roll back Production. The Production role must only be used through the Production environment and authorized users/groups.

### 15.3. When Permissions Must Be Revoked

If role or pipeline misuse is suspected:

- Revoke or tighten the trust policy to block invalid repositories/environments.
- Remove users/groups from Production deployment permissions.
- Revoke any long-lived tokens/credentials if still present elsewhere.
- Inspect CloudTrail to identify active role sessions and actions performed.
- Rotate potentially exposed application secrets.
- Preserve evidence before clearing logs or altering configurations.

## 16. Acceptance Test Matrix

| ID | Scenario | Expected Result | Control Layer Tested |
| --- | --- | --- | --- |
| O01 | Pipeline step has `oidc: true` and `deployment: staging` | OIDC token present and subject includes Staging UUID | Bitbucket OIDC |
| O02 | Staging token assumes Staging role | STS returns temporary credentials | AWS trust policy |
| O03 | Staging role writes to staging bucket | Operation permitted | AWS permission policy |
| O04 | Staging role writes to production bucket | AccessDenied | AWS permission policy |
| O05 | Production step uses Production UUID | Subject matches Production role trust policy | Bitbucket OIDC/AWS |
| O06 | Staging subject attempts to assume Production role | AccessDenied | AWS trust policy |
| O07 | Token from another repository attempts to assume Production role | AccessDenied | AWS trust policy |
| O08 | `Developers` user attempts to resume Production | Bitbucket blocks | Deployment permissions |
| O09 | `release-managers` user resumes Production | Bitbucket allows continuation if other checks pass | Deployment permissions |
| O10 | Feature branch attempts Production deploy | Branch/environment restriction blocks | Bitbucket branch policy |
| O11 | PR lacks approvals/build check | Merge prevented per policy | Merge checks |
| O12 | `AWS_ROLE_ARN` points to Staging role in Production step | Caller identity mismatches expectation; test fails | Deployment variables |
| O13 | `oidc` option omitted from step | Missing token; role assumption fails | Pipeline YAML |
| O14 | Wrong audience in AWS provider/trust policy | STS rejects token | OIDC provider |
| O15 | Environment recreated and UUID changed | Old trust policy fails to match; UUID update required | Identity lifecycle |
| O16 | Production deployment permission pauses automated step | Step waits for authorized user resume | Bitbucket deployment gate |

**Acceptance condition:** O01–O16 must have recorded results and evidence. Negative tests O04, O06, O07, O08, O10, O11, O13, and O14 must be rejected by the intended control layer; never mark passing merely because a green pipeline ran without proving forbidden scenarios are blocked.

## 17. Pre-Production Enablement Checklist

**Bitbucket repository and pipeline**

- [ ] Repository is Bitbucket Cloud with Pipelines enabled.
- [ ] `bitbucket-pipelines.yml` is at the root of the used branch.
- [ ] Build/test and PR merge checks work.
- [ ] Staging/Production environments exist with exact names.
- [ ] Deployment steps declare exact environment names.
- [ ] OIDC enabled on every step calling AWS.
- [ ] Production step is manual or guarded by an equivalent approval gate.

**OIDC identity and trust policy**

- [ ] AWS OIDC provider created with exact Bitbucket issuer and audience.
- [ ] Separate Staging and Production trust policies exist.
- [ ] Subject pattern scopes tightly to repository and environment.
- [ ] No real tokens appear in logs, artifacts, caches, or tickets.

**AWS IAM**

- [ ] Staging role has permissions only on Staging resources.
- [ ] Production role has permissions only on Production resources.
- [ ] `AdministratorAccess` is not used for pipeline deployments.
- [ ] Role trust policies restrict both audience and subject.
- [ ] Caller identity verified before deploy commands.
- [ ] CloudTrail captures `AssumeRoleWithWebIdentity`.
- [ ] Role session name ties back to pipeline run/build number.

**Production permissions**

- [ ] Production environment allows only approved branches.
- [ ] Production Deployment permissions contain only authorized users/groups.
- [ ] Users hold at least Repository Write to run pipelines.
- [ ] `Developers` cannot trigger/resume Production.
- [ ] `Release Managers` can proceed with deployments when approved.
- [ ] Team understands scheduled/automated deployments may pause when custom permissions are enabled.

**Testing and rollback**

- [ ] Staging deployment succeeds.
- [ ] Production deployment succeeds via authorized user.
- [ ] Unauthorized users are blocked by Bitbucket.
- [ ] Staging subject cannot assume Production role.
- [ ] Other repositories cannot assume Production role.
- [ ] Disallowed branches cannot deploy to Production.
- [ ] Rollback runbook tested in sandbox.
- [ ] On-call owner and change record ready before cutover.

## 18. Self-Check Questions

**Q1.** What problem does OIDC solve when pipelines need AWS access?  
**Answer:** It lets pipelines use short-lived identity tokens to assume IAM roles without storing long-lived AWS access keys in Bitbucket.

**Q2.** What must the YAML file declare for a step to receive an OIDC token?  
**Answer:** Declare `oidc: true` inside the exact step that needs to access the resource server.

**Q3.** Through which variable does Bitbucket Pipelines provide the token?  
**Answer:** `BITBUCKET_STEP_OIDC_TOKEN`.

**Q4.** Where do you obtain the Identity Provider URL and Audience?  
**Answer:** Repository settings → Pipelines → OpenID Connect.

**Q5.** Why select a deployment environment when viewing the example payload?  
**Answer:** To identify the corresponding Environment UUID; this UUID appears in `sub` when a step binds to a deployment environment.

**Q6.** What is the general structure of a Bitbucket OIDC token's subject?  
**Answer:** Repository UUID, optional Environment UUID, and Step UUID.

**Q7.** Why create two separate IAM roles for Staging and Production?  
**Answer:** To isolate resource permissions, scope tokens by environment, and revoke/manage permissions independently.

**Q8.** Which claims should an AWS trust policy inspect?  
**Answer:** Audience to confirm the intended client/resource server, and subject to restrict repository/environment.

**Q9.** Why shouldn't an OIDC role be scoped only to a workspace?  
**Answer:** An overly broad trust policy would allow any repository in the workspace to assume the role; repository UUID and environment UUID must also be constrained.

**Q10.** Why must a deployment step have both `deployment` and `oidc`?  
**Answer:** `deployment` binds the step to the environment for its UUID/variables; `oidc` enables issuing an OIDC token for that step.

**Q11.** Why use a temporary token file with `umask 077`?  
**Answer:** So AWS CLI can read the token via web identity file with restricted file permissions, and remove the file when the step ends.

**Q12.** Should `BITBUCKET_STEP_OIDC_TOKEN` ever be printed to logs for debugging?  
**Answer:** No. It is a bearer token; use the example payload and verify issuer/audience/UUIDs instead of exposing real tokens.

**Q13.** What is the precedence order of deployment variables?  
**Answer:** Pipeline variables have highest precedence, followed by Deployment, Repository, and Workspace variables.

**Q14.** Which Bitbucket plan is required for custom deployment permissions?  
**Answer:** Premium plan.

**Q15.** Can a user with Read access who is added to the Production deployment allowlist deploy?  
**Answer:** No. Users need at least Repository Write to run pipelines.

**Q16.** Do deployment permissions affect automated/scheduled deployments?  
**Answer:** Yes. Such deployments may halt/pause and require an authorized user to resume.

**Q17.** How do deployment permissions differ from branch restrictions?  
**Answer:** Deployment permissions control who may deploy; branch restrictions control which branches may deploy.

**Q18.** If Bitbucket allows a user to resume Production but AWS returns `AccessDenied`, what should be checked?  
**Answer:** AWS OIDC provider, audience, subject pattern, environment UUID, role ARN, and permission policies.

**Q19.** If STS assumes the role successfully but S3 returns `AccessDenied`, where is the error likely located?  
**Answer:** IAM permission policy, resource ARN, bucket policy, or region—not the initial OIDC authentication step.

**Q20.** What is the minimum evidence to confirm a Production gate is secure?  
**Answer:** Authorized user deploys successfully; unauthorized user is blocked by Bitbucket; Staging/other-repository tokens cannot assume the Production role; branch policies and AWS resource permissions are all verified.

## 19. Key Takeaways

Deploying Staging via OIDC enables Bitbucket Pipelines to receive temporary AWS credentials without storing long-lived access keys. For AWS to distinguish environments, bind each deployment step to the exact environment and enable OIDC; the token subject then contains repository UUID, environment UUID, and step UUID. Create separate IAM roles for Staging and Production, check both audience and subject in trust policies, and scope permission policies strictly to corresponding resources. On Bitbucket, protect Production with branch restrictions, a manual step, and Deployment permissions for approved release groups. Bitbucket decides who/which branch may proceed with a deployment; AWS decides which token may assume a role and what that role can do. Acceptance must include both positive and negative tests, verifying caller identity, CloudTrail logs, and rollback evidence.

### Official References

- [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc): enabling OIDC, retrieving issuer/audience/UUIDs, claims, and scoping access by repository/environment.
- [Atlassian — Deploy on AWS using Bitbucket Pipelines OpenID Connect](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/): creating an AWS OIDC provider, IAM roles, step configuration, and subject-based trust policies.
- [Atlassian — Set custom deployment permissions for your environments](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): Premium requirement, user/group allowlist, Repository Write prerequisite, and behavior with automated deployments.
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): environments, deployment variables, branch restrictions, and Test → Staging → Production order.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): configuring `oidc` for steps and deployment environments.
- [Atlassian — OIDC authentication issues troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/oidc-authentication-issues-troubleshooting/): token errors, AWS environment variables, and IAM role setup.
- [AWS — AssumeRoleWithWebIdentity API](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRoleWithWebIdentity.html): how STS exchanges OIDC tokens for temporary credentials.
- [AWS — IAM and AWS STS condition context keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_iam-condition-keys.html): using audience/subject condition keys in IAM trust policies.
- [AWS — Request temporary security credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp_request.html): workflow for requesting temporary credentials via an OIDC provider.
