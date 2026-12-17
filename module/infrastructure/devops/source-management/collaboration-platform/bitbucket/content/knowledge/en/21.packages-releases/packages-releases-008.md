# Managing Versions, Visibility, and Immutable Tags Where Supported

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, development teams use Bitbucket Cloud to collaborate across workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, and Pipelines. Once code is reviewed and built cleanly, teams need to store **distributable outputs**: container images, npm/Maven libraries, or Python/.NET packages. These outputs must carry **clear versions, appropriate access control, and evidence linking back to commits and pipelines**.

**Bitbucket Packages** is the package management system built into Bitbucket Cloud: packages live under a workspace namespace and are **linked to a repository**. This feature is available to workspaces on the **Standard or Premium** plan under current service limits. Atlassian currently documents **container/OCI, npm, Maven, NuGet, and PyPI**.

This lesson explores three questions in depth:

1. **Versioning:** How do we distinguish Git tags, package versions, container image tags, and immutable digests so releases remain reproducible?
2. **Visibility:** When should we choose **Private** vs. **Internal**, and who may view, download, publish, or delete?
3. **Immutable tags:** In the **Bitbucket Packages container registry**, how do **immutable tag rules** prevent someone with push permissions from accidentally or intentionally pointing a release tag to a different image?

After this lesson, you will be able to:

- Choose SemVer conventions and map Git commits to package versions/image digests.
- Create and inventory repo-linked packages, checking registry types and permissions.
- Distinguish Private vs. Internal and apply least privilege for producers and consumers.
- Understand API token limits and native Pipelines authentication scope.
- Design immutable version tags for container images where supported by the workspace.
- Test RE2 patterns before saving rules, understanding workspace-wide scope and rule limits.
- Inspect package version history, verify pipeline provenance, and manage deletions, retention, and rollbacks.
- Practice safely using sandbox data without exposing secrets or production artifacts.

> **Scope:** Guidance applies to **Bitbucket Cloud Packages**, not Bitbucket Data Center or arbitrary external Docker registries. Workspace `team-platform`, repository `orders-api`, package `orders-service`, versions, and hashes in examples are hypothetical. Changes to immutable tag settings must be performed by an authorized **workspace admin** after assessing workspace-wide impact. Never push or delete production packages merely to practice.

## 1. Understanding Objects and Management Scope

### 1.1. Repository, Package, Version, Tag, and Digest

| Object | Used For | Example | Guarantees Immutability Automatically? |
| --- | --- | --- | --- |
| **Git repository** | Storing source, CI config, history, and pull requests | `team-platform/orders-api` | Commit hashes identify Git content; branches are moving refs |
| **Git commit** | Pinpointing an exact state of source code | `a1b2c3...` | SHA binds to Git content; record the full hash |
| **Git tag** | Attaching a release name to a Git object/commit | `v1.4.0` | **Not** protected by container immutable tag settings |
| **Package** | Publishable unit inside Bitbucket Packages | `@team/orders-sdk`, `orders-service` | Package name/identity, not a single version |
| **Package version** | A specific release following registry conventions | `1.4.0`, `1.4.1-rc.1` | Edit/delete behavior depends on registry type and role |
| **Container tag** | Label referencing an image/manifest | `v1.4.0`, `latest` | **Mutable by default** in Bitbucket container registry |
| **Container digest** | Content-based identifier of an image manifest | `sha256:<digest>` | Strongest reference to pin an exact image |
| **Deployment** | Act of rolling an artifact out to an environment | `staging → sha256:...` | Evidence of deployment state, distinct from publish state |

Sharing the same name does not merge two objects into one:

~~~text
Git repository: team-platform/orders-api
Git commit:     a1b2c3d4e5f6...
Git tag:        v1.4.0 -> commit a1b2c3d4e5f6...

Package:        orders-service (Container)
Container tag:  crg.apkg.io/team-platform/orders-service:v1.4.0
Image digest:   crg.apkg.io/team-platform/orders-service@sha256:<FULL_DIGEST>

Environment:    staging
Deployed image: sha256:<FULL_DIGEST>
~~~

**Important:** A Git tag and a container image tag **do not link automatically** just because both are named `v1.4.0`. Your pipeline/release process must record the link between commit, build run, and digest.

### 1.2. Traceable Release Workflow

~~~mermaid
flowchart TD
    A["Developer: feature branch"] --> B["Pull request + code review"]
    B --> C["Merge checks + CI tests"]
    C --> D["Merge into permitted branch"]
    D --> E["Lock commit SHA and version"]
    E --> F["Build artifact once"]
    F --> G["Publish package version / container tag"]
    G --> H["Verify digest + visibility"]
    H --> I["Deploy per approval and environment"]
    I --> J["Smoke tests, release notes, and audit"]
    J --> K["Roll back to exact digest if needed"]
~~~

A `Successful` build alone does not prove a package was published, has the right permissions, or deployed to production. Keep **artifact identity** and **deployment evidence** separate.

### 1.3. Supported Bitbucket Packages Formats

Per Atlassian's 2026 documentation catalog:

| Registry | Contents | Version Name Example | Key Nuance |
| --- | --- | --- | --- |
| **Container/OCI** | Docker/OCI images | Tag `v1.4.0`, digest `sha256:...` | Supports **immutable container tags** |
| **npm** | JavaScript/TypeScript packages | `@team/orders-sdk@1.4.0` | npm version differs from **npm dist-tag** |
| **Apache Maven** | Java/JVM artifacts | `com.example:orders-sdk:1.4.0` | GAV consists of groupId, artifactId, version |
| **NuGet** | .NET packages | `Orders.Client 1.4.0` | Managed by package ID + version |
| **PyPI** | Python distributions | `orders-sdk 1.4.0` | Wheel/sdist and ecosystem versioning |

**Critical boundary:** Bitbucket's **immutable tag rules** feature is currently documented **only for the Bitbucket Packages container registry**. Never assume it applies to npm, Maven, NuGet, PyPI, or Git tags, and never promise identical immutability enforcement across all artifact types.

## 2. Eligibility and Ownership Model in Bitbucket Packages

### 2.1. Checking Plan and Permissions

Before adopting:

1. Verify the workspace is on **Standard or Premium** with Packages access enabled.
2. Confirm the exact **workspace slug** and target linked repository.
3. Verify the package creator holds **Admin** on the target repository.
4. If editing **immutable tag rules**, the operator must be a **workspace admin**.
5. Check storage/network/cost limits and artifact retention policies before pushing large images.
6. Confirm the build repository has Pipelines enabled and release owners are assigned.

If the Packages menu is missing in the UI, check plan, permissions, workspace enablement, and current UI. Never claim Packages exists on every Free workspace.

### 2.2. Packages Live in a Workspace Namespace but Link to a Repository

Bitbucket Packages uses a **workspace-level namespace**, while each package links to **one repository** to inherit its permission model. Example:

~~~text
Workspace: team-platform
│
├── Repo: orders-api
│   ├── Source code + bitbucket-pipelines.yml
│   └── Packages:
│       └── orders-service (container image)
│           ├── v1.4.0 → sha256:AAA...
│           └── v1.4.1 → sha256:BBB...
│
└── Repo: shared-libraries
    └── Packages:
        └── @team/orders-sdk (npm)
            ├── 1.3.0
            └── 1.4.0
~~~

The container path carries the workspace slug `crg.apkg.io/team-platform/orders-service`, yet publish and view rights depend on the **linked repository** and package visibility.

### 2.3. Where Can Packages Be Viewed?

Atlassian documents viewing Packages lists from:

- **Workspace → Packages:** catalog of packages across the workspace.
- **Project → Packages:** packages linked to repositories inside the project.
- **Repository → Packages:** packages linked directly to the open repository.

Click a package to view its details and version/tag list. For containers, click the image name and then a tag. For npm/PyPI/Maven/NuGet, open the package and corresponding version where supported in the UI.

Do not rely on a single list screen to claim a user can access all source code: package visibility and repository access are evaluated separately.

## 3. Visibility: Private and Internal

### 3.1. Two Primary Modes

Bitbucket Packages lets packages be **Private** or **Internal**:

| Mode | Who Can Read/Download/Install? | Opens Source Repo Access? |
| --- | --- | --- |
| **Private** (default) | Authenticated identities with access to the **linked repository** | No; follows existing repo permissions |
| **Internal** | **Workspace** members can view/pull/download/install the package even without source repo access | **No**; read access to the source repository is not granted |

**Internal is not Public on the Internet.** External users outside the workspace cannot download the package simply because it is set to Internal. Consumers must still authenticate with valid accounts/tokens; Internal does not mean anonymous access.

### 3.2. A Workspace Member Without Source Access Can Still Use an Internal Package

Example:

~~~text
Workspace: team-platform

Repo orders-api (Private)
  DevOps team: Admin/Write
  Mobile team: no read access to repo

Package orders-sdk (Internal)
  Mobile team: workspace members
  → Can install package (when properly authenticated)
  → CANNOT automatically view orders-api repo source
  → CANNOT automatically publish/delete versions
~~~

Atlassian notes that users permitted to read an Internal package without source repo access **will not see details linking back to the source repository** in breadcrumbs/URLs/package details in the same way repo members do.

This works well for shared libraries whose source must stay restricted to one team. However, it opens read access to **every workspace member**; if the workspace contains contractors or teams who shouldn't receive the package, consider keeping it Private with explicit repo permissions or separating workspaces along security boundaries.

### 3.3. Permission Matrix by Repository Role

| Role on Linked Repo | Private Package | Internal Package |
| --- | --- | --- |
| **Read** | Can consume package | Can consume |
| **Write** | Can publish new versions; can delete **versions/tags** per registry type | Still needs Write to publish and perform write actions |
| **Admin** | Can create/delete the **entire package** and manage related settings | Can toggle Internal sharing per UI/policy |
| **Workspace member without repo access** | Cannot read Private package | Can view/pull/install, **no publish permissions** |
| **User outside workspace** | Cannot read unless granted access through supported mechanisms | Gains no access merely because the package is Internal |

**Principle:** **Write** updates content/versions and cannot arbitrarily create/delete entire packages; **Admin** holds higher authority. Changing visibility affects the entire consuming audience, so assign it to **repository admins/owners**.

### 3.4. Designing for Your Needs

| Scenario | Recommended Visibility | Reason |
| --- | --- | --- |
| Backend image used solely by one repo's pipeline | **Private** | Keeps repo access scope tight |
| TypeScript library shared by multiple teams in the same workspace | **Internal**, once approved | Consumers don't need source repo read access |
| Artifact containing sensitive algorithms/keys/secrets | Do not publish sensitive data | Private does not substitute for content security |
| Package meant for public Internet distribution | Evaluate a registry/channel supporting public access | Internal does not mean public |
| Package used strictly in production environments | **Private** with least-privilege read tokens | Minimizes exposure surface |
| Code readable by specific contractors but not the entire workspace | Consider a repo/distribution channel with tighter ACLs | Internal may be overly broad |

### 3.5. Creating a Package and Choosing Visibility

In a workspace with Packages enabled:

1. Select **Create → Package**.
2. Choose the matching **Package type** (Container, npm, Maven, NuGet, PyPI).
3. Enter a compliant package name. For npm, use a scope such as `@team/orders-sdk`.
4. Choose the **Repository** the package links to.
5. Select **Private** or **Internal** per your approved access matrix.
6. Double-check name, type, repo, and visibility.
7. Click **Create**.
8. Confirm the package appears in the appropriate list.
9. Only then publish a version/image from a client/CI with Write permissions.

**Creating a package does not publish its first version.** Consumers need an actually published version to install.

### 3.6. Changing Visibility After Creation

Per documentation across registries, from **Repository → Packages**:

1. Open the target package.
2. Select **Edit access**.
3. Choose **Private** or **Internal**.
4. Review impact on consumers and CI jobs.
5. Click **Save**.
6. Test with accounts that have and lack repository access.

**Never treat toggling visibility as deleting already-downloaded copies.** While a package was Internal, workspace members could have installed/pulled copies into local machines or CI caches. Switching back to Private does not revoke downloaded copies.

## 4. Authenticating to Consume and Publish Packages

### 4.1. Scoped Atlassian API Tokens

Users/clients must authenticate with the registry per documentation:

- `read:package:bitbucket`: needed for **reading/consuming packages**.
- `write:package:bitbucket`: added when **publishing** packages.
- Actual token privileges also depend on the user's identity and repository/package visibility.

Never grant Write to apps that only run `npm install` or `docker pull`. Never confuse package scopes with `read:repository:bitbucket` or Git access tokens: they govern different resources.

For CI tools external to Bitbucket:

1. Create a token with appropriate scopes and expiration in Atlassian account settings.
2. Grant exact repository permissions to the identity owning the token.
3. Store the token in a secret manager / CI secret store.
4. Configure npm/Maven/Docker/Python/NuGet clients via official methods.
5. Never commit token-bearing `.npmrc`, password-bearing `settings.xml`, or real `.pypirc` files to Git.

### 4.2. Native Credentials in Bitbucket Pipelines

When a Bitbucket Pipelines step interacts with Bitbucket Packages, Atlassian injects:

- `BITBUCKET_PACKAGES_USERNAME`.
- `BITBUCKET_PACKAGES_TOKEN`.

These variables work inside the step and **grant access only to Packages linked to the repository running the pipeline**. Never treat them as tokens free to publish to every repo in the workspace.

If a workflow must publish or consume a package **linked to a different repository**, design access and integration per policy rather than assuming native credentials carry cross-repo permissions.

### 4.3. Keeping Secrets Out of Logs

- Never run `echo "$BITBUCKET_PACKAGES_TOKEN"`.
- Never enable `set -x` in scripts executing authentication commands.
- Never embed credentials in query strings or image tag names.
- Never use `docker login --password TOKEN` when `--password-stdin` is available.
- Never share logs or screenshots of credentialed `.npmrc`, Gradle properties, or Docker configs.
- Rotate or revoke tokens immediately if leaked, auditing copies in artifacts/history.

**Base64 is not encryption.** Some package clients require base64-encoded credentials in config files; protect that encoded output just as strictly as the raw secret.

## 5. Version Management: Consistent Naming Without Ambiguous Publishing

### 5.1. Using Semantic Versioning Where Appropriate

A clear convention is **SemVer**:

~~~text
MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD_METADATA]

1.4.0
1.4.1
2.0.0
1.5.0-rc.1
1.5.0+build.42
~~~

Core meaning:

| Component | When Changed |
| --- | --- |
| **MAJOR** | Backward-incompatible API/contract changes |
| **MINOR** | Backward-compatible feature additions |
| **PATCH** | Backward-compatible bug fixes |
| **Prerelease** | Pre-release candidate, e.g., `-rc.1` |
| **Build metadata** | Supplemental info; does not affect SemVer precedence |

Not every package ecosystem follows identical rules (Maven snapshots, npm prereleases, PyPI PEP 440, NuGet versioning). Follow the **target registry's rules** and avoid blindly rewriting version strings without validation.

**Note for container tags:** Docker tags do not allow every SemVer character; `+` in build metadata is invalid/unsafe in Docker tag names. Use `v1.5.0-rc.1` and record build metadata separately in provenance or OCI labels.

### 5.2. Git Tags and Container Tags Are Two Independent Milestones

Example:

~~~bash
# On a sandbox local clone, after confirming commit and review.
git log -1 --format='%H %s'
git tag -a v1.4.0 -m "Release 1.4.0"
git push origin v1.4.0
~~~

`git tag -a` creates an **annotated Git tag** pointing to a Git object/commit. Bitbucket Cloud provides a Repository tags page, yet **container registry immutable tags do not lock Git tags**.

For safe releases, control who can create/edit/delete Git refs, review tag/release processes, and record the full SHA. Never push Git tag `v1.4.0` for untested/unapproved code.

### 5.3. Suggested Versioning Policy

| Purpose | Suggested Name | Should It Be Immutable? |
| --- | --- | --- |
| Official release | `v1.4.0` | **Yes**, in the container registry |
| Release candidate | `v1.5.0-rc.1` | Should be immutable if used for testing/approvals |
| Temporary CI build | `ci-a1b2c3d` | Should be unique per commit/run with a retention policy |
| Environment pointer | `staging`, `prod` | Depends on release policy; if immutable, cannot easily be repointed |
| `latest` label | `latest` | Avoid for deployments; mutable by default |
| Hotfix | `v1.4.1` | **Yes**, create a new version instead of overwriting `v1.4.0` |

Some teams want `prod`, `staging`, or `latest-release` as mutable pointers that operators update per release. However, choosing **All tags are protected** blocks updating even those labels via image pushes. Decide clearly **which labels represent immutable release identities** and **which may move** before enabling rules.

### 5.4. Tracing Releases Back to Commits and Pipelines

Every version should have a release record:

~~~text
Package: orders-service
Registry: crg.apkg.io
Workspace: team-platform
Linked repository: team-platform/orders-api

Version/tag: v1.4.0
Git commit: <FULL_GIT_SHA>
Git tag: v1.4.0
Pipeline run: <BITBUCKET_PIPELINE_URL>
Image digest: sha256:<FULL_MANIFEST_DIGEST>
Visibility: Private
Immutable rule: matches ^v[0-9]+\.[0-9]+\.[0-9]+$
Approval: <REVIEW_OR_CHANGE_REFERENCE>
Deployment: <STAGING_OR_PROD_RUN_URL>
~~~

When publishing with **native Bitbucket Pipelines package authentication**, the package version UI can link to **the publishing pipeline**, linking artifacts back to builds. With external CI, no automatic link exists by default; track provenance through your team's workflow.

## 6. Container Images: Mutable Tags vs. Image Digests

### 6.1. Tags Can Be Overwritten by Default

In **Bitbucket Packages container registry**, an image reference has the form:

~~~text
crg.apkg.io/<workspace-slug>/<image-name>:<tag>
~~~

Example:

~~~text
crg.apkg.io/team-platform/orders-service:v1.4.0
crg.apkg.io/team-platform/orders-service:latest
~~~

Per Atlassian, **container tags are mutable by default**. Anyone with push access can push a different image under the **same tag**. That is risky for `v1.4.0`: the same name can pull a different image later than what was approved.

### 6.2. Tags Differ from Digests

~~~text
Tag:
  crg.apkg.io/team-platform/orders-service:v1.4.0
  -> may point to a different manifest if mutable

Digest:
  crg.apkg.io/team-platform/orders-service@sha256:<DIGEST>
  -> identifies a manifest by content
~~~

A manifest digest is not the output of `git rev-parse HEAD`. The Git SHA identifies a commit; the image digest identifies OCI manifest bytes. Both serve distinct roles and belong together in the release record.

**Defense in depth:** Lock version tags with immutability **and** pin digests in deployment manifests where policy permits. Even if a tag rule changes or another registry behaves differently, the digest guarantees exact artifact selection.

### 6.3. Illustrative Docker Commands

Before pushing, `orders-service` must be created and linked to the right repo in the UI. In a sandbox environment with a valid Dockerfile:

~~~bash
# Execute only against a sandbox registry after verifying permissions.
docker build \
  --tag crg.apkg.io/team-platform/orders-service:v1.4.0 .

# Reference commands; authenticate securely beforehand.
docker push crg.apkg.io/team-platform/orders-service:v1.4.0

# Consume an authorized build.
docker pull crg.apkg.io/team-platform/orders-service:v1.4.0
~~~

**Never run exercises against production packages.** Real pushes consume storage and trigger immutable rules. Never use `latest` as the sole identifier for running versions.

### 6.4. Inspecting Tags and Digests

From **Repository → Packages → image**:

1. Open the image's tag list.
2. Select tag `v1.4.0`.
3. Record version/image metadata, digest, and publishing pipeline if shown.
4. Cross-check the Git commit and tag against the release record.
5. Verify the exact same digest is selected for staging/production.
6. If anything disagrees, halt promotion and investigate before deploying.

Note there may be a brief delay between `docker push` finishing and the image appearing in the Packages UI. Do not assume a push failed just because the list lags; inspect push logs and refresh appropriately.

## 7. Immutable Container Tags: Mechanism and Limits

### 7.1. Who Can Enable Them and Where Do They Apply?

Atlassian provides **immutable tags** for the **Bitbucket Packages container registry**:

- Requires Packages and **workspace admin** permissions to configure.
- Rules are configured at the **workspace** level.
- Applies to container image tags across the **entire workspace**, regardless of which repository an image links to.
- **Does not apply to** Git tags, npm dist-tags, npm/Maven/NuGet/PyPI package versions, or external container registries.
- Default is **No tags are protected**.

**Important security boundary:** "Immutable" here means **tags cannot be overwritten/updated** after the first push while protected by a rule; it **does not** legally guarantee nobody can ever delete an artifact.

### 7.2. What Happens When a Tag Is Protected?

| Action | Outcome When Tag Matches Immutable Rule |
| --- | --- |
| First push of a new tag | **Succeeds** if other permissions/checks pass |
| Subsequent push pointing the same tag to a different image | **Rejected** |
| Attempt to edit/update a protected tag | **Rejected** |
| Repository Write user attempts to delete a protected tag | **Blocked** |
| Workspace admin deletes a protected tag | Has a **permission exception** per docs; must follow approved change processes |
| Tag not matching enabled rules | Follows standard mutable behavior |

This makes the feature ideal for `v1.4.0` and release tags. Exercise caution before enabling **All tags are protected** if existing pipelines overwrite `latest`, `staging`, or `prod`.

### 7.3. Three Protection Modes

A workspace admin goes to:

**Settings (gear icon) → Workspace settings → Packages → Container → Immutable tags**

Options:

1. **No tags are protected:** any container tag can be updated/deleted per standard permissions; **this is the default**.
2. **All tags are protected:** every container tag becomes immutable after its first push, including `latest` and moving aliases.
3. **Some tags are protected:** protects only tags matching one or more **custom rules**.

Save changes after selecting. This setting applies across the workspace, **not just the currently open repository**.

### 7.4. Custom Rules Use RE2 Expressions

When choosing **Some tags are protected**, each rule has:

- **Rule name:** administrative name.
- **RE2 pattern:** regex evaluated against the **container tag name** being pushed.
- **Pattern tester:** test sample tag names before saving.

Limits published by Atlassian:

- Maximum **7 custom rules per workspace**.
- Maximum **100 characters** per regex.
- Evaluated using the **current** rule configuration, including against already-existing tags once a rule is added.

RE2 is not PCRE; avoid unsupported features such as lookbehinds or backreferences. Write simple regexes anchored with `^` and `$` to prevent unintended matches.

### 7.5. Good and Bad Pattern Examples

| RE2 Pattern | Matches | Does Not Match | Purpose |
| --- | --- | --- | --- |
| `^v[0-9]+\.[0-9]+\.[0-9]+$` | `v1.4.0` | `v1.4.0-rc.1`, `latest` | Protect 3-part SemVer releases |
| `^v[0-9]+\.[0-9]+\.[0-9]+-rc\.[0-9]+$` | `v1.5.0-rc.1` | `v1.5.0` | Protect release candidates per convention |
| `^release-[0-9]{4}-[0-9]{2}$` | `release-2026-12` | `release-2026-12-hotfix` | Protect monthly releases |
| `^(prod|staging)$` | `prod`, `staging` | `latest` | Lock environment labels intentionally |
| `^latest$` | `latest` | `latest-dev` | Lock exact `latest` label if desired |

**Warning:** Regex checks **tag name strings**, not whether the image is secure or whether the version exists in Git. A monthly pattern does not verify the month falls within 01–12. CI/approval policies must still validate semantics.

### 7.6. Using the Pattern Tester Before Enabling Rules

Recommended process:

1. List all existing tag formats and pipeline naming conventions.
2. Decide protection targets: official releases, release candidates, or all tags.
3. Write short, readable regexes; avoid overly broad patterns like `.*` unless intending to lock everything.
4. In **Pattern tester**, verify both tags that **should match** and tags that **should not match**.
5. Assess impact across every repository in the workspace.
6. Review rules with owners of container-publishing pipelines.
7. Save the rule as a workspace admin.
8. On a sandbox package, verify **first push succeeds, subsequent overwrite is rejected** once authorized and planned.
9. Record the decision, regex, change date, approver, and rollback criteria.

Do not wait for a production push to fail before discovering a regex accidentally locked `latest` or `nightly`.

### 7.7. Adding, Editing, or Deleting Rules

Immutable protection is evaluated against the **current configuration**:

- Adding a rule matching an existing tag can immediately make that older tag protected.
- Editing a regex can change the protected tag set across all repositories.
- Deleting a rule can leave previously protected tags **no longer protected by that rule**.
- Switching from Some to All can break pipelines updating dynamic aliases.

Every rule edit is a **workspace-level change** needing impact assessment and a rollback plan. Never tweak rules impulsively in a production workspace.

## 8. Do Not Confuse Git Tags, npm Dist-Tags, and Container Tags

### 8.1. Three Tags Serving Different Purposes

| Tag | Target Object | Use Case | Locked by Container Immutable Rules? |
| --- | --- | --- | --- |
| **Git tag** | Git object/commit | `v1.4.0` marking a source release | **No** |
| **npm dist-tag** | Alias for an npm package version | `latest`, `next` pointing to `1.4.0` | **No** |
| **Container tag** | Image manifest/digest | `orders-service:v1.4.0` | **Yes**, if matching a rule in Bitbucket registry |

An `npm dist-tag latest` can be reassigned across versions via registry-supported npm CLI commands. That behavior is **unrelated** to container immutable tag rules.

### 8.2. Each Registry Has Its Own Versioning/Retention Rules

**npm:**

- Lock `name` and `version` in `package.json`.
- Run `npm publish` after package creation and client authentication.
- For preview channels, use prerelease versions and matching npm dist-tags.
- Never assume npm dist-tags are immutable just because container tags are protected.

**Maven:**

- Define `groupId`, `artifactId`, and `version`.
- Match dependency/artifact metadata and Bitbucket Maven registry URLs.
- Follow Maven/Gradle and registry SNAPSHOT/release semantics rather than applying Docker tag rules.

**PyPI/NuGet:**

- Versions follow package manager standards (Python PEP 440, NuGet conventions).
- Publish/install using Bitbucket-documented clients.
- Never infer that workspace Container → Immutable tags protects these package versions.

**General rule:** A registry may restrict republishing the same version, yet that is a **registry-specific rule**, not proof that Bitbucket applies a single universal immutable-tag switch across every package format.

## 9. From Bitbucket Pipelines to Package Version

### 9.1. Designing a Safe Release Pipeline

Recommended model:

~~~text
Pull request
  -> Review source + Dockerfile + bitbucket-pipelines.yml
  -> Merge checks + automated tests
  -> Merge per branch policy
  -> Release operator approves version / Git tag
  -> CI builds image / compiles package
  -> SBOM, scan, provenance if configured
  -> Publish new version to Bitbucket Packages
  -> Verify image digest + immutable rule
  -> Promote exact artifact across deployment environments
~~~

Use a **unique version tag** for each new release. If a bug fix is needed post-release, create `v1.4.1` or the next version instead of overwriting `v1.4.0`.

### 9.2. Example Docker Package Publish from a Tag Pipeline

**Design reference example** for a sandbox repo with a `Dockerfile` and pre-created `orders-service` package. Authorized operators must review before triggering real publishes:

~~~yaml
image: atlassian/default-image:5

pipelines:
  tags:
    'v*':
      - step:
          name: Publish container image to Bitbucket Packages
          services:
            - docker
          script:
            - test -n "$BITBUCKET_TAG"
            - docker build --tag "crg.apkg.io/team-platform/orders-service:$BITBUCKET_TAG" .
            - printf '%s' "$BITBUCKET_PACKAGES_TOKEN" | docker login crg.apkg.io --username "$BITBUCKET_PACKAGES_USERNAME" --password-stdin
            - docker push "crg.apkg.io/team-platform/orders-service:$BITBUCKET_TAG"
~~~

Explanation:

- `pipelines.tags.'v*'` triggers only on matching tags; the example alone is not a release approval gate.
- `BITBUCKET_TAG` exists in tag-triggered runs; never rely on it indiscriminately in branch runs.
- `BITBUCKET_PACKAGES_USERNAME/TOKEN` uses native credentials of the **current repository**.
- `services: docker` supplies the Docker daemon for build/push steps.
- `--password-stdin` avoids passing tokens as shell arguments visible in process lists/logs.
- If `v1.4.0` matches an immutable rule, the first push succeeds and subsequent overwrites fail.

**Not production-complete on its own:** Add strict tag-naming validation, Git tag creation controls, approvals, signed artifacts/SBOMs if required by policy, duplicate-publish guards, pinned dependencies, scans, secrets/runner hardening, and actual digest recording. Never auto-publish on every PR or push without governance.

### 9.3. When `docker push` Fails Due to Immutable Tags

Suppose:

~~~text
Tag: crg.apkg.io/team-platform/orders-service:v1.4.0
First run: image digest sha256:AAA... -> push succeeded

Pipeline rerun / rebuild:
  same tag v1.4.0 but manifest sha256:BBB...
  -> Bitbucket rejects overwrite because tag is immutable
~~~

**Proper response:**

1. Check whether `v1.4.0` was already published earlier.
2. Compare commit SHAs, build runs, and old vs. new digests.
3. If the earlier release was already right: **do not repush**; promote the already-approved digest.
4. If code genuinely changed: create a new version (`v1.4.1`) after review/approval.
5. If a bad build was published: follow incident/release correction workflows with a workspace admin rather than deleting or weakening rules to overwrite.
6. Prevent casual reruns from repeating publish steps: pipelines should be **idempotent** or detect existing versions prior to pushing.

A "tag protected" error can mean the **safety guardrail worked as intended**, not a registry outage.

## 10. Retaining Versions and Deleting Packages

### 10.1. Deleting a Version/Tag vs. Deleting a Package

| Action | Reference Permission | Impact |
| --- | --- | --- |
| **Delete container tag** | Repo Write, though immutable tags impose extra limits | Tag becomes unpullable; storage may not shrink immediately |
| **Delete container image** | Repo Admin | Removes the entire image and all associated tags |
| **Delete npm/PyPI package version** | Repo Write | Version becomes uninstallable; data deleted per registry |
| **Delete entire npm/PyPI package** | Repo Admin | All versions of the package become unusable |
| **Toggle Private/Internal** | Authorized role | Changes who can view/pull; does not delete already-pulled copies |

**Immutable tag exception note:** Repo Write **cannot delete protected tags** without workspace-admin permissions documented by Atlassian; repository Write never overrides container tag protection.

### 10.2. Never Rewrite Release History

Sound release policies typically:

- Never reuse a version number for a different artifact.
- Enforce retention for `ci-*`/snapshot tags while preserving official releases.
- Retain at least versions running in production or supported environments.
- Record SHAs, digests, timestamps, changelogs, approvals, and dependency graphs.
- Require owner review and consumer checks before version deletion.
- Never make `latest` the source of truth for rollbacks.

Deleting a version can break consumer pipelines or old deployment rollbacks. Never delete merely because something looks "unused for a while" without an inventory.

### 10.3. Deleting Repositories/Workspaces Affects Packages

Per Bitbucket Cloud documentation:

- **Deleting a workspace:** workspace packages become inaccessible; Atlassian may retain them in the system for up to **30 days**, without storage charges during that period per docs.
- **Deleting a repository:** packages linked to that repo become inaccessible yet may remain in the system for up to **30 days**; during that time **storage charges may still apply** and **image names cannot be reused**.
- To avoid retention storage charges upon repo deletion, inspect and delete linked packages **before** deleting the repository per instructions.

Never treat "retained up to 30 days" as a data-recovery guarantee. Export/back up critical artifacts per policy before deletions.

### 10.4. Monitoring Costs

Bitbucket Packages meters plan quotas/usage under metrics such as **Packages Storage** and **Packages Network**. Example:

~~~text
3 container images
~500 MB per image
10 versions retained per image

Rough storage estimate:
  3 × 500 MB × 10 = 15 GB
~~~

This is strictly a planning example; real layer sharing/deduplication, manifests, tag deletions, and billing logic vary. Check **Manage your plan and billing** for your workspace instead of guessing from tag counts.

## 11. Security and Supply-Chain Integrity

### 11.1. Visibility Does Not Validate Contents

A Private package does not guarantee:

- Zero embedded secrets or production configs.
- Zero malicious dependencies.
- Zero vulnerabilities in OS/base images.
- That it came from a reviewed commit.
- That a Write user didn't publish a rogue build.
- That consumers don't already hold cached copies.

Always inspect sources, dependencies, SBOM/scans per policy, and CI permissions before publishing.

### 11.2. Immutable Tags Do Not Replace Image Signing

An immutable tag guarantees **a tag name cannot be repointed to a new digest** while rules protect it. It does not prove:

- Who built the image.
- That the build came reproducibly from approved source.
- Whether the image is signed.
- That the registry or consumer environment is trusted.
- That users guarded read/write tokens properly.
- That a workspace admin hasn't altered policy or deleted protected tags.

Add provenance, signed artifacts, vulnerability scanning, digest pinning, and audit trails proportional to risk.

### 11.3. Restrict CI Write Permissions

Never allow untrusted PR branches to publish packages into a production workspace. When publish scripts live inside `bitbucket-pipelines.yml`, reviewers must check:

1. Who can modify the YAML/Dockerfile?
2. Which branches/tags trigger publishing?
3. Are native pipeline credentials scoped strictly to the right repository's packages?
4. Is the package Private or Internal?
5. Which release versions are protected by tag rules?
6. Is there a review/approval gate before publishing?
7. On reruns, could the pipeline republish the same tag?
8. Could secrets leak into logs or artifacts?

**Never push a Git tag onto unvetted code** just to trigger a tag pipeline. A Git tag is merely a trigger/marker, not a substitute for team approval policy.

## 12. Real-World Scenarios

### 12.1. Shared Library Without Sharing Source Code

The Payments team writes `@team/payments-sdk` in a private repo. The Mobile team needs the library without viewing Payments' source repository.

**Design:**

- Link the package to the Payments repo.
- Set visibility to **Internal** after repo admin approval.
- Mobile developers are workspace members authenticating with a read-package-scoped token.
- Mobile can only install pinned versions, with **no publish or source read access**.
- Payments CI uses repo Write / repo-scoped native tokens to publish new versions.
- If access must be limited to **only a few** teams, Internal may be too broad; re-evaluate the trust boundary.

### 12.2. A Release Tag Gets Overwritten

`orders-service:v1.4.0` was running in production with digest `sha256:AAA...`. Someone rebuilt and pushed digest `sha256:BBB...` onto that same tag while immutable rules were off.

**Risk:** Tag-based consumers can pull a different image than what was reviewed. Resolution flow:

1. Halt new promotions/deployments of the disputed tag.
2. Cross-check pipeline runs, digests, and active environments.
3. Log an incident/change record; preserve evidence.
4. Cut a valid new version if code changes are needed.
5. Enable immutable rules for release tags after workspace-wide review.
6. Pin digests for critical deployments.

### 12.3. Enabling "All Tags Protected" Breaks Nightly Pipelines

A workspace has a nightly pipeline always pushing `:latest` or `:nightly`. An admin turns on **All tags are protected**.

**Result:** The first publish works, and subsequent ones fail trying to overwrite the old tag. This is the rule working as designed, not lost Write permission.

**Fix:** Before enabling, separate mutable aliases from immutable release tags. Choose **Some tags are protected** matching `^v[0-9]+\.[0-9]+\.[0-9]+$` so genuinely moving tags stay outside the rule, while avoiding mutable aliases for production pinning.

### 12.4. An Internal Package Is Seen by More People Than Intended

A repo admin flips a package from Private to Internal intending only the QA team to download it. However, the workspace includes contractors and unrelated teams.

**Analysis:** Internal opens read access to **every workspace member**, with no "QA-only" filter. Reassess security requirements, revert to Private if appropriate, grant selective repo permissions, or use an ACL-capable distribution channel. Reverting visibility will not recall already-downloaded copies.

### 12.5. A Package Version Is Deleted Before Old Projects Upgrade

A team deletes `@team/orders-sdk@1.2.0` because `1.5.0` exists. An application still pins `1.2.0`.

**Consequence:** Builds using that application's lockfile break because the pinned version is gone. Retention policies must reflect consumer inventories and support lifecycles, not merely "latest version."

## 13. Lab Exercise A — Designing Visibility and Permissions

**No real package publishing required.** Use the matrix below to design permissions before implementation:

~~~text
Workspace: team-platform
Repo A: backend-core (Private)
Repo B: mobile-client (Private)

Members:
  Backend maintainer: Admin/Write Repo A
  Mobile developer: Read Repo B, no access to Repo A
  Contractor: workspace member, not allowed to view backend source
  External user: outside workspace

Package X: backend-sdk, linked to Repo A
~~~

### Tasks

1. Choose **Private** or **Internal** visibility if Mobile must install `backend-sdk`.
2. Specify who may read the package and who may publish.
3. State the condition under which Internal becomes an **unsuitable** choice.
4. Choose the API token type and minimal permissions for Mobile.
5. Explain why Mobile still cannot read Repo A.
6. Describe how to verify with two test accounts having different permissions.
7. Draft a visibility change description for owner approval.

### Acceptance Criteria

| Criterion | Required Outcome |
| --- | --- |
| Visibility | Accurately distinguishes Private vs. Internal |
| Consumer | Identifies who inside the workspace can read |
| Producer | Only identities with Write/Admin can publish |
| Source repo | Source access remains closed when package goes Internal |
| Token | Read scope for consumers; Write only for publishing |
| Risk | Calls out contractors / other groups inside workspace |

## 14. Lab Exercise B — Paper-Testing Immutable Tag Rules

### Context

A workspace holds these container tags:

~~~text
orders-service:v1.4.0
orders-service:v1.4.1
orders-service:v1.5.0-rc.1
orders-service:ci-a1b2c3
orders-service:latest
orders-service:prod
payments-service:v2.0.0
~~~

A workspace admin plans to use **Some tags are protected** with:

~~~text
^v[0-9]+\.[0-9]+\.[0-9]+$
~~~

### Tasks

1. Identify which tags the pattern protects.
2. Which tags stay mutable, and why?
3. Does the rule affect `payments-service:v2.0.0`?
4. To protect release candidates as well, write an additional RE2 pattern (and test it).
5. Explain why `latest` can stay mutable while production must still pin digests.
6. Why must the admin check **all repos** in the workspace?
7. If the rule is added after `v1.4.0` was already published, what happens to that tag?
8. If a Write user tries to delete a protected tag, what is the expected result?
9. Describe the workspace admin's deletion exception and the required approval flow.
10. Complete a review checklist prior to applying the rule.

### Check Answers

- The pattern protects `v1.4.0`, `v1.4.1`, and `payments-service:v2.0.0` (rules evaluate tag names **workspace-wide**).
- `v1.5.0-rc.1` does not match; `ci-a1b2c3`, `latest`, and `prod` do not match either.
- A separate pattern for RCs is `^v[0-9]+\.[0-9]+\.[0-9]+-rc\.[0-9]+$`.
- Repository Write users cannot delete protected tags; **workspace admins** hold an exception per docs.
- Adding a rule can protect **already-existing tags**.

**Never test overwrites/deletions on production.** In a sandbox with admin rights, run the built-in **Pattern tester** first; only run test publishes with owner approval and a cleanup plan.

## 15. Lab Exercise C — Verifying Provenance and Release Planning

Suppose the team prepares release `v1.6.0`:

~~~text
Repository: team-platform/orders-api
Git tag: v1.6.0
Commit SHA: a1b2c3... (illustrative)
Package: orders-service (Container)
Image tag: v1.6.0
Expected digest: sha256:<DIGEST_FROM_BUILD>
Visibility: Private
Container immutable rule: ^v[0-9]+\.[0-9]+\.[0-9]+$
Deployment target: staging before production
~~~

### Steps

1. Verify the pull request passed review and merge checks.
2. Confirm the Git tag points to the **exact full commit SHA**.
3. Read the build/publish pipeline config without triggering a production publish.
4. Confirm the image package links to the right repo with Private visibility.
5. Verify `v1.6.0` matches the immutable rule.
6. Locate the publishing pipeline run, timestamp, author, and build status.
7. Compare the displayed image digest against the release record.
8. Verify staging deployment uses the exact digest rather than only a mutable tag.
9. State the conditions required before promoting to production.
10. Document how to handle a pipeline rerun rejected for overwriting an immutable tag.

### Recording Table

| Field | Value to Record |
| --- | --- |
| Workspace/repository | Exact slug |
| Package type/name | Container/`orders-service` |
| Visibility | Private/Internal and rationale |
| Version/tag | `v1.6.0` |
| Git commit | Full SHA |
| Pipeline | URL + build number |
| Digest | Full `sha256:...` |
| Immutable protection | Which rule matches |
| Checks | Tests, scans, approvals |
| Deployment | Environment, run, and health verification |
| Owner | Release owner |

### Passing Criteria

Learners can explain **source commit ↔ build pipeline ↔ package version ↔ digest ↔ deployment**, along with the limits of each piece of evidence and visibility setting.

## 16. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Packages menu missing | Plan lacks feature, missing permissions, or ineligible workspace | Check Standard/Premium and permissions |
| Create package rejected | Lacks repo Admin or wrong repo/link | Ask owner to create package; avoid unnecessary broad roles |
| `docker push` returns 401 | Wrong/expired token, unauthenticated client | Check token in secret store without logging it |
| `docker push` returns 403 | Missing `write:package:bitbucket` or repo Write | Check both scope and repo permissions |
| `docker pull` fails | Missing read scope/repo access or Private package | Check visibility and read permissions |
| Internal package fails for external user | Internal covers workspace members only | Invite/authorize per policy; never make public casually |
| Internal package hides source repo | User lacks linked repo permissions | Expected metadata-hiding behavior |
| Image missing right after push | UI update lag | Check push logs and refresh appropriately |
| Pushing existing tag rejected | Tag matches immutable rule | Do not overwrite; verify digest and bump version |
| New tag not locked | Rule mismatch or protection = No tags | Use Pattern tester; inspect workspace settings |
| `latest` fails to update | All tags protected or rule matches `latest` | Redesign alias/policy rather than disabling protection hastily |
| Rule change affects multiple repos | Setting is workspace-level | Run impact assessment and owner review |
| `npm install` cannot find version | Wrong registry URL/scope, missing rights, or deleted version | Check config, provenance, and retention |
| Deleting protected tag denied | Caller is not workspace admin | Use admin process; do not work around |
| `docker manifest DELETE` fails | Registry lacks full OCI DELETE/tags APIs | Use UI/official workflows and check docs |
| Pipeline fails pushing to another repo's package | Native credentials are scoped strictly to same repo | Design proper identity/permissions |
| Pipelines reports Successful yet package not updated | Job didn't publish, ignored push failure, or UI lag | Inspect step logs/pipeline link and compare digests |
| Storage charges remain after repo deletion | Packages can be retained up to 30 days on repo deletion | Inventory/delete packages prior to repo deletion when approved |
| Consumers pulling `latest` get different content | Mutable tag shifted | Pin digests and use immutable version tags |
| One version has two differing artifacts | Inconsistent publish/version policy | Halt promotion, investigate, release a new version |

### Quick Diagnostic Flow

~~~text
Cannot consume package?
├── Package pre-created + exact version published?
├── Registry URL / workspace slug / package name accurate?
├── Private or Internal?
├── Consumer holds read scope and matching permissions?
└── Version/tag still present or deleted?

Cannot publish?
├── Producer holds write scope + repo Write?
├── Package linked to the right repository?
├── Tag already exists?
│   ├── Immutable protection active? → Do not overwrite.
│   └── Unprotected? → Review release policy before modifying.
└── Pipeline logs / OCI client error / storage quota?

Suspect a release was altered?
├── Cross-check Git SHA.
├── Cross-check pipeline run.
├── Cross-check package version/tag and full digest.
└── Check immutable rules and deployed digest.
~~~

## 17. Self-Check Questions

1. How do a package and a Git repository differ in purpose?
2. Are Git tag `v1.4.0` and container tag `v1.4.0` automatically the same object?
3. What is a container image digest used for?
4. Why keep both the full Git commit SHA and image digest in a release record?
5. Who can view and pull a Private package?
6. Is an Internal package public on the Internet?
7. What can a user with only workspace membership and no repo access do with an Internal package?
8. Does changing Private → Internal allow consumers to read the source repo?
9. How do Repo Read/Write/Admin differ for package permissions?
10. What token permission should a consumer that only runs `docker pull` have?
11. Does Pipelines' native `BITBUCKET_PACKAGES_TOKEN` work across every repo in the workspace?
12. When should SemVer MAJOR increment?
13. How do Git tags, npm dist-tags, and container tags differ?
14. Are Bitbucket container tags mutable or immutable by default?
15. Who can configure immutable tag rules?
16. Does immutable protection apply at the repository or workspace level?
17. What are the maximum number of RE2 rules and maximum characters per pattern under current docs?
18. What happens on the first push vs. overwriting a protected tag?
19. Can a repo Write user delete a protected tag? What exception does a workspace admin have?
20. Why can **All tags protected** break a pipeline pushing `latest`?
21. Can adding a new rule protect tags published earlier?
22. Do immutable container rules protect npm versions and Git tags?
23. How does deleting a version differ from deleting an entire package?
24. Why shouldn't old versions be deleted merely because a newer version exists?
25. What must be checked before deleting a repository that owns Packages?
26. If an Internal package is visible to too many people, does switching back to Private recall already-downloaded copies?
27. Why aren't a green pipeline and immutable tag enough to prove an artifact is secure?
28. When `v1.4.0` is rejected from being overwritten, which release action is safer?

### Key Answer Hints

- **Q2:** No; a Git ref and a container tag are separate objects.
- **Q3:** Pinning exact image/manifest content rather than just a tag name.
- **Q6:** No; Internal opens read access only to workspace members.
- **Q7:** Can view/pull/install, without automatically gaining publish rights or source repo read access.
- **Q11:** No; native credentials bind to the repository running the pipeline.
- **Q14:** Mutable by default.
- **Q16:** Workspace-wide for the Bitbucket Packages container registry.
- **Q17:** Up to 7 rules, up to 100 characters per rule.
- **Q18:** First push succeeds with valid permissions; overwriting a protected tag is rejected.
- **Q20:** `latest` cannot be repointed to a new digest after its initial push.
- **Q22:** No; applies only to Bitbucket container registry tags.
- **Q28:** Verify the old artifact and cut a newly approved version instead of overwriting.

## 18. Release Team Adoption Checklist

- [ ] Workspace has Packages on Standard/Premium and quotas/storage/network have been checked.
- [ ] Packages are created with exact types and linked to the right repositories.
- [ ] Private/Internal selected based on authorized consumer audience, never mistaking Internal for Public.
- [ ] Consumers hold Read, publishers hold Write, and admins hold Admin appropriately.
- [ ] Consumers receive only `read:package:bitbucket`; Write added strictly when required.
- [ ] Native Pipelines credentials used strictly within documented repository scope.
- [ ] Versioning policy specifies SemVer/prereleases, package types, and release owners.
- [ ] Git tags, package versions, container tags, and image digests are distinguished and linked via provenance.
- [ ] Every release records full Git SHA, pipeline URL, and artifact digest.
- [ ] Immutable tags enabled for official container releases where supported.
- [ ] Workspace admin approved No/Some/All tags protected before rollout.
- [ ] RE2 rules validated in Pattern tester with positive and negative test cases.
- [ ] Workspace-wide impact assessed, including `latest`/`nightly`/`prod` aliases.
- [ ] No assumption that immutability applies to npm, Maven, NuGet, PyPI, or Git tags.
- [ ] Active consumer-used versions are protected from deletion; retention has owners and reviews.
- [ ] Tag/package deletions require approval, noting workspace admin exceptions on protected tags.
- [ ] Packages audited prior to repo/workspace deletion along with storage billing impacts.
- [ ] Publish pipeline source/YAML passes PR/review and merge checks.
- [ ] Zero credentials in Dockerfiles, committed registry configs, logs, or artifacts.
- [ ] When a publish is blocked by an immutable tag, rules are never loosened to bypass controls.
- [ ] Production deployments pin digests or immutable artifact identities, not solely `latest`.
- [ ] Audit trail maintained for releases, visibility changes, and immutable rule edits.

## Official References

- [Atlassian Support — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/): Standard/Premium eligibility, Private/Internal, repo-inherited permissions, and native Pipelines credentials.
- [Atlassian Support — Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/): creating container packages, `crg.apkg.io`, push/pull, tag listings, and tag/image deletion.
- [Atlassian Support — Set up and use immutable tags in the container registry](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/): configuring No/All/Some, RE2, rule limits, update/delete protection, and workspace scope.
- [Atlassian Support — Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/): publish/install, versions, dist-tags, permissions, and visibility.
- [Atlassian Support — Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/): Maven/Gradle, artifact versions, and permissions.
- [Atlassian Support — Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/): Python package upload/install and versioning.
- [Atlassian Support — Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/): .NET packages, publish/consume, and access.
- [Atlassian Support — Repository tags](https://support.atlassian.com/bitbucket-cloud/docs/repository-tags/): creating/comparing Git tags and annotated tags, distinct from container tags.
- [Atlassian Support — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/): Packages Storage/Network and billing/limits.
- [Atlassian Support — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): managing secrets in Pipelines.
- [Atlassian Support — Use Docker images as build environments](https://support.atlassian.com/bitbucket-cloud/docs/use-docker-images-as-build-environments/): pinning Docker images by digest and using trusted build images.
- [Atlassian Blog — Prevent container image overwrites with immutable tags](https://www.atlassian.com/blog/bitbucket/prevent-container-image-overwrites-with-immutable-tags-in-bitbucket-packages): June 2026 announcement of the immutable tags feature.

> **Key takeaway:** **Private** restricts consumers by source repo permissions; **Internal** opens package reads to workspace members without exposing source; **immutable container tags** protect version labels from being repointed to another digest after their first push. Always keep Git tags, package versions, container tags, and image digests distinct, pair them with provenance + reviews + least privilege, and apply immutability controls only to the registries/formats Bitbucket actually supports.
