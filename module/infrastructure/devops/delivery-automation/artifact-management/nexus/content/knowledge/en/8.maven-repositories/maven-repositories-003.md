# Creating a Maven Hosted Repository for Releases in Sonatype Nexus Repository

> **Chapter:** Maven Repositories  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Scope:** Creating and operating a **hosted** Maven 2 repository dedicated to stable releases on Sonatype Nexus Repository 3; connecting with Maven/Gradle, hosted/proxy/group architecture, CI/CD access control, artifact retention, backups, and troubleshooting.  
> **Practice context:** The host `nexus.example.internal` and repository names in examples are hypothetical. Reference date: 2026-11-30; always verify the exact Nexus version, edition, and API in use.

## 1. Objectives and Expected Outcomes

After this lesson, learners will be able to:

1. Explain why **release artifacts** must be stored in a Maven **hosted** repository configured to prevent overwrites.
2. Check whether default repositories can be reused and decide when a new hosted repo is required.
3. Create a repository via Nexus One UI or Classic UI, selecting the right **Format, Type, Blob Store, Version Policy, Layout Policy, and Deployment Policy**.
4. Create least-privilege publisher/reader roles, integrate Maven/Gradle, and verify the publish → resolve/download flow.
5. Account for storage capacity, retention policies, backup/restore, and resolve common HTTP, permission, and version collision errors.

**Practical outcome:** a Maven hosted repository configured with **Release + Strict + Disable redeploy**, verified publish URL, a CI publisher with only required permissions, and a test artifact that can be downloaded back using a read-only account.

## 2. Where Does a Maven Release Hosted Repository Fit in the Architecture?

Sonatype Nexus Repository manages artifacts across the build and release pipeline. For Java ecosystems, build outputs may be JAR, WAR, POM, or ZIP files; each release is identified by **GAV** coordinates:

```text
groupId    = com.acme.billing
artifactId = billing-client
version    = 1.4.2
packaging  = jar
```

Maven translates coordinates into repository paths:

```text
com/acme/billing/billing-client/
├── maven-metadata.xml
└── 1.4.2/
    ├── billing-client-1.4.2.jar
    ├── billing-client-1.4.2.pom
    ├── billing-client-1.4.2-sources.jar   (if source JAR is generated)
    └── ... checksums, signatures, and other assets if any
```

**One Maven component** is tied to a GAV/version coordinate and can contain multiple assets/files. Capacity planning should be based on **total asset bytes** and retention rather than multiplying the component count by the size of a single JAR.

### 2.1. Roles of hosted, proxy, and group

| Type | Example | Purpose | Does Maven deploy here? |
|---|---|---|---|
| **Hosted (Release)** | `maven-releases-team` | Stores internal releases published by CI | **Yes**, when version/role are valid |
| **Hosted (Snapshot)** | `maven-snapshots` | Stores development versions with `-SNAPSHOT` suffix | Not for releases |
| **Proxy** | `maven-central` | Caches Maven Central/upstream | **No** |
| **Group** | `maven-public` | Provides a unified read URL combining hosted and proxy repos | **No**; a Maven group is not a publish target |

```mermaid
flowchart LR
  CI["CI release pipeline"] -->|"mvn deploy / Gradle publish"| H["maven-releases-team\nhosted · release"]
  B["Build / Developer / CD"] -->|"GET dependencies"| G["maven-public\ngroup"]
  G --> H
  G --> S["maven-snapshots\nhosted"]
  G --> P["maven-central\nproxy"]
  P --> C["Maven Central"]
```

**How to verify the right target:** clients **publish to hosted**, and clients **resolve via group** once the hosted repo is added to the group. A group does not create a second copy of every member artifact, though member ordering can influence results if the same coordinates exist across multiple sources.

### 2.2. When is a new repository unnecessary?

A typical single-node Nexus installation comes with `maven-releases` (hosted, Release) and `maven-snapshots` (hosted, Snapshot). If the existing release repo already has an appropriate blob store, permissions, retention, and owner, **reuse it**. Create a new `maven-releases-team` repository when you need to isolate namespaces, publish permissions, retention windows, backup data, or operational owners.

In freshly initialized HA deployments, default repositories and blob stores may not be created automatically. Always check the **actual list on your instance** rather than relying on default names in documentation.

## 3. Preparation Before Creation

| Input | What must be verified |
|---|---|
| Nexus URL | Hostname/HTTPS, certificate, reverse proxy, and correct environment (dev/staging/prod) |
| Edition/version | Nexus Repository 3; UI and API formats matching the version |
| Admin role | Repository creation privilege, typically `nx-repository-admin-*-*-add`, and read privileges |
| New name | `maven-releases-team` does not exist yet and clearly identifies the owner |
| Blob store | Already exists, has enough capacity/IOPS, with tested backup and restore |
| GAV namespace | E.g., `com.acme.billing.*`; release versioning conventions |
| Publisher | CI service account with dedicated secrets and role, never using `admin` |
| Consumer | Dev/CI/CD with read role on the appropriate group or hosted repo |
| Retention | Confirmed active releases, rollback needs, audit requirements, and cleanup |
| Test scenario | Non-conflicting test project/version; never use production releases to test overwrites |

The repository name becomes part of the URL; choosing `maven-releases-team` normally gives the Maven HTTP URL:

```text
https://nexus.example.internal/repository/maven-releases-team/
```

**Repository name and groupId are independent:** `com.acme.billing` does not automatically grant permissions from the name `maven-releases-team`. If multiple teams share a repository, design access control by team and namespace/content selector.

## 4. Standard Configuration for a Maven Hosted Release Repository

| Setting | Recommended value | Meaning |
|---|---|---|
| **Format / Type** | `maven2` / `hosted` | Proper Maven repository managed by Nexus |
| **Name** | `maven-releases-team` | Unique within the instance |
| **Online** | Enabled | Allows clients to connect according to permissions |
| **Storage → Blob Store** | Approved blob store, e.g., `default` in a lab | Stores binaries; requires a capacity/backup plan |
| **Strict Content Type Validation** | Enabled if compatible with artifact set | Validates MIME types by format; not malware scanning |
| **Version Policy** | **Release** | Accepts release versions; blocks `-SNAPSHOT` |
| **Layout Policy** | **Strict** | Enforces standard Maven path/naming structure |
| **Deployment Policy** | **Disable redeploy** | Disallows redeploying existing components/assets |
| **Content Disposition** | `Inline` or per org policy | How browsers handle downloaded content |
| **Cleanup Policies** | Unassigned on new repos until retention is approved | Prevents accidentally deleting releases needed for rollback |

**Release does not guarantee immutability if you only set Version Policy.** Two settings serve distinct purposes:

- **Version Policy = Release:** controls version type. `1.4.2` is accepted; `1.5.0-SNAPSHOT` belongs in a snapshot hosted repo.
- **Deployment Policy = Disable redeploy:** controls overwrites. A release with the same version cannot be overwritten with different data.

Sonatype documents **Disable redeploy** as the default deployment policy. Other options are **Allow redeploy** (permits overwrites) and **Read-only** (accepts no deployments). In release workflows, **Disable redeploy** aligns with artifact immutability after publishing. Even so, an admin can still alter the policy or delete components if permitted; combine it with auditing, least-privilege permissions, and backups.

**Layout Policy = Strict** governs **Maven path/naming conventions**, which is distinct from **Strict Content Type Validation** checking file MIME types. Do not disable both just because one artifact is rejected; investigate the root cause in the plugin/packaging configuration.

## 5. Creation Steps via the Nexus Repository UI

Sonatype's interface may differ between **Nexus One UI** and **Classic UI**; corresponding settings are described in [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html).

### 5.1. Nexus One UI

1. Sign in with a repository admin account and open **Settings → Repositories**.
2. Click **Create Repository**.
3. Select **Format: Maven** (the API uses `maven2`) and **Type: Hosted**.
4. Enter **Name: maven-releases-team** and enable **Online**.
5. Select the prepared Blob Store.
6. Choose **Version Policy: Release** and **Layout Policy: Strict**.
7. Set **Deployment Policy: Disable redeploy**; confirm Strict Content Type Validation and Content Disposition per policy.
8. Check Cleanup Policy and Repository Health Check if available; do not attach an automatic deletion policy before retention is confirmed.
9. Click **Create Repository**, then reopen the new repository to verify its name, type, URL, blob store, and saved fields.

### 5.2. Classic UI

1. Open the gear icon **Settings → Repository → Repositories**.
2. Click **Create repository**.
3. Choose the **maven2 (hosted)** recipe (do not select proxy/group).
4. Configure fields according to the table in Section 4.
5. Click **Create repository**.
6. Open the new repository details and record its URL and policies. Browse will appear empty because no artifacts have been deployed yet.

**Type selection trap:** the **hosted** form does not ask for a **Remote Storage URL**. If you are prompted to enter an upstream Maven Central URL, you are creating a **proxy** and need to re-select the recipe.

### 5.3. Post-creation verification

```text
Name:                    maven-releases-team
Format / type:           maven2 / hosted
Online:                  true
URL:                     https://nexus.example.internal/repository/maven-releases-team/
Blob Store:              <approved name>
Version Policy:          RELEASE
Layout Policy:           STRICT
Deployment Policy:       Disable redeploy / ALLOW_ONCE
Strict MIME Validation:  per policy
Cleanup Policies:        none or approved retention
Owner / publisher role:  explicitly assigned
```

Creating the repository in the UI does not prove it is ready for CI. Access control, test publishing, and readback verification are still required.

## 6. Creating via REST API for Repeatable Configuration

Nexus provides the endpoint:

```http
POST /service/rest/v1/repositories/maven/hosted
Content-Type: application/json
```

**Distinction:** the package format name in configurations/privileges is `maven2`, whereas the API path for a Maven hosted repository is `/repositories/maven/hosted`. Check the Swagger/API Reference of your exact version to verify fields.

### 6.1. Preflight GET to avoid duplicates

```bash
# Variables are supplied from the environment's config/secret store.
# NEXUS_URL=https://nexus.example.internal, without a trailing slash.
# NEXUS_NETRC is a .netrc file with restricted permissions.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  "$NEXUS_URL/service/rest/v1/repositories" |
jq -r '.[] | select(.name == "maven-releases-team") | [.name, .format, .type, .url] | @tsv'
```

An empty result **is not enough to confirm** the name does not exist: the list may depend on browse/read permissions. Verify with an administrative account. If a repo with that name already exists, inspect its current state first rather than re-POSTing or unexpectedly overwriting.

### 6.2. Illustrative configuration JSON

```json
{
  "name": "maven-releases-team",
  "online": true,
  "storage": {
    "blobStoreName": "default",
    "strictContentTypeValidation": true,
    "writePolicy": "ALLOW_ONCE"
  },
  "maven": {
    "versionPolicy": "RELEASE",
    "layoutPolicy": "STRICT",
    "contentDisposition": "INLINE"
  }
}
```

This is an educational payload; extended fields may vary by Nexus version/schema. `blobStoreName` must reference an existing blob store. `ALLOW_ONCE` represents **Disable redeploy**; `RELEASE` and `STRICT` should be verified after creation.

### 6.3. Create command, run only in authorized environments

Assuming you save the JSON to `repo-release.json` and have secure admin credentials:

```bash
# This command mutates configuration; do not run on production without approval.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  -X POST \
  -H 'Content-Type: application/json' \
  --data-binary @repo-release.json \
  "$NEXUS_URL/service/rest/v1/repositories/maven/hosted"
```

This sample command is not executed by the lesson. When applying in practice, check Swagger and change management procedures. Do not copy placeholder values such as `"policyNames": ["string"]` from Sonatype documentation examples as real policies.

Read back with GET:

```bash
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  "$NEXUS_URL/service/rest/v1/repositories/maven/hosted/maven-releases-team" |
jq '{name, online, storage, maven, cleanup}'
```

Expected values: `storage.writePolicy` equals `ALLOW_ONCE`, `maven.versionPolicy` is `RELEASE`, and `maven.layoutPolicy` is `STRICT`. If the API omits a field, check the schema and UI before assuming misconfiguration.

## 7. Read/Write Access Control and Credential Protection

To avoid granting overly broad permissions to CI/CD, separate at least two identities:

| Identity | Typically required permissions | Not needed |
|---|---|---|
| **CI publisher** | `add` privilege on hosted release; `read/browse` if verification is needed | `delete`, admin; `edit` unless required by an approved task |
| **Build/CD reader** | `read` and optionally `browse` via designated group or direct hosted | `add/edit/delete` |
| **Repository administrator** | `repository-admin` for configuration and scoped admin delegation | Used as a daily CI token |

Example Nexus privilege patterns: `nx-repository-view-maven2-maven-releases-team-add` for publishers; `nx-repository-view-maven2-maven-releases-team-read` for readers. Check exact privileges and roles in **Security → Roles/Privileges**, as organizations may also use content selectors.

**Note:** granting `read` on a Maven group like `maven-public` may allow reading members **through the group URL**; reading the hosted URL directly still requires appropriate repository permissions. For internal releases, consider disabling anonymous access or explicitly restricting readable repositories. Never grant `nx-admin` just to fix a 403 upload error.

Maven looks up credentials in `settings.xml`; CI must supply this file from a secret store. Never place tokens or passwords in source code, POMs, logged command arguments, or build artifacts. Nexus HTTPS certificates must be trusted by runners—avoid disabling TLS verification.

## 8. Connecting Maven to the Hosted Release Repository

### 8.1. Declaring the release destination in `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.billing</groupId>
  <artifactId>billing-client</artifactId>
  <version>1.4.2</version>
  <packaging>jar</packaging>

  <distributionManagement>
    <repository>
      <id>nexus-release-publish</id>
      <url>https://nexus.example.internal/repository/maven-releases-team/</url>
    </repository>
  </distributionManagement>
</project>
```

`distributionManagement/repository` is the **release publish target** for the Maven Deploy Plugin. If a project also publishes snapshots, define `snapshotRepository` pointing to a separate snapshot hosted repo—never use a hosted release repo for `-SNAPSHOT`.

### 8.2. Placing credentials in `settings.xml`

Example CI settings file rendered from secrets and environment variables:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-release-publish</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
    <server>
      <id>nexus-read</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_TOKEN}</password>
    </server>
  </servers>

  <mirrors>
    <mirror>
      <id>nexus-read</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

`server.id = nexus-release-publish` must match `distributionManagement.repository.id`, while `nexus-read` matches the mirror ID. `mirrorOf=*` routes dependency downloads through the group when the group contains all approved sources. **A mirror does not override the upload target** of `distributionManagement`.

### 8.3. How to deploy from CI

```bash
# When the Maven project has configured POM and CI supplies secrets.
mvn -B -ntp -s ci-settings.xml clean verify
mvn -B -ntp -s ci-settings.xml deploy
```

`deploy` executes the required Maven lifecycle phases before uploading; in pipelines that already ran `verify`, weigh avoiding running build/test twice depending on caching/policy, without arbitrarily skipping release tests.

**Do not use a group as a Maven deploy target.** If `mvn dependency:tree` works while `mvn deploy` fails, check `distributionManagement`, server ID/credentials, the `add` privilege, and deployment policy. Those are two separate flows with different URLs and roles.

### 8.4. Deploying a pre-built file in a lab

When smoke-testing a single existing JAR, the Maven Deploy Plugin supports `deploy-file`:

```bash
# ONLY run when the JAR file exists and the test version does not yet exist on the lab repo.
mvn -B -ntp -s ci-settings.xml \
  org.apache.maven.plugins:maven-deploy-plugin:3.1.4:deploy-file \
  -Dfile=target/billing-client-0.0.1.jar \
  -DgroupId=com.acme.billing \
  -DartifactId=billing-client \
  -Dversion=0.0.1 \
  -Dpackaging=jar \
  -DgeneratePom=true \
  -DrepositoryId=nexus-release-publish \
  -Durl=https://nexus.example.internal/repository/maven-releases-team/
```

This sample command **creates data** and is intended only for test repos/authorized namespaces. `-DgeneratePom=true` generates a minimal POM and cannot replace the real project POM containing transitive dependencies, classifiers, and metadata; official releases should be published from real builds. In production, never publish a GAV solely to test an endpoint.

## 9. Connecting Gradle Maven Publish

Gradle can publish JAR/POM files to Maven hosted similarly to Maven:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.billing"
version = "1.4.2"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "billing-client"
        }
    }
    repositories {
        maven {
            name = "nexusRelease"
            url = uri("https://nexus.example.internal/repository/maven-releases-team/")
            credentials {
                username = providers.environmentVariable("NEXUS_PUBLISH_USER").get()
                password = providers.environmentVariable("NEXUS_PUBLISH_TOKEN").get()
            }
        }
    }
}
```

Gradle's `repositories` block for downloading dependencies can point to the `maven-public` group, whereas `publishing.repositories` must point to hosted. After building/testing and defining the publication properly, run `./gradlew publish` in an authorized environment. Gradle does not automatically rewrite versions or pick a snapshot repository just because Nexus enforces a policy; route versions according to your release process.

## 10. Smoke Testing Release Publish → Consume

Creating a repository configuration successfully is not enough to serve CI/CD. Test on **lab/staging** or an authorized test repo using a version that does not collide with any real release.

### Step A — Verify configuration before writing data

- Check Name, Online, Format/Type, Blob Store, Version Policy, Layout Policy, and Deployment Policy in the UI.
- Call the GET API from Section 6; record timestamp/version/edition/hostname.
- Confirm the publisher account only has required permissions and the reader has no write permissions.
- Check blob store free space and instance writable status.

### Step B — Publish a test GAV

Create a simple Maven project—or a valid test JAR artifact per process—with GAV `com.acme.billing:billing-client:0.0.1` on the **lab repo**. Run Maven deploy or Gradle publish.

Expected outcomes:

- CI reports publish success; the publisher account needs no admin permissions.
- Browsing the repository shows the component with the exact **GAV** and POM/JAR assets.
- No `-SNAPSHOT` suffix appears.
- Build time, checksum, commit, and publisher account/identity are captured in the report.

### Step C — Read back using a read-only account

Once version `0.0.1` is published, the POM file URL under the Maven path is:

```text
https://nexus.example.internal/repository/maven-releases-team/com/acme/billing/billing-client/0.0.1/billing-client-0.0.1.pom
```

Test with GET:

```bash
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_READ_NETRC" \
  --output /dev/null \
  --write-out 'HTTP=%{http_code} bytes=%{size_download} time=%{time_total}s\n' \
  "$NEXUS_URL/repository/maven-releases-team/com/acme/billing/billing-client/0.0.1/billing-client-0.0.1.pom"
```

With a valid URL and published component, expect HTTP 200 and bytes downloaded > 0. If the repo is empty or the version differs, HTTP 404 is normal. GET verifies actual response content better than HEAD (headers only).

### Step D — Add the release repo to the group read path

If development teams need to consume from `maven-public`, consider adding `maven-releases-team` to the group member list:

```text
maven-public (group)
  ├── maven-releases-team (hosted)
  ├── maven-releases      (hosted, if still in use)
  ├── maven-snapshots     (hosted)
  └── maven-central       (proxy)
```

This diagram is **illustrative**, not a mandatory order on every instance. When adjusting the member list, check for duplicate GAV coordinates and hosted/proxy precedence, since changing the order can change which dependency a build receives.

Once the group includes the new hosted repo, repeat the GET with path:

```text
https://nexus.example.internal/repository/maven-public/com/acme/billing/billing-client/0.0.1/billing-client-0.0.1.pom
```

CI/CD readers should use the group per policy. If direct hosted GET succeeds while group GET fails, focus on the member list, permissions through the group, version/path, and proxy/cache rather than blaming the hosted repo.

### Step E — Test anti-redeploy protection in the lab

Repeat deploying the same GAV/asset **only on an authorized test repo**, and observe Nexus rejecting the overwrite when `Disable redeploy` is active. That is a passing result for the immutability policy check.

Never test by attempting to overwrite a live production release. If a pipeline collides on a version, the proper fix is checking whether the artifact already exists/was already released, fixing version generation, or adopting an idempotent release process—never switching the policy to Allow redeploy just to let a build pass.

## 11. Immutable Releases, Retention, and Backups

### 11.1. Why prevent redeploys?

Suppose production runs `billing-client:1.4.2`. If the same GAV is overwritten with a new binary, two pipelines using the same coordinates could download two different checksums at different times, making rollbacks, SBOMs, audits, and reproducible builds unreliable.

The **Release + Strict + Disable redeploy** trio supports consistent publishing, but must be paired with:

- A workflow generating a new version whenever artifact contents change.
- Separating admin privileges from CI publish; avoiding unnecessary delete/edit permissions.
- Recording commit, pipeline/build ID, and checksum/signature/provenance as required.
- Separating snapshots and releases.
- Consistent backups of metadata and blob stores.
- Monitoring publish failures, capacity, asset growth rate, and cleanup tasks.

### 11.2. Do not attach cleanup policies hastily

Maven releases often must be kept for production runtime or rollbacks. A policy that "deletes infrequently downloaded versions" can wipe out an artifact that is rarely fetched yet critical during an incident. Before configuring cleanup:

1. Identify versions running in dev/stage/prod and rollback windows.
2. Identify releases that must be retained for audit/contractual obligations.
3. Estimate components/assets/bytes based on release cadence and buffer capacity.
4. Confirm backups exist and test restoring them.
5. Test cleanup in a lab and verify impacts on Maven groups and retention.

Deleting a component does not always reclaim physical disk space immediately until a blob store compaction task runs; never manually delete files on the blob filesystem because doing so risks metadata corruption.

## 12. Diagnosing Common Issues

| Symptom | Possible cause | Check in order |
|---|---|---|
| Maven hosted missing when creating repo | Wrong UI/missing admin rights, recipe hidden | Repo creation privileges and format/type |
| Error that repository name already exists | A repo with that name already exists | GET inventory and compare policies; don't duplicate |
| Repo creation fails on blob store | Blob store missing or invalid | Storage → Blob Stores, volumes, edition |
| Uploading `-SNAPSHOT` version rejected | Version Policy = Release | Fix release version or use hosted snapshot repo |
| Maven deploy to group/proxy fails | Wrong `distributionManagement` URL | Change upload target to hosted |
| HTTP 401 | Wrong credentials/token, Maven server ID mismatch | `settings.xml`, authentication logs |
| HTTP 403 | Missing `add`, content selector, or policy restriction | Publisher roles/privileges on the exact repo |
| HTTP 400/409 on redeploy | GAV/path already exists, blocked by Disable redeploy | Bump to a new version; don't blindly enable Allow redeploy |
| HTTP 404 when reading POM/JAR | Wrong URL/path/GAV or artifact not published yet | Browse, GAV coordinates, repo name/group members |
| HTTP 405/400 on upload | Wrong HTTP method, plugin, or repo type | Verify Maven hosted URL, plugin, and logs |
| Publish 5xx/timeout | Nexus/backend/database/blob store error, disk full, proxy timeout | Logs, status, free space, storage latency |
| Direct hosted readable, group fails | Group missing hosted member, improper read permission, duplicate GAV | Member list, ordering, group permissions |
| Publishing from JAR file loses transitive dependencies | Minimal POM created by `generatePom=true` | Publish full POM from the project build |
| Release unexpectedly removed by cleanup | Misaligned cleanup policy and retention | Audit tasks, backups, controlled restore |

HTTP status codes only group likely causes. HTTP 401/403 usually relates to auth/permissions, 400/409 often points to policy/duplicates, 404 points to path/member/absence, and 5xx requires checking the server/backend. Always read the response body and Nexus logs before modifying production.

### 12.1. Quick troubleshooting flow when `mvn deploy` fails

```mermaid
flowchart TD
  A["mvn deploy fails"] --> B{"Valid Maven hosted URL?"}
  B -->|No| C["Fix distributionManagement"]
  B -->|Yes| D{"Matching settings.xml server.id and credentials?"}
  D -->|No| E["Fix ID, token, TLS/auth"]
  D -->|Yes| F{"New release GAV, matching Version/Write Policy?"}
  F -->|No| G["Fix version or policy workflow, check collision"]
  F -->|Yes| H["Check status, blob store, logs, DB, network"]
  H --> I["Retry in an authorized environment"]
```

## 13. Scenario Exercise

**The Billing Team** operates eight Java services, a `billing-client` library, and one release pipeline per sprint. The system already uses `maven-public` to resolve dependencies. Production builds must be retained for at least 90 days for rollbacks; the team is only permitted to publish artifacts under the `com.acme.billing` namespace.

Execute in a lab environment:

1. Inventory existing `maven-releases`; decide whether to reuse it or create `maven-releases-billing` based on owner, permissions, and retention.
2. Create a new hosted repo if needed: format Maven 2, Online, valid Blob Store, Version Policy Release, Layout Policy Strict, Deployment Policy Disable redeploy.
3. Create a publisher role scoped to the repo/namespace and a reader role; keep CI secrets separate from admin accounts.
4. Create a Maven project with a new release version; populate `distributionManagement`, `settings.xml`, and verify matching IDs.
5. Publish the artifact to the test hosted repo, verify coordinates/assets in Browse, and download the POM back with the reader account.
6. If group access is needed, add the hosted repo to `maven-public` after checking for GAV collisions and member order; confirm reads through the group.
7. Test redeploy prevention strictly on test data and record the expected error message.
8. Propose retention, backup/restore, capacity alerting, auditing, and release ownership plans.

**Evaluation criteria:** repo is created and its config reads back accurately; test release is published to hosted and read back; reader account lacks write access; overwrites are rejected; operational documentation and release preservation plan are complete.

### Sample handoff record

```text
Environment / URL: ________________________________________
Nexus version, edition, topology: __________________________
Repository Name: __________________________________________
Format / Type: maven2 / hosted
Hosted publish URL: ________________________________________
Online / Blob Store: _______________________________________
Version Policy / Layout Policy: RELEASE / STRICT
Deployment Policy: Disable redeploy (ALLOW_ONCE)
MIME validation / cleanup: _________________________________
Read group + member order: _________________________________
Publisher account/role: ____________________________________
Reader account/role: _______________________________________
POM distributionManagement.id / settings server.id: ________
Test GAV (lab only) + build/commit ID: _____________________
GET POM/JAR readback: ______________________________________
Redeploy protection test: __________________________________
Backup/restore owner / retention: __________________________
Test date / owner: _________________________________________
```

## 14. Self-Check Questions

1. When should you create a new Maven release hosted repository instead of using the default `maven-releases`?
2. How does Version Policy = Release differ from Deployment Policy = Disable redeploy?
3. If `Allow redeploy` is chosen for releases, what are the risks to build reproducibility and rollbacks?
4. Why is `Layout Policy = Strict` different from `Strict Content Type Validation`?
5. Why is `maven-public` ideal for reading dependencies yet wrong as a target for `mvn deploy`?
6. What element does Maven use to look up `distributionManagement` credentials in `settings.xml`?
7. What happens if an artifact `1.5.0-SNAPSHOT` is deployed to a Maven hosted Release repository?
8. A Maven component has a POM, JAR, and sources JAR; why shouldn't that be counted as three components?
9. How can publishing via `deploy-file -DgeneratePom=true` lose dependency metadata?
10. Hosted GET succeeds, group GET fails: what should you inspect?
11. Why must cleanup never be enabled for releases before retention/rollback windows are defined?
12. If a CI account has `nx-admin` even though the repo sets Disable redeploy, what risks remain?

## 15. Official References

1. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Maven hosted/proxy/group, Release/Snapshot policy, layout, and Maven client config.
2. [Sonatype — Creating Repositories](https://help.sonatype.com/en/creating-repositories.html) — creating via Nexus One UI and Classic UI, admin permissions.
3. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — Online, Blob Store, Strict Content Type Validation, Deployment Policy.
4. [Sonatype — Repositories API](https://help.sonatype.com/en/repositories-api.html) — create, GET endpoints, and Maven hosted payloads.
5. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html) — version-specific Swagger and schemas.
6. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — default Maven repos and differences between hosted/proxy/group.
7. [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html) — repository listing, configuration, and permissions.
8. [Sonatype — Access Control](https://help.sonatype.com/en/access-control.html) — roles/privileges for publishers and readers.
9. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) and [Storage Guide](https://help.sonatype.com/en/storage-guide.html) — retention, backups, blob management.
10. [Apache Maven — POM Reference](https://maven.apache.org/pom.html) and [Settings Reference](https://maven.apache.org/settings.html) — `distributionManagement`, Maven credentials/mirrors.
11. [Apache Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html) — using `deploy-file` for pre-built assets.
12. [Gradle Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — publishing Maven artifacts from Gradle.

> **Completion criteria:** Maven hosted has **Release + Strict + Disable redeploy**, blob store/retention have been evaluated, publisher has least-privilege write access, Maven/Gradle deploys to the correct hosted repo, and consumers download releases back via the agreed read endpoint.
