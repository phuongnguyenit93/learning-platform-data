# Granting Pipeline Permissions Using Temporary Identities

## 1. Why Shouldn't Pipelines Store Long-Lived AccessKeys?

In the **CLOUD_PROVIDERS_ALIBABA** module, learners practice deploying and operating applications on Alibaba Cloud: from accounts, RAM, VPC, ECS, OSS, RDS, containers, and serverless to monitoring and cost control. In the **CI/CD and GitOps** chapter, automated build/deploy systems often require permissions to **push images to Container Registry (ACR)**, **update applications on Container Service for Kubernetes (ACK)**, or **read/write artifacts in OSS**. The core question is: *how do we grant sufficient permissions for a single pipeline run without storing permanent access keys?*

For example, a team develops `orders-api` using Spring Boot, running on ACK. Whenever a merge happens on the release branch, a GitHub Actions workflow needs to build an image, push it to ACR, and update the GitOps manifest. A legacy approach creates a RAM user with `AliyunContainerRegistryFullAccess` and puts `AccessKeyId` and `AccessKeySecret` into CI secrets. Such keys can exist for years; if a job runs a malicious script or logs leak the secret, an attacker can use the key **outside the workflow's execution window**, and potentially even outside the repository.

A safer approach is **temporary identity**:

1. The pipeline proves it originates from a trusted repository/branch/environment via **OpenID Connect (OIDC)**, or runs on Alibaba Cloud infrastructure with an attached **RAM role**.
2. **Alibaba Cloud Security Token Service (STS)** verifies permission to assume the role and issues an `AccessKeyId`, `AccessKeySecret`, and `SecurityToken` **with an expiration time**.
3. The pipeline uses these temporary credentials to call required APIs; it is only allowed to perform actions permitted by the role's **RAM policy**.
4. When the job finishes, the credentials expire with the session; no long-lived AccessKey needs to be stored in the repository/secret store.

Lesson objectives:

- Distinguish between RAM user, RAM role, **trust policy**, **permission policy**, OIDC token, and STS credentials.
- Design permissions scoped by **job, environment, and resource** following the principle of least privilege.
- Configure OIDC federation between a CI provider and Alibaba Cloud RAM, specifically with **GitHub Actions**.
- Explain `iss`/`aud`/`sub` and how to avoid trusting arbitrary branches, forks, or unapproved workflows.
- Use `aliyun/configure-aliyun-credentials-action` and Alibaba Cloud CLI to verify temporary roles.
- Separate responsibilities among CI build/push, CD deploy, and **GitOps reconciliation** on ACK One.
- Manage TTL, credential exposure, audit/ActionTrail, emergency revocation, and STS incidents.
- Self-verify access denials, test staging/production authorization, and establish runbooks.

Examples use Alibaba Cloud RAM/STS, ACR Enterprise Edition, ACK/ACK One, and GitHub Actions. With GitLab/Jenkins/other CI tools, **the principles remain the same**, while claims, runners, OIDC issuers, and credential plugins differ; do not copy GitHub templates directly into other CI providers.

## 2. Threat Model: A Pipeline Is a High-Privilege Principal

A pipeline may process unreviewed source code, Internet dependencies, container build steps, shell scripts, Git hosting tokens, and cloud credentials. An `npm install`/`mvn package` step, Dockerfile `RUN`, or third-party action can execute arbitrary code inside the runner.

| Risk | Consequence | Primary Mitigation |
| --- | --- | --- |
| Static AccessKey leaked in logs/CI variables | Attacker reuses it after the job finishes | Short-lived OIDC/STS; never issue permanent AKs to pipelines. |
| Workflow from untrusted fork/PR receives production role | Hijacks push rights or deploys malicious code | Do not grant `id-token: write` to untrusted jobs; restrict `oidc:sub` and use GitHub environment protection. |
| Overly broad trust policy (`sub=*`, issuer-only check) | Any repo/workflow under the IdP can assume the role | Match exact issuer, audience, subject; separate roles by environment. |
| Role has `AdministratorAccess`/`cr:*` on all repos | Compromise of one pipeline allows destroying resources | Grant minimal verbs/resources; separate build, push, and deploy. |
| STS token has overly long TTL | Larger abuse window if token leaks | Keep TTL short enough for the job; protect logs, mask and clear credential configs upon completion. |
| Build job can modify approvals/trust policies | Bypasses release controls | Separate IAM admin, CI, and CD; use protected branches/environments. |
| Static kubeconfig committed to CI | Cluster access remains valid after the job finishes | Use temporary identities/short-lived kubeconfigs; revoke when unused. |
| Uncontrolled third-party action or artifact | Supply-chain compromise and credential exfiltration | Pin actions by commit SHA, scan code, protect dependencies, restrict egress. |
| GitOps controller granted unnecessary cluster-admin | One bad repo can alter the entire cluster | Scope repo/project/RBAC by namespace; protect the deployment repo and controller. |

**Short-lived credentials do not mean "unleakable."** STS still includes an AccessKey ID, AccessKey Secret, and SecurityToken that can be stolen during their validity window. OIDC reduces lifetime and eliminates long-lived secrets, but trust configuration, role permissions, workflow integrity, and runner protection remain critical layers.

## 3. Alibaba Cloud Permission Structure: Identity, Trust, and Permissions

### 3.1. A RAM Role Has No Permanent AccessKey

A **RAM user** can have long-lived AccessKeys. A **RAM role** does not own permanent keys: a trusted principal must **assume the role** to receive temporary credentials issued by STS.

| Concept | Role | Question It Must Answer |
| --- | --- | --- |
| **OIDC Identity Provider (IdP)** | Trusted source issuing JWTs | Was the token issued by the real GitHub/CI issuer? |
| RAM role **trust policy** | Controls who can assume the role and under what conditions | Which repository, environment, and audience are trusted? |
| **Permission policy** attached to role | Controls which APIs the role can call on which resources | Can it only push to a specific ACR repo, or delete the entire ACK cluster? |
| **STS session policy** (optional) | Narrows permissions within a single session | Which subset of permissions does this specific release job need? |
| **STS credentials** | Expiring temporary key pair and security token | How long are the credentials valid, and which role/session do they belong to? |
| **Kubernetes RBAC** | Controls operations inside an ACK cluster | Can the pipeline `patch deployments` in namespace `orders`? |

The **trust policy** and **permission policy** are **two separate documents**. A role might trust the exact GitHub repo yet still be granted overly broad permissions. Conversely, a role may only allow pushing to a specific ACR repository, but if its trust policy accepts any GitHub repo, an attacker can use that narrow push permission to overwrite your image.

### 3.2. AssumeRole and AssumeRoleWithOIDC

| Mechanism | How the Principal Proves Identity | When Appropriate |
| --- | --- | --- |
| `AssumeRole` | An existing RAM user/role with credentials allowed by the trust policy | Self-hosted runner on ECS, delegated role, cross-account from a valid Alibaba Cloud principal. |
| `AssumeRoleWithOIDC` | JWT issued by an external OIDC IdP | GitHub Actions/GitLab CI/OIDC-capable workloads without an Alibaba Cloud AccessKey. |
| **ECS instance RAM role** | ECS instance metadata/credential provider issues temporary STS | Self-hosted runner on ECS with an attached dedicated identity. |
| **ACK RRSA/OIDC** | ServiceAccount projected OIDC token used to assume a RAM role | Runner/automation running in an ACK Pod with an isolated service account. |

The **`AssumeRoleWithOIDC` call does not require signing the request with an AccessKey**: identity is proven using the IdP's JWT, role ARN, provider ARN, and trust conditions. RAM/STS returns temporary credentials when all conditions pass. With standard `AssumeRole`, the calling principal must have `sts:AssumeRole` permission via policy and be trusted by the role.

Per current STS API documentation, the default `DurationSeconds` is **3600 seconds**, minimum **900 seconds**, and maximum per the role's `MaxSessionDuration`; for instance, `1800` suits short jobs. A session policy only **restricts**—never expands—role permissions: effective permissions are the intersection of role policies and the session policy. Issuing a new STS token does not automatically invalidate older tokens; multiple tokens for the same role can coexist until they expire.

## 4. OIDC Flow from GitHub Actions to Alibaba Cloud

```mermaid
sequenceDiagram
    participant GH as GitHub Actions trusted job
    participant IDP as GitHub OIDC provider
    participant STS as Alibaba Cloud STS
    participant RAM as RAM role / policies
    participant ACR as Container Registry
    GH->>IDP: Request OIDC JWT with audience
    IDP-->>GH: Signed short-lived JWT (iss/aud/sub)
    GH->>STS: AssumeRoleWithOIDC (JWT, provider ARN, role ARN, session)
    STS->>RAM: Validate IdP, trust policy, conditions
    RAM-->>STS: Trusted + role permissions
    STS-->>GH: STS AccessKeyId/Secret/SecurityToken + expiry
    GH->>ACR: API GetAuthorizationToken using STS
    ACR-->>GH: Temporary registry username/password
    GH->>ACR: Docker push according to role permissions
    Note over GH,ACR: Logs must never expose JWT/STS/registry password
```

A GitHub Actions job requests an ID token using `permissions: id-token: write`. This allows the job to **receive a JWT from the GitHub OIDC provider**; it does **not** implicitly grant write permissions on Alibaba Cloud resources. Alibaba Cloud decides whether to accept the JWT for the RAM role; the role permission policy determines the scope after assumption.

Important claims:

| Claim | Illustrative Value | Usage |
| --- | --- | --- |
| `iss` | `https://token.actions.githubusercontent.com` | Must match the issuer URL in the OIDC IdP and `oidc:iss` trust policy. |
| `aud` | `sts.aliyuncs.com` | Must match the audience requested by the action and the client ID in the IdP/`oidc:aud`. |
| `sub` | `repo:example-org/orders-api:environment:production` | Matches the exact allowed workload context; format depends on GitHub repository and job environment. |
| `iat`, `exp` | JWT issued-at/expiration timestamps | STS only accepts time-valid tokens. |
| `repository`, `ref`, `environment` | Per-job GitHub metadata | Useful for auditing and policies; Alibaba Cloud trust conditions support keys `oidc:iss`, `oidc:aud`, `oidc:sub`. |

### 4.1. Important 2026 Detail: GitHub `sub` May Contain Immutable IDs

According to the [GitHub OIDC reference](https://docs.github.com/en/actions/reference/security/oidc), repositories **created on or after July 15, 2026** have a default subject format **containing owner ID and repository ID**; older repos keep the legacy format unless changed, and renamed/transferred repositories may switch formats. Therefore, **do not assume every GitHub repo uses `repo:owner/name:...`**.

| Context | Legacy Subject Example | New Format Example with IDs |
| --- | --- | --- |
| Push to branch `main` | `repo:example-org/orders-api:ref:refs/heads/main` | `repo:example-org@123456/orders-api@789012:ref:refs/heads/main` |
| Job using environment `production` | `repo:example-org/orders-api:environment:production` | `repo:example-org@123456/orders-api@789012:environment:production` |
| Job from pull request | `repo:example-org/orders-api:pull_request` | Similar, with owner/repo IDs in the namespace segment. |

The IDs in the table are **examples**, not real organization IDs. Before finalizing a trust policy, verify the repo's actual OIDC subject configuration in GitHub; if inspecting the token in a test job, **only decode permitted claims—never store/print raw JWTs**. Use **`StringEquals` with an exact `sub`** (plus issuer/audience), avoiding wildcards open to the whole organization. When a job uses an environment, `sub` is typically based on the environment rather than the branch; therefore, use **GitHub environment protection/branch restrictions/required reviewers** to prevent untrusted branches from claiming production access.

## 5. Configuring the OIDC Identity Provider and Trust Policy in RAM

### 5.1. Creating the IdP

A RAM administrator navigates in **RAM console → Integrations → SSO → Role-based SSO → OIDC → Create IdP**, or uses the corresponding API:

1. **Issuer URL:** `https://token.actions.githubusercontent.com`.
2. **Client ID/audience:** `sts.aliyuncs.com` if the GitHub action is configured to request this audience. An organization can choose another audience like `github-actions`, but **IdP + trust policy + action input** must align.
3. **Fingerprint/CA thumbprint:** retrieve and verify via the RAM console mechanism; monitor when the issuer updates certificates.
4. Record the **OIDC provider ARN** from the console, e.g., `acs:ram::1234567890123456:oidc-provider/github-ci`.

Only administrators should be allowed to create/modify trust providers; regular pipelines do **not** need permission to create OIDC IdPs or alter trust policies.

### 5.2. Creating a Role with the IdP as Trusted Entity

In RAM → Roles, create a dedicated role for production pushes, e.g., `orders-acr-push-prod`, selecting **OIDC identity provider** as the trusted entity. Then configure the trust policy:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "acs:ram::1234567890123456:oidc-provider/github-ci"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "oidc:iss": "https://token.actions.githubusercontent.com",
          "oidc:aud": "sts.aliyuncs.com",
          "oidc:sub": "repo:example-org/orders-api:environment:production"
        }
      }
    }
  ]
}
```

**This template is for repositories using the legacy `sub`.** For newer repositories with immutable IDs, replace `oidc:sub` with the actual value like `repo:example-org@123456/orders-api@789012:environment:production`. Replace account ID, IdP name, and repo/environment with verified real values—do not copy placeholders. Alibaba Cloud uses `Action: "sts:AssumeRole"` in the OIDC trust policy per the RAM role creation documentation for IdPs, while the **externally invoked API is `AssumeRoleWithOIDC`**.

**Do not** configure only `oidc:iss` and `oidc:aud` without `oidc:sub`: any GitHub repo/job able to request a JWT with the same audience could attempt to assume the role. Do not use `StringLike: {"oidc:sub":"repo:example-org/*"}` for a production role without genuine justification and additional controls.

### 5.3. Production Role Trust Does Not Replace GitHub Environment Protection

In GitHub repository settings:

- Create a **`production` environment**, configure required reviewers, restrict deployable branches/tags, and enable protection rules supported by your GitHub plan.
- Use **protected main** and mandatory reviews so workflows cannot be altered to run malicious code.
- Run the deploy job with `environment: production`; the OIDC `sub` must match accurately.
- Grant `id-token: write` only to **jobs that need a cloud role**, never to untrusted PR workflows.
- Block fork/PR workflows or `pull_request_target` from executing untrusted code with cloud permissions; separate PR build/test from release/publish.
- Pin third-party actions by vetted **full commit SHA** in production; `@v1` tags are for illustration only and can shift when upstream tags move.

**Limitation to remember:** if the subject matches an environment, the `main` branch is not necessarily encoded in the default `sub`. Environment policies, branch protection, and workflow triggers are mandatory layers. When stricter policies are needed, consider GitHub custom OIDC subject claims alongside RAM's `oidc:sub` matching capabilities.

## 6. Attaching Least-Privilege Permission Policies by Task

### 6.1. ACR Push Permissions Without Registry Administration

For ACR, **`cr:GetAuthorizationToken`** issues temporary registry login credentials, while **`cr:PushRepository`** allows pushing images to a repository. Per ACR Enterprise Edition `GetAuthorizationToken` API docs, this action uses `Resource: "*"`; repository pushes can be scoped by repository ARN depending on edition/region.

An **illustrative template for administrators to convert into a formal policy**:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["cr:GetAuthorizationToken"],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": ["cr:PushRepository"],
      "Resource": [
        "<REPOSITORY_ARN_MATCHING_YOUR_ACR_EDITION_AND_REGION>"
      ]
    }
  ]
}
```

Replace the ARN placeholder with real resources from [ACR repository access control](https://www.alibabacloud.com/help/en/acr/user-guide/repository-access-control) and policy validation tools. ACR Enterprise Edition may require additional metadata read or flow-specific actions; **add actions incrementally based on actual errors and API docs**, rather than attaching `AliyunContainerRegistryFullAccess` just to fix one push failure. If the pipeline also needs to **pull** a private base image, grant `cr:PullRepository` on the specific source repository (or use a separate mirror/credentials).

For ACR Enterprise Edition, `GetAuthorizationToken` returns `TempUsername` and `AuthorizationToken`, and the registry token typically defaults to roughly **1 hour** validity; if called via STS, its validity cannot exceed the STS token's remaining lifetime. Temporary registry username/password **are not identical** to STS AccessKeys; never pass `ALIBABA_CLOUD_ACCESS_KEY_SECRET` directly as the Docker password.

### 6.2. Roles Separated by Environment and Stage

| Role | Trusted Principal | Typical Minimum Permissions | Should Not Have |
| --- | --- | --- | --- |
| `ci-read-pr` | Untrusted PR workflow; usually **no cloud role** | Build/test public deps with read-only Git token | `cr:PushRepository`, ACK deploy, KMS secret admin. |
| `ci-acr-push-staging` | Protected staging workflow | Push staging repo, read needed registry metadata | Production deploy, delete registry instance. |
| `ci-acr-push-prod` | Approved production environment | Push exact production repo or promote approved digest | Manage RAM policies, cluster-admin. |
| `cd-ack-deploy-prod` | Protected deploy workflow or appropriate CD controller | ACK cluster access + namespace-level RBAC to update Deployment | Edit Nodes/CRDs/cluster roles, read all Kubernetes Secrets. |
| `ci-oss-artifact` | Dedicated build job | `oss:PutObject` on exact artifact prefix/bucket | `oss:*` across all buckets or delete production data. |

An STS role holds a **permission policy on cloud resources**, and an optional **session policy** can only narrow it. Separating staging and production roles prevents a compromised workflow from bypassing release controls. Pipelines do not need `ram:CreateRole`, `ram:AttachPolicyToRole`, or `ram:UpdateAssumeRolePolicy`.

### 6.3. ACK Requires Both RAM and Kubernetes RBAC

In ACK, deployment permissions are not just assigning `AliyunCSFullAccess`. You must distinguish:

1. **RAM cloud permissions:** whether the role can access ACK APIs/kubeconfig and query clusters within its granted scope.
2. **Kubernetes RBAC:** what the user/role can do inside the cluster, in which namespaces, and on which resources/verbs.

A deployer typically only needs `get/list/watch/patch/update` on **Deployments** in namespace `orders`, viewing Pods/events, and possibly updating ConfigMaps depending on workflow. Never grant `cluster-admin` or read access to all Kubernetes Secrets by default. **The ACK console manages custom ClusterRoles/RBAC mapped to RAM identities**; if your design needs custom RoleBindings, verify cluster/edition support rather than assuming a standard RoleBinding automatically maps the kubeconfig identity.

**Kubeconfig is also a credential.** ACK can issue time-limited kubeconfigs or separate credential material; merely using `AssumeRoleWithOIDC` does not automatically make an existing static kubeconfig short-lived. Prefer temporary kubeconfigs in pipelines and verify the kubeconfig is issued for **the exact assumed role**; never store it in repositories, artifacts, or GitHub Actions caches. When revocation is needed, handle it separately per [ACK kubeconfig management](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubeconfig-operation-guide/).

## 7. GitHub Actions: Requesting STS Per Job Without Storing AccessKeys

### 7.1. Prerequisites Before Running the Workflow

The security/platform team creates upfront:

1. OIDC IdP for `https://token.actions.githubusercontent.com`, registering audience `sts.aliyuncs.com`.
2. RAM role `orders-acr-push-prod` with a trust policy matching the actual `sub` of the GitHub `production` environment.
3. Role policy allowing `GetAuthorizationToken` and pushing to the exact ACR repo.
4. GitHub `production` environment with required approvals and branch restrictions.
5. GitHub repository variables `ALIBABA_OIDC_PROVIDER_ARN`, `ALIBABA_ROLE_ARN`, and `ACR_INSTANCE_ID` (ARNs/IDs may be non-secret metadata, but view/edit permissions should still be restricted per policy). Do not create a long-lived `ALIBABA_CLOUD_ACCESS_KEY_SECRET`.

### 7.2. Workflow Verifying Temporary Identity

Example workflow performing only an **STS identity check**—no actual push or deployment. Apply only after trust policies and environment protections are in place:

```yaml
name: Verify temporary Alibaba Cloud identity

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify-identity:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      - uses: aliyun/setup-aliyun-cli-action@v1
      - name: Assume Alibaba Cloud role using OIDC
        uses: aliyun/configure-aliyun-credentials-action@v1
        with:
          oidc-provider-arn: ${{ vars.ALIBABA_OIDC_PROVIDER_ARN }}
          role-to-assume: ${{ vars.ALIBABA_ROLE_ARN }}
          role-session-name: ci-prod-${{ github.run_id }}
          role-session-expiration: 1800
          audience: sts.aliyuncs.com
      - name: Verify caller role (never print credentials)
        run: aliyun sts GetCallerIdentity --region ap-southeast-1
```

Replace `@v4`/`@v1` with vetted **full commit SHAs** in production and verify action/SDK compatibility with GitHub's Node runtime. Tags are used here for readability in public documentation. `role-session-name` should only contain characters accepted by RAM and helps ActionTrail correlate workflow runs.

The `GetCallerIdentity` output displays the assumed-role ARN/session used by the job **without printing AccessKey Secret or SecurityToken**. Never test by running `echo` on the whole environment; actions may export STS credentials into environment variables accessible to subsequent steps in the same job. Therefore, **place only trusted build/deploy steps after credentials are obtained**, and control dependencies, scripts, and third-party actions.

### 7.3. Why Doesn't a PR Job Need `id-token: write`?

A safe job-splitting pattern:

- `test-pr` runs unit tests, SCA, linter, and builds images **without pushing**, has no `id-token: write`, and cannot access the production environment.
- `publish-staging` runs after merging to a protected branch, with an OIDC role restricted to pushing to staging.
- `publish-prod` or `promote-prod` runs after environment approval, receives a narrowly scoped production role, and records the image digest.

Even though `id-token: write` only requests a JWT from GitHub, role trust on the Alibaba Cloud side is the decisive boundary; **avoid exposing side-effect roles to untrusted PRs**, since a branch in the repo can run untrusted scripts if workflows lack controls.

## 8. Pushing ACR Images with Short-Lived Tokens After Role Assumption

### 8.1. Two Credential Layers, Not One

Immediately after OIDC role assumption, the pipeline receives **STS temporary credentials** to call Alibaba Cloud APIs. However, the Docker Registry protocol requires a **registry username/password**. With ACR Enterprise Edition, the `GetAuthorizationToken` API issues temporary login credentials containing `TempUsername` and `AuthorizationToken`; their validity is capped by the STS TTL when called via STS. Thus, a push flow takes two steps:

1. OIDC JWT → STS credentials → call `cr:GetAuthorizationToken` API for the specific ACR instance.
2. Extract temporary registry username/password → `docker login --password-stdin` → `docker push` to the repository permitted by the role.

Do not use `ALIBABA_CLOUD_ACCESS_KEY_SECRET` (STS secret) as the Docker Registry password, and do not confuse the temporary registry password with an API key for ACK/KMS. Notably, `cr:GetAuthorizationToken` grants permission to generate registry login credentials, yet **`cr:PushRepository` is still required** to push to the allowed resource.

### 8.2. Example Publish Step in GitHub Actions

Assume the publish job has **run build/test/scan before receiving cloud credentials**, already holds a local image tagged `orders-api:candidate`, and `aliyun/configure-aliyun-credentials-action` succeeded. Place the following under `steps` in an **approved job**; `ACR_REGISTRY` is the exact domain from the ACR console:

```yaml
- name: Publish vetted image to ACR
  shell: bash
  env:
    ACR_INSTANCE_ID: ${{ vars.ACR_INSTANCE_ID }}
    ACR_REGISTRY: ${{ vars.ACR_REGISTRY_DOMAIN }}
    CLOUD_REGION: ap-southeast-1
    IMAGE_TAG: ${{ github.sha }}
  run: |
    set -euo pipefail
    set +x

    # STS credentials have been provided to the CLI by the OIDC action.
    # Requires Alibaba Cloud CLI and jq available on the runner.
    response="$(aliyun cr GetAuthorizationToken \
      --InstanceId "$ACR_INSTANCE_ID" \
      --region "$CLOUD_REGION")"
    username="$(printf '%s' "$response" | jq -r '.TempUsername')"
    password="$(printf '%s' "$response" | jq -r '.AuthorizationToken')"
    test -n "$username"
    test -n "$password"
    test "$username" != null
    test "$password" != null

    printf '%s' "$password" | docker login \
      "$ACR_REGISTRY" --username "$username" --password-stdin
    unset response username password

    docker tag orders-api:candidate \
      "$ACR_REGISTRY/team/orders-api:$IMAGE_TAG"
    docker push "$ACR_REGISTRY/team/orders-api:$IMAGE_TAG"
    docker logout "$ACR_REGISTRY"
```

This is an **illustrative pipeline snippet**, not a complete build/test workflow. Verify the API name, CLI version, `--region` syntax, and response schema for your ACR instance/edition. Never print the `response` variable since it contains a password; runner containers/VMs must also be protected from dumps or log tracing. On self-hosted runners, protect Docker credentials/caches and wipe the workspace after the job; if a command fails before `docker logout`, include a **cleanup/`finally` step** or `trap` to ensure logout/cleanup.

**Do not push with a mutable `latest` tag** as the sole release identifier. Push images tagged by commit SHA or release version, record the artifact's **OCI digest** after pushing, and use **that exact digest** in staging/production manifests. ACR scanning, SBOMs, signing, and admission gates should reference the digest; the pipeline must wait for scan completion/approval before promoting the digest to production.

### 8.3. Choosing TTL Based on Operation Duration

The OIDC action example uses `role-session-expiration: 1800` (30 minutes). If build/test takes 25 minutes before assuming the role, plenty of time remains for pushing; if you **assume upfront** and spend 40 minutes running integration tests, STS may expire before calling ACR.

Operational rules:

- Run compile/test/scan **before** the step that obtains production credentials.
- Assume the role **close to usage time**, picking a TTL short enough for the task—no need to set 12 hours just because jobs are occasionally slow.
- For jobs exceeding the TTL, split into jobs/stages and request a fresh STS session in the next stage. If a credential provider claims auto-refresh, **verify it in practice** rather than assuming every action or CLI refreshes automatically.
- Monitor session expiration; `InvalidSecurityToken.Expired`/`ExpiredToken` errors warrant checking timing, clock sync, and refresh logic, not falling back to static AccessKeys.
- At job end, run Docker logout, delete temporary credential config files, and destroy ephemeral runners per policy. STS tokens remain valid until expiration, so **do not** treat cleanup as immediate token revocation.

## 9. Self-Hosted Runners on ECS/ACK and Other CI Providers

Not every pipeline runs on GitHub-hosted runners. Some organizations use Jenkins, GitLab CI, or GitHub self-hosted runners on ECS/ACK:

| Runner | Preferred Method | Key Controls |
| --- | --- | --- |
| **ECS self-hosted runner** | ECS instance RAM role + SDK/CLI credential provider, or scoped AssumeRole | Do not let multiple untrusted projects share one instance with a privileged role; protect the metadata endpoint. |
| **ACK Pod runner** | RAM Roles for Service Accounts (RRSA)/OIDC from the exact ServiceAccount | Scope permissions per namespace/SA, restrict hostPath/privileged/pod escape, avoid broad node roles. |
| **GitHub-hosted runner** | GitHub OIDC → `AssumeRoleWithOIDC` | Protect repo/branch/environment, verify `iss/aud/sub` and action supply chain. |
| **GitLab/Jenkins with OIDC issuer** | Create RAM OIDC IdP matching issuer/audience/subject issued by the runner | Do not copy GitHub issuer/subject; verify actual claims and trust policies. |
| **External runner without OIDC** | Consider federation or a governed credential broker; temporarily assume roles from a low-privilege principal when forced | Reject permanent root AccessKeys; maintain a roadmap to eliminate bootstrap keys and enforce rotation. |

### 9.1. ECS Instance Roles Do Not Solve Shared-Runner Isolation

An ECS instance RAM role supplies temporary credentials via instance metadata. Any process on the machine able to reach the metadata endpoint or credential broker can claim those credentials without additional isolation. Therefore:

- Use **ephemeral runners per project/trust level**; never run anonymous fork PRs on the same runner that holds a production role.
- Separate OS users/process namespaces/container isolation and restrict network egress.
- Attach only **least-privilege roles**, never `AdministratorAccess` on CI runners.
- Restrict instance metadata access from containers that do not need it; test SDK behavior when metadata requests fail.
- Prevent arbitrary jobs from calling RAM `AssumeRole` into production roles without strict trust policies/approvals.

### 9.2. ACK RRSA for Jobs Running in Pods

For runners executing on ACK:

1. Enable/configure the OIDC issuer and RRSA per your supported ACK version.
2. Create a RAM role trusting a **specific ServiceAccount**, not an entire namespace/cluster unless required.
3. Attach policies solely for the needed steps (ACR push, OSS artifacts, or ACK reads).
4. Configure the runner to use an SDK/CLI credential provider supporting OIDC token files; avoid storing RAM user AccessKeys in Kubernetes Secrets.
5. Restrict container privileges, volume mounts, service account token automounting, and co-scheduling trusted jobs with untrusted jobs.

A **Pod ServiceAccount token** and **Alibaba Cloud STS** are two different tokens; RRSA exchanges the workload's OIDC token for STS credentials. Successfully obtaining an identity inside a Pod does not guarantee permission to call every product API: RAM policies still govern authorization.

### 9.3. Comparing OIDC and AssumeRole Chaining

In setups with ECS-role runners, the SDK can obtain STS from ECS and then call `AssumeRole` into a narrow task role. This helps with **cross-account**, environment isolation, and session auditing. However, every role chain requires mutual trust, appropriate TTLs, and least-privilege policies; overly long chains complicate debugging and may cap session lifetimes.

Direct **OIDC federation** from CI jobs is usually preferable when the CI provider supports it, because **no RAM user AccessKey is needed for bootstrapping**.

## 10. Permissions for CI and GitOps CD Are Two Different Problems

**CI (build & publish)** builds and verifies artifacts. **CD/GitOps** makes the cluster run the approved version. With **ACK One GitOps**, managed Argo CD watches a declarative Git repository and reconciles desired state onto the cluster.

```mermaid
flowchart TD
    C["Developer PR"] --> T["CI tests + SCA + image scan<br/>no production credentials"]
    T --> B["Build image + SBOM"]
    B --> P["Trusted publish job<br/>OIDC → STS ACR push role"]
    P --> A["ACR image@sha256:digest<br/>scan/sign policy"]
    A --> G["Update GitOps desired manifest<br/>through reviewed PR"]
    G --> H["Protected GitOps main<br/>approved release"]
    H --> R["ACK One GitOps / Argo CD<br/>reconcile with independent identity"]
    R --> K["ACK namespace-scoped deployment"]
    K --> V["Verify image digest, health and SLO"]
```

### 10.1. Pull-Model GitOps

Recommended model when using ACK One GitOps:

1. CI uses an **STS role that only pushes to ACR**, needing no production kubeconfig.
2. The pipeline records the image digest and opens a PR updating the manifest/Helm/Kustomize version in the **deployment Git repository**.
3. Authorized reviewers approve the PR and protected branch; admission/scan/signing policies verify the artifact.
4. **Argo CD/ACK One GitOps** uses its **own identity** to reconcile into the namespace/cluster, never reusing the CI job's already-expired STS token.
5. If rollout fails, roll back via managed Git/GitOps state selecting a security-approved digest; monitor SLOs.

Key advantage: **developers only need Git permissions**, not Kubernetes API access. However, the Git deployment repo and Argo CD tokens are sensitive security surfaces: protect branch rules, project permissions, repository credentials, admission policies, and GitOps controller permissions.

Sample manifest in the deployment repo:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: my-registry.example.invalid/team/orders-api@sha256:<approved-digest>
          ports:
            - containerPort: 8080
```

`my-registry.example.invalid` and `<approved-digest>` are placeholders; use only real digests from scanned and approved artifacts. The GitOps repo must never contain STS credentials, ACR registry passwords, kubeconfigs, API tokens, OSS keys, or plaintext Kubernetes Secrets. Use External Secrets/Secrets Manager/approved secret references if the application needs secrets at runtime.

### 10.2. Direct `kubectl apply` Pipeline (Push Model)

A system not yet using GitOps can grant a **deploy job** temporary permission to obtain a kubeconfig per ACK procedures and run `kubectl apply`. In that case:

- The `cd-ack-deploy-prod` role is **distinct** from `ci-acr-push-prod`.
- The identity holds RAM permissions to view/access **only the target cluster**, paired with **namespace-scoped RBAC**.
- Prefer temporary kubeconfigs; store in a private workspace, never print or upload as artifacts, and delete upon completion.
- Check `kubectl auth can-i patch deployments -n orders` and actual commands under the assumed identity. Watch out: `kubectl` might be using a **different kubeconfig** from the CLI's assumed role, so verify the kubeconfig's actual identity/credentials.
- Apply dry-run/policy-as-code, manifest reviews, canary/rollout status checks, and auditing.

This is a valid operational option, but if the organization designates **GitOps as the source of truth**, avoid letting pipelines run `kubectl apply` directly only for Argo CD to immediately overwrite it; production changes should flow through Git outside break-glass procedures.

### 10.3. Cross-Account Deployment

If CI runs in account A while production ACR/ACK reside in account B, use a **RAM role owned by account B** with a strict trust policy for the appropriate IdP or principal. Role permissions bind to account B resources, and account B administrators retain approval authority; never share account B permanent AccessKeys with the build team.

**A single OIDC issuer does not automatically solve cross-account access:** you must configure providers/trust roles in the target account following supported federated access models, verify audience and issuer, and check supplemental OSS/ACR resource policies if needed. Limit role chaining/TTL and use clear session names indicating the workflow source.

## 11. Designing STS Credential Lifecycle and Usage

### 11.1. What Is Actually Inside an STS Session

An `AssumeRoleWithOIDC` response may look like:

```json
{
  "Credentials": {
    "AccessKeyId": "STS.EXAMPLE_ONLY",
    "AccessKeySecret": "REDACTED_NOT_A_REAL_SECRET",
    "SecurityToken": "REDACTED_NOT_A_REAL_TOKEN",
    "Expiration": "2026-11-29T10:30:00Z"
  },
  "AssumedRoleUser": {
    "Arn": "acs:sts::1234567890123456:assumed-role/orders-acr-push-prod/ci-prod-123"
  }
}
```

This is **simulated JSON for learning**, not a complete response or real credentials. The SDK/CLI must use **all three**: ID, secret, and security token. Exporting only `ALIBABA_CLOUD_ACCESS_KEY_ID` and `ALIBABA_CLOUD_ACCESS_KEY_SECRET` without `ALIBABA_CLOUD_SECURITY_TOKEN` causes STS authentication to fail.

Alibaba Cloud CLI recognizes these environment variables:

```text
ALIBABA_CLOUD_ACCESS_KEY_ID
ALIBABA_CLOUD_ACCESS_KEY_SECRET
ALIBABA_CLOUD_SECURITY_TOKEN
```

Never print the values of these three variables. CLI v3 supports `StsToken` and default credential chain configuration depending on mode; auto-refresh **does not apply to all modes**. If a token expires mid-job, request a **new session**; do not persist expired STS bundles for "reuse" in another job.

### 11.2. Runner Safety Rules

- Keep tokens in memory/environment of the **exact job that needs them**; never expose them to outputs/artifacts readable by other jobs.
- Never enable `set -x` or shell debug tracing in steps holding credentials; mask token variables not masked automatically by the runner.
- Never commit `~/.aliyun/config.json`, kubeconfig, `~/.docker/config.json`, or GitHub OIDC JWTs. Secret masking does not replace **not printing them**.
- Protect build logs, process lists, dump files, artifacts, CI caches, workspaces, and self-hosted runner filesystems.
- Pin actions/containers by digest/SHA, restrict edit rights to workflows and deployment repos, and use ephemeral runners for sensitive jobs.
- Control the dependency supply chain: build scripts, Dockerfiles, and third-party Actions can read secrets issued earlier in the same job.
- Delete local credentials after the job and track expiration; cleanup does not immediately revoke still-valid STS tokens.

### 11.3. Token Exposure Incident Response

If an STS token leaks, **block usage immediately** commensurate with severity: revoke/narrow the RAM role's permissions, modify trust conditions, or disable the role per IR procedures; afterward, recreate the role/restore policies with proper approvals. Simply issuing a new token **does not revoke old tokens**. Per RAM FAQ, deleting a role or removing its permissions causes unexpired sessions to lose access; this impact may also affect legitimate running pipelines.

At the same time, review ActionTrail/ACR/ACK events, identify affected images/repositories/clusters, audit recently pushed image digests, and rotate **separate registry/kubeconfig tokens** if exposed. Never assume that just because STS TTL is 30 minutes you do not need to investigate actions taken during those 30 minutes.

## 12. Observability, Auditing, and Accountability

### 12.1. Role Session Name Helps Trace Release Origins

Set `RoleSessionName` based on the CI provider and pipeline run, e.g., `ci-prod-583102`; use only RAM-accepted characters (letters, digits, `.`, `@`, `-`, `_`, `` ` ``) within API length limits. `AssumedRoleUser.Arn` can be correlated with **ActionTrail** and GitHub Actions run IDs to investigate specific actions.

| Data | Source | Question |
| --- | --- | --- |
| STS `AssumeRoleWithOIDC` succeeded/failed | RAM/STS API events via ActionTrail per supported scope | Who tried to assume the role and when? |
| `GetCallerIdentity` | Non-sensitive CLI output | Which role/account is the job using? |
| ACR token issue/push/digest | ACR logs/events and API audit | Who pushed which digest into the repo? |
| ACK kubeconfig access and RBAC failures | ACK audit/control-plane and API events | Which role modified which Deployment/ConfigMap? |
| Git branch/environment approval | GitHub Actions/repository audit | Who approved the production release? |
| GitOps reconciliation | ACK One GitOps/Argo CD logs/events | Which desired commit was synced to the cluster? |
| Pod imageID and SLO metrics | ACK/ARMS/Prometheus/SLS | Which digest is the cluster actually running, and is there a regression? |

Each source has different retention/coverage; do not assume all KMS/ACR/STS/ACK events appear in the same log. Enable trails, protect SLS/OSS audit logs, synchronize UTC timestamps, and use request IDs/sessions as correlation keys. Avoid logging full OIDC JWTs, STS responses, or Docker registry AuthorizationTokens.

### 12.2. Recommended Metrics and Alerts

- Failed OIDC assumptions by repo/environment/error category; detects tokens from untrusted subjects.
- Spikes in `AccessDenied`/`Unauthorized` on ACR/ACK following policy changes.
- Pipeline failure rate due to **STS expiration** or inability to issue registry tokens in time.
- Count of production deployments using incorrect roles or missing environment approvals.
- Count of unscanned/unsigned image digests promoted, or mutable image tags used in manifests.
- Sessions/credentials used outside pipeline windows and abnormal policy/trust changes.
- Rollout failure rate, Pod imageIDs differing from approved digests, and post-release p95/p99/error rate spikes.

**Do not** use session tokens, JWTs, full commit IDs, or request IDs as high-cardinality metric labels; keep detailed lookup fields in access-controlled logs/audits and use low-cardinality labels like `environment`, `service`, `error_type`.

## 13. Troubleshooting: Role Assumption, ACR, and ACK

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `AssumeRoleWithOIDC` fails: invalid issuer | `oidc:iss` differs from token issuer/IdP URL | Exact GitHub issuer, RAM IdP URL, and certificate/fingerprint. |
| Audience mismatch | Action uses `sts.aliyuncs.com` while IdP/trust uses `github-actions` or vice versa | Align audience across action input, IdP client IDs, and `oidc:aud`. |
| Subject mismatch | Confusing branch with environment, or new repo using immutable owner/repo IDs | Inspect actual `sub` format and exact `oidc:sub`; check protected environment. |
| Job cannot request OIDC JWT | Missing `id-token: write`, wrong trigger/untrusted context, or wrong job permissions | GitHub Actions job permissions, event, environment settings, token-masked Action logs. |
| `AccessDenied` calling ACR | Role assumed, but missing `cr:GetAuthorizationToken` or `cr:PushRepository` | `GetCallerIdentity`, role policies, target repo ARN, resource constraints. |
| `docker login` 401 | Using STS AccessKey instead of registry token, wrong URL, or expired token | GetAuthorizationToken metadata, registry domain, time/region; never log passwords. |
| `docker push` denied/403 | Logged in, but role lacks push permission on repo or wrong repo/namespace | PushRepository policy, repo existence, ACR edition/region. |
| STS `InvalidSecurityToken.Expired` | Assumed role too early, long-running stage | Check Expiration, clock, role TTL; request a fresh token closer to usage. |
| `kubectl` 403 while Alibaba CLI calls ACK fine | Has RAM cloud permissions, lacks Kubernetes RBAC | ACK Authorizations, namespace role, kubeconfig identity. |
| `kubectl` uses unintended admin rights | Runner kept an old static kubeconfig or `KUBECONFIG` points to wrong file | Verify kubeconfig context/user, remove admin credentials, issue scoped temporary kubeconfig. |
| GitOps reverts manual change | Direct `kubectl apply` conflicts with Git desired state | Apply changes via deployment Git repo; check Argo CD sync. |
| STS token leaked in logs | Debug mode/`set -x` or printing entire env | Stop pipeline, lock role permissions per IR, secure logs, investigate. |
| `InvalidIdentityToken` due to time | Expired JWT, runner clock skew, long pipeline delay | Request fresh JWT and assume immediately, sync runner time, check issuance/expiration. |

### Quick Diagnostic Flow

```mermaid
flowchart TD
    A["Pipeline denied/failed"] --> B{"Received OIDC JWT?"}
    B -->|No| C["id-token permission, CI event,<br/>environment policy"]
    B -->|Yes| D{"STS assume role succeeded?"}
    D -->|No| E["OIDC IdP: iss/aud/sub,<br/>trust role, immutable subject"]
    D -->|Yes| F{"GetCallerIdentity shows right role?"}
    F -->|No| G["Wrong role ARN, stale CLI profile<br/>or leaked/static credentials"]
    F -->|Yes| H{"ACR or ACK action denied?"}
    H -->|ACR| I["GetAuthorizationToken, resource ARN,<br/>registry login, PushRepository"]
    H -->|ACK| J["RAM access + Kubernetes RBAC,<br/>kubeconfig identity/expiry"]
```

**Never fix issues by temporarily granting `AdministratorAccess` to the pipeline** and forgetting to revoke it. Identify the exact missing API/verb/resource, adjust the policy, and add negative tests confirming unauthorized actions remain denied.

## 14. Case Study: A Blocked Deployment

**Context:** Repository `example-org/orders-api` was created in November 2026. The RAM trust policy uses `oidc:sub = repo:example-org/orders-api:environment:production` and the CI job specifies `environment: production`. When the job invokes `aliyun/configure-aliyun-credentials-action`, STS rejects it.

**Evidence:** Issuer `https://token.actions.githubusercontent.com` and audience `sts.aliyuncs.com` are both correct. The new repo uses an **immutable subject** containing `owner ID/repo ID`, differing from the legacy string. This is a GitHub OIDC format change, not a KMS, ACR, or STS outage.

**Resolution:** Verify the real `sub` in a protected environment (without printing raw JWTs), update `oidc:sub` with the ID-bearing string, keep exact `StringEquals` and GitHub environment protection. Re-run `GetCallerIdentity`, then run a negative test from an unauthorized repo/branch; confirm STS **denies** it.

**Follow-up situation:** STS assumption and ACR `GetAuthorizationToken` both succeed, yet `docker push` fails with `denied`. Inspecting the role permission policy shows `cr:PushRepository` is missing on the target repo ARN. Add **the exact action and resource**, without attaching `AliyunContainerRegistryFullAccess`. Finally, record the image digest, scan, promote via GitOps PR, and verify production Pod imageIDs.

**Takeaway:** OIDC spans multiple layers—token issuance, trust, role permissions, registry login, and GitOps/RBAC. One layer working does not prove the remaining layers are configured properly.

## 15. Verified Hands-On Labs

Practice only on an authorized **test Alibaba Cloud account/ACR/ACK**, test CI repository, and dummy images. Never deploy to production without organizational approval. If enabling ACK One GitOps or ACR Enterprise Edition for the lab, check resource pricing beforehand and clean up when done.

### Lab A — Secure OIDC Trust Policy

1. Create a test GitHub repository and a **`staging` environment** with appropriate protection rules.
2. Create an OIDC IdP in Alibaba RAM with the GitHub issuer and audience `sts.aliyuncs.com`.
3. Create a lab-only RAM role declaring exact `oidc:iss`, `oidc:aud`, and `oidc:sub`; verify whether your repo uses the legacy subject or the new immutable-ID format.
4. Run a workflow with `aliyun/configure-aliyun-credentials-action@v1` and `GetCallerIdentity`, logging **role ARN/session name** without saving tokens.
5. Run negative tests from another repo, invalid branch/PR, or different environment; prove it cannot obtain the production STS role.
6. If GitHub environment approvals are configured, prove the job cannot obtain the role before approval takes effect.

### Lab B — Least-Privilege ACR Push

1. Create a test ACR repository and a secret-free demo image.
2. Attach a role policy with only `cr:GetAuthorizationToken` and `cr:PushRepository` on the exact repo ARN per edition.
3. In a protected job, after build/test, assume the role for 30 minutes, call `GetAuthorizationToken`, and run `docker login --password-stdin` to push the image tagged by commit SHA.
4. Verify the digest appears in the target repo; attempt to push to an **unauthorized repository** and confirm `denied`.
5. Test STS expiration in a test setup (without artificially stretching production jobs); explain why requesting a fresh token beats storing static keys.
6. Delete demo artifacts and local registry credentials; review related policies/costs.

### Lab C — Separating CI and GitOps

1. Create a deployment repo containing an `orders-api` Deployment using an approved digest.
2. Grant the CI job **only ACR push permissions**, without kubeconfig/ACK cluster-admin.
3. Open a PR changing `image@sha256` in the deployment repo; require reviews and checks.
4. With ACK One GitOps/Argo CD in a configured test environment, sync the manifest and inspect Pod imageID.
5. Attempt an out-of-band `kubectl` change if permitted in test and observe reconciliation/drift; explain why push-based deploys conflict with GitOps.
6. Diagram the trust boundaries between Git hosting, CI OIDC role, ACR repo, GitOps controller, and Kubernetes namespace RBAC.

### Lab D — Simulated Token Leak Audit and Incident

1. Hypothesize `STS credentials leaked 10 minutes after issuance`—**do not use real tokens** to demonstrate exposure.
2. Build a timeline from `RoleSessionName`, GitHub run ID, and API events recorded by ActionTrail/ACR.
3. Assess operations that occurred while the token was valid; identify image digests or configs requiring review.
4. Drill removing role permissions/editing the trust role in test, observing impacts on active sessions and recovery workflows.
5. Write a runbook for incident notification, untrusted artifact rollback, role re-issuance approvals, and verifying no persistent keys exist.

### Lab E — Comparing ECS/ACK Self-Hosted vs. GitHub-Hosted Runners

1. Design 3 identity proof mechanisms: GitHub OIDC, ECS instance RAM role, and ACK RRSA.
2. State where the JWT/STS is issued, who assigns permissions, and their lifetimes.
3. For self-hosted runners, identify how an untrusted job could read instance metadata/Pod tokens.
4. Define policies for runner isolation, SSRF prevention, container privilege management, and cleanup.
5. Select the approach fitting the organization's infrastructure model and data regulations, supported by a risk comparison table.

### Acceptance Criteria

- [ ] No permanent Alibaba Cloud AccessKeys in repos, CI variables, Dockerfiles, GitOps repos, or logs.
- [ ] Role trust policy checks exact OIDC `iss/aud/sub`, including immutable GitHub subjects for new repos.
- [ ] `id-token: write` exists only on trusted steps, with protected environments/branches and required approvals.
- [ ] STS credentials use appropriate TTLs and `GetCallerIdentity` verifies the assumed role without printing tokens.
- [ ] ACR permissions allow pushing only to the assigned test repo; pushing to another repo is denied.
- [ ] CI roles are separated from CD roles, and RAM cloud permissions are distinguished from ACK Kubernetes RBAC.
- [ ] No static admin kubeconfigs or credentials stored in artifacts/caches; Pods proven to run the exact image digest.
- [ ] Per-session logging/auditing, STS failure alerts, and a leaked-credential revocation runbook are in place.
- [ ] Negative tests, runner/lab resource cleanup, service costs, and safe fallback policies have been verified.

## 16. Self-Check Questions

1. How does a RAM role differ from a RAM user AccessKey? Why does a role need separate **trust** and **permission** policies?
2. How do OIDC JWTs and STS credentials differ in issuer, purpose, and lifetime?
3. Why can't you configure only `oidc:iss` without `oidc:sub` when trusting GitHub Actions?
4. If a job uses `environment: production`, can you assume `sub` contains `refs/heads/main`? What additional controls are needed?
5. How does the `sub` format of a GitHub repository created in November 2026 differ from one created in January 2026?
6. Why does `permissions: id-token: write` not automatically grant ACR push access?
7. You assumed the right role, yet Docker push is denied: which permissions/resources should you inspect?
8. Why do `cr:GetAuthorizationToken` and `cr:PushRepository` carry separate responsibilities?
9. If a build job takes 45 minutes while STS TTL is 30 minutes, when should the role assumption step occur?
10. Why does issuing a new STS token not immediately invalidate an older STS token?
11. If running Jenkins on ECS with an instance RAM role, what risks can code from an untrusted PR pose?
12. Why does ACK require both RAM and RBAC, and why might a kubeconfig still act as a long-lived credential?
13. In GitOps, must the pipeline have `kubectl apply` rights to production? Who performs reconciliation?
14. When an image is pushed to a mutable tag without changing the digest in the GitOps manifest, do production Pods automatically pick up the patch?
15. What evidence must be retained to trace which workflow run pushed a digest and who approved production?

## 17. References

Official documentation and public repositories should be verified against **date, edition, region, CI provider version, and RAM/STS APIs** when implementing:

1. [Alibaba Cloud RAM — Overview of OIDC-based SSO](https://www.alibabacloud.com/help/en/ram/overview-of-oidc-based-sso) — federation between IdP and temporary RAM roles.
2. [Alibaba Cloud RAM — Manage OIDC identity providers](https://www.alibabacloud.com/help/en/ram/manage-an-oidc-idp) — issuer URL, audience/client ID, and fingerprint.
3. [Alibaba Cloud RAM — Create a RAM role for a trusted IdP](https://www.alibabacloud.com/help/en/ram/user-guide/create-a-ram-role-for-a-trusted-idp) — `oidc:iss/aud/sub` trust policy.
4. [Alibaba Cloud STS — AssumeRoleWithOIDC API](https://www.alibabacloud.com/help/en/ram/developer-reference/api-sts-2015-04-01-assumerolewithoidc) — OIDC JWT exchange, session policy, and token TTL.
5. [Alibaba Cloud RAM — RAM roles and STS FAQ](https://www.alibabacloud.com/help/en/ram/support/faq-about-ram-roles-and-sts-tokens) — effective permissions, session validity, and revocation.
6. [Alibaba Cloud CLI — Environment variables](https://www.alibabacloud.com/help/en/cli/environment-variables) — how CLI uses STS `AccessKeyId/Secret/SecurityToken`.
7. [Alibaba Cloud CLI — StsToken credentials](https://www.alibabacloud.com/help/en/cli/temporary-security-credentials-sts-token) — configuration, token expiration, and non-auto-refresh.
8. [Alibaba Cloud ACR — Repository access control](https://www.alibabacloud.com/help/en/acr/user-guide/repository-access-control) — per-repository RAM policies for push/pull.
9. [Alibaba Cloud ACR — GetAuthorizationToken API](https://www.alibabacloud.com/help/en/acr/developer-reference/api-cr-2018-12-01-getauthorizationtoken) — temporary registry username/password and TTL under STS.
10. [Alibaba Cloud ACK — RAM and Kubernetes RBAC](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/grant-rbac-permissions-to-ram-users-or-ram-roles) — cloud/cluster permission layering.
11. [Alibaba Cloud ACK — Kubeconfig management](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubeconfig-operation-guide/) — permissions, expiration, and revoking credentials.
12. [Alibaba Cloud ACK One — GitOps overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview) — Argo CD pull-based reconciliation.
13. [Alibaba Cloud ACK One — GitOps pipeline](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/fast-multi-cluster-cd-with-ack-one-gitops) — CI/CD and multi-environment deployment.
14. [Alibaba Cloud — configure-aliyun-credentials-action](https://github.com/aliyun/configure-aliyun-credentials-action) — GitHub OIDC/STS action, input names, and examples.
15. [Alibaba Cloud — setup-aliyun-cli-action](https://github.com/aliyun/setup-aliyun-cli-action) — installing CLI in GitHub Actions runners.
16. [GitHub Docs — OpenID Connect reference](https://docs.github.com/en/actions/reference/security/oidc) — JWT claims, issuer, new subject with immutable IDs, and environments.
17. [GitHub Docs — OpenID Connect deployment security](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-docker) — OIDC workflow permissions, subject/branch/environment.
