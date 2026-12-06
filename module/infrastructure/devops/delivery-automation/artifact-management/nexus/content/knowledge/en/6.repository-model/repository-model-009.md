# Avoiding repository sprawl without clear governance boundaries

## 1. Objective: manage repositories by accountability, not project count

In a Sonatype Nexus Repository instance serving Maven, npm, Docker, and CI/CD, teams frequently request new repositories whenever a new project, pipeline, branch, or environment appears. At first, giving each one its own repository feels simple. Over time, administrators struggle to answer: **who owns it, who can publish, who can read, which retention policy applies, and which repositories are still in use?**

This lesson in the **Repository model** chapter guides you in designing a right-sized set of repositories with explainable, verifiable governance boundaries. The goal is not minimizing repository count at all costs. The goal is that **every repository has a clear reason to exist and a clear owner**.

After this lesson, you can:

- Distinguish boundaries across **repositories**, **namespaces/packages**, **access permissions**, **release policies**, **retention**, and **blob stores**.
- Decide when to reuse hosted/proxy/group repositories, when to apply content selectors, and when to create a new hosted or group repository.
- Design clean topologies for Maven, npm, and Docker instead of creating one repository per project.
- Spot duplicate proxies/repositories, overlapping groups, fragile CI configurations, and unowned repositories.
- Establish controlled workflows for requesting, approving, inventorying, retiring, and consolidating repositories.

> **Core principle:** Create a repository only when you need **distinct, demonstrable operational and governance boundaries**. Team names, service names, or branch names are package/organizational metadata and do not by themselves justify dedicated repositories.

## 2. Understanding layering boundaries in Nexus Repository

A repository is not an arbitrary folder. Nexus enforces **formats**, **types**, and **policies** that directly govern how clients resolve and publish artifacts.

| Layer | Function | Examples | Always need a new repo? |
|---|---|---|---|
| **Format** | Defines protocol, package naming, metadata, client commands | Maven2, npm, Docker/OCI | Usually requires a format-matched repo; groups cannot arbitrarily mix formats |
| **Type** | Defines artifact flow direction | hosted, proxy, group | Distinguish hosted for publishing, proxy for upstreams, group for reading |
| **Repository** | Configuration boundary for type/format, URL, policy, membership, permissions | `maven-releases`, `npm-central-proxy` | Create only when boundaries genuinely differ |
| **Namespace/package/image path** | Distinguishes artifacts across projects/teams inside one repo | `com.acme.payments`; `@acme/payments`; `team/payments` | Usually **no** new repo needed |
| **Role/privilege/content selector** | Restricts users, actions, or content paths | Team A can publish only under its own namespace | Usually reuses repo, though privilege scope must be tested |
| **Group repository** | Aggregates same-format repos behind one client URL | `maven-public`, `npm-all` | Create when consumer groups require distinct source sets |
| **Blob store** | Physical backend storing artifact bytes and related data | Filesystem, supported object storage | **Do not** create a separate blob store per repository by default |

For example, two Java projects with Maven coordinates `com.acme.billing:api:1.2.0` and `com.acme.inventory:api:3.1.0` can **both publish into `maven-releases`** while remaining cleanly separated by `groupId/artifactId/version`.

In npm, `@acme/billing` and `@acme/inventory` are distinct packages within one registry. In Docker, `registry.example.org/team-a/billing:1.2.0` and `registry.example.org/team-b/inventory:3.1.0` are two image paths that can coexist in one Docker hosted repository if permission and retention rules align.

### 2.1. Hosted, proxy, and group solve different problems

~~~mermaid
flowchart LR
  DEV["Developer / CI (download)"] --> G["Group: maven-public"]
  G --> HR["Hosted: maven-releases"]
  G --> HS["Hosted: maven-snapshots"]
  G --> PX["Proxy: maven-central-proxy"]
  PX --> U["Maven Central (upstream)"]
  CI["CI publisher"] --> HR
  CI --> HS
~~~

- **Hosted** holds organization-published artifacts. For Maven, separating `releases` and `snapshots` enables distinct version/redeploy rules and retention.
- **Proxy** fronts an upstream and caches content so users do not connect directly to public registries. One proxy can serve **multiple groups and teams**.
- **Group** provides a consolidated read URL. Member order matters: Nexus searches in order and may select an artifact from an earlier member. For Maven, typically place **local hosted ahead of external proxy**.

**Never publish to a group or proxy.** Release pipelines must target the right **hosted repository**. Developers and CI download builds generally read from group URLs to minimize configuration points.

### 2.2. Things that are NOT repositories

Do not create a new repository just for:

- A new `com.acme.foo` namespace inside the same Maven release repository.
- A new npm project with scope `@acme` or a new package.
- A Docker microservice with path `team/service` and version tags.
- A Git `feature/*` branch or single pipeline run.
- A team wanting a custom URL while sharing **identical dependency sources, permissions, and policies** with another team.
- A new blob store per repository; blob stores are storage boundaries with distinct performance and backup trade-offs.

When isolating **confidential read access**, legal mandates, distinct upstreams, distinct retention, or distinct publish restrictions, a separate repository may be the right choice. Do not force consolidation at all costs.

## 3. Consequences of uncontrolled repository sprawl

Suppose a company has 12 Java teams, and each creates `<team>-releases`, `<team>-snapshots`, `<team>-central-proxy`, and `<team>-public`. Maven alone balloons to **48 repositories**, with duplicate proxies pointing to Maven Central and near-identical groups.

Operationally, high repository counts may not break immediately. The issue is that **configuration complexity grows linearly while interactions across configs grow even faster**:

| Symptom | Cause | Real-world impact |
|---|---|---|
| Duplicate proxies to the same upstream | Each team builds its own `maven-central-proxy` | Fragmented caches; hard to standardize TLS, credentials, and routing rules |
| Bloated groups with unneeded members | One giant group for all teams | Slower resolution; hard to trace where artifacts originated |
| Overlapping coordinates across multiple hosted repos | No namespace rules or member-order governance | Groups can pull versions from unintended sources |
| Overly broad CI credentials | Pipelines granted `*` for convenience | Higher risk of accidental overwrites, deletions, or cross-team reads |
| Inconsistent cleanup policies per repo | No standard retention/snapshot rules | Active releases deleted or stale artifacts lingering forever |
| Ownerless repositories | Projects end while repos linger | Nobody knows whether to retire, archive, or delete |
| Blob stores split per repository | Confusing storage boundaries with repositories | High overhead for management, cleanup, indexing, and backups |
| Pipelines hardcoding many URLs | No standard download endpoints | Upstream changes or Nexus migrations require editing countless pipelines |
| Documentation and audits fall behind | No lifecycle process for creation, changes, retirement | Difficult compliance, permission, and provenance tracking |

Sonatype recommends **avoiding duplicate proxies to the same URL**, **reusing proxies** across groups, **keeping groups lean**, and ordering local hosted ahead of proxies. These are architectural best practices for Nexus, not mere naming tips.

## 4. Decision framework: do we really need a new repository?

When a team asks "we need our own repo," evaluate **boundaries** rather than reacting to the team name.

### 4.1. Six mandatory questions before approval

| Question | Reuse existing repo when... | Justifies a new repo when... |
|---|---|---|
| **1. Different format/type?** | Same Maven hosted release, npm hosted, or Docker hosted | Different format/type needed due to protocol or flow direction |
| **2. Who reads, who writes?** | Same read audience; write separation fits namespace privileges | Confidential data or tenant isolation must block cross-reads |
| **3. Different upstream/trust level?** | Same public registries and routing policies | Private/partner upstreams or stricter supply-chain rules |
| **4. Different release rules?** | Same immutability/redeploy and version rules | One allows mutable snapshots while the other forbids release overwrites |
| **5. Different retention/backup/SLA?** | Same retention, cleanup, recovery targets | Regulatory holds, longer retention, storage zones, or distinct DR goals |
| **6. Clear ownership/operations?** | Ownership, support, and costs sit under the same team | Separate owner with distinct accountability and approval workflows |

**A valid request must state a testable boundary difference:** e.g., "Finance images must be readable only by accounts holding Finance-specific roles." "Team A wants its own URL" is rarely enough.

Not every requirement should be solved with content selectors. Sonatype recommends using **content selectors primarily for namespace-scoped write permissions**, while **isolating confidential reads** is cleaner with separate hosted repositories and explicit read privileges. Crucially, Nexus privileges are **additive**: a broad role overrides restrictions from a narrower selector.

### 4.2. Recommended decision tree

~~~mermaid
flowchart TD
  A["New repository request"] --> B{"Different format or type?"}
  B -->|Yes| C["Create format/type-matched repository"]
  B -->|No| D{"Confidential read, compliance, or tenant boundary?"}
  D -->|Yes| E["Consider dedicated hosted and restricted group"]
  D -->|No| F{"Different upstream, publish, retention, or SLA?"}
  F -->|Yes| G["Consider dedicated repo or verified separate group"]
  F -->|No| H{"Need namespace-scoped write control?"}
  H -->|Yes| I["Use content selector + scoped role"]
  H -->|No| J["Reuse existing repo/group"]
  C --> K["Assign owner, permissions, retention, backup, review date"]
  E --> K
  G --> K
  I --> K
  J --> K
~~~

This tree is a **suggested governance process**, not an automated provisioning script. Every creation branch must assess impacts on clients, secrets, upstreams, groups, storage, and backups.

## 5. Baseline model for teams using Maven, npm, and Docker

Suppose an organization deploys Java/Node.js services and Docker images through CI/CD. A manageable **starting topology**:

| Format | Repository | Type | Purpose |
|---|---|---|---|
| Maven2 | `maven-releases` | Hosted | Internal release libraries, preferably immutable |
| Maven2 | `maven-snapshots` | Hosted | Development snapshots, shorter retention |
| Maven2 | `maven-central-proxy` | Proxy | Caches Maven Central |
| Maven2 | `maven-public` | Group | Shared read endpoint: hosted ahead of proxy |
| npm | `npm-hosted` | Hosted | Internal `@company/*` packages |
| npm | `npmjs-proxy` | Proxy | Caches public npm registry |
| npm | `npm-all` | Group | Shared read endpoint for Node.js apps |
| Docker | `docker-hosted` | Hosted | CI-built release images |
| Docker | `dockerhub-proxy` | Proxy | Caches external registry images as configured |
| Docker | `docker-all` | Group | Shared pull endpoint when supported and tested |

This is an **illustrative 10-repository baseline across three ecosystems**, not a rigid formula. A Maven-only organization can start with just the four Maven repositories. Sensitive data, regulated units, segmented networks, or stricter security policies naturally require more repositories.

### 5.1. Shared multi-team layout

~~~mermaid
flowchart TB
  subgraph Publishers["Publishing sources"]
    B1["CI Payments"]
    B2["CI Catalog"]
    B3["CI Billing"]
  end
  subgraph Nexus["Nexus Repository"]
    MH["Maven hosted releases"]
    MS["Maven hosted snapshots"]
    MP["Maven Central proxy"]
    MG["Maven public group"]
  end
  PUB["Maven Central"] --> MP
  B1 --> MH
  B2 --> MH
  B3 --> MS
  MH --> MG
  MS --> MG
  MP --> MG
  MG --> CON["Dev / CI / CD resolve"]
~~~

This lets one proxy serve multiple teams, pipelines publish to hosted under scoped permissions, and clients read through a stable group endpoint. Design member order and namespaces carefully to prevent collisions between hosted and proxy.

### 5.2. Maven: separating releases, snapshots, and project namespaces

Instead of creating `billing-releases` and `inventory-releases`, separate packages by coordinates:

~~~text
maven-releases (hosted)
  com/company/billing/service-api/1.4.0/service-api-1.4.0.jar
  com/company/inventory/stock-api/2.1.0/stock-api-2.1.0.jar

maven-snapshots (hosted)
  com/company/billing/service-api/1.5.0-SNAPSHOT/...
~~~

Pipelines target hosted via `distributionManagement`:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Clients resolve through the group:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Tie publish rights to service accounts or content selectors restricted to each team's owned namespace, keeping credentials in CI secrets. **Fixed release versions** should enforce overwrite protection, while snapshots follow a separate cleanup lifecycle. Whenever Teams A and B share a hosted repository, verify Team A's account **cannot publish** to Team B's coordinates.

### 5.3. npm: scopes are package namespaces, not new repositories

Multiple teams share `npm-hosted` and `npm-all`:

~~~text
npm-hosted:
  @company/billing-client@1.2.0
  @company/catalog-client@3.0.1

npmjs-proxy:
  lodash, express, ...

npm-all (group):
  npm-hosted + npmjs-proxy
~~~

Default read config in `.npmrc`:

~~~ini
registry=https://nexus.example.org/repository/npm-all/
~~~

Publish commands target hosted directly:

~~~bash
npm publish --registry=https://nexus.example.org/repository/npm-hosted/
~~~

A new team publishing `@company/checkout` typically only needs **scoped write permissions for its namespace** and versioning conventions. Create a separate hosted repository only when read isolation, retention, or independent governance truly requires it.

For npm, audit `publishConfig.registry`, scoped registries, lockfiles, and secrets: overlapping configs can cause clients to publish to an unintended URL.

### 5.4. Docker: image paths and connectors vs. separate repositories

One Docker hosted repository can hold multiple images:

~~~text
registry.example.org:5001/team-a/payments:1.4.0
registry.example.org:5001/team-b/catalog:2.3.0
~~~

`:5001` is an **illustrative connector port**. In Nexus, Docker clients use dedicated hosts/ports or reverse-proxy routes; never paste Maven URLs like `/repository/maven-releases/` into Docker commands.

Separate `docker-hosted` for internal images from `dockerhub-proxy` for external image caching. A Docker group can expose a single read endpoint when supported and configured; test auth, tags, manifests, and layer blobs thoroughly.

When multiple teams push to one Docker hosted repository, content selectors must cover `/v2/...` API paths, manifests, tags, and blobs accurately. **Do not assume image path prefixes provide watertight security before testing both push and digest-based pulls**. For confidential customer or business-unit images requiring read isolation, a dedicated hosted repository provides clearer boundaries.

## 6. Using groups to unify reads without losing control

Groups **reduce the number of endpoints clients must track**. They are not "a bucket containing every package from anywhere."

### 6.1. Group design rules

1. **Aggregate only repositories of a supported matching format.** A Maven group is not a mixed registry for npm and Docker.
2. **Place internal hosted ahead of proxy** when internal artifacts take precedence; establish collision defenses against upstreams.
3. **Avoid unneeded members.** Every extra proxy can add search overhead and resolution cost.
4. **Create separate groups for genuinely distinct consumer audiences.** For example, a pilot team needing a partner proxy that other teams must not access.
5. **Prevent group/proxy loops.** Audit remote URLs and nested groups to avoid circular proxies.
6. **Test group permissions.** Users holding group read access can read member content **through the group endpoint**, even without direct member access.

Example:

~~~text
maven-public (general group)
  1. maven-releases
  2. maven-snapshots
  3. maven-central-proxy

maven-partner-read (group for authorized consumers)
  1. maven-releases
  2. partner-maven-proxy
  3. maven-central-proxy
~~~

A separate group is created **because source sets and read permissions differ**, not to put a team name into a URL. Before adding a partner proxy, review upstream security, Nexus-to-partner credentials, HTTPS/TLS, and routing rules.

### 6.2. Routing rules and dependency confusion

When internal packages share names/coordinates with public ones, an unconstrained proxy can become an unintended source. **Routing rules** restrict which paths/namespaces a proxy queries upstream—for instance, blocking internal `com/company/*` on a public Maven proxy or allowlisting only approved external namespaces.

Routing rules and group ordering must pair with **organizational namespace policies**. Placing hosted first alone does not eliminate dependency confusion, especially if an internal artifact has not yet been published or metadata diverges.

## 7. Access control: where do real boundaries sit?

Nexus uses **role-based access control (RBAC)** spanning repository content, repository admin, and system privileges. Permissions are **additive** across roles: one broad role can nullify a narrow content selector.

| Example role | Allowed actions | Avoid granting |
|---|---|---|
| `developer-consumer` | Read/browse groups with approved dependencies | Publish, delete, repo-admin |
| `ci-publisher-maven` | Add to target hosted and pipeline namespace | Edit/delete across all hosted, admin |
| `ci-publisher-npm` | Publish internal packages in assigned scope | Repo admin or cross-format wildcards |
| `ci-publisher-docker` | Push images to authorized paths | Push/delete other teams' images |
| `security-auditor` | View catalogs and reports per assigned scope | Editing group membership or cleanup |
| `repository-admin` | Manage repos, remotes, permissions, storage | Using admin credentials as CI tokens |

In Nexus, privileges such as `nx-repository-view-{format}-{repository}-read`, `...-add`, and `...-delete` govern content actions, while `nx-repository-admin-...` governs configuration. Exact names/displays vary by version.

### 7.1. When do content selectors reduce hosted repository count?

If all teams are **allowed to read** one another's packages but may only **write** their own, you can share one hosted repo with namespace-scoped privileges:

~~~text
Hosted: maven-releases

Team Payments:
  Can read: appropriate group/hosted
  Can publish: com/company/payments/*

Team Inventory:
  Can read: appropriate group/hosted
  Can publish: com/company/inventory/*
~~~

This illustrates **logical policy**, not a copy-pasteable CSEL expression. Real selectors must use valid Content Selector Expression Language (CSEL), exact paths, and system-supported privileges. Test add, edit, and delete with simulated service accounts.

Content selectors are **not deny rules**. If an account also holds a wildcard privilege on that hosted repository, namespace write restrictions cease to apply.

### 7.2. When is a dedicated hosted repository mandatory?

Suppose Legal stores packages containing code that other teams must never read. Putting them inside a hosted repo exposed through `npm-all` cannot be fixed with a write-only content selector.

A cleaner design:

~~~text
npm-hosted-common -> npm-all (general teams)
npm-hosted-legal  -> npm-legal-read (authorized users)

CI Legal -> publishes only to npm-hosted-legal
General consumers -> no read access to any group containing legal
~~~

Audit every group membership and wildcard role; accidentally adding `npm-hosted-legal` into `npm-all` breaks confidentiality **through the group endpoint**. Separate repositories work only when privileges and group topologies stay aligned.

## 8. Retention, immutability, backups, and blob stores

Separating repositories is sometimes warranted to split **data lifecycles**, but never confuse repositories with blob stores.

| Requirement | Recommendation | Rationale |
|---|---|---|
| Critical Maven releases needing long rollback | Hosted releases with overwrite protection, long retention | Immutable, reproducible artifacts |
| Frequently changing snapshots | Separate hosted snapshots with targeted cleanup | Prevent snapshots from cluttering/overwriting releases |
| Large public proxy caches | Share one proxy per format with tuned cache and cleanup | Avoid duplicating data and upstream queries |
| Large, fast-growing Docker images | Consider dedicated blob store or retention profile after measuring | Isolate I/O and backup footprints |
| Regulated artifacts with strict RPO/RTO | Consider dedicated hosted and storage/DR after assessment | Compliance and recovery SLAs |
| Teams sharing SLAs and storage tiers | Share hosted and blob stores appropriately | Simpler operations |

Nexus allows multiple repositories to share a blob store. Per Sonatype **Storage Planning** guidance, avoid **creating one blob store per repository** by default; excessive blob stores add cleanup/indexing overhead and can impact database performance. Split blob stores by format, Docker volume, criticality, or storage tier only with supporting capacity, performance, and backup evidence.

### 8.1. Intentional cleanup

Cleanup policies identify items eligible for deletion based on configured criteria. Capabilities and policy assignment vary by edition/version; **never assume every edition exposes identical cleanup features**. Check entitlements and docs for your Nexus version before automating.

A sound workflow:

1. Define retention per artifact class and release/rollback requirements.
2. Assign cleanup policies to matching repositories—keep releases and snapshots separate where constraints differ.
3. Schedule cleanup tasks and monitor affected components.
4. Where soft deletion is used, run blob store compaction to reclaim physical disk space.
5. Verify consumers/CD can still access artifacts within retention windows.

**Never use cleanup to "fix sprawl" without verifying which repositories hold active releases.** Space reclamation must protect required data and recoverability.

### 8.2. Backup by data criticality

Hosted repositories hold organization-created artifacts; losing them breaks rollbacks and internal library builds. Proxies have upstreams, yet caches remain vital when upstreams fail. Repository owners must verify:

- Does this repository's data require backups?
- Which blob store holds its bytes, and which database holds its metadata?
- Are database, blob, and configuration backups taken consistently?
- Have restores and subsequent artifact pulls been rehearsed?
- Do RPO/RTO targets match dependent teams' recovery needs?

Never assume backing up one blob store allows restoring a single repository in isolation. Follow Sonatype-supported backup/restore procedures for your deployment model.

## 9. Standardizing names, ownership, and repository catalogs

Names should let operators infer format, role, and scope; avoid cryptic abbreviations or volatile details.

Suggested convention:

~~~text
<format>-<purpose>[-<scope>]

maven-releases        # hosted, stable releases
maven-snapshots       # hosted, snapshots
maven-central-proxy   # proxy Maven Central
maven-public          # shared read group
npm-hosted            # hosted internal npm
npmjs-proxy           # proxy npmjs
npm-all               # npm group
docker-hosted         # hosted internal images
dockerhub-proxy       # proxy Docker Hub
docker-all            # shared Docker read group
npm-legal-hosted      # exception: confidential/isolated data
~~~

**Do not use folder names or project codes as the sole criterion.** For the same `format` and `purpose`, reuse repositories unless ACLs, retention, upstreams, SLAs, or compliance diverge. Names also never replace ownership metadata.

### 9.1. Minimal repository catalog schema

Maintain a **repository catalog** owned by the Nexus platform team. Example fields:

| Field | Meaning | Example |
|---|---|---|
| `repository_name` | Unique name in Nexus | `maven-releases` |
| `format/type` | Maven2, npm, Docker; hosted/proxy/group | Maven2/hosted |
| `business_owner` | Accountable for business/data value | Platform Engineering |
| `technical_owner` | Supports configuration and incidents | Artifact Operations |
| `consumers/publishers` | Permitted readers/writers and service accounts | Approved CI pipelines |
| `upstream_url` | External source for proxies, if applicable | Maven Central |
| `members_order` | Members and order for groups | Hosted, snapshot, proxy |
| `deployment_policy` | Allow/forbid overwrites, read-only | Disable redeploy |
| `retention/cleanup` | How artifacts are kept and purged | 24-month releases (example only) |
| `blob_store/backup` | Storage pool and recovery plan | Shared blob store, daily backup |
| `sensitivity` | Internal, shared, restricted | Internal |
| `review_date` | Next audit of permissions and usage | Quarterly |
| `decommission_owner` | Who approves retiring or merging | Business owner |

Retention/backup values above are illustrative; base real settings on organizational policy and compliance. Never store upstream passwords, tokens, or secrets inside the catalog.

## 10. Governed repository creation process

### 10.1. Repository request template

Use a concise template in tickets or infrastructure pull requests:

~~~yaml
# Example review record; NOT a Nexus REST API payload.
request:
  requester_team: "Legal Platform"
  contact_owner: "legal-platform-oncall"
  format: "npm"
  type: "hosted"
  proposed_name: "npm-legal-hosted"
  purpose: "Store npm packages with restricted read access"
  existing_repository_considered: "npm-hosted"
  why_reuse_not_sufficient: "General consumers must not read Legal packages"
  permitted_publishers: ["ci-legal-publisher"]
  permitted_readers: ["ci-legal-consumer"]
  consumer_group: "npm-legal-read"
  retention_rule: "Per Legal data retention policy"
  deployment_policy: "Disallow release overwrites"
  backup_restore_owner: "Platform Engineering"
  security_review_required: true
  review_date: "YYYY-MM-DD"
  retirement_trigger: "Product sunset or compliance scope change"
~~~

**Workflow:**

1. **Check existing repositories:** matching format/type, upstream, retention, and security classification.
2. **Try lighter alternatives:** namespaces, content selectors, roles, routing rules, adding members to existing groups, or creating a scoped read group.
3. **Document justification:** prove a concrete trust/operational boundary; name owners and handover criteria.
4. **Security/ops review:** privileges, group exposure risks, credentials, HTTPS, upstreams, blob store, cleanup, backups, and quotas.
5. **Provision via config management:** UI/API/IaC as supported; avoid direct DB or blob store edits.
6. **Test:** run with real publisher/consumer identities and unauthorized identities; verify read/write/publish/deny behavior.
7. **Update catalog and review schedule:** a repository enters production governance only once documented and monitored.

### 10.2. Acceptance permission matrix

| Test action | Consumer | In-scope publisher | Out-of-scope publisher | Repo admin |
|---|---|---|---|---|
| Resolve approved package | Allow | Per design | Per design | Allow |
| Publish own namespace/team | Deny | Allow | Deny | Per policy |
| Publish another team's namespace | Deny | Deny | Deny | Per policy |
| Delete release package | Deny | Usually Deny | Deny | Only via governed process |
| Modify group members or remote URL | Deny | Deny | Deny | Allow |

These are **target acceptance criteria**, not default Nexus roles. Configure roles/privileges to achieve them; for confidential read isolation, explicitly test whether any group leaks member contents.

## 11. Consolidating and retiring redundant repositories

Reducing repository sprawl in live environments requires a **zero-breakage process**, because pipelines often hardcode repository URLs and tokens.

### 11.1. Inventory before touching config

Capture per repository:

- Format/type, URL, upstream, group membership/order, blob store.
- Owners, justification, service accounts, roles/privileges.
- Usage traces from request logs, CI/CD configs, Maven/npm/Docker URLs, release records.
- Component/byte counts, actively used or retention-bound versions.
- Cleanup tasks, backups/restores, recent incidents, and group differences.

**Never conclude a repository is unused simply because it had no requests for a few days.** A repository holding rollback artifacts or quarterly releases may see rare traffic yet remain critical.

### 11.2. Example: consolidating duplicate upstream proxies

Before:

~~~text
team-a-central-proxy -> https://repo.maven.apache.org/maven2/
team-b-central-proxy -> https://repo.maven.apache.org/maven2/
team-c-central-proxy -> https://repo.maven.apache.org/maven2/

team-a-public, team-b-public, team-c-public
~~~

Target state:

~~~text
maven-central-proxy -> https://repo.maven.apache.org/maven2/
maven-public -> hosted releases/snapshots + maven-central-proxy
~~~

Safe steps:

1. **Verify** existing proxies genuinely match on upstream, credentials, routing rules, caching, and security policies.
2. **Pick a shared proxy** or create one cleanly if none fits; avoid abruptly changing existing upstream URLs.
3. **Identify** all pipelines/consumers using each endpoint and plan URL updates.
4. **Configure target group**, permissions, and member order; verify artifacts resolve cleanly from hosted and proxy.
5. **Run Maven resolve tests** in clean environments (not relying on `~/.m2`); inspect logs and checksums.
6. **Migrate CI/CD and teams gradually** to standard URLs, watching 401/403/404 errors and latency.
7. **Deprecate legacy repos formally** (update client configs, restrict writes if suitable); do not delete immediately.
8. **Decommission only** after owner confirmation, zero remaining dependencies, and verified recovery readiness.

### 11.3. Caution when consolidating hosted repositories

For hosted repositories, updating a group URL does not migrate data. Multiple hosted repos may store identical coordinates/versions with differing bytes or metadata. Before merging:

- Inventory **coordinates/versions/digests** and resolve conflicts.
- Preserve release immutability and provenance.
- Use supported export/import/migration methods; verify metadata, checksums, and permissions.
- Update `mvn deploy`, `npm publish`, and `docker push` targets separately from download paths.
- Confirm backups/restores and rollback plans before deleting legacy hosted repos.

Deleting a repository does not immediately reclaim blob space. Cleanup, soft deletion, and blob compaction follow distinct lifecycles; verify procedures before purging data.

## 12. Long-term governance: measure complexity, not just repo count

There is no **universal "ideal repository count."** Measure administrative cost and topology clarity instead.

| Suggested indicator | How to use | Review trigger |
|---|---|---|
| Repos lacking owner/review date | Periodic catalog audit | Owner departed or changed without handover |
| Proxies per upstream | Audit proxy URLs/credentials/routing | Multiple proxies duplicating identical function without policy cause |
| Groups with many members | Assess resolution speed and actual source needs | Overlong groups with duplicate or unused members |
| Wildcard credentials | Audit IAM/RBAC | CI holding admin, delete, or excessive cross-read rights |
| Repos without retention rules | Audit cleanup and compliance | Unchecked growth or risk to critical releases |
| Blob stores and cleanup tasks | Monitor size, latency, backup times | One blob store created per repository |
| Low-traffic repositories | Cross-check usage, release schedule, rollback needs | Flag for review, **do not rush to delete** |
| "Artifact not found" incidents | Classify by group order, upstream, cache, permissions | Unpredictable topology or inconsistent hardcoded URLs |

**Suggested governance cadence:** quarterly review of owners, permissions, upstream proxies, and groups; monthly review of storage growth, cleanup tasks, and CI accounts; per-release or migration checks of download and publish paths. Adjust frequency to organizational SLAs and risk.

## 13. Lab exercise: redesigning repositories for four teams

### 13.1. Prompt

An enterprise has four teams: `Payments`, `Catalog`, `Shipping`, and `Identity`. Each currently owns:

- Two Maven hosted repos: releases and snapshots.
- One Maven proxy pointing to Maven Central.
- One private Maven group combining those three repos.
- Separate npm hosted, npm proxy, and npm group despite using the same public registry.
- Docker images pushed under distinct paths, yet three teams want separate Docker hosted repos just for "cleaner browsing."

All teams read public and internal libraries from shared sources with no confidential cross-team separation—except `Identity`, which needs one **confidential** package repository readable only by a restricted consumer group. Releases must be immutable; snapshots have short retention.

**Task:** propose a redesigned topology specifying repository counts and justified exceptions. Do not alter live production systems in this exercise.

### 13.2. Suggested design and rationale

- **Shared Maven:** `maven-releases`, `maven-snapshots`, `maven-central-proxy`, `maven-public`. Separate teams via namespaces and scoped publish privileges.
- **Shared npm:** `npm-hosted`, `npmjs-proxy`, `npm-all`. Separate teams via scopes/package paths and scoped publish permissions.
- **Shared Docker:** `docker-hosted` for internal images, `dockerhub-proxy` when upstream caching is needed, and `docker-all` if consumers need a unified group endpoint and the environment supports it. Separate team images via namespace/path.
- **Identity exception:** one dedicated hosted repository for confidential packages plus a restricted read group **if needed**; keep this hosted repo out of shared groups. Apply dedicated permissions, cleanup, and backups.

With `docker-all` included, the shared core is **10 repositories**, plus Identity's confidential hosted repo (and optional group). Exact counts are **not fixed**: they depend on verified permission boundaries, formats, upstreams, and operational goals. Without Docker proxy/group, fewer repositories are needed.

### 13.3. PASS/FAIL evaluation sheet

| Criterion | PASS when... |
|---|---|
| No duplicate proxies | One shared proxy per upstream/format, or clear policy justification |
| Lean groups | Valid members, intentional order, no leaked confidential repos |
| Clean publish routing | Pipelines write to designated hosted repos, never to groups |
| Least privilege | Team A cannot write to Team B's namespace; general consumers cannot read Identity's restricted repo |
| Clear lifecycles | Releases, snapshots, and images follow approved retention/deletion rules |
| Sensible storage | Blob stores divided by real capacity/DR needs, not mechanically per repo |
| Clear ownership | Every repository has an owner, review date, and retirement path |
| Safe migration | URL cutover plan, artifact parity checks, and rollback ready before deleting legacy repos |

## 14. Self-check questions

1. **Two Java teams have different Maven namespaces but identical read permissions and retention. Do they need two releases hosted repos?** Usually no; share one hosted repo with namespaces and scoped publish rights.
2. **When should you create two same-format hosted repositories?** When confidential read isolation, distinct publish/retention rules, or independent operational constraints genuinely require it.
3. **A group includes a confidential repository, and a user holds group read access without direct read access on that confidential member. Could data leak?** Yes; group privileges can allow reading member contents via the group endpoint. Audit group memberships and effective roles.
4. **Are four separate proxies to Maven Central necessary for four teams?** Not by default; one proxy can serve multiple groups when policies and configs match.
5. **Does creating one blob store per repository bring default benefits?** No; Sonatype warns of performance overhead when blob stores are fragmented excessively.
6. **Can a content selector deny permissions already granted by a broad role?** No. Privileges are additive; remove the broad privilege from the role itself.
7. **Should you immediately delete a repository that received zero requests last week?** No; check owners, release cycles, rollback needs, retention rules, and CI/CD dependencies.
8. **Does creating a separate repository per Git branch make builds reproducible?** Not inherently. Immutable versions/digests, namespaces, release policies, and clear resolution paths matter far more than repository count.

## Sonatype references

- [Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): proxy reuse, group order, keeping groups lean, routing rules.
- [Repository Types](https://help.sonatype.com/en/repository-types.html): hosted, proxy, group, and access through groups.
- [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html): choosing formats/types and repository attributes.
- [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): deployment policies, remote storage, cleanup configuration.
- [Privileges](https://help.sonatype.com/en/privileges.html) and [Content Selectors](https://help.sonatype.com/en/content-selectors.html): RBAC, additive privileges, selectors, and read/write boundaries.
- [Content Selectors and Docker](https://help.sonatype.com/en/content-selectors-and-docker.html): special permission and path considerations for Docker push/pull.
- [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): retention, cleanup tasks, and space reclamation.
- [Storage Guide](https://help.sonatype.com/en/storage-guide.html) and [Storage Planning](https://help.sonatype.com/en/storage-planning.html): blob stores, avoiding over-fragmentation, backup/performance trade-offs.

*All repository names, team names, URLs, permissions, and retention durations in this lesson are illustrative examples. Before applying in production, verify your running version/edition, supported formats, licensed features, security policies, and organizational retention requirements.*
