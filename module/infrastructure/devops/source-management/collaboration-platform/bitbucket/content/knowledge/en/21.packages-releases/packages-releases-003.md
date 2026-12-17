# Organizing Packages by Workspace and Linked Repository in Bitbucket Cloud

> **Chapter:** Packages and Releases  
> **Module:** `COLLABORATION_BITBUCKET` — learning how to organize collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage code changes and team releases.  
> **Scope:** Bitbucket Cloud **Packages**: workspace-level namespace, single-repository linkage per package, Private/Internal access control, publishing and consuming, Pipelines integration, versioning, billing, and lifecycle governance. All workspace names, repositories, packages, application domains, and business versions in examples are hypothetical. Hands-on exercises are designed for sandbox repositories to prevent unintended production package publishing.

A workspace `commerce-team` has three repositories: `shared-utils` builds a shared TypeScript library, `payment-api` implements the payment service, and `storefront-web` develops the web frontend. The team wants to publish the shared library and container images so other projects can install or deploy them. Simply attaching build files to pull requests or relying on Pipelines artifacts leaves key questions unanswered: **Which repository owns the package? Who has read access without seeing the source? Who can publish new versions? Which registry URL is used to install the package? If the original repository is deleted, can the packages still be used?**

Bitbucket Packages is a built-in package registry in Bitbucket Cloud. Its design rests on **two distinct axes**:

1. **The workspace** provides the **registry namespace** and a centralized place to list and manage packages.
2. **The linked repository** is the **source of access authority** for the package: Admin, Write, and Read permissions plus Private/Internal visibility govern who can create, publish, download, or delete it.

Therefore, **a package lives under the workspace namespace, not in an ownerless "shared package pool."** You must intentionally choose the linked repository and define permissions and lifecycles clearly.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Describe the relationship between **workspace → package registry namespace → linked repository → package → version/tag**.
2. Distinguish a Git repository, project, package, package version, container tag/digest, and Pipelines artifact.
3. Explain **project/workspace/repository Packages views** and why filtering by project does not turn a project into an independent registry.
4. Identify the owning repository for a shared library, container image, or packages produced by a monorepo.
5. Create a package of the right type and **link a repository before publishing**.
6. Distinguish **Private** and **Internal**; understand that Internal lets workspace members read a package **without granting read access to the source repository**.
7. Apply repository Admin/Write/Read permissions properly across package creation, version publishing, consumption, and deletion.
8. Use Atlassian API tokens with `read:package:bitbucket` and `write:package:bitbucket` scopes as needed.
9. Understand the limit of Pipelines' `BITBUCKET_PACKAGES_USERNAME` / `BITBUCKET_PACKAGES_TOKEN`: by default they only access packages **linked to the same repository**.
10. Read illustrative URLs and commands for container, npm, Maven, PyPI, and NuGet without confusing workspace slugs with repository slugs.
11. Design versioning, release provenance, immutable container tags, and multi-repository distribution.
12. Plan quotas, storage/network billing, old package cleanup, and the impact of deleting repositories/workspaces.
13. Diagnose 401/403/404 errors, missing package links, cross-repository authentication issues, or publishing to the wrong registry.
14. Build a package governance matrix for a multi-team workspace.

**Prerequisites:** A Bitbucket Cloud workspace eligible for Packages on the **Standard or Premium** plan per current documentation. Practitioners need appropriate accounts/roles and a sandbox repository. Never create, publish, delete, or alter visibility on production packages merely to test this lesson.

## 2. The Big Picture: One Workspace, Many Repositories, Many Packages

```text
Bitbucket Cloud workspace: commerce-team
│
├── Package Registry Namespace: commerce-team
│   │
│   ├── npm: @commerce-team/shared-utils
│   │        └── linked repository: shared-utils
│   │              versions: 1.2.0, 1.3.0
│   │
│   ├── Container: payment-api
│   │        └── linked repository: payment-api
│   │              tags: 1.4.0, release-2026-12
│   │
│   ├── Container: storefront-web
│   │        └── linked repository: storefront-web
│   │              tags: 2.6.0
│   │
│   └── Maven: commerce-common
│            └── linked repository: shared-utils
│                  versions: 3.1.0
│
├── Repository: shared-utils
├── Repository: payment-api
└── Repository: storefront-web
```

The diagram shows a workspace sharing one registry namespace, yet **permissions and ownership for each package are determined by its linked repository**—not every workspace member automatically gets write access to every package.

### 2.1. Four Things That Sit "Together" but Are Not the Same

| Object | What It Contains | Who Administers It? | Output |
| --- | --- | --- | --- |
| **Workspace** | Repositories, projects, Packages namespace, user groups | Workspace admins | Organizational boundary |
| **Repository** | Git commits/branches, PRs, Pipelines YAML, and permissions | Repository admins | Source, CI definitions |
| **Package** | A repo-linked package/image name holding versions/tags | Inherits linked repo permissions | Package identity |
| **Package version / image digest** | Published content at a specific version | Publisher per policy | Installation/deployment input |

**Linking a repository does not mean a package is automatically built or published from Git.** You must create the package first, then run `npm publish`, `mvn deploy`, `docker push`, or the equivalent tool. Nor does the package automatically change when the repo receives new commits.

### 2.2. Mental Model to Remember

```text
Registry URL / workspace namespace   → locate the package address
Linked repository                    → control permissions and ownership
Package type + name                  → identify the package
Version / tag / digest               → identify the release
Pipeline / build metadata            → trace how the package was built
```

**Common pitfall:** Because a container image URL uses `crg.apkg.io/commerce-team/payment-api`, readers may assume `payment-api` is always the repository slug. In fact, the segment after the workspace slug is the **image/package name**, not proof of the linked repository. The actual repository is chosen **when creating the package**.

## 3. Workspace-Level Namespace: Identity and Addresses

Bitbucket Packages provides a **workspace-level namespace**. Each supported package format has its own endpoint.

| Format | Example Endpoint | Usage |
| --- | --- | --- |
| Container OCI/Docker | `crg.apkg.io/commerce-team/payment-api:1.4.0` | `docker push` / `docker pull` |
| npm | `https://npm.apkg.io/commerce-team/` | `npm publish` / `npm install` |
| Apache Maven | `https://maven.apkg.io/commerce-team` | `mvn deploy`, Gradle publish |
| PyPI | `https://pypi.apkg.io/commerce-team` | `twine upload`, `pip install`, `uv`, Poetry |
| NuGet | Registry endpoint per Bitbucket Cloud NuGet documentation | `dotnet nuget` / package restore |

These endpoints belong to their respective **package registries**, not Git clone URLs (`bitbucket.org/...`) or Bitbucket Cloud REST API repository endpoints. Always look up NuGet endpoints and client syntax in the latest registry-specific documentation rather than guessing URLs.

### 3.1. The Workspace Slug Is Part of the Address

For example, workspace `commerce-team` holds image `payment-api`:

```bash
docker pull crg.apkg.io/commerce-team/payment-api:1.4.0
```

Even if this package is linked to the Git repository `backend-payments` rather than a repository named `payment-api`, the image reference **can still be** `crg.apkg.io/commerce-team/payment-api:1.4.0`. Package name and linked repository are **two separate fields**.

### 3.2. Changing a Workspace ID Can Impact Clients

Atlassian notes that **changing a workspace ID changes the URLs** of repositories, snippets, packages, and related resources. This affects:

- Docker image references in manifests and deployment scripts.
- `package.json` / `.npmrc`, Maven/Gradle repositories, and pip/Poetry configs.
- GitOps manifests and Helm values.
- Build caches/lockfiles containing registry URLs.
- Monitoring systems, allowlists, and runbooks referencing the workspace slug.

Before changing a workspace ID, inventory all package consumers and plan URL updates. **Never rename a production namespace solely for aesthetics.**

## 4. Linked Repository: Where Access Permissions Are Inherited

When creating a package, an admin selects a **repository within the workspace** to link. Bitbucket uses that repository's permissions to govern package management actions.

```text
package: @commerce-team/shared-utils
linked_repository: commerce-team/shared-utils

Alice: Admin on shared-utils  → create/delete package
Bob:   Write on shared-utils  → publish/delete versions
Carol: Read on shared-utils   → install/read versions
Dave:  no repo permissions    → cannot read private package
```

This is the permission model **when the package is Private**. If the package is set to **Internal**, Dave can read the package **provided Dave is a workspace member**, without automatically seeing Git source in `shared-utils`.

### 4.1. Is a Linked Repository a Git Remote?

No. A "linked repository" in Packages is an **ownership/access-control** relationship, not a `git remote`, submodule, fork, or code copy.

- A package **does not** generate Git commits.
- A package **is not** a PR or Git release tag.
- A package does not auto-publish when a branch changes.
- One repository does not automatically gain read access to another repository's packages simply by sharing a workspace.

### 4.2. What Role Does a Bitbucket Project Play?

A workspace can contain Projects to group repositories by domain/team. Packages can be **viewed at the workspace, project, and repository levels**:

```text
Workspace Packages  → packages the viewer is allowed to see
Project Packages    → packages attached to repositories in the project
Repository Packages → packages linked to the current repository
```

The Project view is a **filtering/navigation lens**—do not mistake it for a separate registry or an ACL replacing linked repository permissions. A package belongs to the workspace namespace and links to one repo; viewing it from a Project does not make the Project a separate permission owner.

## 5. How to Choose the Right Linked Repository

When working across many repositories, the critical question is **who owns the package**.

### 5.1. Selection Rules

Choose the linked repository based on four criteria:

1. **Release source:** Which repo contains the relevant code, Dockerfile, package manifest, or build logic?
2. **Actual owner:** Which team is responsible for security fixes, publishing versions, rotating credentials, and supporting consumers?
3. **Release permissions:** Who holds Write/Admin, and should they be allowed to publish/delete the package?
4. **Lifecycle:** If the repository is renamed, archived, transferred, or deleted, will the package be impacted?

It is usually best to link a package to the **repo responsible for building and maintaining it**, not the first repo that downloads it.

### 5.2. Illustrative Decision Matrix

| Package | Appropriate Linked Repo | Reason |
| --- | --- | --- |
| npm `@commerce-team/shared-utils` | `shared-utils` | Source and owner of the library |
| OCI image `payment-api` | `payment-api` | Service's release CI |
| OCI image `storefront-web` | `storefront-web` | Frontend ownership |
| Maven `commerce-common` | `shared-utils` or dedicated JVM library repo | Owner of the actual JVM artifact |
| Python wheel `reporting-sdk` | `reporting-sdk` | SDK source and release pipeline |
| NuGet `Commerce.Contracts` | `contracts-dotnet` | Team managing .NET contracts |

If a monorepo produces multiple packages, **multiple packages can link to the same repository**. Each package still retains its own name, format, versions/tags, and policy. Document clearly which **subdirectory/build job** is responsible for publishing each package.

### 5.3. Avoid Linking to a Consumer by Mistake

A governance mistake:

```text
Package: shared-utils
Producer repository: shared-utils
Consumer repository: payment-api
Package mistakenly linked to: payment-api
```

Consequences can include:

- Write users on `payment-api` can publish/delete versions despite not owning the library.
- Reviewers/source owners of `shared-utils` lose direct repo-based control over the package.
- Deleting `payment-api` disrupts the shared package.
- Pipeline provenance and source ownership become hard to trace.

Always link to the **producer owner**, and configure **read** access for consumers as needed.

## 6. Permission Scopes: Admin, Write, Read

Atlassian specifies that Packages permissions inherit from the linked repository role.

| Role on Linked Repository | Packages Operations | Example Personnel |
| --- | --- | --- |
| **Admin** | Create packages linked to the repo, delete the entire package, and related admin actions | Repo administrator, package owner |
| **Write** | Publish/push versions; delete versions/tags per registry capability | Release engineer, service account |
| **Read** | Consume: install, pull, or download published packages | Consumer app developer |
| **No repo permission** | Cannot read **Private** packages | Teams outside the repo |
| **Workspace member without repo permission** | Can **read Internal** packages | Teams using shared libraries |

**This table does not replace token scopes.** An API token with `write:package:bitbucket` cannot turn a user lacking repo permissions into a package publisher. Both **sufficient account permissions and token scopes** are required.

### 6.1. Repository Permission Changes Affect Packages

Because package permissions are tied to the repository, whenever staff:

- receive Read/Write/Admin;
- switch teams and have Write revoked;
- leave the company and have their account disabled;
- are removed from the workspace;

package access must be **re-evaluated across linked repos and visibility settings**.

Check which scopes service account tokens hold and who still possesses credentials. Do not assume removing someone from a developer group immediately invalidates every token stored in CI if that token belongs to another account.

### 6.2. Internal Does Not Grant Write Access

Setting a package to Internal **does not** let the whole workspace publish. External-to-repo workspace members gain **read/download/install** access, while push/publish/delete and access changes still require appropriate permissions on the linked repository.

A user running `npm publish` on an Internal package with only read access will be rejected—this is intended behavior, not a registry bug.

## 7. Private and Internal: Two Sharing Strategies

### 7.1. Private — The Default

**Private is the default.** Consumers need permissions on the **linked repository** and valid client authentication.

Best suited for:

- Internal tools used by a single service team.
- Packages whose structure or metadata shouldn't be shared widely.
- Security-sensitive components or pre-release builds.
- Packages intended strictly for the source maintainers.

### 7.2. Internal — Opening Read Access Across the Workspace

When a repository admin selects **Internal**:

- Bitbucket Cloud workspace members can **view, pull, download, and install** the package.
- Those members **do not automatically gain access to view the linked repository**.
- Publish/delete/access-change permissions are not expanded by Internal.
- Internal packages may display without the Private lock icon.
- For users lacking source repo access, source repo paths/breadcrumbs/links may be **hidden** to avoid leaking additional repo info.

**Internal does not mean Public.** People outside the workspace cannot read the package by default, and clients still require proper authentication.

### 7.3. Choosing Between Private and Internal

| Question | Choose Private | Choose Internal |
| --- | --- | --- |
| Used only by repo owners? | Yes | Unnecessary |
| Multiple teams in workspace need to install a shared library? | Requires granting Read per repo | Usually more convenient |
| Want consumers to use binaries without seeing source? | Unsuitable if source Read must be granted | Well suited to Internal |
| Package contains data that shouldn't circulate in the workspace? | Yes | No |
| Want everyone to be able to publish? | No | Also no |
| Need to share outside the workspace? | Not supported via these two options | Internal does not cover external users |

### 7.4. Cross-Team npm Sharing Example

```text
Workspace: commerce-team

Producer repository: shared-utils
  Package: @commerce-team/shared-utils
  Visibility: Internal

Consumer repository: payment-api
  Developer Minh: workspace member; no source Read on shared-utils
  Outcome: Minh can consume package with a supported authenticated client.
  Minh cannot automatically browse private Git source of shared-utils.
```

One important nuance here is that **Pipeline authentication differs from user authentication**. If `payment-api`'s pipeline wants to install a package from `shared-utils`, its native Pipelines Packages token has repository restrictions; see Section 11.

## 8. Package Formats Supported by Bitbucket Cloud

Atlassian currently documents the container registry and language registries: **npm, Apache Maven, PyPI, NuGet**. All follow the workspace namespace model and link to a repository at creation time.

| Type | Artifact | Typical Tools | Things to Watch |
| --- | --- | --- | --- |
| **Container/OCI** | Container image layers, manifests | Docker/OCI clients | Tags differ from digests; registry hostname `crg.apkg.io` |
| **npm** | JS/TS package tarball | npm, Yarn | Scoped name `@scope/package`; SemVer |
| **Apache Maven** | JAR/POM or corresponding artifacts | Maven, Gradle | `groupId:artifactId:version` and metadata |
| **PyPI** | Python wheel/source distribution | twine, pip, uv, Poetry | Python project name/version, building wheels |
| **NuGet** | `.nupkg` | dotnet/NuGet | Package ID, version, and feed configuration |

Bitbucket supporting a format does not mean every version of every package manager is officially supported. For instance, npm docs cite npm bundled with Node.js v20+ and Yarn v2+; PyPI docs list twine, pip, uv, and Poetry. Always verify compatibility per registry and tool version during implementation.

### 8.1. Same Workspace, Different Syntax

Do not run `npm publish` to create a Maven JAR, nor `docker pull` to download a Python wheel. Each registry has its own:

- Package naming conventions.
- Upload/download protocol.
- Versioning/tag semantics.
- Authentication configuration.
- Deletion and version retention behavior.

Linked repository permissions are a common rule, but **URLs and CLIs must follow each format**.

## 9. Creating a Package and Selecting Its Linked Repository via UI

Creating the package object in Bitbucket **before publishing a version** is a mandatory step across registry documentation.

### 9.1. Sandbox Walkthrough

1. Confirm the workspace has Standard/Premium and Packages is accessible.
2. Identify the producer repository, e.g., `commerce-team/shared-utils`, and its owner.
3. Verify the account has **Admin** permissions on the target repo.
4. In Bitbucket Cloud, click **Create** in the navigation bar.
5. Select **Package**.
6. Choose the **Package type**, e.g., npm or Container.
7. Enter a valid package name, e.g., `@commerce-team/shared-utils` for npm.
8. Under **Repository**, select `shared-utils` as the responsible repo.
9. Choose **Private** or **Internal** per your approved audience matrix.
10. Double-check name, type, workspace, linked repo, and visibility.
11. Click **Create** to create the package.
12. Open the package page to verify link/visibility before publishing.

If an account is a repository admin but not a workspace admin, the list of repositories available for package creation may only include repositories that account administers, per Atlassian's documented UI behavior.

### 9.2. Why "Create First, Publish Later"?

```text
Create package metadata
  ├── choose type
  ├── choose name
  ├── link source repository
  └── set Private/Internal
                  │
                  ▼
Configure registry credentials
                  │
                  ▼
Build and publish version/tag
                  │
                  ▼
Verify package details/version
                  │
                  ▼
Consumer installs/pulls with authorized credentials
```

If a client immediately pushes an image/tag without matching package metadata, it may fail to find the target object or be denied. Do not diagnose every HTTP 404 as a DNS issue: check **whether the package has been created and linked to the right repo**.

### 9.3. Do Not Assume Linked Repos Can Be Swapped Arbitrarily

Do not assume a repository link can be freely switched after creation. If ownership changes, check current UI capabilities/policies or plan creating a new package, migrating versions/consumers, and updating permissions. Do not delete an existing package merely to "fix its link" while consumers still depend on it.

## 10. Viewing Package Lists from Workspace, Project, or Repository

Bitbucket Cloud displays Packages in multiple places:

| Location | What the List Reflects | Useful Tasks |
| --- | --- | --- |
| **Workspace → Packages** | Workspace-level package namespace filtered by viewer permissions | Inventory shared packages, versioning |
| **Project → Packages** | Packages belonging to repos in that project visible to the viewer | Product/domain review |
| **Repository → Packages** | Packages linked to the current repository | Verify ownership, release history |
| **Package details** | Versions/tags and package info | Check permissions, metadata, provenance |

### 10.1. Primary Navigation

1. Open the workspace and select **Packages** from the sidebar to see accessible packages.
2. Optionally open a project and select Packages to filter by repo group.
3. Open the producer repository and select Packages to view linked packages.
4. Click a package name to inspect its list of **versions** or **tags**.
5. For a specific version, check publish/provenance details if present.
6. For Internal packages, verify visibility does not unintentionally imply Git access.

Menu placements in the UI may evolve; rely on your account's current interface rather than outdated screenshots.

### 10.2. Why Might Others See a Different List Than You?

Common reasons:

- The viewer lacks Read access on the linked repo of a Private package.
- The viewer is not a workspace member and therefore cannot see Internal packages.
- The package belongs to a different project or repository.
- The account is viewing a different workspace.
- The package hasn't been created yet, has no published versions, or the UI hasn't refreshed.
- The package was deleted or its linked repo is no longer accessible.

Do not rush to change Private → Internal just to "make it appear in the UI" if that violates policy; first identify which permissions the intended reader actually needs.

## 11. Authentication: Accounts, Token Scopes, and Native Pipelines

### 11.1. Scoped Atlassian API Tokens

Per *Set up and use packages*, CLI authentication uses an **Atlassian API token with scopes** created on the API tokens management page:

- `read:package:bitbucket`: read/download/install packages.
- `write:package:bitbucket`: required when publishing/pushing packages (alongside linked repo permissions).

The API token must belong to an account that has **actual** permissions on the package based on Private/Internal visibility and repository role.

```text
Can consume package =
  account has visibility/repository access
  AND token has required read package scope
  AND client uses correct registry credentials
```

Similarly, publishing requires adequate Write/Admin repository permissions plus the write scope.

### 11.2. Native Pipelines Variables

When running Bitbucket Pipelines, each step has access to:

```text
BITBUCKET_PACKAGES_USERNAME
BITBUCKET_PACKAGES_TOKEN
```

These variables provide native authentication with Bitbucket Packages. **Critical limitation:** they are scoped to the **same repository running the pipeline**, granting access only to packages **linked to that repository**.

**Do not mistakenly believe** that a native token can read every Internal package in the workspace. "Internal lets workspace members read" is a user-identity policy; a pipeline's native token in another repo retains its **own repository scope**.

### 11.3. Cross-Repository Matrix

| Scenario | Is Native Pipelines Token Suitable? | How to Design |
| --- | --- | --- |
| `shared-utils` pipeline publishes a package linked to `shared-utils` | **Yes** | Native variables + publish permissions |
| `payment-api` pipeline publishes an image linked to `payment-api` | **Yes** | Native variables |
| `payment-api` pipeline reads a private package linked to `shared-utils` | **No by default** | API token of an account with Read on source repo + read package scope |
| `payment-api` pipeline reads an internal package linked to `shared-utils` | **No by default** | API token of a workspace member with Internal read access + read scope |
| Developer installs internal package on a laptop | Pipeline native token irrelevant | Personal Atlassian API token with proper scope |
| Consumer in a different workspace | Registry name alone grants no access | Establish supported identity/permissions; do not assume cross-workspace access |

### 11.4. Guide for a Cross-Repo Consuming Service Account

For `payment-api` installing an Internal library from `shared-utils`:

1. Identify a service account that **is a workspace member** and authorized to consume the package.
2. Create an Atlassian API token with **read-only scope** `read:package:bitbucket`.
3. Store email/token in repository secured variables or a policy-approved secret manager.
4. Configure the npm/pip/Maven client with the endpoint of the workspace hosting the package.
5. Verify it can only `install` or `pull`, not `publish`/`delete`.
6. Rotate and revoke tokens per lifecycle and staffing changes.
7. Never store tokens in Git, YAML, artifacts, caches, or logs.

A scoped token **should not** belong to a workspace/repo admin with broad powers merely for convenience. Follow least privilege.

## 12. Container Image Example: Workspace URL vs. Linked Repository

Assumptions:

```text
Workspace slug: commerce-team
Package type: Container
Package name: payment-api
Linked repo: commerce-team/payment-api
Visibility: Private
Image version: 1.4.0
Registry: crg.apkg.io
```

### 12.1. Create Metadata First

A repository admin creates Container package `payment-api` in the UI and links it to `payment-api`. Having a `Dockerfile` in the repo **does not automatically create** the package on the registry.

### 12.2. Push Image with Docker

Sample workflow **after the package exists and permissions are granted**:

```bash
# Execute in an authorized environment;
# variables must hold real values, never pasted into chat/logs.
printf '%s' "$BITBUCKET_PACKAGES_TOKEN" |
  docker login crg.apkg.io \
    --username "$BITBUCKET_PACKAGES_USERNAME" \
    --password-stdin

docker build -t crg.apkg.io/commerce-team/payment-api:1.4.0 .
docker push crg.apkg.io/commerce-team/payment-api:1.4.0

docker logout crg.apkg.io
```

**Requirements:** Docker CLI and daemon available, image builds cleanly, account/identity has Write on the linked repo, and token carries matching permissions. These commands demonstrate registry syntax; **do not run a production push without authorization**.

### 12.3. Pull from a Consumer

```bash
docker pull crg.apkg.io/commerce-team/payment-api:1.4.0
```

`docker pull` also requires authentication and read permissions when the package is Private/Internal; do not assume tags are public on the Internet.

### 12.4. Distinguishing Tag and Digest

```text
crg.apkg.io/commerce-team/payment-api:1.4.0
                           └──────────┘ version tag

crg.apkg.io/commerce-team/payment-api@sha256:<manifest-digest>
                           └─────────────────────────────┘ exact content
```

Tags can change unless protected; digests identify exact image content. For releases and rollbacks, record the tested digest and deploy **that exact digest**.

Never use `latest` as proof an image matches the newest commit. `latest` is just an ordinary tag that can be overwritten.

## 13. Immutable Container Tags: Protecting Releases

According to **Set up and use immutable tags in the container registry**, container image tags in Bitbucket Packages are **mutable by default**. Workspace admins can choose:

- Protect no tags.
- Protect all tags.
- Protect only tags matching custom rules.

When a tag is protected:

1. The first push of the tag can succeed.
2. Subsequent attempts to overwrite the tag with another image are rejected.
3. Tag deletion is strictly controlled, restricted to workspace admins per Atlassian's mechanism.

### 13.1. When Should You Enable Them?

- Released `v1.4.0`, `v2.0.0` tags.
- Tags used to identify production releases.
- Release streams requiring auditability/reproducibility.
- Centrally managed shared base images.

**Rules are workspace-scoped** and affect multiple container packages even though each image links to its own repo. Workspace admins must assess impact before editing rules.

### 13.2. Immutable Tags Do Not Apply to All Formats

The immutable container tags feature **applies only to the container registry**; it does not protect npm/Maven/PyPI/NuGet under the same setting. Language formats need their own versioning policies, publish/delete permissions, and lockfiles.

### 13.3. Tag Protection Does Not Replace Scanning

Even with immutable tags, you still need:

- Vulnerability/dependency/license scanning.
- Appropriate PR approvals and CI status checks.
- Image signing/attestation if adopted by the organization.
- Artifact digests and build provenance.
- Control over who holds publish or package deletion permissions.

An immutable tag only provides one layer of **overwrite protection after publishing**; it does not prove an image is vulnerability-free.

## 14. npm Example: Library Repository Package

Assumptions:

```text
Workspace: commerce-team
Package type: npm
Package name: @commerce-team/shared-utils
Linked repo: shared-utils
Visibility: Internal
Version: 1.3.0
Registry URL: https://npm.apkg.io/commerce-team/
```

### 14.1. `package.json` Manifest

In the producer repository, the package manifest might look like:

```json
{
  "name": "@commerce-team/shared-utils",
  "version": "1.3.0",
  "main": "dist/index.js",
  "files": ["dist"],
  "publishConfig": {
    "registry": "https://npm.apkg.io/commerce-team/"
  }
}
```

Package name, scope, and registry URL must match the created package configuration. `dist/` must actually contain the files to publish; verify package contents with `npm pack --dry-run` beforehand.

### 14.2. Configuring the npm Registry in a Client

Per Atlassian documentation, `.npmrc` can contain configuration of the form:

```ini
@commerce-team:registry=https://npm.apkg.io/commerce-team/
//npm.apkg.io/commerce-team/:username=<atlassian-email>
//npm.apkg.io/commerce-team/:_password=<base64-encoded-api-token>
```

This is **illustrative syntax**, not a file with credentials allowed to be committed. Base64 **is not secure encryption**; anyone reading the string can decode the token. Generate credentialed configs in temporary files, secret variables, or approved package-manager mechanisms. Never put real tokens in `package.json`, tracked `.npmrc`, or PR logs.

### 14.3. Consumer Install

In `payment-api`, the consumer may depend on:

```json
{
  "dependencies": {
    "@commerce-team/shared-utils": "1.3.0"
  }
}
```

Once the client has appropriate credentials and scopes:

```bash
npm install @commerce-team/shared-utils@1.3.0
```

Use a lockfile to pin the version. Being in the same workspace as `shared-utils` **does not automatically allow** `payment-api`'s native Pipelines token to read packages linked to `shared-utils`; see Section 11.

## 15. Bitbucket Pipelines Example: Publishing npm from the Owning Repo

This example is solely for **producer repo `shared-utils`** with the package already created and linked to that repo. To prevent auto-publishing on every push, it uses a controlled **custom pipeline**.

```yaml
image: node:24

pipelines:
  custom:
    publish-shared-utils:
      - step:
          name: Publish owner-repository npm package
          script:
            - npm ci
            - npm test
            - npm run build
            - npm pack --dry-run
            - |
                set -eu
                registry="https://npm.apkg.io/commerce-team/"
                test -n "${BITBUCKET_PACKAGES_USERNAME:-}"
                test -n "${BITBUCKET_PACKAGES_TOKEN:-}"
                cfg="$(mktemp)"
                chmod 600 "$cfg"
                trap 'rm -f "$cfg"' EXIT
                encoded="$(printf '%s' "$BITBUCKET_PACKAGES_TOKEN" | base64 | tr -d '\n')"
                printf '%s\n' \
                  "@commerce-team:registry=$registry" \
                  "//npm.apkg.io/commerce-team/:username=$BITBUCKET_PACKAGES_USERNAME" \
                  "//npm.apkg.io/commerce-team/:_password=$encoded" \
                  > "$cfg"
                npm publish --userconfig "$cfg" --registry "$registry"
```

### 15.1. Why Are Native Variables Used Here?

The pipeline runs directly inside `shared-utils`, and the package is also **linked to `shared-utils`**, so `BITBUCKET_PACKAGES_USERNAME` and `BITBUCKET_PACKAGES_TOKEN` match the scope documented by Atlassian.

### 15.2. Additional Checks Needed in a Real Project

- Actual publish permission on the service identity, not just variable presence.
- That the package version has **not already been published** per registry rules.
- Only approved branches/tags can release.
- Mandatory CI/test/security checks passed.
- `npm pack --dry-run` includes no secrets or test fixtures.
- No debug command prints the token or base64 string.
- Artifact provenance and release notes are recorded.
- Untrusted PRs cannot trigger privileged custom publish pipelines.

If your organization requires signing/attestations, add controlled steps; do not treat this example as a complete release policy.

### 15.3. Do Not Misuse `BITBUCKET_PACKAGES_TOKEN`

Native tokens are a good choice for publishing from the **package-owning repo**. If that same pipeline tries to publish to a package linked to a **different** repo, the repo scope limit will block it. Do not work around this by loosening workspace visibility or using a broad admin token without review; instead run the release pipeline in the owning repo or use a properly scoped service identity.

## 16. Maven, Gradle, PyPI, and NuGet Under the Same Model

### 16.1. Maven

A Maven package can be linked to repository `commerce-common`. Workspace registry URL:

```xml
<distributionManagement>
  <repository>
    <id>bitbucket-packages</id>
    <name>Bitbucket Packages</name>
    <url>https://maven.apkg.io/commerce-team</url>
  </repository>
</distributionManagement>
```

Once credentials are securely configured via Maven `settings.xml` or Pipelines variables per docs:

```bash
mvn -B deploy
```

Never commit passwords in `pom.xml` or `settings.xml` inside the repo. Package versions depend on `groupId`, `artifactId`, and `version`; Maven artifact names do not use npm scope syntax.

### 16.2. Gradle

Gradle's publishing plugin can target the Maven registry:

```kotlin
publishing {
    repositories {
        maven {
            name = "BitbucketPackages"
            url = uri("https://maven.apkg.io/commerce-team")
            credentials {
                username = providers.gradleProperty("atlassianEmail").orNull
                password = providers.gradleProperty("atlassianApiToken").orNull
            }
        }
    }
}
```

Properties must live in Gradle user home or an approved environment/secret mechanism—**never commit token values**. The `gradle publish` task only succeeds when publishing configuration and registry permissions are valid.

### 16.3. PyPI

For Python wheels and source distributions:

```text
Registry: https://pypi.apkg.io/commerce-team
Tools: twine, pip, uv, Poetry
```

Create the PyPI package in the UI and choose its linked repo and visibility first. After building wheels, use twine/Poetry per Bitbucket docs to upload. Consumers must supply valid auth to pip/uv. Be careful not to confuse `--index-url` for installation with the repository endpoint for upload; each tool configures these differently.

### 16.4. NuGet

NuGet packages also appear in workspace/project/repository Packages views per permissions. You need to:

- Create the NuGet package in Bitbucket and select the repository link.
- Identify the exact feed URL from **Working with the NuGet registry**.
- Use a scoped Atlassian API token or native Pipelines flow as supported.
- Configure dotnet/NuGet feeds and permissions securely.
- Pin package IDs/versions and verify restore/publish.

Do not guess the NuGet endpoint by changing `npm.apkg.io` to an unverified hostname; check official sources and current tool versions.

## 17. Multi-Package Governance: Naming, Ownership, and Documentation

A large workspace needs consistent naming conventions so packages do not become "orphaned."

### 17.1. Suggested Inventory Matrix

| Field | Example | Meaning |
| --- | --- | --- |
| Workspace | `commerce-team` | Namespace / billing unit |
| Type | `npm` | Registry format |
| Package name | `@commerce-team/shared-utils` | Name clients install |
| Linked repo | `shared-utils` | Owner and ACL |
| Project | `platform` | Organizational / navigation group |
| Visibility | `Internal` | Audience |
| Maintainer | Platform Libraries team | Release responsibility |
| Publisher identity | CI service user | Who uploads versions |
| Latest approved version | `1.3.0` | Approved version for consumption |
| Retention policy | Stable/LTS versions retained | Cost and rollback |
| Consumers | `payment-api`, `storefront-web` | Impact assessment |
| Release evidence | Pipeline run + source SHA | Audit |
| Support/rollback | Runbook link | Incident handling |

This table is a **governance convention**, not a claim that the Bitbucket UI provides every field listed above. Maintain it in internal documentation or a dedicated inventory if needed.

### 17.2. Naming Recommendations

- Container: name after service/component; avoid `temp` or overly generic names.
- npm: use scoped names such as `@commerce-team/shared-utils`.
- Maven: `groupId` reflects organization/domain; `artifactId` is meaningful.
- PyPI/NuGet: follow each package manager's naming conventions.
- Avoid renaming packages once multiple consumers depend on them.
- Never use `latest` as the sole release determinant.
- Never let a consumer repo claim publish rights over a producer repo's package.

### 17.3. One Monorepo with Multiple Packages

If `platform-libraries` hosts multiple packages, you can link:

```text
platform-libraries (Git monorepo)
├── packages/telemetry      → npm @commerce-team/telemetry
├── packages/http-client    → npm @commerce-team/http-client
└── java/common-logging     → Maven commerce-common-logging
```

All can link to one repository, but they still need per-package ownership, versioning, CI publish conditions, and compatibility rules. Repository Write grants broader access across all linked packages than may be desired—weigh this before combining everything into a single repo.

## 18. Producer–Consumer Workflow: One Library Shared Across Repositories

### 18.1. Practical Example

```text
Workspace: commerce-team

Producer: shared-utils repository
  │
  ├── PR review
  ├── CI lint/test/build
  └── Publish npm @commerce-team/shared-utils@1.3.0
          │
          ▼
Package in workspace namespace
  Visibility: Internal
  Linked repo: shared-utils
          │
          ├── Consumer A: payment-api
          └── Consumer B: storefront-web
```

### 18.2. Producer Responsibilities

- Design APIs with appropriate backward compatibility.
- Bump versions per SemVer conventions if adopted.
- Maintain changelogs and migration instructions.
- Publish from a trusted pipeline and record commit/source SHA.
- Inspect package contents, dependencies, and security.
- Manage deprecation, support windows, and lifecycles.

### 18.3. Consumer Responsibilities

- Use explicit versions and lockfiles.
- Review breaking changes before upgrading.
- Configure authenticated registries.
- Never store plaintext tokens in Git.
- Run CI after bumping dependencies.
- Propose upgrades and rollbacks under change control.

### 18.4. Internal and Cross-Repo Read Access

`Internal` works well when many developers across the workspace need to install a package without reading its source repo. However, CI in a consumer repo typically still requires a **service identity/token** permitted to read Internal, because native Pipelines tokens are scoped to the repository running the build.

**Separate two questions:**

1. *Does the human account have permission to consume the package?* — governed by Private/Internal and the linked repo.
2. *Does the credential used by the pipeline have scope for that package?* — governed by native repo scope or an authorized API token.

## 19. Versioning and Release Governance

### 19.1. npm/Maven/PyPI/NuGet Follow Ecosystem Versioning

For a library package:

```text
1.2.0 → 1.3.0 → 2.0.0
```

Standard SemVer denotes:

- Major: breaking API changes.
- Minor: backward-compatible additions.
- Patch: backward-compatible bug fixes.

This is a governed release convention, not automatic proof of compatibility. Some package managers have differing versioning rules; follow each ecosystem's contract.

### 19.2. Container Tags Can Be Mutable

For OCI images:

```text
payment-api:1.4.0
payment-api:release-2026-12
payment-api:latest
```

A tag is merely a label that can be updated unless protected. When deploying, store the **digest**. To ensure a release tag cannot change, configure workspace-level immutable tag protection (container registry only).

### 19.3. "Published" Differs from "Deployed"

| Status | Meaning |
| --- | --- |
| Git commit exists | Code is under version control |
| CI pipeline passed | Checks executed successfully |
| Package version published | Package has been uploaded to the registry |
| Staging deployment passed | A staging deploy/verification step completed |
| Production deployed | Production runtime changed via the release flow |
| Release approved | Authorized person/policy accepted the release |

Never equate **publishing a package with deploying to production**. A container image may be published awaiting release; an Internal npm package may be shared before any service deploys with it.

### 19.4. Release Evidence Sources

Record at minimum:

```text
Workspace: commerce-team
Package: payment-api
Linked repo: payment-api
Version/tag: 1.4.0
Digest: sha256:...
Source commit: abc123
Pipeline run: #271
Build checks: passed
Publisher: approved CI identity
Release approval: recorded
```

With native Bitbucket Pipelines authentication, Bitbucket can display **which pipeline published the package version**, aiding source traceability. This is an audit convenience, not a substitute for artifact signatures/attestations or verification.

## 20. Package Deletion and Access Impact

### 20.1. Deleting a Version vs. Deleting a Package

Per npm documentation:

- **Write** on the linked repo can delete individual **package versions**.
- **Admin** on the linked repo can delete the **entire package** and all its versions.
- Deleting a version prevents consumers from installing that version.
- Deleting a package can break multiple builds and rollbacks relying on it.

For container images, equivalent roles manage image tags or the image package. Verify registry-specific deletion behavior before deleting.

### 20.2. Deleting the Linked Repository

Current Atlassian documentation describes:

- When a **repository is deleted**, packages linked to that repository **become inaccessible**.
- Package data may be retained on Atlassian systems for **up to 30 days**.
- **Storage charges may still apply** during this period.
- Associated image names may **not be reusable** during those 30 days.
- To avoid lingering storage charges after repo deletion, delete linked packages **before deleting the repository** using approved workflows and permissions.

This is why you must never link an important shared library to a temporary repository.

### 20.3. Deleting the Workspace

Atlassian describes that when a **workspace is deleted**:

- All packages in the workspace become inaccessible.
- They may be retained for up to 30 days in the system.
- **No storage charges apply** during this period under current policy.

**Do not interpret "retained up to 30 days" as a promise of one-click restoration or continued downloads.** Back up/migrate intentionally before deleting a workspace or repository.

### 20.4. Pre-Repository-Deletion Checklist

1. List packages linked to the repo under Repository → Packages.
2. Inventory consumers and dependent releases.
3. Identify versions/digests needed for rollback.
4. Decide whether to migrate/republish packages under another owner.
5. Update package clients, Pipelines variables, and registry references.
6. Delete unneeded packages/versions per permissions and policy.
7. Check storage/network billing and potential image name holds.
8. Only then proceed with reviewed repository deletion.

## 21. Storage, Network Transfer, and Billing

Bitbucket Packages appears in billing docs under two usage meters:

| Meter | What It Measures | Example |
| --- | --- | --- |
| **Packages Storage** | Stored volume of images/packages and their versions | Multiple container layers/versions |
| **Packages Network** | Data transfer/egress volume when packages are pulled from the registry | CI installs, Docker pulls across many runners |

**Standard/Premium** plans include set thresholds; overage charges may apply above limits. Pricing and quotas change over time, so review **Plans and pricing** or workspace billing before deciding retention policies.

### 21.1. Why Does Package Versioning Affect the Bill?

If every commit creates a new image tag without a retention policy, versions/images accumulate. If every CI run pulls a large image onto uncached runners, network egress climbs as well.

Illustrative math:

```text
20 retained versions × 250 MB ≈ 5 GB logical package data
100 pulls/month × 250 MB ≈ 25 GB data transfer
```

These numbers are **not actual billing**; registries can deduplicate layers and metering rules depend on the provider. Rely on official meters instead of rough estimates.

### 21.2. How to Check Usage

Per billing docs, administrators can view Packages Storage and Packages Network in Atlassian Administration (Usage → Meters) or workspace plans/billing views depending on permissions. Regularly:

- Monitor storage growth by repo/package.
- Classify stable/LTS versions to retain.
- Inspect unreferenced image layers and undeployed tags.
- Check consumer pull frequency.
- Avoid deleting artifacts needed by production or rollbacks.
- Track quota/plan changes and billing cycles.

### 21.3. Do Not Confuse Packages with Pipelines Artifacts

Pipelines artifacts exist with short lifecycles to pass outputs between steps; the Packages registry is built to store, manage, and distribute **package versions**. Placing long-term releases in Packages is far more appropriate than relying on temporary Pipelines artifacts, though retention, permissions, costs, and recovery must still be managed.

## 22. Security, Supply Chain, and Compliance

### 22.1. Minimize Permissions

- Repo admins control package creation/deletion.
- Publishers hold Write only when genuinely required.
- Consumers hold Read or Internal read access as appropriate.
- CI tokens carry minimal read/write scopes with expiration/rotation.
- Never use a departing admin's personal token as a production credential.
- Never switch Private → Internal instead of properly reviewing reader requests.

### 22.2. Control Build Sources

A trustworthy package requires:

- Clear source commit.
- Appropriate PR review/merge checks.
- CI tests, security/license scanning.
- Verified version and package contents.
- Pipeline provenance, build logs, and publisher identity.
- Digests/signatures/attestations where required by policy.
- No embedded secrets or sensitive files in artifacts.

**A successfully published package is not automatically "safe."** The registry stores content and enforces access; your release pipeline ensures quality.

### 22.3. Package Confusion and Dependency Substitution Risks

A client configured with mixed public/private registries can pull a dependency from the wrong source if names, scopes, or precedence are poorly designed. Recommendations:

- Use scoped npm names.
- Configure exact workspace registry URLs.
- Pin lockfiles and integrity checks.
- Never `npm install` an identically named public package when an Internal package was intended.
- Do not trust external packages just because the version number matches.
- Verify download sources in CI logs without exposing tokens.

### 22.4. Internal Is Not an Unrestricted License

Internal packages are readable across the workspace, yet consumption remains bound by licensing, data classification, export controls (if applicable), security policies, and support lifecycles. Never use Internal to share credentials or customer data; **binaries/packages can still be downloaded and inspected**.

## 23. Troubleshooting: Diagnosing by Namespace, Repo Link, and Permissions

| Symptom | Possible Cause | What to Check | Resolution |
| --- | --- | --- | --- |
| **Packages** missing | Plan/feature ineligible or missing access | Standard/Premium, workspace settings | Verify entitlement |
| Package missing from repo view | Linked to wrong repo or not created yet | Package details, selected repo | Create/link properly per permissions |
| `docker push` returns 404/denied | Package metadata not created; wrong image name/workspace | UI package, registry URL | Create package first, use exact reference |
| npm publish 403 | User lacks Write or token lacks scope | Repo ACL, `write:package:bitbucket` | Grant right permissions/scope |
| npm install 401 | Missing/expired token or bad config | `.npmrc`, expiry, registry URL | Fix credentials securely |
| Internal dev install works, cross-repo CI fails | Consumer repo's native token is same-repo scoped | Linked repo, auth path | Use an authorized read API token |
| Package invisible to teammate | Private visibility and missing linked repo Read | Role, visibility | Grant Read or evaluate Internal |
| Teammate reads package but cannot see source repo | Internal package allows reading without source access | Workspace membership, link | Often working as designed |
| Internal developer cannot push | Internal only expands Read, not Write | Linked repo role | Do not over-grant permissions |
| `npm publish` version conflict | Version already exists or registry rule | Package version list | Bump version per release policy |
| Docker tag points to unexpected image | Tag mutable/overwritten | Digest and tag history | Record digests, enable immutable rules |
| Immutable tag push blocked | Tag already exists and is protected | Workspace Container settings | Use a new tag; do not disable rule |
| Maven/Gradle 401 | Credentials/registry ID or URL mismatch | `settings.xml`, distributionManagement | Fix config; never commit tokens |
| PyPI uploads to wrong endpoint | Confusing index URL with upload URL | twine/pip settings | Use tool-specific configuration |
| NuGet feed fails to resolve | URL/tool compatibility or token | Official NuGet registry doc | Configure valid feed |
| npm package name conflict | Namespace/name already in use | Workspace package list | Choose a distinct package name deliberately |
| Package suddenly unpullable | Linked repo or workspace deleted | Activity and ownership | Execute migration/restore plan |
| Container image name cannot be reused | Repo deleted; 30-day hold effect | Repo deletion history | Wait or rename under controlled plan |
| Storage billing continues after repo deletion | Linked packages retained during 30-day window | Packages/billing docs | Delete packages prior to deleting repo |
| Consumer still runs outdated version | Stale lockfile/version pin | Dependency manifests | Upgrade version after testing |
| Pipeline native publish unauthorized | Package linked to another repo | Producer repo vs. linked repo | Move publish to owning repo or use authorized identity |
| Packages list not updating immediately | Registry/UI indexing delay | CLI output, UI refresh | Recheck shortly and inspect logs |

### 23.1. Quick Debugging Sequence

1. Verify the **exact workspace slug** in the registry URL.
2. Verify **package type/name** and that package metadata exists.
3. Check the **linked repository** in package details.
4. Check **Private/Internal** visibility.
5. Check whether the account holds Read/Write/Admin.
6. Check API token scopes, expiry, identity, or native Pipelines scope.
7. Confirm the version/tag was actually published.
8. Check CLI endpoint, configuration, and tool version.
9. Cross-check package details and pipeline provenance.
10. If repo deletion is upcoming, review lifecycle/retention/billing before acting.

Never fix errors by converting everything to Internal or issuing broad workspace admin tokens. Pinpoint **which link in the chain workspace → package → repo link → actor/token → version** failed.

## 24. Practice Exercises and Scenarios

### Exercise A — Map Package Ownership

Given workspace `commerce-team`:

```text
Repositories:
  shared-utils
  payment-api
  storefront-web
  reporting-sdk

Packages:
  npm shared-utils
  OCI payment-api
  OCI storefront-web
  PyPI reporting-sdk
```

Fill in the table:

| Package | Linked repo | Visibility | Publisher | Consumers |
| --- | --- | --- | --- | --- |
| npm shared-utils | ? | ? | ? | ? |
| OCI payment-api | ? | ? | ? | ? |
| OCI storefront-web | ? | ? | ? | ? |
| PyPI reporting-sdk | ? | ? | ? | ? |

**Hint:** Shared libraries can use Internal; service-specific packages are usually Private; the linked repo should be the source/release pipeline owner.

### Exercise B — Permission Analysis

Alice is Admin on `shared-utils`; Bob is Write; Carol is Read; Dave is a workspace member with no repo permissions. The npm package is set to **Private**.

1. Who can create the package?
2. Who can publish/delete versions?
3. Who can consume it?
4. Can Dave install it?
5. If an admin switches it to Internal, how does Dave's access change?
6. Can Dave view the private Git source of `shared-utils` or publish versions?

**Guided answers:** Admin creates/deletes the package; Write publishes/deletes versions; Read consumes; Internal grants package read access to workspace members without granting source repo permissions.

### Exercise C — Native Pipelines Token Across Repos

Producer `shared-utils` publishes Internal `@commerce-team/shared-utils`. Consumer `payment-api` has a `bitbucket-pipelines.yml` running `npm ci` that gets 403/401 using `BITBUCKET_PACKAGES_TOKEN`.

Explain:

- Which repo is the package linked to?
- Which repo is the pipeline running in?
- Why doesn't Internal read permission let another repo's native pipeline token read it?
- What service identity/API token scope and permissions are needed?
- Where should the token be stored, and what must be kept out of logs?

### Exercise D — Reading a Container Reference

Given the image:

```text
crg.apkg.io/commerce-team/payment-api:1.4.0
```

Identify:

1. Registry hostname.
2. Workspace slug.
3. Package/image name.
4. Version tag.
5. Why this string does not prove the linked repository is named `payment-api`.
6. For production releases, should you record the tag or the digest? Why?

### Exercise E — Cleaning Up Packages Before Deleting a Repo

A `legacy-service` repository is linked to a 40 GB container image with three consumers not yet migrated to a new package. The repository is scheduled for deletion.

Create a plan to:

- Inventory packages, versions/digests, and consumers.
- Select a new repository owner/package.
- Migrate clients and pipelines to the new address with verification.
- Retain artifacts needed for rollback.
- Evaluate storage billing during the up-to-30-day post-deletion retention window.
- Delete the source repo only after dependencies are handled.

### Exercise F — Versioning Design

Library `shared-utils` has versions `1.2.0`, `1.3.0`, and `2.0.0`. Application `payment-api` depends on `1.2.0`.

1. Should consumers be forced to upgrade to `2.0.0` immediately?
2. What does SemVer policy signify when the major version increments?
3. Why are lockfiles and compatibility tests important?
4. If `1.2.0` is deleted, what are the risks to old builds and rollbacks?
5. Which owners must be consulted before deleting?

## 25. Self-Assessment Questions

1. Is Bitbucket Packages a workspace-level or repository-level registry?
2. What is the main purpose of linking a package to a repository?
3. Does a package URL always contain the repository slug?
4. How do Workspace, Project, and Repository Packages views differ?
5. Does the Project view create an independent registry or permission scope?
6. Does a new package appear automatically just because a Git repo has a Dockerfile?
7. Why must package metadata be created before publishing?
8. Who has permission to create a package on a linked repo?
9. Who can publish or delete versions?
10. Who can consume a Private package?
11. Whose read access does Internal change?
12. Does Internal mean public on the Internet?
13. Can an Internal reader automatically read the source repository?
14. Which API token scope is needed to read Packages?
15. Which token scope and repository permission does a publisher need?
16. Is the native Pipelines Packages token scoped to the workspace or the current repository?
17. How can a consumer repo's pipeline install an Internal package from a producer repo?
18. Which package type uses `crg.apkg.io`?
19. How does the npm registry URL include the workspace slug?
20. Do Maven and PyPI share the same publish command?
21. How does a container tag differ from a digest?
22. At what scope are immutable tag rules managed?
23. Do immutable container tag rules apply to npm?
24. Why shouldn't a successful package publish be treated as a production deployment?
25. What traceability link can native Pipelines publishing provide?
26. How does deleting a single package version differ from deleting the entire package?
27. When a linked repository is deleted, are its packages still accessible?
28. Can the up-to-30-day retention period after repo deletion incur storage charges?
29. When a workspace is deleted, how does the storage billing policy differ?
30. What are the two main Packages usage meters?
31. Why does changing a workspace ID require updating clients and pipeline configs?
32. When an Internal package installs on a laptop but fails in CI, what should you check?
33. Why should base64-encoded tokens never be committed to Git?
34. Can one monorepo own multiple packages of different types?
35. When choosing a linked repo for a shared package, which lifecycle factor matters most?

**Passing criteria:** Learners can map workspace namespace → package → linked repo → permissions; choose Private vs. Internal accurately; create a sandbox package and verify ownership; explain that native Pipelines tokens are scoped to the same repo; pick proper publish/consume paths; and design retention, permissions, and versioning without exposing secrets.

## 26. Checklist for Real-Workspace Adoption

### Organization and Ownership

- [ ] Workspace is on Standard/Premium and eligible for Packages.
- [ ] Package type/name/namespace are clearly defined.
- [ ] Each package is linked to the **appropriate producer repository**.
- [ ] Repository owner and package release owner are recorded.
- [ ] Project view is used solely for navigation/inventory, not mistaken for a separate ACL.
- [ ] Consumers and the versions/digests they use are inventoried.
- [ ] No temporary repo is chosen to own a critical shared package.

### Permissions and Security

- [ ] Private is the default unless Internal is clearly justified.
- [ ] Internal grants read access only to workspace members without exposing Git source.
- [ ] Admin/Write/Read are granted on a least-privilege basis.
- [ ] API token read/write scopes are minimal.
- [ ] Cross-repo CI uses properly scoped service account tokens rather than misusing native repo tokens.
- [ ] No credentials are committed in `.npmrc`, Docker configs, Maven settings, or logs.
- [ ] Publisher service accounts have owners, expirations, and rotation.
- [ ] Pipeline YAML/scripts and release workflows are reviewed through branch permissions.

### Build, Release, and Distribution

- [ ] Package metadata is created prior to publishing.
- [ ] Registry host/workspace slug and client configuration are accurate.
- [ ] SemVer/tag/digest versioning follows a stable convention.
- [ ] CI checks and package contents are verified before publishing.
- [ ] Source commit/pipeline provenance is recorded.
- [ ] Immutable tags are considered for container releases.
- [ ] Consumers use lockfiles/digests rather than unguarded floating tags.
- [ ] Publishing is never mistaken for production deployment.

### Lifecycle and Cost

- [ ] Retention policies exist for old versions/tags.
- [ ] Impact analysis precedes version/package deletion.
- [ ] Linked packages are inventoried before repo deletion.
- [ ] Aware that repo deletion makes packages inaccessible and has an up-to-30-day retention period that may incur fees.
- [ ] Aware that workspace deletion also makes packages inaccessible, with a different billing policy.
- [ ] Packages Storage and Packages Network are monitored.
- [ ] Plans exist if workspace slugs and registry URLs ever need to change.
- [ ] Runbooks exist for revoked publisher tokens or compromised packages.

## 27. Official References

All Atlassian links below apply to **Bitbucket Cloud**; do not use Bitbucket Data Center guides to infer registry/permission behavior:

- [Set up and use packages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/)
- [Working with the container registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/)
- [Set up and use immutable tags in the container registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/)
- [Working with the npm registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/)
- [Working with the Apache Maven registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/)
- [Working with the PyPI registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/)
- [Working with the NuGet registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/)
- [Manage your plan and billing — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/)
- [Change a workspace ID — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/change-a-workspace-id/)
- [Get started with Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Set up and monitor deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [SemVer — Semantic Versioning specification](https://semver.org/)
- [Docker image digests — Docker documentation](https://docs.docker.com/dhi/core-concepts/digests/)

**Key takeaway:** In Bitbucket Cloud, Packages are organized under a **workspace namespace**, yet **each package must be linked to a repository** to inherit ownership and permissions. **Private** lets only users with repo permissions consume; **Internal** opens reads to workspace members without exposing Git source. When using Pipelines, remember native Packages tokens **are scoped only to packages linked to the same repository**, so cross-repo consumption requires separate authorized credentials. Proper package governance also requires tracking versions/digests, publisher identity, provenance, retention, billing, and pre-deletion planning for repositories or workspaces.
