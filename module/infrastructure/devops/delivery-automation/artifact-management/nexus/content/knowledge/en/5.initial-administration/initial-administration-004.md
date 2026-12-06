# Inspecting Default Repositories Before Using Nexus Repository

> **Chapter:** Initial Administration  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Context:** Sonatype Nexus Repository manages and distributes artifacts across build/release pipelines, including hosted, proxy, and group repositories for Maven, npm, and Docker, alongside requirements for access control, retention, CI/CD, backups, and troubleshooting.  
> **Reference date:** 2026-11-30. Pre-existing repository names may vary by release, deployment method, or restored configuration; **the live instance's repository list** is the final source of truth.

## 1. Lesson Objectives

After installing Nexus Repository and completing initial admin sign-in, do not immediately point every build job to Nexus. You need to know which repositories exist, their formats and types, whether they are reachable, where proxies fetch from, which members groups point to, and whether read/write permissions align with internal policy.

By the end of this lesson, you will be able to:

1. Identify the Maven and NuGet repositories typically created on a single-node Nexus Repository 3 installation.
2. Distinguish **hosted**, **proxy**, and **group**, and how each is used for dependency downloads and artifact publishing.
3. Inspect the repository list in the admin UI and capture an inventory via read-only REST API calls.
4. Cross-check key settings: URL, online status, remote URL, group members and order, blob store, and version/deployment policy.
5. Run a safe smoke test before configuring Maven, npm, and Docker CI/CD while spotting access, caching, or storage issues.

**Rule:** "Default repositories exist" does not mean "repositories are production-ready." Sample repositories are a starting point for inspection and access design.

## 2. Which Repositories Normally Exist After Installation?

Sonatype's [Repository Types](https://help.sonatype.com/en/repository-types.html) documentation describes **seven** preconfigured repositories for a typical Nexus Repository installation:

| Name | Format | Type | Purpose |
|---|---|---|---|
| `maven-central` | `maven2` | **proxy** | Downloads and caches dependencies from Maven Central for Maven/Gradle. |
| `maven-releases` | `maven2` | **hosted** | Stores stable release versions published by the organization. |
| `maven-snapshots` | `maven2` | **hosted** | Stores development/SNAPSHOT versions for the organization. |
| `maven-public` | `maven2` | **group** | Single read URL combining `maven-releases`, `maven-snapshots`, and `maven-central`. |
| `nuget.org-proxy` | `nuget` | **proxy** | Accesses NuGet Gallery through Nexus. |
| `nuget-hosted` | `nuget` | **hosted** | Stores internal NuGet packages. |
| `nuget-group` | `nuget` | **group** | Single shared endpoint for `nuget-hosted` and `nuget.org-proxy`. |

This is an **expected baseline for comparison**, not a guarantee for every system. If the instance was upgraded from an older release, restored from backup, provisioned from custom templates, or previously administered, the list and settings may differ.

### Important Exception: Newly Initialized HA

According to [High Availability Deployment](https://help.sonatype.com/en/high-availability-deployment.html), when Nexus Repository **is initialized for the first time with HA enabled**, default repositories and the default blob store **are not created automatically**. Therefore, an empty repository list on a fresh HA deployment is not automatically an installation error; check the topology and the repository/blob store creation plan for HA.

On a standard single-node installation, default repositories use a file blob store named **`default`** under the data directory. This shared binary storage is described by Sonatype in the [Storage Guide](https://help.sonatype.com/en/storage-guide.html). For HA, do not assume a `default` blob store exists at initial setup.

### Are npm and Docker Created by Default?

**Do not assume `npm-hosted`, `npm-proxy`, `docker-hosted`, or `docker-proxy` exist by default.** Those names frequently appear in tutorials or preconfigured environments, but they are **not among the seven default repositories** listed above. If the organization plans to run npm or Docker registries, list them under **repositories to design/create next**; never cite a blog example as proof they already exist on your instance.

## 3. Understand Repository Types Before Inspecting

```mermaid
flowchart LR
  C["Developer / CI / CD"] -->|"GET dependency"| G["maven-public\n(group)"]
  G --> H1["maven-releases\n(hosted)"]
  G --> H2["maven-snapshots\n(hosted)"]
  G --> P["maven-central\n(proxy)"]
  P -->|"Cache miss"| U["Maven Central\n(upstream)"]
  CI["Publish pipeline"] -->|"Deploy release"| H1
  CI -->|"Deploy SNAPSHOT"| H2
```

| Type | What Does It Store? | Typical Build Operation | What to Watch |
|---|---|---|---|
| **Hosted** | Organization-uploaded artifacts; Nexus is the authoritative store | Publish `com.example:service:1.2.0` or `1.3.0-SNAPSHOT` | `add`/`edit` permissions, deployment policy, retention, backups |
| **Proxy** | Cached copies of dependencies fetched from upstream | Download JUnit from Maven Central through Nexus | Remote URL, TLS, cache age, proxy connectivity, upstream quota/reliability |
| **Group** | Aggregates multiple hosted/proxy repos behind one endpoint; not a duplicate copy of every asset | Maven/Gradle resolve via a single `maven-public` URL | Members and lookup order, read permissions, do not confuse group with Maven deploy target |

Nexus searches **group members** sequentially in configured order and returns the first match. Sonatype recommends placing **hosted before proxy** to prioritize internal artifacts and reduce remote queries. If the same Maven coordinate exists across multiple members with different contents, member order changes which file clients receive; prevent namespace collisions and control publish rights.

Example: a build fetches `org.junit.jupiter:junit-jupiter-api` from Maven Central via `maven-public`. When the organization's own build releases `com.acme:billing:2.4.0`, **publishing** must target hosted `maven-releases`; a development pipeline with `com.acme:billing:2.5.0-SNAPSHOT` targets `maven-snapshots`. The `maven-public` group is mainly for **resolving/downloading**, not as a Maven deploy destination.

## 4. Preparing an Instance Inspection Session

Before opening Settings, record four items:

- **Address and environment scope**: e.g., `https://nexus.example.internal` for **dev/staging**, **production**, or **HA**; never mix endpoints across environments.
- **Version and edition**: check in the UI or system info; available tabs/capabilities vary by version and entitlement.
- **Account permissions**: viewing full settings requires an admin or repository-admin role; developer accounts may only see repositories they have `browse` rights on.
- **Post-install status**: has the initial wizard changed the `admin` password and set the anonymous access policy yet? These steps directly affect repository testing.

In this lesson, inspection actions are **read-only**. Do not run `DELETE` on a repository, reorder group members, toggle anonymous access, or alter deployment policies in production without a change plan.

## 5. Inspecting Repositories via the Web UI

### Step 1 — Open the Admin List

1. Sign in with an authorized account.
2. Go to **Settings → Repository → Repositories** in Classic UI or **Settings → Repositories** in Nexus One UI; exact Settings group names can vary by version.
3. Record **Name, Format, Type, Status, URL, Blob Store**; also note **Size** and **Health Check** if displayed.
4. Count repositories by **format/type** and compare against Section 2; if any are missing, identify the cause (fresh HA, permissions, custom setup, previously deleted).
5. Open each repository's detail view; **do not edit or save** while auditing current state.

Columns are documented in [Repository Management](https://help.sonatype.com/en/repository-management.html). **Size** on screen is a database estimate of total artifact bytes excluding some index/metadata files; it updates with latency and **does not replace** actual blob store capacity monitoring.

### Step 2 — Confirm Each Repository's Format/Type

Check each row:

| Repository | What to Verify |
|---|---|
| `maven-central` | Format `maven2`, type `proxy`, healthy status, remote URL is the approved Maven Central URL |
| `maven-releases` | Format `maven2`, type `hosted`, version policy **Release**, prohibits unapproved release overwrites |
| `maven-snapshots` | Format `maven2`, type `hosted`, version policy **Snapshot**, dedicated retention and publish permissions |
| `maven-public` | Format `maven2`, type `group`, contains expected members, hosted ordered before proxy |
| `nuget.org-proxy` | Format `nuget`, type `proxy`, remote URL/protocol version matches actual clients |
| `nuget-hosted` | Format `nuget`, type `hosted`, publish permissions restricted by team |
| `nuget-group` | Format `nuget`, type `group`, includes `nuget-hosted` and `nuget.org-proxy` as needed |

If a repository has the expected name yet a different type, **do not pass it**. Renaming a repository does not turn it into a proxy or hosted repository; names can be chosen arbitrarily by administrators.

### Step 3 — Check Online Status and Remote Connectivity

Sonatype distinguishes **Online/Offline** on hosted/group repos and multiple states on proxies:

| Common Proxy Status | Meaning During Inspection |
|---|---|
| **Online – Uninitialized** | Newly created proxy; connection not yet initialized. |
| **Online – Ready to Connect** | Ready to connect, but no successful connection confirmed yet. |
| **Online – Remote Available** | Successfully connected/received responses from upstream. |
| **Online – Remote Manually Blocked** | An administrator intentionally blocked outbound connections to upstream. |
| **Online – Remote Auto Blocked / Unavailable** | Nexus detected a remote error and may temporarily pause requests to protect the system. |
| **Offline** | Repository set offline and unavailable to clients. |

**Do not assume "Online" guarantees dependencies can always be downloaded.** A proxy can be blocked, upstream can fail, proxy credentials may be missing, DNS/TLS may fail, or caches may be stale. Check status messages, logs, and a controlled artifact fetch test in Section 7.

For proxies, check **Remote Storage**; specifically for Maven Central, Maven Repositories documentation shows example URL `https://repo1.maven.org/maven2/`. Other valid Maven Central hosts exist; verify the Sonatype/company-approved host, TLS, and network reachability rather than changing URLs by habit. Cache age and negative cache policies can cause checks to differ from upstream at the same moment.

### Step 4 — Check Group Members and Priority Order

Open `maven-public` and inspect **Group → Member Repositories**:

```text
maven-public (group; maven2)
    ├── maven-releases  (hosted)
    ├── maven-snapshots (hosted)
    └── maven-central   (proxy)
```

These names and ordering illustrate a sound configuration; **record the actual order** rather than treating it as fixed. Verify:

- Every needed member appears **exactly once** per design.
- Members share a **compatible format** with the group.
- **Hosted sits before proxy** where appropriate; if the same package exists in multiple members, group priority affects what builds receive.
- No proxy pointing to an unapproved registry is placed into the shared group.
- Client permissions are granted at the **group URL** and/or member repositories as required.

According to Sonatype, permissions granted on a group apply to its members **when requests go through the group**; requests hitting a member URL directly still require permissions on that member. Thus, a successful test against `maven-public` **does not prove** the account can read `maven-releases` directly.

Open `nuget-group` and confirm `nuget-hosted` and `nuget.org-proxy` per organizational plans. If the company does not use NuGet, document why the defaults are kept or locked down; **do not auto-delete** sample repositories.

### Step 5 — Check Hosted Release/Snapshot and Blob Store Settings

Settings that govern safe CI publishing:

| Setting | Why Check It |
|---|---|
| **Online** | An offline hosted repo cannot serve normal publish/download traffic. |
| **Blob Store** | Confirms binaries land on storage with enough space, backups, and permissions. |
| **Strict Content Type Validation** | Checks file MIME types against format rules, though it is not malware or provenance scanning. |
| **Version Policy** (Maven) | Release/Snapshot/Mixed controls which versions are accepted. |
| **Deployment Policy** | "Disable redeploy" prevents overwriting the same component; "Allow redeploy" permits it conditionally; "Read-only" blocks deploys. |
| **Cleanup Policy** | Governs when old versions are purged; must align with rollback/retention needs. |

Internal designs commonly configure `maven-releases` to **disable redeploying releases**, while `maven-snapshots` uses a policy to prune older test snapshots. **Do not apply bulk cleanup policies** before classifying artifacts needed for production or rollback. If the UI shows blob store `default`, remember it may be a folder under the data directory; capacity and backup plans must cover it accordingly.

## 6. Using the REST API to Save Inventory Without Changing Config

Nexus Repository provides listing endpoints:

- `GET /service/rest/v1/repositories`: repositories the **caller has `browse` permission on**; returns name, format, type, URL, and basic info.
- `GET /service/rest/v1/repositories/{repositoryName}`: basic details for one repository.
- `GET /service/rest/v1/repositorySettings`: fuller configuration details depending on permissions.
- `GET /service/rest/v1/repositories/{format}/{type}/{repositoryName}`: format/type-specific details, where groups typically expose member lists and proxies expose remote URLs.

Cross-check installed APIs via **Nexus One UI → API** or **Classic → Settings → System → API**; Swagger JSON is also served at `/service/rest/swagger.json`. Read-only GET endpoints do not modify configuration.

### 6.1. Retrieve Names, Formats, Types, and URLs

This Bash example uses `curl` and `jq`, assuming you have configured:

- `NEXUS_URL`, e.g. `https://nexus.example.internal`, with **no** trailing `/`.
- `NEXUS_NETRC` pointing to a `.netrc` file provisioned from your secret store/security workflow with an entry for the Nexus host and restricted permissions (e.g., `chmod 600` on Unix).
- An account with **browse** permissions on the repositories to inspect. **Never put literal passwords** into commands stored in Git or CI logs.

```bash
# Assumes NEXUS_URL and NEXUS_NETRC have been configured securely.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  -H 'Accept: application/json' \
  "$NEXUS_URL/service/rest/v1/repositories" |
jq -r '.[] | [.name, .format, .type, .url] | @tsv'
```

Simulated example output (not live environment output):

```text
maven-central      maven2  proxy   https://nexus.example.internal/repository/maven-central
maven-releases     maven2  hosted  https://nexus.example.internal/repository/maven-releases
maven-snapshots    maven2  hosted  https://nexus.example.internal/repository/maven-snapshots
maven-public       maven2  group   https://nexus.example.internal/repository/maven-public
nuget.org-proxy    nuget   proxy   https://nexus.example.internal/repository/nuget.org-proxy
nuget-hosted       nuget   hosted  https://nexus.example.internal/repository/nuget-hosted
nuget-group        nuget   group   https://nexus.example.internal/repository/nuget-group
```

**Comparison note:** the listing API is **filtered by the caller's permissions**. If it returns four repos, you cannot conclude the server only has four repos; verify with an administrative or inventory-scoped account. The API is also not guaranteed to return alphabetical order, so **compare sets** rather than line order.

### 6.2. Inspect Proxy, Hosted, and Group Details Individually

```bash
# View Maven group config; exact fields depend on Nexus version.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  "$NEXUS_URL/service/rest/v1/repositories/maven/group/maven-public" |
jq '{name, online, group, storage}'

# View Maven Central proxy, including remote URL and cache policy if returned.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  "$NEXUS_URL/service/rest/v1/repositories/maven/proxy/maven-central" |
jq '{name, online, proxy, negativeCache, storage, maven}'

# View Maven release hosted, including storage rules and Maven policy.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  "$NEXUS_URL/service/rest/v1/repositories/maven/hosted/maven-releases" |
jq '{name, online, storage, cleanup, maven}'
```

A group response usually includes `group.memberNames`; a proxy usually includes `proxy.remoteUrl`, `proxy.contentMaxAge`, or `proxy.metadataMaxAge`; hosted usually includes `storage.writePolicy`. **Do not let scripts fail if a field is absent**: inspect your running version's Swagger schema and validate fields before using them. `jq` prints `null` for missing fields; `null` does **not** automatically mean misconfiguration.

### 6.3. Handover Inventory Template

For each repository, capture at least:

```text
Inspection date/time (timezone): _____________________
Environment / Nexus URL: _____________________________
Nexus version / edition / topology: ___________________
Repository name: _____________________________________
Format / type: _______________________________________
Status (online / proxy remote): _______________________
Client URL: __________________________________________
Blob store: __________________________________________
Proxy remote URL + cache policy (if applicable): ______
Group members in order (if applicable): _______________
Maven version/layout policy (if applicable): __________
Hosted deployment policy (if applicable): _____________
Cleanup/retention and rollback requirements: __________
Roles with browse/read: _______________________________
Roles with add/edit/delete: ___________________________
Smoke test: HTTP status / artifact / timestamp: _______
Deviations from expected config: ______________________
Owner / target due date: ______________________________
```

Evidence warning: detailed configuration APIs may expose sensitive URLs, realms, or upstream settings. Never attach raw JSON containing credentials to public tickets; retain only reviewed fields.

## 7. Smoke Testing Before Allowing CI/CD Usage

A solid smoke test verifies the **real download path**, **access control**, and group consistency. Use published endpoints and known specific artifacts; note that **GET** checks can trigger a proxy to fetch and **cache** an uncached artifact, so they are not strictly "zero state change." Run them first in dev/staging or an authorized scope.

### 7.1. Test Reading a Maven Central Artifact Through the Group

Example using JUnit `junit:junit:4.13.2` POM file:

```bash
curl --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  -o /dev/null \
  -w 'HTTP=%{http_code} bytes=%{size_download} time=%{time_total}s\n' \
  "$NEXUS_URL/repository/maven-public/junit/junit/4.13.2/junit-4.13.2.pom"
```

If HTTP 200 and bytes > 0, the read path through the group to Maven Central served that artifact. Run it a second time to compare warm-cache response time if policy allows. **Do not conclude all Maven dependencies work** from a single artifact; other packages may need different upstreams, permissions, or hit negative caching.

### 7.2. Test with Least-Privilege Identities

Test three identities appropriate to your environment:

| Identity | Against `maven-public` | Against `maven-releases` / `maven-snapshots` |
|---|---|---|
| Read-only build user | Can read dependencies via group | Direct read only if role permits |
| CI publisher | Resolves dependencies as required | Can `add` to designated hosted; `edit` only if redeploy is allowed |
| Unauthenticated (anonymous) | Read only if anonymous is intentionally enabled and permitted by role | Cannot upload; cannot view private artifacts without permission |

**401** usually indicates missing authentication or an incompatible auth mechanism; **403** usually indicates the identity was denied the action; **404** can mean missing artifact, wrong repo/path, absent upstream package, hidden permissions, or negative cache; **5xx/502/503** suggests server/proxy/upstream/backend errors. Inspect responses and logs before editing repositories.

Per [Anonymous Access](https://help.sonatype.com/en/anonymous-access.html), the default `nx-anonymous` role grants **browse/read across all repositories** when global anonymous access is enabled. Sonatype recommends **disabling anonymous access in production** when unnecessary, or using a custom role scoped strictly to approved readable repositories when needed. Anonymous enablement is a global setting and cannot be inferred from a single URL returning 401.

### 7.3. Test Publishing in an Appropriate Environment

**Never use production for ad-hoc "write tests."** To verify uploads, use a dedicated test repository or an approved test namespace/version, confirming:

- Maven releases publish to `maven-releases`; SNAPSHOTs publish to `maven-snapshots`.
- The CI account holds only needed write rights on that hosted repo, with no delete or instance-wide admin rights.
- Pipelines configure `distributionManagement` or deployment plugins accurately without storing credentials in `pom.xml` or logs.
- Duplicate-version deploys under "Disable redeploy" return **409 Conflict** or equivalent—treat it as a policy behavior to analyze, not a CPU shortage.
- Newly created npm/Docker repositories are tested with protocol-specific clients and appropriate permissions. Docker uses separate registry connectors, realms/tokens, and URLs; never treat Maven results as proof Docker works.

A passing read smoke test does not prove upload permissions work; test each role separately and run write tests only where authorized.

## 8. Pre-Production Checklist

| Check | Acceptance Criterion | If Not Met |
|---|---|---|
| Inventory | Name/format/type/URL list recorded; baseline differences flagged | Check API/UI permissions, HA mode, or custom changes |
| Maven defaults | `maven-central` proxy, `maven-releases`/`maven-snapshots` hosted, `maven-public` group work as needed | Verify each repo and members; plan creation if absent |
| NuGet defaults | Present or documented why unused; no accidental broad access | Review .NET needs, existing NuGet repos, and roles |
| Proxy | Valid HTTPS remote URL, TLS/DNS working, sensible cache policy | Inspect status, logs, upstream, proxy/network |
| Group | Right members, reviewed order, hosted before proxy where suitable | Record deviations, propose tested changes |
| Hosted | Version policy, redeploy policy, cleanup, and backup fit release/rollback | Design publish and retention rules |
| Blob store | Backend, capacity, backup, HA behavior, and latency limits known | Reconcile Data/Blob Store with infra diagram |
| Security | `admin` password changed; anonymous aligned with policy; least-privilege roles | Finish security steps before issuing CI credentials |
| Client smoke test | Artifact GET via group succeeds; logs/HTTP status archived | Troubleshoot permissions, URL, proxy, cache |
| CI/CD | Read URLs vs. publish URLs separated; npm/Docker plans ready if needed | Update build configs and runbooks |

**Acceptance criteria:** a **live comparison table**, rationale for every difference from defaults, and evidence of at least one valid download path. On a fresh HA deployment without default repositories, passing means **knowing clearly which repositories must be created**, not forcing it to look like a single-node setup.

## 9. Example Post-Inspection Decisions

Suppose an organization has 12 Java projects, 6 Node.js projects, and 5 Docker services:

- The API list shows all **seven default Maven/NuGet repositories**; `maven-public` works over HTTPS.
- `maven-releases` and `maven-snapshots` use blob store `default` on a disk with low remaining space.
- Anonymous access is still enabled and `nx-anonymous` has read/browse across all repositories; internal releases need protection.
- No npm or Docker repositories exist yet, though pipelines plan to migrate to Nexus next month.

Sound administrative decisions:

1. **Record the baseline** including URLs, status, remote URLs, member lists, and capacity stats. Do not break sample repositories already used by builds.
2. **Remediate access control** to protect internal releases; separate build readers, CI publishers, and administrators; disable or restrict anonymous access per policy.
3. **Assess blob storage**, retention, and backups before Docker image volume grows rapidly.
4. **Design `npm-hosted`, `npm-proxy`, `npm-group`** and **Docker hosted/proxy/group** separately based on needs, connector ports, TLS, authentication, cleanup, and restore capability. Do not assume they exist already.
5. **Verify Maven reads** through the group and test publishing on a test repo first. Only then update `settings.xml`, `.npmrc`, or Docker registry details in CI.

This example illustrates **evidence-based decisions**, not the state of any specific live instance.

## 10. Common Issues and Triage

| Symptom | Likely Cause | First Check |
|---|---|---|
| Repositories list empty on fresh HA | HA does not auto-create defaults at init | Confirm topology; plan HA repos/blob stores |
| API list shows fewer repos than admin UI | API account lacks `browse` privilege | Compare read account's role permissions |
| `maven-public` returns 404 while `maven-central` downloads | Missing group member, order/permissions, or wrong path | Check member list, permissions, and artifact URL |
| `maven-central` fails to fetch new dependency | Remote unreachable, auto-blocked, proxy URL/TLS, or cache | Check proxy status, logs, upstream request |
| Maven release upload rejected | Pointing to `maven-public`, missing `add`, release policy, or redeploy conflict | Check `distributionManagement`, role, deployment policy |
| Maven snapshot goes to release repo | Maven version policy or wrong publish target | Check `-SNAPSHOT` and `snapshotRepository` |
| Repo name matches yet type/format differs | Custom config or misleading name | Inspect repo details rather than trusting its name |
| Reverse-proxy URL shows wrong host or scheme | Base URL / proxy forwarding mismatch | Compare UI URL with URL used by clients |
| HTTP 401/403 when browsing | Anonymous disabled or role lacks read/browse | Test with authorized account; do not blindly enable anonymous |
| Docker/npm missing from list | Not yet configured | Plan dedicated repositories per format |
| Reported size lower than disk usage | Size excludes metadata/index; deleted blobs still consume space | Compare Blob Stores and filesystem; check cleanup/compact |
| Group serves unintended dependency | Member order or namespace collision | Check hosted/proxy order, package name, and internal version |

## 11. Practice Questions

1. List the four Maven repositories typically seen on a newly installed single-node Nexus Repository. Which are proxy, hosted, and group?
2. `maven-public` has three members and an artifact exists in both internal hosted and proxy. What determines which version is returned?
3. Why should `maven-public` not be used as the default target for `mvn deploy`?
4. A new HA instance has no default repositories or blob stores. Is this necessarily an installation failure?
5. Why can you not conclude the server lacks `nuget-hosted` solely from `GET /service/rest/v1/repositories` called by a read-only account?
6. A build receives 401 when calling the Maven proxy. What should you check before enabling global anonymous access?
7. `maven-releases` currently allows redeploying the same version. How does that impact build reproducibility and auditing?
8. Why does changing `Remote Storage` on a proxy require caution when a cache already exists?
9. After downloading JUnit through `maven-public` returns 200, why can you not conclude release publishing and Docker pulls both work?
10. Draft an inventory template entry for a Maven group: name, format, type, status, URL, blob store, ordered members, role permissions, and smoke test results.

## 12. Official Documentation

The links below are verification references for deployment; documentation and UI section names may change across Sonatype releases:

1. [Repository Types](https://help.sonatype.com/en/repository-types.html) — preconfigured Maven/NuGet repositories, hosted/proxy/group roles, and group behavior.
2. [Repository Management](https://help.sonatype.com/en/repository-management.html) — listing, status fields, URLs, blob stores, and admin permissions.
3. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — online state, remote storage, group ordering, Maven policies, cleanup/deployment.
4. [Repositories API](https://help.sonatype.com/en/repositories-api.html) and [API Reference](https://help.sonatype.com/en/api-reference.html) — listing, fetching details, schemas, and API permissions.
5. [Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Maven Central proxy, releases/snapshots hosted, `maven-public` group, and build integration.
6. [Storage Guide](https://help.sonatype.com/en/storage-guide.html) — default blob store and repository ↔ blob store relationship.
7. [High Availability Deployment](https://help.sonatype.com/en/high-availability-deployment.html) — behavior where fresh HA does not auto-create default repositories/blob stores.
8. [Anonymous Access](https://help.sonatype.com/en/anonymous-access.html), [Access Control](https://help.sonatype.com/en/access-control.html), and [Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html) — roles, permissions, and early-stage security.
9. [Browsing Repositories](https://help.sonatype.com/en/browsing-repositories.html) — browsing contents by identity/privilege.

> **Required outcomes before using Nexus in CI/CD:** verify **existing repositories**, know **which URLs are for reading** and **which are for publishing**, verify **permissions and blob stores**, and save an **inventory + smoke test** as your initial operational baseline.
