# Choosing read and publish endpoints by protocol

> **Chapter:** Repository model  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Context:** Sonatype Nexus Repository manages, distributes, and controls artifacts across build and release workflows using hosted, proxy, and group repositories; supporting Maven, npm, Docker/OCI, and other formats.  
> **Note:** Repository names and hostnames in examples are illustrative. Confirm edition, version, routing, and permissions on each instance before configuring CI/CD.

## 1. Objective and endpoint selection rules

When integrating Nexus into development workflows, two sets of operations require explicit addresses:

- **Read (consume):** Maven/Gradle dependency resolution, npm install/ci, Docker pull, NuGet restore, pip install. Typically uses a **group repository** aggregating internal hosted repos and upstream proxies.
- **Publish (write):** Maven deploy, npm publish, Docker push, NuGet push, twine upload. Typically targets a **hosted repository** with write permissions and suitable version/retention policies.

**Conditional exception:** Nexus Repository **Pro, Pro+, and Enterprise** support configuring a **Writable Repository** for **npm groups** and **Docker groups**. When enabled with a hosted member selected as the write target, clients can publish/push via the group. **Maven groups have no equivalent writable setting**. Community Edition deployments should use dedicated hosted endpoints for npm/Docker publishing. Never assume every group allows writes.

After this lesson, you can choose protocol-accurate read/write URLs, separate service account permissions, test publish → consume loops, and diagnose wrong URLs, types, realms, group membership, or Docker routing.

## 2. Understanding hosted, proxy, and group

| Type | Function | Read | Write |
|---|---|---|---|
| **Hosted** | Stores internal packages/images, enforces deployment and cleanup policies | Yes | Yes, when version policy and permissions allow |
| **Proxy** | Caches packages from Maven Central, npmjs, Docker Hub, or upstream registries | Yes | Not a CI publish destination |
| **Group** | Unified access point aggregating same-format repositories | Yes, generally recommended | Only npm/Docker with **Writable Repository** on entitled editions |

When a client sends a read request to a group, Nexus searches components according to **member order**; a package sharing name/version across multiple members may resolve differently depending on order. Groups do not duplicate all member binaries. Ordering hosted ahead of proxy can prioritize internal artifacts by design, though **namespace collisions** and policies still require governance.

```mermaid
flowchart LR
  C["Developer / CI: resolve, install, pull"] --> G["Group (read)"]
  G --> H["Hosted (internal artifacts)"]
  G --> P["Proxy (upstream cache)"]
  P --> U["Maven Central / npmjs / Docker Hub"]
  CI["Publisher CI"] -->|"Maven deploy / npm publish / Docker push"| H
  CI -. "Only npm/Docker group\nwith Writable Repository" .-> G
```

**Distinguish client URLs from storage:** reading from a group can fetch from hosted or proxy cache. Publishing to hosted writes into the configured blob store for that hosted repository. A group is not a storage folder for dropping arbitrary files.

## 3. Protocol endpoint selection matrix

Assuming `https://nexus.example.internal` and team-standard repository names:

| Protocol | Read endpoint | Publish endpoint | Notes |
|---|---|---|---|
| **Maven/Gradle** | `https://nexus.example.internal/repository/maven-public/` (group) | `.../repository/maven-releases/` or `.../maven-snapshots/` (hosted) | Separate mirror/read from `distributionManagement`/publish |
| **npm** | `https://nexus.example.internal/repository/npm-group/` (group) | `https://nexus.example.internal/repository/npm-hosted/` (hosted) | Use `publishConfig.registry` or `npm publish --registry` |
| **npm group writable** | `.../repository/npm-group/` | Same group URL **only when** writable hosted and valid edition are configured | Does not apply to CE by default |
| **Docker/OCI path-based** | `nexus.example.internal/docker-group/team/api:1.2.0` | `nexus.example.internal/docker-hosted/team/api:1.2.0` | **Image reference** syntax, no `/repository/` |
| **Docker/OCI port connector** | `nexus.example.internal:5001/team/api:1.2.0` | `nexus.example.internal:5002/team/api:1.2.0` | Dedicated port per configured repository/connector |
| **Docker group writable** | Group per active routing mode | Same group when Pro/Pro+/Enterprise configures writable hosted | Verify entitlement and permissions |
| **NuGet v3** | `https://nexus.example.internal/repository/nuget-group/index.json` | `https://nexus.example.internal/repository/nuget-hosted/index.json` | NuGet v3 requires the service index URL |
| **PyPI** | `https://nexus.example.internal/repository/pypi-group/simple` | `https://nexus.example.internal/repository/pypi-hosted/` | `pip` uses Simple API; `twine` uploads to hosted |

Names like `npm-group`, `docker-hosted`, and `pypi-group` are illustrative. Fresh Nexus nodes typically ship sample Maven/NuGet repos; admins create or verify npm/Docker/PyPI repositories as needed.

**Common mistake:** copying the UI repository URL (`/repository/docker-hosted/`) into `docker push` as an image name. Docker uses **registry routing** over `/v2/`, unlike Maven/npm.

## 4. Maven: reading via maven-public, writing separately to releases and snapshots

### 4.1. Repository layout

Suppose the system defines:

- `maven-central` — proxy to Maven Central.
- `maven-releases` — hosted for immutable releases, e.g. `com.acme:billing:1.2.0`.
- `maven-snapshots` — hosted for dev builds, e.g. `com.acme:billing:1.3.0-SNAPSHOT`.
- `maven-public` — group aggregating the three repositories above.

Developers and build pipelines only need the group URL to **resolve** Maven dependencies, whereas publish jobs must target the exact **hosted** URLs.

### 4.2. Maven settings.xml configuration for reads

Example `settings.xml` generated by CI from templates, with read and write credentials injected from a secret store:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-read</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-read</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_TOKEN}</password>
    </server>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
  </servers>
</settings>
```

`NEXUS_*` variables are interpolated by Maven from environment variables. `mirrorOf=*` redirects all standard repositories through this mirror—use only when the group covers every approved dependency source. For specialized builds (localhost, `file://`, integration tests), use `external:*` or Maven mirror exclusions.

**Why IDs matter:** Maven looks up `<server>` with `id = nexus-read` when contacting the mirror with `id = nexus-read`. During deploy, `<server>` `id` must match the ID in `distributionManagement` below. Matching hostnames alone does not make Maven pick the right credentials.

### 4.3. Maven POM configuration for publishing

```xml
<project>
  <!-- ... -->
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
```

`mvn deploy` chooses `snapshotRepository` when the project version ends in `-SNAPSHOT`; release versions choose `repository`. Never deploy to `maven-public` or `maven-central`. `mirrorOf` affects only **resolution**; it does not turn a Maven group into an upload target.

On hosted repositories, check:

- **Version Policy:** releases accept stable versions; snapshots accept `-SNAPSHOT` versions.
- **Deployment Policy:** release repos typically disable redeploy for the same version to preserve immutability and traceability.
- **Permissions:** publisher accounts need `add` on the target hosted repo, and `edit` only when updates are genuinely required by policy.
- **Retention:** snapshots can be cleaned on a shorter lifecycle than releases; protect production and rollback artifacts.

### 4.4. Gradle Kotlin DSL

With `maven-publish`, `repositories` configures reading and `publishing.repositories` configures writing:

```kotlin
plugins {
    id("maven-publish")
}

repositories {
    maven {
        url = uri("https://nexus.example.internal/repository/maven-public/")
        credentials {
            username = providers.environmentVariable("NEXUS_READ_USER").get()
            password = providers.environmentVariable("NEXUS_READ_TOKEN").get()
        }
    }
}

publishing {
    repositories {
        maven {
            val snapshot = project.version.toString().endsWith("-SNAPSHOT")
            url = uri(
                if (snapshot)
                    "https://nexus.example.internal/repository/maven-snapshots/"
                else
                    "https://nexus.example.internal/repository/maven-releases/"
            )
            credentials {
                username = providers.environmentVariable("NEXUS_PUBLISH_USER").get()
                password = providers.environmentVariable("NEXUS_PUBLISH_TOKEN").get()
            }
        }
    }
}
```

This snippet demonstrates endpoint selection; real publishing also requires defining Gradle publications/artifacts. If reads do not require private auth, read credentials can be adjusted accordingly.

**Verification:** read via `maven-public` in a real build; publish a test version to a test hosted repo with a publisher account, then resolve that version back through the group. Source: [Maven Repositories](https://help.sonatype.com/en/maven-repositories.html).

## 5. npm: npm-group to install, npm-hosted to publish

### 5.1. Reading dependencies

Common layout:

- `npm-proxy` — proxy to organization-approved upstream npm registry.
- `npm-hosted` — hosted internal packages.
- `npm-group` — group combining both, prioritizing internal sources properly.

In the project's `.npmrc`:

```ini
registry=https://nexus.example.internal/repository/npm-group/
```

Verify:

```bash
npm config get registry
npm view lodash version --registry=https://nexus.example.internal/repository/npm-group/
npm ci
```

`npm ci` may still download tarballs from hardcoded `resolved` URLs inside lockfiles, especially lockfiles generated prior to Nexus adoption. When auditing "all dependencies flow through Nexus," inspect network/lockfile logs and CI registry policies rather than checking `registry` alone.

### 5.2. Separate publish path

Pass `--registry` at runtime:

```bash
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
```

Or pin in `package.json` to prevent accidentally publishing to public npm:

```json
{
  "name": "@acme/widget",
  "version": "1.2.0",
  "publishConfig": {
    "registry": "https://nexus.example.internal/repository/npm-hosted/"
  }
}
```

Use an internal scope such as `@acme/*`, enforce unique versions, restrict publish roles, and retain releases for rollback.

For modern npm CLIs, Sonatype documents enabling the **npm Bearer Token Realm** and logging in interactively via:

```bash
npm login --auth-type=legacy \
  --registry=https://nexus.example.internal/repository/npm-hosted/
```

CI should pull credentials/tokens from a secret store, configure auth **scoped to the exact registry host/path**, avoid printing tokens via `npm config list`, and never commit tokens to Git. Logging in successfully against an npm group does not imply write rights on another npm hosted repository.

### 5.3. Exception: publishing through a licensed npm group

Per [Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html), **Pro/Pro+/Enterprise** editions allow setting a **Writable Repository** on an npm group. When `npm-group` designates `npm-hosted` as its writable member, commands such as:

```bash
npm publish --registry=https://nexus.example.internal/repository/npm-group/
```

store the package in that designated hosted member. Verify **edition + permissions + writable member**, and never assume this works on Community Edition. Standard designs often keep the hosted URL as a separate publish endpoint for cleaner auditing.

**Do not confuse read access on a group with a writable group:** these are distinct capabilities. Reading aggregates cached/hosted sources; a writable group routes writes to one designated target rather than arbitrarily picking among members. Sources: [Configuring npm](https://help.sonatype.com/en/configuring-npm.html), [Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html), [npm Security](https://help.sonatype.com/en/npm-security.html).

## 6. Docker/OCI: read and write paths depend on registry routing

Docker clients use **Registry HTTP API V2**, identifying repositories via **path-based routing**, **subdomains**, **port connectors**, or reverse proxy mappings. You cannot pass `/repository/docker-group/` directly to `docker pull`.

Sonatype introduced **path-based routing in Nexus Repository 3.83.0** and recommends it for new deployments; it is the **only routing mode on Nexus Repository Cloud**.

| Routing | Image reference read via group | Notes |
|---|---|---|
| **Path-based (≥3.83)** | `nexus.example.internal/docker-group/team/api:1.0.0` | Repository name sits in image path, **no** `/repository/` |
| **Subdomain (self-hosted, entitlement)** | `docker-group.nexus.example.internal/team/api:1.0.0` | Subdomain maps to Docker repo; needs matching DNS/TLS |
| **Port connector (legacy self-hosted)** | `nexus.example.internal:5001/team/api:1.0.0` | Per-repo connector/port; needs firewall/TLS |
| **Reverse proxy mapping (self-hosted)** | `registry-read.example.internal/team/api:1.0.0` | Proxy maps host/port to the target Nexus Docker repo |

**Never casually mix Docker routing modes within the same setup.** Migrating from port connectors to path-based routing requires coordinated updates to image references, login targets, Kubernetes manifests, caches, and pipelines.

### 6.1. Path-based example: group pull, hosted push

Assume Nexus ≥3.83 with path-based routing enabled on both `docker-group` and `docker-hosted` over HTTPS. Authenticate against the **registry host**:

```bash
docker login nexus.example.internal
```

Pull via group:

```bash
docker pull nexus.example.internal/docker-group/team/api:1.0.0
```

Build `api:1.0.0` and publish to an authorized hosted repository:

```bash
docker tag api:1.0.0 nexus.example.internal/docker-hosted/team/api:1.0.0
docker push nexus.example.internal/docker-hosted/team/api:1.0.0
```

If `docker-group` includes `docker-hosted` and the account has read permissions, the newly published image can be pulled via the group prefix:

```bash
docker pull nexus.example.internal/docker-group/team/api:1.0.0
```

**Watch out:**

- **Correct path-based image reference:** `nexus.example.internal/docker-hosted/team/api:1.0.0`.
- **Incorrect path-based image reference:** `nexus.example.internal/repository/docker-hosted/team/api:1.0.0`. `/repository/` is the generic HTTP repo prefix, not Docker routing.
- `docker login` takes the **registry host** (or `host:port` for connectors), without `/repository/...`. Docker exchanges auth via `/v2/`.
- When configuring a **Docker proxy from one Nexus to another Nexus**, the proxy's **Remote URL** may use `https://other-nexus.example/repository/docker-repo/`; that is **server-to-server configuration**, distinct from Docker CLI image references.

### 6.2. Self-hosted port connector example

Suppose the administrator configures:

- `docker-group`: TLS connector at `nexus.example.internal:5001`.
- `docker-hosted`: TLS connector at `nexus.example.internal:5002`.

Then:

```bash
# Read channel
docker login nexus.example.internal:5001
docker pull nexus.example.internal:5001/team/api:1.0.0

# Write channel
docker login nexus.example.internal:5002
docker tag api:1.0.0 nexus.example.internal:5002/team/api:1.0.0
docker push nexus.example.internal:5002/team/api:1.0.0
```

Ports above are illustrative. Verify exact ports under **Repository Connectors**; never assume the web UI port is the registry port. Sonatype advises limiting connector counts due to resource overhead.

### 6.3. Exception: writable Docker group

Per [Pushing Images to a Group Repository](https://help.sonatype.com/en/pushing-images-to-a-group-repository.html), **Pro/Pro+/Enterprise** editions can designate a **Writable Repository** on a Docker group. The group accepts pushes and stores them in the selected hosted repository while checking for existing layers across members to avoid redundant uploads. Restrictions apply—for example, staging moves are unsupported for writable members per docs.

On Community Edition or groups without a writable member, **push directly to Docker hosted**, never to a proxy. Group pulls work normally with proper permissions.

### 6.4. Authentication and TLS

- On self-hosted instances, enable **Docker Bearer Token Realm** per docs so Docker/OCI clients authenticate properly; Cloud manages realms automatically.
- `read` role on Docker group enables pulls; publishers need appropriate write permissions on the target endpoint/hosted repo.
- Use valid HTTPS certificates and DNS-resolved registry hostnames; never disable TLS verification in production to bypass a trust error.
- `docker login` typically writes credentials to `~/.docker/config.json`; isolate on runners, source from secret managers, and avoid bundling into build artifacts.

Sources: [Docker Registry](https://help.sonatype.com/en/docker-registry.html), [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html), [Pushing Images](https://help.sonatype.com/en/pushing-images.html).

## 7. NuGet and PyPI: client API-specific URL suffixes

### 7.1. NuGet v3

For NuGet v3, sources usually require **`/index.json`** so clients discover service endpoints:

```bash
# Read via NuGet group
dotnet restore --source \
  https://nexus.example.internal/repository/nuget-group/index.json

# Publish test package to NuGet hosted; key from secret manager
dotnet nuget push ./Acme.Lib.1.0.0.nupkg \
  --source https://nexus.example.internal/repository/nuget-hosted/index.json \
  --api-key "$NUGET_API_KEY"
```

Do not replace v3 `/index.json` with a Maven URL or bare root path; Sonatype notes omitting `/index.json` can trigger protocol mismatch / 502 errors on groups. `dotnet nuget push --skip-duplicate` does not always skip duplicates cleanly against Nexus: the server may return HTTP **400** for existing packages whereas the flag typically expects **409**.

Sources: [Configure NuGet With Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html), [NuGet CLI Usage](https://help.sonatype.com/en/nuget-cli-usage.html).

### 7.2. PyPI

`pip` uses the **Simple API** through the group; `twine` uploads to hosted:

```bash
python -m pip install \
  --index-url https://nexus.example.internal/repository/pypi-group/simple \
  example-package

python -m twine upload \
  --repository-url https://nexus.example.internal/repository/pypi-hosted/ \
  dist/*
```

The two URLs differ because the client protocols differ. Supply twine credentials via `TWINE_USERNAME`/`TWINE_PASSWORD` from a secret manager. Before running `pip` in egress-restricted networks, check `extra-index-url` or inherited configs that could cause `pip` to contact public PyPI directly.

## 8. Aligning permissions with read/write paths

| Role | Read endpoint | Write endpoint | Restrictions |
|---|---|---|---|
| **Developer** | Group for resolve/install/pull | No publish needed for read-only dev work | Never grant broad delete/admin |
| **CI build reader** | `read` and `browse` as needed on group | None | No administrative accounts |
| **CI publisher** | May read group to build | `add` on project hosted; `edit` only if policy requires | Never grant across all repos |
| **CD deployer** | Read approved release group/hosted | Usually none | Must not alter releases |
| **Repository admin** | Per operational duties | Per administrative duties | Never use admin credentials in pipelines |

Nexus applies group privileges to members **when requests pass through the group**. An account can read `maven-public` successfully yet fail direct reads on `maven-releases` if direct member privileges are absent. Likewise, read access on a Docker group never grants push access to Docker hosted.

With writable npm/Docker groups, check **group endpoint privileges**, **target writable member**, content selector rules, and licensing. Never assign `nx-admin` just to "make a 403 go away."

Store tokens and passwords in secret stores, separate **readers** from **publishers**, and scope credentials per job/environment. For npm, scope auth to the exact registry host/path. For Docker, protect `DOCKER_CONFIG`. For Maven, protect CI-generated `settings.xml`.

## 9. Verifying endpoints in the UI and API

Never guess endpoints from a blog post or repository name. Before updating any pipeline:

1. Record **Nexus version, edition, Cloud vs. self-hosted, base URL, reverse proxy/TLS**.
2. In **Settings → Repository → Repositories** (or Nexus One UI equivalent), confirm **Name, Format, Type, Online, URL**.
3. For **groups**, inspect the **ordered member list**; check **Writable Repository** only for npm/Docker groups on eligible editions.
4. For **hosted**, verify **blob store, version policy, deployment policy, cleanup/retention**, and publish roles.
5. For **proxies**, verify upstream URL, proxy auth, cache policy, and connectivity status.
6. For **Docker**, confirm **routing mode** and image URLs from Connectors / Path-based details; check certificates/DNS/ports and Docker Bearer Token Realm.
7. Gather a read-only inventory via REST API if needed:

   ```http
   GET /service/rest/v1/repositories
   GET /service/rest/v1/repositories/{repositoryName}
   ```

8. Record read/write URLs and validate in a **test environment** before updating production CI/CD configs.

`GET /service/rest/v1/repositories` may return only repositories the calling account has **`browse`** access to. Seeing fewer repositories than the admin UI does not mean the others do not exist. Consult [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html) for your exact version.

## 10. Pre-release smoke test

```mermaid
sequenceDiagram
  participant CI as CI build
  participant G as Group (read)
  participant H as Hosted (write)
  participant CD as CD deploy
  CI->>G: Maven resolve / npm ci / Docker pull
  G-->>CI: Dependencies
  CI->>CI: Build & test
  CI->>H: Maven deploy / npm publish / Docker push
  H-->>CI: Version / image digest
  CD->>G: Retrieve version / digest
  G-->>CD: Newly published artifact
```

Verify both directions independently:

| Protocol | Read test | Write test (test repositories only) | Pass criteria |
|---|---|---|---|
| Maven | `mvn dependency:tree` via Maven group | `mvn deploy` new version to target hosted | Build resolves deployed version back |
| npm | `npm view` or `npm ci` via npm group | `npm publish --registry=<hosted>` | Package/version readable via group |
| Docker | `docker pull <group-image>` | `docker push <hosted-image>` | Same tag/digest pulls through group |
| NuGet | `dotnet restore --source <group>/index.json` | `dotnet nuget push` to hosted | New package restores cleanly |

**GET** requests to proxies can populate caches on cache misses; do not assume every smoke test is non-mutating. Only execute writes with authorized test versions/namespaces, never arbitrary test pushes against production.

For critical Docker releases, CD should reference images by **digest** (`@sha256:...`) to pin content; tags can be reassigned depending on policy. For Maven/npm, publish immutable versions without altering already-published content.

## 11. Endpoint selection troubleshooting table

| Symptom | Possible cause | Check first |
|---|---|---|
| Maven resolve succeeds, deploy fails | `distributionManagement` points to group/proxy; missing server ID; hosted policy | Publish URL, server ID, `versionPolicy`, `writePolicy` |
| Maven release re-publish rejected | Component/version exists; hosted forbids redeploy | Existing artifact and new bumped version |
| npm install works, publish gets 403/405 | Publishing to CE group; missing `add` on hosted; wrong auth scope | `publishConfig.registry`, writable group/edition, role |
| npm accidentally publishes to public npm | Publish registry not overridden; inherited config | `npm config get registry`, `publishConfig`, CI `.npmrc` |
| `npm ci` still downloads from external host | `package-lock.json` contains legacy URLs | Resolved URLs and proxy/network logs |
| `docker login` fails | Path appended to login; realm disabled; wrong TLS/host/port | Host[:port], Docker Bearer Token Realm, HTTPS |
| Docker pull 404 with path-based routing | `/repository/docker-group` included in image reference | Image prefix `host/docker-group/...` and path routing |
| Docker push 403/denied | Pushing to proxy/non-writable group; missing role | Hosted endpoint, writable group, write privilege |
| Docker push succeeds, CD pull gets 404 | Group missing hosted member; wrong tag/path | Member list, image name/tag/digest, read permissions |
| NuGet v3 restore fails via group | Missing `/index.json` or v2/v3 mismatch | NuGet service index, client configuration |
| HTTP 401 | Credentials/realm or auth scope | Read logs and test exact identity |
| HTTP 403 | Missing privilege, selector, or policy | Repo type, user roles, actual endpoint |
| HTTP 404 | Wrong path/version/tag; missing artifact; missing group member | URL, group membership, remote/cache |
| HTTP 400/405/409 on publish | Incompatible method/policy/duplicate | Repo type, version policy, response body |
| UI healthy, client still fails | Reverse proxy misrouting, permissions, or backend error | Client request + server logs, networking, storage |

Never infer root cause solely from HTTP status code. For instance, a duplicate NuGet push can return **400**, while Maven redeploy conflicts vary by plugin/version. Always inspect response bodies, Nexus logs, and raw client requests.

## 12. Enterprise CI/CD design scenario

Suppose an organization runs 12 Java services, 6 Node.js apps, and 10 Docker microservices on self-hosted Nexus ≥3.83 over HTTPS with Docker path-based routing.

**Endpoint selection:**

| Pipeline | Read | Write |
|---|---|---|
| Java build | `/repository/maven-public/` | Releases `/repository/maven-releases/`; snapshots `/repository/maven-snapshots/` |
| Node.js build | `/repository/npm-group/` | `/repository/npm-hosted/`, or writable group if Pro+ configured |
| Docker build | `nexus.example.internal/docker-group/team/api:1.2.3` | `nexus.example.internal/docker-hosted/team/api:1.2.3` |
| Docker CD | `nexus.example.internal/docker-group/team/api@sha256:<digest>` | No publish, pull only |

Teams must define retention windows for snapshots and images, immutable release rules, blob/DB backup frequency, and recovery procedures. Update production pipelines only after group readback succeeds and permissions are verified.

**Endpoint handover template:**

```text
Environment / Nexus base URL: ______________________________
Nexus version / edition / Cloud vs self-hosted: _____________
Protocol + client version: __________________________________
Read repository name/type: __________________________________
Read URL or image prefix: __________________________________
Write repository name/type: _________________________________
Write URL or image prefix: _________________________________
Group members + order: _____________________________________
Writable group? (npm/Docker, entitlement, target): ____________
Docker routing, domain, port, realm: __________________________
Read role / publish role / secret source: _____________________
Version, immutable policy, cleanup, rollback: _________________
Read smoke test and result: __________________________________
Test publish on sandbox repository: _________________________
CI/CD config owner and verification date: ___________________
```

## 13. Practice questions

1. Maven `maven-public` aggregates hosted releases, snapshots, and Central proxy. Why use the group for dependencies but not for `mvn deploy`?
2. What does `mirrorOf=*` do, and how can it affect specialized repositories?
3. How do `distributionManagement` and `settings.xml` differ in read vs. write roles?
4. An npm group serves `npm ci`. On Community Edition, how do you publish `@acme/widget` to the right hosted repository?
5. When can npm or Docker publish through a group, and what must be verified?
6. Why does path-based Docker routing use `host/docker-group/team/api:tag` instead of `host/repository/docker-group/team/api:tag`?
7. `docker login` takes a registry host/port while `docker pull` includes an image path; explain why.
8. Which URL suffix does NuGet v3 require in its source? Which suffix does PyPI `pip` require?
9. A developer has read access on a group but not directly on hosted; how can two GET requests behave differently?
10. If npm `package-lock.json` contains tarball URLs outside Nexus, is changing `registry` in `.npmrc` enough?
11. A Docker image was pushed to hosted, yet group pull returns 404; list at least three possible causes.
12. Design an endpoint table for your own project showing roles, version policies, routing modes, and smoke test steps.

## 14. Reference documentation

1. [Sonatype Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted/proxy/group, member order, permissions via groups.
2. [Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Maven groups, `settings.xml` mirrors, `distributionManagement` hosted targets.
3. [Configuring npm](https://help.sonatype.com/en/configuring-npm.html), [Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html) — npm groups and hosted, writable groups on licensed editions.
4. [npm Security](https://help.sonatype.com/en/npm-security.html) — authentication and npm Bearer Token Realm.
5. [Docker Registry](https://help.sonatype.com/en/docker-registry.html) — path-based routing from 3.83, subdomains, reverse proxies, and port connectors.
6. [Pushing Images](https://help.sonatype.com/en/pushing-images.html), [Pushing Images to a Group Repository](https://help.sonatype.com/en/pushing-images-to-a-group-repository.html) — Docker hosted and writable groups.
7. [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html) — `docker login` and Docker Bearer Token Realm.
8. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — Writable Repository applies only to npm/Docker groups.
9. [Configure NuGet With Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html), [NuGet CLI Usage](https://help.sonatype.com/en/nuget-cli-usage.html) — v3 `index.json`, restore, and push.
10. [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html) — repository inventory via API.
11. [Apache Maven Settings Reference](https://maven.apache.org/settings.html), [Maven POM Reference](https://maven.apache.org/pom.html) — mirrors, server IDs, distribution management.
12. [Docker CLI image tag](https://docs.docker.com/reference/cli/docker/image/tag/), [Docker CLI image push](https://docs.docker.com/reference/cli/docker/image/push/) — image references and push operations.

> **Completion criteria:** every pipeline has **a read endpoint, a publish endpoint, repository types, roles, routing mode, version policy, and test evidence**. Artifacts published to hosted (or a valid writable group) must be confirmed readable back through the intended group before deployment use.
