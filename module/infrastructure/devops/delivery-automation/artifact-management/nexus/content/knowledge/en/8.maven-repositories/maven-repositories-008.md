# Choosing a Deployment Policy and Controlling Version Overwrites in Maven Repositories

## 1. Opening Scenario: Why Does One Version Have Two Different Contents?

Suppose a pipeline publishes a Java library to **Sonatype Nexus Repository** with Maven coordinates:

~~~text
com.example.platform:payment-client:2.3.0
~~~

On Monday, version `2.3.0` is built from commit A. On Tuesday, someone modifies the code and re-runs the pipeline while keeping `<version>2.3.0</version>`. If the repository permits overwrites, an application that downloaded the JAR yesterday runs content A, whereas an application downloading today receives content B under **the exact same coordinates**.

The result is broken build reproducibility, failed checksum verification, broken change traceability, and unreliable rollbacks. Even if the package passed tests, changing bytes without bumping the version means deployed code may no longer match the approved release.

**Deployment policy** in a Nexus Maven hosted repository controls whether the repo accepts new uploads, allows overwriting existing assets, or serves read-only. This policy must be designed alongside **Maven version policy** (Release/Snapshot/Mixed), CI permissions, and project versioning rules.

This lesson belongs to the **Maven Repositories** chapter in the module on operating Sonatype Nexus Repository for build/release pipelines. It focuses on choosing the right policy for **Maven hosted** repositories, verifying with a Maven client, and handling duplicate version publishes. Hosted, proxy, and group concepts are used to situate policies accurately within Nexus architecture.

After this lesson, you will be able to:

1. Accurately distinguish **Maven version policy**, **deployment policy**, and project **versioning rules**.
2. Choose `Disable redeploy`, `Allow redeploy`, or `Read-only` according to the release/snapshot lifecycle.
3. Configure `distributionManagement` URLs so Maven deploys to hosted instead of group.
4. Design pipelines that prevent duplicate releases and verify no unintended overwrites occur.
5. Analyze deploy errors caused by version policy, deployment policy, permissions, URLs, or connectivity.
6. Compare checksums and build history to handle situations where a version already exists.

> Repository names, URLs, coordinates, and error codes in this lesson do not reflect a specific live Nexus instance. UI field names and returned HTTP codes can vary by Nexus Repository 3 version, Maven version, reverse proxies, and client upload tools. Verify behavior in a test environment before applying to shared services.

## 2. Three Commonly Confused Policy Layers

### 2.1. Maven version policy: which versions are valid?

A Maven hosted repository in Nexus has a **Version policy**, usually with these options:

| Version policy | Meaning | Common usage |
| --- | --- | --- |
| **Release** | Accepts Maven artifacts with release versions lacking the `-SNAPSHOT` suffix | `maven-releases` |
| **Snapshot** | Accepts artifacts/versions following the Maven SNAPSHOT mechanism | `maven-snapshots` |
| **Mixed** | Permits both releases and snapshots under their respective rules | Environments with a special reason to share one repo |

Examples:

~~~text
2.3.0            -> Release
2.4.0-SNAPSHOT   -> Snapshot
2.4.0-beta.1     -> Still a version without the -SNAPSHOT suffix
~~~

Maven distinguishes snapshots primarily via the `-SNAPSHOT` suffix; qualifiers like `-RC1`, `-beta`, or `-alpha` **do not automatically make a version a Maven snapshot**. Organizations may enforce separate release policies for prereleases, but should not confuse those rules with the repository's snapshot filter.

### 2.2. Deployment policy: what writes are permitted?

Deployment policy governs **asset upload/redeploy** behavior in a hosted repository. Options commonly seen in Nexus Repository 3:

| Deployment policy | Expected behavior | Risk or purpose |
| --- | --- | --- |
| **Disable redeploy** | Allows publishing new assets; rejects overwriting an existing asset/path | Best for keeping release contents stable |
| **Allow redeploy** | Permits re-uploading and overwriting content at the same asset/path when other checks pass | Useful for certain snapshot/dev workflows, unsuitable as a default for immutable releases |
| **Read-only** | Rejects new uploads via standard deploy paths; existing content remains readable if authorized | Repository freeze, migration/cutover, or controlled read-only phase |

**Version policy** answers "is this version category allowed into the repository?". **Deployment policy** answers "can this asset/path be created, overwritten, or blocked from writing?". Both policies operate together.

For instance, a repo configured with `Release + Allow redeploy` accepts new releases and permits overwriting old releases—so **Release policy alone does not guarantee immutability**.

### 2.3. Project versioning and release permissions

Alongside the two Nexus-side policies are:

- **Version in POM**: `<version>2.3.0</version>` or `<version>2.4.0-SNAPSHOT</version>`.
- **CI release rules**: only protected branches/tags may publish releases; release metadata ties back to commits and pipeline runs.
- **Repository privileges**: CI accounts receive write access only on the target hosted repo, avoiding unnecessary delete/admin rights.
- **Immutability convention**: a published release version must always refer to identical bytes with enough metadata to trace back.

Nexus deployment policy enforces a repository-level guardrail, yet **does not completely replace access governance and provenance**. Privileged admins could still change policies or delete artifacts unless controlled; `Disable redeploy` does not turn a repository into WORM storage or a cryptographic signing system.

## 3. Releases and Snapshots Have Different Lifecycles

### 3.1. A release is an approved unit

Releases are used in staging, production, rollbacks, and independent consuming systems. For a coordinate:

~~~text
com.example.platform:payment-client:2.3.0
~~~

every valid resolution should receive the exact content published under that version. When a bug fix is needed, publish **2.3.1** (or a new version per org rules), then choose which version to deploy.

For Maven releases, a standard default design is:

~~~text
Repository:         maven-releases
Format/type:        maven2 / hosted
Version policy:     Release
Deployment policy:  Disable redeploy
Producer:           CI release account
Consumer:           Maven group / application builds
~~~

**Preventing release overwrites** supports checksum verification, commit traceability, and safe rollbacks to known versions.

### 3.2. Snapshots serve the development loop

SNAPSHOTs allow repeated consecutive builds of a development version:

~~~text
com.example.platform:payment-client:2.4.0-SNAPSHOT
~~~

In standard Maven snapshot deployments, logical version `2.4.0-SNAPSHOT` maps to assets carrying timestamps and build numbers, for example:

~~~text
payment-client-2.4.0-20261130.023000-1.jar
payment-client-2.4.0-20261130.031500-2.jar
maven-metadata.xml
~~~

These are **illustrative filename patterns**, not a guaranteed list for every deploy. `maven-metadata.xml` lists snapshot builds so consumers resolve the active one. Exact timestamp/build number handling, metadata, and asset updates depend on Maven and Nexus.

Because snapshots regularly update metadata, a common design is:

~~~text
Repository:         maven-snapshots
Format/type:        maven2 / hosted
Version policy:     Snapshot
Deployment policy:  Allow redeploy
Retention:          Clean up old snapshots as needed
~~~

Crucial detail: **snapshots change over time**, even if individual timestamped snapshot files are not overwritten. If you consider applying `Disable redeploy` to snapshots for a special policy, test the full publish and metadata-update flow on your exact Nexus/Maven versions rather than testing a single JAR upload and assuming it works.

### 3.3. Why avoid Mixed for everything?

`Mixed` can be convenient for legacy workflows, but merging releases and snapshots into one hosted repository complicates:

- Blocking release overwrites while still updating snapshots.
- Separating permissions between release pipelines and development branch pipelines.
- Cleanup/retention: releases must be retained while snapshots expire over time.
- Reporting and troubleshooting when multiple producers share a single publish URL.

`Mixed` is not always wrong; however, when immutable releases and distinct snapshot lifecycles matter, **two separate hosted repositories** are easier to govern and verify.

## 4. Policy Selection Decision Matrix

| Repository purpose | Version policy | Recommended deployment policy | Rationale |
| --- | --- | --- | --- |
| Production Maven release hosted | Release | **Disable redeploy** | Prohibits replacing published assets at the same path |
| Dev CI Maven snapshot hosted | Snapshot | **Allow redeploy** | Fits snapshot metadata updates and iterative publishing |
| Frozen release hosted during cutover | Release | **Read-only** | Keeps reads working while blocking new publishes |
| Hosted ingesting legacy artifacts during migration | Per data | Decide per migration scenario; usually protect against overwrites | Preserves original bytes and avoids lingering temporary settings |
| Lab test hosted repo | Release/Snapshot per test | Per test objective | Allows verifying each policy with disposable versions |
| Legacy mixed repository | Mixed | Evaluate specific needs first | A single write policy applies to both releases and snapshots in that repo |

For **proxy** and **group** repositories, hosted deployment concepts do not apply in the same way: proxies pull from upstream, and groups aggregate repositories for consumer reads. **Never point `distributionManagement` at a group** expecting member deployment policies to route writes automatically.

### Write path and read path diagram

~~~mermaid
flowchart LR
  CI1["CI release (protected tag)"] -->|"mvn deploy, version 2.3.0"| R["maven-releases hosted
Release + Disable redeploy"]
  CI2["CI development"] -->|"mvn deploy, 2.4.0-SNAPSHOT"| S["maven-snapshots hosted
Snapshot + Allow redeploy"]
  C["Maven / CI consumer"] -->|"Resolve dependency"| G["maven-public group"]
  G --> R
  G --> S
  G --> P["maven-central proxy"]
  P --> U["Maven Central"]
~~~

Names like `maven-releases`, `maven-snapshots`, and `maven-public` are illustrative conventions, not fixed Nexus names. Groups can omit snapshots if production consumers must not download snapshot dependencies.

## 5. Applying Policies in the Nexus UI

The following steps match the Nexus Repository 3 administration model, though exact UI labels may vary by version:

1. Sign in with an account authorized to manage repositories in the target environment.
2. Open **Administration** and navigate to **Repositories**.
3. Select an existing repository or create a new **maven2 (hosted)** repository.
4. Set the name and configure **Version policy**: `Release` or `Snapshot`.
5. Configure **Deployment policy**: `Disable redeploy`, `Allow redeploy`, or `Read-only` per the decision matrix.
6. Check the **Blob store**, online status, and applicable settings such as layout policy or cleanup policy.
7. Save if authorized, verify saved values, and log the change.
8. Test separately with **CI publisher** and **consumer** accounts in a test environment.

Some Nexus versions also offer a **Layout policy** (e.g., Strict/Permissive) enforcing Maven path compliance. Layout policy concerns paths/metadata and **does not replace Deployment policy**. Confirm exact field names and choices on your running instance.

### 5.1. Why avoid changing policies mid-pipeline?

Switching a release repo from `Disable redeploy` to `Allow redeploy` while CI is publishing risks silently replacing bytes under existing coordinates. Switching abruptly to `Read-only` can break active pipelines expecting to publish.

Before modifying shared repositories, identify producers, consumers, active versions, publish windows, and a rollback plan. Pair CI permission boundaries with config-change alerts so temporarily enabling `Allow redeploy` is never left forgotten.

### 5.2. Delete privileges differ from write privileges

An account allowed to upload new artifacts does not automatically need rights to delete components, edit repositories, or create cleanup tasks. Enforce **least privilege**:

| Role | Required permissions | Should NOT have |
| --- | --- | --- |
| Maven consumer | Read/browse approved groups and relevant repos | Upload, delete, edit policies |
| CI release publisher | Publish new versions to `maven-releases` | Delete/redeploy existing releases, repo admin |
| CI snapshot publisher | Publish to `maven-snapshots` | Manage releases, arbitrary deletion |
| Repository maintainer | Review/approve scoped policy changes | Global admin rights unless required |
| Nexus operator | Operate configuration, permissions, backups, incidents | Using shared admin accounts inside build jobs |

Detailed privilege names vary by version/format; test with realistic role-scoped accounts rather than relying purely on UI menus.

## 6. Configuring a Maven Producer to Publish to the Right Hosted Repo

### 6.1. POM example

In the `payment-client` project, Maven needs coordinates and deploy URLs:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.platform</groupId>
  <artifactId>payment-client</artifactId>
  <version>2.4.0-SNAPSHOT</version>
  <packaging>jar</packaging>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.example.internal/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <url>https://nexus.example.internal/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
~~~

This abbreviated POM illustrates coordinates and `distributionManagement`. Real projects need source code, plugins, compiler/toolchain settings, and tests. When the version ends with `-SNAPSHOT`, Maven deploys to `snapshotRepository`; with `2.4.0`, Maven deploys to `repository`.

**Do not point `distributionManagement` to a Maven group** like `maven-public`. Groups serve dependency resolution; only hosted repositories act as producer publish targets in this model.

### 6.2. Maven settings: authentication and mirror

A CI settings file can live at `.mvn/ci-settings.xml`, with secrets injected via CI environment variables:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>

  <servers>
    <server>
      <id>nexus-maven-public</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

If anonymous reads are enabled, read mirror credentials may be unnecessary. For authenticated hosted repos, `server.id` must match `distributionManagement.repository.id` or `snapshotRepository.id`. **The server ID does not have to match the repository name**, though clear naming prevents mistakes.

`mirrorOf=*` assumes the group serves every remote repository the build needs; environments using specialized external repositories must adjust this rule instead of inadvertently blocking dependency sources. Real passwords and tokens must never be committed to Git, printed in logs, or stored in learning docs.

Run from a build machine with appropriate Java/Maven, permissions, and connectivity:

~~~bash
mvn -B -ntp -s .mvn/ci-settings.xml clean deploy
~~~

This runs build/test phases per the POM and then runs `deploy`. Success on the Maven client should be cross-checked against artifact state in Nexus rather than relying solely on a single upload log line.

## 7. What Exactly Can Be Overwritten?

### 7.1. Distinguishing component, asset, and metadata

A Maven release typically includes multiple assets:

~~~text
com/example/platform/payment-client/2.3.0/
  payment-client-2.3.0.pom
  payment-client-2.3.0.jar
  payment-client-2.3.0-sources.jar      (if present)
  payment-client-2.3.0-javadoc.jar      (if present)
~~~

Nexus also stores checksums and metadata as required by the Maven format. **Component** is the managed package/version unit; **asset** is a specific file with a path and payload.

Deployment policy applies when uploading/overwriting assets through supported Nexus endpoints. Because a single component contains multiple assets, one `mvn deploy` issues multiple HTTP requests and metadata updates. Do not assume an entire multi-asset deploy is **an atomic transaction**: if a later request is rejected, earlier assets may already have been written or left in a state requiring inspection.

Consequently, when a redeploy fails partway, inspect components, assets, and checksums in the repository before repairing or retrying; **never manually delete blob files**.

### 7.2. Releases must not be modified under the same version

With `Disable redeploy`, if an upload targets an **already existing asset/path**, Nexus is expected to reject replacing it. That stops direct overwrites of a published JAR/POM via normal upload paths.

However, **uploading a brand-new asset under the same directory/version is not guaranteed to be blocked merely because the version already exists**. For example, an initial build might publish only the JAR/POM, and a later run might try adding a `sources` classifier at a previously unused path. The policy guards against asset overwrites rather than acting as a permanent "version-wide lock" against every future classifier.

To achieve package-level release immutability, combine the repository policy with publish workflow controls, expected asset inventories, access restrictions, versioning, and post-publish verification.

### 7.3. Snapshot metadata may require updates

`maven-metadata.xml` files let consumers locate the right timestamped snapshot build. Pipelines usually create new snapshot assets while updating resolution metadata. Therefore, snapshot policies should be tested with **two consecutive publishes of the same base version** followed by a consumer resolution, rather than only verifying the first upload succeeds.

If strict snapshot immutability is required for auditing, consider assigning a **unique version per build** or a newly versioned release/prerelease combined with repository policies and pinned consumption rules. Toggling a single UI option alone cannot guarantee every Maven client receives the exact intended version.

## 8. Testing Policies with a Reproducible Matrix

Run on a **Nexus lab or authorized test hosted repository** using a dedicated test package/version so production is unaffected. A concise test plan:

| Run | Repository | Version | Action | Expected result |
| --- | --- | --- | --- | --- |
| A1 | `maven-releases` (Release + Disable redeploy) | `0.1.0` | Fresh publish | Succeeds if authorized and POM/artifact are valid |
| A2 | Same repo | `0.1.0` | Republish same assets/paths | Overwrite rejected |
| A3 | Same repo | `0.1.1` | Fresh publish | Succeeds if prerequisites met |
| B1 | `maven-snapshots` (Snapshot + Allow redeploy) | `0.2.0-SNAPSHOT` | Publish build 1 | Succeeds |
| B2 | Same repo | `0.2.0-SNAPSHOT` | Publish build 2 | Succeeds per standard snapshot workflow; metadata updates |
| B3 | Same repo | `0.2.0-SNAPSHOT` | Consumer resolves after build 2 | Maven gets snapshot matching metadata/update policy |
| C1 | `maven-releases` (Read-only) | `0.1.2` | Fresh publish | Rejected |
| D1 | `maven-releases` (Release) | `0.3.0-SNAPSHOT` | Publish snapshot | Rejected by version policy |

Compare expectations against responses and UI state on your specific Nexus version. When testing snapshots from the same source tree, verify whether the two publishes produced identical or differing bytes and whether a new timestamp was generated.

### 8.1. Preparing a test artifact

Use a small Maven project named `repo-policy-lab` with POM:

~~~xml
<groupId>com.example.training</groupId>
<artifactId>repo-policy-lab</artifactId>
<version>0.1.0</version>
~~~

To run multiple rounds without polluting test data:

1. Confirm version `0.1.0` does not yet exist in the test environment.
2. Run `mvn clean deploy` with the proper settings and hosted URL.
3. Record coordinates, timestamp, HTTP status, POM/JAR paths, and checksum.
4. Re-run with the same version to confirm overwrite rejection.
5. Compare the checksum after the rejected attempt against the original checksum.
6. Bump the POM to `0.1.1` and publish again to confirm a new version succeeds.

If `0.1.0` already exists from an earlier run, pick a new test version. Never delete a real release or enable `Allow redeploy` just to repeat a lab exercise.

### 8.2. Verifying with checksums

One way to verify immutability is recording the SHA-256 hash of the published JAR. Compute the hash on the build host with the appropriate tool:

~~~bash
sha256sum target/repo-policy-lab-0.1.0.jar
~~~

On other OSes, use the native SHA-256 tool, such as PowerShell `Get-FileHash -Algorithm SHA256`. To avoid cache illusions, download the artifact back from the real endpoint via Maven or an HTTP client, then hash the downloaded file.

Sample evidence table:

| Check | SHA-256 | Result |
| --- | --- | --- |
| Build A, upload 1 | `SHA256_A` | Publish succeeded |
| Download after upload 1 | `SHA256_A` | Match |
| Build B (modified code), same version | `SHA256_B` | Overwrite blocked |
| Download after redeploy attempt | `SHA256_A` | Bytes in Nexus unchanged |

`SHA256_A` and `SHA256_B` are placeholders for real hashes, **not valid digests**. Matching hashes confirm with very high probability that the compared files share identical bytes; build origin still relies on pipeline provenance, access controls, and version records.

### 8.3. Checking for partial assets after a failed deploy

If uploading multiple assets fails at a later step, inspect whether the POM, JAR, metadata, and classifiers are complete. Never assume a final error status rolled back **every** earlier request. Remediation may mean cutting a new version or following an approved administrative procedure; manual edits/deletes on production repositories must be strictly governed due to consumer impact.

## 9. Integrating Policies into CI/CD

### 9.1. Dual-layer control principle

**Nexus** enforces the overwrite guardrail. **CI** decides when a new version may be published and who has permission to run it. Using both layers reduces configuration mistakes and manual errors.

Example pipeline:

~~~mermaid
flowchart TD
  A["Commit / pull request / tag"] --> B["Checkout and determine Maven version"]
  B --> C["Build + unit/integration tests"]
  C --> D{"Quality gates pass?"}
  D -->|"No"| STOP["Stop; log failure"]
  D -->|"Yes"| E{"Release trigger"}
  E -->|"PR"| PR["Do not publish release"]
  E -->|"Development branch"| F{"Version ends with -SNAPSHOT?"}
  F -->|"Yes"| S["Publish maven-snapshots"]
  F -->|"No"| STOP
  E -->|"Protected release tag"| R{"Valid new release version?"}
  R -->|"Yes"| U["Publish maven-releases (immutable)"]
  R -->|"No"| STOP
  S --> V["Verify metadata and artifacts"]
  U --> V
  V --> W["Record coordinates, checksum, and CI run ID"]
~~~

The diagram does not require CI to isolate every single stage, yet highlights critical boundaries between pull requests, development builds, and approved releases.

### 9.2. Pre-publish checks

| Check | Reason |
| --- | --- |
| POM version matches pipeline type | Prevents publishing a release from a dev branch or a SNAPSHOT from a release tag |
| Release tag is protected and bound to an exact commit | Traces the exact source behind the artifact |
| Required unit/integration/security/quality gates pass | Blocks releasing packages that failed quality checks |
| Version has not already been published at target coordinates | Avoids late deploy failures and overwrite attempts |
| CI account only has privileges on target hosted repo | Prevents team A's workflow from touching team B's artifacts |
| Repository still has expected version/deployment policies | Detects policy drift prior to a release |
| No two pipelines publish the same release concurrently | Prevents check-then-upload race conditions |
| Build records checksum, commit, and CI run ID | Supports auditing, reproduction, and rollbacks |

Checking "version does not exist yet" is a **convenience pre-check** and cannot replace server-side `Disable redeploy`: two concurrent pipelines could both observe the version missing. Nexus must still enforce overwrite rejection at upload time.

### 9.3. Pipeline control pseudocode

~~~text
verify_branch_and_tag_policy()
maven_version = read_project_version()

if release_tag:
    require(maven_version is not a SNAPSHOT)
    require(tag_matches_release_version(maven_version))
    run_tests_and_quality_gates()
    ensure_release_not_previously_published()
    publish_to_maven_releases()
    verify_download_and_record_checksum()
elif trusted_development_branch:
    require(maven_version ends with "-SNAPSHOT")
    run_tests()
    publish_to_maven_snapshots()
else:
    run_tests_only()
~~~

This is illustrative logic, not complete Jenkins, GitLab CI, or GitHub Actions configuration. Real implementations must handle secret injection, runner trust, protected tags, and failure cleanup.

### 9.4. "Build once, promote the same bytes"

A common design flaw is having CI build `2.3.0` for testing, then rebuilding during production deployment from a branch that may have drifted. Even if the source commit stays identical, runner environments, unlocked dependencies, or build tools can emit different bytes.

A sound workflow is:

~~~text
Git commit → CI build & test → Maven release artifact (checksum)
           → approval → deployment pulls the exact artifact/checksum
~~~

If artifacts must be promoted between repositories or instances, copying/promotion must **preserve exact bytes, metadata, and provenance** via tool- and version-supported mechanisms. Do not assume every Nexus version shares identical promotion workflows or that copying preserves all evidence; test it first.

## 10. Common Errors and How to Classify Them

| Symptom | Causes to inspect | Remediation |
| --- | --- | --- |
| `401 Unauthorized` | Missing/invalid credentials, Maven server ID mismatch | Inspect `settings.xml`, CI secrets, auth mechanism |
| `403 Forbidden` | Authenticated account lacks privileges on target repository | Verify read/add/edit roles; do not grant admin just to test |
| `404 Not Found` | Wrong hosted URL, wrong path, or missing endpoint | Verify repository name/format and reverse proxy |
| `400/409` on duplicate deploy | Deployment policy rejects overwrite or invalid version | Check detailed logs, policies, coordinates, and existing assets |
| `405 Method Not Allowed` or equivalent | Pointing to a group/proxy or wrong HTTP routing | Confirm `distributionManagement` targets hosted |
| `-SNAPSHOT` rejected on release repo | Version policy Release | Fix version or target hosted snapshots |
| New snapshot uploaded yet consumer sees old build | Maven metadata/cache/update policy, proxy/group membership | Inspect metadata, group URL, use `mvn -U` when appropriate |
| Upload times out; retry reports duplicate version | Initial request may have succeeded server-side | Check component/asset/hash before retrying |
| Deploy halts partway across multiple assets | Network, proxy, storage, request policy | Audit existing assets and checksums; do not assume rollback |
| One release version shows different checksums across envs | Overwrite, rebuild, or cache/mirror pointing to different source | Halt release, trace origin, and investigate artifacts |
| `mvn deploy` succeeds yet missing from expected repo | Wrong deploy URL/profile/settings, or repository changed | Inspect effective settings, upload logs, and Browse UI |

Specific HTTP codes should not be treated as rigid 1-to-1 mappings for every cause: Nexus or reverse proxies can return varying codes by format, version, and failure point. **Error messages, client/server logs, repository settings, and artifact state** together provide the full evidence needed.

### 10.1. Misconfigured URL error

Incorrect configuration:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-public</id>
    <url>https://nexus.example.internal/repository/maven-public/</url>
  </repository>
</distributionManagement>
~~~

`maven-public` is a **group** in this example—suited for downloading dependencies, not publishing.

Correct configuration:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
</distributionManagement>
~~~

Dependency downloads can still route through the Maven mirror group in `settings.xml`.

### 10.2. Timeout after upload completion

A pipeline hits a network error at the tail end of `mvn deploy`. Blindly retrying with the same release version can trigger a **redeploy rejection** even though Nexus already saved the artifact.

How to handle it:

1. Inspect client logs to see which assets were uploaded and when the failure occurred.
2. Use Browse/API or a read client to check which component/version exists.
3. Download the POM/JAR and compare checksums against the approved build.
4. Check for missing assets, metadata, and consumer impact.
5. If complete and byte-identical, record the existing artifact and let the approved release pipeline proceed.
6. If incomplete or bytes differ, escalate through release incident handling to cut a new version or apply an approved remediation—never unilaterally switch on `Allow redeploy`.

That keeps transient network glitches from breaking immutability policies.

## 11. How Redeploy Policies Interact with Caches and Consumers

### 11.1. Why overwriting releases is uniquely dangerous

Suppose services A and B both declare:

~~~xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>payment-client</artifactId>
  <version>2.3.0</version>
</dependency>
~~~

Service A already cached the JAR with hash A in its local Maven repository. Later, someone overwrites `2.3.0` in Nexus with hash B. Service B builds on a clean runner and pulls hash B. Both services share identical Maven coordinates yet execute different bytes, producing elusive bugs.

This goes beyond Nexus alone. Maven local caches, proxy caches, remote mirrors, and build tools retain copies at different times. **Increasing TTLs or wiping client caches cannot fix a broken version-immutability rule.**

### 11.2. Documenting SNAPSHOT "drift"

Consumers using `2.4.0-SNAPSHOT` can pick up newer builds whenever metadata and update policies allow. While helpful for continuous integration, it is unsuitable when you must reproduce an exact production state weeks later.

For production, use immutable release versions and record checksums or artifact identifiers. For snapshot test environments, record the exact timestamped snapshot or CI run/digest when investigating issues, rather than logging only the base version.

### 11.3. Relationship with Maven Central proxy and group

In a typical layout:

~~~text
CI release  → maven-releases (hosted, no redeploy)
CI snapshot → maven-snapshots (hosted, allow redeploy)

Maven/Gradle client → maven-public (group)
                        ├─ maven-releases (hosted)
                        ├─ maven-snapshots (hosted, if needed)
                        └─ maven-central (proxy)
~~~

The Maven group must contain only the members appropriate for its consumer scope. Proxies fetch upstream packages and are not places to push internal artifacts. If the same version coordinate appears across multiple members with differing bytes, investigate ordering and contents; changing one repository's deployment policy does not resolve an existing source collision.

## 12. Migrating a Legacy Repository to Immutability

Suppose an organization ran `maven-internal` with `Mixed + Allow redeploy` for years. Splitting into two separate hosted repositories and locking down releases requires planning, since some versions may have been overwritten in the past.

### 12.1. Assessing current state

Gather:

- Recent published packages/versions, producer pipelines, and consumers.
- Which releases have checksum/provenance records versus those potentially redeployed.
- Which versions are actively serving production, staging, or rollback windows.
- POM `distributionManagement`, server IDs, CI secrets, and group URLs.
- Cleanup/retention rules and verifiable backups/restore tests.
- Write/delete privileges and who can alter deployment policies.

If a single release is found with differing bytes across caches or environments, resolve the discrepancy before treating that version as a trusted baseline.

### 12.2. Creating new hosted repos and migrating producers

For example, create:

~~~text
maven-releases  -> maven2 hosted, Release, Disable redeploy
maven-snapshots -> maven2 hosted, Snapshot, Allow redeploy
maven-public    -> maven2 group, containing members as needed
~~~

Update CI templates and POM `distributionManagement`, and validate with new test packages/versions in a lab or transition environment. Migrate producers incrementally, ensuring no two jobs publish the same release to two endpoints simultaneously. For historical artifacts, migration plans must preserve bytes/metadata and verify hashes before and after—never "rebuild" historical artifacts under existing versions if reproducibility matters.

### 12.3. Enforcing strict policies at the right time

Once producers and consumers are verified, keep group reads stable, lock down hosted releases, and trim unnecessary upload/delete privileges. You can switch the legacy repo to `Read-only` during wind-down if consumers still pull older packages from it.

Do not delete an old repository merely because recent download counts look low; check dependencies, rollback needs, retention, and backups first. Avoid hastily altering group members while duplicate releases with differing bytes exist across repositories.

## 13. Security, Retention, and Recoverability

### 13.1. Blocking redeploys is not a backup strategy

`Disable redeploy` prevents standard overwrite mistakes, yet does not replace backups, admin account controls, or blob store protection. Restoring Nexus requires consistency between **metadata/database and blob store** per the architecture supported by your Nexus version.

Restore drills should re-download representative releases and verify checksums. Runbooks should document RPO/RTO, retention scope, secret protection, and post-restore validation.

### 13.2. Retention must separate releases and snapshots

| Data group | Retention approach | Pitfalls to avoid |
| --- | --- | --- |
| Active Maven releases | Retain per product lifecycle and rollback obligations | Automatic cleanup deleting needed versions |
| Dev Maven snapshots | Clean up old snapshots by age or kept count | Deleting snapshots still referenced by test environments |
| Maven proxy cache | Cache per dependency/upstream demand and storage limits | Aggressive purging causing cache misses and upstream load |
| Artifacts mid-migration | Keep verified copies/backups until migration is proven | Deleting source before checking checksums and consumers |

A snapshot deletion policy is separate from **deployment policy**: snapshots can be published repeatedly while only retaining a bounded set. Deleting components and reclaiming blob store capacity may require distinct tasks; never manually delete blob files on disk.

### 13.3. Periodic policy and permission audits

After upgrades, team changes, or new CI integrations, verify:

- Maven release hosted still has `Version policy = Release` and `Deployment policy = Disable redeploy`.
- Snapshot hosted remains compatible with Maven deploys and metadata updates.
- Producer `distributionManagement` blocks do not mistakenly point to a group.
- CI secrets are valid and scoped strictly to the target hosted repository.
- No workflow uses an admin account to upload or temporarily flips policies when builds fail.
- Traceability exists from version → commit → pipeline run → checksum.
- Restore tests confirm releases remain downloadable with intact contents.

## 14. Hands-On Lab: Designing and Verifying Release Policies

### 14.1. Scenario

A company operates three Java pipelines:

- **Library CI** publishes `com.example.platform:payment-client`.
- **Integration CI** publishes snapshots multiple times daily.
- **Checkout CI** downloads dependencies through `maven-public`.

Nexus has two Maven hosted repositories: `maven-releases` and `maven-snapshots`. Currently, some pipelines occasionally re-run old release tags and try publishing the same version again.

### 14.2. Requirements

1. Configure and explain **Version policy** and **Deployment policy** for each hosted repository.
2. Write `distributionManagement` pointing to the two hosted URLs.
3. Define least-privilege roles for Release CI, Snapshot CI, and Checkout CI.
4. Publish test release `0.1.0`, record its checksum, and re-run a build with modified content under the same version.
5. Demonstrate that the overwrite attempt is blocked and the published artifact bytes remain unchanged.
6. Publish two builds of `0.2.0-SNAPSHOT`, verifying metadata and consumer resolution.
7. Switch the release hosted repo to `Read-only` in the lab and test uploading a new version to observe behavior; restore the original policy after recording results.
8. Document how to handle a CI timeout after upload when the release version may already exist.

### 14.3. Sample verification sheet

| Test ID | Condition | Expected outcome | Evidence |
| --- | --- | --- | --- |
| R1 | New release + Disable redeploy | Publish succeeds | Maven log, Nexus Browse, checksum |
| R2 | Republish asset at same version/path | Overwrite rejected | HTTP/client log; checksum unchanged |
| R3 | Next release version | Publish succeeds | New artifact under new coordinates |
| S1 | Snapshot build 1 and build 2 | Snapshot workflow succeeds | Timestamped assets, metadata, and logs |
| S2 | Consumer resolves snapshot after build 2 | Receives build matching update policy | Effective settings, resolved artifact |
| RO1 | Read-only repo + new version | Upload rejected | HTTP/client log |
| VP1 | SNAPSHOT to Release hosted | Rejected | Logs and confirmed policy |
| RBAC1 | Consumer tries to publish | Rejected for insufficient rights | Privileges, test account |
| AUD1 | Approved release traced from CI run | Matching checksum/provenance | Hash, commit, and pipeline ID |

Run tests in a lab repository with authorized test accounts; never modify production configuration just to simulate a failure. Credentials must come from a secret manager/credential store and never appear in reports.

### 14.4. Self-assessment questions

1. Does `Release` under Version policy automatically block every overwrite upload? Why or why not?
2. How does `Disable redeploy` differ from `Read-only` when publishing a brand-new version?
3. Why might snapshot `2.4.0-SNAPSHOT` need to update `maven-metadata.xml` across multiple deploys?
4. If a single `mvn deploy` uploads four assets and fails on the fourth, can you assume none of the assets were saved?
5. Why does a CI "version does not exist" pre-check not replace the Nexus-side guardrail?
6. Why must you compare hashes after a rejected redeploy attempt rather than checking only the Maven exit code?
7. When a release upload times out and retrying reports a duplicate version, what should the next step be?
8. If the same release version has different bytes across two group members, how do cause and remediation relate to deployment policy?
9. Why can `Read-only` make sense during a cutover yet never replace backups?
10. How should release publisher permissions be designed to minimize the risk of deleting or altering published artifacts?

### 14.5. Acceptance checklist

| Item | Required evidence |
| --- | --- |
| Distinguish Version policy and Deployment policy | Accurately state Release/Snapshot/Mixed and the three upload options |
| Immutable releases | Release hosted blocks overwriting existing assets/paths |
| Continuous snapshot publishing | Two deploys and matching metadata resolution confirmed |
| Proper Maven URLs | `distributionManagement` points to hosted, mirror points to group |
| Separated roles | Consumers cannot publish; publishers lack arbitrary admin/delete rights |
| CI gates | Only matching tags/branches can publish after passing tests |
| Checksum/provenance | Coordinates tied to commit, CI run, and artifact bytes |
| Safe retries | Timeouts do not lead to carelessly disabling overwrite protection |
| Retention | Releases, snapshots, and proxy caches have separate policies |
| Recovery | Backup/restore plan and artifact readback verified |

**Completion criteria:** learners can explain deployment policy choices for **Maven hosted releases/snapshots**, prove via testing that releases cannot be overwritten, understand snapshot metadata updates, and design publish paths, CI permissions, and duplicate-version handling while preserving artifact reproducibility in Nexus Repository.
