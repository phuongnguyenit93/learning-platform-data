# Checking Formats, Repository Types, and Features by Nexus Repository Version

## Objective and Scope

In the build and release pipeline, **Sonatype Nexus Repository** serves as the central hub for storing, distributing, and controlling artifacts. Before configuring Maven, npm, Docker, or a CI/CD tool, an operator must verify three independent questions:

1. **Format:** Does the current Nexus server support the protocol and artifact layout required?
2. **Repository type:** For that format, can you create `hosted`, `proxy`, or `group`, and which type fits the read/write flow?
3. **Version and license capabilities:** Which APIs, security controls, retention policies, backup mechanisms, and operational features does the running Nexus instance actually provide?

This lesson belongs to the **Products and Versions** chapter and focuses on **verifying the capabilities of a deployed system** before designing artifact repositories. After this lesson, you will be able to build a compatibility checklist, cross-check the UI against the REST API, choose the right read/write paths for Maven/npm/Docker, inspect security and retention capabilities, and record evidence so CI/CD never relies on assumptions about a version.

> **Core principle:** Product name, version number, license tier, installed plugins/formats, configuration, and account permissions all affect what a Nexus server actually permits. Never treat the format or feature list of a different version as proof for the server you are operating.

## 1. Distinguishing Format, Repository Type, and Feature

These three concepts are frequently confused during rollout:

| Check Layer | Question Answered | Examples | Verification Evidence |
|---|---|---|---|
| **Format** (`format`) | Which storage layout, metadata, and protocol do artifacts use? | `maven2`, `npm`, `docker`, `raw` | Format list when creating a repo, admin API, tests with the corresponding client |
| **Repository type** (`type`) | How does Nexus manage the data? | `hosted`, `proxy`, `group` | Repository types allowed for that format and existing repo configurations |
| **Feature** (`feature/capability`) | Does the server offer a specific admin or operational function? | Cleanup policy, RBAC, content selector, API, backup mechanism | UI, endpoints, license/edition, settings, controlled testing |
| **Version/edition** | What support scope and behavior apply to the running build? | Nexus Repository 3.x, specific distribution/license | Build info, license details, matching release documentation |

For example, `maven2` is the **repository format name** in Nexus Repository 3; it does not mean "Maven 2 only" or that you are running Nexus Repository 2. A `group` Maven repository can serve dependency downloads from multiple member repositories, yet a release pipeline still typically needs a `hosted` repository as its `deploy` target.

### Three Repository Types

| Type | Role | Typical Usage Path | What to Check |
|---|---|---|---|
| **Hosted** | Nexus accepts and stores artifacts published by the organization | CI writes builds to `maven-releases`, `npm-internal`, or `docker-hosted` | Upload permissions, version immutability, overwrite controls, blob store capacity |
| **Proxy** | Nexus fetches from upstream and caches according to policy | Maven Central, public npm registry, upstream container registry | Upstream URL, upstream authentication, network/proxy, cache TTL, behavior when upstream is unavailable |
| **Group** | Provides one unified read endpoint across multiple member repositories | `maven-public`, `npm-all`, `docker-all` | Member formats, member ordering, read permissions, routing constraints |

Do not infer that **every format supports all three types**. Combinations can vary by version, plugin, configuration, or deployment model; confirm on the exact instance you operate. The safe operational rule is **publish to hosted, consume through group or appropriate hosted/proxy**, unless writing via another endpoint has been explicitly verified.

## 2. Identifying the Exact Product, Version, and Environment

Before inspecting formats, record a technical identification sheet:

| Attribute | Value to Record | Why It Matters |
|---|---|---|
| Product | Nexus Repository; distinguish from other Sonatype products | Prevents applying documentation for Firewall, Lifecycle, or other tools by mistake |
| Version line | Nexus Repository 3 and **full build/version number** | APIs, behavior, and formats can change across releases |
| Edition/license | Edition, license state, and active entitlements | Certain features appear only when the corresponding tier is licensed |
| Hosting model | VM, container, Kubernetes, cloud, or other platform | Determines how images, volumes, networking, backups, and recovery are verified |
| Endpoints | UI/API URLs, repository paths, Docker hostname/port | Helps separate format errors from reverse proxy/connector issues |
| Additional config | Plugins, blob stores, security realms, account privileges | Features may exist on the server but remain hidden or disabled |

Prefer checking the version number from the **About/System Information** view or the system info section in the running UI. Cross-check against distribution metadata, container image **digest**, or installed packages. Container tags such as `latest` or `3` are not reliable proof of the running build, since tags can move or containers might not have been recreated.

In multi-node or multi-proxy environments, verify which server a request actually hits. A public endpoint and a test node may differ in version, configuration, or license.

Once you confirm the build number, consult documentation and release notes for that **exact version line** in Sonatype's official docs—especially when evaluating new features, API changes, or paid capabilities. Never apply a single static feature matrix across all Nexus Repository versions.

## 3. Workflow to Verify Formats and Repository Types

### Step 1 — Check from the Admin UI

With an account holding repository administration permissions:

1. Open **Administration / Repositories** (exact menu labels vary by UI).
2. Review existing repositories; record `name`, `format`, `type`, online status, and URL.
3. Open **Create repository** to inspect the format/type combinations the instance allows you to create. **Inspect the list only**; you do not have to create a repository.
4. For a combination you plan to use, inspect its configuration fields: blob store, upstream, group members, cleanup policy, Docker port, or authentication options.
5. If an option is missing, check licenses, plugins, and admin permissions before concluding the product lacks support.

The list of **existing repositories** and the list of **creatable types** are two different pieces of data. The absence of `docker-hosted` does not prove the server lacks Docker support; conversely, having an existing Docker repo does not guarantee all newer Docker features are available.

### Step 2 — Cross-Check via REST API

In Nexus Repository 3, the admin API generally exposes an endpoint listing repositories:

```bash
# Run from an admin workstation with curl; enter password/token when prompted.
export NEXUS_BASE_URL="https://nexus.example.internal"
export NEXUS_USER="operator"

curl --fail --silent --show-error \
  --user "$NEXUS_USER" \
  "$NEXUS_BASE_URL/service/rest/v1/repositories"
```

To filter quickly with `jq`:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER" \
  "$NEXUS_BASE_URL/service/rest/v1/repositories" |
  jq -r '.[] | [.name, .format, .type, (.online | tostring), .url] | @tsv'
```

An **illustrative** output (not Nexus's default configuration):

```json
[
  {
    "name": "maven-releases",
    "format": "maven2",
    "type": "hosted",
    "url": "https://nexus.example.internal/repository/maven-releases/",
    "online": true
  },
  {
    "name": "maven-public",
    "format": "maven2",
    "type": "group",
    "url": "https://nexus.example.internal/repository/maven-public/",
    "online": true
  },
  {
    "name": "npm-cache",
    "format": "npm",
    "type": "proxy",
    "url": "https://nexus.example.internal/repository/npm-cache/",
    "online": true
  }
]
```

**How to interpret:** The API lists already-configured repositories, not a complete matrix of all creatable formats/types. If the endpoint returns `401` or `403`, check credentials and API permissions; if it returns `404`, check the base URL, reverse proxy routes, and API version. Open the API/Swagger documentation hosted directly on the **instance** to verify supported endpoints and schemas for creating or updating repositories.

**Security note:** The example above passes only the username so `curl` prompts interactively for the password; never put passwords or user tokens directly in commands, pipeline logs, or files committed to Git. In CI/CD, pull credentials from a secret manager and grant only required permissions.

### Step 3 — Verify with a Real Client

The admin API proves configuration; a client proves usability across actual network paths and permissions. Run a **read-only** test using an approved or test artifact:

| Ecosystem | Suggested Test Command | Expected Result |
|---|---|---|
| Maven | `mvn -s ./settings.xml -U dependency:get -Dartifact=group:artifact:version` | Dependency resolves through configured Nexus mirror/group; confirm via log URLs or server logs |
| npm | `npm view lodash version --registry=https://nexus.example.internal/repository/npm-all/` | Package metadata loads from the chosen endpoint |
| Docker | `docker login registry.example.internal` then `docker manifest inspect registry.example.internal/team/app:1.2.3` | Authenticates and reads manifest through the proper Docker registry endpoint |
| Raw | `curl --fail --silent --show-error -O https://nexus.example.internal/repository/raw-public/tools/tool.tar.gz` | Downloads exact content and verifies checksum |

The Maven command must run with a `settings.xml` whose mirror actually points to Nexus; if it silently falls back directly to Maven Central, a successful exit **does not validate** Nexus. For npm, also verify scoped registry settings if using scoped packages. For Docker, Registry V2 endpoints are commonly exposed via a dedicated hostname/port or reverse proxy; do not assume the web UI's `/repository/<name>/` URL works directly as the `docker login` address.

To verify **write** capability, use a test pipeline and a dedicated sandbox hosted repository or authorized namespace; verify upload, re-download, checksums, overwrite policy, and deletion/cleanup. Never test deploys randomly into a release repository serving live consumers.

## 4. Initial Selection Table by Ecosystem

The table below provides **design suggestions**, not a feature guarantee across every version. For every row, still perform the UI, API, and client checks above.

| Need | Common Format | Publish Target | Consume Source | Points to Verify |
|---|---|---|---|---|
| Java/JVM dependencies and releases | `maven2` | Maven **hosted** for releases/snapshots | Maven **group** combining hosted and proxy | Snapshot/release policy, mirror config, checksums, deploy permissions |
| JavaScript/Node.js packages | `npm` | npm **hosted** | Appropriate npm **group** or proxy | Scoped packages, `.npmrc`, auth token, registry URL, publish behavior |
| OCI/Docker images | `docker` | Docker **hosted** | Appropriate Docker **group** or proxy | V2 API, connector/reverse proxy, TLS, auth realm, port/hostname |
| Build files not following a package manager standard | `raw` | Raw **hosted** | Read endpoint matching available format/type | Naming/path rules, checksums, metadata, proxy/group availability |
| Python wheels/sdist | `pypi` if supported by instance | Corresponding hosted | Group/proxy if available | `simple` URL, `pip.conf`, upload client, and permissions |
| NuGet packages | `nuget` if supported by instance | Corresponding hosted | Proxy/group if available | Client protocol, NuGet API version, auth, and feed URL |
| Helm charts / other package formats | Matching format/plugin if available | Per verified capability | Per verified capability | May differ across Helm repo, OCI registry, and plugins; verify on-site |

Do not equate **a ZIP/TAR file uploaded to Raw** with **a package carrying standard metadata**. Placing an npm package inside Raw does not turn it into an npm registry; storing an image tar in Raw does not expose a Docker Registry V2 API. Each client expects format-specific layouts, endpoints, and metadata.

### Example: Separating Maven Flows

```mermaid
flowchart LR
    CI[CI build] -->|mvn deploy| HR[(maven-releases hosted)]
    Dev[Developer / CI dependency resolve] -->|mvn dependency:get| G[(maven-public group)]
    G --> HR
    G --> HS[(maven-snapshots hosted)]
    G --> PX[(maven-central proxy)]
    PX -->|fetch/cache| UP[Upstream Maven Central]
```

The diagram shows **access flows**; it does not imply every group must have these exact members in this order. Actual membership and order affect resolution results, especially on overlapping artifact coordinates or failing proxy repositories.

### Example: Separating npm Flows

For a project using both public and internal packages, place `npm-private` (hosted) and `npm-proxy` inside `npm-all` (group). Developer machines point `npm install` at `npm-all`; release jobs target `npm-private` as the registry for `npm publish`. Verify scope configurations and CI tokens to avoid accidentally publishing internal packages to the public registry.

### Example: Separating Docker Flows

Build pipelines push images to Docker hosted; deployment environments pull images via the authorized registry hostname. When using a group to combine hosted/proxy, verify the pull path from the actual deployment environment, because DNS, connector ports, reverse proxies, TLS, and Docker token flows can differ completely from the Nexus admin URL. Use immutable tags or image digests whenever exact release reproducibility is required.

## 5. Checking Features by Version and Edition

Do not rely on absolute claims like "every Nexus Repository 3 has feature X." Instead, build an evidence-backed **capability checklist** from the running instance:

| Functional Area | Verification Questions | How to Confirm |
|---|---|---|
| Repository management | Do the needed format/type options appear? Can you manage online state, members, and upstreams? | Create repository UI, repo settings, REST API |
| Auth and permissions | Are required realms and repository privileges available? Is your organization's login model supported? | Security UI, read/write account tests, edition/license info |
| Cleanup/retention | Can policies be attached to this repository? Which delete/retain criteria exist? | Cleanup policy UI/API, preview/dry-run if supported by version |
| Blob stores and capacity | Which blob store is bound to the repo, how much space exists, and what maintenance/reclaim tools exist? | Repository/blob store settings, metrics, build-specific ops docs |
| CI/CD integration | Are endpoints and privileges available for Maven/npm/Docker and REST automation? | Instance Swagger, client smoke tests, secret-store tokens |
| Monitoring and troubleshooting | Are corresponding health checks, logs, tasks, metrics, or alerts available? | System/tasks/logs/metrics views and build docs |
| Backup/restore | Which data and configuration backup mechanisms are supported on this deployment model? | Version-specific backup docs, controlled restore test |
| Advanced capabilities | Is a feature gated by license, plugin, edition, or deployment architecture? | Active license, available menus/APIs, product terms, and release notes |

**A feature "in the documentation" is not automatically ready to use:** your account may lack permissions to see the menu, the license may not be activated, a supporting component may be unconfigured, or a feature may apply only to certain formats/types.

### Workflow to Verify a Specific Feature

1. **Set measurable criteria.** Example: "The `maven-snapshots` repo can apply a cleanup policy retaining artifacts per approved rules."
2. **Lock version metadata.** Record build number, edition/license, plugins, and deployment model before comparing against docs.
3. **Check visibility conditions.** Inspect UI and REST API schemas on the same instance; check your account's privileges.
4. **Test in a safe scope.** Create or use a test repository with sample data; run read-only checks or previews where supported.
5. **Record status and limits.** Distinguish `SUPPORTED`, `NOT_AVAILABLE`, `NOT_PERMITTED`, `NOT_CONFIGURED`, and `NOT_TESTED` instead of lumping everything under "unsupported."
6. **Standardize before rollout.** Document repository choices, permissions, security conditions, configs, and rollback steps in your change record.

## 6. Special Checks for Retention, Security, and CI/CD

### Retention Does Not Mean Deletion Immediately Frees Disk Space

For long-lived artifacts, separate **version retention rules** from **physical storage reclamation**:

- Identify immutable artifacts to keep: production-deployed releases, image digests, dependencies needed for reproducible builds.
- Identify cleanable targets: old snapshots, proxy caches per policy, expired test builds; never apply a single policy blindly across all repositories.
- For Docker, consider tag, manifest, and layer relationships; deleting a tag does not necessarily reclaim corresponding bytes right away.
- For blob stores, component deletion, blob soft-deletion marking, and physical storage reclamation can be separate stages. Check **version-specific** tasks/mechanisms, and avoid scheduling heavy cleanup during peak hours by default.
- Test policies on a small sample with a recovery plan before enabling them on production artifact repositories.

### Permissions by Action, Not Just Repository Name

An account downloading dependencies generally only needs **browse/read** privileges; a publish job needs **add/edit** on the specific hosted repository. Delete privileges, config changes, and blob store administration should stay separate. Verify permissions along the actual path: users may read via a group, whereas CI uploads directly to hosted.

If the system uses LDAP/SSO, content selectors, a Docker token realm, or extended auth mechanisms, verify their presence and status on that instance. `401` differs from `403`: `401` typically means authentication was not accepted; `403` typically means the request was authenticated but denied permission—though reverse proxies can also return these status codes.

### CI/CD Configuration Needs Separate Environment Variables

A pipeline commonly uses **two distinct URLs**:

```text
NEXUS_READ_MAVEN_URL=https://nexus.example.internal/repository/maven-public/
NEXUS_WRITE_MAVEN_URL=https://nexus.example.internal/repository/maven-releases/
```

`NEXUS_READ_MAVEN_URL` goes into the mirror/resolver configuration; `NEXUS_WRITE_MAVEN_URL` serves as the publish target using the publish job's credentials. Never commit real usernames/tokens into Git; keep credentials in CI secret stores. For npm, separate URLs used for `npm install` and `npm publish`. For Docker, use the registry hostname and valid TLS supported by the Docker client, which may differ from Nexus's web UI base URL.

Before upgrading Nexus, snapshot verified attributes: repo/type/format list, endpoints, auth mechanisms, retention, scheduled tasks, and a minimal download/publish smoke test suite. Re-run the same tests after upgrading to detect plugin, API, or client compatibility shifts.

## 7. Diagnosing Failed Checks

| Symptom | Hypothesis to Check | Recommended Action |
|---|---|---|
| Format missing when creating repository | Missing capability, different license/plugin, or account lacks privileges | Check build/edition, instance API/docs, and admin permissions |
| Format exists, but desired repo type is unavailable | Format/type combination unavailable in running build | Choose a supported workflow; do not force creation via API |
| Repository API returns `401` / `403` | Credentials, token, role, or proxy | Verify login, privileges, and HTTP responses from the exact endpoint |
| API returns `404` | Wrong base path, route, or endpoint/version | Cross-check UI URL, reverse proxy, and server API docs |
| Upload returns `400`, `405`, or `409` | Wrong API/format, publishing to group/proxy, overwrite prevention policy, duplicate artifact | Verify hosted target, package layout, deployment/version policy, and permissions |
| npm resolves public packages, but internal packages are missing | Group members, scope, registry URL, or permissions | Check `npm config get registry`, `.npmrc`, group order, and permissions |
| Maven succeeds yet Nexus shows no access logs | Maven is hitting another source or mirror does not match | Check effective settings and URLs in dependency resolution logs |
| Docker login/pull fails behind reverse proxy | TLS, hostname/port, Registry V2 route, auth realm/token | Check actual hostname, `/v2/` response, and proxy/connector config |
| Proxy cache fails to fetch new artifacts | Upstream failure, metadata cache, or negative cache | Check remote reachability, cache settings, and request logs; refresh cautiously |
| Storage does not shrink after cleanup | Blobs not physically compacted yet, or metrics not updated | Check blob store/tasks/compaction mechanism for that version |
| Feature disappears or behavior changes after upgrade | Edition/license change, plugin/API shift, or role change | Compare pre/post upgrade reports and build-specific release notes |

When troubleshooting, log complete details: **request URL, timestamp, HTTP status, repository name, format/type, client version, and correlation/log IDs**. Redact tokens, passwords, and sensitive values before sharing logs.

## 8. Pre-Production Verification Record Template

A record like this can be maintained per repository group:

| Field | Example Value |
|---|---|
| Environment | `staging` |
| Product/build | Nexus Repository 3.x — **enter actual build number** |
| Edition/license | **Enter verified status**, do not guess |
| Use case | Maven releases and dependency downloads |
| Format | `maven2` — `SUPPORTED` |
| Hosted publish | `maven-releases` — `SUPPORTED`, controlled upload smoke test |
| Group consume | `maven-public` — `SUPPORTED`, dependency resolution via Nexus |
| Proxy upstream | `maven-central` — verified remote URL and cache |
| Privileges | CI publish: write to hosted; developers: read on group |
| Retention | Policy reviewed; critical release artifacts protected |
| Backup | Mechanism and restore test **must be verified on actual deployment** |
| Evidence | Redacted UI screenshots, API output, client test logs, build-specific release notes |
| Reviewer/date | Enter owner and verification timestamp |

### Acceptance Checklist

- [ ] Recorded actual product, build version, edition/license, and environment.
- [ ] Verified available formats and repository types directly on the instance, not from memory.
- [ ] Listed existing repositories and checked `online` status, upstreams, group members, and blob stores.
- [ ] Tested artifact downloads using the **actual package manager** developers and CI will use.
- [ ] Verified publish target is an appropriate hosted repo and tested write permissions with sample data.
- [ ] Checked authentication, TLS/hostname, group-based permissions, and credential management.
- [ ] Verified retention policies, storage impact, and release protection requirements.
- [ ] Prepared a backup plan and restore test matching the storage architecture.
- [ ] Archived test evidence and planned to re-run checks after every significant upgrade.

## 9. Hands-On Self-Verification Exercise

**Scenario:** A development team has a Java application, an npm frontend, and a Docker image moving through CI/CD. The company wants dependencies centrally cached, release artifacts written only by CI, and temporary builds cleaned up by policy.

**Tasks:**

1. Inspect the build/edition of your running Nexus and list available format/type combinations in the UI; use `GET /service/rest/v1/repositories` to cross-check already-created repositories.
2. Design two logical endpoints per ecosystem: **reading** artifacts from an aggregated/appropriate source and **writing** artifacts to a hosted repository. Note the special case for Docker hostname/connectors.
3. Build a permissions matrix for developers, dependency-resolution jobs, publish jobs, and operations accounts. Do not grant delete permissions to read-only accounts.
4. Pick one test artifact per ecosystem; run download/resolve smoke tests, recording URLs and any error codes. Only test publishing to authorized sandbox repositories.
5. Propose separate retention rules for releases, snapshots, caches, and images; explain how to verify blob store space reclamation for your version.
6. Complete the verification record in Section 8 using `SUPPORTED`, `NOT_AVAILABLE`, `NOT_PERMITTED`, `NOT_CONFIGURED`, or `NOT_TESTED` along with matching evidence.

**Passing criteria:** Another engineer can use your report to reproduce every test step and clearly see **which formats, repository types, and features are active on that specific instance**, as well as the prerequisites for integrating Maven, npm, and Docker into CI/CD.

## Key Takeaway

When operating Nexus, **format dictates the artifact protocol**, **repository type dictates how data is stored or retrieved**, and **version, edition/license, plugins, configuration, and permissions** dictate which capabilities are actually available. Verify against the running server, cross-check via the API, and test with real clients; retain the results as operational evidence so changes across CI/CD, retention, security, backups, and upgrades remain under control.
