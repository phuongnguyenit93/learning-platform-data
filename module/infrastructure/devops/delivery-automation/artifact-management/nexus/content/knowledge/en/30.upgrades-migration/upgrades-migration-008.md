# Planning Endpoint Transitions Without Disrupting Build Tools

## 1. Context and Objectives

An organization uses Sonatype Nexus Repository to serve Maven, npm, Docker, NuGet, PyPI, and internal artifacts. Over time, many pipelines and developer workstations have saved direct repository URLs—such as legacy hostnames, custom ports, or per-repository paths. When migrating Nexus to a new instance or changing DNS, reverse proxies, domains, or repository layouts, clients can simultaneously fail dependency resolution or artifact publishing.

The problem is not merely swapping one URL. Operations must transition the entire path from consumers/producers to the new repositories while preserving:
- Dependency resolution while both systems coexist.
- Publishing to the exact intended hosted repository.
- Authentication, TLS, and access controls.
- Docker registry host/port or subdomain routing.
- Maven/npm/NuGet/PyPI/Raw endpoints used by build tools.
- Client caches and metadata.
- Ability to revert to the old endpoint if cutover fails.

This lesson guides phased endpoint migration planning: inventorying clients, designing target URLs, preparing compatibility, running in parallel, shifting traffic, monitoring, and rolling back. The objective is keeping public endpoints stable while swapping the backend or repository implementation underneath.

This lesson belongs to the **Upgrades and Migration** chapter in the module on operating Sonatype Nexus Repository for managing, distributing, and controlling artifacts in build/release pipelines. The direct focus is **planning endpoint transitions without disrupting build tools**.

After this lesson, you will be able to:
1. Distinguish repository name/path, public endpoint, reverse proxy, and backend URL.
2. Inventory endpoints across Maven, Gradle, npm, Docker, NuGet, pip, CI, and deployment manifests.
3. Choose stable hostnames/paths to minimize client file edits when backends change.
4. Use group repositories as unified read endpoints.
5. Design coexistence between the old and new Nexus instances.
6. Evaluate Nexus 2 to Nexus 3 migration options, including proxy-on-demand.
7. Verify DNS, TLS, authentication, networking, paths, and repository formats prior to cutover.
8. Transition consumer/producer groups via canary and wave rollouts.
9. Verify downloads, publishing, metadata, checksums, and Docker registry behavior.
10. Prepare conditional rollback and avoid split-brain writes across two systems.
11. Use the Configuration API/Migrator with appropriate versions and privileges.
12. Decommission old endpoints only after proving no consumers remain.

> This is a migration procedure for self-managed deployments. Domain names, repositories, ports, DNS TTLs, and cutover timelines are examples. Actual configurations depend on Nexus version/edition, database, reverse proxy, client versions, and network architecture. Never assume all clients follow HTTP redirects; test every package manager and Docker client.

## 2. Identifying Which Endpoints Are Actively Used

### 2.1. Distinguishing URL Layers

A client typically accesses a public URL like:

~~~text
https://repo.example.internal/repository/maven-public/
~~~

The path may traverse:

~~~text
Maven / npm / Docker / CI
          |
          v
repo.example.internal
          |
          v
DNS / Load Balancer / Reverse Proxy
          |
          v
Nexus backend
          |
          v
repository name and format
~~~

Layers to inventory:

| Layer | Example | Owner |
| --- | --- | --- |
| Client config | Maven mirror URL, npm registry | Dev/build team |
| Public hostname | `repo.example.internal` | Platform/Network |
| TLS certificate | SAN for hostname | Security/PKI |
| Reverse proxy path | `/repository/` | Platform |
| Nexus base URL | `host:port/context path` | Nexus operator |
| Repository endpoint | `maven-public`, `npm-all`, `docker-proxy` | Nexus operator |
| Backend instance | old Nexus / new Nexus | Platform |

If clients point directly to `backend hostname:port`, changing servers forces edits across many files. A stable hostname fronted by a reverse proxy or load balancer lets you swap backends without changing consumer URLs.

### 2.2. Repository Name Is Part of the Endpoint

Nexus embeds the repository name in public URLs. For example:

~~~text
/repository/maven-public
/repository/npm-all
/repository/docker-proxy
~~~

Renaming a repository alters its path. If clients reference repository URLs directly, a rename is a breaking API change for clients.

Sonatype documentation describes Name as the identifier used in URLs, where URL is the address accessible by Maven and other tools. During migration, decide explicitly to:
- Preserve exact repository names and paths.
- Create new group endpoints and migrate clients to them.
- Maintain legacy aliases/routes at the reverse proxy during transition.
- Never point the same path at different content without notifying clients.

Source: [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

### 2.3. Inventorying Repositories and Endpoints

Compile a table from:
- Nexus repository catalog.
- Maven `settings.xml` and `pom.xml`.
- Gradle init scripts/`build.gradle(.kts)`/`gradle.properties`.
- npm `.npmrc`/project configs.
- `NuGet.Config`.
- `pip.conf`/requirements/index configs.
- Docker daemon/credential helpers/compose/Helm values.
- CI variables and reusable workflows.
- Deployment manifests, Dockerfiles, and automation scripts.
- Developer bootstrap scripts, IDE settings, and local cache configs.

Record endpoints in source repos as well as those injected from CI secret/variable groups. Never read or export raw secret values into the inventory.

Sample inventory:

| Team/System | Format | Current URL | Intended URL | Auth | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| `billing-api` CI | Maven | old URL | stable Maven group | Service token | Billing | Not tested |
| `web-ui` CI | npm | old URL | stable npm group | Service token | Web | Not tested |
| platform deploy | Docker | old registry | stable registry host | Robot identity | Platform | Not tested |

### 2.4. Finding Hard-Coded and Dynamically Generated Endpoints

Some clients read URLs from environment variables; others hard-code them in files. Search for:
- Legacy hostnames and IP addresses.
- Legacy ports.
- Context paths.
- Repository names.
- Docker registry hosts.
- Any lingering plain HTTP URLs.
- URLs inside shell scripts, pipeline templates, and build plugins.

Do not rely on a single source-code search; endpoints may reside in CI settings, secret stores, agent images, caches, or local machines outside Git.

## 3. Choosing Target Endpoint Architecture

### 3.1. Maintaining a Stable Hostname

Example:

~~~text
Before:
  repo.example.internal -> nexus-old.internal:8081

After:
  repo.example.internal -> load balancer -> nexus-new.internal
~~~

Clients continue accessing the same HTTPS hostname/path. DNS or the reverse proxy steers traffic to the backend. This reduces blast radius because routing changes occur at one centralized layer, provided paths and repository behaviors match.

Prerequisites:
- Public hostname remains unchanged.
- Valid certificate covering the hostname.
- Reverse proxy preserves `Host` and forwarded headers accurately.
- Context paths match.
- Upload sizes, request timeouts, and streaming accommodate large artifacts.
- Docker routing is supported if used.
- Nexus base URL/URL generation aligns with the public endpoint.

Reference: [Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html).

### 3.2. Group Repositories as Stable Consumer Endpoints

Sonatype recommends build servers use group repositories as component registries. A group provides a single URL to consumers; operators can add or remove members without modifying client configs.

Example:

~~~text
maven-public
  - maven-releases
  - maven-snapshots
  - maven-central
~~~

Consumers use:

~~~text
https://repo.example.internal/repository/maven-public/
~~~

When adding hosted/proxy members to the group, consumers retain the same URL. However:
- Group member ordering matters.
- Nexus searches members in listed order.
- Hosted repos should generally precede proxies as appropriate to avoid unnecessary remote requests.
- Group privileges apply only to requests through the group URL; direct member URLs require their own privileges.
- Groups are not supported for all formats; check format support.
- Do not add unapproved candidate repositories to production groups.

Sources: [Repository Types](https://help.sonatype.com/en/repository-types.html), [Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html).

### 3.3. Separating Read and Publish Endpoints

Consumers and producers have different requirements:
- Read endpoints are typically groups.
- Publish endpoints are typically specific hosted repositories.
- Docker pulls and pushes may use separate routing.
- Releases and snapshots should separate policies/versions.

Example:

~~~text
Read:
  /repository/maven-public/

Publish release:
  /repository/maven-releases/

Publish snapshot:
  /repository/maven-snapshots/
~~~

Do not configure publishing against a group merely because consumers read from the group URL. Verify writable repository settings if using Docker/npm groups with upload routing; never assume every group supports publishing.

### 3.4. Reverse Proxy and Base Path

A reverse proxy can:
- Terminate TLS.
- Expose Nexus on HTTPS 443.
- Preserve the public hostname.
- Route to an internal Nexus backend port.
- Enforce allowlists, rate limits, and access logs.
- Support HA/load balancing per architecture.

If Nexus is exposed under a different base path, configure base URL/context path to match. Incorrect path rewrites can generate redirects, absolute links, or download URLs pointing to internal hostnames/paths.

Prevent the reverse proxy from stripping repository or REST API path segments. Test all of:
- UI.
- `/repository/...`
- `/service/rest/...`
- Blob download URLs.
- Docker registry v2 endpoints.
- Large PUT/POST uploads.

### 3.5. DNS Cutover vs. Proxy Cutover

| Approach | Advantages | Risks |
| --- | --- | --- |
| DNS alias target switch | Simple, fewer hops | Inconsistent DNS caching/TTL and resolver propagation |
| Load balancer backend switch | Centralized control, fast rollback | Requires health checks and connection draining |
| Reverse proxy path routing | Can route old/new endpoints concurrently | Complex rules; requires tight Host/path control |
| Client config migration | Explicit per group and observable | High effort editing many consumers |
| HTTP redirects | May work for some GET URLs | Unreliable for PUT/publish, Docker, and many clients |

Prefer DNS/LB/proxy for stable endpoints when architecture allows. Do not treat HTTP redirects as a universal migration mechanism for all package managers.

## 4. Preparing Repositories on the Target Nexus

### 4.1. Repository Names and Formats

Create target repositories with:
- Matching formats or designed format mappings.
- Compatible names/paths if preserving client endpoints.
- Proper types (hosted/proxy/group).
- Matching snapshot/release version policies.
- Matching publish deployment policies.
- Correct remote storage URLs for proxies.
- Accurate cleanup policies and routing rules.
- Sized and backed-up blob stores.
- Reviewed group member ordering.

Two repositories sharing a name do not automatically share behavior. Compare policies, metadata, group members, cache ages, remote URLs, authentication, and deployment policies.

### 4.2. Repository Settings to Compare

| Setting | What to Verify |
| --- | --- |
| Format/type | Is the client protocol compatible? |
| Name/path | Is the endpoint preserved? |
| Group members/order | Does it serve identical metadata/artifacts? |
| Remote URL | Does upstream use the right host/namespace? |
| Version policy | Are release/snapshot rules compatible? |
| Deployment policy | Do upload and redeploy behaviors match? |
| Authentication | Realms, service accounts/tokens, and roles |
| Content selectors | Do they block/permit the same scope? |
| Routing rules | Are remote paths restricted identically? |
| Cleanup policy | Does not prematurely purge freshly imported content |
| Blob store | Capacity, latency, backups, and retention |
| Docker connector/routing | Are ports/subdomains/HTTPS accurate? |

Reference: [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

### 4.3. Caution When Changing npm Proxy Remote Storage

Sonatype warns that after creating an npm proxy repository, you should not change the remote server URL on the existing repository; doing so can result in 404 errors when Nexus attempts to serve cached data. If changing upstream is necessary, create a new proxy repository and update group members/clients per plan.

During endpoint migration, avoid combining two risky changes (changing public hostname and changing remote upstream) in a single step unless necessary. Separating changes helps isolate root causes when requests fail.

### 4.4. Configuring Authentication and Authorization

Before cutover:
- Provision distinct identities for consumers and publishers.
- Grant read privileges on the consumer group.
- Grant add/deploy privileges on hosted endpoints for publishing pipelines.
- Verify delete/edit/admin privileges are not over-provisioned.
- Store new tokens/passwords in the secret manager.
- Verify client auth schemes.
- Check anonymous access policy if enabled.

Never copy administrator passwords or personal user tokens from the old Nexus into production clients just to speed up migration.

## 5. Coexistence: Running Two Nexus Instances in Parallel

### 5.1. Why a Parallel Phase Is Needed

Running both systems concurrently allows:
- Testing target repositories under controlled real workloads.
- Migrating clients in waves.
- Comparing artifacts, checksums, responses, and latencies.
- Retaining the old endpoint as a fallback.
- Avoiding a big-bang cutover across the entire organization.

Running in parallel does not mean writers may freely publish to both systems. If two Nexus instances accept independent writes, packages at identical coordinates can diverge in binaries or metadata. Designate a single source of truth for every repository/path.

### 5.2. The Single-Writer Rule

During migration:
- Only one Nexus accepts publishes for any given release namespace/repository.
- Consumers can read from both source and target if groups/proxies are carefully designed.
- If target proxies source, reads can lazy-fetch from source.
- If mirroring data, document the cutover freeze and delta sync.
- Never dual-publish the same coordinates to two hosted repositories without digest verification procedures.

A single release coordinate must correspond to one verified artifact binary. Rebuilding the same version across two systems can introduce binary differences invisible from the version string.

### 5.3. Selecting Canary Groups

Select cohorts:
1. A developer workstation.
2. A low-risk CI project.
3. One pipeline of a different format.
4. One team/namespace.
5. Approved production consumer groups.

Advance to the next group only after the prior group passes smoke tests with no regressions.

### 5.4. Read and Write Paths Can Shift at Different Times

Example:
- Read groups move first while publishers still upload to the old Nexus.
- Once target artifact presence and permissions are verified, publishers move.
- Next, freeze writes on the source and run delta sync.
- Finally, cut over production consumers.

This pattern lets you test the read path before changing write ownership. However, ensure the target has all required private artifacts; otherwise builds will miss dependencies if the source is no longer proxied or artifacts weren't migrated.

## 6. Methods for Moving Data and Endpoints

### 6.1. Full Copy/Import

Use backup/restore or a matching migration tool to transfer the database, blob stores, and configuration per supported versions/architectures.

Advantages:
- Transfers existing content more completely.
- Consumers do not depend on lazy import requests.
- Easier to define cutover completeness when the migration tool outputs reports.

Evaluate:
- Database/edition/version compatibility.
- Data size, downtime, and delta changes.
- Blob store backends and credentials.
- Node ID, base URL, certificates, and secrets.
- Repository configs, roles, users, realms, and tasks.
- Backup consistency and restore rehearsals.

Do not simply copy a blob store directory and expect the database to automatically recognize its contents. Follow deployment-supported procedures.

### 6.2. Proxy-on-Demand from Nexus 2 to Nexus 3

Sonatype describes using proxy repositories in Nexus Repository 3 pointing to hosted repositories in Nexus Repository 2 during transition:
- Create a proxy in Nexus 3 whose remote URL points to the hosted repository in Nexus 2.
- Add those proxies to a group in Nexus 3.
- Consumers use the Nexus 3 group endpoint.
- When a requested component is not yet in Nexus 3, the proxy fetches it from Nexus 2 and caches it in Nexus 3.
- Only requested content is imported this way.
- Nexus 2 must stay running and reachable long enough for active content to be fetched.
- HTTP(S) proxy fetches can be slow.
- A proxy repository in Nexus 3 cannot be converted into a hosted repository after migration completes.

This suits lazy migration of actively used content. It does not guarantee all content has been migrated. Create a proxy for each repository to transfer and group them into a unified consumer endpoint.

Source: [Upgrade from Nexus Repository 2](https://help.sonatype.com/en/upgrade-from-nexus-repository-2.html).

### 6.3. Limitations of Proxy-on-Demand

Before choosing this option:
- Verify each repository type/format has a corresponding proxy type.
- Ensure Nexus 2 remains available throughout the migration window.
- Verify credentials and networking between both Nexus instances.
- Check format/metadata behavior.
- Recognize infrequently requested content may never be imported.
- Plan how required full archives will be moved into target hosted repositories.
- Do not shut down Nexus 2 before auditing usage and finishing imports.

You cannot turn a target proxy into a hosted repository by changing its Type. You must provision a hosted destination and move content via supported tools/methods.

### 6.4. Configuration API and Migrator

Nexus Repository 3.87.0+ includes a Configuration API for configuration export/import:
- `GET /service/rest/v1/configuration` to export configuration.
- `PUT /service/rest/v1/configuration` to upload/import repository configuration.
- Export requires `nexus:settings:read`.
- Import requires `nexus:settings:write`.
- Requests require the `X-Nexus-Migration-Protocol-Version: 1` header per API docs.

The Configuration API does not back up/restore binary repository content. Distinguish repository configuration from artifact data. Documentation also notes returned entities may differ by version and edition.

Export example:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_ADMIN_USER:$NEXUS_ADMIN_TOKEN" \
  --header "X-Nexus-Migration-Protocol-Version: 1" \
  "https://nexus.example.internal/service/rest/v1/configuration" \
  --output nexus-configuration.json
~~~

This example requires settings read privileges and credentials sourced from a secret store. Do not commit exported files if they contain hostnames, configurations, or sensitive details.

Nexus Migrator CLI/Instance Migrator has its own capabilities and limitations by version, database, and edition. Read current release notes—especially notes regarding H2 source/target changes and target support—before selecting the tool.

Sources: [Configuration API](https://help.sonatype.com/en/configuration-api.html), [2026 Nexus Repository Cloud Release Notes](https://help.sonatype.com/en/2026-nexus-repository-cloud-release-notes.html).

## 7. Client Migration by Format

### 7.1. Maven

Maven typically configures mirrors in `settings.xml` and server credentials matched by server ID.

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-public</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
  </servers>
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://repo.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Verify:
- Mirror ID matches server ID.
- `mirrorOf` scope is appropriate and does not accidentally block needed repositories.
- Snapshot/release behavior remains intact.
- Maven metadata and checksums resolve.
- Deploy plugins target dedicated hosted release/snapshot URLs.
- Credentials are not stored in Git.

Run with an empty local repository or isolated cache so cached artifacts do not mask endpoint failures.

### 7.2. Gradle

Gradle repositories may be declared in:
- `settings.gradle`/`settings.gradle.kts`.
- `build.gradle`/`build.gradle.kts`.
- Init scripts.
- Convention plugins.
- `pluginManagement` repositories.
- `dependencyResolutionManagement` repositories.
- `gradle.properties` and environment variables.

Do not change just one URL in `build.gradle`. Check plugin portals, buildscript dependencies, and dependency repositories separately. For credentials, use CI environment/secret providers.

### 7.3. npm

`.npmrc` configuration:

~~~ini
registry=https://repo.example.internal/repository/npm-all/
always-auth=true
~~~

For private registries, auth config must align with hostname/path scope and be injected at runtime. Never commit tokens to repositories.

Verify:
- npm registry URL.
- Scope-specific registries.
- Lockfile `resolved` URLs if they contain absolute registry hosts.
- `npm install` and package metadata.
- `npm publish` pointing to the proper hosted endpoint, not the read group.
- Lifecycle scripts not leaking credentials in migration jobs.

Lockfiles may pin tarball URLs pointing to the old endpoint. Inspect and decide whether to regenerate/update lockfiles under review rather than editing them blindly.

### 7.4. Docker/OCI

Docker endpoints often differ from standard repository paths. Nexus supports reverse proxy routing via subdomain or port strategies depending on configuration.

Subdomain example:

~~~text
docker.repo.example.internal
~~~

Verify:
- DNS wildcards/subdomains if used.
- TLS certificate SANs.
- Reverse proxy routes for Registry API v2.
- Docker connector/port mappings.
- Registry authentication/token flows.
- Blob upload streaming and request size limits.
- `docker login`, `pull`, and `push`.
- Image digests after pull.
- Client daemon trust stores and credential helpers.

Do not assume simple reverse proxy path rewrites work with every Docker client. Sonatype recommends Docker subdomain routing over legacy ports in current best practices.

Sources: [Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html), [Best Practices for Nexus Repository](https://www.sonatype.com/resources/guides/best-practices-for-nexus-repository).

### 7.5. NuGet

`NuGet.Config` may hold source URLs and credentials. Inspect solution-level and user-level configs, source mappings, API keys, and push endpoints. Restore and push may use distinct endpoints and permissions.

Do not export `NuGet.Config` files containing cleartext passwords into migration artifacts.

### 7.6. pip/PyPI and Raw

Verify `index-url`/`extra-index-url`, trusted hosts (if any), and pip credentials. Never retain plain HTTP or disable TLS validation as a temporary shortcut.

Raw clients often embed custom URLs/paths inside deployment scripts. Locate all download/upload links, webhooks, and documentation referencing legacy paths.

## 8. Phased Cutover

### 8.1. Phase 0 — Discover

- Compile endpoint inventory.
- Classify consumers, publishers, and automation.
- Identify owners.
- Collect request logs to find active clients.
- Identify hard-coded endpoints and secret references.
- List critical artifacts and test coordinates.

### 8.2. Phase 1 — Prepare Target

- Provision target Nexus and repository/group layout.
- Verify repository policies and permissions.
- Sync/import content per strategy.
- Configure reverse proxy, DNS, and TLS.
- Test direct backend URLs on internal networks.
- Set up monitoring/logging and backups.
- Build client smoke tests.

### 8.3. Phase 2 — Shadow/Canary

Pick low-risk consumers:
1. Read-only first.
2. Use a fresh/empty cache to genuinely test routing.
3. Resolve a public and a private artifact.
4. Resolve metadata/version listings.
5. Download a large artifact.
6. Verify checksums.
7. Measure latency and error rates.
8. Run repeated builds.
9. Canary publish to a dedicated test hosted repository.

Do not publish identical production coordinates simultaneously to both Nexus instances for comparison.

### 8.4. Phase 3 — Client Rollout

Migrate by team/format:
- Dev workstations and local configs.
- CI services/reusable runner images.
- Build agents and containerized runners.
- Deployment automation.
- Release pipelines.
- Production consumers.

Each wave needs:
- Change ID.
- Owner.
- Completed client inventory.
- Credential updates.
- Test results.
- Rollback owner.
- Monitoring window.

### 8.5. Phase 4 — Traffic Cutover

If keeping the public hostname:
1. Confirm new backend is healthy.
2. Confirm TLS and URL generation.
3. Lock down write source of truth.
4. Update LB/proxy backend.
5. Drain connections/caches as supported by platform.
6. Monitor requests and status codes.
7. Verify downloads/publishing.
8. Maintain a controlled fallback route during the rollback window.

If changing hostnames, roll out client configs beforehand or use compatibility-tested aliases/redirects. Low DNS TTL only speeds up subsequent lookups; it does not flush cached DNS inside every JVM, daemon, container, or corporate resolver.

### 8.6. Phase 5 — Freeze, Delta Sync, and Final Switch

If data was copied in parallel:
- Set a publisher freeze timestamp.
- Wait for in-flight uploads to finish.
- Run final delta sync.
- Reconcile component/asset inventories.
- Verify checksums.
- Shift writers to target.
- Enforce role-based read/write policies.
- Only then shift remaining production consumers.

Do not re-open writers on the source post-cutover once the target becomes source of truth, unless a reverse synchronization workflow has been designed and tested.

## 9. Endpoint Compatibility Testing

### 9.1. Connectivity and TLS

Test from the client's actual network context:
- DNS resolution.
- TCP/TLS connection.
- Certificate chain/hostname.
- HTTP status.
- Proxy/LB responses.
- Redirect behavior.
- Response headers and timeouts.

Example:

~~~bash
curl --fail --silent --show-error \
  --head \
  "https://repo.example.internal/repository/maven-public/"
~~~

`HEAD` may not be supported identically to `GET` across all formats/repositories. Issue `GET` requests for known test artifacts to verify end-to-end.

Never use `curl -k` or `--insecure` as a migration workaround. Fix the CA chain and hostname.

### 9.2. Download Tests

For each format:
- Pick a known artifact.
- Download via the public endpoint.
- Compare checksums against the source manifest.
- Check metadata/indexes.
- Check response status and content type.
- Test private artifacts with the matching identity.

Use an empty cache directory or fresh cache key to verify real routing.

### 9.3. Publish Tests

Use test repositories or lab namespaces:
- Maven deploy.
- npm publish.
- Docker push/pull by digest.
- NuGet push.
- Raw upload.
- PyPI upload via supported client.

Verify files land in the intended hosted repository rather than routing to proxies/groups or the old backend.

### 9.4. Negative Authorization Tests

Ensure:
- Read-only consumer identities cannot publish.
- Publishers can write only to assigned hosted repositories.
- Direct member URLs do not inadvertently grant broader permissions via group roles.
- Admin endpoints are not publicly exposed.
- Anonymous reads apply only to approved content.
- Old credentials are revoked after migration closes.

### 9.5. Client-Specific Caches

| Client | Cache That Can Mask Failures |
| --- | --- |
| Maven | Local repository `~/.m2` |
| Gradle | Gradle dependency cache |
| npm | npm cache |
| Docker | Local image/layer store |
| NuGet | Global packages cache |
| pip | pip cache |
| CI | Shared workspace/artifact caches |

Smoke tests must use an isolated cache or uncached artifacts. A build passing from stale local cache does not prove the new Nexus endpoint works.

## 10. Rollback Plan

### 10.1. Rollback Triggers

Define triggers prior to cutover:
- Download error rate exceeds SLO threshold.
- Build success rate drops.
- Publish failures or artifacts routed to wrong repositories.
- Checksum mismatches.
- Docker push/pull failures.
- Widespread authentication/authorization failures.
- Sustained spike in p95/p99 latency.
- Unstable target Nexus health or backend storage.

Thresholds come from baselines and the change plan, not fixed numbers across all organizations.

### 10.2. Rollback When Only Routing Changed

If the public hostname stayed constant and only the backend target changed:
1. Pause any ongoing client config rollout.
2. Switch the LB/proxy backend back to the old Nexus.
3. Keep DNS/hostname/certificates stable.
4. Confirm source Nexus is still healthy.
5. Verify the read path.
6. If publishers already wrote to target, identify newly published artifacts and plan reverse sync.
7. Never allow writes on both sides without a single-writer rule.
8. Log the request window, affected pipelines, and artifacts.

### 10.3. Rollback When Client URLs Changed

- Revert configs/variables/secrets by recorded batch.
- Restore old URLs.
- Clear or isolate client caches only as needed and per procedure.
- Verify TLS and old credentials remain valid.
- Stop publishers on the target if the source is restored.
- Sync artifacts created on the target before resuming releases.

### 10.4. Never Roll Back Blindly After Target Receives Writes

If the target accepted new packages, reverting traffic to the old source can hide new artifacts or produce divergent binaries at identical coordinates.

Before rolling back:
- List artifacts present only on the target.
- Record their checksums.
- Identify which pipelines published them.
- Decide whether to reverse-sync deltas or keep the target as writer.
- Confirm with release owners.

Rolling back an endpoint does not automatically roll back data.

## 11. Post-Cutover Monitoring

### 11.1. Metrics and Logs

Monitor:
- Request rate.
- 4xx/5xx counts.
- p95/p99 latency.
- Upload/download bytes.
- Repository hit/miss/cache warm-up.
- Upstream proxy errors.
- Auth failures.
- Blob store capacity.
- Task queues.
- Client build success rates.
- Docker registry push/pull failures.

Compare under equivalent workloads rather than looking only at off-peak intervals.

### 11.2. Request Logs and Consumer Inventory

`request.log` helps identify IP, user, User-Agent, status, bytes, and response duration per configured log format. Use logs to spot consumers still hitting legacy endpoints.

Do not treat a few quiet minutes as proof that no consumers remain on the old endpoint. Account for nightly builds, release jobs, backups, scheduled scans, and seasonal consumers.

### 11.3. Confirming Old Endpoints Are No Longer Used

Before decommissioning:
- Observe at least one full workload cycle.
- Search reverse proxy/Nexus logs for legacy requests.
- Check with owners of infrequent pipelines.
- Inspect CI templates and golden runner images.
- Inspect developer docs/bootstrap scripts.
- Check external integrations and partner clients.
- Confirm DNS caches/aliases have no remaining dependencies.

Put the old endpoint into read-only/maintenance landing mode or shut it down per change plan only after proving zero remaining consumers. Never decommission early just because today's dashboard looks quiet.

## 12. Common Migration Errors

| Symptom | Cause | Remediation |
| --- | --- | --- |
| Maven 401/403 after cutover | Different token/realm/role | Verify identity and read privileges |
| Maven 404 | Wrong path/repository name | Verify URL and group endpoint |
| Maven build passes with stale artifact | Local cache masked routing | Use clean cache, inspect request logs and checksums |
| npm 404 after changing upstream | npm proxy remote URL altered or stale metadata cache | Create a new proxy, verify cache and group |
| npm lockfile hits old host | `resolved` URL recorded in lockfile | Review/regenerate lockfile cleanly |
| Docker login works but pull fails | Registry route/manifest/token scope | Check Registry API v2, subdomain, and token realm |
| Docker push times out | Reverse proxy body size/streaming/timeouts | Check proxy buffering and upload path |
| NuGet restore works, push fails | Source and publish endpoints have different permissions | Configure NuGet push endpoint/credentials |
| pip fetches straight from Internet | `index-url`/`extra-index-url` unupdated | Check pip config at all scopes |
| Some clients still hit old IP | DNS cache, hard-coded URLs, or hosts files | Inventory and roll out config fixes |
| HTTP redirect loop | Base URL/forwarded headers/context path | Check reverse proxy and Nexus base URL |
| Download URL returns internal hostname | Wrong proxy forwarded headers/base URL | Fix public URL/header configuration |
| Publishes hit old source post-cutover | Unupdated runner/secret templates | Freeze writes, identify publisher, delta sync |
| Artifact digests differ across systems | Dual-write/rebuild or bad copy | Pick source of truth, compare checksums |
| Upstream Nexus 2 stopped too early | Proxy-on-demand hadn't fetched all content | Restore source or complete data migration |
| Target proxy cannot become hosted | Characteristic of proxy-on-demand | Create hosted destination and move content via supported process |
| Config API import returns 400 | Header/protocol version/schema/version mismatch | Check API docs and required migration header |
| Migrator rejects target | Incompatible database/version/edition | Check compatibility matrix/release notes before transfer |

## 13. Sample Migration Plan

### 13.1. Workstream Table

| Workstream | Owner | Deliverable | Gate |
| --- | --- | --- | --- |
| Endpoint inventory | Build/platform | Client URL inventory | Zero unknown critical consumers |
| Target design | Nexus/network | Repository mappings, DNS/LB, TLS | Architecture review |
| Data/config migration | Nexus team | Artifacts, settings, roles, policies | Count/checksum validation |
| Client config | Build teams | Maven/npm/Docker/NuGet/pip configs | Canary builds pass |
| AuthN/AuthZ | Security/Nexus | Service identities and scopes | Positive/negative auth tests |
| Cutover | Platform | Routing or client rollout | SLO and health checks pass |
| Rollback readiness | Operations | Backout runbook and data delta plan | Rehearsal complete |
| Decommission | Service owners | Old endpoint shutdown evidence | Zero traffic over full workload cycle |

### 13.2. Illustrative Timeline

~~~text
T-21 days  Inventory and architecture
T-14 days  Target repositories, TLS, auth, import
T-7 days   Canary builds and format tests
T-3 days   Full client configuration rollout
T-1 day    Freeze plan, backup, final readiness review
T0         Switch routing / endpoint
T+1 day    SLO review and artifact verification
T+7 days   Review old endpoint traffic and stragglers
T+30 days  Decommission old endpoint after approval
~~~

Timelines must adapt to data volume, client count, release calendars, and business requirements. Not every migration requires 21 or 30 days.

### 13.3. Go/No-Go Checklist

**Go** when:
- Target Nexus is healthy and backups are verified.
- Repository mappings, group ordering, and permissions are reviewed.
- TLS/base URL/Docker routes are valid.
- Data sync/import has completion reports.
- Canary tests pass across all critical formats.
- Download checksums match.
- Canary publishes to hosted targets pass.
- Single-writer plan is active.
- Monitoring/alerts/owners are on hand.
- Rollback routes and data recovery have been rehearsed.

**No-go** if:
- Active endpoints remain unknown.
- Database/blob backups are inconsistent.
- Publishers can still write simultaneously to both systems.
- Docker push/pull has not been tested through the proxy.
- Target lacks critical private artifacts.
- Authentication/authorization is untested.
- No owner/on-call is present for cutover.

## 14. Hands-On Exercise: Transitioning Endpoints Using a Stable Alias

### 14.1. Lab Context

Available:
- Nexus-old at `nexus-old.internal`.
- Nexus-new at `nexus-new.internal`.
- Public alias `repo.lab.example.internal`.
- One Maven group, one npm group, and one Docker endpoint.
- Reverse proxy/load balancer capable of switching backends.
- One test CI project and one developer workstation.

### 14.2. Part A — Inventory

1. List repository names, formats, types, and URLs.
2. Locate URLs across Maven, Gradle, npm, Docker, and CI.
3. Identify read vs. publish endpoints.
4. Record client owners and call frequencies.
5. Identify hard-coded URLs and secret references.

### 14.3. Part B — Prepare Target

1. Create matching repositories/groups on Nexus-new.
2. Compare group member ordering and policies.
3. Configure users/service identities.
4. Configure TLS certificates for the alias.
5. Configure reverse proxy paths/headers.
6. Verify `/repository` and `/service/rest` paths.
7. Sync/import artifacts or configure proxy-on-demand if appropriate for the use case.
8. Record backup/rollback references.

### 14.4. Part C — Canary

1. Route the alias to Nexus-new in the lab or via a dedicated test route.
2. Test Maven dependency resolution with an empty cache.
3. Test npm install and lockfiles.
4. Test Docker login/pull/push with a test image.
5. Test private and public artifacts.
6. Test publishing to a test hosted repository.
7. Compare checksums, digests, latencies, and logs.

### 14.5. Part D — Cutover Rehearsal

1. Freeze publishers.
2. Capture source state backups/manifests.
3. Run final delta sync.
4. Verify component counts/checksums.
5. Switch the alias backend.
6. Run smoke tests.
7. Inspect logs and SLOs.
8. Practice rolling the backend back to old.
9. Identify post-cutover published artifacts and reconciliation steps if rolling back.

### 14.6. Part E — Decommission Decision

1. Inspect old endpoint request logs across one full build cycle.
2. Check with owners of scheduled jobs.
3. Inspect lockfiles, docs, and runner images.
4. Record any remaining straggler consumers.
5. Decide whether to keep, set read-only, or decommission the old endpoint.
6. Close the source only after approval and data completeness evidence.

### 14.7. Evidence Sheet

~~~text
Source Nexus version/edition:
Target Nexus version/edition:
Source endpoint:
Target endpoint:
Stable public alias:
DNS TTL/resolver plan:
Reverse proxy/LB configuration:
TLS certificate/SAN:
Repository mapping:
Group member order:
Read endpoint:
Publish endpoint:
Authentication changes:
Data migration method:
Backup reference:
Canary clients:
Maven test:
Gradle test:
npm/lockfile test:
Docker login/pull/push test:
NuGet/PyPI/Raw test:
Checksum/digest evidence:
Client cache state:
Publisher freeze time:
Final delta sync:
Cutover time:
SLO before/after:
Rollback route:
Target-only writes:
Old endpoint residual traffic:
Decommission approval:
Owner/reviewer:
~~~

### 14.8. Acceptance Checklist

| Item | Passing Evidence |
| --- | --- |
| Endpoint inventory | URLs, formats, clients, and owners recorded |
| Stable endpoint | Hostname/paths preserved or rollout mapped |
| Repository mapping | Names/types/formats/policies cross-checked |
| Group endpoints | Member ordering and RBAC accurate |
| Reverse proxy | Host/path/forwarded headers accurate |
| TLS | Valid certificates, no verification bypass |
| Data/config | Backups/imports/copies backed by evidence |
| Single writer | No uncontrolled dual-writes |
| Canary | All critical formats pass tests |
| Client cache | Tested with clean/isolated caches |
| Docker | Registry v2, subdomain/port, pull/push all pass |
| Cutover | Freeze, delta sync, switch, and monitoring executed |
| Rollback | Route and data plan rehearsed |
| Old endpoint | Evidence of remaining or zero consumers |
| Decommission | Full approvals, retention, and audit trail |

## 15. Self-Assessment Questions

1. How does a public endpoint differ from a backend Nexus URL?
2. Why does keeping a stable hostname via a reverse proxy reduce client-side changes?
3. How do repository names affect URLs?
4. How do group repositories reduce the number of endpoints clients must configure?
5. Why does group member order impact results and latency?
6. Why should read group endpoints and publish hosted endpoints be separated?
7. Does a low DNS TTL guarantee every client switches immediately?
8. Why aren't HTTP redirects a viable migration solution for all formats?
9. Which content does proxy-on-demand from Nexus 2 to Nexus 3 migrate?
10. Why must Nexus 2 stay online during proxy migration?
11. Can a proxy repository in Nexus 3 be converted to hosted after migration?
12. What does the Configuration API from Nexus 3.87 support, and what does it not replace?
13. Why shouldn't you dual-publish identical coordinates to two hosted repositories?
14. How can Maven/npm/Docker caches hide failures on a new endpoint?
15. What evidence is sufficient to decommission an old endpoint?

**Completion Criteria:** learners can inventory endpoints and clients, select an appropriate stable alias/group architecture, prepare repositories/auth/TLS, choose a data migration strategy while respecting its limits, migrate client groups via canary, verify downloads/publishing/checksums, cut over with single-writer enforcement and a rollback plan, and decommission the old endpoint only after proving zero remaining consumers.
