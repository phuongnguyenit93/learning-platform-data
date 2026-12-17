# Checking Eligibility to Use Bitbucket Cloud Packages

> **Module:** `COLLABORATION_BITBUCKET` — organizing collaborative development through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage code changes and team releases.  
> **Chapter:** Packages and Releases  
> **Scope:** **Bitbucket Cloud Packages** (native package registries), not Bitbucket Data Center, Git LFS, or the Downloads section. Workspace names, repositories, packages, enterprise domains, and calculation figures in examples are **hypothetical**.  
> **Documentation check date:** December 2026. Packages reached **General Availability on 03/12/2025**; older articles stating "container-only / free beta" **no longer reflect the current state**. Always verify actual workspace billing policies and availability before implementation.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **Bitbucket Packages** solves and distinguish the registry from Git tags, repository Downloads, Git LFS, and Pipelines artifacts.
2. Verify **Standard/Premium plan** eligibility, subscription status, workspace linking to an **Atlassian organization**, and Packages UI access.
3. Identify the five package ecosystems currently documented by Atlassian: **container (Docker/OCI), npm, Maven, PyPI, NuGet**, and choose the right type for a project's ecosystem.
4. Understand that the registry uses a **workspace-level namespace**, while each package is **linked to a single repository** to inherit permissions.
5. Determine accurately who can create package records, publish/push, pull/install, delete versions, or change visibility.
6. Distinguish default **Private** from **Internal** visibility for read-only sharing with workspace members who lack read access to the source repository.
7. Choose the right authentication method: Atlassian API tokens with `read:package:bitbucket` / `write:package:bitbucket`, or native Pipelines variables scoped to the running repository.
8. Verify package manager compatibility, registry URLs, network/proxy/TLS, image tag policies, upload limits, and CI/CD permissions before attempting to publish.
9. Read **Packages Storage** and **Packages Network** allowances, recognize overage billing conditions, and verify the latest billing information.
10. Make a **GO / NO-GO / NEEDS VERIFICATION** decision, run minimal lab tests, diagnose failures, and complete an operational safety checklist.

## 1. What Is Bitbucket Packages?

**Bitbucket Packages** is a package registry service built into **Bitbucket Cloud**, helping teams store, manage, and distribute software versions alongside their source code and Bitbucket Pipelines.

A typical change flow:

```mermaid
flowchart LR
    DEV["Developer: branch + PR"] --> REVIEW["Code review + merge checks"]
    REVIEW --> CI["Bitbucket Pipelines / CI"]
    CI --> TEST["Build + test + scan"]
    TEST --> PKG["Publish package version"]
    PKG --> REG["Bitbucket Packages registry"]
    REG --> STAGE["Deploy staging"]
    STAGE --> PROD["Promote/consume in production"]
```

**Packages does not automate all of these steps.** The registry only stores and distributes artifacts. Compilation, testing, code review, approvals, artifact signing, deployment, and rollback must be designed separately in your pipelines and team workflows.

### 1.1. What Components Make Up a Package?

| Concept | Example | Meaning |
| --- | --- | --- |
| Workspace | `acme-engineering` | The organization's registry namespace |
| Linked repository | `checkout-api` | Source from which the package inherits permissions |
| Package type | `Container`, `npm`, `Maven`, `PyPI`, `NuGet` | Package management ecosystem |
| Package name | `checkout-api` or `@commerce/checkout-client` | Package identifier |
| Version/tag | `v1.4.2`, `1.4.2`, digest | Version for consumers to install/pull |
| Visibility | `Private` or `Internal` | Who can read the package |
| Published by | Account/token or CI | Publish source and traceability |
| Storage/network use | GB stored / GB transferred | Two usage billing metrics for Packages |

A package name does not have to match its Git repository name. One repository can publish multiple packages if designed that way; each package record must be linked to the right repository when created.

### 1.2. Brief History to Avoid Using Outdated Information

| Date | Announced Status / Change |
| --- | --- |
| 30/09/2025 | Open beta container registry for eligible workspaces |
| **03/12/2025** | Bitbucket Packages **Generally Available**, transitioning to a paid usage model based on storage and network |
| 13/04/2026 | Added **Maven** and **npm** |
| 24/06/2026 | Added **PyPI** and **NuGet**, bringing the total to five registry types |
| 12/2026 | Current support docs list all five types; plan and pricing terms must be verified against the actual workspace and billing agreement |

Beta blog posts mentioning "container-only support" and "free during beta" are **historical information** and cannot be used to draw conclusions about Packages today.

**Primary sources:** [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/), [GA announcement](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-container-registry), [Maven/npm announcement](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-now-supports-maven-and-npm), [PyPI/NuGet announcement](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-adds-pypi-and-nuget-support).

## 2. Distinguishing Packages from Similar Features

In the "Packages and Releases" chapter, avoid treating every file storage feature as a **package registry**.

| Feature | Primary Purpose | Has package metadata + versions + package-manager protocol? | Appropriate When |
| --- | --- | --- | --- |
| **Bitbucket Packages** | Publish/consume container and language packages | **Yes**, across the five supported registry types | Docker/OCI, Maven, npm, PyPI, NuGet |
| **Git tag** | Mark a commit in Git | Does not hold built images/packages itself | Tying a source version to a commit |
| **Pipelines artifact** | Pass/store build outputs within a CI workflow | Does not replace a registry for long-term distribution | Passing test reports or binaries between steps |
| **Repository Downloads** | Store repository-attached downloadable files | Does not provide equivalent registry APIs | Attaching limited ZIP files or documents |
| **Git LFS** | Manage large files versioned alongside Git | Does not replace npm/Maven/Docker registries | Binary assets tracked with Git history |
| **External registry** | Third-party services such as enterprise registries | Per external service capabilities | Package type, region, SLA, or policy not met by Packages |

**Example:** A team creates source tag `v1.4.2`, yet the pipeline pushing the Docker image can still fail. Conversely, having image `v1.4.2` in the registry does not prove a Git tag was created or that the PR passed merge checks. A workflow linking **commit SHA → build → package version/digest → environment** is required.

## 3. Condition 1: Eligible Bitbucket Cloud Subscription

Official documentation [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) states that Packages requires **Standard or Premium**. **The Free plan does not meet this service tier requirement.**

### 3.1. Checking the Workspace Plan

1. Sign in to Bitbucket Cloud and open the **exact workspace** used by the team.
2. Open **Workspace settings**.
3. Locate **Plans and billing / Plan details** (section names may differ if the workspace has migrated to the newer billing system).
4. Confirm the active plan is **Standard** or **Premium** and in good standing.
5. Note **monthly/annual** cadence, trial/contract status, and who the billing administrator is.
6. For organization-linked workspaces, you can also check **admin.atlassian.com → Billing / Subscriptions** if authorized.
7. Do not purchase, renew, or upgrade a plan without organizational approval.

### 3.2. Monthly vs. Annual: Why Check Separately?

- Blog posts from **2025 and early 2026** stated Packages initially launched only for **monthly Standard/Premium** workspaces, with annual support not yet ready at that time.
- The current Packages page states **Standard or Premium**, so old beta restrictions should not be assumed permanent.
- [Bitbucket Licensing](https://www.atlassian.com/licensing/bitbucket) currently documents overage billing guidance for **annual plans starting 03/12/2026**.
- Because transition terms, rollout schedules, and contracts vary, for **annual subscriptions** you must directly verify whether Packages is enabled on the workspace and check billing terms in **Atlassian Administration** or ask Atlassian Support/your account team if unclear.

**Accurate conclusion:** Standard/Premium is the baseline requirement. For annual plans or workspaces with specialized billing, **do not conclude yes/no based solely on an outdated blog post**.

### 3.3. Status Matrix

| Check Result | Assessment |
| --- | --- |
| Free workspace | **NO-GO** for native Packages under current plan requirements |
| Active Standard/Premium, Packages visible in UI | **PASS plan check**, continue verifying remaining conditions |
| Standard/Premium trial | **VERIFY** availability and quotas on that specific trial/workspace |
| Annual Standard/Premium, Packages missing in UI | **VERIFY** plan rollout/contract with billing admin/Support |
| Subscription past due or deactivated | **NO-GO/NEEDS REMEDIATION** before releasing |
| No permission to view billing | **UNKNOWN**, ask billing/workspace admin for evidence |

Do not use the ability to clone/push Git code as evidence that Packages is enabled: Git repositories exist on Free plans too.

## 4. Condition 2: Workspace Linked to an Atlassian Organization

Atlassian introduced the requirement to **link Bitbucket workspaces to an Atlassian organization** to access new features, including Packages, and centralize billing and administration.

### 4.1. Verification Steps

1. Identify the actual workspace **slug**, e.g., `acme-engineering`.
2. Ask a workspace/organization admin to verify whether the workspace is **linked to the right Atlassian organization**.
3. Confirm the organization is the correct corporate entity (companies may have multiple Atlassian organizations).
4. Verify billing management and workspace admin permissions remain with the right owners.
5. If unlinked, follow official documentation **with approval**; avoid linking to the wrong organization, which makes permission/billing adjustments difficult later.
6. Re-open the Packages UI once link status is confirmed.

[Linking Your Bitbucket Cloud Workspace to an Atlassian Organization](https://support.atlassian.com/bitbucket-cloud/kb/linking-your-bitbucket-cloud-workspace-to-an-atlassian-organization/) references a historical deadline of **15/03/2026**, along with automated linking waves for certain paid workspaces afterward. **That deadline was a 2026 milestone, not a future action to wait for.** Check the **current actual state of the workspace** rather than guessing based on past migrations.

### 4.2. Pitfalls to Avoid

- Merely having a Jira project or Atlassian account **does not prove** the Bitbucket workspace is linked to the right organization.
- A linked workspace **does not mean** all repositories automatically have package records.
- Being an organization admin does not automatically grant full action permissions on **every repository** if permissions are restricted.
- Do not use workspace A's billing status to assume Packages works in workspace B if link status or plans differ.

## 5. Condition 3: Choosing a Supported Registry Type

**As of this article's check date**, Atlassian documents five registry types:

| Type | Typical Artifact | Official / Documented Clients | Example Registry Address |
| --- | --- | --- | --- |
| **Container (Docker/OCI)** | Docker images, OCI container images | Docker CLI, supported registry clients within limits | `crg.apkg.io` |
| **npm** | JavaScript/TypeScript libraries | npm bundled with Node.js 20+, Yarn v2+ per docs | `npm.apkg.io/<workspace>` |
| **Maven** | Java/JVM JARs and Maven artifacts | Maven (`mvn`), Gradle | `maven.apkg.io/<workspace>` |
| **PyPI** | Python wheel/source distributions | `pip`, `twine`, `uv`, Poetry per docs | `pypi.apkg.io/<workspace>` |
| **NuGet** | .NET `.nupkg` libraries | .NET/NuGet clients per registry docs | See exact endpoint in NuGet docs |

**Important:** This list covers **currently supported package protocols**; Packages is not an arbitrary file drive accepting raw ZIPs, non-registry WAR/EAR archives, every OCI artifact type, or every package manager extension.

### 5.1. Questions to Ask Before Choosing

- Does the project use Docker images, Java libraries, Node libraries, Python packages, or .NET libraries?
- Is the team's client version within the set **officially supported by Atlassian**?
- Do you only need **pull/install** or also **publish/push**? Scopes and permissions differ.
- Do you need to proxy public npm/PyPI as an upstream mirror? **Do not assume Packages supports full upstream caching/mirroring features**.
- Are snapshots, immutability, retention, signatures, SBOMs, vulnerability scanning, or specific OCI manifest APIs required?
- Is public anonymous package distribution needed? Check visibility; **Private/Internal is not a public anonymous registry**.
- Which registry is the true source of distribution for staging/production, and what is the rollback plan if network or permissions fail?

### 5.2. Type-Specific Documentation

- [Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/)
- [Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/)
- [Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/)
- [Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/)
- [Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/)

## 6. Condition 4: Linked Repository and Access Permissions

Packages uses a **workspace-level namespace**, but each **package record must be attached to a repository** to inherit access permissions. You cannot simply have a workspace and token and arbitrarily push a new package name without first creating the proper record.

### 6.1. Repository Permission Matrix

| User Role on Linked Repository | Typical Packages Actions |
| --- | --- |
| **Admin** | Create package record linked to repo, manage package, and delete package |
| **Write** | Publish/push package versions, delete versions/tags per supported registry type |
| **Read** | Pull/install/consume permitted packages |
| **No repo read permission** | Cannot access that repo's Private packages; may read **Internal** packages if an eligible workspace member |
| **Not a workspace member** | Cannot be assumed to have Internal read access |
| **Token lacks required scope** | Cannot call the corresponding registry API even if the user has UI access |

Individual registry docs may distinguish permissions between **deleting an entire package**, **deleting a version**, and **deleting a tag**, so check the page for your specific type.

### 6.2. Record Creation Permissions Differ from Publish Permissions

A **repository admin** is typically needed to create the **initial package record**. Once the repo-linked record exists, users with **Write** can publish using valid scopes/credentials.

Example:

```text
Workspace: acme-engineering
Repository: checkout-api
Package record: checkout-api (Container)
Package visibility: Private

Repository admin:
  creates record, administers package

Developer with Write:
  publishes crg.apkg.io/acme-engineering/checkout-api:v1.2.0

QA with Read:
  docker pulls that image if given a package read token

Unauthorized user:
  cannot pull a Private package merely by knowing the image name
```

Do not arbitrarily reassign repository ownership on package permissions to "move a package" without verifying feature support and lifecycle risks. A package is linked at creation time for proper access control.

## 7. Condition 5: Deciding Between Private and Internal

**Private** is the default. When teams need to share artifacts across repositories while keeping source code private, Atlassian provides **Internal** visibility.

| Criterion | Private | Internal |
| --- | --- | --- |
| Who can read? | Users with read access to the linked repository | **Workspace members** can read even without access to the source repository |
| Publish/delete rights | Per repo Write/Admin permissions | Still requires repo Write/Admin for those actions |
| Exposes source code repo? | Does not change source permissions | **Does not grant read access to the source repo** |
| Anonymous Internet pull? | No | **No**; Internal is not Public |
| Use cases | Single-service apps, restricted artifacts | Internal libraries/images shared across the workspace |
| Who adjusts visibility? | Repo admin via UI | Repo admin can toggle Private/Internal |

When a package is Internal, members without source repo access can **view/pull/install the package**, though they may not see the source repository name in breadcrumbs/URLs/package details. This **does not mean the package cannot contain sensitive metadata or embedded data**.

### 7.1. Permission Check Example

```text
Repository auth-service: Private, Security team has Read/Write.
Package: @commerce/auth-client

Private:
  Payments repo dev lacks auth-service access -> cannot read package.

Internal:
  Dev is a workspace member without auth-service access -> can install package.
  That dev still cannot push versions without Write on auth-service.
```

**Security consideration:** Internal expands the **artifact's** audience across the entire workspace, so review package contents: ensure no tokens, production configs, customer data, or non-redistributable source code are included.

## 8. Condition 6: Authentication and Token Scopes

Repository permissions are only **part** of access control. External CLIs need **valid credentials** to communicate with the registry.

Atlassian documents two main methods:

1. **Atlassian API token** with Packages scopes, used from developer machines or CI/CD outside Bitbucket Pipelines.
2. **Native Bitbucket Pipelines integration** with `BITBUCKET_PACKAGES_USERNAME` and `BITBUCKET_PACKAGES_TOKEN` provided by Bitbucket when running a step inside the repo.

### 8.1. Scoped API Tokens

Create a token at [Atlassian account API tokens](https://id.atlassian.com/manage-profile/security/api-tokens):

1. Sign in to the Atlassian account authorized to access the repo.
2. Select **Create API token with scopes**.
3. Give it a descriptive name, e.g., `checkout-packages-read-lab`.
4. Set an expiration date according to your organization's security policy.
5. For **pull/install**, select `read:package:bitbucket`.
6. For **push/publish**, add `write:package:bitbucket` as needed.
7. Store the token in a password/secret manager or protected CI variable.
8. Never paste tokens into source code, PRs, issues, screenshots, shell history, or chat.
9. Rotate/revoke tokens regularly when owners leave the team or credentials are exposed.

**Token scopes cannot exceed the owning account's repository/visibility permissions.** Having write scope on an account with only Read repo access still does not allow publishing when policy requires Write.

### 8.2. Authentication and Permission Matrix

| Account / Role | Token Scope | Expected Behavior |
| --- | --- | --- |
| Repo Read, Private package | `read:package:bitbucket` | Can pull/install linked package |
| Repo Read | Only `write:package:bitbucket`, missing read if required by client | Do not assume sufficient permissions for read operations |
| Repo Write | `read:package:bitbucket` | Can pull; insufficient alone to publish |
| Repo Write | Includes `write:package:bitbucket` | Can publish if package record exists and all other conditions pass |
| Repo Admin | Proper scopes and supported package type | Can create package records in UI; manage package per role |
| No repo Read, workspace member | Read scope + Internal package | Can consume Internal package |
| No repo Read, non-workspace member | Read scope | Must not be assumed to have Internal/Private access |
| Expired/revoked credentials | Any | Registry returns auth error; rotate, never disable security |

Note: registry clients (Docker, npm, pip, Gradle, dotnet) have **different username/password configuration formats**. Do not copy Docker login syntax directly into `.npmrc` or Maven `settings.xml`.

### 8.3. Keeping Credentials Out of Scripts and Logs

Avoid:

```bash
# DO NOT DO THIS:
# docker login crg.apkg.io -u my-user -p ACTUAL_SECRET
# echo ACTUAL_SECRET
# set -x
# cat ~/.npmrc
```

Passing `docker login -p ...` can expose tokens in process lists or shell logs. For clients supporting stdin, use `--password-stdin` fed from secure variables.

## 9. Condition 7: Create the Package Record Before Publishing

For registries supported by Bitbucket Packages, the standard flow is to **create the record in Bitbucket first**, then publish via the package manager.

### 9.1. UI Steps

1. Verify the workspace is on Standard/Premium and linked to an organization.
2. Have a **repository admin** sign in to the right workspace.
3. In the top navigation bar, select **Create → Package**.
4. Choose the **Package type** (Container, npm, Maven, PyPI, or NuGet).
5. Enter the **package name** following the registry type's naming rules.
6. For Maven, enter the corresponding **Group ID** and **Artifact ID**.
7. Select the **Repository** to link; confirm the right repo and admin permissions.
8. Select **Private** or **Internal** per policy.
9. Click **Create** and verify the package appears under **Packages**.
10. Only once the record exists and naming is agreed upon should pipelines/developers publish a test version.

If the UI differs slightly across registry types, follow the **type-specific documentation**. Do not look for a "Create package record" Git CLI command, as Git push and registry publish are separate mechanisms.

### 9.2. Ecosystem-Specific Package Naming

| Type | Name Example | Check Beforehand |
| --- | --- | --- |
| Container | `checkout-api` | Workspace prefix, whether image name already exists |
| npm | `@commerce/checkout-client` | npm scope, project name, and owner |
| Maven | `com.acme.commerce:checkout-client` | `groupId` + `artifactId`, versioning |
| PyPI | `checkout-common` | Package name normalization and conflicts |
| NuGet | `Commerce.Checkout.Client` | Package ID/casing/version per NuGet |

These names are illustrative; **do not publish real company names without authorization**. If the registry lacks a package record, verify admin rights/name/type rather than blindly escalating API token scopes.

### 9.3. When "Create → Package" Is Missing

Check in order:

1. Are you viewing the right workspace?
2. Is the Standard/Premium plan active?
3. Are organization linking and billing setup complete?
4. Do you have repository admin permissions?
5. Are you accidentally looking at a repo/project in a different workspace?
6. Is Packages enabled for that specific subscription, billing cadence, and rollout?
7. Are there policies, permission restrictions, or UI issues in effect?

Not seeing the **Create** button due to lacking admin rights **does not prove** the workspace lacks Packages support. Ask an authorized admin to check rather than granting broad Admin rights unnecessarily.

## 10. Condition 8: Registry Client Configuration and Network Connectivity

Before publishing, the client must be able to reach the **correct registry hostname**, verify TLS, and supply valid credentials. Hostnames published by Atlassian:

| Type | Registry Host |
| --- | --- |
| Container | `crg.apkg.io` |
| npm | `npm.apkg.io` |
| Maven | `maven.apkg.io` |
| PyPI | `pypi.apkg.io` |
| NuGet | Read the official NuGet page for the up-to-date URL |

### 10.1. Testing in the Actual Execution Context

A developer laptop on VPN might reach the registry while a Bitbucket-hosted Pipeline or self-hosted runner lacks an equivalent route or proxy. Check each context separately:

| Execution Context | Question |
| --- | --- |
| Developer local | Does DNS/TLS/HTTPS to the registry work from the laptop? |
| Bitbucket-hosted Pipelines | Does the job have package permissions, correct registry URL, and scopes? |
| Linux Docker runner | Do both the build container and Docker daemon/service have egress to `*.apkg.io`? |
| Linux/Windows Shell runner | Are proxy, CA, and OS service identity configured properly? |
| Deployment server | Can production networks pull/install the published version? |
| External CI | Does the token have Packages scopes and avoid leaking in logs? |

### 10.2. Non-Mutating Connectivity Test

In an authorized environment, you can check DNS and HTTPS:

```bash
# Example host; run on an authorized lab machine/runner with the tools installed.
getent hosts crg.apkg.io

# Docker registry v2 may return 401 when unauthenticated: that is a valid
# HTTP response proving connectivity and that the server requires authentication.
curl --silent --show-error --head \
  --connect-timeout 5 --max-time 15 \
  https://crg.apkg.io/v2/
```

**Do not expect HTTP 200 from `/v2/` without sending a token.** HTTP 401 can be a normal registry auth challenge; inspect headers and authenticate in the next step. `Could not resolve host`, TLS/CA failures, connection timeouts, and HTTP 403 each point to different root causes.

### 10.3. Proxy, DNS, and TLS

- Allow outbound HTTPS to required registry domains per policy.
- For Docker daemons and Docker-in-Docker, check proxy/trust stores on the **component actually performing pull/push**, not just the runner agent.
- For npm/Java/Python/.NET, inspect package manager proxies, root CAs, environment variables, and certificate chains.
- Avoid `curl -k`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, disabling SSL verification in pip/Maven, or `insecure-registries` to "fix" real errors.
- Never embed API tokens in registry URLs where they leak via logs, clipboards, browser history, or proxies.
- Never allow runners with production publish rights to run unreviewed PRs from untrusted sources.

## 11. Condition 9: Bitbucket Pipelines Integration

Per [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/), Bitbucket Pipelines provides **two default variables** when using native Packages integration:

- `BITBUCKET_PACKAGES_USERNAME`
- `BITBUCKET_PACKAGES_TOKEN`

These credentials are **scoped to the repository running the pipeline**, allowing interaction only with packages linked to that same repository. **Do not assume repo A's pipeline can publish/pull repo B's private packages** using A's native credentials. Cross-repository consumption requires designing appropriate visibility/credentials and verifying permissions.

### 11.1. Advantages Over Self-Managed API Tokens

| Auth Method | Pros | Limitations |
| --- | --- | --- |
| Native Pipelines vars | No need to manually create/store separate tokens for same-repo packages; links published version to pipeline | Scoped to current repo; does not automatically grant cross-repo access |
| Scoped API token | Works from local machines or external CI per account/permissions | Needs protection, rotation/expiry; owner must have proper repo permissions |
| Hardcoded token in YAML | No security benefit | **Forbidden**—leaks into Git/history |
| Git SSH key only | Works for Git clone/push | **Insufficient** for HTTP package manager registries |

### 11.2. Illustrative Container Push in Pipelines

The YAML below is **for a lab repository only**, where package record `checkout-api` (Container) **has already been created and linked to the repo**, Pipelines is enabled, and a reviewed `Dockerfile` exists. Do not drop into a production pipeline as-is.

```yaml
image: atlassian/default-image:4

pipelines:
  custom:
    packages-publish-lab:
      - step:
          name: Publish lab container
          services:
            - docker
          script:
            - test -n "$BITBUCKET_PACKAGES_USERNAME"
            - test -n "$BITBUCKET_PACKAGES_TOKEN"
            - test -n "$BITBUCKET_WORKSPACE"
            - test -n "$BITBUCKET_COMMIT"
            - printf '%s' "$BITBUCKET_PACKAGES_TOKEN" | docker login crg.apkg.io --username "$BITBUCKET_PACKAGES_USERNAME" --password-stdin
            - IMAGE_TAG="$(printf '%.12s' "$BITBUCKET_COMMIT")"
            - docker build -t "crg.apkg.io/$BITBUCKET_WORKSPACE/checkout-api:$IMAGE_TAG" .
            - docker push "crg.apkg.io/$BITBUCKET_WORKSPACE/checkout-api:$IMAGE_TAG"
```

**Limitations and prerequisites of this example:**

- `custom` must be intentionally triggered by an authorized user; **`docker push` creates a version/tag and may incur storage costs**.
- Replace `checkout-api` with a valid package record; do not assume the repository slug equals the package name.
- `BITBUCKET_COMMIT` creates a short tag for traceability; a 12-character prefix has a theoretical collision risk, so production should use a full tag/digest strategy.
- Native credentials are injected by Bitbucket; **never print their values**; `--password-stdin` avoids exposing the token as a CLI argument.
- Shell login may write Docker credentials to step configuration files; never include Docker config directories in artifacts or caches.
- Requires the Docker service enabled and appropriate plan/runner permissions.
- A successful push **does not mean** the image passed security scans, is signed, or is deployed to production.

### 11.3. Pipeline Traceability

When a package is published using native Pipelines authentication, Bitbucket can display the **pipeline that produced the package version** in its details. Use this to connect:

```text
PR / Git commit SHA
    -> Pipelines run
    -> Package version / container digest
    -> Deployment run
    -> Release notes / change ticket
```

Record an **immutable** digest or version for deployments. Never rely solely on `latest`, as tags can change over time unless immutable tag rules protect them.

## 12. Condition 10: Usage Quotas and Billing

Post-beta, Packages should not be assumed **free and unlimited**. Atlassian meters two separate dimensions:

- **Packages Storage**: GB of stored artifacts/container images/language packages.
- **Packages Network**: GB of download/egress data from the registry during a billing cycle.

### 12.1. Published Plan Allowances

Per [Bitbucket Licensing](https://www.atlassian.com/licensing/bitbucket) and [Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/) at the check date:

| Metric | Standard | Premium |
| --- | ---: | ---: |
| Packages storage included | **1 GB** | **2 GB** |
| Packages network included per month | **5 GB** | **7 GB** |
| Storage overage (published unit rate) | **USD 0.35/GB/month** | **USD 0.35/GB/month** |
| Network overage (published unit rate) | **USD 0.70/GB** | **USD 0.70/GB** |

**This table shows published rates/allowances at the documentation check date**, not a binding quote for a specific workspace; actual charges depend on contract, currency, taxes, billing migration, discounts, and usage packs.

### 12.2. Organization-Level Meters and Billing Transition

Atlassian is transitioning usage-based billing management to **Atlassian Administration**. Documentation notes a rollout for certain monthly workspaces from **26/10/2026 through an expected end around late 03/2027**. The new model pools allowances at the **organization** level across linked workspaces, though UI/billing contexts can differ during the transition.

Therefore:

1. Identify the workspace's organization and subscription.
2. In **admin.atlassian.com → Usage → Meters**, check **Packages Storage** and **Packages Network** if authorized.
3. Or check **Workspace settings → Plans and billing** for workspace/repository metrics where supported.
4. Verify remaining pooled allowances across linked workspaces/subscriptions.
5. Review **spend controls / pay-as-you-go limits**, alerts, and overage notification recipients.
6. Confirm billing cycle cutoff dates and contractual pricing before budgeting.

### 12.3. Overage Calculation Example

**Isolated assumption:** an organization has only **one** Standard workspace on the meter, no prepaid packs or extra allowances, and during the billing period:

- Billed storage: **4 GB**.
- Packages Network: **10 GB**.
- Standard allowance: 1 GB storage + 5 GB network.
- Reference overage rates: USD 0.35/GB/month storage and USD 0.70/GB network.

```text
Storage overage = max(0, 4 - 1) = 3 GB
Network overage = max(0, 10 - 5) = 5 GB

Illustrative storage overage = 3 × 0.35 = 1.05 USD
Illustrative network overage = 5 × 0.70 = 3.50 USD
Illustrative total = 4.55 USD before taxes/contract adjustments
```

This is strictly an **arithmetic exercise** under hypothetical conditions. Storage can be metered over time with shared blobs/layers; do not sum `docker images` on a laptop to predict registry bills. Organizations with multiple workspaces may pool allowances.

### 12.4. Why Can Network Usage Spike?

If a 1 GB image is pulled 100 times by runners and deployment hosts, network egress can far exceed the storage footprint of that single image. Similarly, repeatedly downloading Maven/PyPI/npm packages from CI increases network usage.

Operational practices:

- Cache packages/image layers appropriately, while **never caching secrets**.
- Avoid rebuilding and republishing tags indefinitely.
- Prune old versions/tags according to retention policies and rollback impact.
- Monitor consumption trends and alert thresholds.
- Never delete production packages without checking which consumers still depend on that version.

### 12.5. Deletion and Cost: Non-Immediate Effect

In the **container registry**, deleting an image tag does not necessarily free storage right away: multiple tags/manifests can reference the same blobs/layers; background **garbage collection** removes unreferenced blobs. Do not assume "deleting a tag must reduce the bill immediately."

Packages documentation also states that when **deleting a repository**, linked packages become **inaccessible** yet are retained in the system for **up to 30 days and continue incurring storage charges**; image names may not be reusable during that window. Conversely, when **deleting a workspace**, documentation notes packages are held up to 30 days without storage charges during that hold period. If planning to delete a repository, consider cleaning up packages with proper permissions/processes **before deleting the repo**, while ensuring active releases are not lost.

Sources: [Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/), [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/).

## 13. Condition 11: Technical Limits and Release Safety

Packages supports multiple formats, which **does not mean 100% compatibility with every external registry API/feature**.

### 13.1. Container Registry Limits to Check

Per Atlassian guidance:

| Check Item | Published Value / Limit | Practical Consequence |
| --- | --- | --- |
| Max size per image layer | **32 GB** | Larger layers may be rejected |
| Upload timeout | **7 minutes** | Slow links or oversized images/layers fail easily |
| OCI compatibility | **Not 100% supported** | Do not assume all OCI Registry API calls work |
| Direct DELETE API | **Unsupported** per docs | Use deletion methods supported by Bitbucket UI |
| Registry tags APIs | Limited/unsupported per docs | Do not blindly port scripts written for other OCI registries |
| Tag deletion & storage | Blobs/layers may be shared; GC runs asynchronously | Storage does not drop immediately upon tag deletion |

**Do not infer "32 GB for the whole image" from the 32 GB per-layer limit.** Upload size and duration still depend on network speed, scanners, base images, registry policies, and quotas.

### 13.2. Immutable Container Tags

Per [Set up and use immutable tags in the container registry](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/):

- By default, container tags are **mutable** (a tag can be repointed to a different image digest).
- A **workspace admin** can choose to protect **all tags** or **specific tags matching RE2 rules**.
- Protected tags cannot be overwritten; deleting protected tags is restricted, with exceptions for workspace admins per policy.
- Rules affect the **entire workspace** and apply only to the **container registry**, **not automatically** to npm/Maven/PyPI/NuGet.
- Especially consider immutable tags for `v1.2.0`, `release-2026-12`, `prod`, or stable release tags depending on your workflow.

**Verification check:** Does the team need to guarantee release tags cannot be overwritten? If so, inspect **workspace-level immutable tag settings** before the first publish. A verbal promise that "nobody will repush the tag" is not an adequate substitute.

### 13.3. Integrity, Provenance, and Security

A version appearing in Packages **does not automatically prove**:

- The code passed merge checks and code review.
- CI ran tests on the **exact source commit**.
- The artifact contains no vulnerabilities or embedded credentials.
- The artifact is signed, has an SBOM, or meets supply-chain policies.
- The image tag was not overwritten while mutable.
- Production deployed the exact tested digest/version.
- All consumers can pull through VPN/firewall/registry policies.

Build a dedicated release checklist: **commit SHA, build run, test status, scan result, package version/digest, approval, deployment environment, rollback artifact**.

## 14. GO / NO-GO Verification Process Before Adopting Packages

A team adopting Packages into its release workflow needs **evidenced answers**, not just "the Packages button is visible in the UI."

### 14.1. Decision Flow

```mermaid
flowchart TD
    A["Want to use Bitbucket Packages"] --> PLAN{"Valid Standard/Premium workspace?"}
    PLAN -- "No" --> NO["NO-GO: resolve plan/billing"]
    PLAN -- "Yes" --> ORG{"Linked to right Atlassian organization?"}
    ORG -- "Not yet / unclear" --> VERIFY["VERIFY: workspace/org admin check"]
    ORG -- "Yes" --> TYPE{"Package type supported?"}
    TYPE -- "No" --> ALT["NO-GO for native registry: evaluate external registry"]
    TYPE -- "Yes" --> REPO{"Repository admin creates record?"}
    REPO -- "No" --> ROLE["VERIFY: repo role and package name"]
    REPO -- "Yes" --> AUTH{"Scopes/visibility/tokens valid?"}
    AUTH -- "No" --> FIX["VERIFY: grant least-privilege permissions"]
    AUTH -- "Yes" --> BILL{"Quotas, cost, retention approved?"}
    BILL -- "No" --> BUDGET["VERIFY: billing admin confirmation"]
    BILL -- "Yes" --> LAB["Test pull/publish in lab repo"]
    LAB --> TEST{"Actual test passes?"}
    TEST -- "No" --> DIAG["Diagnose network, registry, auth"]
    TEST -- "Yes" --> GO["GO: roll out per reviewed policy"]
```

### 14.2. Pre-Implementation Checklist

| # | Condition | Verified By | Sufficient Evidence | Status |
| --- | --- | --- | --- | --- |
| 1 | Bitbucket **Cloud**, right workspace | Repo owner | URL and workspace slug | PASS/FAIL/UNKNOWN |
| 2 | Active **Standard/Premium** plan | Billing admin | Plan details/subscription | PASS/FAIL/UNKNOWN |
| 3 | Annual/contract/rollout (if applicable) | Billing/admin/Support | Subscription + Packages UI | PASS/FAIL/UNKNOWN |
| 4 | Workspace linked to right organization | Workspace/org admin | Verified link status | PASS/FAIL/UNKNOWN |
| 5 | Supported registry type | Tech lead | Type-specific docs | PASS/FAIL/UNKNOWN |
| 6 | Suitable package name/namespace | Package owner | Naming convention, no conflicts | PASS/FAIL/UNKNOWN |
| 7 | Right repository linked | Repo admin | Package record UI | PASS/FAIL/UNKNOWN |
| 8 | Permission to create record (Admin) | Repo admin | Appropriate Admin role | PASS/FAIL/UNKNOWN |
| 9 | Publish/consume permissions | Repo owner | Write/Read + visibility | PASS/FAIL/UNKNOWN |
| 10 | Valid token scopes/expiry | CI/security owner | Read/write scopes, vault ref | PASS/FAIL/UNKNOWN |
| 11 | Native CI tokens used in right repo | CI owner | Variables present and lab-tested | PASS/FAIL/UNKNOWN |
| 12 | Network/proxy/TLS compatible | Runner/network owner | HTTP/TLS check from real context | PASS/FAIL/UNKNOWN |
| 13 | Compatible package manager version | Maintainer | Supported client version | PASS/FAIL/UNKNOWN |
| 14 | Quotas and spend controls approved | Billing admin | Packages Storage/Network meters | PASS/FAIL/UNKNOWN |
| 15 | Tag/version/retention policy | Release owner | Release rules and immutable rules | PASS/FAIL/UNKNOWN |
| 16 | Create/publish/pull tested in **lab** | Developer/CI owner | Build/run ID + package version | PASS/FAIL/UNKNOWN |
| 17 | Commit traceability & release controls | Tech lead/SRE | SHA → pipeline → digest/version | PASS/FAIL/UNKNOWN |
| 18 | Revoke/delete/rollback plan | SRE/release owner | Runbook, owner, fallback version | PASS/FAIL/UNKNOWN |

**Scoring rule:** record **PASS** only with evidence in the target workspace/repo; **FAIL** when a condition is not met; **UNKNOWN** when lacking access or unverified. Never convert UNKNOWN to PASS based on assumptions.

### 14.3. Conclusion Template

```text
Workspace: acme-engineering (hypothetical)
Repository: checkout-api-training (hypothetical)
Package type: Container
Plan: Standard/Premium — requires actual evidence
Organization link: verified / not verified
Repository Admin: verified / not verified
Package record: created / missing
Visibility: Private / Internal
Publish/Read permissions: verified / not verified
Authentication: native Pipelines / API token
Network/TLS: verified / not verified
Current Packages Storage / Network allowance: (per billing)
Retention/immutable rules: approved / pending
Trial publish/pull outcome: pass / fail / not attempted
Decision: GO / NO-GO / NEEDS VERIFICATION
Owner and date:
```

## 15. Eligibility Troubleshooting Table

| Symptom | Possible Cause | Proper Check |
| --- | --- | --- |
| Packages menu missing | Free plan, billing/organization not ready, missing access, or rollout difference | Check exact workspace, plan, linked org, permissions |
| Standard workspace but unusable | Subscription/trial/annual migration or org linking unverified | Billing admin checks subscription; Support if needed |
| Packages menu present, no Create button | Lacks repository admin role | Ask repo admin to verify; do not blindly grant workspace Admin |
| Package creation rejected | Wrong repo selected, invalid/duplicate name, missing admin role | Read UI error and registry-type docs |
| Push returns package/image not found | Package record not created, wrong name or workspace slug | Verify record/namespace/repository |
| Docker push `401 Unauthorized` | Not logged in, expired token, or unsupported auth | Check login and token lifecycle |
| Docker push `403 Forbidden` | Missing repo Write or `write:package` scope | Check repo role + token scopes |
| Private Docker pull returns 403 | User lacks repo Read or read scope | Check linked repository |
| Workspace member cannot pull Internal | Not in that workspace, missing auth, or package still Private | Check visibility, membership, and read scope |
| Native Pipelines token fails on repo B | Native auth is scoped only to the running repo's packages | Use cross-repo visibility/credentials appropriately |
| Token has write scope but publish fails | Scope doesn't override missing repo Write, or package not created | Check both conditions |
| Maven/npm/pip/NuGet login fails | Wrong registry URL, client config/username format/token | Open documentation for the specific registry type |
| npm package does not appear | Scope/name mismatch with record or failed publish | Inspect `package.json`, registry scope, and logs |
| Maven version fails to resolve | Wrong Group ID/Artifact ID/repo URL, missing credentials | Inspect `pom.xml`, settings, registry URL |
| PyPI package fails to install | Name normalization/version, wrong index URL or auth | Check `pip`/`twine`/`uv` per docs |
| NuGet source/auth error | Wrong source URL or token/client version | Review NuGet docs and package source |
| Registry DNS fails to resolve | Network/proxy/firewall issue or wrong hostname | Test DNS from the actual runner/consumer |
| Registry TLS certificate error | Proxy interception or missing CA trust | Fix trust chain/CA; never disable TLS verification |
| Large image layer push fails | Exceeds 32 GB/layer or 7-minute upload timeout | Check sizes, network, and optimize Dockerfile |
| Cannot delete immutable tag | Workspace-level immutable protection | Check rules; only workspace admin handles exceptions |
| No pipeline trace shown on package version | Published from external CLI outside native Pipelines auth, or metadata lag | Check auth method and pipeline run |
| Package version deleted but storage didn't drop | Shared blobs and background GC | Monitor meter after cleanup; avoid mass deletions |
| Unexpected spike in storage/network charges | Many versions, frequent pulls, organization pooling | Check Usage → Meters, downloads, and usage trends |
| Repo deleted yet package name not reusable | Up to 30-day retention after repo deletion | Review policy; contact Support before recreating name |
| Package exists yet deployment fails | Deploy host lacks auth/route or invalid image/version | Test pull from deployment host and verify digest |
| Package contains credentials | Secret accidentally packaged into artifact | Revoke/rotate secret, handle incident and package per policy |

### 15.1. Error Isolation Order

1. **Plan & organization:** Is the menu/feature available?
2. **Repository linkage:** Does the record exist and point to the right repo?
3. **RBAC:** Does the actor hold Admin/Write/Read as needed?
4. **Token scopes:** Are read/write package scopes correct and unexpired?
5. **Client/endpoint:** Are registry hostname, package type, ID, and version right?
6. **Network/TLS:** Can the client reach the registry?
7. **Runtime:** Are Docker layers, upload time, or Gradle/npm/pip/dotnet behaviors compatible?
8. **Usage/retention:** Are quotas, spend controls, or immutable rules blocking it?
9. **Downstream:** After publish, can consumers fetch the exact right artifact?

Never "quick-fix" by making a repository public, switching a package to Internal, granting Admin to a bot, or disabling TLS verification before understanding the root cause.

## 16. Case Study: Evaluating Packages for the Commerce Team

### 16.1. Scenario

Team setup:

```text
Workspace: acme-engineering
Repository A: checkout-api (private)
Repository B: order-service (private)
Package to create: checkout-api (Container)
Consumer: staging deployment of checkout-api
Planned artifact: image v1.4.2
Pipeline: Bitbucket Pipelines running in repo A
```

Business goal: build an image from reviewed commits and store versions for accurate staging/production pulls. The team wants private artifact storage without an external registry if Packages fits.

### 16.2. Step-by-Step Evaluation

| Step | Hypothetical Situation | Decision |
| --- | --- | --- |
| 1 | Workspace is on Premium, billing active | Plan PASS |
| 2 | Workspace linked to right organization | Organization PASS |
| 3 | Container registry is among the five supported types | Type PASS |
| 4 | Tech lead only has Write, not repo Admin | **Cannot self-create record**; ask repo Admin |
| 5 | Repo Admin creates `checkout-api`, visibility Private | Package record PASS |
| 6 | Repo A pipeline has native variables | Test in lab job after review |
| 7 | Docker build+tests pass, push `v1.4.2` succeeds | Publish PASS |
| 8 | Staging host has valid token but lacks egress to `crg.apkg.io` | **NO-GO for deployment** until network access is approved |
| 9 | Network opened after review, staging pulls by digest | Consume PASS |
| 10 | Release policy requires immutable tags | Workspace admin configures rules before production |
| 11 | Billing admin reviews usage and sets alerts | Cost control PASS |
| 12 | Security verifies image scan and commit provenance | Release readiness PASS |

**Lesson:** "Being able to publish" is necessary, not sufficient for "using Packages in production releases." Consumer access, compliance, cost, and rollback are also required.

### 16.3. Using Internal to Share Across Repos

Later, the `order-service` team wants to consume `@commerce/checkout-client` published by repo A without reading repo A's source. Two options:

- **Private** and grant Read on repo A if policy permits.
- **Internal** so all workspace members can read the package while **keeping repo A's source closed**.

Before selecting Internal, verify the artifact contains no code or data meant only for a small team. **Internal broadens artifact access across the workspace**, not "private to repo B only."

### 16.4. Unsuitable Use Cases

If the organization needs a **central store for artifacts outside the five supported registries**—such as raw database backups or non-protocol deployment ZIPs—do not force them into Bitbucket Packages. Evaluate repository Downloads, object storage, or third-party registries based on functionality, retention, replication, data residency, and policy.

## 17. Lab Exercise: Checking Eligibility Without Incurring Unwanted Costs

### 17.1. Preparation

Use an authorized **lab workspace/repository**. Do not upgrade plans, create production tokens, or publish real packages without approval. If you lack permissions, complete the exercise as a **theoretical evaluation and simulation** without bypassing controls.

1. Identify the workspace slug and linked repository and record them in your worksheet.
2. Ask an admin to confirm plan and org link; never save screenshots containing billing secrets.
3. Choose **Container** or **npm** for the lab using an experimental package name that does not collide with real products.
4. Document the intended visibility policy and allowed consumers.
5. Verify who has Admin to create records, Write to publish, and Read to pull.
6. Estimate lab storage/network usage and identify budget thresholds and approvers.
7. State clearly when publishing must be avoided (e.g., missing billing approval, missing permissions, or unsupported package type).

### 17.2. Task A — Product Conditions

- Explain why a Free plan is insufficient for native Packages.
- Describe how to check the plan and linked organization.
- List all five currently supported registries.
- Compare a package registry with Git tags and Downloads.
- If you encounter a blog post claiming Packages only supports containers, identify its date and what has since changed.

### 17.3. Task B — Permissions and Visibility

Fill out the table below based on your lab account (this is a **self-check exercise**; never record real account IDs/secrets):

| Role | Can create record? | Can publish? | Can pull Private? | Can pull Internal? |
| --- | --- | --- | --- | --- |
| Repo Admin | ? | ? | ? | ? |
| Repo Write | ? | ? | ? | ? |
| Repo Read | ? | ? | ? | ? |
| Workspace member without repo Read | ? | ? | ? | ? |
| External non-workspace user | ? | ? | ? | ? |

Explain why `write:package:bitbucket` **does not automatically turn** someone lacking repo Write into a publisher.

### 17.4. Task C — Authentication and Registry Check

1. Check the docs for your chosen registry type.
2. List the token scopes for consumers vs. publishers.
3. Compare native Pipelines authentication with API tokens for external CI.
4. Describe how to test connectivity to `https://crg.apkg.io/v2/` without sending a token and why HTTP 401 can be a valid response.
5. If the lab is eligible and approved, create the **package record** via the UI.
6. Build **one small version containing no secrets**, publish it, and pull it from a lab environment.
7. Record the version/digest, commit SHA, and pipeline run if displayed.
8. If publishing is not authorized, **skip steps 5–7**, mark status as "Not attempted — waiting for authorization", and still complete the eligibility checklist.

### 17.5. Task D — Cost and Release Control

1. Look up Standard and Premium allowances as of the current check date.
2. Calculate the illustrative overage for 4 GB storage and 10 GB network assuming one Standard workspace/organization and no usage packs.
3. Explain why deleting a container tag does not necessarily reduce storage immediately.
4. Identify who is permitted to set immutable container tag rules.
5. Check whether package versions can be traced to pipelines/commits.
6. Propose retention and rollback controls before pruning artifacts.
7. Produce a GO / NO-GO / NEEDS VERIFICATION decision backed by evidence.

### 17.6. Assessment Rubric

| Criterion | Passing Evidence |
| --- | --- |
| Plan & billing | Knows Standard/Premium requirement and subscription status |
| Organization | Verifies linkage to the right organization |
| Package types | Names all five registries accurately and matches use case |
| Repository linkage | Understands pre-creating records and linking to repos |
| Permissions | Distinguishes Admin/Write/Read accurately |
| Visibility | Private vs. Internal, understands Internal is not Public |
| Authentication | read/write scopes, token expiry, repo-scoped native Pipelines |
| Network | Verifies registry DNS/TLS/proxy from the real context |
| Quotas | Knows Storage/Network meters and sample overage math |
| Release integrity | Commit SHA, pipeline, version/digest, immutable tags |
| Security | No hardcoded secrets; no excessive permissions or disabled TLS |
| Decision | GO/NO-GO/VERIFY backed by reasoning and owner |

## 18. Self-Check Questions

1. How does Bitbucket Packages differ from Git tags and Pipelines artifacts?
2. On what date did Packages become Generally Available?
3. Why do 2025 beta blog posts fail to reflect all currently supported registry types?
4. How many registry types does Packages currently support? Name them.
5. Does the Free plan qualify for Packages?
6. For Standard/Premium annual plans, why must actual workspace and billing status be checked instead of repeating old beta restrictions?
7. Why is linking a Bitbucket workspace to an Atlassian organization important?
8. Is the package namespace at the workspace level or repository level?
9. What object is every package record linked to?
10. Who has permission to create the initial package record?
11. Who can publish versions? Who can pull?
12. If a token has `write:package:bitbucket` but the account only has Repo Read, can it push?
13. What is the default visibility of a new package?
14. Does an Internal package allow workspace members without source repo access to read the artifact?
15. Does Internal mean anonymous public download?
16. Which scope is needed when you only want to pull/install?
17. Why should tokens have an expiration and be stored in a secret manager?
18. When should `BITBUCKET_PACKAGES_USERNAME` and `BITBUCKET_PACKAGES_TOKEN` be used?
19. Do native Pipelines credentials automatically grant access to another repository's packages?
20. Why must a record be created in the UI before publishing a package?
21. Does HTTP 401 from `/v2/` without a token always mean the network is broken?
22. How does Packages Storage differ from Packages Network?
23. How many GB of storage/network are included in Standard and Premium per the checked documentation?
24. What is the illustrative overage calculation for 4 GB storage and 10 GB traffic on Standard?
25. Why do network costs climb when the same package is pulled repeatedly?
26. What is the per-layer size limit and upload timeout for the container registry?
27. Is the `latest` container tag immutable by default?
28. Who manages immutable tag rules, and do they apply to Maven/npm?
29. Why doesn't deleting a container tag immediately free storage?
30. How can deleting a repository leave packages lingering and affect billing?
31. Why doesn't a successful package publish prove production readiness?
32. What minimum evidence is required for a GO decision?
33. If you lack permission to view the plan, should you mark PASS or UNKNOWN?
34. When a package type is unsupported or production networking is incomplete, should the decision be GO or NO-GO?

## 19. Official References

### Availability, Eligibility, and Permissions

- [Atlassian Support — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/): Standard/Premium plans, registry types, repo-linked packages, Private/Internal, Admin/Write/Read, API token scopes, and native Pipelines variables.
- [Atlassian — Linking Your Bitbucket Cloud Workspace to an Atlassian Organization](https://support.atlassian.com/bitbucket-cloud/kb/linking-your-bitbucket-cloud-workspace-to-an-atlassian-organization/): linking requirements, migration phases, and administration.
- [Atlassian — Bitbucket Licensing](https://www.atlassian.com/licensing/bitbucket): allowance tables, pricing/overages, organization meters, and annual plans.
- [Atlassian Support — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/): checking plans, subscriptions, billing administrators, usage meters, and spend controls.
- [Atlassian Support — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): current token scopes.

### Package Formats and Publishing

- [Atlassian — Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/): `crg.apkg.io`, creating image records, Docker push/pull, layer/upload limits, deleting tags, and garbage collection.
- [Atlassian — Set up and use immutable tags](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/): workspace rules, admin permissions, and tag immutability.
- [Atlassian — Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/): npm package records, npm/Yarn clients, auth, and publishing.
- [Atlassian — Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/): Maven/Gradle, groupId/artifactId, `settings.xml`, and version lifecycle.
- [Atlassian — Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/): pip/twine/uv/Poetry, index URLs, and tokens.
- [Atlassian — Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/): NuGet package sources, clients/auth, and publishing.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): Bitbucket Pipelines variables and security rules.

### Point-in-Time Announcements (Do Not Replace Current Documentation)

- [03/12/2025 — Bitbucket Packages generally available](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-container-registry).
- [13/04/2026 — Maven and npm support](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-now-supports-maven-and-npm).
- [24/06/2026 — PyPI and NuGet support](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-adds-pypi-and-nuget-support).

> **Key takeaway:** To use **Bitbucket Cloud Packages** properly and safely, verify **Standard/Premium plan → linked Atlassian organization → supported registry type → repo-linked package record → Admin/Write/Read & Private/Internal → scoped tokens → client/network/TLS → quotas & billing → trial publish and release traceability**. Never extrapolate from old beta posts, never hardcode tokens, never treat a published artifact as deployment-ready, and only issue a **GO** when every critical condition has evidence.
