# Distinguishing System Configuration from Per-Repository Configuration in Nexus Repository

## 1. The Problem: Change One Place, What Gets Affected?

In **Sonatype Nexus Repository**, administrators configure both service-wide settings—such as listening ports, LDAP connections, and outbound HTTP proxies—and individual Maven, npm, and Docker repositories serving CI/CD. These options operate at **different scopes of impact**. Confusing scopes can break one repository, multiple repositories, or the entire instance.

Examples:

- Changing the **upstream** URL in one Maven proxy repository primarily affects requests flowing through that repository (and groups containing it).
- Changing the **instance-wide HTTP proxy** can prevent multiple proxy repositories from reaching upstream simultaneously.
- Disabling an active **security realm** used for authentication can lock out users across many repositories.
- Reordering **members of a Maven group** only changes how that group searches for artifacts; member repositories retain their own settings.
- Changing a repository’s **blob store** requires considering where existing data lives, whereas creating or monitoring blob stores is shared resource administration.

Therefore, before modifying configuration, answer three questions: **which scope owns the setting, which repositories reference it, and which read/write flows will the change affect?**

### Learning Objectives

After this lesson, readers will be able to:

1. Distinguish three layers: **runtime/deployment**, **instance and shared resources**, and **per-repository configuration**.
2. Identify *central definition → repository reference* relationships and *default-override* patterns.
3. Determine the impact of modifying hosted, proxy, or group repositories for Maven, npm, and Docker.
4. Pick the right place to edit, verify via UI/API, and assess effects on CI/CD, authorization, cleanup, storage, and backups.

## 2. The Three-Layer Configuration Model

From an operational perspective, configuration can be grouped into three layers. This is a **scope analysis model** to avoid confusion, not three fixed menu sections across every Nexus UI version.

| Layer | Managed objects | Examples | Potential blast radius |
|---|---|---|---|
| **Layer 1: Runtime/deployment** | Nexus process, JVM, networking, filesystem, container/orchestrator | Application port, context path, data directory, JVM memory, database connection, reverse proxy/TLS, service secrets | Single instance or multiple nodes depending on deployment topology |
| **Layer 2: Instance and shared resources** | Policies or resources defined for the Nexus instance | Realms, users/roles/privileges, anonymous access, outbound HTTP defaults, SMTP, blob stores, routing rules, cleanup policies, scheduled tasks | Multiple repositories sharing them, sometimes the whole instance |
| **Layer 3: Repository** | A specific repository identified by name, format, and type | Hosted deployment policy; proxy remote URL/cache; group members/order; selected blob store; attached cleanup policies; online/offline; Docker connector | That repository, plus clients/groups depending on it |

```mermaid
flowchart TD
    RT["Runtime / infrastructure<br/>HTTP port, context path, JVM, DB, TLS"] --> NX["Nexus Repository instance"]
    NX --> G["Shared settings<br/>Realms, roles, outbound HTTP, tasks"]
    NX --> BS["Blob stores / policies / routing rules"]
    NX --> MR["Repository: Maven hosted"]
    NX --> PR["Repository: Maven proxy"]
    NX --> GR["Repository: Maven group"]
    BS -. "referenced / applied" .-> MR
    BS -. "referenced / applied" .-> PR
    GR --> MR
    GR --> PR
    G -. "authentication and access control" .-> MR
    G -. "authentication and access control" .-> PR
    G -. "authentication and access control" .-> GR
```

The diagram shows **dependency relationships**. Even when a setting resides on a repository, clients using a group can still be affected. Even though a blob store is created in shared administration, selecting the blob store happens inside hosted/proxy repository configuration.

**Additional distinction:** Maven `settings.xml`, `.npmrc`, Docker `config.json`, Jenkinsfiles, or GitHub Actions workflows are **client/CI configurations**, not Nexus system configurations. They govern which address clients call and which credentials they send. When Nexus endpoints change, both server and client configs may need review.

## 3. Runtime Configuration: How Does the Application Run?

For **Nexus Repository self-hosted**, runtime options typically reside in configuration files, environment variables, or the deployment platform; for example:

| Setting | Common management location | Why is it not repository configuration? |
|---|---|---|
| Application HTTP port | `$data-dir/etc/nexus.properties`, deployment args, container/ingress mappings | The port serves the entire application |
| Context path | `nexus-context-path` in `nexus.properties` | Changes the base path of many API and repository URLs |
| JVM heap, GC, resources | vmoptions files / container/JVM settings per version guide | Affects overall process capacity |
| Data directory, database connection | Deployment and environment configuration | Configured alongside instance metadata storage |
| TLS, DNS, load balancer, reverse proxy | Infrastructure in front of Nexus or connection configuration | Governs how clients reach Nexus |
| Service secrets | Secret manager, Kubernetes Secret, or protected file per supported mechanism | Does not belong to a single repo merely because one pipeline uses it |

**Illustrative** configuration snippet, applicable when deployment method and version support those properties:

```properties
# $data-dir/etc/nexus.properties (self-hosted)
application-port=8081
nexus-context-path=/
```

In Nexus Repository 3, keep customizations in `$data-dir/etc/nexus.properties` instead of editing `$install-dir/etc/nexus-default.properties`, because the latter holds distribution defaults and may be overwritten during upgrades. Changing context path or public hostname also requires checking reverse proxies, repository URLs, API clients, and webhooks. Runtime configuration often requires a restart or rollout depending on the setting; consult documentation for the exact running version.

**Do not confuse two port types:** `application-port=8081` is the instance’s main HTTP port; a *Docker repository port connector* (when using port-based routing) is configured per Docker repository, yet each port remains a shared host network resource and must not collide with other ports.

With **Nexus Repository Cloud**, most OS/JVM/database/service settings are provider-managed. Do not assume Cloud operators can edit `nexus.properties` or use Docker port connectors as in self-hosted deployments.

Sources: [Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html), [Docker Registry](https://help.sonatype.com/en/docker-registry.html).

## 4. Instance Configuration: Shared Policies and Resources

### 4.1. Authentication and Authorization

**Authentication** answers “who is this?”; **authorization** answers “what is this user allowed to do?”.

Instance-level security configurations typically include:

- **Realms**: define active authentication sources/mechanisms and priority order; e.g., local, LDAP, Docker Bearer Token Realm for applicable Docker workflows.
- **Users, roles, privileges**: define principals and permissions; repository privileges can be scoped by format, repository name, and action.
- **Anonymous access**: enables/disables unauthenticated access at the instance level, paired with the anonymous user’s roles/privileges.
- **Content selectors**: define content-filtering expressions attached to privileges; can restrict access to a subset of paths/assets.

A user authenticates against the **instance**, not by “logging into a separate user database” per Maven repository. However, they may hold read permission for `maven-public` without write permission for `maven-releases`. Thus, encountering `403` on a repository does not necessarily point to a realm problem; check the permissions assigned to that repository.

Example least-privilege matrix:

| Group/account | Group for downloading dependencies | Hosted for releasing | Admin permissions |
|---|---|---|---|
| Developer | Read/browse `maven-public` | No write access by default | None |
| CI build | Read/browse `maven-public` | Required add/read for `maven-releases` or `maven-snapshots` | None |
| Operator | Per job role | Per job role | Only needed admin privileges |

Repository names and roles above are illustrative. Exact privilege granularity depends on format, API action, and version. Never grant instance-wide admin rights just to resolve a single publish failure.

**Scope impact:** disabling the LDAP realm can affect many user groups; editing add permission solely on `maven-releases` only affects writes to that repository for relevant roles.

Sources: [Authentication](https://help.sonatype.com/en/authentication.html), [Realms](https://help.sonatype.com/en/realms.html), [Security Management API](https://help.sonatype.com/en/security-management-api.html).

### 4.2. Outbound HTTP Defaults and Outbound HTTP Proxy

A Nexus proxy repository can fetch dependencies from Maven Central, the npm registry, or a partner registry. When the server must traverse a corporate network proxy, **outbound HTTP/HTTPS proxy** settings are usually managed centrally in the instance’s HTTP settings.

However, **HTTP request settings inside each proxy repository can override instance defaults** when the corresponding override toggle is enabled. Distinguish:

| Scenario | Appropriate place to edit | Impact |
|---|---|---|
| Both Maven Central and npm fail to reach the Internet because the corporate proxy host changed | Instance-level HTTP/HTTPS proxy | Multiple proxy repositories may be affected |
| Only `maven-central` times out because its upstream responds slowly | HTTP request settings on `maven-central` itself (if version supports it) | That repository and groups consuming it |
| Only one upstream requires separate credentials | HTTP authentication inside the corresponding **proxy repository** | Avoids sharing credentials across all upstreams |
| One upstream uses an untrusted TLS certificate | Truststore/certificate and trust config per supported mechanism | May require action at both instance and repo level |

Note two distinct uses of the word “proxy”:

- Corporate **HTTP forward proxy** enables Nexus to reach external networks; this is network connectivity configuration.
- **Nexus proxy repository** caches content from an upstream registry; it has its own remote URL, cache settings, and repository permissions.

If a remote URL is wrong, fix it in the repository; if all outbound Internet connectivity fails, check instance-wide HTTP settings first. Raising the instance default HTTP timeout just to work around one slow upstream alters wait times for every other repository.

Sources: [HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

### 4.3. Blob Stores: Created Centrally, Selected Individually

A blob store holds artifact **binary data**. You may have multiple blob stores such as `default`, `releases-store`, and `snapshots-store`; they are created and administered under **Blob Stores**. Each hosted/proxy repository has a **Blob Store** field selecting where its data is stored. Group repositories aggregate lookup results from members and do not hold an asset set like hosted/proxy repositories.

```mermaid
flowchart LR
    R1["maven-releases<br/>hosted"] --> B1["releases-store<br/>blob store"]
    R2["maven-snapshots<br/>hosted"] --> B2["snapshots-store<br/>blob store"]
    R3["maven-central<br/>proxy"] --> B2
    RG["maven-public<br/>group"] --> R1
    RG --> R2
    RG --> R3
```

One blob store can be shared by multiple repositories. That changes the **blast radius**: an inaccessible blob store can break multiple repositories simultaneously, even though each repository’s own config remains valid.

**Key reminders:**

1. Creating blob stores and monitoring capacity are operations on **shared resources**; binding a repository to a blob store is a **per-repository** decision.
2. A blob store **soft quota** is a warning threshold, not a hard block preventing all writes.
3. Never alter an active blob store’s path or move/delete physical files via OS commands. Follow migration tasks/guides suitable for the blob store type and Nexus release.
4. Backup/restore must preserve consistency between metadata/database and blob data; backing up “repository configurations” alone cannot restore artifacts.

Sources: [Blob Stores](https://help.sonatype.com/en/blob-stores.html), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

### 4.4. Cleanup Policies, Routing Rules, and Scheduled Tasks

These are the clearest examples of **define once, apply per repository**:

| Shared object | Where defined? | Link to repository | Impact to assess |
|---|---|---|---|
| **Cleanup policy** | Cleanup Policies section | Select one or more policies on each hosted/proxy repository | Changing policy criteria can affect every repository using it |
| **Routing rule** | Routing Rules section | Assign rule to one or more proxy repositories | Can block or allow paths sent upstream |
| **Scheduled task** | Tasks/administration section | A task may target a specified repo or blob store; some tasks run instance-wide | Inspect task parameters, schedule, and resource scope |
| **Content selector** | Security section | Attach selector to privilege/role to restrict accessible content | Editing a shared selector can alter permissions for many principals |

Example: you have a cleanup policy named `expire-old-snapshots` applied to two repositories. Modifying the policy criteria **changes both repositories**; detaching the policy from one repository is the narrower change.

Note on retention: cleanup typically **soft-deletes** content. Actual disk space may only be reclaimed after the associated cleanup and **compact blob store** steps. Policies, features, and UI vary by version and edition (Community, Pro, Enterprise, Cloud). Do not assume advanced cleanup features exist in every edition.

Sources: [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html), [Routing Rules](https://help.sonatype.com/en/routing-rules.html), [Tasks](https://help.sonatype.com/en/tasks.html).

## 5. Per-Repository Configuration: Format, Type, and Behavior

Every repository has its own **format** (Maven, npm, Docker, etc.), **type** (hosted/proxy/group if supported by format), and **name**. Repository settings answer:

- Which **format** does this repository serve?
- Does it **store internal releases**, **proxy an upstream**, or **aggregate other repositories**?
- Which **blob store** does it use, which **policies** apply, and is it **online**?
- How does it permit **publish/redeploy** or content access?
- Through which **endpoint** do clients access this repository?

**Distinguish name from URL:** in NXRM3, the repository endpoint usually contains the repository name, e.g., `https://nexus.example.com/repository/maven-public/`. Reverse proxies, context paths, and Docker routing modes can produce different public URLs, so always verify the actual deployed endpoint.

### 5.1. Hosted Repository

Hosted is where Nexus stores self-published artifacts: `maven-releases`, `npm-hosted`, `docker-hosted`. Key fields typically include:

- **Name, format, online/offline**.
- **Blob store**: where binary data is stored.
- **Deployment policy**: controls accepting or rejecting deploys/redeploys; prevents accidental overwrites of immutable releases.
- **Format-specific settings**: such as Maven version policy (Release/Snapshot/Mixed) and layout policy.
- **Cleanup policies** selected for the repository, if available.

For example, `maven-releases` may require release versions and prohibit redeploys, while `maven-snapshots` accepts snapshots per policy. Those are two **different repository configurations**, even inside the same Nexus instance, same LDAP, and even the same blob store.

### 5.2. Proxy Repository

A proxy fetches artifacts from upstream and caches them; e.g., `maven-central` pointing to Maven Central or `npm-proxy` pointing to the npm registry. Typical settings:

| Proxy field | Meaning | When to check? |
|---|---|---|
| **Remote storage URL** | Exact upstream address | Only one repo fails to fetch dependencies |
| **Maximum component age** | Cache age for components before checking changes | Upstream updated yet Nexus still serves cached copy |
| **Maximum metadata age** | Cache age for version lists/metadata | New version not yet appearing in index |
| **Negative cache TTL** | Duration to remember “not found” responses | A newly published version continues returning `404` |
| **Remote authentication** | Credentials for Nexus to reach upstream | Private upstream returns `401/403` |
| **HTTP request override** | Repo-specific timeout/retry/cookies | One slow upstream or special connection requirement |
| **Routing rule** | Restricts requests sent upstream | Want to block queries for a specific namespace |

Cache and authentication fields here belong to the **repository**, though they may depend on instance-level HTTP/truststore configuration. Avoid arbitrarily changing the remote URL of an npm proxy that already holds data; Sonatype recommends creating a new proxy when switching upstreams to prevent cache corruption.

### 5.3. Group Repository

A group provides a single access point, usually for **downloading** dependencies across multiple same-format repositories. Key fields:

- **Member repositories**: list of members.
- **Member order**: controls which repository is queried and returns results first; commonly prioritize hosted before proxy.
- **Name, format, online/offline**, and format-specific options.
- **Writable Repository**: option supported by Sonatype on **npm and Docker** groups to route eligible write requests to a designated repository. Do not assume all groups are read-only, nor assume Maven groups support the same option.

Example:

```text
maven-public (group)
  1. maven-releases (hosted)
  2. maven-snapshots (hosted)
  3. maven-central (proxy)
```

Changing members/order of `maven-public` affects Maven clients using the group endpoint; it **does not** directly change the remote URL or deployment policy of any member. Conversely, modifying `maven-central` itself affects the group because the group depends on it.

Sources: [Repository Management](https://help.sonatype.com/en/repository-management.html), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html), [Repository Types](https://help.sonatype.com/en/repository-types.html).

## 6. Inheritance, Override, and Reference Rules: Avoid Misconceptions

“Global” does not mean **every repository must inherit the exact same value**, and “repository setting” does not mean **zero external dependencies**.

### 6.1. Three Common Relationship Patterns

| Relationship pattern | Example | Accurate understanding |
|---|---|---|
| **Default → override** | Instance default HTTP request timeout; proxy repo has its own override | Repo uses default unless overridden; when override is enabled, repo-specific value governs its requests |
| **Definition → reference** | Blob store, cleanup policy, routing rule; repo selects/attaches them | Editing the shared definition can affect every referencing repo |
| **Grant → resource check** | Role has privilege for one repository | Authentication mechanism is shared; authorization is checked per repo/action/content |

**Do not guess precedence for every field.** Some UI fields are global only, some support overrides, and some are references to shared objects. Read the field description or exact API schema, especially after version upgrades.

### 6.2. Blast Radius Example

Suppose you have these repositories:

```text
                    Nexus instance
                    HTTP outbound proxy
                           |
        +------------------+----------------+
        |                                   |
   maven-central                         npm-proxy
    (proxy)                              (proxy)
        |                                   |
   maven-public                          npm-group
    (group)                               (group)
```

- **Editing the shared outbound HTTP proxy** can affect both Maven and npm branches.
- **Editing `maven-central` remote URL** affects the Maven branch and `maven-public` consumers, without directly changing `npm-proxy`.
- **Editing `maven-public` group members** changes how the group searches, without deleting or altering components stored in hosted repositories.
- **Disabling the realm** used by CI accounts can break both Maven and npm pipelines if they authenticate through that realm.

In practice, the “affected scope” always includes **indirect dependencies** (groups, CI, registries, users), not just where the config field is stored.

## 7. Classifying Real-World Requests

Use the following table as a quick lookup when receiving an operations ticket.

| Request or incident | Config scope to check first | Reason |
|---|---|---|
| Change main web port `8081` | Runtime/infrastructure | Port of the Nexus application |
| Increase JVM heap | Runtime/infrastructure | Process-wide resource |
| Switch public URL from HTTP to HTTPS | Reverse proxy/TLS and base URL; review clients | Multiple endpoints may change |
| Configure LDAP integration | Instance: realm/security | Shared across users/repositories |
| Allow CI to deploy only to one Maven hosted repo | Instance: role/privilege **scoped to specific repository** | Permissions defined centrally but checked per resource |
| Change corporate HTTP forward proxy | Instance: outbound HTTP settings | Multiple proxy repos share Internet egress |
| Change upstream of `npm-proxy` | Repository: remote URL; consider creating new repo | Each proxy repo has its own source |
| Maven Central is slow while npm is normal | Repository: HTTP request override/cache of that proxy | Narrow tuning for one upstream |
| Create separate binary storage for releases | Shared: create blob store; repo: select blob store | Shared object + usage binding |
| Block Maven release redeploys | Hosted repository: deployment policy | Write policy of that single repo |
| Maven build does not see new snapshot | Proxy cache, group membership, Maven version policy | Depends on artifact location and read path |
| Add hosted repo to `maven-public` | Group repository: membership/order | Controls group lookup behavior |
| Block npm packages from an upstream namespace | Shared routing rule attached to corresponding proxy | Restricts requests sent upstream |
| Purge old packages across two repos with same criteria | Shared cleanup policy + attach to both repos + corresponding task | Shared criteria, applied per repo |
| Docker needs a dedicated port | Docker repository connector + network/firewall/TLS | Repo field consumes host-wide port resource |
| Disk full on blob store shared by multiple repos | Shared blob store, cleanup/compaction, infrastructure capacity | Outage spreads to all repos sharing it |
| A Maven user gets `403` when publishing | Privilege/role and hosted repository; verify auth | Realm may work fine while write privilege is missing |

## 8. Three Technical Scenarios Across Maven, npm, and Docker

### 8.1. Maven: Instance Defaults Do Not Govern Release Policy

**Context:** developers fetch dependencies via `maven-public`; Jenkins releases `com.acme:order-api:2.3.0` to `maven-releases`.

```mermaid
flowchart LR
    CI["Jenkins / Maven"] -->|"resolve"| G["maven-public (group)"]
    G --> H["maven-releases (hosted)"]
    G --> P["maven-central (proxy)"]
    P -->|"outbound HTTP"| OUT["Maven Central"]
    CI -->|"deploy"| H
    H --> BS["release blob store"]
```

Places to configure:

1. **Instance:** Jenkins account/role; outbound HTTP proxy if corporate network requires it for Internet egress.
2. **Proxy:** Maven Central URL and component/metadata cache settings, upstream credentials if any.
3. **Group:** members/order of `maven-public`.
4. **Hosted:** Maven version policy, deployment policy, and blob store of `maven-releases`.
5. **Client:** Maven `settings.xml`/`pom.xml` using group for resolve and hosted for deploy.

Example **client** configuration in `pom.xml`:

```xml
<distributionManagement>
  <repository>
    <id>company-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
</distributionManagement>
```

If Jenkins resolves dependencies fine yet deploy returns `403`, do not raise the instance-wide HTTP timeout; inspect the account’s **add/edit privileges** and `maven-releases` **deployment policy** first. If all Maven proxies return upstream connection errors, inspect remote URLs, network proxy, and TLS along the outbound path.

### 8.2. npm: Multiple Consumers Share an Instance with Different Write Policies

Suppose you have `npm-hosted`, `npm-proxy`, and `npm-group`:

```bash
# Clients use group to install dependencies
npm config set registry https://nexus.example.com/repository/npm-group/

# Example: explicitly publish to authorized hosted repo
npm publish --registry=https://nexus.example.com/repository/npm-hosted/
```

When using an npm group’s supported **Writable Repository** setting, administrators can designate a target hosted repo for write requests sent via the group; verify exact options against your running version and setup. Without that configured, target hosted directly as shown to keep permissions and release flows explicit.

If `npm install` hits `404` for a newly published upstream package, check **negative cache TTL** and metadata cache on `npm-proxy`. If `npm publish` returns `403`, check token/privileges and the publish target. Both incidents involve different config scopes despite happening on the same Nexus instance.

### 8.3. Docker: Instance-Level Realm, Endpoints, and Repository-Bound Routing

When running a Docker registry on Nexus, layers are tightly coupled:

- **Instance:** enable appropriate Docker authentication realm (self-hosted), configure users/roles/privileges; ensure TLS and reverse proxy work.
- **Repository:** select Docker hosted/proxy/group, Docker Registry API options, routing mode or port connector per supported mechanism; choose blob store and policies.
- **Network infrastructure:** DNS, listeners, load balancers, and firewalls must route clients to the right registry endpoint.
- **Client:** log in and push/pull using the live registry URL.

Example with a dedicated **port connector** for `docker-hosted` on self-hosted:

```bash
docker login registry.example.com:18080
docker tag order-api:2.3.0 registry.example.com:18080/team/order-api:2.3.0
docker push registry.example.com:18080/team/order-api:2.3.0
```

However, newer versions also support **path-based routing**, introduced in the 3.83.0 line; Cloud uses this approach, while port connectors apply only to certain self-hosted deployments. Therefore, do not treat `18080` or separate hostnames as a mandatory rule for every Docker repository. Choose **one routing model supported by your instance**, then follow that model’s guide.

If Docker `login`/push fails with `401`, distinguish realm/token/permission errors from hostname/TLS/routing errors; do not rush to modify Maven deployment policies or the instance default HTTP proxy.

Sources: [Docker Registry](https://help.sonatype.com/en/docker-registry.html), [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html).

## 9. Inspecting Configuration via UI and REST API

Menu locations differ between **Classic UI** and **Nexus One UI**; some features depend on release, edition, or Cloud/self-hosted. Verify against your live screens and release documentation.

### 9.1. UI Inspection Workflow

1. Identify version/edition and deployment model.
2. Locate corresponding **instance** settings: Security/Realms, HTTP, Blob Stores, Cleanup Policies, Routing Rules, Tasks, or runtime/infra.
3. Open **Repositories**, select the target repository, and inspect format/type/name/online, URL, storage, and hosted/proxy/group specifics.
4. Trace shared links: chosen blob store, attached policies/rules, and whether any group contains that repository.
5. Cross-check how **clients** call Nexus: Maven/npm URLs, Docker registry, CI secrets, service account roles.
6. Record pre-change state, edit only the required scope, and re-verify dependent read/write flows.

### 9.2. A Read-Only API to Inventory Repositories

The Nexus Repository 3 REST API typically offers an endpoint listing repositories:

```http
GET /service/rest/v1/repositories
```

Read-only example using credentials supplied via environment variables/secrets:

```bash
# Example NEXUS_BASE: https://nexus.example.com
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_BASE/service/rest/v1/repositories"
```

Responses can include fields like `name`, `format`, `type`, `url`, and other properties allowed by API permissions/version. This list confirms repository existence but **does not replace full instance info** such as realms, HTTP proxy, or blob store details. When specific fields are needed, inspect your instance’s OpenAPI/Swagger and dedicated endpoints.

**Do not blindly automate every config change through one API:** APIs for repositories, security, cleanup, and blob stores carry different permissions and preconditions. Run write operations only with a recorded baseline, dependency map, and verification plan.

Sources: [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html), [Repository Management](https://help.sonatype.com/en/repository-management.html).

## 10. Safe Configuration Change Workflow in CI/CD

For any change request, follow this sequence:

**Step 1 — State the desired effect.** Example: “Reduce negative cache TTL only for `npm-proxy` to pick up new packages faster,” or “Grant Maven release publish permission to the CI user.”

**Step 2 — Identify configuration ownership.** Classify as runtime, instance/shared resource, repository, or client. If references exist (cleanup policy, blob store, group, routing rule), list every consumer using them.

**Step 3 — Determine blast radius.** Trace: target repo → groups containing it → CI/jobs/developers using those endpoints → accompanying infra/secrets. For instance-level changes, list all repos and teams sharing that setting.

**Step 4 — Define test criteria.** Examples:

- Maven: existing builds resolve, test release publishes per policy, release redeploys rejected where required.
- npm: install via group, publish to right target, verify metadata cache.
- Docker: login, pull, push at the right endpoint with required certificates and permissions.
- Storage: check blob store health, files/capacity, cleanup, and restore capability.
- Security: authorized accounts still succeed; unauthorized accounts stay denied.

**Step 5 — Apply and monitor.** Test in a staging environment when possible, record timestamps/parameters; monitor HTTP 4xx/5xx, logs, repository status, CI jobs, and capacity alerts. Runtime changes also require restart/rollout planning, while membership/policy changes require checking indirect consumers.

**Step 6 — Revert if checks fail.** Revert **the exact edited scope**, re-verify shared configs and build results; never delete data from a blob store to “roll back” a configuration mistake.

### Complete Ticket Example

> **Request:** “Team A’s Maven build does not see a version just published upstream; npm works fine.”
>
> **Investigation:** Build goes through `maven-public` → `maven-central`; upstream has the version, yet Nexus cached metadata/not-found. Verify the version belongs to the right repository, the group includes that member, and the account has read access.
>
> **Reasonable change:** Tune metadata/negative cache on the affected **Maven proxy repository** if symptoms align; do not alter the shared HTTP proxy or broad access groups.
>
> **Verification:** Maven downloads the new version; npm stays unaffected; monitor upstream request rate and consider restoring TTL after the needed window.

## 11. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| “This repo uses LDAP, so LDAP must be configured inside the repo.” | LDAP/realms belong to instance security; privileges can be scoped per repo. |
| “Changing the default proxy changes Maven Central’s remote URL.” | Instance-level HTTP forward proxy differs from a Nexus proxy repository’s remote URL. |
| “Creating a blob store automatically moves artifacts there.” | Repos must reference the desired blob store; migrating existing data requires dedicated procedures. |
| “Attaching a cleanup policy frees disk space immediately.” | Still depends on cleanup task execution, soft deletion, and compaction; verify edition/version. |
| “Adding members to a group gives all members the same config.” | A group only aggregates/routes access; hosted/proxy members retain separate settings. |
| “Groups can never accept publishes.” | Some npm/Docker groups support a writable repository; check format and version. |
| “The Docker connector port is Nexus’s main port.” | Connectors belong to individual Docker repos and bind host ports; main app port is a separate runtime setting. |
| “One repo returning `403` means instance authentication must be turned off.” | Check the account’s permissions for that repo/action first; the realm may be working properly. |
| “Edit `nexus-default.properties` for persistent config.” | On self-hosted, customizations usually go in `$data-dir/etc/nexus.properties` per official guidance. |
| “Every Nexus 3 version shares identical menus and features.” | Release, edition, Cloud/self-hosted, and UI style determine available options. |

## 12. Applied Exercises

**Scenario A:** All Maven and npm proxy repositories time out immediately after infrastructure changed the outbound HTTP forward proxy.

- Priority scope: **instance** and outbound networking. Check global proxy settings, network/DNS, TLS; then check if any repo overrides those settings.

**Scenario B:** Jenkins fails only when writing artifacts to `maven-releases`, while resolving dependencies via `maven-public` succeeds.

- Priority scope: **hosted repository** (deployment/version policy) and **privileges for the Jenkins account**; compare read URL vs. deploy URL.

**Scenario C:** An administrator expands disk capacity for a blob store shared by three repositories.

- Priority scope: **blob store and storage infrastructure**, plus the three referencing repos. Verify monitoring/backups/expansion; avoid editing individual repos unless migrating blob stores.

**Scenario D:** A Docker user succeeds at `login` yet `push` to the registry is still rejected.

- Priority scope: verify **Docker route/endpoint**, **add/write privileges on the target repository**, and **writable target** if going through a supported group. Do not immediately blame the realm since login succeeded.

### Key Takeaways

1. **Runtime** determines how Nexus runs and is reached.
2. **Instance/shared resources** define authentication, authorization, outbound networking, scheduled tasks, and reusable resources.
3. **Repository** determines format, hosted/proxy/group type, upstream, members, caching, write policies, and bound storage.
4. **Client/CI configuration** selects URLs/credentials to consume Nexus; it is an external dependency layer around the service.
5. Before making edits, trace **default/override**, **definition/reference**, and **dependent groups/clients** to keep impact strictly within scope.

### Sonatype References

1. [Repository Management](https://help.sonatype.com/en/repository-management.html).
2. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).
3. [Repository Types](https://help.sonatype.com/en/repository-types.html).
4. [Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html).
5. [HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html).
6. [Authentication](https://help.sonatype.com/en/authentication.html) and [Realms](https://help.sonatype.com/en/realms.html).
7. [Blob Stores](https://help.sonatype.com/en/blob-stores.html).
8. [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) and [Routing Rules](https://help.sonatype.com/en/routing-rules.html).
9. [Docker Registry](https://help.sonatype.com/en/docker-registry.html).
10. [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html).
