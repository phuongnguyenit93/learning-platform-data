# Roadmap from Your First Maven Repository to a Shared Artifact Service

## 1. Starting Point: Why Do You Need an Artifact Service?

In a small Java project, a team might run Maven, produce a JAR file, and hand it directly to another team. This approach quickly causes problems: nobody knows which JAR version is running, releases cannot be reproduced, builds depend on Internet connectivity, upload permissions are hard to control, and there is nowhere to keep verified builds. When multiple applications share libraries, an **artifact repository** becomes a shared infrastructure component of the build and release process.

**Sonatype Nexus Repository** solves that problem by storing, distributing, and controlling software packages in formats development tools already understand—starting with Maven, then optionally expanding to npm and Docker/OCI. Nexus does not compile source code in place of CI, nor does it replace Git: Git manages source code, CI builds artifacts, Nexus manages build outputs, and deployment systems pull the exact approved artifacts.

The goal of this lesson is to go from **a working Maven repository** to **a multi-team shared artifact service** with security, stability, recoverability, and clear operational rules.

After this lesson, learners will be able to:

- Distinguish **hosted**, **proxy**, and **group** repositories in Nexus Repository 3 and know when to use each type.
- Configure Maven to download dependencies through Nexus and publish JARs into the appropriate releases/snapshots repositories.
- Design a roadmap to bring CI/CD, access control, retention, and backups into a shared service.
- Recognize common operational deviations, verify them with evidence, and troubleshoot in a logical order.

## 2. Target Architecture and Design Principles

### 2.1. Artifacts and Maven Coordinates

A Maven artifact is normally identified by the coordinate tuple **groupId:artifactId:version**. For example:

~~~text
com.example.platform:billing-client:1.4.0
com.example.platform:billing-client:1.5.0-SNAPSHOT
~~~

Version `1.4.0` is a stable release; versions ending in `-SNAPSHOT` serve the development loop. Besides the JAR file, Maven typically requires a POM file, metadata, checksums, and optionally sources or Javadoc. Simply copying a standalone JAR into a shared folder does not create a proper Maven repository.

A shared artifact needs at minimum: unique coordinates, re-downloadable content, build provenance, versioning, trust status, and a retention policy. **Never overwriting a published release** is a critical rule: the same version coordinates must resolve to the same content over time.

### 2.2. Three Repository Types

| Repository type | Role | Examples |
| --- | --- | --- |
| **Hosted** | Nexus stores artifacts published by the organization | maven-releases, maven-snapshots, npm-hosted, docker-hosted |
| **Proxy** | Nexus fetches and caches artifacts from upstream on demand | maven-central, npm-proxy, docker-hub-proxy |
| **Group** | Provides a single unified read URL across multiple hosted/proxy repos of the same format | maven-public, npm-group, docker-group |

A group is a **read point**, not a destination for Maven `deploy` or Docker `push` directly. Pipelines must publish to the appropriate **hosted repository**. A group only combines members of the same format, and member ordering can affect artifact selection when duplicates exist.

~~~mermaid
flowchart LR
  Dev["Developers / CI"] -->|"Resolve dependencies"| G["maven-public (group)"]
  G --> R["maven-releases (hosted)"]
  G --> S["maven-snapshots (hosted)"]
  G --> P["maven-central (proxy)"]
  P --> C["Maven Central (upstream)"]
  CI["CI publish"] -->|"Release"| R
  CI -->|"Snapshot"| S
  App["CI/CD or other apps"] -->|"Resolve selected version"| G
~~~

In this example, application teams only need to know the `maven-public` URL to download dependencies; only release pipelines need to know the `maven-releases` and `maven-snapshots` URLs.

### 2.3. Responsibility Boundaries

| Component | Primary responsibility |
| --- | --- |
| Git | Stores source code, change history, release tags |
| Build tools (Maven/npm/Docker) | Builds and packages artifacts |
| CI/CD | Runs tests, assigns versions, publishes, and records build evidence |
| Nexus | Stores, distributes, caches, enforces permissions, and applies repository policies |
| Runtime/deployment | Runs the exact selected artifact version |

Nexus does not automatically guarantee a package is safe. Vulnerability scanning, SBOMs, artifact signing, approvals, and blocking non-compliant packages must be designed as separate controls; built-in integration options depend on version, licensing, and tools in use.

## 3. Milestone-Based Implementation Roadmap

A practical roadmap can be divided into five phases. Each phase has **verifiable outputs**, rather than counting completion as simply opening the Nexus UI.

| Phase | Tasks | Completion criteria |
| --- | --- | --- |
| **0. Identify needs** | Identify consuming teams, package formats, build cadence, retention needs, network model | Producer/consumer inventory and standards for coordinates, versions, and URLs |
| **1. First Maven setup** | Create hosted releases/snapshots, Maven Central proxy, read group, and Maven config | One library deployed; another application downloads it via the group |
| **2. Controlled sharing** | TLS, DNS, service accounts, read/write permissions, release standards | A second team onboarded without using admin credentials |
| **3. Delivery integration** | Automated CI publish, testing, release locking, provenance, retention, monitoring | Valid commits/tags produce proper controlled artifacts |
| **4. Reliable multi-format service** | Add npm/Docker, storage sizing, backup/recovery, incident playbooks | Restore test passed and team support process in place |

Milestones can roll out incrementally, but design **naming and permission conventions** upfront to avoid changing URLs or migrating artifacts as team counts grow.

## 4. Phase 0 — Preparation Before Opening Nexus

Answer the following questions with concrete numbers or clear decisions:

1. **Who produces artifacts?** Example: the platform team's pipeline publishes `com.example.platform:billing-client`.
2. **Who downloads artifacts?** Are there internal teams, CI runners, deployment systems, or external users?
3. **Formats and frequency?** Maven is the immediate priority; npm and Docker will follow later. Estimate builds/day and average size.
4. **How long to retain?** SNAPSHOTs can be cleaned up by usage age; releases serving production must be protected.
5. **Service targets?** Define RPO (maximum acceptable data loss), RTO (maximum recovery time), disk capacity, and growth.
6. **Where is Nexus hosted?** Needs stable DNS, valid HTTPS, durable storage, backups, and network reachability from runners.

Example initial conventions:

| Item | Illustrative convention |
| --- | --- |
| Shared DNS | https://nexus.example.internal |
| Release repository | maven-releases |
| Snapshot repository | maven-snapshots |
| Maven Central proxy | maven-central |
| Dependency download group | maven-public |
| Internal GroupId | com.example.platform |
| Versioning rule | Release versions are immutable; development versions end in -SNAPSHOT |
| Service ownership | Platform/DevOps team; application teams own the artifacts they publish |

Addresses under `example.internal` in this lesson are samples only; during deployment, replace them with real hostnames backed by DNS and valid TLS certificates.

## 5. Phase 1 — Creating Your First Maven Repositories

### 5.1. Preparing Nexus

Use a **Nexus Repository 3** release suitable for your organization and check the deployment requirements of your version. For long-term operations, ensure durable storage for blob stores and metadata, a dedicated admin account, HTTPS via Nexus or a reverse proxy, disk monitoring, and an upgrade procedure.

After installing and changing the initial admin password, navigate to **Repositories** management to create repositories. Exact menu names and options may vary across versions/distributions. Select the **maven2** format for all four repositories below:

| Name | Type | Core settings |
| --- | --- | --- |
| maven-releases | hosted | Version policy **Release**, deployment policy **Disable redeploy** |
| maven-snapshots | hosted | Version policy **Snapshot**; allow snapshot publishing per policy |
| maven-central | proxy | Remote storage set to Maven Central over HTTPS; appropriate cache config |
| maven-public | group | Contains maven-releases, maven-snapshots, and maven-central |

Some setups offer a **Mixed** option. At multi-team scale, separating releases and snapshots makes permissions, cleanup, and overwrite restrictions much clearer. Never enable redeploy on releases just to fix a versioning mistake; publish a new version instead.

Typical URLs:

~~~text
https://nexus.example.internal/repository/maven-releases/
https://nexus.example.internal/repository/maven-snapshots/
https://nexus.example.internal/repository/maven-central/
https://nexus.example.internal/repository/maven-public/
~~~

### 5.2. Configuring Maven to Download Dependencies via Group

Maven reads a user's **settings.xml** or a dedicated file specified to CI with `-s`. Example `.mvn/ci-settings.xml` containing shared project configuration:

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
      <username>${env.NEXUS_READ_USERNAME}</username>
      <password>${env.NEXUS_READ_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_PUBLISH_USERNAME}</username>
      <password>${env.NEXUS_PUBLISH_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_PUBLISH_USERNAME}</username>
      <password>${env.NEXUS_PUBLISH_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

**Configuration breakdown:**

- `mirrorOf=*` routes Maven repository resolution through the group. This is only suitable when the group/proxy can serve every repository required by the project; special-case repositories need explicit configuration rather than accidentally blocking download paths.
- `nexus-maven-public` is the server ID used for **download** authentication if anonymous read is disabled. If anonymous read is allowed, read credentials can be omitted.
- The other two server IDs match **distributionManagement** declarations for **publish** authentication; use an account authorized to upload to the exact hosted repositories.
- Environment variables in settings are injected from CI secret management or an authorized session; never commit real passwords to Git and never print credentials in logs.

**Maven mirrors handle dependency resolution**, whereas deploy destinations must be declared separately. Do not point `distributionManagement` to `maven-public`.

### 5.3. Configuring the POM to Publish to the Right Repository

In the library project's **pom.xml**:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.platform</groupId>
  <artifactId>billing-client</artifactId>
  <version>1.5.0-SNAPSHOT</version>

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

This is an abbreviated POM to illustrate coordinates and publish targets. Real projects also declare compilers, dependencies, tests, and required plugins. Maven inspects the version suffix: `1.5.0-SNAPSHOT` deploys to `snapshotRepository`, while `1.5.0` deploys to `repository`.

Run from an environment with Nexus connectivity and appropriate environment variables set:

~~~bash
mvn -B -ntp -s .mvn/ci-settings.xml clean deploy
~~~

The command runs lifecycle phases including build, test (if configured), and deploy. Verify the command succeeds and the artifact appears in the corresponding hosted repository. Another application can then declare the dependency:

~~~xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>billing-client</artifactId>
  <version>1.5.0-SNAPSHOT</version>
</dependency>
~~~

The consuming application uses the same group mirror to resolve. For snapshots, Maven's metadata and cache update interval determine when new builds become visible; when investigating a specific cache issue, you can use `mvn -U` to force update checks. Do not treat this flag as a cure-all for every dependency download error.

### 5.4. Phase 1 Completion Test

Verify the full path with two independent Maven projects or environments:

1. The **producer** project at version `1.5.0-SNAPSHOT` runs `clean deploy` successfully and its POM/JAR appear in `maven-snapshots`.
2. The **consumer** project using that dependency downloads it through `maven-public` with a clean local Maven cache.
3. Switch producer to a new release version, publish to `maven-releases`, and verify attempts to overwrite an existing release are rejected.
4. Cut direct Maven Central access for the test machine (if the environment permits) and confirm dependencies already in the proxy cache are still served. **Caching does not mean running offline works for dependencies never downloaded before.**

Outputs are one stable read URL, two publish URLs, and a verified producer-consumer example. At this point, the Maven repository is genuinely useful to development teams.

## 6. Phase 2 — Moving from One Team's Repository to a Shared Service

### 6.1. Standardizing Identities, Permissions, and Connectivity

A shared service must eliminate passing admin accounts to every pipeline. Define roles matching real needs, leveraging external users/groups (such as LDAP/SSO) if supported by version, policy, and infrastructure. Grant permissions strictly for the required format, repository, and actions.

| Role | Required permissions | Not needed |
| --- | --- | --- |
| Consumer / build runner | Read approved hosted/proxy/group repositories | Publish or change repository policies |
| Team A CI publisher | Read dependencies; create/upload artifacts in granted hosted repo | Write to Team B's repo, delete releases |
| Maintainer / release engineer | Approve and execute authorized release tasks | Full platform admin rights |
| Nexus administrator | Manage repositories, blob stores, backups, service config | Daily use for building applications |

**Delete permissions and deployment-policy modification rights** must be restricted far more tightly than upload permissions. For immutable releases, CI accounts should only get permissions needed to publish a new version; never share accounts with admin privileges. Depending on Nexus version, privilege/role names and permission granularity may differ: verify actual operations using test accounts before production rollout.

Minimum network infrastructure: stable DNS, valid TLS for runners and workstations, inbound/outbound controls, sufficiently sized storage, and appropriate access/audit logs. If Nexus sits behind a reverse proxy, verify external URLs, forwarded headers, upload size limits, and timeouts handle large artifacts.

### 6.2. Publishing a Service Usage Contract for Teams

Publish a concise guide covering:

- **Standard read URLs** per format, e.g., Maven uses `/repository/maven-public/`.
- **Naming conventions:** `groupId` namespaces, owners, versions, tags, source repos, and producing pipelines.
- **Write URLs** for each artifact type; releases cannot be overwritten and never change content after publication.
- **How to request access** via the service-owning team; secrets reside in CI secret managers with revocation/rotation procedures.
- **Retention** separating snapshots and releases; contact path for restoring or investigating a package.
- **Producer responsibilities:** stable builds, testing, recording commit info, and announcing breaking changes.

Example behavior shift: previously, each team edited `pom.xml` to add download URLs pointing to individual machines; with the shared service, workstations and CI resolve through the unified group, while pipelines publish to hosted repositories under granted permissions.

### 6.3. Onboarding via a Pilot Team

Pick a low-risk internal library with one producer and at least two consumers. For each consumer, verify network paths, truststores/certificates, settings, read credentials, and caching behavior. When onboarding teams, keep existing Maven coordinates unchanged to avoid unnecessary source code edits.

Do not migrate all legacy artifacts in one big bang. Inventory which versions are still actively used, which can be rebuilt cleanly under control, and which must retain exact bytes and checksums. Migrations must have explicit coordinate mappings and a fallback plan if dependency resolution breaks.

## 7. Phase 3 — CI/CD Integration and Securing the Release Path

### 7.1. From Manual Commands to Pipelines

A workable Maven pipeline typically follows these steps:

~~~mermaid
flowchart TD
  A["Commit or tag"] --> B["Check out and determine version"]
  B --> C["Resolve dependencies via Nexus group"]
  C --> D["Build + unit/integration tests"]
  D --> E{"Quality checks passed?"}
  E -->|"No"| F["Stop, log, and report failure"]
  E -->|"Yes"| H{"Version type"}
  H -->|"SNAPSHOT"| S["Publish to maven-snapshots"]
  H -->|"Release"| R["Publish to maven-releases"]
  S --> V["Verify artifact and metadata"]
  R --> V
  V --> K["Deploy using saved artifact/version"]
~~~

In CI, a Maven config `-s .mvn/ci-settings.xml` can be committed if it only references environment variables; actual usernames/passwords are injected as secrets. Release branches/tags and deploy rights must be protected in the CI system. Where CI and networking support it, restrict publish rights to trusted branches/tags.

Two risks to address early:

- **Rebuilding after approval** can yield different bytes (dynamic dependencies, timestamps, environment). Publish the tested artifact and deploy by exact coordinates/checksum; do not build a new artifact just because you are moving environments.
- **Overwriting releases** destroys traceability. Bump to a new version whenever changes occur, and preserve the trail from commit to pipeline run, artifact, and deployment environment.

For snapshots, multiple builds can share a logical version while Maven deploys timestamped snapshots and metadata per configuration. This supports development; never use a floating snapshot coordinate as a fixed reference for production.

### 7.2. Example Minimum Pipeline Rules

| Trigger signal | Requirement | Result |
| --- | --- | --- |
| Pull request | Resolve from group; build and test | Do not publish release |
| Merge to development branch | POM has SNAPSHOT version and tests pass | Publish snapshot if policy permits |
| Protected release tag | POM matches release version; tests/quality gates pass | Publish once to maven-releases |
| Deploy to staging/production | Selected artifact coordinates and checksum recorded | Pull exact artifact, record deployed version |

These rules can be expressed in Jenkins, GitLab CI, GitHub Actions, or equivalent systems. CI decides **when** publishing happens; Nexus enforces **which account** may write and **which repository** accepts the package.

A platform-level logic example:

~~~text
if pull_request:
    build_and_test()
elif branch == "main" and pom_version.ends_with("-SNAPSHOT"):
    build_and_test()
    publish_to_snapshot_hosted()
elif protected_release_tag and pom_version == expected_release_version:
    build_and_test()
    pass_quality_gates()
    publish_to_release_hosted_once()
else:
    stop_with_clear_reason()
~~~

This is pseudocode illustrating operational conditions, not ready-to-run syntax for a specific CI tool.

### 7.3. Provenance and Integrity

Every important artifact should trace back to its commit SHA, source repository, job/run ID, build tool versions, publish timestamp, test results, and checksum. Add SBOMs, signatures, and vulnerability scans per organizational requirements. This data can be recorded in metadata/POMs, the CI system, or a release registry; do not assume Nexus collects all fields automatically.

Safe deployment principle: **build once, evaluate that artifact, then deploy that exact artifact**. When promoting a build from test environments to production, the process must preserve content and provenance; automated staging/promotion capabilities depend on the Nexus version and supporting tools.

## 8. Phase 4 — Expanding to npm and Docker

Once Maven is stable, the same Nexus service can serve other ecosystems. Each format has its own protocol and authentication; do not copy Maven settings verbatim.

### 8.1. npm: Hosted, Proxy, Group

A common layout:

| Repository | Type | Used for |
| --- | --- | --- |
| npm-hosted | hosted | Internal packages published by teams |
| npm-proxy | proxy | Caching the upstream npm registry |
| npm-group | group | Shared registry for `npm install` |

Example download registry configuration:

~~~ini
registry=https://nexus.example.internal/repository/npm-group/
~~~

When publishing internal packages, target the **npm-hosted** endpoint, for example:

~~~bash
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
~~~

Log in or configure an npm token using mechanisms supported by your Nexus and npm versions. Protect tokens in CI; never leave credentials directly inside a committed `.npmrc`. If using scoped packages, set a scope-specific registry so only internal packages follow the intended path.

### 8.2. Docker/OCI: Registries and Dedicated Endpoints

For Docker, distinguish:

- **docker-hosted**: where internal images are pushed.
- **docker-proxy**: caches images from upstream registries.
- **docker-group**: pull endpoint aggregating multiple members.

The Docker client uses registry endpoints formatted as `host[:port]`, unlike Maven/npm's `/repository/<name>/` path style. Many Nexus deployments configure a **Docker repository connector** on a dedicated port or a domain-based reverse proxy. The example below assumes a TLS endpoint `registry.example.internal` routing to docker-hosted:

~~~bash
docker login registry.example.internal
docker tag billing-api:1.4.0 registry.example.internal/billing-api:1.4.0
docker push registry.example.internal/billing-api:1.4.0
~~~

To pull via docker-group, organizations can expose another endpoint, such as `registry-read.example.internal`. Verify the Docker Bearer Token Realm, TLS certificates, reverse proxy settings, and upload size limits before onboarding teams. Do not assume a Maven group URL works for Docker.

**Governance note:** avoid reusing release-meaningful tags like `1.4.0` to point to different image contents; at deployment time, consider pinning by digest to preserve the exact approved content.

## 9. Retention, Capacity, and Cleanup Policies

Artifact stores grow with pipeline counts, versions, package sizes, and proxy downloads. Before setting cleanup policies, measure storage growth, rollback needs, and actual usage. Example rules:

| Target | Suggested policy | Risks to control |
| --- | --- | --- |
| Maven SNAPSHOT | Keep recent builds by age/count; delete old unused builds | A test environment still pinned to an old snapshot will fail |
| Maven release | Retain per product lifecycle; require approval before deletion | Loss of rollback and rebuild capability |
| Internal npm packages | Keep referenced versions; clean test builds per policy | Packages in lockfiles become unresolvable |
| Docker tags/images | Clean unused tags and account carefully for shared layers | Deployments/rollbacks fail due to missing images |
| Proxy cache | Tune cache age and capacity to demand | Cache misses increase upstream dependency; aggressive eviction raises network load |

In Nexus, cleanup policies and cleanup tasks are configured according to the **running version's** capabilities. Verify filter criteria, target repositories, scheduled jobs, and impact on actual blob store usage. Component deletion and physical storage reclamation can be separate steps; do not assume deleting a record shrinks disk usage immediately.

A rough estimation formula:

~~~text
New artifact size / month
  ≈ published builds / day × average size × 30

Storage demand
  ≈ retained artifacts + proxy cache + metadata + operational headroom
~~~

This is only an initial estimate; shared Docker layers, diverse asset types, deduplication, and compression can make actual figures differ significantly. Monitor growth rates and alert early rather than waiting for full disks.

## 10. Backup, Recovery, and Operating a Shared Service

### 10.1. Backing Up All Required Components

A backup containing only the JAR folder is **insufficient** to restore Nexus. Following the documentation for your installed version/architecture, protect in sync:

- **Blob stores** holding package contents.
- **Metadata/database** describing repositories, components, assets, and application state.
- **Configuration and secrets** needed to recreate the service: connectors, TLS, identity integrations, and infrastructure policies, stored with secure secret handling.
- **Recovery runbook**: compatible Nexus version, path/volume layouts, restore ordering, and verification steps.

Snapshot/backup methods must capture a consistent state between blobs and metadata; the right procedure depends on your backend and official deployment guidance. Store backups off the Nexus host, protect access permissions, and verify readability.

**Restore drill:** stand up an isolated environment, restore consistent data, start Nexus on a compatible version, then verify downloading a representative release and snapshot, account logins, permissions, checksums, and active repositories. Record elapsed time to verify RTO meets requirements. Never treat an untested backup as sole proof of recoverability.

### 10.2. Monitoring and Alerting

Monitor at minimum: HTTP error rates on downloads/publishes, latency, available space and growth rate of blob stores, process health, host resources, scheduled task outcomes, certificate expiration, and backup/restore test results. Combine application logs, access logs, and reverse proxy logs to isolate whether faults lie in the client, network, or Nexus.

Define service targets based on real needs, such as dependency download availability during business hours or publish response time for typical artifact sizes. Do not impose an arbitrary universal SLO without baseline measurements.

### 10.3. Common Troubleshooting Table

| Symptom | Possibilities to check | First remediation steps |
| --- | --- | --- |
| HTTP **401** | Missing/wrong credentials, expired token | Check Maven server ID, CI secrets, client auth mechanism |
| HTTP **403** | Authenticated account lacks privilege | Check permissions on corresponding hosted/group; do not grant admin to test |
| HTTP **404** on resolve | Wrong group URL, coordinates, version; out-of-sync cache/metadata | Check path, version name, and whether artifact exists in hosted/upstream |
| HTTP **400/409** on deploy | Wrong repository policy, release overwrite attempt, or invalid data | Cross-check POM version, target hosted repo, and deployment policy |
| HTTP **502/504** via reverse proxy | Slow/unreachable backend, timeout, large upload | Correlate proxy and Nexus logs, check backend health |
| TLS handshake/certificate error | Wrong CA, hostname, cert chain, or truststore | Verify certificate directly from the failing runner/client |
| Intermittent build failures | Upstream rate-limit, network, cache miss, resource exhaustion | Correlate failure timestamps with logs, metrics, and proxy status |
| Rapid storage growth | Frequent snapshot publishes, growing cache, incomplete cleanup | Analyze per repository, set proper retention before deleting data |

Pick one concrete failing run as an investigation anchor: record the URL, HTTP status, timestamp, repository, client, coordinates, and request ID if available. Reproduce with an account holding equivalent permissions; never expose Authorization headers or tokens in reports.

### 10.4. Upgrades and Configuration Changes

Because Nexus is a shared service, maintenance must be controlled. Before upgrading: read release notes and compatibility requirements for the target version; take a restorable backup; verify plugins, Java/runtime, database, blob stores, and free space; announce maintenance windows; execute Maven/npm/Docker smoke tests afterward.

Changing repository members, group ordering, or cache policies can affect dependency resolution even when the hostname stays unchanged. Document before/after configurations and test against representative workloads.

## 11. Onboarding Multiple Teams Without Disrupting Releases

A safe migration plan follows this sequence:

1. **Inventory current state:** which teams publish where, where apps fetch dependencies, which versions must be kept, network paths, and credentials.
2. **Prepare new endpoints:** create hosted/proxy/group repositories, test TLS, permissions, logging, and backups; align on `groupId` and version rules.
3. **Run a pilot:** pick a shared library, move its producer to CI publish, switch one consumer to `maven-public`, and verify clean-runner downloads.
4. **Expand in waves:** migrate consumers in batches while comparing build speed, resolution failures, cache hits/misses, and access logs.
5. **Decommission old paths:** only after reconciling artifacts/checksums and confirming no consumers depend on legacy targets; keep rollback instructions.

**Note:** if identical Maven coordinates exist in both old and new repositories with different checksums, resolve the conflict before putting the group or mirror into broad use. Never let two independent pipelines publish different bytes under the same release version.

### Scenario Example

The **Billing** team releases `com.example.platform:billing-client:1.4.0`. The **Checkout** team had been copying the JAR manually into CI. After migrating:

- Billing publishes `1.4.0` once to `maven-releases` using its team CI account.
- Checkout declares dependency `com.example.platform:billing-client:1.4.0` in its POM and resolves through `maven-public`.
- When Billing prepares `1.5.0-SNAPSHOT`, Checkout can test it separately without disturbing the deployed `1.4.0`.
- If release `1.5.0` has issues, the deployment team re-selects `1.4.0`; no rebuilding an old branch to regenerate an artifact with the same name.
- The platform team manages permissions, backups, storage, and recovery; Billing owns library correctness and release notes.

This is the point where Nexus transitions from a place to drop JARs into a **shared service with a usage contract**.

## 12. Acceptance Checklist for the Artifact Service

Sign off items with real evidence (pipeline runs, logs, URLs, or restore reports), not merely configuration screenshots.

| Check | Expected evidence |
| --- | --- |
| Producer publishes SNAPSHOT | Job succeeds; POM/JAR/metadata present in maven-snapshots |
| Producer publishes release | Job succeeds; release is immutable and overwrite attempts fail |
| Clean consumer resolves via group | Build succeeds; artifact fetched from maven-public |
| Properly scoped publish accounts | Team A CI writes to its granted repo and is blocked from ungranted repos |
| Secrets and TLS | No real credentials in repos/logs; connections verified |
| Cache/proxy | Valid dependencies fetched from upstream and cached per policy |
| CI/CD and traceability | Artifacts link to commit, version, pipeline run, and checksum |
| Cleanup | Separate policies for snapshots and releases, with impact assessed |
| Backup/restore | Restore drill succeeded with timing logs and checksum verification |
| Monitoring and incident handling | Alerts for disk, errors, backup status, and clear ownership |
| npm/Docker (if deployed) | Publish/pull via proper hosted/group endpoints with working auth and TLS |

**Core success criterion:** another development team can onboard Maven independently using standard documentation, pipelines publish safely with least privilege, released artifacts remain traceable, and the service can be recovered during an incident.

## 13. End-of-Lesson Lab

**Context:** a company has three Java teams. Previously, Team A copied JARs over a network share; Team B pulled dependencies directly from Maven Central; Team C wants daily automated deployments. The company needs a shared Nexus service before adding npm and Docker.

**Lab requirements:**

1. Design four Maven repositories—two hosted (releases/snapshots), one proxy, and one group; draw the client read/publish diagram.
2. Create a library `com.example.training:shared-api:0.1.0-SNAPSHOT`, publish it to snapshot hosted using a CI account, then resolve it from another project via the group.
3. Release `0.1.0` to releases; attempt to republish the same version to prove the immutability policy.
4. Create consumer and publisher roles; prove the consumer lacks publish permissions.
5. Propose retention for snapshots, a backup/restore procedure, and at least three alerting signals.
6. Describe how to add npm-hosted/npm-proxy/npm-group, then plan a TLS Docker registry endpoint without mixing up Maven URLs.

**Self-check questions:**

- Why does having only hosted repositories fail to fully solve upstream dependency management?
- Why should applications download via a group while pipelines must publish to hosted?
- Can `maven-public` be used as the `distributionManagement` target? Why or why not?
- Why is preserving a release's checksum critical for rollbacks?
- Which components must be restored together for Nexus to be genuinely usable again?

If learners can answer these questions and complete the producer-consumer test, they have the foundation to operate Nexus as a shared artifact service and continue scaling the system to real release demands.
