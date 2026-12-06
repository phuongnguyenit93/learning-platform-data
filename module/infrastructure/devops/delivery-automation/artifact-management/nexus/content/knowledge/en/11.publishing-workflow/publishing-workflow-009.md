# Avoiding Confusion Between an Internal Nexus Repository and the Maven Central Publishing Workflow

## 1. Lesson Objectives

**Sonatype Nexus Repository** is repository manager software typically self-hosted by enterprises to store, distribute, cache, and control Maven, npm, Docker, and other artifact formats. **Maven Central** is the public repository for the Maven ecosystem; the workflow to **publish a new library to Maven Central** has its own rules and publisher infrastructure. The fact that both systems involve the **Sonatype** name and serve `.jar`/`.pom` files does not make them the same endpoint, database, or workflow.

This lesson in the **Publishing Workflow** chapter focuses on preventing a classic architectural error: "CI ran `mvn deploy` successfully to internal Nexus `maven-releases`, so external users will definitely find our library on Maven Central." That conclusion is **false** unless the organization runs an **independent Central publishing flow**, properly configured and verified.

After this lesson, learners will be able to:

1. Distinguish organizational **Nexus Hosted/Proxy/Group** repositories from the **Maven Central Publisher Portal**.
2. Identify **namespace ownership, POM metadata, sources/Javadoc, GPG signatures, checksum, and publisher permission** requirements for public releases.
3. Separate **internal publishing** from **public publishing**, using distinct accounts, URLs, and release gates.
4. Understand the role of `central-publishing-maven-plugin`, `VALIDATED` and `PUBLISHED` states, and why `BUILD SUCCESS` does not always mean publicly available.
5. Design CI/CD workflows enforcing immutable versions, consumer tests, backup/retention, and error handling when Central rejects a bundle.

> **Version baseline:** This lesson reflects current Sonatype Central Portal documentation verified on **2026-11-30**. **OSSRH (the legacy publishing service) reached end-of-life on 2025-06-30**. Do not follow old guides pointing to OSSRH/Nexus 2 Staging APIs verbatim without verifying Central Portal compatibility services. See [OSSRH Sunset](https://central.sonatype.org/publish/publish-maven/).

## 2. Three Systems Commonly Confused

| Concept | Actual role | Who operates/manages | Who can publish? | Appears automatically on Central? |
|---|---|---|---|---|
| **Self-hosted Nexus Repository** | Manages org artifacts; Maven Hosted/Proxy/Group; npm/Docker registries; RBAC, retention, backups | Organization's DevOps team | Accounts with `add/edit` on corresponding Hosted | **No** |
| **Maven Central Repository** | Where **public consumers** download published Java/JVM libraries | Maven Central infrastructure | Publishers via supported portal/services; never arbitrary writes to download URLs | N/A: it is the public repository itself |
| **Maven Central Publisher Portal** | Register publishers/namespaces, upload bundles, validate, publish/query deployments | Sonatype Central | Org-affiliated accounts with namespace and permissions; uses Portal user tokens | Yes, **after publishing succeeds** |

**Sonatype Nexus Repository is not the Maven Central Portal.** Enabling plugins, creating a repo named `central`, or proxying Maven Central in Nexus never grants Central publishing rights. Conversely, an artifact already public on Maven Central can **be cached by a Nexus Proxy**, yet that is a **download** path, not publishing.

### Two Data Flows Must Remain Separate

```mermaid
flowchart TB
    BUILD["CI: build, test, create POM/JAR"]
    BUILD --> INTERNAL["Internal Nexus Hosted"]
    INTERNAL --> GROUP["Nexus Group: internal consumers"]
    CENTRAL_GATE["Public release gate: namespace, metadata, signing, approval"] --> PORTAL["Maven Central Publisher Portal"]
    BUILD --> CENTRAL_GATE
    PORTAL --> VALID["Validate bundle"]
    VALID --> PUB["Publish succeeds"]
    PUB --> CENTRAL["Public Maven Central"]
    CENTRAL --> PROXY["Nexus Proxy caching Maven Central"]
    PROXY --> GROUP
```

The internal and public paths can originate from **the same commit/tag, build, and artifact checksums**, yet do not have to share credentials, policies, or release timing. Going public requires an **explicit publish command/Portal upload** and verified completion evidence.

## 3. Comparing Requirements of the Two Workflows

| Criterion | Internal Nexus Publish | Maven Central Publish |
|---|---|---|
| Purpose | Share artifacts under company policy | Distribute artifacts to public community/consumers |
| Write target | Maven **Hosted**, e.g., `/repository/maven-releases/` | Central **Publisher Portal**, plugin, or Publisher API/bundle |
| Authentication | Nexus local/LDAP/token with repo privileges | **Central Portal user token** and org namespace permissions |
| Group ID | Internal namespace managed by org | Namespace with **verified ownership** on Central |
| POM metadata | Per Maven and internal org governance | Must include **name, description, url, licenses, developers, scm** and valid coordinates |
| Sources/Javadoc | Per internal release contract | Usually **requires sources and Javadoc JARs** for non-`pom` packaging |
| Signatures | Defined by org | Requires **detached GPG/PGP `.asc` signatures** for published files |
| Checksums | Per Nexus/Maven policies and tooling | Bundles require checksums; Central Publishing Maven Plugin can auto-generate |
| Staging and approval | Designed by internal pipeline/Hosted/release process | Portal upload → validation → **manual publish or autoPublish** |
| Same-version updates | Hosted can allow or block redeploys | **Published public releases are immutable**, cannot be freely edited/deleted |
| SNAPSHOT | Typically Hosted snapshots with internal cleanup | Has **Portal-specific snapshot mechanism**, distinct from public releases |
| Retention/backup | Ops manages database/blob store/backups | Publishers do not control Central blob stores/cleanup |
| Post-publish check | Browse/Search/GET Hosted and resolve via Group | Confirm `PUBLISHED` and resolve via **public Central URL** |

**Do not confuse business rules with technical capabilities:** Nexus Hosted can block redeploys to enforce immutable releases like Central; however, that **does not turn Hosted into Central**, nor satisfy Central's namespace/validation requirements.

## 4. Common Mistake: Confusing Maven Deploy Plugin with Central Publishing

A POM declares `distributionManagement` as:

```xml
<distributionManagement>
  <repository>
    <id>nexus-internal-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-internal-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

With **internal Nexus** credentials in Maven settings and Maven Deploy Plugin, running:

```bash
mvn -B clean deploy
```

pushes artifacts to the Hosted repo chosen by version. Once `com.acme.internal:payment-sdk:2.4.0` is written to `maven-releases`, company developers can download it via `maven-public` **if** the Group includes that Hosted repo and read roles permit.

**What the command above does NOT do:**

- Does not register or verify namespace `com.acme.internal` on Central Portal.
- Does not create a **Central user token** or publisher permissions.
- Does not add license/SCM/developer metadata required by Central.
- Does not automatically produce sources, Javadoc, GPG signatures, or a Central-compliant bundle.
- Does not upload a deployment to Central Portal; there is no `VALIDATED`/`PUBLISHED` lifecycle.

**Maven Central** also hosts libraries using GAV coordinates and Maven repository layout, yet **matching GAV structures never sync data between two repositories**. `mavenCentral()` in Gradle or default Maven Central cannot find an artifact living only inside a private Nexus Hosted repo.

## 5. When to Choose Internal Nexus vs. Central

| Need | Right target | Rationale |
|---|---|---|
| Private library with proprietary company APIs or contracts | **Internal Nexus Hosted** | Keeps access and data within approved boundaries |
| Frequent daily snapshot builds for internal services | **Internal Nexus Hosted snapshots** | Enables flexible dev iteration and cleanup |
| Cache Maven Central to accelerate and govern dependencies | **Nexus Proxy** pointing to Central, read via Group | Upstream caching, **not publishing** |
| Public SDK cleared for external distribution | **Maven Central Portal** after legal/security review | External users can resolve GAV without VPN/Nexus credentials |
| Trial SDK build not yet cleared for public release | Nexus staging or appropriate test deployment flow | Avoids accidentally leaking unapproved artifacts publicly |
| Docker images or npm packages | Corresponding format repository or public registry | Maven Central is **not** an npm or Docker registry |

Capture this decision in the product's **release policy**. An open-source SDK may use **both**: publish internally for QA first, then release publicly via Portal so only org-approved builds go to Central.

## 6. Prerequisites Before Publishing to Maven Central

### 6.1. Account, Organization, and Namespace

Publishers must create or join an organization on [Central Portal](https://central.sonatype.com/), hold permissions on the namespace, and **verify namespace ownership**. In Maven, namespaces tie to `groupId` or an owning domain scope such as `com.acme.sdk`. Portal supports verification methods matching namespace type, such as **DNS** checks or source/hosting ownership per documentation.

> Having a Maven repository `com.acme.sdk` in internal Nexus **does not prove** the organization owns `com.acme.sdk` on Central. Nor may you pick someone else's domain/namespace to publish public artifacts.

Administrative steps:

1. Identify the product and **GAV** to be published publicly.
2. Confirm the organization and namespace owner on Portal.
3. Complete [Register a Namespace](https://central.sonatype.org/register/namespace/) and retain evidence of verified status.
4. Grant namespace publish permissions to the right humans/bot accounts.
5. Generate a **Portal user token** for automation and store it safely in the CI secret store.
6. Review **current terms, publisher tiers, and quotas** before running high-volume or commercial releases.

**2026 policy update:** [Maven Central Publishing Limits](https://central.sonatype.org/publish/maven-central-publishing-limits/) announces usage limits and Publisher Pro requirements for certain commercial activities effective **2026-10-01**, alongside quota policies. Do not assume every corporate account qualifies for free tier; check organization status, approved exemptions/adjustments, and current terms. These are **Central publishing terms**, not paid requirements for running your own self-hosted Nexus.

### 6.2. Coordinates, Version, and POM Metadata

A **release** has coordinates:

```text
groupId:    com.acme.sdk
artifactId: payment-client
version:    1.0.0
```

Do not use `1.0.0-SNAPSHOT` as a **final release** on Central: snapshots use a separate mechanism. Public POMs need minimal traceability fields like:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.sdk</groupId>
  <artifactId>payment-client</artifactId>
  <version>1.0.0</version>
  <packaging>jar</packaging>

  <name>Payment Client SDK</name>
  <description>Example SDK for payment service integration.</description>
  <url>https://github.com/example-org/payment-client</url>

  <licenses>
    <license>
      <name>Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
  </licenses>
  <developers>
    <developer>
      <name>Example SDK Team</name>
      <organization>Example Organization</organization>
    </developer>
  </developers>
  <scm>
    <connection>scm:git:https://github.com/example-org/payment-client.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/example-org/payment-client.git</developerConnection>
    <url>https://github.com/example-org/payment-client</url>
  </scm>
</project>
```

**All names/URLs/licenses in this example are synthetic**, not legal advice for any project. Declare only distribution licenses the organization is **actually authorized to grant**; public POMs must never embed private internal repo links exposing secrets or unauthorized personal accounts. Check parent POMs/BOMs and the dependency graph so external consumers can resolve everything without a VPN.

Per [Central Publishing Requirements](https://central.sonatype.org/publish/requirements/), beyond GAV you need `name`, `description`, `url`, `licenses`, `developers`, and `scm`; an internal publish with only GAV and JAR accepted by Nexus **is not guaranteed to pass Central validation**.

### 6.3. Required Accompanying Files

For a `packaging=jar` library, typical files include:

```text
payment-client-1.0.0.pom
payment-client-1.0.0.jar
payment-client-1.0.0-sources.jar
payment-client-1.0.0-javadoc.jar
payment-client-1.0.0.pom.asc
payment-client-1.0.0.jar.asc
payment-client-1.0.0-sources.jar.asc
payment-client-1.0.0-javadoc.jar.asc
<required checksums for each file per specification>
```

Central requires **sources and Javadoc JARs for projects whose packaging is not `pom`**. Central docs allow *placeholder JARs* in special cases where sources/Javadoc cannot be provided, yet that is a validation workaround—**not** good practice when a public SDK can generate real docs. Use placeholders only if policy permits, with clear justification and non-misleading content.

Central also requires **detached GPG/PGP `.asc` signatures** for published files and checksums. Requirements specify `.md5`/`.sha1` as mandatory checksums, with `.sha256`/`.sha512` supported; **Central Publishing Maven Plugin can generate checksums automatically**. Note that SHA-1/MD5 for repository compatibility **should not serve as your sole security baseline**; CI should still record SHA-256 and provenance independently.

**Signatures are not generated automatically simply by uploading to Nexus Hosted.** GPG keys, passphrases, ownership, and signing must be managed under your public release workflow; never commit private keys or passphrases to POM/Git. See [GPG for Central](https://central.sonatype.org/publish/requirements/gpg/).

## 7. Publishing Workflow via Central Publisher Portal

A modern workflow has distinct stages:

```mermaid
flowchart TD
    A["Publisher owns verified namespace"] --> B["Build, test, produce POM/JAR/sources/Javadoc"]
    B --> C["GPG sign and verify metadata"]
    C --> D["Assemble bundle with Maven repository layout"]
    D --> E["Upload via Central Portal/Plugin/API"]
    E --> F["Portal validates deployment"]
    F --> G{"Validation passed?"}
    G -->|No| H["FAILED: fix bundle and upload new deployment"]
    G -->|Yes| I["VALIDATED"]
    I --> J{"autoPublish?"}
    J -->|No| K["Authorized user clicks Publish"]
    J -->|Yes| L["Portal begins publishing"]
    K --> L
    L --> M["PUBLISHED on Maven Central"]
    M --> N["Consumer tests public download"]
```

Central Portal supports uploading via **Central Publishing Maven Plugin**, **Publisher API**, or **custom-built bundles**. These are simply different channels feeding **the same validation/publish pipeline**, never an invitation to arbitrarily PUT JARs onto download URL `repo1.maven.org`.

### 7.1. States to Distinguish

| Portal status | Meaning | Can CI treat public release as complete? |
|---|---|---|
| `PENDING` | Bundle received, queued for processing | **No** |
| `VALIDATING` | Running validation rules | **No** |
| `FAILED` | Bundle failed validation or publishing errored | **No**; read errors, fix, and re-upload |
| `VALIDATED` | Passed checks, **not necessarily public yet** | **No**, when using manual publish |
| `PUBLISHING` | Portal transferring content to Central | **Not yet**; continue monitoring |
| `PUBLISHED` | Portal confirmed published to Maven Central | Publisher step complete; still run public download smoke test |

These are the states in Central Portal's [Publisher API](https://central.sonatype.org/publish/publish-portal-api/). **Never equate `mvn deploy` printing `BUILD SUCCESS` with `PUBLISHED`.** When configured to upload/validate and await human approval, Maven can exit cleanly while the artifact is still not publicly released.

### 7.2. Manual Publish vs. `autoPublish`

**Manual publish** suits projects needing legal/release-note sign-off, bundle inspection, or reviewing validation results before going public. **Auto publish** suits pipelines where all required gates are already automated; once validated, Portal publishes automatically.

| Setting | When validation passes | Next action |
|---|---|---|
| `autoPublish=false` (current plugin default) | Deployment pauses at `VALIDATED` | Authorized user clicks **Publish** in Portal or calls API |
| `autoPublish=true` | Portal proceeds to publish | CI should wait for `PUBLISHED` and verify public resolution |
| `autoPublish=true` and `waitUntil=published` | Maven plugin waits until Portal confirms published status | Check exit code, deployment ID, and public URL |

`waitUntil=validated` is the default in current plugin docs. Waiting only until validated leaves **manual approval** pending—or even with `autoPublish` enabled, publishing may still be in flight when the command exits. Never conflate polling timeouts, network errors, and validation failures as the same root cause.

## 8. Example Maven Central Publishing Plugin Configuration

Official docs [Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) cover **`org.sonatype.central:central-publishing-maven-plugin`**.

Example configuration placed in the POM **for the Central publishing flow**:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.sonatype.central</groupId>
      <artifactId>central-publishing-maven-plugin</artifactId>
      <version>0.12.0</version>
      <extensions>true</extensions>
      <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
      </configuration>
    </plugin>
  </plugins>
</build>
```

**`0.12.0`** was the version released on **2026-10-13** in plugin release notes at time of writing. This is an illustrative config, not a mandate to upgrade blindly. Before adopting, verify Maven version, plugin compatibility, artifact trust policies, and latest docs. The plugin notes specific Maven 4 compatibility issues; do not assume every Maven generation is supported.

`<extensions>true</extensions>` hooks the plugin into the Maven `deploy` lifecycle to assemble bundles for Central. **The plugin does not satisfy all prerequisites on its own**; sources JAR, Javadoc JAR, POM metadata, and GPG signatures still require proper build/config. Checksums can be auto-generated by the plugin during bundling.

### 8.1. Central Token in Maven Settings

Central Portal generates a **user token** consisting of token username and token password. Configure server ID **`central`** matching `publishingServerId`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>central</id>
      <username>${env.CENTRAL_TOKEN_USER}</username>
      <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

This is **Maven's environment-variable interpolation syntax**, never a place for real secrets in Git. Supply both variables from a vault/CI secrets, restrict read access to release jobs, and ensure passwords never surface in `set -x`, command lines, build logs, artifacts, or public build scans. Central tokens are **distinct** from internal Nexus Hosted credentials; never share or copy tokens across the two systems.

In an approved CI job, a command such as:

```bash
mvn -B -s ./ci-settings.xml clean deploy
```

assembles and uploads the bundle via the configured plugin. Do not run real uploads before public-target approval; with `autoPublish=false`, record the **deployment ID** and proceed to review/Publish. Newer plugin releases with `skipUpload=true` can **build the bundle locally** for inspection without uploading, though always verify flag semantics for your version.

### 8.2. Build and Attach Sources/Javadoc Before Upload

Example Maven plugin config in the producer:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-source-plugin</artifactId>
  <version>3.4.0</version>
  <executions>
    <execution>
      <id>attach-sources</id>
      <phase>verify</phase>
      <goals><goal>jar-no-fork</goal></goals>
    </execution>
  </executions>
</plugin>

<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-javadoc-plugin</artifactId>
  <version>3.12.0</version>
  <executions>
    <execution>
      <id>attach-javadoc</id>
      <phase>verify</phase>
      <goals><goal>jar</goal></goals>
    </execution>
  </executions>
</plugin>
```

Both `<plugin>` blocks are **fragments to place inside `build/plugins`**, not standalone POMs. Teams must add valid **GPG signing** config (e.g., an org-approved Maven GPG Plugin bound to an appropriate phase) and verify every `.asc` file. Never assume the Central Publishing Plugin signs artifacts for the publisher.

Example post-build inventory:

```text
payment-client-1.0.0.pom
payment-client-1.0.0.jar
payment-client-1.0.0-sources.jar
payment-client-1.0.0-javadoc.jar
payment-client-1.0.0.pom.asc
payment-client-1.0.0.jar.asc
payment-client-1.0.0-sources.jar.asc
payment-client-1.0.0-javadoc.jar.asc
```

**Never hardcode passphrases/keys** in `pom.xml`. Use CI secret integration and approved key management; restrict logs, harden runners, and rotate keys on incidents. Verify signatures against **actual file bytes**, not just counting `.asc` extensions.

## 9. Bundle Upload and Publisher API: Not the Nexus REST API

For Maven Central, bundles package files following **Maven Repository Layout** inside a ZIP:

```text
central-bundle.zip
└── com/
    └── acme/
        └── sdk/
            └── payment-client/
                └── 1.0.0/
                    ├── payment-client-1.0.0.pom
                    ├── payment-client-1.0.0.jar
                    ├── payment-client-1.0.0-sources.jar
                    ├── payment-client-1.0.0-javadoc.jar
                    ├── payment-client-1.0.0.pom.asc
                    ├── payment-client-1.0.0.jar.asc
                    ├── payment-client-1.0.0-sources.jar.asc
                    ├── payment-client-1.0.0-javadoc.jar.asc
                    └── ... checksum files ...
```

Reference: [Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/). **The ZIP must contain the exact internal directory layout**; zipping a `target/` folder with arbitrary filenames without Maven layout will not yield a valid release.

Common actions in the Publisher API:

| Action | Meaning | Difference from self-hosted Nexus |
|---|---|---|
| `upload` | Accepts a bundle and creates a deployment | Not a PUT of a JAR to `/repository/maven-releases/...` |
| `status` | Queries status by deployment ID | Not Nexus Search API listing components |
| `publish` | Releases a `VALIDATED` deployment | Not adding a Group member or enabling a Hosted repo |
| `drop` | Discards an unpublished deployment per supported flow | Not deleting a publicly published version on Maven Central |

Check [Publisher API](https://central.sonatype.org/publish/publish-portal-api/) for exact **HTTP methods, URLs, query parameters, and auth token headers**. Never point `/service/rest/v1/components` or `/service/rest/v1/search/assets` from internal Nexus at public Central: those are management APIs for a **different product**.

API uploads normally require passing the **Portal user token** in a specified auth header. When automating, construct headers via libraries/secret managers without printing values in logs. Avoid embedding literal Basic/Bearer tokens on command lines where process lists or tracing could expose them.

### 9.1. Why Not Configure "Nexus Proxy → Maven Central" to Publish Upstream?

Nexus Maven Proxies **fetch/cache from upstream**; they are not reverse-write channels to Maven Central. Maven Groups aggregate read URLs. Neither repository type handles namespace verification, GPG signing, or Portal validation. Publishing publicly requires explicitly triggering the **Central release branch**.

### 9.2. OSSRH Compatibility Service and Gradle

**OSSRH shut down on 2025-06-30.** Central offers an **OSSRH Staging API compatibility service** to aid migration of older tools, yet that is a **Portal endpoint/compatibility layer**, not legacy OSSRH and not your internal Nexus Hosted repo.

For **Gradle**, [Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/) noted at time of writing that **Sonatype provides no official Gradle plugin for Central Portal**. Options include community plugins, **JReleaser**, the OSSRH compatibility service, or assembling/uploading bundles; each carries distinct configurations and limitations requiring careful review. **Gradle `maven-publish` pointing to internal Nexus Hosted never becomes a Central publisher on its own.**

Migration note: the legacy `nexus-staging-maven-plugin` and guides calling `nexus-staging:release` were built for OSSRH/Nexus 2 and may not work unmodified with Portal. Follow current migration docs, new user tokens, and new endpoints.

## 10. Distinguishing Releases from SNAPSHOTs in Central and Nexus

| Item | Private Nexus Hosted | Central Portal / Maven Central |
|---|---|---|
| `1.0.0` release | Can enforce no-redeploy and custom retention | `PUBLISHED` builds are **immutable**, cannot be arbitrarily edited/deleted |
| `1.1.0-SNAPSHOT` | Can publish repeatedly to Hosted snapshots | Separate snapshots service, **not identical to public release terms** |
| Metadata | Nexus generates/serves Maven metadata per Hosted/Proxy | Snapshot metadata follows Portal's snapshot flow |
| Cleanup | Managed by ops team | Snapshots follow Central-managed retention |
| Pre-public testing | Internal Hosted staging, consumer tests | Portal supports testing validated deployments before publishing |

Per [Central Portal SNAPSHOTs](https://central.sonatype.org/publish/publish-portal-snapshots/), `-SNAPSHOT` versions bypass release validation and follow time-limited retention (current docs state **90 days**). Snapshot publishing must be **enabled per namespace**. Central Publishing Maven Plugin **0.7.0+** supports snapshots and respects separate snapshot `distributionManagement` configs. **Never confuse a snapshot sitting in Nexus Hosted with a snapshot uploaded to Central.**

**Release version rule:** once `1.0.0` is public, treat it as immutable. For bug fixes, publish `1.0.1` or the next version per versioning rules. Never delete/re-upload `1.0.0` just because the pipeline noticed a missing file post-release; use Central-supported remediation in exceptional cases.

## 11. Separating Two Pipelines Even on a Shared Codebase

A safe CI/CD model:

| Stage | Internal | Public |
|---|---|---|
| Build/test | Build from verified commit/tag; unit/integration tests | Controlled artifact reuse or reproducible rebuild |
| Artifact prep | POM/JAR and files per enterprise policy | Public POM metadata, sources, Javadoc, signatures, and checksums per Central |
| Security/legal checks | SAST/SCA, dependency licenses, secrets against internal rules | **Public-clearance checks** on source/Javadoc, licenses, dependencies, APIs |
| Upload target | Internal Nexus Maven Hosted | Central Portal via Maven plugin/API/bundle |
| Credentials | Nexus service account scoped to Hosted only | Portal token scoped to namespace, release only |
| Approval workflow | Internal change approval and release gates | Central validation and manual/auto publish per policy |
| Verification | Search/Get Hosted + Maven consumer via Group | `PUBLISHED` and Maven consumer resolving from public Central URL |
| Data retention | Nexus cleanup/retention/backups | Central's public storage and immutability rules |

**Separate secrets:** restrict Central tokens and GPG private keys to public-release jobs with branch/tag protections, manual approvals where needed, isolated runners, and least-privilege accounts. Never grant Central tokens to arbitrary pull request jobs or share secrets with Nexus service accounts.

### 11.1. Recommended Flow for an SDK with Both Internal and Public Releases

1. **Build candidate:** build binaries from commit/tag, record SHA-256 and build provenance; run tests.
2. **Internal publish:** push candidate to Nexus Hosted staging/internal; QA and consumers test via Group.
3. **Public readiness review:** verify verified namespace, public metadata, license, sources/Javadoc, and signatures; audit against leaking private APIs/secrets.
4. **Central bundle:** assemble bundle with supported tooling and upload using Portal token.
5. **Validation:** resolve `FAILED` errors if any; go public only once `VALIDATED` and approved.
6. **Publish:** manual/auto publish; record **deployment ID** and final status.
7. **Public verification:** verify the Maven Central URL from a client using no Nexus secrets.
8. **Handover:** archive GAV, SHA-256, CI build ID, release notes, published version, and approvals.

**Byte-consistency note:** if the Central flow rebuilds from source instead of reusing the exact QA-tested binary from Nexus, checksums may diverge due to non-reproducible builds. Use a **checksummed artifact manifest** tracking exactly which binaries were tested and which entered the Central bundle. Never assign the same public version to two differing binaries without a clear source-of-truth decision.

### 11.2. Risk of Sharing the Same GAV Across Both Repositories

Suppose `com.acme.sdk:payment-client:1.0.0` exists in both Nexus Hosted and Maven Central with differing JAR checksums. A consumer reading from a Group containing Hosted and Central Proxy may resolve a different binary than an external Central consumer, depending on Group member order/cache. This is a **provenance and reproducibility defect**, not a missing-dependency error.

If the same GAV must exist in both locations, **keep bytes identical and verify checksums**; otherwise adjust versioning/namespaces or consumption topology. Configure Group member ordering, publish permissions, and release immutability, and watch for **dependency confusion** risks across proxies and internal repos.

## 12. Confirming the Release Actually Exists on Maven Central

After Portal reports `PUBLISHED`, verify using the **public URL**:

```text
https://repo.maven.apache.org/maven2/com/acme/sdk/payment-client/1.0.0/payment-client-1.0.0.pom
```

The path above is an **example**; it returns `200` only after that release is published. Do not check via a Nexus Group first when proving public availability, because the Group can return the internal copy even before Central publishes.

With a known real URL, test:

```bash
CENTRAL_POM='https://repo.maven.apache.org/maven2/com/acme/sdk/payment-client/1.0.0/payment-client-1.0.0.pom'
curl --fail --location --silent --show-error \
  --output payment-client-1.0.0.pom \
  --write-out 'HTTP=%{http_code}\n' \
  "$CENTRAL_POM"
```

Once published, test a Maven consumer **with a fresh local repository** pointing to public Central, ensuring no accidental internal Nexus mirror interferes. When CDN/caches/indexes do not update instantly, distinguish propagation delay from validation failure by checking **Portal status** and direct URLs. Never guess fixed propagation SLAs without evidence.

**Better than `curl -I`:** GET `.pom`, `.jar`, `-sources.jar`, and `-javadoc.jar`, comparing checksums against the approved manifest. Inspect the dependency graph in case the public POM references private parents/dependencies unreachable externally.

## 13. Typical Misconceptions and Diagnostics

| Symptom | False inference | Check or fix |
|---|---|---|
| `mvn deploy` to `maven-releases` succeeded | "It is on Maven Central" | Check `distributionManagement`, Hosted URL, and **Portal deployment ID/status** |
| `com.acme.sdk` exists in Nexus Hosted | "We own the Central namespace" | Verify `verified namespace` in Central Portal |
| Maven Central returns `404` | "Nexus Proxy hasn't synced yet" | Check if a **Central release is PUBLISHED** and GAV/path match; never use Group as proof |
| Portal shows `VALIDATED` | "Library is public" | Needs manual Publish if `autoPublish=false`; track until `PUBLISHED` |
| Central validation reports missing metadata | "JAR built wrong" | Check POM `name/description/url/licenses/developers/scm` and namespace |
| Central reports missing `sources.jar` or `javadoc.jar` | "Nexus deleted attached artifacts" | Check Maven Source/Javadoc Plugins **before** Portal upload, and bundle contents |
| Central reports missing/bad signatures | "Just add checksums" | Verify GPG `.asc` on exact bytes, key, and signing phase |
| Bundle upload succeeded, then `FAILED` | "Good network means release done" | Read **validation results**, fix bundle, upload new deployment |
| Central rejects already-published version | "Just enable redeploy like Nexus" | Central releases are **immutable**; bump version or follow remediation |
| Legacy `nexus-staging` plugin fails | "Temporary OSSRH outage" | OSSRH sunsetted; migrate to Central Publishing Maven Plugin/Portal/compatibility service per docs |
| Gradle `maven-publish` pushed to Nexus Hosted | "Equivalent to Central Portal" | Build dedicated Central publish (bundle/API/JReleaser/compatibility) |
| Source/Javadoc bundle contains private APIs | "GPG signature makes publishing safe" | Signatures protect integrity, **not** content/legal review |
| Internal consumers see right GAV, external sees another | "Central cache is lagging" | Compare Hosted vs. Central SHA-256 and Group member order |
| Public POM reachable, Maven resolve fails | "Central saved corrupt JAR" | Check public reachability of parent/BOM/dependencies and coordinates |
| Central publisher uses internal Nexus token | "Both are Sonatype so it works" | Separate auth systems; issue a dedicated Portal user token |
| Release throttled by quota | "Publish plugin broke" | Check **Usage Center**, publisher tier, quotas, and active policies |

### Classifying Failures by Workflow Step

**Pre-upload:** missing namespace/role, POM metadata, sources/Javadoc, signatures, or release terms. **During upload:** wrong credentials/HTTP/network/bundle size/layout. **During validation:** bundle fails Central requirements. **During publish:** pending manual approval, quota, or `PUBLISHING` still in progress. **Post-publish:** propagation delay, wrong URL/GAV, unresolvable public POM dependencies.

Log **release tag, CI job ID, GAV, namespace, deployment ID, Portal status, validation results, timestamp, and SHA-256**, never tokens, GPG private keys/passphrases, or `Authorization` headers. For public Maven Central, deployment IDs belong to Portal; for internal Nexus, repository names and component IDs are separate administrative data.

## 14. Establishing One Source of Truth and Release Gates

Before publishing publicly, explicitly define the **release candidate source of truth**:

- **Source code:** approved Git commit/tag immutable throughout release.
- **Artifacts:** bundle/binaries produced by trusted CI with SHA-256 checksums saved pre-upload.
- **Metadata:** reviewed GAV, packaging, dependencies, licenses/SCM, and public descriptions.
- **Permissions:** who may publish to internal Nexus vs. submit/Publish on Portal—never sharing tokens.
- **Status:** internal Nexus Hosted `uploaded` and Central Portal `PUBLISHED` are **two independent outcomes**.

### Gate Matrix

| Gate | Before internal publish | Before Central upload | Before Central Publish | After public release |
|---|:---:|:---:|:---:|:---:|
| Build/test passed | ✓ | ✓ | Check same candidate | Consumer smoke test |
| Consistent GAV & checksum | ✓ | ✓ | ✓ | Reconcile with Central |
| Nexus Hosted permissions | ✓ | Not decisive | Not decisive | Not decisive |
| Central namespace verified | Optional | **✓** | ✓ | Monitor long-term ownership |
| Public license/SCM/developers | Per internal policy | **✓** | ✓ | Verify public POM |
| Sources/Javadoc & signatures | Per internal policy | **✓** | ✓ | Verify public assets |
| CI token/GPG key protected | ✓ | **✓** | ✓ | Audit/rotation |
| Passed Central validation | N/A | Post-upload | **✓** | Archive record |
| Legal/security release approval | Per org | ✓ | **✓** | Archive evidence |
| Status `PUBLISHED` | N/A | N/A | Post-Publish | **✓** |

**Manual publish** does not make a pipeline less automated; it is an intentional decision gate. Projects can turn on `autoPublish` once all internal checks, signing, and reviews are automated. For widely consumed libraries, confirming **`PUBLISHED`** is a far better completion criterion than `BUILD SUCCESS` on the upload step alone.

## 15. Scenario Practice: Library Is in Nexus, Not Yet on Central

**Context:** An organization owns SDK `com.acme.sdk:payment-client:1.0.0`. Jenkins ran `mvn deploy` successfully and employees download it via:

```text
https://nexus.example.internal/repository/maven-public/
```

However, external consumers using default Maven Central cannot download:

```text
com.acme.sdk:payment-client:1.0.0
```

In Jenkins, `distributionManagement` points to internal `maven-releases`; the artifact has POM and JAR, without sources/Javadoc or signatures. The dev team concludes: "Just enable anonymous access on Nexus or add Maven Central Proxy to the Group so outsiders can download it."

### Task A — Refute the Misconception

1. Explain why enabling anonymous access on Nexus **does not turn the artifact into a Maven Central release**.
2. Explain why adding Central Proxy to the Group only supports **reading from Central**, not publishing upstream.
3. Separate **`internal publish`** and **`public Central publish`**, stating endpoints, credentials, and success criteria.
4. Identify what evidence proves the library exists in Nexus yet is **not necessarily** on Maven Central.

### Task B — List Public Release Prerequisites

Complete the checklist:

| Prerequisite | Data to verify | Example status |
|---|---|---|
| Org approved SDK for public release | Release approval, license, and data classification | Unverified |
| Namespace `com.acme.sdk` | Registered and verified on Portal | Unverified |
| Portal publisher access | Permissions and secure user token | Unconfigured |
| Public POM | GAV, name, description, URL, license, developers, SCM | Incomplete |
| Sources/Javadoc | Built and attached by producer | Missing |
| GPG signatures | `.asc` for all publishable files | Missing |
| Bundle/layout & checksums | Valid Maven layout | Not generated |
| Validation | `VALIDATED`, zero errors | Not run |
| Publish | `PUBLISHED` | Not run |
| Public smoke test | Maven resolves from Central, SHA-256 matches | Not run |

### Task C — Design Two Pipelines

**Internal pipeline:** compile/test → package → publish Maven Hosted → verify checksum/roles → consume via Nexus Group → retention/backup.

**Public pipeline:** verify tag/approval → namespace/token/publisher tier → metadata + sources/Javadoc + signatures → build/upload Central bundle → validation → Publish → verify Central URL.

Describe how to **lock the release tag** and **store checksums** so the two pipelines never accidentally publish two different binaries under the same GAV.

### Task D — Interpret Status

Suppose after `mvn deploy` the Central plugin prints:

```text
Uploaded bundle successfully.
Deployment validated.
Manual publishing required.
BUILD SUCCESS
```

1. What is the most likely current status? (**`VALIDATED`**)
2. Is it publicly released yet? (**No**)
3. Who/what can proceed? (Authorized publisher clicks **Publish** in Portal/API)
4. What evidence is needed before closing the release ticket? (`PUBLISHED`, GAV, deployment ID, public download test)

### Suggested Answers

- Nexus Hosted and Maven Central do not sync automatically. With only an internal deploy, external consumers cannot download via Central URLs.
- **Namespace ownership**, **public metadata**, **sources/Javadoc**, **GPG signatures**, and **validation/publish** are required.
- Internal Nexus tokens cannot substitute for Portal tokens; separate owners and secrets.
- `BUILD SUCCESS` at upload/validation is insufficient, especially with `autoPublish=false`.
- Once publicly released, never overwrite `1.0.0`; fix bugs with a new version or an approved remediation process.

**Pass criterion:** the team pinpoints **exactly which steps are missing**, avoids opening anonymous access broadly to "solve" public release, and proposes a gated workflow with proper auth and completion evidence.

## 16. Sample Publish Decision Record

| Field | Value to record |
|---|---|
| Product/release target | SDK or library cleared by org for publication |
| GAV/packaging | `com.acme.sdk:payment-client:1.0.0` / `jar` |
| CI build/tag/commit | Build ID, protected tag, Git SHA |
| Target decision | Internal only / Central public / Both |
| Nexus Hosted | Repo name, publish rights, internal test URL |
| Nexus Group | Internal consumer endpoint, members, and roles |
| Central organization/namespace | Org name, verified namespace |
| Central publisher token | Secret reference ID, owner; **never record token** |
| Publisher tier/quota | Usage Center and applicable terms checked |
| Public POM review | License, URL, developers, SCM, dependencies |
| Attached assets/signing | JAR, POM, sources, Javadoc, signatures, and checksums |
| Build artifact hashes | SHA-256 of QA artifact and Central bundle |
| Portal deployment ID | ID returned upon upload |
| Portal status | VALIDATED / PUBLISHING / PUBLISHED / FAILED |
| Manual approval | Approver, timestamp, ticket |
| Public smoke test | Direct Central URL, HTTP status, checksum/consumer |
| Conclusion | PASS / BLOCKED / NEEDS_VERIFICATION |

### Pre-Release Checklist for Maven Central

- [ ] Confirm product is cleared for public distribution; never make private artifacts public just to fix a dependency error.
- [ ] Understand internal Nexus Hosted, Nexus Proxy/Group, and Central Portal are distinct roles.
- [ ] Verified namespace and authorized publisher exist; GAV matches namespace.
- [ ] Reviewed current terms, tiers/quotas, and commercial requirements for the organization.
- [ ] POM includes complete metadata, license, developers, SCM, URL, and externally resolvable dependency graph.
- [ ] POM/JAR plus sources/Javadoc present per packaging rules; no sensitive docs leaked.
- [ ] Valid GPG/PGP signatures and checksums present, with an independent release manifest stored.
- [ ] Use Portal user token only in public release jobs; keep Nexus credentials separate.
- [ ] Use Central Publishing Maven Plugin/Portal Publisher API/supported bundles; never upload to download URLs.
- [ ] Understand `VALIDATED` differs from `PUBLISHED`, plus manual/auto publish policies.
- [ ] Preserved build provenance, immutable GAV/version, and exact candidate checksums.
- [ ] Post-publish, test downloading via **direct** Central URL, never using Nexus Group as public proof.
- [ ] Recorded deployment ID, status, public test, approvals, and release notes.
- [ ] Plan exists to publish a patch version rather than trying to overwrite a public release.

## 17. Official Resources for Tracking Changes

Maven Central and Publisher Portal sources:

1. [Register to Publish via Central Portal](https://central.sonatype.org/register/central-portal/): accounts, organizations, and registration requirements.
2. [Register a Namespace](https://central.sonatype.org/register/namespace/): selecting and verifying namespaces; differs from creating an internal Maven repo.
3. [Central Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM metadata, sources/Javadoc, GPG signatures, and checksums.
4. [Publishing with Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): `central-publishing-maven-plugin`, user tokens, `autoPublish`, `waitUntil`, and release notes.
5. [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, manual publishing, statuses, and sync process.
6. [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload, status, publish/drop, and supported endpoints.
7. [Upload a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): Maven repository layout inside bundles and archive rules.
8. [Publishing with Gradle](https://central.sonatype.org/publish/publish-portal-gradle/): Gradle/JReleaser/compatibility service options.
9. [Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): Portal-specific snapshots and retention.
10. [OSSRH Sunset](https://central.sonatype.org/publish/publish-maven/): OSSRH shutdown date and migration paths.
11. [Maven Central Publishing Limits](https://central.sonatype.org/publish/maven-central-publishing-limits/): publisher tiers, quotas, and current commercial terms.

Nexus administration and Maven sources:

12. [Sonatype Nexus Repository — Repository Types](https://help.sonatype.com/en/repository-types.html): Hosted, Proxy, Group, and enterprise roles.
13. [Sonatype Nexus Repository — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven Hosted/release/snapshot and management.
14. [Apache Maven — Distribution Management](https://maven.apache.org/pom.html#distribution-management): `distributionManagement` and repository/snapshotRepository differences.

**Takeaway:** **Successfully publishing to internal Nexus Maven Hosted does not mean publishing to Maven Central.** Maven Central requires dedicated publishers/namespaces, bundles passing metadata and signing rules, uploading through Central Portal, and reaching final status **`PUBLISHED`**. Cleanly separating the two pipelines, two credential sets, security/legal gates, and public-URL verification evidence ensures organizations distribute artifacts to the right audience, avoid internal code leaks, and maintain release traceability.
