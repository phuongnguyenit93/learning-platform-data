# Designing repositories by development team, product, and trust level

## Lesson objectives

In Sonatype Nexus Repository, creating a new **hosted**, **proxy**, or **group repository** is only the technical step. The harder decision is **how many repositories to have, by which criteria to divide them, who can write to them, and what checks a package must pass before other teams trust it**.

This lesson belongs to the **Repository model** chapter, set in the context of operating Nexus for Maven, npm, Docker/OCI, and CI/CD. After studying it, you can:

- Distinguish three design axes: **development team**, **product/release lifecycle**, and **artifact trust level**.
- Pick accurate repository boundaries when separating access permissions, data, retention policies, upstream sources, and approval flows.
- Diagram hosted/proxy/group topologies for multi-team organizations and understand the limits of groups in security enforcement.
- Design naming conventions, read/write/delete permission matrices, publish/promote workflows, and dependency-confusion defenses.
- Evaluate trade-offs between fewer shared repositories and many isolated repositories; plan operations, backups, audits, and scaling without excessive admin overhead.

> **Core principle:** There is no universal "one repository per team" rule. Create a new repository boundary only when it addresses a real, demonstrable difference in **permissions, policies, trust levels, data lifecycles, operational ownership, or format**. Otherwise, favor reusing clearly governed shared read endpoints.

## 1. Repositories, artifacts, and trust boundaries

### 1.1. The three repository types form the design foundation

| Repository type | What does Nexus do? | When to use? |
|---|---|---|
| **Hosted** | Stores artifacts pushed by the organization or authorized parties | Internal JARs, private npm packages, built Docker images |
| **Proxy** | Accesses an external registry and caches content/metadata per policy | Maven Central, npm registry, public or partner container registries |
| **Group** | Exposes an aggregated **read** endpoint across same-format member repositories | Shared Maven CI URL, shared npm group, Docker pull group |

A group repository is **not** a separate copy of every member package. Data lives inside hosted/proxy members; the group provides resolution and aggregation. Member ordering can affect which package is chosen when multiple sources hold the same coordinates or version, so ordering must be treated as part of design policy.

**Internal artifact writes** typically go directly to hosted. CI holds publish credentials for target hosted repositories; developers and other pipelines mainly resolve dependencies through groups. Never assume groups accept uploads by default, because deployment through groups depends on format, version, and licensed features.

### 1.2. Trust level is an attribute of process

"Present in Nexus" does not mean "safe." A package may come from:

1. An unvetted public registry.
2. An external source that passed baseline policy checks but is not yet approved for a specific product.
3. Internal CI that just built and passed unit tests, not yet cleared for release.
4. An artifact that passed tests, scans, and approvals and is marked as a release.
5. An artifact frozen for audit/rollback with overwrites disabled.

Therefore, **trust level** must be defined through **evidence and gates**: origin, producing pipeline, commit, checksum/digest, SBOM, signatures/attestations where available, scan results, approvers, and validity window. A repository name like `trusted` merely signals **classification intent**; it does not enforce trust by itself.

A hosted repository is not automatically more trustworthy than a proxy: if every developer has arbitrary upload access, hosted risk can exceed that of a tightly curated upstream.

## 2. Three dimensions for dividing repositories

Good design starts from **consumer needs** and **data policies**, then moves to naming structures.

### 2.1. By development team: identifying owners and permission scope

Suppose an organization has three teams:

- **Platform:** operates Nexus and defines approved proxies, shared groups, roles, and backups.
- **Payments:** builds Java libraries and payment services; publishes internal releases.
- **Analytics:** builds Node.js services and container images; consumes shared libraries.

Splitting by team clarifies publish permissions, accountability, chargeback, and fault isolation. However, giving **every team its own Maven Central proxy** duplicates caches, inflates storage, and complicates upstream credentials; it is usually better to run **Platform-managed external proxies** and combine them with team-specific hosted repositories inside groups.

One team can own multiple products with different release schedules. Hence development team alone is **not** sufficient to dictate storage placement.

### 2.2. By product and environment: identifying consumers and lifecycles

Products vary in requirements:

| Product requirement | Impact on design |
|---|---|
| Cross-team shared libraries | Hosted releases with restricted publish rights; multiple groups can read the same repository |
| Experimental libraries only for owning team | Dedicated hosted snapshot/preview repo, short retention, restricted read scope |
| Products with strict audit requirements | Dedicated release repository with immutability, retention, and audit policies |
| Production images requiring long-term rollback | Docker hosted release repo with long retention and strict delete controls |
| Demo products producing continuous builds | Ephemeral artifact repository with aggressive cleanup, isolated from long-term releases |

**Environments do not always require separate repositories.** If staging and production run the **exact same digest** of an approved image, duplicating copies per environment can undermine consistency. Split repositories by environment only when you genuinely need permission boundaries, network distribution, compliance isolation, or explicit promotion flows. Environments can be separated at **CD and deployment permissions** while keeping immutable source artifacts in one hosted release repository.

### 2.3. By trust level: defining content promotion paths

An illustrative model:

| Level | Example inputs | Conditions to consume | Access scope |
|---|---|---|---|
| **L0 — External source** | Packages from public/partner registries | Not yet internally approved | Only via managed proxy; restrict direct bypass |
| **L1 — Permitted dependencies** | Packages through policy-checked proxy | Cleared intake policies in protected scope | Runners/devs with read access |
| **L2 — Ephemeral internal build** | Snapshots, feature builds, test images | Basic tests, CI/commit metadata | Owning team and authorized QA |
| **L3 — Approved release** | JAR/npm package/image passing release gates | Tests/scans/approvals, stable version/digest | Authorized consumers and CI/CD |
| **L4 — Long-term regulated archive** | Releases under statutory retention | Change-controlled access and traceability | Strictly limited write/delete, audited |

This is an **illustrative design model**, not built-in Nexus tiers. Nexus does not offer a universal "promote L1 to L3" button across all formats. Promotion must be built using **workflows and product-supported mechanisms**, preserving content, evidence, and permissions across transitions.

### How to distinguish the three dimensions

- **Development team** answers: *Who owns the package and can publish it?*
- **Product/lifecycle** answers: *Where is it consumed, how long is it kept, and can it be overwritten or deleted?*
- **Trust level** answers: *Where did the package come from and which gates did it pass?*

These dimensions combine naturally. For instance, **Payments** releases **payment-sdk** version **1.4.0** at **L3** for Analytics to read, while its **L2** snapshots remain restricted to Payments and integration CI.

## 3. Multi-team blueprint: controlled sharing

Suppose an organization runs products `payments`, `analytics`, and `shared-libs` using Maven, npm, and Docker. The goal is centrally managed external dependencies, per-product publish permissions, and stable release consumption.

~~~mermaid
flowchart LR
    subgraph External["External sources"]
        MC["Maven Central"]
        NP["npm public registry"]
        OCI["External container registry"]
    end
    subgraph Proxy["Nexus proxy — Platform-owned"]
        PM["maven-proxy-central"]
        PN["npm-proxy-public"]
        PD["docker-proxy-public"]
    end
    subgraph Hosted["Nexus hosted — team/release-owned"]
        RS["maven-shared-releases"]
        PS["maven-payments-snapshots"]
        PR["maven-payments-releases"]
        NR["npm-analytics-releases"]
        DR["docker-payments-releases"]
        DT["docker-payments-dev"]
    end
    subgraph Group["Nexus group — read endpoints"]
        GP["maven-payments-read"]
        GA["maven-analytics-read"]
        GN["npm-analytics-read"]
        GD["docker-payments-read"]
    end
    MC --> PM
    NP --> PN
    OCI --> PD
    RS --> GP
    RS --> GA
    PS --> GP
    PR --> GP
    PR --> GA
    PM --> GP
    PM --> GA
    NR --> GN
    PN --> GN
    DR --> GD
    PD --> GD
    CI1["CI Payments"] --> GP
    CI1 -->|"Publish per permission"| PS
    CI1 -->|"Publish after gate"| PR
    CI1 -->|"Push image"| DT
    CI1 -->|"Release image"| DR
    CI2["CI Analytics"] --> GA
    CI2 --> GN
    CI2 -->|"Publish"| NR
    Deploy["CD / Runtime"] --> GD
~~~

*This is a functional diagram and does not show complete network/security paths.* Each group holds same-format members; **never mix Maven/npm/Docker inside one Nexus group**. Proxies are shared across multiple groups where appropriate. Docker groups serve **pulls**, while Docker clients **push** to hosted endpoints configured with proper TLS and registry connectors.

### Sample repository table

| Repository | Format / type | Owner | Purpose | Primary permissions |
|---|---|---|---|---|
| `maven-proxy-central` | Maven proxy | Platform | Caches approved upstream | Clients read via group; Platform administers |
| `maven-shared-releases` | Maven hosted | Shared libs | Cross-team stable libraries | Shared CI publishes; teams read |
| `maven-payments-snapshots` | Maven hosted | Payments | Development snapshots | Payments CI publishes; limited reads |
| `maven-payments-releases` | Maven hosted | Payments | Released Payments JARs | Release CI publishes; consumers read |
| `maven-payments-read` | Maven group | Platform + Payments | Payments CI read endpoint | Payments CI read |
| `maven-analytics-read` | Maven group | Platform + Analytics | Read endpoint for approved libraries | Analytics CI read |
| `npm-proxy-public` | npm proxy | Platform | Caches external packages | Read via group |
| `npm-analytics-releases` | npm hosted | Analytics | Internal npm packages | Analytics release CI publishes |
| `npm-analytics-read` | npm group | Platform + Analytics | Reads public and internal npm | Analytics CI read |
| `docker-proxy-public` | Docker proxy | Platform | Proxies external images | Docker group read |
| `docker-payments-dev` | Docker hosted | Payments | Short-lived dev images | Integration CI pushes |
| `docker-payments-releases` | Docker hosted | Payments | Staging/production images | Release CI pushes; CD reads |
| `docker-payments-read` | Docker group | Platform + Payments | Pull endpoint for approved images | CD/runtime read |

These names are **naming examples**, not auto-created by Nexus. For larger product portfolios, standardize structures and automate management consistently. Certain formats and editions have specific features or limits; verify compatibility against your actual Nexus version before broad rollout.

### Not every team needs its own group

A single `maven-company-read` group may suffice across all teams if everyone is permitted to read the same library set. Create `maven-payments-read` and `maven-analytics-read` only when member sets, trust order, policies, or read access genuinely diverge. **Splitting groups with identical members and identical permissions** adds maintenance work for little benefit.

## 4. Decision workflow for creating a new repository

Before adding a hosted, proxy, or group repository, walk through six questions:

1. **Different format?** Maven, npm, and Docker cannot share a physical repository; each requires its own format.
2. **Different write/delete permissions or owner?** If two teams have distinct permission/approval boundaries, separate hosted repos are often warranted.
3. **Different lifecycle/retention?** 7–30 day snapshots and multi-year releases should generally be separated to avoid accidental cleanup.
4. **Different trust level or upstream source?** Separate proxies or consumption paths when one group may access a source another may not; verify policy enforcement.
5. **Different recoverability/fault domain?** Large datasets, SLAs, blob store placements, or special retention rules can justify separate repositories.
6. **Different name only, identical policies?** Consider reusing existing repositories, separating via package coordinates/namespaces and scoped permissions where practical.

~~~mermaid
flowchart TD
    Start["New artifact source needed"] --> Format{"Existing repo for this format?"}
    Format -->|No| Create["Create repository for format"]
    Format -->|Yes| Policy{"Different owner, permissions, retention, trust, or upstream?"}
    Policy -->|Yes| Boundary["Design repo boundary or separate policy"]
    Policy -->|No| Reuse["Reuse existing repository"]
    Create --> Read{"Need combined read endpoint?"}
    Boundary --> Read
    Reuse --> Read
    Read -->|Yes| Group["Configure same-format group and member order"]
    Read -->|No| Direct["Use appropriate read endpoint"]
    Group --> Validate["Test auth, resolve, publish, cleanup, failure"]
    Direct --> Validate
~~~

**Important caveat:** Path/namespace naming does not always substitute for a repository boundary. If a format or Nexus version only supports repository-level privileges, two teams sharing a hosted repo could view or modify each other's artifacts under broad roles. Where path-based permissions are available and meet policy, test them thoroughly across each format, API, and endpoint; never assume permissions behave identically across Maven, npm, and Docker.

## 5. Naming and maintaining the repository catalog

### 5.1. Predictable naming convention

A reference naming scheme:

~~~text
<format>-<scope>-<purpose>[-<lifecycle>]

maven-proxy-central
maven-shared-releases
maven-payments-snapshots
maven-payments-releases
maven-payments-read
npm-analytics-releases
npm-analytics-read
docker-payments-dev
docker-payments-releases
docker-payments-read
~~~

This is an **internal convention**, not required Nexus syntax. You may adjust token order to match company standards, while avoiding uninformative names like `repo1`, `new-public`, or `prod-final2`.

Every repository should have a minimal configuration record:

| Field | Example |
|---|---|
| `repositoryName` | `maven-payments-releases` |
| `format/type` | Maven / hosted |
| `owner / backupOwner` | Payments / Platform |
| `purpose` | Payments release JARs |
| `trustLevel` | L3 — gated releases |
| `readers / publishers / admins` | Consumer group / release service account / Platform |
| `writePolicy` | Disallow overwriting published versions |
| `retention` | Retain per rollback/audit requirements |
| `blobStore` | Managed per Platform capacity/backup policy |
| `upstream/memberOrder` | N/A for hosted; required for group/proxy |
| `CI/CD references` | Pipelines/runners consuming the endpoint |
| `audit/expiry/reviewDate` | Last review date and owner sign-off |

Always record **clients referencing the URL** before renaming or deleting a repository. Repository names appear inside Maven settings, `.npmrc`, pipeline env vars, and deployment docs; hasty renames break builds.

### 5.2. Managing configuration as code

When using APIs, Terraform/providers, or internal scripts to provision repositories, route changes through peer review, enforce idempotency, and separate admin credentials from CI publish credentials. Never allow application pipelines to create or delete production proxies/groups on a whim.

Version repository definitions, group memberships, roles, cleanup policies, and blob store mappings as **infrastructure configuration**. Keep secrets/tokens outside Git; attach an owner to every change. Test group member or cleanup changes in staging because they can alter resolution or delete artifacts.

## 6. Permission matrix by role and trust level

Sample permission policy:

| Role | Read proxy/group | Dev/snapshot hosted | Release hosted | Repo/group config | Delete artifacts |
|---|---|---|---|---|---|
| Developer | Read approved sources | Read within team scope | Read approved releases | No | No |
| CI pull request | Minimal read | Usually read-only | Read-only | No | No |
| CI integration branch | Read | Publish **own team's** snapshots | No | No | No |
| CI protected tag release | Read | As needed | Publish to **approved hosted target** | No | No |
| CD / Runtime | Read approved artifacts | Usually no | Read-only by version/digest | No | No |
| Security reviewer | Read for review | Read per assignment | Read/audit | Propose changes | Only via governed process |
| Platform admin | Admin as needed | Admin as needed | Admin as needed | Yes | Only via controlled change |

This table is a reference policy. In Nexus, configure roles and privileges for **exact repositories and actions**; `browse` and `read` privileges do not imply `add`, `edit`, or `delete`. Issue CI credentials by job context: pull requests from forks or untrusted code must never receive release publish tokens.

For Docker, clients send tokens to the exact registry host/port; TLS, auth realms, connectors/reverse proxies, and network policies must align. For npm, scope registries and tokens to specific endpoints; for Maven, `server.id` in `settings.xml` must match the publish server ID. Never test with an admin account "for convenience" and conclude the pipeline has proper permissions.

### Action-based permission template

~~~text
PR job:
  read: project-approved group
  write: none
  admin: none

Integration job:
  read: project group
  write: project's own snapshot/dev hosted
  admin: none

Protected release job:
  read: project group
  write: approved release hosted
  delete/edit old releases: none
  admin: none

Platform maintenance:
  repository, policy, and backup administration via dedicated roles
  destructive actions require audit/change approval
~~~

## 7. Ordering groups and preventing dependency confusion

### 7.1. Package name collisions between internal and public sources

Suppose your company publishes internal Maven artifact `com.example.billing:client:1.2.0` or npm package `@company/cli`. If teams use a group combining hosted and proxy repositories, explicitly address **coordinates/names appearing in more than one source**:

- Use organization-controlled namespaces/groupIds/npm scopes; avoid colliding with public package names.
- Verify group members and **resolution order** for your exact format and Nexus version; prioritize approved sources and evaluate metadata/version conflict behavior.
- Consider separating endpoints for public dependencies vs. high-sensitivity internal packages; never casually add unvetted partner sources into production groups.
- When using Repository Firewall / intake policies, ensure proxies are protected and direct public bypasses are blocked; groups and firewalls **do not replace one another**.
- Require approvals before adding upstreams or reordering members; such changes can silently alter resolved outputs without touching POMs or lockfiles.

**Risk example:** An unscoped internal npm package shares a name with a public package; a team adds a public proxy to its group without checking member order. Under certain resolution conditions, clients may pull an unintended external version. Better mitigations are scoped internal packages, source verification, version locking, and testing resolution with real credentials and clients.

### 7.2. "Cached" sources still require governance

Caching is not certification. A proxy may already hold a package before a new security advisory emerges. Security workflows should define:

1. Who approves upstream registries and TLS validity.
2. Who updates vulnerability/malware policies or feeds.
3. Whether **blocking/quarantine** at download time is supported by your edition and integrations.
4. How to identify affected consumers, block further downloads, and manage exceptions when a cached package becomes risky.
5. How remediated versions are updated via PR/commit and re-tested before re-enabling releases.

If policy requires isolating unapproved packages, do not simply create a hosted repository named `quarantine` and assume enforcement exists. Build a clear **intake/labeling workflow, permissions, policy engine, approvals, promotion actions, and auditing**. Moving/copying/promoting artifacts depends on format, plugins, and Nexus version; verify exact mechanisms before writing runbooks.

## 8. Release lifecycle design and deletion controls

### 8.1. Snapshots, candidates, and releases serve different purposes

| Stage | Example | Producer | Policy |
|---|---|---|---|
| Snapshot/dev | Maven `1.4.0-SNAPSHOT`, image `dev-build-123` | Integration CI | Short retention, cleanup enabled, updates allowed per policy |
| Release candidate | `1.4.0-rc.2`, image with unique digest | RC CI | Retained through QA/approval; edits restricted |
| Stable release | `1.4.0`, approved image digest | Gated release CI | Non-overwritable artifacts; retention supports rollbacks |
| Archive/regulated | Deployed versions with long-term retention | Release/Platform | Special approval before deletion, backed up and audited |

For Maven, **release** and **snapshot** repositories use matching version/deployment policies. For npm, package version and dist-tag are distinct: dist-tags like `latest` can move while package versions follow release policies; consumers must control how versions resolve. For Docker, tags can be repointed to new digests; production deployments should pin **digests** to ensure exact tested content.

### 8.2. Promotion does not mean rebuilding

~~~mermaid
flowchart LR
    Commit["Selected commit"] --> Build["CI builds artifact once"]
    Build --> Test["Test + scan + SBOM/provenance"]
    Test --> Gate{"Gate passed?"}
    Gate -->|No| Reject["Keep in dev/candidate, fix issues"]
    Gate -->|Yes| Release["Publish/Promote to release hosted"]
    Release --> Stage["Deploy staging by version/digest"]
    Stage --> Approve{"Production approval?"}
    Approve -->|Yes| Prod["Deploy production same artifact"]
    Approve -->|No| Pause["Hold release"]
~~~

This is a **logical flow**: depending on format, publish/promote can use Nexus-supported promotion features or upload stored build outputs while verifying checksums/digests. The goal is **build once, deploy many** where appropriate. If CI rebuilds at "release" time, outputs may drift due to changed dependencies, toolchains, or timestamps.

Promotion from L2 to L3 must carry gate evidence rather than renaming files or uploading straight from developer laptops. When runtimes actively pull artifacts, cleanup/promotion must preserve stable URLs/versions for consumers.

### 8.3. Design retention alongside rollback

Product teams decide how many versions must be retained for rollbacks, legacy customer support, or audits. Platform teams translate those requirements into cleanup policies, blob store quotas, and compaction/backup schedules.

Example: Payments retains snapshots for 14 days and dev images for 21 days; production releases stay at least 12 months or per compliance mandates; every currently deployed or rollback-eligible release is protected from cleanup. These numbers are **illustrative examples**—tailor them to real SLAs and legal requirements.

For Docker, deleting tags/manifests and reclaiming blob space may happen asynchronously; backends may require cleanup/compaction tasks per version capabilities. Never measure cleanup success solely by a name vanishing from the UI.

## 9. Data isolation, storage, and operational impact

### 9.1. Separate repositories do not guarantee physical isolation

Two hosted repositories can share the **same blob store** or database/instance. If one repository balloons, suffers storage errors, or hits quotas, sibling repositories can be impacted. Repository-level permissions and cleanup **do not create separate fault domains**.

Where strict data isolation is required, evaluate:

- Blob stores, capacity, quotas, encryption, and backup/restore requirements.
- Databases, clusters, nodes/instances, storage backends, and edition HA limits.
- Ingress/registry connectors, SSO/RBAC, network isolation across tenants and CI systems.
- Data residency/geography, operational role separation, and audit logging.
- Blast radius of instance-wide backup/restore on unrelated products.

A separate repository suffices to separate **publish permissions**. If two business units require complete independence of data, downtime, administration, and compliance, they may need separate **instances/clusters**—an architectural decision carrying higher cost.

### 9.2. Sizing and storage drivers

Total storage goes beyond self-published artifacts:

~~~text
Approximate storage =
    hosted artifacts + metadata
  + proxy cache + metadata
  + Docker layers / manifests
  + storage overhead, history / soft-delete lag per backend
  + growth headroom and operational buffer
~~~

This is an **estimation model**, not a substitute for actual Nexus/blob storage metrics. Docker layers may be shared/deduplicated depending on backend mechanics; caches depend on workload and upstreams. Measure real usage, weekly growth rate, daily requests, cache miss rates, and backup footprints.

Nexus Community Edition also carries product usage limits under Sonatype terms; creating extra repositories does not bypass instance-level thresholds. If component counts or request rates grow rapidly, or if HA, SSO, and advanced policies are needed, evaluate edition/architecture and licensing before scaling.

## 10. Migrating from a flat model to a governed model

Suppose an organization currently uses **one Maven hosted repository** named `maven-internal`, where all CI jobs publish both snapshots and releases together. As products and audit requirements grow, they want hosted repositories separated by product and lifecycle.

A safe migration path:

1. **Inventory:** catalog repositories, groups/members, upstreams, component counts, CI jobs, roles/tokens, consumers hardcoding URLs, and releases needed for rollback.
2. **Classify:** assign owners, products, lifecycles, and trust policies; isolate packages lacking clear provenance.
3. **Design target state:** create needed release/snapshot hosted repos, shared proxies, and groups; document permissions, retention, blob stores, upstreams, and member order.
4. **Test in non-production:** verify Maven/npm/Docker resolution and publishing with real service accounts; test duplicate versions, 401/403/404, upstream outages, and cleanup.
5. **Reconfigure CI/CD:** migrate consumer read endpoints per project plan; switch publish jobs to target hosted repos with least-privilege tokens. Keep legacy read endpoints during transition as needed to avoid breaking active builds.
6. **Migrate approved artifacts:** use Sonatype-supported export/copy/republish methods per format, verifying checksums/digests, metadata, and history. Never assume manually copying blob files to a new backend constitutes a valid migration.
7. **Run parallel observation:** monitor resolver behavior, CI errors, request logs, cache hits/misses, and migration progress; confirm production artifacts pull cleanly by digest/version.
8. **Lock and retire legacy sources:** restrict writes on old repositories, announce deprecation dates, confirm zero remaining consumers, and decommission via change approval with backups/rollback ready.

### Illustrative Maven endpoint change

~~~xml
<!-- In Payments CI ~/.m2/settings.xml: use approved group only -->
<settings>
  <mirrors>
    <mirror>
      <id>nexus-payments-read</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-payments-read/</url>
    </mirror>
  </mirrors>
</settings>
~~~

POM `distributionManagement` or release tool publish configs must target the **destination hosted repository**, with credentials pulled from CI secret stores. Never grant broad `add/edit/delete` across all hosted repos just to speed up migration; use a dedicated, time-bound, logged migration identity.

## 11. Validating the design before production rollout

A repository design is ready only after proving **read paths, write paths, deny paths, and recovery paths** through testing.

| Test case | How to execute | Expected outcome |
|---|---|---|
| Read shared library | Analytics CI resolves shared JAR via group | Gets right version without publish token |
| Team write isolation | Analytics CI tries publishing to Payments hosted | Receives `403` or policy rejection |
| Snapshot publishing | Payments integration CI publishes its snapshot | Succeeds; absent from restricted release paths |
| Approved release publishing | Protected-tag release CI pushes JAR/image | Lands in target hosted; commit/version/checksum/digest logged |
| Overwrite prevention | Re-publish same release version under policy | Rejected or handled per immutability policy |
| Name collision resolution | Test internal and external packages sharing name | Selected per source policy; unexpected results flagged |
| No upstream bypass | Runner tries reaching external registry directly | Blocked by network/process policy |
| Safe cleanup | Test policy on test repo while keeping deployed version | Rollback artifacts stay intact; test data purged on schedule |
| Restore | Restore test data including metadata and blobs | Artifacts readable with matching checksums/digests |
| Proxy outage | Simulate upstream disconnection | Cache-hit/miss behavior understood; right owner alerted |

Test with **real service accounts and real clients**. Uploading as `admin` in the UI does not prove a release runner can upload. Downloading on a developer laptop with a warm local cache does not prove the Nexus group works.

### Metrics to track

- Count of repositories/groups and **valid active owners**; ownerless repositories are operational liabilities.
- Hosted/proxy storage consumption, growth rate, and artifacts eligible for cleanup.
- HTTP `401/403/404/5xx`, latency, and cache misses by format, team, or endpoint.
- Releases with recorded checksums/digests, gate evidence, and percentage of deployments pinned to stable versions/digests.
- Frequency of group member/upstream changes and wrong-dependency incidents.
- Backup/restore verification outcomes and actual recovery times.

## 12. Common design mistakes

**Mistake 1 — Giving every team its own copy of every public proxy.** This duplicates caches and spreads upstream credentials across many places. Split proxies only when distinct policies, access boundaries, or fault isolation are proven necessary.

**Mistake 2 — Naming a repository `trusted` and letting everyone publish.** Trust depends on provenance, permissions, policies, and evidence; a hosted name is just an administrative label.

**Mistake 3 — Treating groups as default write endpoints.** The common, governable pattern uses groups for reads and hosted for publishes. Verify format/edition support before attempting group writes.

**Mistake 4 — Copying artifacts into a separate repository per environment.** Staging and production should share the exact approved binary/digest when pursuing build-once-deploy-many; CD and deployment permissions provide environment boundaries.

**Mistake 5 — Granting CI delete rights on releases for convenient cleanup.** Retention and deletion approvals belong to designated owners. A leaked CI build token must never be able to wipe artifact history.

**Mistake 6 — Backing up disk files without metadata.** Nexus links metadata and blobs; backups/restores must stay consistent per official docs and be rehearsed rather than copying files mid-write.

**Mistake 7 — Changing group members without testing resolution.** Under overlapping names or versions, member ordering and metadata can shift which artifact resolves; peer review and integration tests must verify resolution.

## 13. Practice exercise: designing repositories for three teams

### Prompt

A company has:

- **Platform:** administers Nexus, upstream registries, and backups.
- **Core Libraries:** publishes shared Maven JARs requiring 18-month release retention.
- **Payments:** consumes shared JARs, builds an internal JAR and a Docker image; keeps snapshots 14 days and release images at least 12 months.
- **Analytics:** uses public npm packages, publishes a private npm package, and should read only approved Core libraries.
- Policies: Pull requests are read-only. Only protected release CI may publish releases; all external dependencies must route through Nexus; never deploy images from uncontrolled mutable tags.

**Learner tasks:**

1. Propose hosted/proxy/group repositories for Maven, npm, and Docker; list format, type, owner, trust level, retention, and consumers for each.
2. Diagram read paths for Payments and Analytics; separate publish paths for Core, Payments, and Analytics.
3. Build a role matrix covering PR runner, integration runner, release runner, CD runtime, and Platform admin.
4. Describe the flow from Maven snapshot to release, and from Docker dev image to production using the exact approved digest.
5. Resolve a case where an internal package collides with a public proxy package; explain how to prove Nexus/clients do not pick the wrong source.
6. Outline tests for upstream proxy outage, read-only hosted, revoked publish token, and accidental cleanup of a rollback version.
7. Evaluate whether Payments needs a dedicated Nexus instance/cluster based on SLA, data isolation, budget, and shared blob store limits.

### Guided solution

A clean solution uses **one Platform-managed proxy per upstream/format**, separate hosted release/snapshot repositories where policies differ, consumer-oriented groups, and roles writing strictly to designated hosted targets. Core Libraries publishes via its own CI; Payments and Analytics hold **read** access to Core releases without write rights. Dev snapshots and stable releases carry separate retention and immutability rules. CD pulls Docker images via verified, tested digests. Groups carefully govern member order, lock dependency sources, and block public bypasses. Separate instances are justified only when isolation needs exceed repository, blob store, and RBAC boundaries.

## References

- [Sonatype Nexus Repository — official documentation](https://help.sonatype.com/en/sonatype-nexus-repository.html): repository management, hosted/proxy/group, permissions, and operations.
- [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html): repository management concepts, formats, and configuration components.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local/remote repositories, snapshots, and releases.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): mirrors and server credentials.
- [npm — Configuring npm](https://docs.npmjs.com/cli/v10/using-npm/config): registries and client configuration loading.
- [Docker — Image digests](https://docs.docker.com/dhi/core-concepts/digests/): why images should be pinned by digest.
- [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): provenance principles and artifact trustworthiness.
