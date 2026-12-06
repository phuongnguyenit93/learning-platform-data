# Group: providing a single access point for multiple repositories in Sonatype Nexus

## Lesson objectives

In build and release pipelines, a project may simultaneously require internally developed libraries, stable releases, and public packages. If every project configures multiple repository addresses on its own, controlling dependency sources and migrating infrastructure quickly becomes unmanageable.

A **group repository** in **Sonatype Nexus Repository** provides a unified endpoint to **read and resolve artifacts** across multiple member repositories of the same format. This lesson in the **Repository model** chapter helps learners:

1. Distinguish the roles and relationships of `hosted`, `proxy`, and `group`.
2. Explain how a Maven, npm, or Docker request is resolved through a group and its member repositories.
3. Design suitable groups for development, CI, and production while accounting for member order, package name collisions, and trust boundaries.
4. Configure clients to download packages via a group URL while directing CI-built artifacts to authorized publish endpoints.
5. Diagnose common errors: missing packages, resolving the wrong version, stale metadata/cache, TLS issues, permissions, or Docker registry endpoints.
6. Identify the impact of groups on performance, storage, retention, backups, and system availability.

> **Version scope:** This lesson covers common Nexus Repository 3 usage patterns. Feature names, configuration UIs, supported formats, resolution rules, and write-through-group capabilities can vary by version and edition. Always verify against your running version; never apply Maven assumptions verbatim to npm or Docker.

## 1. Why have a group repository?

Suppose a Java application needs three dependency sources:

- Internally released enterprise libraries.
- Snapshot builds currently under active team testing.
- Open-source libraries from Maven Central via a proxy.

Without a group, every project or pipeline must track multiple endpoints and source rules. Fragmented configs lead to situations where project A downloads from the company proxy, project B hits the Internet directly, and project C points to a legacy hosted URL.

With a group, clients send read requests to **one logical URL**; Nexus resolves requests across member repositories according to format rules and configuration.

```mermaid
flowchart LR
    CI["Developer / CI / build tool"]
    GR["Maven group: maven-dev"]
    R["Hosted: maven-releases"]
    S["Hosted: maven-snapshots"]
    P["Proxy: maven-central"]
    UP["Maven Central"]

    CI -->|"Read dependencies"| GR
    GR --> R
    GR --> S
    GR --> P
    P -->|"Cache miss / metadata refresh as needed"| UP
```

**A group provides an access point**, not an extra full copy of every artifact. Bytes are stored and managed inside member hosted repositories or proxy caches, while the group acts as the aggregation layer for client reads.

### 1.1. Comparing the three repository types

| Type | Question answered | Content source | Typical operations |
| --- | --- | --- | --- |
| **Hosted** | Where do we store artifacts published by our organization? | Artifacts uploaded/published into Nexus | `mvn deploy`, `npm publish`, `docker push` to the appropriate endpoint |
| **Proxy** | How do we govern and cache packages from external repositories? | Upstream and cached content | Downloading dependencies via proxy; Nexus fetches upstream when needed |
| **Group** | How do clients read through a single shared address? | Compatible hosted/proxy member repositories | Maven dependency resolution, npm install, Docker pull as configured |

Groups are especially valuable when many clients **read** from multiple sources. In standard operations, **publish jobs write directly to hosted repositories**, whereas build/deploy jobs read through groups. Limited write-through-group capabilities may exist depending on format, version, and writable-member configuration; never assume every group supports publishing.

### 1.2. What does a group NOT do?

By itself, a group:

- Does not turn external packages into vetted, secure packages.
- Does not pre-download all upstream packages into the blob store.
- Does not create an independent storage pool holding duplicate copies of every member.
- Does not make versions or tags immutable if member repositories allow overwrites.
- Does not guarantee clients get the expected payload when package collisions exist across members.
- Does not replace access controls, retention policies, backups, or integrity checks.

The critical mental model is that **a group is a routing/resolution and read-aggregation layer per supported mechanisms**, not a binary sync tool or backup solution.

## 2. Logical model and member scope

A group is bound to a specific **repository format**. A Maven group serves Maven clients; an npm group serves npm clients; a Docker group serves Docker Registry clients. Never build a single group mixing Maven, npm, and Docker repositories.

Example Nexus layout:

```text
Nexus Repository
├── maven-releases      (Maven hosted)
├── maven-snapshots     (Maven hosted)
├── maven-central       (Maven proxy)
├── maven-prod          (Maven group: releases + central)
├── maven-dev           (Maven group: snapshots + releases + central)
├── npm-internal        (npm hosted)
├── npmjs-proxy         (npm proxy)
├── npm-read            (npm group: internal + proxy)
├── docker-internal     (Docker hosted)
├── docker-upstream     (Docker proxy, if needed)
└── docker-read         (Docker group: internal + upstream)
```

This is a discussion layout, **not the default structure** installed with Nexus. Each format has distinct endpoints, authentication mechanisms, and configuration fields.

### 2.1. Select group members based on purpose

Rather than dumping every repository into one group, identify who consumes it:

| Client group | Candidate group | Visible content |
| --- | --- | --- |
| Developers in active development | `maven-dev` | Experimental snapshots, internal releases, and permitted public dependencies |
| Formal release pipelines | `maven-prod` | Internal releases and permitted public dependencies; typically excludes unstable snapshots |
| Internal Node.js projects | `npm-read` | Organization-published packages and approved external packages |
| Container image consumers | `docker-read` | Images from hosted/proxy per policy; check registry configuration |

If production builds must not consume Maven snapshots, **do not include `maven-snapshots` in the production group**. Simply naming a group "prod" while keeping snapshots in its member list will not enforce that policy.

### 2.2. Logical address vs. physical storage

A Maven client may send:

```text
GET https://nexus.example.internal/repository/maven-prod/
    org/example/billing-api/1.4.2/billing-api-1.4.2.jar
```

Nexus resolves the logical path across members; binary bytes are served from the corresponding hosted repository or proxy cache. If the proxy has not cached the item and policy allows, Nexus contacts upstream.

A group does not need its own blob store containing duplicates of assets served through it. Removing or disabling a member repository immediately removes its artifacts from group resolution even though artifacts in other members remain intact.

## 3. How does a request flow through a group?

Let us trace a build requesting `org.example:billing-api:1.4.2`.

```mermaid
sequenceDiagram
    participant C as Maven client
    participant G as Nexus Maven group
    participant H as Hosted releases
    participant P as Proxy Central
    participant U as Upstream

    C->>G: GET asset path / metadata
    G->>H: Search resource per group rules
    alt Matching internal resource found
        H-->>G: Metadata / asset
        G-->>C: Matching response
    else Not found in hosted
        G->>P: Resolve in proxy
        alt Valid cache available
            P-->>G: Cached asset
        else Needs external query
            P->>U: Upstream request
            U-->>P: Result per availability
            P-->>G: Matching asset / metadata
        end
        G-->>C: Response or error if unavailable
    end
```

*This diagram illustrates the logical path. Exact member check order, validity rules, metadata merging, negative caching, and error handling vary by format and configuration. A real request may not sequentially walk every member.*

Design steps to understand:

1. **Client calls the group endpoint.** The URL or registry address must match the client's format.
2. **Nexus authenticates and authorizes** based on account, repository context, and configured privileges.
3. **Group resolves the resource** according to member configuration and format-specific rules.
4. **Member proxies**, if reached, serve from cache or communicate with upstream.
5. **Nexus returns content/metadata or an error**, potentially influenced by path collisions, versions, TTLs, upstream status, and permissions.

**Do not over-infer:** a `200 OK` from a group URL only indicates a successful response for the requested resource. It does not by itself prove whether the bytes came from hosted or a proxy, whether the artifact was approved, or whether it matches an earlier build. Traceability requires verifying source repository, checksums/digests, and CI records.

## 4. Member order and artifact collisions

In many workflows, Nexus lets administrators choose and reorder **group members**. This matters whenever multiple repositories contain the same path/name or package/version.

Suppose:

```text
Hosted releases:
  org/acme/shared/1.0.0/shared-1.0.0.jar  -> content A

Proxy public:
  org/acme/shared/1.0.0/shared-1.0.0.jar  -> content B
```

A client simply asks the group for `org.acme:shared:1.0.0`. If both sources contain matching coordinates with different bytes, the result depends on member order, format resolution rules, and caching. Therefore, **never rely on a group to disambiguate sources sharing coordinates but differing in content**.

Design safeguards:

- Plan **namespaces/groupIds/package scopes** for internal artifacts so they do not collide with public packages.
- Order group members according to trusted priority and scope; retest with actual clients after changes.
- Enforce immutable releases and verify checksums/digests for critical packages.
- Clearly separate production build groups from development groups; keep experimental sources out of release paths.
- When collisions or suspected spoofing occur, inspect individual member repositories rather than checking only the group output.

### 4.1. Order is not a complete security policy

Putting hosted ahead of proxy can be part of a configuration, but it is insufficient to stop all forms of **dependency confusion**. A developer might mistype a package name, omit a scope, or a build tool might pick a newer version from a public source depending on format resolution rules.

Example in npm:

- Intended internal package: `@acme/internal-utils`.
- A project mistakenly declares an unscoped dependency: `internal-utils`.
- If the group includes a public registry proxy, a public package with that name may be considered during resolution.

To reduce risk: enforce owned scopes/namespaces, lock versions with lockfiles or build policies, limit upstream sources, govern allowed versions, and monitor new packages. Groups **do not validate publisher trustworthiness**; vulnerability scanning and component approval require dedicated tooling and processes.

### 4.2. Format-specific metadata aggregation

Not every request directly fetches a binary file. Build tools request metadata:

- **Maven:** `maven-metadata.xml`, POMs, version listings, and snapshots.
- **npm:** package documents (packuments), version lists, dist-tags, and tarball URLs.
- **Docker/OCI:** manifests by tag/digest, metadata, and referenced blobs.

Metadata endpoints resolve, refresh, and merge differently across formats and Nexus versions. **Never assume metadata merging simply concatenates all member version lists in order.** When UI search results, metadata, and actual `install` behavior disagree, inspect the exact HTTP requests and caches before assuming a group bug.

## 5. Designing Maven groups for development and release

For Maven, a common pattern is:

```mermaid
flowchart TB
    DEV["Maven dev build"]
    PROD["Maven production / release build"]
    GDEV["Group: maven-dev"]
    GPROD["Group: maven-prod"]
    SH["Hosted: maven-snapshots"]
    RH["Hosted: maven-releases"]
    PC["Proxy: maven-central"]
    PUB["Maven Central"]

    DEV --> GDEV
    PROD --> GPROD
    GDEV --> SH
    GDEV --> RH
    GDEV --> PC
    GPROD --> RH
    GPROD --> PC
    PC --> PUB
```

- `maven-releases` receives release versions published from controlled pipelines.
- `maven-snapshots` receives experimental builds with distinct retention and permissions.
- `maven-central` accesses/caches public libraries from approved upstreams.
- `maven-dev` allows reading snapshots (where needed).
- `maven-prod` serves production builds and does not expose snapshots through this group.

### 5.1. Creating a group in the admin UI

Conceptual steps in Nexus Repository 3:

1. Create required **Maven hosted** and **Maven proxy** repositories; confirm they are running and upstream URLs are approved.
2. Open repository administration, choose **Maven (group)**, and name it e.g. `maven-prod`.
3. Select compatible **member repositories** (`maven-releases`, `maven-central`) and verify their order.
4. Save the configuration and check permissions and the displayed group endpoint.
5. From a CI runner, download an internal JAR and a public dependency through the group, comparing checksums against expected sources.
6. For `maven-dev`, add `maven-snapshots` if needed; verify snapshot downloads while ensuring the production group does not expose test builds.

UI field names vary by version. Do not automate with guessed API payloads; consult the API schema and endpoints documented for your exact version.

### 5.2. Configuring a Maven client to read via group

In `~/.m2/settings.xml`, configure a `mirror` for external repositories:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-group</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-prod/</url>
    </mirror>
  </mirrors>
</settings>
```

Explanation:

- `mirrorOf=external:*` instructs Maven to route matching external repositories through the mirror; this is a basic example—verify plugin repositories and project-specific repositories.
- The URL points to the **group endpoint for dependency reads**.
- If the group requires authentication, add a `<server>` matching mirror `id`; supply credentials via a secret manager or CI-generated settings without committing passwords to Git.
- Projects with specific rules for snapshots, plugins, or multiple repositories/mirrors must adjust accordingly. Never point production pipelines to `maven-dev` just to let a build missing a snapshot pass.

To **publish** a release, point `distributionManagement` or deploy commands to the **release hosted repository**, never blindly to the group:

```xml
<distributionManagement>
  <repository>
    <id>nexus-maven-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-maven-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

This is a **`pom.xml` snippet**, not a full POM. Maven deploy credentials are configured under matching `server id` entries in CI settings with least-privilege publish permissions.

**Routing verification:** `mvn dependency:tree` shows resolved dependencies; to verify requests actually go through the group, inspect Maven logs (`-X` when needed, sanitizing sensitive info) alongside Nexus logs/metrics. `mvn -U` forces metadata updates per Maven behavior, but should not be treated as a cure-all for cache or permission errors.

## 6. Designing npm groups and separating install vs. publish paths

For npm:

```text
npm-internal  = npm hosted  (organization packages)
npmjs-proxy   = npm proxy   (approved public registry)
npm-read      = npm group   (internal + proxy)
```

Clients can read from the group using `.npmrc`:

```ini
registry=https://nexus.example.internal/repository/npm-read/
always-auth=true
```

`always-auth` is an example option whose necessity and support depend on your npm client version and authentication requirements. You can also use a plain registry setting:

```ini
registry=https://nexus.example.internal/repository/npm-read/
```

For specific scopes, configure scoped registries, for example:

```ini
@acme:registry=https://nexus.example.internal/repository/npm-read/
```

These npm snippets illustrate **read/install** settings. Credentials should be injected by CI or a secret manager scoped to the exact registry host/path rather than committing tokens.

Verification commands:

```bash
npm view lodash version --registry=https://nexus.example.internal/repository/npm-read/
npm install --registry=https://nexus.example.internal/repository/npm-read/
```

To publish internal libraries to `npm-internal`, target the hosted repository directly:

```bash
npm publish --registry=https://nexus.example.internal/repository/npm-internal/
```

`npm publish` uses the current package and matching authentication; test only with test packages in authorized repositories. Depending on package/scope and client version, `publishConfig.registry` in `package.json` can also pin the publish endpoint.

**Note:** When a package exists in both hosted and proxy, how npm sees versions, dist-tags, and tarballs depends on registry/group metadata rules. Never assume "internal always wins" for every request. Inspect `npm view <package>@<version>` and the actual tarball URL; for important builds, enforce controlled `package-lock.json` files and verify integrity checksums.

## 7. Designing Docker groups: registry endpoints, manifests, and layers

Docker differs from Maven/npm because clients communicate over the **Docker Registry HTTP API** (typically under `/v2/` on a registry hostname). In Nexus, a Docker group aggregates properly configured Docker hosted and proxy repositories.

```mermaid
flowchart LR
    D["Docker client / Kubernetes"]
    DG["Docker group endpoint"]
    DH["Docker hosted: internal"]
    DP["Docker proxy: upstream"]
    DU["Approved upstream registry"]
    D -->|"pull image by tag/digest"| DG
    DG --> DH
    DG --> DP
    DP --> DU
```

An environment might expose a dedicated hostname/port for the group read endpoint, for example:

```text
registry-read.example.internal
```

And a separate endpoint for pushing to hosted:

```text
registry-push.example.internal
```

When HTTPS routing is properly configured, clients can run:

```bash
docker pull registry-read.example.internal/team/api:1.4.0
docker tag local-api:1.4.0 registry-push.example.internal/team/api:1.4.0
docker push registry-push.example.internal/team/api:1.4.0
```

Note that these hostnames and image names are illustrative. `local-api:1.4.0` must exist before `docker tag`; the Docker account must authenticate and hold permissions for each endpoint. Some deployments use dedicated registry ports (e.g., `:5001`) or hostname-based reverse proxies; choose a routing mode **supported by your Nexus version and Docker client**, and never assume `/repository/docker-read/` works with `docker pull` like a Maven URL.

**Why test Docker separately?** Docker pulls involve manifests, configs, and multiple layers by digest; tags can be reassigned. If two members share an image/tag name with different contents, a group may serve an unexpected image. Referencing `image@sha256:...` pins content by digest, though the manifest and blobs must still exist and be accessible through the endpoint. For multi-platform images, distinguish the image index/manifest list digest from individual architecture manifest digests.

**Push path:** by default, design pipelines to push directly to Docker hosted for clarity and control. Before allowing pushes via a group or writable target, confirm the feature is supported in your **exact version, edition, and configuration** rather than assuming every group accepts writes.

## 8. Access permissions and trust boundaries

A single group URL simplifies client configuration, which makes **properly scoped read permissions** even more critical. If a group includes a sensitive repository as a member, verify whether caller privileges actually prevent unauthorized access.

Role-based permission design:

| Subject | Access point | Purpose and required permissions |
| --- | --- | --- |
| Regular developer | Development group | Read permitted public and internal artifacts |
| CI build | CI group | Read build dependencies; no delete or configuration rights |
| Release publish job | Hosted release | Upload post-test releases; no system admin rights |
| Snapshot publish job | Hosted snapshot | Upload experimental builds within scoped repository |
| Deployment job | Approved release group/hosted | Read artifacts by approved version/digest |
| Nexus administrator | Admin UI and API | Modify members, permissions, retention per approved change process |

Practical guidelines:

1. **Separate read and write service accounts** with least-privilege scope.
2. **Never use admin credentials in CI** for Maven/npm/Docker package installs.
3. **Protect secrets** via CI secret management; avoid logging tokens and never store them in source repositories.
4. **Enforce HTTPS** with client-trusted certificates; never copy TLS-skip settings from labs into production.
5. **Audit group members** before adding repositories with restricted internal data, experimental builds, or new upstream proxies.
6. **Run negative permission tests**: read-only accounts must be denied when attempting to publish, delete, or access out-of-scope repositories.

### 8.1. Group read access does not imply direct member access

Effective access depends on the privilege model, version/edition, and requested endpoint. Do not assume that "allowed to read the group" means "allowed to read every member hosted repository directly," or vice versa. During testing, test **both the group URL and individual target repository URLs** with the same account to confirm scope matches policy.

Similarly, if a group contains multiple repositories, which packages a client sees still depends on permissions and resolution policies. Never use a group to bypass restrictions configured on member repositories.

## 9. Performance, caching, and reliability impact

Groups reduce the number of endpoints clients must configure. However, speed gains come primarily from **proxy caching**, network proximity, and Nexus blob delivery—not because the group creates an extra local copy.

Operational scenarios:

| Case | What typically happens | What to verify |
| --- | --- | --- |
| Package is already in hosted | Served internally from Nexus | Disk I/O, network, permissions, and load |
| Public package is cached in proxy | Avoids re-downloading bytes from upstream | Cache policies, metadata, and cache state |
| Package requested for the first time | Proxy may contact upstream | DNS, TLS, egress, timeouts, upstream availability |
| Upstream proxy outage | Uncached content may become unreachable | Cache miss/TTL behavior, offline expectations |
| Many CI runners pulling concurrently | Single shared endpoint standardizes config but concentrates load | Concurrent throughput, p95 latency, 4xx/5xx, disk/network |
| Group has many members | Can increase resolution complexity | Name/path collisions, metadata, ordering, response times |

**Central point of failure:** if every CI pipeline relies on one Nexus group URL, an outage in Nexus, DNS, or the reverse proxy impacts many pipelines. Implement monitoring, storage redundancy, and recovery plans; for HA requirements, use an architecture supported by your version/edition. Simply scaling container replicas does not guarantee safe HA for datastores and blobs.

### 9.1. Treat group changes like infrastructure changes

Adding, removing, or reordering members can alter build resolution without changing `pom.xml` or `package.json`. Before modifying a group:

1. Record **current member configuration** and the reason for the change.
2. Pick representative dependencies/images, including any potential name collisions.
3. Test the new configuration in a non-production environment.
4. Compare resolved versions and checksums/digests before and after; check lockfiles and logs.
5. Roll out during an appropriate window, monitor download errors, and keep a rollback plan.

When removing a proxy from a group, do not treat old cached blobs in the blob store as guaranteeing clients can still resolve those packages. A group only resolves through its currently configured and permitted members.

## 10. Retention, cleanup, and backup: groups do not keep separate copies

A practical question: "If an artifact was downloaded through `maven-prod` and we delete the release from `maven-releases`, does the group still keep a copy?" Typically **no**. A group aggregates access across members; it does not copy bytes into independent group storage.

Consequences:

- **Cleanup policies** must be evaluated on the member repositories/blob stores that actually store or cache artifacts; do not assume group-level cleanup gives independent lifecycles.
- **Retention** of hosted releases must cover rollback and incident investigation needs. For proxies, cache expiry and metadata refresh differ from internal artifact retention policies.
- **Backups** must cover blob contents and required metadata/configs per Nexus architecture and supported procedures. Backing up a YAML list of group names is **not** enough to restore hosted or proxy artifacts.
- **Restore tests** must verify clients can re-download artifacts through the group with matching checksums/digests.

```text
Effective Nexus backup/restore
    = repository config + required metadata + blob contents
    + consistent procedure and verified recovery testing
```

Never manually edit files inside a blob store to "move artifacts into a group" or fix missing packages. Data and references must be managed through Nexus-supported mechanisms and APIs.

## 11. Client-side group testing guide

After configuration, test at least three dimensions: **reading the right artifacts**, **enforcing read/write boundaries**, and **behavior during cache/upstream disruptions**.

### 11.1. Maven — verifying internal and public resources

Example checking HTTP status via group URL (replace domain, path, and artifact with your environment's values):

```bash
curl --fail --location --head \
  "https://nexus.example.internal/repository/maven-prod/org/example/billing-api/1.4.2/billing-api-1.4.2.jar"
```

Note: `HEAD` may be handled differently from `GET` by backends/proxies/formats. To fully verify bytes, download with `GET`, compare checksums, and run `mvn dependency:resolve` using a real client.

Example downloading for checksum verification:

```bash
curl --fail --location \
  --output billing-api-1.4.2.jar \
  "https://nexus.example.internal/repository/maven-prod/org/example/billing-api/1.4.2/billing-api-1.4.2.jar"
sha256sum billing-api-1.4.2.jar
```

If the group requires login, use managed credentials passed safely through standard mechanisms; avoid typing passwords directly in commands where shell history or CI logs might capture them.

### 11.2. npm — verifying metadata and tarballs

```bash
npm view @acme/internal-utils versions --json \
  --registry=https://nexus.example.internal/repository/npm-read/

npm install --ignore-scripts \
  --registry=https://nexus.example.internal/repository/npm-read/
```

`--ignore-scripts` is useful only for initial sanity checks and may break real applications requiring lifecycle scripts. For full end-to-end testing, use an isolated environment and the project's actual install workflow. On errors, check which registry the npm client is using (including scoped overrides) and inspect tarball URLs inside metadata.

### 11.3. Docker — verifying registry endpoints and image digests

```bash
docker login registry-read.example.internal
docker pull registry-read.example.internal/team/api:1.4.0
docker image inspect registry-read.example.internal/team/api:1.4.0
```

Skip `docker login` if anonymous pulls are enabled and policy allows; avoid inline passwords. When pinning artifacts, capture the manifest digest from a trusted pipeline and test pulling by exact `@sha256:` reference.

### 11.4. Pre-go-live test matrix

| Test | Expected result | If it fails |
| --- | --- | --- |
| Internal Maven release via production group | Exact version and checksum | Check hosted member, URL, permissions, path collisions |
| Public Maven dependency via proxy member | Downloads per cache/upstream policy | Check proxy, egress, DNS/TLS, cache |
| Maven snapshot via production group | Denied/absent if policy forbids snapshots | Check membership and other sources for duplicate artifacts |
| Internal npm package via group | Expected version metadata and tarball | Check scope, publish path, metadata, and auth |
| Docker image via group | Manifest/layer pull succeeds with matching digest | Check hostname/port, connector, TLS, and storage |
| Read-only user attempts publish | Rejected per policy | Check privileges/roles and publish endpoint |
| Reordering members in staging | No unexpected byte changes | Compare checksums/digests, name collisions, and caches |
| Temporary upstream outage | Behavior matches agreed cache limits | Check cache miss, TTL, timeouts, and retries |
| Restore from backup | Group still resolves stored artifacts properly | Check metadata, blobs, and member configurations |

## 12. Troubleshooting group issues

| Symptom | Causes to distinguish | Investigation path |
| --- | --- | --- |
| `404 Not Found` via group | Wrong coordinates/path, missing member, policy, or deleted asset | Compare group URL against hosted/proxy members; verify version and permissions |
| `401 Unauthorized` / `403 Forbidden` | Unauthenticated, expired credentials, insufficient privileges | Verify format-specific auth, roles, tokens, and logs |
| Maven resolves a snapshot during release | Production group includes snapshot repo or version collision | Check membership, version policy, metadata, and Maven config |
| npm receives unexpected version/tag | Metadata cache, `dist-tags`, duplicate packages, or scoped registry | Check `npm view`, registry URL, lockfile, and members |
| Docker pull fails while Nexus UI works | Registry host/port, reverse proxy, TLS, or missing layer/manifest | Test registry `/v2/`, client error, connector, and blobs/logs |
| Public dependency works on network A, fails on network B | Differences in DNS, firewall, TLS trust, or access paths | Compare runner/network, CA, proxy, NAT, and logs |
| First build slow, subsequent builds fast | Proxy cache miss and initial upstream fetch | Measure latency/caching on representative packages |
| Search UI shows artifact but group download fails | Index lag, path resolution, permissions, or missing blob | Test actual GET, members, checksum, and logs |
| After editing group, builds pick different version | Member/order change or metadata/cache difference | Diff before/after config and compare checksums/digests |

### 12.1. Step-by-step diagnostic workflow

When a pipeline reports a missing dependency:

1. **Collect exact request details:** package type, group URL, name/version, classifier or image tag/digest, error code, timestamp, and runner.
2. **Verify client config:** Maven settings/mirrors, scoped npm registries, Docker host/port/TLS. Is the client actually hitting the right group?
3. **Check permissions:** test with the actual service account and required roles; avoid switching straight to admin "just to make it pass."
4. **Verify members:** is the expected repository in the group, matching format, online, and permitted by policy?
5. **Inspect sources:** does hosted have the exact asset; has proxy cached it or does it need upstream; is upstream failing or serving different metadata?
6. **Compare contents:** if an artifact downloads but appears wrong, compare checksums/digests against the CI-verified build.
7. **Review logs and background tasks:** check storage errors, timeouts, metadata/indexing, and reverse proxies. Use only supported APIs/tools.
8. **Remediate under control:** adjust config or policy, validate in staging, then rerun the pipeline.

Never randomly delete blobs, edit the database directly, or repeatedly toggle production group settings before finding root cause. Such actions destroy diagnostic evidence and increase outage risk.

## 13. Real-world scenarios: choosing group structures for an enterprise

### Scenario A — One Maven endpoint across all teams

**Context:** An enterprise runs 15 Java services, 4 internal libraries, and Maven Central dependencies. Some projects use snapshots while release pipelines require stability.

**Design:** Create `maven-dev` (snapshot + release + proxy) for development and `maven-prod` (release + proxy) for releases. Pipelines use environment-appropriate mirrors; publish jobs target their respective hosted repositories.

**Verification:** Release CI builds cannot resolve snapshot-only artifacts in `maven-snapshots`; dev builds resolve snapshots cleanly; public dependencies work via proxy. Check for Maven coordinate collisions between internal and public repos before go-live.

### Scenario B — Colliding npm package name

**Context:** `internal-utils` exists in npm hosted, while the public registry also has a package with the same name. A project upgrades versions dynamically via a semver range and installs through the npm group.

**Risk:** Version/metadata resolution can behave unpredictably or pull the wrong package; exact behavior varies by format, order, cache, and lockfile.

**Design:** Migrate internal packages under an organization-controlled scope such as `@acme/internal-utils`, enforce clear namespaces and policies, use lockfiles, pin versions, and verify provenance. Assess existing consumers before renaming to avoid breaking builds.

### Scenario C — Shared Docker read group, hosted for publishing

**Context:** Both internal and upstream Docker images are used; teams want deployers to remember only one pull hostname while CI builds and pushes internal images.

**Design:** Use a Docker group as the read endpoint after validating support on your deployed version/edition; CI publishes to Docker hosted via a dedicated endpoint. Configure TLS, reverse proxies/connectors, accounts, and purpose-scoped privileges.

**Verification:** Pull internal and upstream images through the group, record digests, and verify read-only users cannot push. Check image/tag collisions and behavior during upstream outages.

### Scenario D — Changing group membership breaks builds

**Context:** An administrator removes a proxy from `maven-prod` to tighten egress controls. The next day, a pipeline fails with missing dependencies.

**Analysis:** The group does not hold a standalone copy replacing the proxy. Dependencies originating exclusively from that proxy cease resolving through the group even if cached blobs remain on disk.

**Resolution:** Audit actual dependencies, identify an approved new source or import/mirror artifacts via governance procedures, test in staging, and update membership intentionally. Do not resolve by re-adding unapproved upstreams without policy review.

## 14. Practice exercises

### Exercise 1 — Designing groups by environment

A company operates:

- `maven-releases` (hosted).
- `maven-snapshots` (hosted).
- `maven-central` (proxy).
- `npm-internal` (hosted).
- `npmjs` (proxy).
- `docker-hosted` (hosted).

Requirements: production must not use Maven snapshots; developers may use snapshots; npm clients read both internal and public packages; CI must publish artifacts to the right targets.

**Questions:** Which groups should be created? What members does each have? Which endpoints do publish jobs use?

**Suggested answer:** `maven-prod` includes `maven-releases` + `maven-central`; `maven-dev` adds `maven-snapshots`; `npm-read` includes `npm-internal` + `npmjs`. Maven CI publishes directly to hosted releases/snapshots; npm publishes to `npm-internal`. For Docker, hosted alone suffices for push/pull initially; create a Docker group only when aggregating multiple compatible Docker sources with proper client/registry setup.

### Exercise 2 — Detecting version collisions

A Maven group combines internal hosted and public proxy, and both contain `org/acme/util/1.0.0/util-1.0.0.jar` with differing checksums.

**Questions:** Can you conclude the returned artifact is always from hosted? What should you do before production use?

**Suggested answer:** Never conclude solely from repository type. Inspect member order, version/format behavior, metadata/cache, and real requests. Standardize namespaces to eliminate collisions, pin versions, verify checksums/digests, enforce immutable release policies, and test with an actual Maven client.

### Exercise 3 — Is a group a backup?

Every week a company backs up a YAML file listing group names and members, without backing up blob stores or hosted repository metadata. After a disk failure, they try to restore older releases.

**Questions:** Why is this insufficient? What must be added?

**Suggested answer:** Group configs only describe read routing; they contain no actual artifacts. Consistently back up blob data, metadata/datastore, configurations, and related components per supported procedures; periodically run restore drills and re-fetch artifacts by version/digest to verify.

### Exercise 4 — Reproducing npm install results

A pipeline runs `npm install` through a group with `"some-package": "^2.0.0"` in `package.json` and no committed lockfile. After upstream releases a new version, builds produce different results.

**Questions:** Is the group broken? How do you improve reproducibility?

**Suggested answer:** Not enough evidence to blame the group: semver ranges permit newer matching versions and metadata caches refresh. Commit controlled lockfiles and run `npm ci` where appropriate, verify package integrity, registry source, version policies, and provenance. A group provides a shared read path, not dependency locking on behalf of clients.

### Exercise 5 — Measuring group/proxy impact

A team claims "creating a group will make every build twice as fast."

**Questions:** Design a measurement to confirm or refute this claim.

**Suggested answer:** Select representative workloads and measure p50/p95 download latency, error rates, network bytes, cache hit/miss rates, and Nexus CPU/disk metrics; test both cold and warm caches from equivalent runners. Groups simplify configuration; speedups come primarily from proxy caching, network placement, and server capacity, so there is no fixed multiplier.

## 15. Pre-deployment group design checklist

| Item | Verification question |
| --- | --- |
| Format | Do the group and all members share a supported format? |
| Purpose | Is this group for dev, CI, or production? Are unsuitable experimental sources excluded? |
| Membership | Is the member list and order documented and approved? |
| Collisions | Do any packages share coordinates/names/tags across hosted and proxy? |
| Upstream | Do proxies have trusted sources, TLS, egress, and appropriate cache policies? |
| Client | Do Maven/npm/Docker use valid endpoints/hostnames and supported client versions? |
| Publish | Do publish jobs target hosted directly; if using a writable group, is support verified? |
| Permissions | Are read, publish, and admin accounts separated and negatively tested? |
| Integrity | Are lockfiles/checksums/digests and release traceability enforced? |
| Performance | Have concurrent loads, metadata behavior, cache misses, and upstream outages been tested? |
| Lifecycle | Are retention/cleanup applied on appropriate members so rollback releases are protected? |
| Recovery | Do backup/restore cover blobs, metadata, and configs, and can artifacts be pulled via group? |
| Changes | Is there a group-config rollback plan with before/after verification builds? |

## 16. Summary

**A group repository is a unified access point allowing clients to read artifacts across multiple same-format member repositories.** It simplifies Maven, npm, and Docker configuration in CI/CD and centralizes dependency source management, though it neither duplicates all artifacts nor guarantees package safety.

An effective architecture **publishes to hosted**, **proxies external sources under governance**, and **serves clients through environment-appropriate groups**. Understanding member order, coordinate collisions, metadata/caching behavior, permissions, retention, and backend storage prevents builds from resolving wrong artifacts or losing versions required for rollback.

Before promoting a group to production, test across every target format and CI account, verify checksums/digests of key versions, measure performance from real runners, and rehearse end-to-end recovery.
