# Repository naming, URL, and ownership conventions in Nexus Repository

## 1. Why are repository conventions part of architecture?

When a first team adopts Sonatype Nexus Repository, they might create repositories named `releases`, `snapshots`, and `public`. As the organization adds more Java, frontend, and container platform teams, generic names quickly become unmanageable: nobody knows which repository belongs to which team, which endpoint is for dependency downloads, where CI is allowed to publish, or who approves purging older artifacts.

This problem extends beyond how repositories appear in the Nexus UI. **A repository name becomes part of URLs and client configurations**, appearing across hundreds of `settings.xml`, `.npmrc`, CI pipeline, and deployment manifest files. Arbitrarily changing names, URLs, or ownership can break builds, block releases, or create permission confusion.

This lesson belongs to the **Repository model** chapter in the module on operating **Sonatype Nexus Repository** to manage, distribute, and control artifacts across Maven, npm, Docker, and CI/CD. It focuses on designing **repository naming, URL, and ownership conventions** that scale across teams while connecting to hosted/proxy/group types, retention policies, access control, backups, and troubleshooting.

### Learning outcomes

After completing this lesson, learners can:

1. Distinguish Nexus repository names from package coordinates, hostnames, download paths, and blob stores.
2. Propose a consistent naming convention based on **format**, **scope**, and **repository purpose**.
3. Publish stable endpoints for Maven, npm, and Docker, separating **read** and **write** paths.
4. Assign clear ownership for repositories, artifacts, infrastructure, and security decisions.
5. Maintain a repository registry record supporting onboarding, auditing, retention, and operations.
6. Plan repository renames, endpoint migrations, or ownership handovers in a testable, recoverable manner.

> All hostnames, team names, ports, and repository names below are **design examples**. They do not represent an already deployed Nexus system. When applying them, verify valid names, formats, features, and exact configuration options in your running Nexus Repository 3 version.

## 2. Name the right thing for the right object

A frequent problem is using the word "repo" interchangeably for a Nexus repository, a Maven package, an npm scope, a Docker registry, and physical file storage. Before defining conventions, separate them cleanly.

| Concept | Example | Meaning |
| --- | --- | --- |
| **Nexus repository name** | `maven-platform-releases` | Identifier of a specific repository in Nexus; typically appears in `/repository/<name>/` |
| **Repository format** | `maven2`, `npm`, `docker` | Protocol and data layout supported by the repository |
| **Repository type** | `hosted`, `proxy`, `group` | Whether the repository stores internal items, caches upstream, or aggregates members for reading |
| **Maven coordinates** | `com.example.platform:shared-api:1.4.0` | Identity of a Maven component; independent of repository name |
| **npm package identity** | `@platform/ui-kit@2.1.0` | Scope, package name, and version of an npm package |
| **Docker image reference** | `registry.example.internal/team/api:1.4.0` | Registry hostname, repository/image path, and tag; digest may replace tag |
| **Public base URL** | `https://nexus.example.internal/` | Entry point used by clients, typically behind a TLS reverse proxy |
| **Blob store** | `blobs-artifacts` | Where Nexus stores binary content, mapped to repositories via configuration |

For example, `maven-platform-releases` is **not** a Maven `groupId`. A library `com.example.platform:shared-api:1.4.0` can be stored inside `maven-platform-releases`, while consumers declare its true Maven coordinates rather than embedding the repository name in `groupId`.

Similarly, the Nexus Docker repository name `docker-platform-hosted` does not automatically mean Docker clients use that name as a hostname. How registries are exposed depends on Docker connectors, reverse proxies, and external URLs.

### 2.1. Three repository types and access directions

| Type | Role | Read/write convention |
| --- | --- | --- |
| **Hosted** | Nexus receives and stores artifacts published directly to the service | **Write** to hosted; **read** directly or through a group |
| **Proxy** | Nexus connects upstream and caches needed content | Typically **read** via group; not a target for CI internal publishing |
| **Group** | Aggregates multiple **same-format** repositories into a shared access point | Typically a **read endpoint**; not used as a publish target |

Within the same format, different repositories can have distinct trust levels and policies. Never dump every repository into one group simply because tooling allows it. Which repositories belong in a group should reflect consumer groups, trusted package sources, and access policies.

~~~mermaid
flowchart LR
  C["Maven consumer"] -->|"Resolve via standard URL"| G["maven-platform-public (group)"]
  G --> H1["maven-platform-releases (hosted)"]
  G --> H2["maven-platform-snapshots (hosted)"]
  G --> P["maven-central-proxy (proxy)"]
  P --> U["Maven Central"]
  B["CI producer"] -->|"Publish release"| H1
  B -->|"Publish snapshot"| H2
~~~

The diagram highlights a crucial relationship: **consumer URLs** point to the group; **publisher URLs** point to specific hosted repositories. Naming conventions should make this distinction obvious at a glance.

## 3. Questions to answer before naming a repository

Do not start by picking a short name. First clarify the repository's scope:

1. **Which format?** Maven 2, npm, Docker, or another Nexus-supported format.
2. **What purpose does it serve?** Storing releases, storing snapshots, caching upstream, aggregating reads, or isolating sensitive data?
3. **Who is the audience?** Entire company, business unit, team, product, or an isolated environment?
4. **Who publishes?** Which specific pipelines or service accounts hold write permissions?
5. **Who consumes?** Which teams, runners, or deployment systems need read permissions?
6. **Retention and immutability?** Releases need long retention; snapshots can be purged periodically; test images can have short lifecycles.
7. **URL stability?** If the owning team renames itself, does the URL stay fixed, or is a migration plan required?

The goal of classification is not creating dozens of repositories. Too many repositories increase admin, permission, and path overhead; too few make it hard to separate ownership, retention, and access boundaries. Create a new repository boundary only when there is a clear operational justification.

### 3.1. Criteria for splitting repositories

| Distinct requirement | Separate repository likely needed? | Example |
| --- | --- | --- |
| Immutable releases vs. constantly changing snapshots | **Usually yes** | Two Maven hosted repos with distinct version/deployment policies |
| Two teams needing independent upload permissions | **Possibly** | Separate hosted repos when namespace privileges cannot sufficiently isolate them |
| Caches from two upstreams with differing policies | **Possibly** | Separate proxies for public registry and partner registry |
| Same format, same policy, and same owner | **Not necessarily** | Multiple internal packages sharing one hosted repo |
| Dev/staging/production consuming the same tested release | **Not by default** | Keep one immutable release and have environments pull identical coordinates |
| Data under retention regulations or separate network zones | **Usually requires evaluation** | Separate repositories and permissions per trust domain |

A **production** environment does not automatically require its own Nexus repository. If your workflow is "build once, test, and deploy that exact artifact," splitting repositories per environment can introduce unnecessary copy or republish steps. Include environment tokens in repository names only when trust zones, permissions, or lifecycles genuinely differ.

## 4. A practical repository naming convention

### 4.1. Proposed formula

A readable pattern is:

~~~text
<format>-<scope>-<purpose>
~~~

Where:

- **format**: `maven`, `npm`, `docker` (human-friendly tokens; inside Nexus, Maven uses format `maven2`).
- **scope**: `platform`, `commerce`, `company`, `central`, `npmjs`, or an agreed source/scope name.
- **purpose**: `releases`, `snapshots`, `hosted`, `proxy`, `public`, `read`, etc., from an organization-defined vocabulary.

This is a **recommended internal convention**, not mandatory Nexus product syntax. Before creating repositories, verify valid characters and naming constraints in your running Nexus UI/API.

For clean URL and automation integration, use lowercase ASCII, hyphens, and no spaces. Avoid ambiguous names like `repo1`, `temp`, `test-new`, employee names, frequently changing project codenames, or acronyms understood by only one team.

### 4.2. Illustrative name catalog

| Nexus repository name | Format | Type | Role |
| --- | --- | --- | --- |
| `maven-platform-releases` | maven2 | hosted | Released platform libraries |
| `maven-platform-snapshots` | maven2 | hosted | Development builds of platform libraries |
| `maven-central-proxy` | maven2 | proxy | Cache from Maven Central |
| `maven-platform-public` | maven2 | group | Standard Maven read endpoint |
| `npm-frontend-hosted` | npm | hosted | Internal npm packages |
| `npm-npmjs-proxy` | npm | proxy | Upstream npm registry cache |
| `npm-frontend-public` | npm | group | Frontend npm read endpoint |
| `docker-commerce-hosted` | docker | hosted | Internal commerce images |
| `docker-dockerhub-proxy` | docker | proxy | Cache of Docker Hub images |
| `docker-commerce-read` | docker | group | Image pull endpoint for commerce |

In this catalog, **releases/snapshots** suffixes express Maven policy, while **hosted/proxy/public/read** suffixes express functional roles. Administrators must still verify the **actual type in Nexus**; names aid recognition, not enforcement.

### 4.3. Name by ownership scope, not by an individual on call

A name like `maven-phuong-releases` ties accountability to an individual and quickly goes stale when staff change teams. Instead, use stable product or team domains, such as `maven-payments-releases`. Real human contacts live in an ownership/rota registry and can be updated without changing URLs.

If the `payments` team later rebrands as `billing-platform`, you do not have to rename the Nexus repository immediately. **Path stability** usually matters far more than matching the latest org chart.

### 4.4. Organizational consistency

Publish a short naming dictionary and mapping document:

| Field | Example | Rule |
| --- | --- | --- |
| Format token | `maven` | One standard token per format |
| Scope token | `platform` | Team/product/source name from an approved list |
| Purpose token | `releases` | Used only for repositories configured with matching release policy |
| Repository name | `maven-platform-releases` | Unique within the Nexus instance; kept stable once published |
| Display purpose | "Released platform Java libraries" | Plain-language description for users |
| Owner | Platform Libraries | Named primary owning team and clear contact channel |

Not every company needs these exact tokens. What matters is **one consistent definition** and **never overloading one token with multiple meanings**.

## 5. Designing stable, publishable URLs

### 5.1. Separate public URLs from backend ports

Nexus may listen on an internal application port, commonly `8081`, while users access an HTTPS hostname:

~~~text
Public URL:    https://nexus.example.internal/
Proxy/Ingress: HTTPS 443
Backend:       Nexus web listener :8081 (illustrative)
~~~

Host ports, ingress rules, load balancers, or container ports can vary. **The URL published to consumers must be the address they actually reach**, never an internal port copied from installation screens.

A stable hostname lets you swap reverse proxies, migrate hosts, or change backend ports without editing every pipeline. For DNS and TLS, avoid relying on host IP addresses or ephemeral container hostnames.

### 5.2. Maven and npm: path formatting

For Maven and npm in Nexus Repository 3, repository URLs normally follow:

~~~text
https://nexus.example.internal/repository/<repository-name>/
~~~

Under the convention above, endpoints look like:

| Client | Operation | URL |
| --- | --- | --- |
| Maven consumer | Resolve dependencies | `https://nexus.example.internal/repository/maven-platform-public/` |
| Maven release publisher | Deploy | `https://nexus.example.internal/repository/maven-platform-releases/` |
| Maven snapshot publisher | Deploy | `https://nexus.example.internal/repository/maven-platform-snapshots/` |
| npm consumer | Install | `https://nexus.example.internal/repository/npm-frontend-public/` |
| npm publisher | Publish | `https://nexus.example.internal/repository/npm-frontend-hosted/` |

In practice, **public** is a suffix organizations often choose for a *group repository*—it does not mean anonymous read access is automatically enabled. A group named `maven-platform-public` can still require authentication. If `public` causes confusion, use `group` or `read` instead and document permissions explicitly.

Always use the **exact repository name** in the URL, including hyphens, and preserve trailing `/` where tooling expects it. If Nexus is served under a non-root context path, include that prefix per your reverse proxy configuration.

### 5.3. Maven: configuring read and write paths

A Maven consumer's `settings.xml` can route external repositories through the group:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-read</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-platform-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

`mirrorOf=*` tells Maven to route matching external repositories through the mirror; apply it only when the group covers all project dependencies. If projects use other dedicated repositories, design an appropriate mirror pattern. For authenticated repositories, define a matching `<server>` for `nexus-maven-read` with secret-protected credentials.

For producers, `pom.xml` declares deployment targets in `distributionManagement`:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-maven-releases</id>
    <url>https://nexus.example.internal/repository/maven-platform-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-maven-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-platform-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Both `id` values must match `<servers>` entries supplying publishing credentials in CI Maven settings. Versions ending with `-SNAPSHOT` deploy to `snapshotRepository`; releases use `repository`. Never use admin accounts for builds and never store passwords in POM files.

Example coordinates:

~~~text
com.example.platform:shared-api:1.4.0
~~~

map to a typical POM asset path in the Maven repository:

~~~text
/repository/maven-platform-releases/com/example/platform/shared-api/1.4.0/shared-api-1.4.0.pom
~~~

The Maven package identity remains `groupId:artifactId:version`; the repository URL merely tells clients **where to store and fetch it**.

### 5.4. npm: read registry and publish endpoint

Frontend projects can configure `.npmrc`:

~~~ini
registry=https://nexus.example.internal/repository/npm-frontend-public/
~~~

When publishing internally, pipelines target hosted:

~~~bash
npm publish --registry=https://nexus.example.internal/repository/npm-frontend-hosted/
~~~

Accounts and tokens must come from a secret manager or secure npm client auth settings. If a package uses a scope such as `@platform/ui-kit`, the scope belongs to the **npm ecosystem** and must be managed separately from Nexus repository names. Scope-to-registry mappings can be configured when needed, but having an npm scope does not require creating a separate hosted repository per scope.

### 5.5. Docker: separating repository name from registry endpoint

Docker clients do not use Maven/npm-style URLs like `/repository/docker-commerce-hosted/` as a registry name during `docker push`. They speak **Docker Registry HTTP API V2** and require a valid registry endpoint—externally exposed as an HTTPS hostname, or hostname plus published port:

~~~text
docker-push.example.internal
docker-read.example.internal
~~~

Illustrative architecture:

| Public hostname | Purpose | Docker repository | Backend |
| --- | --- | --- | --- |
| `docker-push.example.internal:443` | CI push | `docker-commerce-hosted` | Docker connector `:5001` |
| `docker-read.example.internal:443` | Consumer pull | `docker-commerce-read` | Docker connector `:5002` |

**5001 and 5002 are administrator-configured example ports**, not default Docker connector ports pre-enabled on every Nexus node. Reverse proxies must route each hostname to the right Docker repository and support `/v2/`, TLS, authentication, large upload bodies, and timeouts. Check Docker Bearer Token Realm and connector settings for your Nexus version (or path-based routing if supported and chosen).

Clients use the public addresses:

~~~bash
docker login docker-push.example.internal
docker tag billing-api:1.4.0 docker-push.example.internal/team/billing-api:1.4.0
docker push docker-push.example.internal/team/billing-api:1.4.0

docker login docker-read.example.internal
docker pull docker-read.example.internal/team/billing-api:1.4.0
~~~

`team/billing-api` is the **image name / repository path inside the registry**, not the Nexus repository name. For release stability, deploying by **image digest** is far stricter than relying on reassignable tags.

### 5.6. Name and path mapping diagram

~~~mermaid
flowchart TB
  subgraph Clients["Users and tools"]
    M["Maven / Gradle"]
    N["npm"]
    D["Docker client"]
    CI["CI/CD publishers"]
  end
  subgraph Public["Public HTTPS endpoints"]
    H["nexus.example.internal:443"]
    DR["docker-read.example.internal:443"]
    DW["docker-push.example.internal:443"]
  end
  subgraph NX["Nexus Repository"]
    MP["maven-platform-public (group)"]
    MH["maven-platform-releases (hosted)"]
    NP["npm-frontend-public (group)"]
    NH["npm-frontend-hosted (hosted)"]
    DG["docker-commerce-read (group)"]
    DH["docker-commerce-hosted (hosted)"]
  end
  M --> H
  N --> H
  CI --> H
  D --> DR
  CI --> DW
  H --> MP
  H --> MH
  H --> NP
  H --> NH
  DR --> DG
  DW --> DH
~~~

This is a **logical** flow map. In practice, Maven/npm requests are routed by repository path, while Docker hostnames route to dedicated connectors (or configured routing). Arrows do not imply every client has permission to access every repository.

## 6. Ownership conventions: who is responsible for what?

A shared Nexus instance normally involves at least three distinct responsibilities:

1. **Artifact owner (producer owner):** team developing the library, package, or image; responsible for contents, versioning, testing, and consumer support.
2. **Repository/service owner (repository owner):** primary team governing repository requirements, audience, retention, publish approvals, and lifecycle decisions; for shared repositories this may be a platform team or a delegated product team.
3. **Nexus operations team (service operator):** manages infrastructure, availability, blob stores, configuration, backup/restore, monitoring, upgrades, and service incidents.

A single team may wear multiple hats in smaller organizations, yet **roles must be explicitly documented** so two teams never assume the other is handling an issue.

### 6.1. Ownership does not equal admin access

| Privilege / responsibility | Artifact owner | Repository owner | Nexus operator |
| --- | --- | --- | --- |
| Define versions, release notes, package quality | Primary | Monitors policy compliance | Infrastructure support |
| Approve consumers and audience scope | Consulted | Primary | Technical enforcement |
| Define retention per product needs | Proposes, confirms active versions | Primary | Configures and monitors |
| Provision/revoke CI publish accounts per approved requests | Requests | Approves within scope | Implements in Nexus/IAM |
| Create/edit repositories, groups, proxies, connectors | States requirements | Requests and approves scope | Implements and tests |
| Fix malformed artifacts or missing metadata | Primary | Coordinates | Assists storage tracing |
| Restore Nexus after data corruption | Supplies versions to verify | Sets business priority | Primary |
| Approve deleting a production release | Confirms impact | Primary per process | Executes only after valid approval |

This is a **suggested responsibility matrix**, not Nexus's built-in permission model. How finely actions can be separated depends on privileges, roles, and software version. A repository owner may need read visibility into configuration and change-approval authority without holding a global admin account.

### 6.2. Primary owner and backup owner

Every repository serving builds or deployments needs:

- **One primary owning team**, e.g. `Platform Libraries`, avoiding shared ambiguity where nobody answers tickets.
- **Team / on-call contact channel** for incident response and urgent change approvals.
- **A designated backup person or group** when the primary owner is unavailable.
- **Business/artifact owners**, if multiple producers share the repository.
- **Nexus service operator** and escalation path for infrastructure failures.
- **Retention/deletion approvers** per organizational policy.

Never tie long-term ownership to a single individual's name. When someone changes teams, update ownership metadata while keeping **URLs unchanged**.

## 7. Repository registry: a shared source of truth

Conventions only work if people can look them up. A **repository registry** or catalog should be managed like infrastructure config, versioned documentation, or a CMDB suited to the organization. You do not need a heavy platform upfront; a single governed table works well initially.

### 7.1. Minimum required fields

| Field | Required content or example |
| --- | --- |
| Repository name | `maven-platform-releases` |
| Nexus instance / environment | Exact instance and network zone, e.g. `internal-primary` |
| Format / type | `maven2 / hosted` |
| Purpose | Released platform libraries |
| Public URL | `https://nexus.example.internal/repository/maven-platform-releases/` |
| Read endpoint / publish endpoint | Group for consumers, hosted for producers |
| Owning team | `Platform Libraries` |
| Contact / escalation | Monitored internal support channel |
| Artifact namespace | `com.example.platform` or applicable scope/image namespace |
| Publisher identities | List of authorized CI service accounts/roles |
| Consumer scope | Teams/runners permitted to read |
| Retention / immutability | Release retention rules, redeploy prohibition, approved exceptions |
| Storage | Assigned blob store and redundancy requirements |
| Group members / upstream | Applicable when type is group or proxy |
| Security classification | Internal, partner, or public per org classification |
| SLA/SLO or criticality | Impact rating if the repository is unavailable |
| Status and last reviewed | Active, migrating, deprecated; last audit date |

Not every field applies to every repository type. Proxies require `upstream URL` and source governance owners; groups require `members` and ordering policies; hosted repositories require artifact/publisher owners and deployment policies.

### 7.2. Example declaration record

An illustrative representation in internal documentation:

~~~yaml
repository:
  name: maven-platform-releases
  format: maven2
  type: hosted
  purpose: "Platform team Maven releases"
  ownerTeam: platform-libraries
  operatorTeam: platform-infrastructure
  publicUrl: "https://nexus.example.internal/repository/maven-platform-releases/"
  readGroup: maven-platform-public
  artifactNamespace:
    - com.example.platform
  publisherRole: ci-platform-maven-publisher
  consumerAccess: authenticated-internal
  deploymentPolicy: "disable-redeploy"
  retentionClass: long-lived-release
  criticality: high
  lifecycleStatus: active
  lastReviewed: "2026-11-30"
~~~

This is an **illustrative registry record format**, not an API payload or Nexus configuration file that can be fed directly into Nexus to provision a repository. The `deploymentPolicy` field expresses desired policy intent; when implementing, verify exact Nexus options and property names.

### 7.3. Reconciling the registry against live configuration

Periodically audit key fields:

- Does the repository still exist with the **exact name, format, and type** recorded?
- Does the public URL actually work from CI runners and clients?
- Does hosted still enforce approved version/deployment policies, blob store mapping, and publish permissions?
- Does the group have the expected members and order?
- Does the proxy have a valid upstream, authentication mechanism, and agreed cache policy?
- Are owners and support channels still active?
- Could retention rules delete packages needed for rollback?
- Are any active repositories undocumented or orphaned without an owner?

Drift between documentation and live settings should be resolved through controlled change management. Never treat a repository's name as proof of its actual permissions or policies.

## 8. Naming and access control must go together

Naming and ownership set expectations, while **Nexus privileges/roles enforce them**. In a multi-team environment, for example:

| Identity | What it needs to do | Recommended permission scope |
| --- | --- | --- |
| Developer consumer | Resolve internal packages and required dependencies | Read/browse on relevant groups and repositories as designed |
| `ci-platform-maven-publisher` | Publish platform Maven releases/snapshots | Write only to assigned hosted repos; no release deletion |
| `ci-frontend-npm-publisher` | Publish frontend npm packages | Write to `npm-frontend-hosted` only; no Maven/Docker write |
| `ci-commerce-docker-publisher` | Push commerce images | Push to `docker-commerce-hosted` via proper connector |
| Nexus operator | Manage config, backups, restores, troubleshooting | Scoped administrative privileges per operational policy |

Service account names are examples; actual permissions must map to exact Nexus privileges for the format and repository type. If CI only uploads artifacts, never grant `delete`, repository edit, or global admin rights.

For shared repositories, verify both **group read permissions** and member privileges required by your Nexus version's security model. When users report differing Search results, check permissions before assuming packages are missing.

### 8.1. Release and retention policies by type

| Repository | Typical rule | Decision owner |
| --- | --- | --- |
| `maven-platform-releases` | Immutable releases retained across product lifecycle | Artifact owner confirms active versions; repository owner approves retention |
| `maven-platform-snapshots` | Mutable snapshots with cleanup of older builds | Producer/consumer confirm test needs; owner approves policy |
| `maven-central-proxy` | Cache/TTL and cleanup tuned to download patterns | Service owner balances upstream dependency and disk capacity |
| `npm-frontend-hosted` | Protect package versions pinned in lockfiles | Frontend / package owner |
| `docker-commerce-hosted` | Retain images/digests tied to active deployments | Application owner and release manager |

Nexus manages cleanup policies and scheduled tasks depending on version and repository type. Component deletion and blob store space reclamation can be separate steps. **Never alter retention based solely on a repository's name**; check real usage metadata and rollback requirements.

## 9. New repository creation workflow

This workflow prevents duplication and ensures every repository has an accountable owner from day one.

### Step 1 — Submit the request

The requesting team provides format, package namespace, purpose (read, publish, upstream proxy), expected producers/consumers, sizing, retention, data sensitivity, and owner. Example:

~~~text
Team:             Platform Libraries
Format:           Maven 2
Namespace:        com.example.platform
Need:             Releases, snapshots, Maven Central dependencies
Producer:         CI platform-libraries
Consumers:        Internal Java services
Retention:        Long-term releases; snapshots cleaned up
Owner contact:    #platform-libraries
~~~

### Step 2 — Check whether an existing repository can be reused

First ask whether the packages fit an existing hosted or group repository sharing the same permissions and lifecycle. If yes, onboard the producer/consumer per procedure rather than creating a new repository just for a custom name.

If separation is justified, define the boundary: who writes, trust level, retention window, upstreams, and user isolation.

### Step 3 — Approve name and URL

Apply the convention:

~~~text
Format = maven
Scope  = platform
Purpose = releases

Repository name = maven-platform-releases
Public URL = https://nexus.example.internal/repository/maven-platform-releases/
~~~

Verify the name is unused and unambiguous. Record consumer group and hosted publish endpoints in the registry. For Docker, also approve the registry hostname and `/v2/` connector/route.

### Step 4 — Configure policies and ownership

The owner approves producer/consumer scope, release immutability, cleanup, and credential protection. The operator provisions repository configuration, blob store, upstream/group members, privileges, and TLS connectivity. For Maven releases, enforce policies preventing overwrites of already published versions.

### Step 5 — Validate with real clients

Test from a representative environment: Maven resolve/deploy, npm install/publish, or Docker pull/push. Confirm consumer accounts cannot write, publisher accounts cannot write out-of-scope repositories, and artifacts carry expected metadata/checksums.

### Step 6 — Publish and hand over

Update the registry catalog, URLs, sample client configs, and support channel. The owner confirms handover; the service operator logs monitoring, backups, and capacity impact. Mark complete only after the producer and at least one consumer succeed end-to-end.

~~~mermaid
flowchart TD
  A["New request"] --> B{"Can an existing repo be reused?"}
  B -->|"Yes"| C["Grant permissions / standardize client"]
  B -->|"No"| D["Approve name, type, URL, owner"]
  D --> E["Configure policy, security, storage"]
  E --> F["Test publish and consume"]
  C --> F
  F --> G{"Tests pass?"}
  G -->|"No"| H["Fix configuration and retest"]
  H --> F
  G -->|"Yes"| I["Register and publish endpoint"]
~~~

## 10. Renaming repositories, transferring ownership, and changing endpoints

Once teams adopt Nexus, repository names and URLs become **external API contracts**. Renaming a repository cannot be treated as cosmetic UI housekeeping.

### 10.1. Why URL changes have wide blast radius

Suppose teams use the URL:

~~~text
https://nexus.example.internal/repository/maven-platform-public/
~~~

It may appear in:

- Developer and CI runner Maven `settings.xml` files.
- Gradle or other build tool configurations.
- Onboarding docs and pipeline templates.
- Upstream cache or artifact proxy configs.
- Operational health-check scripts and network allowlists.
- Environment variables and secret mappings.

For Docker, changing a registry hostname directly breaks **image references** inside deployment manifests and login secrets. Migrating a Docker registry endpoint therefore spans build pipelines, Helm/Kubernetes manifests, and image pull secrets.

Never assume Nexus supports in-place renaming or that old URLs will automatically redirect. Rename/migration support depends on version and format; plan using **new endpoints, staged testing, and phased cutover** rather than relying on an unverified UI rename action.

### 10.2. Controlled migration workflow

1. **Inventory dependencies:** producers, consumers, group members, mirror/registry configs, service accounts, pipelines, and deployment manifests.
2. **Capture baseline state:** URLs, owners, policies, version lists, and checksums/digests of key artifacts.
3. **Prepare new targets:** create repositories/endpoints under the new convention if genuinely needed; verify format, type, policies, and permissions.
4. **Verify data parity:** ensure critical packages download with identical contents. For immutable releases, compare checksums/digests and metadata; never publish different bytes under the same coordinates.
5. **Migrate consumers in waves:** test on clean runners, dev environments, then roll out across teams. Watch `404`, `401`, `403`, build times, and dependency errors.
6. **Switch producers at a clean cutover:** guard against parallel publishes of the same version to conflicting targets.
7. **Retire old endpoints once unused:** keep a rollback plan and obtain owner sign-off before decommissioning.

If only the **owning team changes**, update the registry entry, contact channels, approval roles, and permissions as needed; never rename repository names/URLs merely to mirror an organizational rebrand.

### 10.3. Avoiding component collisions inside groups

Suppose the same Maven coordinates:

~~~text
com.example.platform:shared-api:1.4.0
~~~

appear in two hosted repositories with different bytes. Adding both to a group makes resolution depend on member order and Nexus version behavior. That is a **data-source conflict**, which cannot be fixed by renaming a repository and ignoring the byte mismatch.

Before changing group members or migrating, compare coordinates and checksums of key releases. Never configure two independent pipelines capable of writing different payloads under the same release version.

## 11. From conventions to operational governance

### 11.1. Backup and restore

The repository registry must specify **what must be restored** and recovery priorities. Backing up Nexus is not copying a folder of JARs; it requires consistent backups of metadata/database, blob stores, and service configuration per your version's official guide.

During restore drills, verify:

- Repository names, formats, and types restore accurately.
- Group members, proxy upstreams, and deployment/cleanup policies remain intact.
- Blob stores and metadata agree; representative assets match expected checksums/digests.
- Accounts/roles and client access paths are securely restored.
- Maven/npm/Docker clients can pull representative artifacts via the **published public endpoints**.

If a recovery environment uses a temporary hostname, plan DNS/proxy updates to preserve the URL contract for consumers upon cutover.

### 11.2. Owner-driven monitoring

Beyond Nexus process monitoring, map **incidents directly to owners when tied to a repository**:

| Signal | Initial triage | Primary resolution owner |
| --- | --- | --- |
| Maven publish `403` | CI account, privileges, target hosted | Service operator and repository owner |
| Maven release redeploy rejected | Duplicate version, deployment policy | Artifact owner and repository owner |
| npm package missing from Search | Filters, permissions, indexing, upstream state | Artifact owner with operator |
| Docker pull via group `404` | Image/tag, members, connector, permissions | Image owner and operator |
| Proxy upstream failure | Upstream URL, DNS, TLS, rate limit, cache | Service operator; repository owner assesses impact |
| Blob store capacity growth | Retention, build volume, snapshots, cache | Operator with repository owner |

Every incident ticket should record: repository name, format, type, public URL, client, timestamp, HTTP status, package/image coordinates, role/account (without secrets), and owner. Consistent naming speeds escalation across hundreds of repositories.

### 11.3. Periodic reviews

Schedule periodic reviews matching organizational cadence (e.g., quarterly):

- Are any repositories orphaned without producers or consumers and ready for retirement?
- Do all repositories still have active owners, backups, and support channels?
- Are CI account permissions still scoped strictly to the right teams and hosted repos?
- Do project templates still reference the official public URLs?
- Are snapshots/previews and proxy caches growing faster than forecast?
- Do any production artifacts sit in repositories scheduled for aggressive cleanup?
- Do backup/restore drills still meet committed RPO/RTO targets?

Reviewing does not mean blindly deleting repositories "not accessed recently." An infrequently fetched release may still be essential for rollbacks or reproducing historical builds per retention policy.

## 12. Common pitfalls

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Naming `repo1`, `releases2`, `newrepo` | Newcomers cannot tell who owns the repo or what it holds | Use format-scope-purpose and a registry |
| Naming repositories after individuals | Staff changes break naming and ownership clarity | Tie names to stable teams/domains |
| Using one group URL for both resolve and publish | Builds download fine, deployments fail | Publish separate read and write endpoints |
| Using Nexus repo name as Maven groupId or npm scope | Package identities become tangled and confusing | Design package namespaces independently |
| Hardcoding backend port `:8081` across pipelines | Infrastructure changes require editing every client | Expose stable DNS + HTTPS public URLs |
| Using `/repository/docker-hosted/` as Docker registry name | Docker client fails to talk to V2 endpoint | Use proper Docker connectors / registry hostnames |
| Creating one hosted repo per package despite identical policies | High overhead in permissions, configs, and cleanup | Reuse repositories whenever boundaries match |
| Dumping all hosted/proxy repos into one global group | Blurred trust boundaries and package collisions | Design group members by consumer and purpose |
| Naming `public` and assuming anonymous read is intended | Risk of exposing internal artifacts | RBAC enforces access; names only indicate intent |
| Omitting owner and escalation contacts | Incidents and retention changes stall without approvers | Mandate owning team and contact channel |
| Renaming/changing URLs without checking dependent clients | Widespread CI/CD and deployment outages | Inventory, test, and roll out in waves |
| Overwriting already consumed releases | Breaks reproducibility and rollback | Enforce immutable releases; bump version for changes |

## 13. Lab exercise: designing a repository catalog for a company

**Context:** A company has three teams: Platform writes Java libraries; Frontend publishes npm packages; Commerce deploys Docker images. They share one Nexus Repository instance. Each team's CI must publish its own artifacts, while other teams' clients only read approved packages. Infrastructure operates Nexus behind HTTPS at `nexus.example.internal`.

### Requirement A — Design the repositories

Propose at minimum:

1. Two Maven hosted repositories separating releases and snapshots, one Maven Central proxy, and one Maven group.
2. One npm hosted, one npm proxy, and one npm group.
3. One Docker hosted and one Docker group; consider a Docker proxy if upstream caching is genuinely needed.
4. Names following **format-scope-purpose**.
5. Explicit designation of publish targets vs. read endpoints.

Sample starter table:

| Repository | Type | Suggested owner | Public consumer / publisher |
| --- | --- | --- | --- |
| `maven-platform-releases` | hosted | Platform Libraries | Publishers write; group reads |
| `maven-platform-snapshots` | hosted | Platform Libraries | Publishers write; group reads per policy |
| `maven-central-proxy` | proxy | Platform Infrastructure | Consumers via Maven group |
| `maven-platform-public` | group | Platform Infrastructure | Maven consumers |
| `npm-frontend-hosted` | hosted | Frontend | npm publishers write |
| `npm-npmjs-proxy` | proxy | Platform Infrastructure | npm consumers via group |
| `npm-frontend-public` | group | Platform Infrastructure | npm consumers |
| `docker-commerce-hosted` | hosted | Commerce | Docker publishers push |
| `docker-commerce-read` | group | Platform Infrastructure | Docker consumers pull |

This is one valid layout, not a mandatory count. If Commerce needs to cache Docker Hub, add `docker-dockerhub-proxy` with a clear owner and upstream.

### Requirement B — Complete URLs and permissions

From the table, specify:

- Maven **read** URL and Maven **release/snapshot write** URLs.
- npm **install** and **publish** URLs.
- Docker **pull** and **push** hostnames, public port 443, and corresponding backend connectors/routes.
- Roles for each publisher and consumer; verify team A accounts cannot write to team B repositories.
- Package content owner, policy approval owner, and operator executing changes.

### Requirement C — Client verification

Select representative artifacts:

~~~text
Maven:  com.example.platform:shared-api:1.4.0
npm:    @platform/ui-kit@2.1.0
Docker: docker-push.example.internal/team/api:1.4.0
~~~

Identify which clients read from groups, which publish to hosted, which paths/registries are used, and what evidence to capture: pipeline runs, responses, coordinates/digests, checksums, and test accounts/roles. Package names, versions, and URLs are examples; do not publish to live services without an authorized lab environment.

### Requirement D — Handling organizational changes

Six months later, Platform Libraries renames to Core Developer Experience. Eighty projects already depend on the repository.

State your decisions regarding the `maven-platform-releases` name, existing URLs, updating owner/contact metadata, policies to review, and what conditions would genuinely justify migrating endpoints. A sound approach is **keeping URLs stable**, updating ownership metadata and permissions as needed, and migrating only when specific architectural requirements and a tested migration plan justify it.

## 14. Repository convention acceptance checklist

| Item | Required evidence |
| --- | --- |
| Names follow consistent convention | List of name, format, type, scope, and purpose |
| Repo names not confused with package namespaces | Maven groupId, npm scope, Docker image paths defined separately |
| Stable public URLs | DNS, TLS, routing, and successful client examples |
| Read and write endpoints separated | Group for reads, hosted for publishes per format |
| Valid Docker registry endpoints | Verified `/v2/`, hostnames/connectors, push/pull |
| Clear owners and operators | Teams, contacts, escalation paths, approval authorities |
| Scoped permissions | Consumers cannot publish; publishers cannot write outside assigned repos |
| Owned retention and immutability | Approved policies for releases, snapshots, caches, and images |
| Documented groups/proxies | Members, order, upstreams, and rationale |
| Repository registry audited | Live configuration matches registry records |
| Governed URL changes | Dependency inventory, validation, phased rollout, rollback plan |
| Backup/restore includes URL contracts | Successful restore drill and pull of representative packages |

### Self-assessment questions

1. Why can a Nexus repository name become an **API contract** for building projects?
2. Why should you avoid renaming a repository every time its owning team renames?
3. Can a Maven library use namespace `com.example.platform` while stored in `maven-platform-releases`? What does each identifier do?
4. What distinguishes the artifact owner, repository owner, and Nexus operator?
5. Why do Maven/npm clients normally use `/repository/<name>/` paths while Docker clients require registry hostnames or connectors?
6. When multiple teams share a group, how do you prevent package collisions and overly broad permissions?
7. Before changing the endpoint of a repository with production consumers, what evidence and plan must you prepare?
8. Why must retention policies have clear owners and rollback requirements defined at repository creation?

**Completion criteria:** learners can produce a **repository catalog** listing names, formats, types, public URLs, producers/consumers, owners, permissions, and retention; identify accurate read/write endpoints for Maven, npm, and Docker; and describe a safe verification workflow for creating repositories or changing names/URLs on a shared Nexus service.
