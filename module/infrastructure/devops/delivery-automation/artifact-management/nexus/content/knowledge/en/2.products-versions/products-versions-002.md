# Distinguishing Nexus Repository 3 from Legacy Nexus Repository 2 Documentation

## 1. Why Must We Distinguish the Two Nexus Generations?

**Sonatype Nexus Repository** is an artifact management service in the build and release chain: it stores internal packages, caches external repositories, distributes controlled versions, and provides stable endpoints for Maven, npm, Docker, and other ecosystems. In day-to-day DevOps operations, practitioners often find guides titled "Nexus Repository Manager" that were written for **Nexus Repository 2 (NXRM2)**, while the running system is **Nexus Repository 3 (NXRM3)**.

These are two different architectural generations, not two similar UIs for the same software. Core concepts such as *hosted*, *proxy*, and *group* remain useful, but access paths, REST APIs, storage models, access permissions, and certain release workflows have changed. Copying a command or path verbatim from NXRM2 documentation can cause `404`, `401/403`, misconfigured CI/CD pipelines, or incomplete backup plans.

**End-of-life milestone:** Sonatype officially sunset Nexus Repository 2 on **June 30, 2025** and no longer releases features or fixes for this line. NXRM2 documentation should therefore be treated as a historical reference when analyzing legacy systems, not as a default guide for new deployments. [Source: Sonatype – Nexus Repository 2 Sunsetting Information](https://help.sonatype.com/en/sonatype-nexus-repository-2-sunsetting-information.html).

After this lesson, you will be able to:

1. Identify whether documentation describes NXRM2 or NXRM3 from its URLs, APIs, UI, and terminology.
2. Map repository configurations, storage, permissions, and CI/CD operations between the two generations.
3. Adapt Maven, npm, and Docker examples from legacy documentation to the correct NXRM3 endpoints.
4. Build a pre-migration checklist before migrating from NXRM2 to NXRM3.

## 2. Quick Comparison Table

| Aspect | Nexus Repository 2 (Legacy Docs) | Nexus Repository 3 (Modern System) | Practical Impact |
|---|---|---|---|
| Architecture | Legacy product line with its own data model and features | Redesigned architecture and component management model | Do not assume "bumping the version number" preserves every setting |
| Default application URL | Often runs with context path `/nexus` | Usually runs at root context path `/` | Verify the base URL provided by the actual deployment |
| Maven repository URL | `/nexus/content/repositories/<id>` | `/repository/<name>` | Update URLs in `settings.xml`, `pom.xml`, and CI jobs |
| Group URL | `/nexus/content/groups/<id>` | `/repository/<group-name>` | Update endpoints used to resolve dependencies |
| Admin REST API | Many examples use `/service/local/...` | Typical REST API under `/service/rest/v1/...`, with OpenAPI/Swagger | Rewrite API calls and response payload handling |
| Artifact data structure | Content is typically managed along a repository directory layout | Manages *components*, *assets*, metadata in a database, and binaries in a *blob store* | Never manipulate files directly inside the blob store |
| Admin UI | NXRM2-specific screens, menus, icons, and terms | Has *Classic UI* or *Nexus One UI* depending on release/config | Follow feature names; check the actual version and UI |
| Package ecosystems | Centered on Maven and NXRM2-era formats/plugins | Supports many ecosystems like Maven, npm, Docker, PyPI, NuGet, raw, etc., by version and edition | Select the right **format** before creating a repository |
| Path-based permissions | NXRM2 docs often mention *Repository Targets* | *Content Selectors* and corresponding privileges | Must redesign expressions and permission roles |
| Staging/promote | Uses NXRM2 *Staging Suite* model | Staging/tagging/API per edition capabilities; not a 1:1 equivalent workflow | Redesign approval/release steps |
| Proxy and routing | Uses NXRM2-specific routing rules | NXRM3 routing rules have different semantics and attachment points | Do not copy legacy rules verbatim |
| Automated cleanup | Legacy scheduled tasks and cleanup mechanisms | Cleanup policies, cleanup tasks, and blob deletion management | Verify actual disk space reclamation cycles |
| Plugins/integrations | APIs and extensions built for NXRM2 architecture | NXRM3 extensions/APIs and version-specific limits | NXRM2 plugins or scripts are not automatically compatible |

**Version note:** "Nexus Repository 3" spans many minor releases. A feature shown in NXRM3 documentation may not exist in your running 3.x build, or may have changed in newer releases. Always check the **exact version number, edition (Community/Pro), deployment type (self-hosted/cloud), and UI** before applying instructions.

## 3. Identifying NXRM2 Documentation in 30 Seconds

A document is likely written for NXRM2 if one or more of these signs appear:

- Default URLs start with `http://localhost:8081/nexus/` and include `/content/repositories/` or `/content/groups/`.
- Admin examples use `/service/local/repositories` or `/service/local/...` API paths.
- Instructions tell you to look for *Repository Targets*, legacy *Staging Suite*, *Virtual/Shadow Repositories*, or NXRM2-only plugins.
- Screenshots show the menu layout and dialogs characteristic of Nexus Repository Manager 2.
- Repository setup instructs copying artifacts directly into NXRM2's storage directories or depends on version-2-specific config files/paths.

Conversely, examples using `/repository/<repo>`, `/service/rest/v1`, `Blob Stores`, `Content Selectors`, `Components`, or `Assets` generally point to NXRM3. These are **identification clues**, not sufficient proof that the entire guide fits your specific 3.x release.

Verification workflow before following an article:

1. Check the title, version, and update date; spot any `Nexus 2`, `NXRM2`, or `Repository Manager 2.x` labels.
2. Inspect URLs and APIs in examples. If you see `/service/local/` or `/content/repositories/`, flag those commands for conversion.
3. Cross-check menu and feature names in the **actual UI** of your target server.
4. Check REST API/Swagger and release-specific NXRM3 docs before replacing admin commands.
5. Test in a non-production environment with a least-privilege account before updating production pipelines.

## 4. URLs: Same Artifact, Different Paths

Suppose you have a Maven repository named `maven-releases` and an aggregate group named `maven-public`. On the same host `nexus.example.com`, the two generations use different *typical default* paths:

| Purpose | NXRM2 Example | NXRM3 Example |
|---|---|---|
| Managed repository | `https://nexus.example.com/nexus/content/repositories/maven-releases/` | `https://nexus.example.com/repository/maven-releases/` |
| Group for resolving dependencies | `https://nexus.example.com/nexus/content/groups/maven-public/` | `https://nexus.example.com/repository/maven-public/` |
| Admin API | `https://nexus.example.com/nexus/service/local/...` | `https://nexus.example.com/service/rest/v1/...` |
| API documentation | Legacy NXRM2 API guides | Swagger/OpenAPI on the running NXRM3 version |

For Maven, an asset's path inside the repository follows the repository endpoint:

```text
# NXRM3 repository endpoint
https://nexus.example.com/repository/maven-releases/

# Example Maven asset under that endpoint
https://nexus.example.com/repository/maven-releases/com/acme/payment-api/1.4.2/payment-api-1.4.2.jar
```

**Do not apply Maven URL rules to Docker.** The Docker client calls the Registry API from `/v2/` at the root of the registry hostname/port; Docker configuration is covered separately in Section 7.

### Can You Keep NXRM2-Style URLs?

In certain migration configurations, NXRM3 includes a **`NXRM2 style URLs`** capability to respond to legacy repository/group URLs. Sonatype also requires considering the compatible **context path**, such as setting `nexus-context-path=/nexus` if preserving the legacy structure.

This is a conditional forwarding mechanism, **not** a guarantee that every NXRM2 URL will work on NXRM3. Specifically:

- It does not translate `/service/local/...` REST APIs to NXRM3 APIs.
- It does not cover every legacy repository browsing URL.
- You must verify the capability, context path, and reverse proxy in your actual environment.
- Long term, update client configurations to call NXRM3 endpoints directly.

References: [Sonatype – Upgrade Wizard: Legacy URL Paths](https://help.sonatype.com/en/nexus-repository-3-upgrade-wizard.html) and [Sonatype Support – Enable Nexus 2 URL Paths in Nexus 3](https://support.sonatype.com/hc/en-us/articles/39325029843219-Repository-How-to-enable-Nexus-2-URL-paths-in-Nexus-3).

## 5. Concepts That Stayed the Same and Concepts That Changed

### 5.1. Hosted, Proxy, and Group Remain the Three Pillars

| Repository Type | Role | Usage Examples |
|---|---|---|
| **Hosted** | Receives and stores packages published by the organization | `maven-releases`, `npm-hosted`, `docker-hosted` |
| **Proxy** | Fetches, caches, and distributes packages from upstream | `maven-central` pointing to Maven Central, `npm-proxy` pointing to npm registry |
| **Group** | Provides a single aggregated read endpoint over compatible members | `maven-public` containing hosted and proxy; `npm-group` containing hosted and proxy |

```mermaid
flowchart LR
    CI[Build / CI] -->|publish| H[Hosted repository]
    DEV[Developer / CI] -->|download| G[Group repository]
    G --> H
    G --> P[Proxy repository]
    P --> U[Upstream registry]
```

Key point when adapting legacy guides: the names *hosted/proxy/group* may look identical, but **repositories must be created per format**. A Maven group cannot replace an npm group; Docker needs a protocol-compliant registry endpoint. Groups primarily serve content retrieval; publishing normally targets a format-specific hosted repository. Do not use a group as a default publish target.

### 5.2. Components Differ from Assets; Blob Stores Differ from Databases

NXRM3 distinguishes:

- **Component:** a logical package identified by ecosystem coordinates; for example, Maven `com.acme:payment-api:1.4.2`.
- **Asset:** a file or object belonging to a component, such as `payment-api-1.4.2.jar`, `payment-api-1.4.2.pom`, and related files. One component can have multiple assets.
- **Blob store:** where binary asset data is stored; this may be file-based or another storage type supported by the version/edition.
- **Database:** stores configuration, metadata, and content management mappings (modern NXRM3 uses H2 or PostgreSQL depending on deployment model).

For example, a Maven release includes a JAR, POM, and sources JAR. The **asset** count can exceed the **component** count. With Docker, the relationship among manifests, tags, and layers makes physical file counts even less representative of logical image versions.

This directly impacts operations:

1. Never manually copy, rename, or delete files inside `<data-dir>/blobs` to "fix" a package; the application requires metadata to stay consistent with blobs.
2. When backing up and restoring, ensure **the database and blob stores match the exact same state**; backing up the database alone is insufficient to recover artifacts.
3. If disk usage does not drop immediately after cleanup, check soft-delete progress and blob store compaction rather than deleting files manually.
4. When investigating `404` errors or missing components, inspect permissions, repository endpoints, metadata, and storage state together.

Sources: [Sonatype – Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html), [How Components Are Defined](https://help.sonatype.com/en/nexus-repository-component-definitions.html), and [Changes During Upgrade](https://help.sonatype.com/en/changes-during-the-upgrade-process.html).

### 5.3. Legacy Documentation Cannot Be Converted Button-for-Button

Useful concept mappings when consulting older guides:

| NXRM2 Keyword | How to Handle in NXRM3 |
|---|---|
| `Repository Targets` | Check `Content Selectors` and repository/content selector privileges; translate and test expressions |
| `Repository ID` and separate display name | Check the NXRM3 repository **name**, as it forms part of the access URL |
| `Staging Suite`, `Staging Repository` | Redesign staging/promote workflows around actual NXRM3 capabilities, tagging/API, or CI/CD pipelines |
| `Virtual/Shadow Repository` | Check the Feature Equivalency Matrix; do not assume an equivalent repository type exists |
| `Automatic Routing` or group-based routing | Review NXRM3 routing rules and proxy repository configuration |
| Scripts calling `/service/local` | Use the current REST API; update authentication, parameters, and JSON response handling |
| Plugins installed on NXRM2 | Check supported replacement plugins on the corresponding NXRM3 release |

For example, a permission to "read only packages under a team's path" should be built with a content selector tailored to the format/path, then bound to a privilege and role. Do not copy regex patterns from NXRM2 Repository Targets verbatim and treat them as Content Selector Expression Language (CSEL) syntax.

## 6. REST API and Permissions: Two Places Where Automation Breaks Easily

### 6.1. REST API

NXRM2 documentation might show:

```http
GET /nexus/service/local/repositories
```

For NXRM3, the practical starting point is the instance's OpenAPI/Swagger specification. A common endpoint to list repositories is:

```http
GET /service/rest/v1/repositories
```

Or check with `curl` if the caller has appropriate permissions:

```bash
# NEXUS_BASE is the root URL of the NXRM3 instance, without /repository/...
# NEXUS_USER and NEXUS_PASSWORD are supplied via CI environment secrets.
curl -fsS \
  -u "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_BASE/service/rest/v1/repositories"
```

In real environments, you should:

- Read the schemas, parameters, HTTP methods, and status codes supported by the API on the **running instance**; some endpoints depend on version/edition.
- Do not blindly search-and-replace `/service/local/` with `/service/rest/v1/`: paths, JSON/XML formats, and pagination mechanisms can differ.
- Store credentials in your CI secret manager; never commit passwords or tokens into source repositories or config examples.
- Grant narrow permissions to service accounts: build accounts only need to read groups or upload to specific hosted repositories depending on their role.

NXRM3 Swagger documentation is accessible at `<nexus-base>/service/rest/swagger.json`; the API UI is available in the admin section (location varies between Classic UI and Nexus One UI). [Sources: Sonatype – Automation](https://help.sonatype.com/en/automation.html), [API Reference](https://help.sonatype.com/en/api-reference.html).

### 6.2. Repository Permissions

A practical authorization model:

| Principal | Typical Permissions | Controls Needed |
|---|---|---|
| Developer downloading dependencies | Read/browse required repositories or groups | Do not grant publish permissions unless needed |
| Release CI build | Read dependencies; add/upload artifacts to designated hosted repo | Restrict by repository, format, and action |
| Admin personnel | Create repos, configure blob stores, tasks, privileges | Separate admin accounts from pipeline credentials |
| Docker client | Read/push permissions on Docker repository; appropriate auth realm | Enable Docker Bearer Token Realm when required |

In NXRM3, repository privileges can be scoped by format, repository name, and action (read/browse/add/edit/delete). For path-scoped permissions, **content selectors** narrow access, but you must verify how routes, package metadata, and actual assets are accessed. An overly narrow selector might allow reading a JAR while blocking its POM or metadata, causing confusing build failures.

## 7. Translating Common Client Examples to Nexus Repository 3

Repository names and hostnames below are examples only. Before running them, confirm that the repositories exist, group members are accurate, and TLS/credentials are configured.

### 7.1. Maven: Read Through Group, Publish to Hosted

In `~/.m2/settings.xml` on a test environment or build agent, configure a mirror to resolve dependencies via an NXRM3 group:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>company-nexus</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

In `pom.xml`, configure publish targets to **hosted** repositories separated by release/snapshot policy:

```xml
<distributionManagement>
  <repository>
    <id>maven-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>maven-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

IDs under `<servers>` in `settings.xml` must match the deployment target IDs, and credentials must come from an appropriate secret mechanism. This example illustrates URL/mapping; `mirrorOf=*` requires the group to contain all dependency and plugin repositories the build needs. An old script deploying to `/nexus/content/repositories/releases/` must be updated to the NXRM3 hosted repository name, not merely stripped of `/nexus`.

### 7.2. npm: Download Registry Can Differ from Publish Registry

```bash
# Download dependencies from the organization's npm group.
npm config set registry https://nexus.example.com/repository/npm-group/

# When publishing an internal package, target the appropriate npm hosted repo.
npm publish --registry=https://nexus.example.com/repository/npm-hosted/
```

For packages with `publishConfig.registry` in `package.json`, that value must also match the NXRM3 hosted endpoint. npm authentication may require a token or `.npmrc` configuration depending on the npm/Nexus version; never place tokens in source code. Check scope, metadata, repository name, and write permissions if you encounter `E401` or `E403`.

### 7.3. Docker: Registry Is a Hostname/Port, Not a Maven Path

Suppose `registry.example.com` is mapped by a reverse proxy or Docker connector to a **docker-hosted** repository in NXRM3:

```bash
docker login registry.example.com
docker tag payment-api:1.4.2 registry.example.com/team/payment-api:1.4.2
docker push registry.example.com/team/payment-api:1.4.2
```

When using a **port connector**, the registry might be `nexus.example.com:18080` instead of `registry.example.com`. Do not run `docker login nexus.example.com/repository/docker-hosted`; the Docker client always needs an appropriate `/v2/` Registry API endpoint. With Docker/Podman, the **Docker Bearer Token Realm** and repository permissions must be configured properly. TLS certificates, proxy headers, public hostnames, port mappings, and HTTPS are also part of the configuration.

Official documentation: [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html), [Docker Registry](https://help.sonatype.com/en/docker-registry.html).

### 7.4. CI/CD: Update Endpoints, but Verify Behavior Too

A pipeline typically has two independent paths:

```mermaid
flowchart TD
    S[Source code] --> B[Build / test]
    G[Maven / npm / Docker group or proxy] -->|dependencies, base images| B
    B --> P[Publish]
    P --> H[Hosted repository]
    H --> D[Deployment / release]
```

When updating from NXRM2 guides, verify all four aspects of each operation: **protocol/format**, **endpoint**, **permissions**, and **expected behavior**. For instance, a Maven build pipeline successfully downloading JARs does not prove it can publish; read and add permissions are distinct. For Docker, getting Docker hosted working does not guarantee that a registry group/proxy and reverse proxy are configured properly.

## 8. Artifact Retention, Backup, and Troubleshooting

### 8.1. Cleanup: Deleting Metadata May Not Immediately Free Disk Space

In NXRM3, the retention workflow typically consists of:

1. Defining retention policies by format, release/snapshot status, artifact age, or last usage; supported criteria depend on version/edition.
2. Attaching cleanup policies to repositories and previewing impact if the feature supports it.
3. Running/scheduling cleanup tasks to mark eligible content for deletion.
4. Running a **compact blob store** task when appropriate to reclaim physical storage after soft deletion.
5. Verifying storage metrics and download availability of artifacts that must be kept, especially for Docker layers/manifests.

Never use OS commands to delete blobs to "reclaim space." For critical recoverable artifacts, test policies and restore procedures in a non-production environment. [Source: Sonatype – Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html).

### 8.2. Backup: Must Include All Matching Data

A backup for restoring NXRM3 must cover at least the **database, blob stores, and essential configuration** of the instance, plus external host items such as certificates, secrets, or reverse proxy configs if outside the snapshot. Check the backup method for your specific release and database type; an old NXRM2 guide saying "copy the repository directory" is inadequate for NXRM3.

In modern NXRM3, **H2** and **PostgreSQL** are the database options documented officially; **OrientDB** is a legacy option that is no longer supported from **NXRM3 3.71.0** onward. Old articles describing how to back up or modify OrientDB must be checked against your current release before following them. [Source: Sonatype – Upgrade to 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html).

### 8.3. Symptom Table When Following Legacy Docs

| Symptom | Hypothesis to Check First | Appropriate Check/Action |
|---|---|---|
| Maven GET returns `404` | Using `/nexus/content/...` on NXRM3; wrong repository name | Read URL from NXRM3 repository config; test download via `/repository/<name>/` |
| Legacy API returns `404` | Script still calls `/service/local/` | Check Swagger API; update HTTP method, endpoint, and schema |
| Artifact download returns `401/403` | Credentials, role/privilege, anonymous access, or content selector | Test with a least-privilege service account; inspect logs and HTTP status |
| Maven reports POM not found | Group missing member, wrong member order, or metadata/permission mismatch | Check GAV, group, hosted/proxy, and access to both POM and JAR |
| `npm publish` rejected | Targeting group/proxy or missing add/edit permissions | Publish to npm-hosted; check login/token, scope, and deployment policy |
| `docker login` fails | Registry pointing to `/repository/...` path, missing realm, TLS, or bad reverse proxy | Verify connector hostname/port, `/v2/`, and Docker Bearer Token Realm |
| Disk stays full after cleanup | Artifacts were only soft-deleted; compaction not run | Check cleanup tasks and compaction for the version/blob store type |
| Backup script cannot find OrientDB | Following early 3.x instructions for version 3.71+ | Identify H2/PostgreSQL and perform backup/restore matching the database type |

## 9. Migrating NXRM2 to NXRM3: Controlled Change

Moving from NXRM2 to NXRM3 is **not** an in-place binary upgrade reusing existing metadata. Because of the different storage/architecture models, you need a tested migration process and tool selection tailored to your edition and source/target versions.

### 9.1. Example Inventory of an NXRM2 System

| Existing Item | Example Findings | Decision Needed for NXRM3 |
|---|---|---|
| Repositories | `releases`, `snapshots`, `central`, `public` | Choose format, hosted/proxy/group, repo names, and member order |
| Consumer URLs | `/nexus/content/groups/public/` | Update consumers or plan temporary compatibility |
| Accounts | CI user with broad deploy permissions | Create least-privilege service accounts/roles per publish target |
| Storage | Large dataset, unclear retention | Estimate migration size, blob stores, and cleanup policies |
| Plugins and staging | Custom scripts/plugins or NXRM2 Staging Suite | Verify feature parity and redesign steps without direct equivalents |
| Integrations | Jenkins, Maven, npm, Docker, webhooks | Test endpoints, authentication, and end-to-end build/release flows |
| Operations | Backups, proxy, LDAP, logs, scheduled tasks | Review items that do not migrate automatically or are configured differently |

### 9.2. Data Migration Methods Not to Confuse

- **Upgrade Wizard:** varies by edition and release; migrates configuration/content from NXRM2 to a fresh target NXRM3 instance under specific prerequisites. It is not available in every NXRM3 version.
- **Repository Import Task:** imports content from directories readable by the NXRM3 server; certain configs, metadata, or repository types require separate handling. Do not treat content import as a full system migration.
- **Proxying the legacy repository:** configures NXRM3 to proxy content requested from NXRM2 during transition; relies on NXRM2 staying online and does not guarantee all data is pulled.
- **Republishing from CI/CD:** suitable for small, reproducible artifact sets; must manage version immutability, checksums, and release history.

**Critical version constraint (per Sonatype guidance at the time of writing):** to migrate **NXRM2 Pro** via the Upgrade Wizard, Sonatype documentation specifies NXRM3 **3.93.2** as the initial target before upgrading further. Do not use **3.94.0 or higher** as the wizard target; starting in **3.96.0**, the Upgrade Wizard was removed from the product. Conditions for Community Edition differ from Pro. Therefore, do not take a "migrate with the wizard" article from several years ago and look for that button in the latest NXRM3. Always re-read official migration docs, compatibility matrices, and release notes before executing.

Sources: [Upgrade from Nexus Repository 2](https://help.sonatype.com/en/upgrade-from-nexus-repository-2.html), [Upgrade Wizard](https://help.sonatype.com/en/nexus-repository-3-upgrade-wizard.html), [Feature Equivalency Matrix](https://help.sonatype.com/en/feature-equivalency-matrix.html).

### 9.3. Recommended Rollout Sequence

1. **Inventory:** catalog repositories, formats, sizes, critical components/assets, users/roles, realms, API scripts, plugins, and all consumers.
2. **Feature comparison:** consult the equivalency matrix; flag items needing redesign (staging, repository targets, routing, custom plugins).
3. **Select a supported target:** determine edition, release/upgrade path, database, resource requirements, and a data transfer method matching current documentation.
4. **Test backup recovery:** verify source data is recoverable and backups contain complete metadata, binaries, and configuration.
5. **Migrate on staging:** run the process using a copy; log duration, errors, storage size, and manually configured items.
6. **Functional verification:** compare listings and checksums of sample artifacts; test Maven resolve/deploy, npm install/publish, Docker pull/push, read/write permissions, and retention.
7. **Cut over traffic:** update DNS, reverse proxies, credentials, URLs, and CI configs; define a cutover window and limit concurrent writes if required by the migration method.
8. **Monitor and finalize:** watch logs, HTTP 4xx/5xx, storage/database, and download/push throughput; maintain a rollback plan based on consistent data.

Do not assume every repository, permission, plugin, or scheduled task will migrate automatically. Per Sonatype documentation, certain NXRM2 configurations such as virtual repositories, routing rules, staging configurations, and third-party plugins have no direct automated conversion. Document everything requiring manual reconfiguration before cutover. [Source: Changes During the Upgrade Process](https://help.sonatype.com/en/changes-during-the-upgrade-process.html).

## 10. Practical Scenario: Fixing Legacy Instructions for a Release Pipeline

**Context:** A team upgraded their server to NXRM3. Legacy Jenkins documentation states:

```text
MAVEN_REPO=https://nexus.example.com/nexus/content/repositories/releases/
MAVEN_GROUP=https://nexus.example.com/nexus/content/groups/public/
NEXUS_API=https://nexus.example.com/nexus/service/local/
```

Meanwhile, an administrator plans to restore artifacts by copying the old repository directory directly into NXRM3's data directory.

**How to handle it:**

1. Confirm the target server is NXRM3 and check actual repo names and formats in the admin UI. Suppose the new setup has `maven-releases` (hosted) and `maven-public` (group).
2. Update the **download** configuration to `https://nexus.example.com/repository/maven-public/` and the **deploy** configuration to `https://nexus.example.com/repository/maven-releases/`.
3. Audit which scripts call `NEXUS_API`: every `/service/local/...` endpoint must be checked against current OpenAPI/Swagger and rewritten per function.
4. Create/verify Jenkins roles: read on the group and publish on hosted; test on a sandbox artifact with a dedicated test version.
5. Select a Sonatype-supported migration or import process while preserving database/blob consistency. Never copy NXRM2 files into an NXRM3 blob store manually.
6. Run a test build: resolve dependencies, perform a test publish, read back checksums, and inspect metadata and logs. Cut over production jobs only after these criteria pass.

**Expected outcome:** read paths, write paths, and administrative operations all point to the appropriate NXRM3 capabilities. The pipeline no longer depends on legacy APIs, and stored data is migrated through a controlled mechanism.

## 11. Key Takeaways

- **NXRM2 and NXRM3 are two different architectures.** Identify the release/edition before following any documentation.
- **Easiest identifiers:** NXRM2 commonly uses `/nexus/content/...` and `/service/local/...`; NXRM3 typically uses `/repository/...` and `/service/rest/v1/...`.
- **Hosted/proxy/group remain core concepts**, but repositories must match the format and client. Maven/npm use repository endpoints; Docker uses a registry hostname/port and `/v2/`.
- **Permissions and storage changed:** Content Selectors, privileges, components/assets, databases, and blob stores govern operations.
- **Do not blindly translate scripts or copy legacy files.** Verify APIs, feature matrices, migration paths, backup/restore, and CI/CD tests before going to production.

### Official References

1. [Sonatype – Nexus Repository 2 Sunsetting Information](https://help.sonatype.com/en/sonatype-nexus-repository-2-sunsetting-information.html).
2. [Sonatype – Feature Equivalency Matrix](https://help.sonatype.com/en/feature-equivalency-matrix.html).
3. [Sonatype – Changes During the Upgrade Process](https://help.sonatype.com/en/changes-during-the-upgrade-process.html).
4. [Sonatype – Upgrade from Nexus Repository 2](https://help.sonatype.com/en/upgrade-from-nexus-repository-2.html).
5. [Sonatype – Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html).
6. [Sonatype – Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html).
7. [Sonatype – Docker Authentication](https://help.sonatype.com/en/docker-authentication.html).
8. [Sonatype – Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html).
