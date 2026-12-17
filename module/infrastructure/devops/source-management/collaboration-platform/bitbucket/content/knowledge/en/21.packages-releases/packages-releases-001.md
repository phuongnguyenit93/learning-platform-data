# Distinguishing Git Tags, Downloads, Pipeline Artifacts, and Package Registries

## 1. Lesson Objectives

In Bitbucket Cloud, the same release `v1.4.0` can appear in four places: a **Git tag** in the repository, an `api-service-1.4.0.zip` file in **Downloads**, a JAR in **Pipelines artifacts**, and a versioned package in a **package registry**. They are all related to a release, yet they **store different objects** with different lifecycles, identifiers, and permissions.

This lesson belongs to the **Packages and Releases** chapter of the `COLLABORATION_BITBUCKET` module: organizing collaboration through workspaces/Git repositories, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and secure releases. After this lesson, you will be able to:

- Distinguish a **source code milestone**, a **repository downloadable file**, a **temporary CI output**, and a **versioned package for a package manager**.
- Create, inspect, and push an annotated Git tag pointing to the right commit.
- Use the Downloads API to list/upload/get/delete files, especially understanding the risk of **overwriting on duplicate filenames**.
- Declare artifacts in `bitbucket-pipelines.yml` and understand the **14-day** retention limit.
- Identify the built-in **Bitbucket Packages** registry and external registries, access permissions, names/versions, and digests.
- Avoid confusing a **Git tag** with an **OCI image tag** or an **npm dist-tag**.
- Design a `commit → Git tag → CI → artifact → Downloads/registry → deployment` flow with test evidence and checksums.
- Choose the appropriate storage location for a given scenario and troubleshoot missing packages, mismatched versions, and expired artifacts.

> **Scope:** Bitbucket **Cloud**—does not automatically apply to Bitbucket Data Center. Packages is a plan-based feature; supported package types, pricing, and UI may change. Workspace/repository names and artifact names in examples are hypothetical. Do not run commands that write Git refs, upload/publish packages, or deploy to real environments without authorization.

## 2. Four Data Layers in a Release

Suppose a team develops the Java `api-service` on the `nhom-san-pham/api-service` repository, and has reviewed and merged a PR into `main`. The team releases `1.4.0`:

```text
Git repository
    |
    +-- Commit C (reviewed source code)
    |        |
    |        +-- Git tag v1.4.0 ----------- MARKS SOURCE REVISION
    |        |
    |        +-- Bitbucket Pipelines on tag
    |                 |
    |                 +-- compile / test / package
    |                 +-- target/api-service-1.4.0.jar
    |                              |
    |                       PIPELINE ARTIFACT
    |                       (retained 14 days)
    |                              |
    |                    +---------+----------+
    |                    |                    |
    |                    v                    v
    |               DOWNLOADS             PACKAGE REGISTRY
    |               JAR / ZIP             Maven / OCI / npm...
    |               SHA256SUMS            version + metadata
    |                    |                    |
    +--------------------+--------------------+
                         |
                 Consume / Deploy
                 verify digest + provenance
```

Ask four separate questions:

1. **Git tag:** Which **source commit** did this version come from?
2. **Downloads:** Which **specific file** does a user need to download?
3. **Pipeline artifact:** Which **file** did a CI step just produce for a subsequent step to use or for developers to investigate?
4. **Package registry:** Which **package by version or digest** will an application or package manager **install/pull**?

No mechanism automatically replaces another. A Git tag **does not contain built binaries**; a CI artifact **does not automatically become a package version**; Downloads **is not a Maven registry**; a package registry **does not automatically create a Git tag**.

## 3. Core Comparison Table

| Criterion | Git tag | Repository Downloads | Pipeline artifact | Package registry |
| --- | --- | --- | --- | --- |
| What does it store? | Git ref pointing to a commit or annotated tag object | Named files attached to the repository | Files/directories produced by a pipeline step | Packages/images, versions, manifests/metadata |
| Example | `v1.4.0` → commit C | `api-service-1.4.0.zip` | `target/api-service-1.4.0.jar` | Maven `com.example:api-client:1.4.0` |
| Purpose | Source release milestone | Manual file distribution for download | Passing build output and CI debugging | Consuming packages via Maven/npm/Docker/... |
| Identifier | Tag name + Git SHA | Repository + filename | Run/step + artifact name/path | Package name + version or image digest |
| Auto-created when CI passes? | No | No | Only when a step declares `artifacts` | No; requires a publish step |
| Retention period | Governed by Git refs management | Until deleted/overwritten or per policy | **14 days** after the creating step | Per registry plan/retention |
| Auto-installable from a package manager? | No | No | No | **Yes** |
| Risks | Tagging wrong SHA, moving/deleting tag | Duplicate filename upload **overwrites** | Expiration/wrong path/not passed to step | Missing scope, mutable tag, version mismatch |
| Suitable for long-term release storage? | Source milestone: yes | Simple files, subject to retention | **No** | Yes, if registry/retention meets requirements |

**Do not confuse the three uses of "tag":** `refs/tags/v1.4.0` in Git, `image:1.4.0` in a container registry, and npm `dist-tag latest` are **independent objects**.

## 4. Git Tag: A Milestone in Source Code History

### 4.1. Tags Point to Commits, Not JAR Files

A Git tag marks a point in repository history. Unlike the `main` branch, which advances with each new push, a release tag **should remain fixed** by policy so audits can trace back to the exact same source code.

```text
main: A --- B --- C --- D
                  |
                  +-- refs/tags/v1.4.0
```

Adding commit `D` to `main` does not move tag `v1.4.0`. However, a Git ref can still **be deleted or force-updated** if permissions/policies allow it; immutability must be enforced through workflows and permissions.

### 4.2. Annotated, Lightweight, and Signed Tags

| Type | Example | Meaning |
| --- | --- | --- |
| **Annotated** | `git tag -a v1.4.0 -m "Release v1.4.0" <sha>` | A Git tag object storing message, tagger, and timestamp; recommended for auditable releases. |
| Lightweight | `git tag v1.4.0 <sha>` | A simple ref with minimal metadata. |
| Signed annotated | `git tag -s v1.4.0 -m "Release v1.4.0" <sha>` | A signature that helps verify the origin of tag creation. |

Bitbucket Cloud supports creating/displaying **annotated tags** via the UI; Git supports lightweight tags, though UI display may differ. For formal releases, prefer annotated tags.

### 4.3. Checking and Pushing a Tag to the Correct Commit

```bash
# Read commands you can run in an authorized clone:
git fetch origin
git log -5 --oneline origin/main
git tag --list 'v1.*'
git show --no-patch --format=fuller <approved-commit-sha>

# Create a local annotated tag (local write operation):
git tag -a v1.4.0 <approved-commit-sha> -m "Release v1.4.0"
git show --no-patch v1.4.0
git rev-parse v1.4.0^{commit}

# Only execute when granted remote ref write permission:
git push origin refs/tags/v1.4.0
```

`git push origin main` does not push all tags by default. If release `v1.4.0` has already been published, do not force-update the tag to "fix the old release": creating `v1.4.1` from a fixed and reviewed commit is usually safer.

### 4.4. Tags Can Trigger Pipelines, but Do Not Auto-Publish

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  tags:
    "v*":
      - step:
          name: Verify tagged Java release
          caches:
            - maven
          script:
            - test -n "$BITBUCKET_TAG"
            - java -version
            - mvn -B -ntp clean verify
```

The `tags: "v*"` configuration selects **when CI runs**. It **does not automatically upload the JAR to Downloads**, create a package registry entry, or prove that release approval policies have been satisfied. Producing a deliverable binary requires separate build/artifact/publish steps.

## 5. Downloads: A Repository-Scoped File Store

### 5.1. Downloads Differs from Git Source and Tags

Repository **Downloads** stores files that users or systems want to download directly: `.zip`, `.tar.gz`, `.jar`, installers, checksums, and release notes. It resides in a separate area of the repository, not in a Git commit/tree.

```text
Repository nhom-san-pham/api-service
  Tags:
    v1.3.0
    v1.4.0

  Downloads:
    api-service-1.3.0.zip
    api-service-1.4.0.zip
    SHA256SUMS-v1.4.0.txt
    RELEASE_NOTES-v1.4.0.md
```

**Source → Open Raw** fetches the contents of a file inside the Git tree at the revision being viewed; **Downloads** fetches separately uploaded files. A file in Downloads does not automatically have dependency metadata for `mvn install` or `npm install`.

### 5.2. Uploading a Duplicate Filename **Replaces the Old File**

According to the Atlassian REST API, **POSTing to Downloads with an existing filename replaces the existing file**. This is a major release risk if using a fixed name such as `latest.jar`. Therefore:

- Include version/architecture in filenames and attach checksums: `api-service-1.4.0-linux-amd64.tar.gz`.
- Before uploading, check whether the file already exists and compare digests if policy requires immutability.
- Grant least-privilege upload/delete permissions; do not let every PR branch automatically publish to Downloads.
- Do not use Downloads to store secrets, production dumps, or unapproved files.
- For strict retention/backup/immutability requirements, evaluate a dedicated registry or object storage instead.

### 5.3. Downloads REST API

```text
GET    /2.0/repositories/{workspace}/{repo_slug}/downloads
POST   /2.0/repositories/{workspace}/{repo_slug}/downloads
GET    /2.0/repositories/{workspace}/{repo_slug}/downloads/{filename}
DELETE /2.0/repositories/{workspace}/{repo_slug}/downloads/{filename}
```

- `GET` list returns a paginated list.
- `POST` accepts `multipart/form-data`, with the `files` field containing one or more files; this is a **real write operation**.
- `GET` by filename may return an **HTTP 302 redirect** to the actual file content.
- `DELETE` removes the file by name; use only when authorized.

Example **read-only listing**:

```bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BITBUCKET_ACCESS_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service/downloads"
```

Example **upload** (do not run unless authorized; `api-service-1.4.0.zip` must exist in the working directory):

```bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $BITBUCKET_ACCESS_TOKEN" \
  --form "files=@api-service-1.4.0.zip" \
  "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service-lab/downloads"
```

Example download path:

```text
GET https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service-lab/downloads/api-service-1.4.0.zip
    -> may return HTTP 302 -> storage URL hosting the file
```

For private repositories, the token needs the appropriate scope and repository permissions. Current REST documentation lists API Token scopes such as **`read:repository:bitbucket`** for reading and **`write:repository:bitbucket`** for uploading/deleting. Because GET Downloads redirects to another storage host, **do not forward the `Authorization` header to an untrusted external domain**; use an HTTP client that follows safe redirect rules.

### 5.4. Does Downloads Expire After 14 Days?

The **14-day** rule applies to **Pipelines artifacts**, **not as the default rule for Downloads**. Downloads persist according to repository/storage policy and can be deleted or overwritten. Do not treat it as an indefinite immutable store, and do not skip retention/backup planning if software must be retained for years.

## 6. Pipeline Artifacts: Temporary CI Outputs

### 6.1. What Are Artifacts Used For?

A **Pipeline artifact** is a file or directory produced by a **step** and declared for Bitbucket to store after the step finishes so that:

- Subsequent steps reuse the exact output of an earlier build (without rebuilding).
- Developers/reviewers can download JARs, test results, reports, or logs via **Pipelines → run → Artifacts**.
- Teams can trace a run/commit when debugging a PR or release.

Artifacts belong to a **pipeline run/step**, are not long-term releases, and have no Maven/npm/OCI package coordinates.

### 6.2. Example YAML: Build Once, Pass Files to the Next Step

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  branches:
    main:
      - step:
          name: Build and test
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
            - sha256sum target/*.jar > SHA256SUMS
          artifacts:
            - "target/*.jar"
            - "SHA256SUMS"
            - "target/surefire-reports/**"
      - step:
          name: Inspect exact build output
          script:
            - ls -lh target
            - test -s SHA256SUMS
            - sha256sum -c SHA256SUMS
```

This example assumes a Maven project produces **exactly one main JAR** under `target/` and that the image includes `sha256sum`. For multi-module builds, classifiers, or multiple JARs, select the exact filename instead of using a broad glob. Checksum paths must match the files passed to the next step.

**Difference between cache and artifact:**

| Cache | Artifact |
| --- | --- |
| Speeds up future dependency downloads/builds | Transfers **generated outputs** between steps or for download from CI |
| Example: `~/.m2/repository` | `target/api-service-1.4.0.jar` |
| Can be empty, expired, or refreshed | Created according to the step's `artifacts` |
| Not a release binary source | Also **not** a long-term release repository |

### 6.3. Shared, Scoped, and Named Artifacts

Bitbucket supports **shared artifacts** for subsequent steps to consume under pipeline rules; **scoped artifacts** focus on step-specific outputs without sharing in the same way; named artifacts help categorize outputs. Parallel steps do not see each other's artifacts by default before completion.

If the next step cannot find a file, check:

1. Did the file actually exist before the build step finished?
2. Does `artifacts` use the right glob/relative path from the clone directory?
3. Is the artifact shared or scoped?
4. Did the subsequent step request downloads or disable artifact downloads?
5. Are the steps running sequentially or inside the same parallel group?

### 6.4. Artifacts Are Retained for Only 14 Days

According to Atlassian, **artifacts are deleted 14 days after the step creates them**. A manual step that depends on an expired artifact **cannot be resumed** in an old pipeline run.

```text
Day 1 : CI builds JAR -> artifact stored in Bitbucket Pipelines
Day 3 : Manual deploy -> artifact still present, usable
Day 16: Manual deploy -> artifact expired, old run cannot be used
```

For long-term retention and rollback over weeks or months, publish verified binaries to a **package registry or storage with immutable versions and proper retention**. Do not rely on 14-day Pipelines artifacts as the sole production release record.

## 7. Package Registry: Ecosystem-Specific Named/Versioned Packages

### 7.1. A Registry Is More Than a File Directory

A **package registry** provides APIs and protocols for package managers and container runtimes: Maven/Gradle resolve JAR/POM files by `groupId:artifactId:version`; npm resolves scoped/versioned packages; Docker/OCI pulls images by name/tag or digest. A registry maintains its own metadata and permission rules.

Storage can be the built-in **Bitbucket Packages** or external systems such as Artifactory, Nexus, ECR, GHCR, or Azure Artifacts. Bitbucket Pipelines can act as a client to **publish** to a configured registry; a passing CI run does not push packages automatically.

### 7.2. Bitbucket Packages Supports Multiple Formats

According to current Atlassian documentation, Bitbucket Cloud Packages supports:

- **Container (Docker/OCI)** images.
- **Apache Maven** packages.
- **npm** packages.
- **NuGet** packages.
- **PyPI** packages.

This feature is available on **Standard and Premium** plans, subject to storage/network limits and specific workspace/billing eligibility. It is not included by default on Free; before designing CI, verify that the workspace has the **Packages** tab, Atlassian organization conditions, plan, and actual quotas. Atlassian expanded support to Maven/npm in 2026; older references claiming Bitbucket Cloud has no registry are no longer accurate.

### 7.3. Private/Internal Visibility and Token Scopes

In Bitbucket Packages:

- A package is **linked to a repository** in the workspace.
- By default it is **Private**; access follows the linked repository's permissions.
- It can be set to **Internal**, allowing workspace members to read the package **without needing read permission on the source repository**; this broadens who can read binaries/metadata and requires approval.
- Publishing still requires an authorized user/identity and appropriate scopes; viewing a package does not grant publish rights.

Common API Token scopes per Packages documentation:

- `read:package:bitbucket`: read/install/pull packages.
- `write:package:bitbucket`: publish packages (alongside required permissions).
- In Bitbucket Pipelines, the native variables `BITBUCKET_PACKAGES_USERNAME` and `BITBUCKET_PACKAGES_TOKEN` are provided in supported contexts to authenticate with the registry.

**Do not confuse** `read:repository:bitbucket` for Git/Downloads with `read:package:bitbucket` for Packages. Never place registry tokens into Git, `.npmrc`, Maven settings containing literal secrets, or build artifacts.

### 7.4. Common Package Objects Table

| Ecosystem | Identifier | Typical Commands | Things to Verify |
| --- | --- | --- | --- |
| Maven | `com.example:api-client:1.4.0` | `mvn deploy`, `mvn dependency:get` | POM, repository URL, credentials |
| npm | `@team/ui-components@1.4.0` | `npm publish` / `npm install` | Scoped registry, version, token |
| OCI | `image:1.4.0` or digest `sha256:...` | `docker push` / `docker pull` | Manifest, digest, tag immutability |
| NuGet | Package ID + version | `dotnet nuget push` / restore | Feed, credentials, namespace |
| PyPI | Distribution + version | `twine upload` / `pip install` | Index URL, distribution metadata |

A `.zip` in Downloads will not automatically be found by `npm install` or `docker pull`. Each client uses the **protocol and endpoint** of its respective registry type.

## 8. Maven Registry: Versioned Java Package Example

### 8.1. Package Coordinates and Git Tags Are Independent Data

In Maven, a package is identified by `groupId`, `artifactId`, and `version`, for example:

```xml
<!-- Illustrative pom.xml excerpt -->
<groupId>com.example</groupId>
<artifactId>api-client</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

Git may have tag `v1.4.0`, but **a Git tag does not edit the version in the POM**. Release pipelines should verify that `pom.xml` at the tagged commit matches the version being published. Otherwise, Maven package `1.4.0` might actually be built from code marked `1.3.9`.

### 8.2. Bitbucket Packages Maven Registry Endpoint

Per Atlassian documentation, a workspace's Maven packages URL uses the form `https://maven.apkg.io/<workspace-slug>`. Example `pom.xml` snippet:

```xml
<!-- Distribution section, containing no username or token -->
<distributionManagement>
  <repository>
    <id>bitbucket-packages</id>
    <name>Bitbucket Packages</name>
    <url>https://maven.apkg.io/nhom-san-pham</url>
  </repository>
</distributionManagement>
```

In Maven, `settings.xml` defines credentials matching `server.id = bitbucket-packages`. Username/password values must be supplied **from a secret manager or secure CI variables**, never committed to Git or printed in logs. For Pipelines, refer to `BITBUCKET_PACKAGES_USERNAME` and `BITBUCKET_PACKAGES_TOKEN` in the integration docs.

Before publishing, Bitbucket instructs you to create the **package entry** in the UI: **Create → Package → Maven**, enter `groupId`/`artifactId`, select the linked repository, and choose **Private/Internal**. Menu names may vary by UI and plan.

Once the package and appropriate credentials exist, Maven uses:

```bash
# WRITES package/version to the remote Maven registry; run only when authorized.
mvn -B -ntp -s settings.xml deploy
```

**Distinguish the two uses of "deploy":** `mvn deploy` **pushes an artifact to a Maven repository** in the Maven lifecycle; Bitbucket Pipelines `deployment: production` is a step that **deploys an application to an environment**. Publishing a JAR to a registry **does not automatically deploy** the application.

### 8.3. Installing the Package in Another Application

A consuming project declares the Maven repository and dependency:

```xml
<!-- Illustrative snippets in the consuming application's pom.xml -->
<repositories>
  <repository>
    <id>bitbucket-packages</id>
    <url>https://maven.apkg.io/nhom-san-pham</url>
  </repository>
</repositories>

<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>api-client</artifactId>
    <version>1.4.0</version>
  </dependency>
</dependencies>
```

Maven/Gradle reads registry metadata, not the Downloads directory. If Bitbucket Packages reports the package is missing, verify the **linked repository, created package, Maven coordinates, workspace URL, token scopes, and Private/Internal permissions**.

### 8.4. Provenance When Publishing from Pipelines

Atlassian notes that a package version published using native Bitbucket Pipelines authentication can display a link to the **pipeline that created the version**. This is a useful clue for tracing build/test evidence, though it does not replace checksums, signatures, or explicit mapping from Git tag to package version.

## 9. Docker/OCI Tags, npm Dist-Tags, and Git Tags Are Not the Same

Suppose three strings appear to represent the same release:

```text
Git:
  refs/tags/v1.4.0 -> source commit C

OCI container:
  registry.example.invalid/team/api-service:1.4.0
  tag 1.4.0 -> image manifest digest D

npm:
  @team/ui-components@1.4.0
  dist-tag latest -> a selected npm version
```

**Not auto-synchronized:** A Git tag `v1.4.0` does not push an image; an image tag `:1.4.0` does not guarantee the image was built from Git commit C. An npm `dist-tag latest` is also not a Git ref and can be changed independently of package versions.

For OCI, prefer recording the **`sha256:...` digest** for deployment systems. If the organization wants to prevent an image tag from changing after publish, inspect **immutable tags** on the Bitbucket container registry and configure them per policy; this controls **container tags**, and does not protect Git tags.

Comparison of references:

| Location | Reference | Meaning |
| --- | --- | --- |
| Git | `refs/tags/v1.4.0` | Source code milestone |
| OCI | `api-service:1.4.0` | Alias to a manifest; may be mutable depending on policy |
| OCI | `api-service@sha256:<digest>` | Exact image content identified by digest |
| npm | `@team/ui-components@1.4.0` | Package version |
| npm | `@team/ui-components@latest` | Version pointed to by the `latest` dist-tag |

In a release audit, record **both the commit SHA and binary digest** rather than relying solely on a version label.

## 10. Reference Workflow: From PR to Published Package

### 10.1. Sequential Steps

1. A developer creates a branch, opens a PR, completes code review, resolves comments, and passes **merge checks** on the target branch.
2. Select the **full commit SHA** that was merged and tested; do not record only a moving branch name like `main`.
3. An authorized person/bot creates an **annotated Git tag** such as `v1.4.0` at that commit.
4. A **tag pipeline** runs compilation, tests, quality/security checks, and builds the binary.
5. The pipeline computes a **SHA-256 checksum** or reads the container digest, attaching commit/tag/build metadata.
6. Store the binary as a **Pipelines artifact** to pass between steps and serve as short-term evidence.
7. After approval and publish permissions are verified, **choose an official destination**:
   - **Downloads** for installers/ZIP files intended for direct user download.
   - **Package registry** for Maven/npm/NuGet/PyPI/OCI consumed by package managers.
8. Record the package name, version/digest, URL, pipeline run, publisher, and release ticket in the release record.
9. Deploy **the exact published binary** to staging, run health checks, and then promote to production via manual gates/deployment permissions if required by policy.
10. Monitor and prepare rollback using stored artifacts/release versions, never relying on expired CI files.

```text
PR approved + merge checks
        |
        v
Approved commit C ---- annotated Git tag v1.4.0
        |                         |
        +-------------------------v
                           Pipelines tag trigger
                            build / test / scan
                                   |
                           CI artifact + digest
                                   |
                        Publish permission gate
                                   |
                    +--------------+--------------+
                    |                             |
                Downloads                   Package registry
                ZIP + SHA256                package v1.4.0
                    |                             |
                    +--------------+--------------+
                                   |
                         Deployment / consume
                         verify digest + audit
```

### 10.2. Pipeline YAML: Build/Test on Git Tag Push, Inspect Artifact Only

This is a **non-publishing template**, suitable for learning safe structure on a Maven repository with `pom.xml` at the root and a JAR generated in `target`:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  tags:
    "v*":
      - step:
          name: Verify and package tagged release
          caches:
            - maven
          script:
            - test -n "$BITBUCKET_TAG"
            - echo "Checking release tag $BITBUCKET_TAG"
            - java -version
            - mvn -B -ntp clean verify
            - sha256sum target/*.jar > SHA256SUMS
          artifacts:
            - "target/*.jar"
            - "target/surefire-reports/**"
            - "SHA256SUMS"

      - step:
          name: Manual inspection only
          trigger: manual
          script:
            - ls -lh target
            - test -s SHA256SUMS
            - sha256sum -c SHA256SUMS
            - echo "Artifact verified; no external publish"
```

**Example conditions:** Requires exactly one main JAR; if multiple files are produced in `target/*.jar`, specify the exact filename to avoid mixing original binaries, sources JARs, test JARs, or shaded JARs. Artifacts only appear if the script succeeds and the paths exist. For Git tag `v1.4.0`, `BITBUCKET_TAG` reflects the tag; still verify `BITBUCKET_COMMIT` and the POM version.

The manual step **neither deploys** nor **uploads to Downloads/registry**. If a run is older than 14 days and depends on artifacts, the old manual step cannot be resumed.

### 10.3. Publishing Must Be a Separately Authorized Write Step

Example organization-approved production flow:

```text
Build step:
    - verify + test + scan
    - build JAR
    - record commit, image/toolchain version, checksum
    - export artifact for the next step

Publish step:
    - verify tag / package version / source commit match
    - verify binary and digest
    - use least-privilege Write token
    - check whether version/filename already exists
    - publish to Downloads OR the right package registry
    - record upload result and package URL

Deployment step:
    - fetch the exact approved package version/digest
    - deployment variables + manual gate + IAM
    - smoke tests / health / rollback record
```

Do not put `mvn deploy`, `npm publish`, or `curl POST downloads` in `pipelines.default` running on every PR without protection, because publishing alters artifacts that other systems may depend on.

## 11. Verifying Checksums, Provenance, and Immutability

### 11.1. Same Name Does Not Guarantee Same Content

```text
Git tag v1.4.0 -> commit C
CI run #101 -> api-service-1.4.0.jar -> SHA256 A
CI run #102 -> api-service-1.4.0.jar -> SHA256 B
```

When `A != B`, two files differ byte-for-byte despite sharing `v1.4.0`. Causes can include different code, unpinned dependencies, build environment changes, timestamps, or non-reproducible packaging. **Never overwrite a release already in use merely because the filename is identical**.

| Provenance Info | Example Value | Purpose |
| --- | --- | --- |
| Repository | `nhom-san-pham/api-service` | Git source |
| Git tag | `v1.4.0` | Release milestone |
| Commit | Full SHA of commit C | Source revision |
| Pipeline | Build #101 + run URL | Build evidence |
| Toolchain | Maven/JDK and image digest | Reproducibility |
| Artifact | `api-service-1.4.0.jar` | Published file |
| SHA-256 | Artifact digest | Integrity |
| Package | Maven `com.example:api-client:1.4.0` | Package identity |
| OCI digest | `sha256:...` | Exact container content |
| Tests/review | Test results, PR approvals, scans, SBOM | Quality evidence |
| Deployment | Environment, revision, deployer | Audit / rollback support |

Checksums confirm that bytes match a trusted checksum, **not who built the file** or whether the original file was swapped along with a forged checksum. For supply-chain assurance, combine signatures/attestations, publish permissions, auditing, registry policies, and secret management.

### 11.2. Do Not Rely on `latest` as Sole Evidence

- `latest.zip` in Downloads can be re-uploaded under the same name, **overwriting** the previous file.
- `image:latest` on an OCI registry can point to a different image after a new push.
- npm `dist-tag latest` is a mutable alias.
- Git branch `main` moves with commits and is not an immutable release ID.

Use `latest` only as a convenience label per policy; for deployments, rollbacks, and audits, require **explicit version + digest + commit hash**.

## 12. Access Control and Security: Each Target Has Its Own Scope

| Task | Control to Check | Risk if Misconfigured |
| --- | --- | --- |
| Push Git tag | Git repo permissions and `refs/tags` governance | Release tag altered or unapproved tag pushed |
| View/download Downloads | Repo Read and corresponding read token scope | Unauthorized download/exposure of private files |
| Upload/delete Downloads | Repo Write and Downloads write scope | Overwriting or deleting published binaries |
| View pipeline artifacts | Pipeline/repository access permissions | Leaking logs, fixtures, or credentials |
| Publish package | Package Write scope and linked repo package permissions | Unapproved version published |
| Install/pull package | Package Read and Private/Internal ACL | Binaries read outside intended group |
| Deploy to production | Deployment permissions, target service IAM | Wrong version deployed or approval gate bypassed |

### 12.1. Separate Credentials by Responsibility

- Build/test typically only needs **Read** for dependencies and repositories.
- Package publishing should only have **Write to the specific registry/package**.
- Production deployment uses **environment-scoped credentials** and least-privilege provider permissions.
- Use **secured variables** or Bitbucket native identities; never store tokens in code, `.npmrc`, `settings.xml`, artifacts, or logs.
- Block CI from untrusted PRs from accessing publish/deploy tokens.
- Review `bitbucket-pipelines.yml`, runners, scripts, and pipes as executable code.

### 12.2. Private/Internal Packages Differ from Private Git Repos

An **Internal** package can be read by workspace members who **do not have permission to view source code** in the linked repository, if configured by an admin. This works well for shared libraries, provided binaries/metadata are checked for sensitive data. Do not switch to Internal just because one user cannot install a package.

### 12.3. Registry Quotas, Retention, and Costs

Bitbucket Packages has storage and network quotas under Standard/Premium plans; external registries have their own policies. Monitor version counts, OCI image sizes, dependency downloads, egress, cleanup, and plan changes. Deleting a repository can affect linked packages and retention durations per Atlassian policy; never treat a single package store as your sole backup.

Do not hardcode fixed prices in long-term operational runbooks without checking your workspace's actual billing page at the time.

## 13. Decision Matrix by Goal

| Need | Recommended Choice | Reason |
| --- | --- | --- |
| Mark a released commit | **Annotated Git tag** | Traces source revision |
| Let users download a ZIP/installer file | **Downloads** or managed object storage | Direct file and URL |
| Pass a JAR between two steps in a CI run | **Pipeline artifact** | Short-term output transfer |
| Save logs/test XML to debug a PR later | **Pipeline artifact** | Scoped to step/run, temporary |
| Share a Java library across multiple projects | **Maven registry** | Maven coordinates, dependency resolution |
| Share JavaScript components | **npm registry** | Package manager and versioning |
| Distribute container images to Kubernetes | **OCI registry** | Digest/tag, manifest, pull |
| Recover a release from six months ago | **Registry/storage with proper retention** | CI artifacts last only 14 days |
| Guarantee which commit a deployed build came from | **Tag + CI provenance + package digest** | Links source to exact bytes |
| Track who received a distributed binary | **Registry/storage with proper access/audit policy** | Cannot rely on filenames alone |

## 14. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Tag created but no JAR exists | Tag only marks a commit; nothing built it | Check Pipelines tag trigger and packaging command |
| `git push origin main` doesn't show tag on Bitbucket | Pushing a branch does not push tags | Push the tag ref separately when authorized |
| Git tag points to a different commit than the binary | Wrong SHA tagged or pipeline ran on wrong revision | Compare full SHA, pipeline run, and provenance |
| Downloads is empty despite green CI | No explicit upload step configured | Distinguish `artifacts` from Downloads |
| Downloads file changed even though filename stayed the same | Duplicate filename upload replaced the file | Use versioned filenames, checksums, and overwrite ban policy |
| Downloads API returns 302 | Endpoint redirects to the actual file | Use a client that follows redirects safely without forwarding tokens to foreign hosts |
| Downloads returns 403/404 | Missing Repo Read, missing scope, or wrong name/path | Check token scopes and filename URL |
| Next step cannot find JAR | Missing `artifacts` declaration, wrong glob, or scoped unshared artifact | Check artifact logs, downloads setting, and step order |
| Cannot view artifact from an old run | Older than **14 days** | Use a package registry or long-retention storage |
| Manual deployment after several weeks fails to run | Earlier run's artifact expired | Design a new release using stored packages/digests |
| Maven `deploy` returns 401 | Wrong settings credentials, scope, or ID | Check server ID and token without logging secrets |
| Maven package `1.4.0` not found | Package not created, wrong URL/coordinates | Check Packages UI, linked repo, and groupId/artifactId/version |
| `npm install` hits the public registry | Wrong `.npmrc` or package scope | Fix registry URL and token per docs |
| Pulling same image tag returns different bytes | Image tag was overwritten | Use digests and immutable tag policy |
| Packages tab missing | Plan/workspace not eligible | Verify Standard/Premium and workspace setup |
| Others can read package without repo read access | Package is set to **Internal** | Re-evaluate read permission scope |
| Release version mismatches source tag | POM/package version differs from Git tag | Check version mapping before publishing |
| CI is green but production still runs old code | Deployment pulled wrong package/revision | Compare package digest and deployment records |
| Registry costs rising | Too many stored versions or frequent downloads | Track usage, retention, and cleanup |

**Diagnostic order:** (1) Do we need a ref or a binary? → (2) Did the build produce the file? → (3) Is the file in artifacts, Downloads, or a registry? → (4) Is it still within retention? → (5) Are filename/version/digest accurate? → (6) Are permissions/tokens valid? → (7) Is deployment using the exact right artifact?

## 15. Hands-On Exercise: Verifying Without Real Publishing

### 15.1. Context and Preparation

The team has a lab repository `nhom-san-pham/api-service-lab`, with Pipelines enabled and a `pom.xml`. Learners only have Read/Write access on an experimental branch and are **not** allowed to publish to the production registry.

**Objective:** Read and map a release, run CI to produce an artifact if authorized, without creating/updating official Git tags or uploading packages.

### 15.2. Part A — Map Data to the Right System

```text
Source commit:    a1b2c3d... (full SHA)
Git tag:          v1.4.0
Pipeline run:     build #101 on v1.4.0
Pipeline file:    target/api-service-1.4.0.jar
Downloads:        api-service-1.4.0.zip
Maven package:    com.example:api-client:1.4.0
```

| Object | What does it store? | Where should it be accessed? |
| --- | --- | --- |
| Git tag | ... | ... |
| Pipeline artifact | ... | ... |
| Downloads file | ... | ... |
| Maven registry package | ... | ... |

**Answer:** A tag is a ref/commit; an artifact is a run/step output; Downloads is a repository-scoped file; a Maven package is a coordinate-based version. These objects do not synchronize content automatically.

### 15.3. Part B — Read the UI (Read-Only Actions Only)

1. Open the lab repository and inspect **Commits/Tags** to record the tag and full commit hash if present.
2. Open **Downloads** to record existing filenames without uploading.
3. View a **Pipelines run → Artifacts**, noting the commit, step, and artifact paths.
4. If the workspace has **Packages**, inspect package type, version, linked repository, and **Private/Internal** access.
5. If Packages is unavailable due to plan limits, note the missing condition; **do not purchase a plan or grant yourself permissions** to finish the lab.
6. Cross-check version names against SHA/checksums and verify whether provenance is complete.

### 15.4. Part C — Run a Lab Build Producing Only Artifacts

If granted permission to run CI in the lab repository:

1. Create an experimental branch and use the YAML from Section 10.2 after **changing the trigger to `custom`** if you are not allowed to push Git tags.
2. Run the pipeline using granted permissions; confirm `mvn clean verify` executed tests.
3. Verify `target/*.jar` and `SHA256SUMS` actually appear in artifacts.
4. Download the JAR and `SHA256SUMS` within the retention window and verify the checksum on your lab machine.
5. Explain why that file **does not** appear in Downloads or Packages.
6. If the JAR is missing or tests fail, fix the project/script; do not skip tests to force a green status.
7. Never include customer data, tokens, or logs containing secrets in artifacts.

### 15.5. Part D — Storage Placement Decisions

| Need | What to Choose? | Reason |
| --- | --- | --- |
| A user wants to download an installer | Downloads / appropriate storage | Direct URL to the file |
| Two services share a Java library | Maven registry | Dependencies/versions |
| A build step passes a JAR to a test step | Pipeline artifact | Internal to the run, short-term |
| Auditing a release back to the source commit | Git annotated tag + provenance | Identifies source code |
| Rolling back after 90 days | Registry/storage with retention | 14-day artifact is insufficient |
| Deploying a container to production | OCI registry + digest | Exact binary reproducibility |

### 15.6. Report Template

```text
Repository / branch: [lab repo, branch]
Release version: [e.g., 1.4.0]
Git tag: [name, type, full SHA]
Pipeline: [run URL, build number, status, commit SHA]
Artifacts: [file, checksum, step, created time/14-day expiry]
Downloads: [filename, permission scope, yes/no]
Package registry: [type, coordinates/version, Private/Internal]
Provenance: [commit -> pipeline -> artifact hash -> package digest]
Security: [token scope, no leaked secrets, authorized publisher]
Conclusion: [appropriate storage chosen and gaps to fix]
```

## 16. Self-Check Questions

1. Does a Git tag store a binary JAR or a reference to source code?
2. How does an annotated Git tag differ from a lightweight tag?
3. Why does `git push origin main` not push tags automatically?
4. How does a file in Downloads differ from a file viewed in Git Source?
5. When POSTing to Downloads with an existing filename, what happens?
6. How long are Pipeline artifacts retained?
7. Can a Maven cache replace an artifact for passing a JAR between steps?
8. Why can't a Downloads URL be used directly as a Maven registry?
9. Which package types does Bitbucket Packages support as of this lesson?
10. How do Private and Internal differ?
11. How does a package Read scope differ from a repository Read scope?
12. Do Git tag `v1.4.0` and OCI image tag `:1.4.0` synchronize automatically?
13. Why should images be deployed by digest rather than only `latest`?
14. If a manual gate waits longer than 14 days, how must binary storage be redesigned?
15. When the same filename has two different checksums, what must be investigated?
16. Why is a package registry suitable for distributing Maven libraries?
17. Does a `SUCCESSFUL` pipeline automatically create a package version in a registry?
18. To audit a production release, which objects must be linked together?

## 17. Completion Checklist

- [ ] I can distinguish Git tags, Downloads, Pipeline artifacts, and package registries.
- [ ] I know a Git tag marks a commit and does not store built JARs/ZIPs.
- [ ] I know how to create/read annotated tags, push tags separately, and verify full commit SHAs.
- [ ] I know Downloads stores repository-scoped files and **duplicate filenames can overwrite**.
- [ ] I know the Downloads REST endpoints and corresponding Read/Write permissions.
- [ ] I can declare `artifacts` and understand the **14-day** retention limit.
- [ ] I understand Pipeline artifacts do not automatically become Downloads or packages.
- [ ] I know Bitbucket Packages currently supports OCI, Maven, npm, NuGet, and PyPI per plan.
- [ ] I can distinguish Packages Private/Internal and `read:package:bitbucket`/`write:package:bitbucket` scopes.
- [ ] I do not confuse Git tags, OCI image tags/digests, npm dist-tags, and Maven versions.
- [ ] I know to choose a Maven registry for Java dependencies and OCI for containers.
- [ ] I know how to verify checksums, source commits, pipeline runs, package digests, and deployments.
- [ ] I use secured variables and least-privilege publish/deploy permissions.
- [ ] I understand a green build alone does not prove a release was safely published.
- [ ] I know rollback plans must not depend on artifacts that expire in 14 days.
- [ ] I can explain an auditable tag → build/test → artifact → registry → deploy flow.

**Conclusion:** **Git tag** answers "**which source code?**"; **Downloads** answers "**which downloadable file?**"; **Pipeline artifact** answers "**which file did a CI step build/pass?**"; **package registry** answers "**which named, versioned/digested package is installed/pulled?**". A reliable release connects them via **commit hash, version, pipeline run, checksum/digest, test results, publish permissions, and deployment history**, rather than trusting a shared `v1.4.0` label alone.

## Official References

- [Repository tags — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/repository-tags/)
- [Bitbucket Cloud REST API: Downloads — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-downloads/)
- [Download a file from repository Downloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/download-a-file-from-the-downloads-section-of-a-repository/)
- [Pipeline artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Publish and link your build artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/publish-and-link-your-build-artifacts/)
- [Set up and use packages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/)
- [Working with the Apache Maven registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/)
- [Working with the npm registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/)
- [Working with the container registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/)
- [Immutable tags in Bitbucket container registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/)
- [Working with the NuGet registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/)
- [Working with the PyPI registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Plans and billing, including Packages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/)
- [Bitbucket Packages Maven and npm announcement — Atlassian, April 2026](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-now-supports-maven-and-npm/)
