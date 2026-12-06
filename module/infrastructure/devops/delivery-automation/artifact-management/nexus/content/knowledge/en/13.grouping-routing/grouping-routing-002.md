# Understanding the Impact When the Same Coordinates Appear in Multiple Repositories in Nexus Repository

## 1. Opening Scenario: Same Name, Same Version, Different Content

The Platform team publishes a Maven library:

~~~text
com.example.platform:payment-client:2.4.0
~~~

to the Nexus hosted repository `maven-releases`. Another member repository in the same Maven group also holds an artifact with the **exact same coordinates**. For example, `maven-partner-proxy` cached a vendor-published artifact under `com.example.platform:payment-client:2.4.0`, yet the JAR inside is **not identical** to Platform's build.

Users only configure one endpoint:

~~~text
https://nexus.example.internal/repository/maven-public/
~~~

So which version will Maven or Gradle download? Do all requests for the same coordinates always pick the same repository? Does reordering group members fix all existing caches? If yesterday's CI build received one JAR and today's build receives another, where do we look?

This is the **coordinate collision across repositories** problem. It affects build reproducibility, dependency source selection, artifact integrity, and software supply chain security.

This lesson belongs to the **Grouping and Routing** chapter of the **Sonatype Nexus Repository** operations curriculum: managing artifacts via hosted/proxy/group repositories, Maven, npm, Docker, CI/CD, retention, access control, and troubleshooting. The specific topic is **understanding the impact when the same coordinates appear in multiple repositories**. The examples below focus on detecting and preventing conflicts, rather than treating group reordering as a substitute for namespace governance.

### Learning Objectives

After this lesson, you can:

1. Distinguish **artifact coordinates**, repository names, asset paths, metadata, and checksums/digests.
2. Explain why multiple member repositories can serve the **same path or package identity**, even with different bytes.
3. Understand the role and limits of **member repository order** in a Nexus group.
4. Describe how caches, metadata, client resolvers, and access permissions affect read outcomes.
5. Analyze similar collisions across **Maven, npm, and Docker** without misapplying one format's rules to another.
6. Verify actual read paths across hosted/proxy/group using checksums/digests and log evidence.
7. Propose group designs, permissions, namespace rules, routing, and migrations that reduce coordinate collisions.

> **Version boundary:** member lookup behavior, metadata merging, caching, and format-specific resolution depend on Nexus Repository version, repository state, client requests, and the asset types involved. Never claim solely from a group name that "the top member always wins in every case." Use tests with **specific assets** and logs to prove behavior on your managed system.

## 2. Coordinates, Repositories, and Bytes Are Three Independent Concepts

### 2.1. In Maven

Maven coordinates typically consist of:

~~~text
groupId    = com.example.platform
artifactId = payment-client
version    = 2.4.0
packaging  = jar
classifier = (none)
~~~

The same coordinates can exist in multiple repositories:

~~~text
maven-releases        (hosted)
maven-partner-proxy   (proxy)
maven-legacy          (hosted)
~~~

For example, the JAR asset has the Maven path:

~~~text
com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar
~~~

If all three members serve content at the same **asset path**, which copy the group returns becomes a **source selection** problem. The repository name is not part of `groupId:artifactId:version`, so clients cannot detect duplication simply by reading the dependency notation.

### 2.2. Component vs. Asset and Metadata

| Object | Example | Role in a collision |
| --- | --- | --- |
| **Repository** | `maven-releases` | Source storing artifacts |
| **Component** | `payment-client:2.4.0` | Package/version unit per format |
| **Asset** | `payment-client-2.4.0.jar` | Specific bytes downloaded |
| **Metadata** | `payment-client-2.4.0.pom`, `maven-metadata.xml` | Module description, versions, and resolution info |
| **Checksum** | JAR/POM SHA-256 | Verifies whether two sources have identical bytes |
| **Consumer cache** | Maven local repository, Gradle cache | May keep serving previously downloaded content |

A Maven component can have **multiple assets**: POM, JAR, sources, Javadoc, checksums, and related metadata. Checking only the JAR is not enough to guarantee an identical package: the POM in one repo may declare different dependencies from the POM in another.

### 2.3. When Is There Actually a Conflict?

Two repositories both containing `com.example.platform:payment-client:2.4.0` do not necessarily break builds. Classify the case:

| Situation | Primary risk | Assessment direction |
| --- | --- | --- |
| Same coordinates, all assets have identical bytes | Duplicated data, unclear canonical source, higher ops cost | Identify authoritative source and plan consolidation |
| Same coordinates, **different JAR bytes** | Different builds despite declaring the same version | Artifact integrity and reproducibility incident |
| Same JAR, **different POM** | Dependency graph, license, or metadata changes | Compare all required assets |
| Two members hold only partial assets for the same version | Risk of incomplete or inconsistent results | Inspect each path/asset; avoid assuming component-level selection is atomic |
| Same package, different versions | May be a normal use case | Review metadata, dynamic versions, and release policies |
| Same SNAPSHOT version name | Content can change over time per Maven mechanics | Inspect timestamped snapshot metadata and update policy |

The core distinction is that **one coordinate set must have an authoritative source and stable meaning** if it is a production release.

## 3. How Does a Nexus Group Select a Source?

### 3.1. A Group Is a Read Endpoint, Not a Copy of All Data

An example Maven group:

~~~text
maven-public (maven2 / group)
  1. maven-releases       (hosted)
  2. maven-partner-proxy  (proxy)
  3. maven-central-proxy  (proxy)
~~~

Consumers use:

~~~text
https://nexus.example.internal/repository/maven-public/
~~~

Nexus evaluates member repositories to fulfill requests according to **group** and format routing behavior. Generally, **member order** matters for how the group locates an eligible source to return an asset. When multiple members share the same path, ordering can affect which source is returned for a specific request.

However, the outcome also depends on request type, cache/metadata state, member status, path existence, access permissions, Nexus version evaluation behavior, and client resolver behavior.

### 3.2. Why Can't We Simply Say "The First Repository Always Wins"?

Distinguish three requests:

1. **GET a JAR with an exact path**: you can observe which member actually serves the bytes when multiple sources can respond.
2. **GET `maven-metadata.xml`**: metadata has a distinct role; depending on format and how Nexus handles groups, the response may draw from multiple members, caches, or aggregation rules rather than simply returning "the metadata file from the first member."
3. **Resolve dynamic/SNAPSHOT dependencies**: Maven or Gradle may query multiple metadata/asset files and apply caches, update policies, or their own version selection rules.

Thus, member order is an **important configuration signal**, but conclusions about consistency must be based on **specific POM/JAR/metadata paths and real clients**.

### 3.3. Diagram of a Group with Colliding Coordinates

~~~mermaid
flowchart TD
  C["Maven / Gradle consumer"] --> G["maven-public group"]
  G --> R1["1. maven-releases (hosted)"]
  G --> R2["2. maven-partner-proxy (proxy)"]
  R1 -->|"GAV payment-client:2.4.0"| A["JAR SHA-256 = A"]
  R2 -->|"Same GAV payment-client:2.4.0"| B["JAR SHA-256 = B"]
  A --> Q{"Does A equal B?"}
  B --> Q
  Q -->|"No"| X["Content collision: identify authoritative source"]
  Q -->|"Yes"| Y["Identical bytes, yet ownership should still be defined"]
~~~

This diagram illustrates **two candidates** in the same group; it does not mean Nexus downloads both or selects by comparing hashes. Nexus **does not automatically compare SHA-256 across all members before serving each request** in that manner. That verification is the operator's job.

## 4. Example: Accessing the Same Maven Asset from Three URLs

Given package:

~~~text
com.example.platform:payment-client:2.4.0
~~~

the JAR path is:

~~~text
com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar
~~~

Three URLs:

~~~text
Hosted:
https://nexus.example.internal/repository/maven-releases/com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar

Proxy:
https://nexus.example.internal/repository/maven-partner-proxy/com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar

Group:
https://nexus.example.internal/repository/maven-public/com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar
~~~

If the test account has read access to each repository, fetch and compare all three files. On private systems, use a credential store or secret-protection tool per internal policy; the example commands below are only suitable when endpoints permit read access without passing secrets on the command line:

~~~bash
curl --fail --location --silent --show-error \
  --output hosted.jar \
  "https://nexus.example.internal/repository/maven-releases/com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar"

curl --fail --location --silent --show-error \
  --output partner.jar \
  "https://nexus.example.internal/repository/maven-partner-proxy/com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar"

curl --fail --location --silent --show-error \
  --output group.jar \
  "https://nexus.example.internal/repository/maven-public/com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar"

sha256sum hosted.jar partner.jar group.jar
~~~

`sha256sum` is typically available on Linux/macOS or compatible shells. On Windows PowerShell, `Get-FileHash -Algorithm SHA256` can be used. **Do not compare an HTML error response against a JAR**: `--fail` catches many HTTP errors, yet you should still verify status, file size, Content-Type, and successful download.

### 4.1. Reading the Results

Suppose illustrative results are:

| Download path | Shortened *illustrative* SHA-256 | Conclusion |
| --- | --- | --- |
| Hosted `maven-releases` | `aaaa...` | Candidate A |
| Proxy `maven-partner-proxy` | `bbbb...` | Candidate B |
| Group `maven-public` | `aaaa...` | In this run, the group returned bytes matching A |

Do not conclude from a single measurement that **every download or every asset always picks A**. Repeat under controlled conditions, inspect POMs and metadata, correlate logs, and record cache/client states. After modifying member order, stale cache entries can still skew tests.

### 4.2. Also Compare POM and Metadata

For the same version, compare at least:

~~~text
payment-client-2.4.0.pom
payment-client-2.4.0.jar
payment-client-2.4.0-sources.jar (if published)
payment-client-2.4.0-javadoc.jar (if published)
~~~

The POM declares dependencies and key Maven metadata; two byte-identical JARs with different POMs can produce **different dependency graphs**. Version metadata like `maven-metadata.xml` must be inspected separately according to its role, especially when consumers use dynamic versions/SNAPSHOTs.

## 5. Member Order: Helpful, But Not a Sufficient Control

### 5.1. Choosing Order by Purpose

Suppose an organization wants internal sources prioritized when consumers use a shared Maven group. One might propose:

~~~text
maven-public
  1. maven-releases
  2. maven-snapshots
  3. maven-central-proxy
~~~

This design establishes **intent to prioritize internal sources** for matching requests. However, it should not be treated as a security guarantee if internal packages might also exist on Maven Central, metadata collides, or clients already cached content from another source.

When a group contains multiple upstream proxies, a vendor changing remote data or a member cache being stale can also yield unexpected results. Before putting a group into production, check coordinate collisions, trust boundaries, and permissions.

### 5.2. Factors Preventing Reordering from Producing Expected Results

| Factor | Effect | How to check |
| --- | --- | --- |
| **Gradle dependency cache** | Gradle may reuse stored artifacts without calling Nexus | Test on a runner/client with appropriate cache state; inspect actual requests |
| **Maven local repository** | Maven may reuse previously downloaded JARs/POMs | Check local files and test resolution in a clean environment |
| **Nexus proxy cache** | Proxy may serve cached bytes or stale metadata | Compare direct proxy requests, cache policies, and remote state |
| **Negative cache** | Prior request got 404, so new asset is not yet visible | Inspect not-found cache/TTL and timestamped logs |
| **Metadata/version resolution** | Client chooses versions from metadata that may differ from JAR source | Inspect `maven-metadata.xml`, POMs, and selected versions |
| **Offline or failing repository** | Member does not respond as expected | Check member status and logs |
| **RBAC/read permissions** | Accounts see/read different scopes | Compare roles and HTTP statuses on the same endpoint |
| **Nexus group membership** | Internal repo may not have been added to the group | Check saved member list |
| **Proxy routing rule** | May block querying a path upstream | Check rules and test results for specific requests |

Ordering is a **group-level source selection** setting; enforcing "this namespace exists only in internal hosted" may require **source-separated groups, client-side filters, and upstream governance**.

## 6. Maven: How Dangerous Is a Release Version Collision?

### 6.1. Same GAV, Different Bytes, Non-Reproducible Builds

Two services declare the same dependency:

~~~xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>payment-client</artifactId>
  <version>2.4.0</version>
</dependency>
~~~

Service A has a cached JAR with checksum A; Service B on a clean runner receives a JAR with checksum B. Both report using `2.4.0`, yet runtime behavior may differ. This complicates:

- Reproducing bugs and investigating incidents.
- Vulnerability assessment, SBOMs, and artifact licensing.
- Release signing/approval and integrity checks.
- Rolling back from a released version.
- CI audits to pinpoint the commit and pipeline that produced the current bytes.

In particular, if POM and JAR come from different sources, the dependency graph or API can be inconsistent; inspect **every asset**, not just coordinates in the Browse UI.

### 6.2. `Disable redeploy` Policy Protects One Hosted Repo, Not Every Source

For example, `maven-releases` uses:

~~~text
Version policy:    Release
Deployment policy: Disable redeploy
~~~

This policy prevents overwriting an **existing asset/path inside that hosted repo** through normal deploy flows. However, it **does not prevent** another hosted repository, another proxy cache, or an upstream registry from serving an artifact with the same GAV.

Therefore, protecting releases requires combining:

1. No-overwrite policy on the primary hosted repo.
2. Least-privilege CI publisher permissions.
3. Namespace conventions and authoritative sources.
4. Group design avoiding overlapping-scope sources.
5. Hash/provenance checks before and after publishing.
6. Dependency locking/verification where appropriate.

You cannot cure a multi-source collision solely by setting `Disable redeploy` on one repository.

### 6.3. Same Version, Different Classifier

Maven assets can be differentiated by **classifier**:

~~~text
payment-client-2.4.0.jar
payment-client-2.4.0-sources.jar
payment-client-2.4.0-tests.jar
~~~

Sharing the same base GAV with different classifiers is **not automatically** a collision: those can be valid assets of the same component. However, if the same **classifier path** exists in multiple members with different content, you still need to identify the authorized copy. Compare exact **groupId, artifactId, version, packaging/extension, classifier**, and related content before concluding.

### 6.4. Relationship Between Metadata and Dynamic Versions

A Gradle declaration:

~~~kotlin
implementation("com.example.platform:payment-client:2.+")
~~~

or a Maven snapshot may require querying metadata to resolve the version/build. With multiple sources, metadata can contain different version lists or timestamps. Maven metadata aggregation in Nexus groups and client version-selection logic must be verified per version and format.

For release CI, prefer pinned versions and verification mechanisms. Avoid `2.+` in production when exact reproducibility is required, especially if a group contains multiple sources that could publish under the same namespace.

## 7. SNAPSHOT: Coordinate Overlap Can Be Expected Behavior, Yet Still Risky

Maven uses a base version such as:

~~~text
2.5.0-SNAPSHOT
~~~

and can produce timestamped assets:

~~~text
payment-client-2.5.0-20261130.010100-1.jar
payment-client-2.5.0-20261130.021500-2.jar
maven-metadata.xml
~~~

Within a single hosted snapshot repo, changing metadata/timestamps across builds can be **normal behavior**. But if `2.5.0-SNAPSHOT` appears in **two different hosted repos**, each with different metadata, consumers using a group may receive a build unintended by CI.

Comparison table:

| Case | Is it normal? | What to do? |
| --- | --- | --- |
| One hosted snapshot repo has multiple timestamped builds | Usually expected for Maven snapshots | Design retention and monitor builds |
| Two hosted snapshot repos hold the same base version published differently by the **same pipeline** | Likely a design lacking boundaries | Pick one clear publish target |
| Internal hosted and proxy hold the same base SNAPSHOT from two producers | Provenance and metadata risk | Separate sources or control namespaces |
| Snapshot cleaned up while consumer retains stale metadata cache | Can cause 404s | Check update policy, metadata, and cleanup |
| Production declares only `2.5.0-SNAPSHOT` | Hard to reproduce and roll back | Use immutable releases or pin specific builds |

When tracing a snapshot build, record **timestamp/build number, CI run, and checksum**, not just the base version.

## 8. npm: Same `name@version` Across Multiple Registries

npm does not use `groupId:artifactId:version` like Maven. A package identity can be:

~~~text
@company/ui-kit@2.1.0
~~~

A Nexus npm group can combine:

~~~text
npm-group (group)
  - npm-hosted (hosted)
  - npm-npmjs-proxy (proxy)
~~~

If the same **`@company/ui-kit@2.1.0`** exists in hosted and upstream/proxy, inspect how the Nexus npm group serves **package metadata**, **tarballs**, and version/dist-tag fields. Do not infer from Maven `GET ...jar` behavior that npm metadata is always chosen like a single standalone file.

### 8.1. npm Collision Example

| Source | Package | Content | Risk |
| --- | --- | --- | --- |
| `npm-hosted` | `@company/ui-kit@2.1.0` | Tarball A | Internal CI release |
| `npm-npmjs-proxy` | `@company/ui-kit@2.1.0` | Tarball B | Same name/version from upstream |
| `npm-group` | Same package | Depends on routing and actual metadata | Consumer may download from unintended source |

Investigation should record exact `name`, `version`, registry source, `dist.tarball`, `dist.integrity` (if present), and tarball contents. A successful `npm install` does not prove the package came from the internal copy.

### 8.2. Inspecting npm Across Individual Endpoints

In a lab with a real package, inspect version metadata:

~~~bash
npm view @company/ui-kit@2.1.0 version \
  --registry=https://nexus.example.internal/repository/npm-hosted/

npm view @company/ui-kit@2.1.0 dist.integrity \
  --registry=https://nexus.example.internal/repository/npm-group/
~~~

For private registries, configure auth securely in the npm client; do not pass tokens in URLs or example command lines. Depending on upstream responses and registry mechanics, `dist.integrity` may be absent or use a specific algorithm; in that case, download the tarball and compute its checksum with a trusted tool.

Compare metadata and content across **hosted, proxy, and group** individually, recording timestamps, cache state, and source info. To publish internal npm packages, CI must target the **hosted URL** for `npm publish`, not publish to an npm group.

### 8.3. Scopes and Trust Boundaries

An npm scope `@company` does not automatically guarantee internal packages are fetched from hosted. `.npmrc` might contain:

~~~ini
@company:registry=https://nexus.example.internal/repository/npm-hosted/
registry=https://nexus.example.internal/repository/npm-group/
~~~

This is an example of **routing sources by scope**. It can avoid querying a group containing upstream proxies for `@company` packages, provided consumers have read access to hosted and the organization approves the config. For apps needing both internal and external packages, test the full resolution and auth flow. You can also design a dedicated internal group endpoint for convenient distribution while maintaining source boundaries.

## 9. Docker: Same `image:tag` Across Multiple Repositories

In Docker, collisions involve **image name/tag or manifest digest**, not Maven GAV. Example:

~~~text
team/payment-api:2.4.0
~~~

Nexus can expose Docker hosted `docker-internal`, Docker proxy `docker-upstream`, and Docker group `docker-read` via configured connectors or registry hostnames.

### 9.1. Two Sources Returning the Same Tag

~~~text
docker-internal (hosted):
team/payment-api:2.4.0 → manifest digest sha256:A

docker-upstream (proxy):
team/payment-api:2.4.0 → manifest digest sha256:B
~~~

If the same image path/tag exists in two group members, pulls through the Docker group depend on routing/caching behavior and live state. **Tags can move** according to source policy; comparing just the string `team/payment-api:2.4.0` is insufficient.

### 9.2. Verifying Against Actual Registry Endpoints

In an example setup, three exposed registry hostnames might be:

~~~text
docker-internal.example.internal  → Docker hosted connector
docker-upstream.example.internal  → Docker proxy connector
docker-read.example.internal      → Docker group connector
~~~

**Do not assume** Docker clients use `/repository/docker-internal/` like Maven. Registry V2 uses `/v2/` through an appropriate connector or reverse proxy.

In an authorized environment:

~~~bash
docker pull docker-internal.example.internal/team/payment-api:2.4.0
docker pull docker-upstream.example.internal/team/payment-api:2.4.0
docker pull docker-read.example.internal/team/payment-api:2.4.0

docker image inspect \
  --format '{{json .RepoDigests}}' \
  docker-read.example.internal/team/payment-api:2.4.0
~~~

`RepoDigests` may not be complete in every scenario; multi-platform images have a **manifest list/index digest** and per-platform manifest digests. When comparing, hold the platform constant and use manifest/digest inspection tools supported in your environment rather than comparing only local image IDs or tags.

### 9.3. When Should You Pin Digests?

For deployments requiring exact content, referencing an approved digest prevents tag re-pointing:

~~~text
docker-read.example.internal/team/payment-api@sha256:<manifest-digest>
~~~

`<manifest-digest>` is a placeholder and must be replaced with a real digest accessible from the chosen registry. Pinning a digest **does not automatically guarantee** the registry retains the content forever or the account retains access; retention, backups, and pull testing are still needed.

## 10. Client Caches and Resolver Behavior: Why Do Two People See Different Results?

The same Nexus group can yield different results across builds because clients do not necessarily call the repository every time.

### 10.1. Maven Local Repository

Maven caches artifacts and metadata in the user/runner's local repository (typically `~/.m2/repository`, depending on settings). If a file already exists there, a build may use the prior content.

When investigating a collision:

- Record the environment and local cache state.
- Compare the checksum of the JAR actually included in the build.
- Inspect effective settings/mirrors to confirm where new requests should go.
- Test in an isolated cache environment so developer or production CI caches are not disturbed.

A **non-destructive** lab approach uses a temporary local repo:

~~~bash
mvn -B -ntp \
  -Dmaven.repo.local=./.m2-collision-lab \
  dependency:get \
  -Dartifact=com.example.platform:payment-client:2.4.0
~~~

`dependency:get` relies on a Maven plugin and may need to download the plugin first; to control network paths, supply a `settings.xml` declaring the Nexus mirror with appropriate read permissions. Run only in a lab with real packages; do not treat one successful command as proof that all assets come from the same source.

### 10.2. Gradle Dependency Cache and Repository Stickiness

Gradle stores metadata/artifacts in its cache and exhibits repository-pinning behavior for a module in resolved cases. When repository lists or order change, Gradle's re-selection of sources can be influenced by caching and metadata verification mechanics.

Useful checks:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency payment-client \
  --configuration runtimeClasspath
~~~

`dependencyInsight` explains why a module/version was selected, but **does not always log the exact HTTP URL** that served the bytes when a cache is valid. Cross-check Nexus/reverse proxy access logs. `--refresh-dependencies` requests re-checking cache state, yet does not guarantee re-downloading every JAR if content is already verified as valid.

### 10.3. npm and Docker Caches

npm maintains a local cache and lockfiles tracking tarball URLs/integrity. Docker caches pulled layers/manifests. Therefore:

- An `npm install` that makes no new HTTP requests does not prove the npm group serves the right source.
- A `docker pull` may skip existing layers; comparing total download times does not reflect member content.
- Lockfiles or digests can help spot discrepancies, though they can also cause errors when a new repo returns bytes mismatching the locked entry.

Before comparing two endpoints, use a test environment with documented cache state and **verify hashes/digests of actual artifacts**, not just request counts.

## 11. Detecting Collisions Before Users Are Affected

### 11.1. Where to Start: Member List and Namespaces

First, inspect group configuration:

| Question | Evidence |
| --- | --- |
| Which hosted/proxy repos belong to the group? | Member list and order in Administration |
| Is any member offline or inaccessible? | Repository status and corresponding logs |
| Do members share the expected format? | Format/type of each repository |
| Do two sources both own a namespace? | Repository catalog and coordinate list |
| Does an internal hosted repo hold a namespace proxied from upstream? | Comparison of specific paths/modules |
| Do routing rules alter remote behavior? | Relevant routing rule config, if any |
| Do consumers still hit endpoints other than the group? | Maven settings, Gradle settings, npmrc, Docker registry hostname |

Organizations should maintain a **repository catalog** listing owner, producer, consumer, namespace, URL, group members, upstream, retention, and permissions. You do not necessarily need extra repos just to avoid overlap if one repo satisfies permissions and lifecycle; however, avoid combining overlapping-namespace sources without controls.

### 11.2. Inspecting Artifacts Directly by Source

Collision discovery workflow for a Maven GAV:

1. Identify **full coordinates** and assets/classifiers to check.
2. Browse/Search each readable **hosted/proxy**; record which repositories actually contain the component.
3. Download **JAR, POM, and required assets** directly from each member and compare SHA-256.
4. Download the same assets via the group from a test client to compare returned bytes.
5. Record timestamps, HTTP statuses, cache state, group members/order, and logs.
6. If bytes differ, confirm the **authoritative source** with the publishing team before changing config.
7. Assess which version existing consumers are using via checksums, build logs, lockfiles, or digests.

### 11.3. Never Automatically Treat One Hash as a "Valid Newer Version"

If release `2.4.0` has hash A in one repo and hash B in another, investigate:

- Who published each copy, and from which commit/pipeline?
- Did CI rebuild the same version with different dependencies or toolchains?
- Did a redeploy or migration alter the content?
- Were the POM and JAR produced by the same build run?
- Which copy was approved, tested, and deployed to production?
- Is there an upstream package with the same name published by an unauthorized party?
- Is there signature, checksum, SBOM, or release-record evidence confirming provenance?

**Never pick the "newer" copy solely by timestamp.** Later-modified content may be untested or from an unauthorized source.

## 12. Distinguishing Metadata Collisions from Binary Collisions

Issues can arise even when JAR files are byte-identical.

### 12.1. Maven Metadata Collisions

Two POMs for the same GAV can declare:

~~~text
Hosted A: payment-client:2.4.0
  dependency foo:1.0

Proxy B: payment-client:2.4.0
  dependency foo:2.0
~~~

When clients resolve different POMs, the dependency graph changes. If POM and JAR caches sit in different states, operators may see "the right JAR, yet changed build behavior." Therefore, compare POM, JAR, and dependency graphs rather than checking only a single file.

### 12.2. `maven-metadata.xml` Collisions

Artifact-level metadata lists versions, `latest`, `release`, and snapshot layout info. A Maven group serves metadata via format-specific mechanisms; how metadata is merged or served must be verified in practice. If clients use version ranges, dynamic versions, or snapshots, metadata conflicts can cause them to pick a **different version** before even fetching a JAR.

For production:

- Pin release versions.
- Use Maven/Gradle dependency locking or verification where appropriate.
- Establish the authoritative source for each namespace.
- Monitor dependency trees and checksums in CI.
- Control update policies and separate caches for snapshots.

### 12.3. One Member Has the Artifact But Lacks POM/JAR

A repository might contain a POM without a JAR, or only a classifier asset. As groups look up paths individually, do not assume **atomic component-level** selection across all assets. Inspect actual build assets, resolver messages, and package publication config. If a pipeline failed mid-publish and retried, a repo may be left incomplete—a different issue from pure byte collision.

## 13. Reducing Risk Through Group Design and Source Routing

### 13.1. Separate Groups by Trust Boundary

A better-controlled design:

~~~text
maven-internal (group):
  - maven-releases
  - maven-snapshots (only when consumers are permitted)

maven-external (group):
  - maven-central-proxy
  - maven-partner-proxy (if approved)

maven-public (shared group, if truly needed):
  - members reviewed for namespace overlap
~~~

High-security consumers can access only **maven-internal** for internal packages rather than letting one all-inclusive group rely solely on ordering. Apply the same source-separation principle to Docker/npm using their native formats and endpoints rather than forcing Maven-like URLs.

### 13.2. Gradle `exclusiveContent` Prevents Wrong-Source Fallback

If Gradle must see two Maven endpoints, you can lock `com.example.platform` to the internal source:

~~~kotlin
dependencyResolutionManagement {
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "nexusInternal"
                    url = uri("https://nexus.example.internal/repository/maven-internal/")
                }
            }
            filter {
                includeGroupByRegex("""com\.example\.platform(\..*)?""")
            }
        }

        maven {
            name = "nexusExternal"
            url = uri("https://nexus.example.internal/repository/maven-external/")
        }
    }
}
~~~

This filter ensures Gradle **never falls back to external for modules matching the internal group** when internal lacks a package. It is a client-side rule; it does not guarantee the internal group lacks external proxies, stop users from editing build scripts, or replace Nexus upload permissions.

For Maven, use appropriate mirror/repository designs and enforce namespaces at the infrastructure and pipeline layers per organizational policy. Do not claim Maven `settings.xml` has a built-in group filter identical to Gradle's `exclusiveContent`.

### 13.3. Nexus Routing Rules: Benefits and Limits

Nexus can support **routing rules** to allow or block specific paths when a proxy repository sends requests upstream, depending on installed features and version. For example, an operator can prevent a public proxy from **fetching** paths belonging to an internal Maven namespace from upstream. This adds a layer of routing risk reduction.

However:

- A proxy routing rule is not group access control, and does not automatically purge already-cached data.
- Rules based on **path patterns** must match the format layout; Maven paths differ from npm package paths and Docker manifest paths.
- An overly broad regex can block valid dependencies.
- Rule changes must be tested with one allowed package and one blocked package in a lab.
- Do not assume every Nexus version/format supports identical routing rule behavior.
- Routing rules **do not replace** source separation, namespace governance, or byte verification.

For collisions between **two hosted repositories**, **proxy → remote** routing rules do not fix duplicate sources at the root; you must define publisher/namespace ownership and lifecycle.

### 13.4. Permissions by Source

| Identity | Required permissions | Should not have |
| --- | --- | --- |
| Internal consumer | Read/browse approved endpoints | Publish/delete or edit groups |
| Platform CI publisher | Publish to Platform's hosted repo | Write to other teams' hosted repos |
| Partner CI publisher | Publish to its separately delegated scope | Write to unauthorized internal namespaces |
| Repository owner | Approve group members, source of truth, retention | Arbitrarily overwrite bytes of released versions |
| Nexus operator | Apply config, RBAC, backups, and investigate incidents | Use admin account as routine CI credentials |

Permission policies limit who can introduce a "second copy" of coordinates. Still, a service account with valid publish rights can cause collisions **if namespaces are not partitioned**. Combine RBAC with package ownership conventions.

## 14. Response Workflow When Coordinate Collisions Are Detected

### 14.1. Do Not Immediately Reorder Members Without Data

During a production incident, changing member order can cause new builds to pull a different copy while older runners keep cached copies. This can **widen the inconsistency**.

Sensible investigation order:

1. **Freeze evidence:** group name, members/order, coordinates, logs, timestamps, checksums/digests, pipeline runs, and deployed versions.
2. **Determine scope:** single package or entire namespace; Maven-only or also npm/Docker; which consumers downloaded which copy.
3. **Identify authoritative source:** which team owns publishing rights and holds build/approval proof.
4. **Inspect content:** compare JAR/POM or tarball/manifest; determine where bytes differ.
5. **Contain further distribution:** consider restricting sources, locking write permissions, or adjusting group/routing under reversible change control.
6. **Choose remediation:** new version, group separation, endpoint migration, or verified artifact migration.
7. **Verify consumers:** clean builds, dependency graphs, checksums/digests, tests, and request logs against the right endpoint.
8. **Document postmortem:** root cause, preventive actions, and owner.

If unauthorized tampering is suspected, escalate to security incident response and preserve evidence rather than deleting the package yourself.

### 14.2. When Must a New Version Be Released?

If two `2.4.0` JARs have different bytes, **do not** try re-uploading the "right" copy to every source under `2.4.0` without a plan. Clients/caches may keep serving the stale copy and release immutability is violated.

Usually you should evaluate releasing a **new version** (e.g., `2.4.1`), clearly document the source copy, notify consumers, and preserve evidence of the colliding artifact for audit. If the old artifact poses active risk, disabling or removing it must follow an approved process considering rollback impact.

### 14.3. Safe Remediation Example

~~~text
Initial state:
maven-public = [maven-partner-proxy, maven-releases]
payment-client:2.4.0 exists in both; hashes differ

After investigation:
- Platform Libraries confirmed as namespace owner
- Hosted copy is the tested/approved build
- Proxy copy came from another source and must be separated from internal consumer paths

Proposed plan:
- Publish maven-internal containing only approved hosted repos
- Update clients so internal packages resolve strictly from maven-internal
- Re-verify POM/JAR/hashes and pipelines
- Handle caches and legacy group via controlled changes
- Evaluate releasing a new version if 2.4.0 was distributed inconsistently
~~~

This is an **illustrative scenario**, not automatically right for every enterprise. If the authoritative copy lives at a partner upstream, the design will differ; decisions must rely on ownership and real evidence.

## 15. Migration, Backup, and Retention with Multiple Sources

### 15.1. Changing URLs or Member Order Is a Contract Change

Repository group URLs may live in Maven `settings.xml`, Gradle `settings.gradle[.kts]`, npm `.npmrc`, CI variables, and Docker registry hostnames. One group change can affect many teams simultaneously even if they **never touch build files**.

When making changes:

- Inventory producers and consumers per endpoint.
- Snapshot group/member order, proxy upstreams, and RBAC beforehand.
- Cross-check critical artifacts across sources via checksums/digests.
- Account for client caches and lockfiles.
- Test in a lab, roll out in phases, and measure 401/403/404/5xx errors and build results.
- Prepare a rollback plan; record owner and execution timestamp.

When moving artifacts between hosted repositories, data and metadata must be migrated using methods supported by your Nexus version. Never copy/delete blob store files directly hoping metadata will self-sync.

### 15.2. Retention and Cleanup Can Introduce New Collisions

Suppose a group contains:

~~~text
maven-releases (hosted)  -> payment-client:2.4.0
maven-partner-proxy      -> payment-client:2.4.0
~~~

If cleanup removes the copy in the first member, new requests can be fulfilled from the other member. Consumer-visible output can change **without anyone editing Gradle or Maven**.

Before enabling cleanup/retention:

1. Identify assets used in production or needed for rollback.
2. Check whether the same coordinates exist in another member.
3. Predict the impact if one member stops serving the asset.
4. Record findings and approvals.
5. Monitor resolution errors and checksums after cleanup.

This is why retention policies and group routing must be governed together, not in isolation.

### 15.3. Backup/Restore and Content Consistency

Nexus must be backed up using a supported architecture covering **metadata/database, blob stores, and repository configurations**. Backing up a single blob store alone is not enough to ensure Nexus can access assets properly after restore.

For systems that experienced collisions, restore tests should:

- Read a representative artifact from **each relevant source**.
- Compare SHA-256/digest against the authoritative copy.
- Verify group members/order and public URLs are restored accurately.
- Run a representative Maven/npm/Docker consumer.
- Confirm no unauthorized-source packages appear on internal endpoints.

Do not treat seeing a package name in the Browse UI as sole proof that a restore succeeded.

## 16. Symptom-Based Diagnosis

| Symptom | Likely causes to check | Evidence to collect |
| --- | --- | --- |
| Same GAV, two runners have different JAR bytes | Collision, redeploy, or stale cache | JAR/POM SHA-256, cache state, group members |
| Group returns different bytes than hosted | Group picks another member, cache/routing | Direct GET per member and group, access logs |
| Reordered members, builds unchanged | Maven/Gradle cache, metadata, or asset still from old source | Clean runner test, request logs |
| Metadata lists version but JAR returns 404 | Metadata/asset mismatch, cleanup, or upstream/cache | Check POM/JAR paths, TTL, repository state |
| Maven SNAPSHOT resolves unexpected build | Multi-source timestamps/metadata, update policy | `maven-metadata.xml`, timestamps, sources |
| npm same name/version, different integrity | Tarball from different source or altered content | `dist.integrity`, tarball checksum, registry URL |
| Docker same `image:tag`, different digest | Tag collision across Docker members or moved tag | Manifest digest and platform |
| Only one user group sees artifact | RBAC, different URL/repo, or cache | Account, endpoint, and 401/403/404 |
| Clean build fails after cleanup | Authoritative source deleted, unwanted fallback, or 404 | Cleanup task, retained assets, member order |
| Internal package fetched from public | Source boundary not enforced, group mixes upstreams | Group members, exclusive filters, upstream logs |
| Group search finds package, client resolves wrong | Search does not fully reflect routing/caching | Client GET of actual asset, metadata, checksum |
| Resolution changes after Nexus upgrade | Metadata/cache/config behavior changed or inconsistent state | Release notes, backups, before/after test comparison |

**Principle:** a Search/Browse result proves metadata or an asset exists within the user's visible scope; it **does not replace** verifying an actual download from the group URL and comparing bytes.

## 17. Hands-on Lab: Verifying a Collision in a Maven Group

### 17.1. Objective and Safety Conditions

Use a **Nexus lab** or authorized test environment; never create collisions in production release repositories. Prepare:

~~~text
maven-team-a     (maven2 hosted, lab-only)
maven-team-b     (maven2 hosted, lab-only)
maven-collision  (maven2 group, containing both hosted repos)
~~~

Build two artifacts from a test project with the **same coordinates**:

~~~text
com.example.training:collision-demo:0.1.0
~~~

but different content (for example, one class returns string `A`, the other returns `B`). Publish **each copy once to its separate hosted repo** using an authorized account. There is no need to enable release redeploy if neither hosted repo already holds the asset; never publish directly to the group.

### 17.2. Practice Steps

1. **Verify each hosted repo:** open Browse on both repos and confirm POM/JAR share the same GAV and asset path with different checksums.
2. **Read directly:** use HTTP GET or a Maven client to fetch JAR/POM from each hosted repo and record SHA-256.
3. **Read via group:** download the same asset path from `maven-collision`; record checksum, HTTP status, member order, and timestamp.
4. **Inspect metadata:** fetch the POM and `maven-metadata.xml` and note any differences.
5. **Change member order in lab:** with appropriate permissions, record before/after order; retest with an isolated client and inspect logs. Avoid concluding from a cached client.
6. **Check client caches:** use a separate test Maven local repo or Gradle user home and compare against a cached run.
7. **Test source restriction:** create an internal group containing only the authoritative hosted repo, or use Gradle `exclusiveContent` to select the right source.
8. **Assess impact:** explain why production builds are no longer reproducible when the same GAV has two different JARs.
9. **Clean up lab per procedure:** delete test packages only with owner approval and if retention allows; never touch blob stores directly.

### 17.3. Sample Evidence Table

| Test | URL/repository | JAR checksum | POM checksum | Cache/metadata | Conclusion |
| --- | --- | --- | --- | --- | --- |
| H1 | `maven-team-a` | SHA-A | POM-A | No client cache | Copy A |
| H2 | `maven-team-b` | SHA-B | POM-B | No client cache | Copy B |
| G1 | `maven-collision` | G-SHA-1 | G-POM-1 | Order A, B | Source served on run 1 |
| G2 | `maven-collision` | G-SHA-2 | G-POM-2 | Order B, A | Source served on run 2 |
| C1 | Cached Maven/Gradle | Local-SHA | Local-POM | Warm client cache | Whether new request occurred |
| C2 | Clean client | Fresh-SHA | Fresh-POM | Empty client cache | Routing verification |

Strings `SHA-A` and `G-SHA-1` are placeholders for real hashes; **they are not valid checksums**. If G1 and G2 match, do not assume the experiment failed: verify the saved order, caches, member status, and how Nexus handled the request.

### 17.4. Acceptance Criteria

| Criterion | Evidence |
| --- | --- |
| Understands collisions | Two members share the same full coordinates/path |
| Distinguishes same name vs. same bytes | JAR/POM SHA-256 from each member |
| Understands member order role | Test records before/after order and HTTP responses |
| Avoids cache confusion | Includes both clean-client and cached runs |
| Checks metadata | Compares POM, version metadata, and client resolver |
| Scopes source isolation | Internal endpoint uses only the authoritative member |
| Security analysis | Does not treat group order as exclusive namespace protection |
| Incident handling | Plan covers new version/ownership/rollback on hash mismatch |
| Protects production | Creates/deletes artifacts only in an approved lab |
| Reporting | Records repository name, URL, timestamp, hashes, and owner |

## 18. Self-Assessment Questions

1. Why can `com.example.platform:payment-client:2.4.0` appear in two repositories simultaneously while Maven consumers only declare a single coordinate?
2. In a Nexus group, how does member order affect read paths? Why can't we say "the first member always wins" for every request?
3. Why must we compare **both POM and JAR**, not just JAR checksums?
4. Why does changing member order not necessarily change the bytes a Gradle/Maven consumer currently uses?
5. If both a hosted release repo and an upstream proxy contain the same GAV with different bytes, does `Disable redeploy` solve the whole problem?
6. How does a `2.5.0-SNAPSHOT` overlap across two hosted repos differ from multiple timestamped builds within a single snapshot hosted repo?
7. Which metadata fields can reflect a collision of `@company/ui-kit@2.1.0` across npm hosted and proxy repositories?
8. Why must Docker comparisons check **manifest digests**, not just image tags?
9. What type of fallback does Gradle `exclusiveContent` prevent? Does it stop an upstream proxy from sitting inside an internal group by mistake?
10. When discovering two release artifacts with the same version but different bytes, why shouldn't you just reorder members or overwrite the file?
11. How can a cleanup policy deleting the copy in the top member alter resolution results through a group?
12. During repository migration, what evidence must be saved to prove consumers still receive the exact approved bytes?

**Completion criteria:** the learner identifies same-coordinate collisions across multiple Nexus repositories, verifies assets from individual members and the group using checksums/digests, explains the roles of member order, metadata, and caches, and proposes authoritative-source ownership, routing designs, and collision remediation protecting Maven/npm/Docker reproducibility in CI/CD.
