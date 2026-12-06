# Validating Plugins, APIs, and Integrations After Upgrading

## 1. Objectives and Scope

A Nexus Repository upgrade does not end when the process starts and the UI accepts logins. A version change can impact plugins, the Java runtime, truststores, REST APIs, authentication, repository formats, reverse proxies, CI clients, databases, and blob storage. Consequently, operations teams need a post-upgrade compatibility validation plan to prove critical integrations still work before opening production traffic.

This lesson belongs to the **Upgrades and Migration** chapter, focusing on **validating plugins, APIs, and integration tools after upgrading**. The material covers creating a compatibility inventory, classifying changes by version, verifying plugins, diffing OpenAPI specs before/after, validating auth/permissions, testing Maven/npm/Docker/Gradle clients, evaluating TLS and repository behavior, running smoke/contract tests, monitoring canaries, and defining rollback criteria.

After this lesson, you will be able to:

1. Build a list of plugins, API consumers, CI tools, and integrations dependent on Nexus.
2. Identify upgrade thresholds and mandatory migration steps.
3. Verify compatibility of third-party plugins and vendor-maintained plugins.
4. Compare runtime OpenAPI specs of the instance before and after upgrading.
5. Detect endpoints that were added, removed, or changed in schema, auth, or behavior.
6. Verify credentials, roles, tokens, TLS truststores, and reverse proxies.
7. Test Maven, Gradle, npm, Docker/OCI, and other client tools.
8. Run functional/contract tests in staging and canary environments.
9. Make go/no-go decisions based on evidence rather than startup status alone.

> **Documentation Snapshot:** November 30, 2026. Sonatype Self-Hosted Release Notes currently list the 3.98.x line; verify the latest patch release, known issues, and upgrade guidance immediately prior to each upgrade. Version examples in this lesson use milestones with major architectural impact and do not substitute for the target build's release notes.

## 2. Why Validate After Upgrading?

Nexus sits between developers, CI/CD, package managers, container runtimes, upstream proxies, identity providers, and deployment systems. Even a single change in a REST contract, Java truststore, or repository URL validation can break part of a pipeline while the UI appears healthy.

Integration categories to validate:

| Category | Examples | Post-Upgrade Risks |
|---|---|---|
| Plugin | Third-party plugins, custom plugins, extensions | Fails to load, binary/API incompatibility, unsupported |
| REST API | Scripts, GitHub Actions, Jenkins, Terraform/providers | Endpoint/schema/auth behavior changed |
| Build clients | Maven, Gradle, npm, pip, NuGet | Authentication, metadata, TLS, publish/resolve failures |
| Container clients | Docker, containerd, Helm/OCI tooling | Registry auth, manifests, token realms, path behavior |
| Identity | LDAP, SAML, OIDC, user tokens, service accounts | Broken truststore/realm/claim/role mapping |
| Network edge | Reverse proxy, load balancer, WAF, ingress | URL parsing, context path, timeouts, request sizes |
| Storage/DB | PostgreSQL, H2, file/S3 blob stores | Driver/runtime, schema, query, SDK compatibility |
| Operations | Monitoring, backup, cleanup, replication | Metrics, task names, status/alert contracts |

### 2.1. Verification Principles

1. **Inventory before upgrading:** know who calls which API, which plugins are loaded, and which clients use which repositories.
2. **Runtime contract:** use OpenAPI downloaded from the instance itself rather than relying solely on online "latest" documentation.
3. **Representative workload:** test meaningful real-world flows across different formats and privilege levels.
4. **One change at a time:** separate Nexus upgrade errors from simultaneous plugin/client/config changes.
5. **Evidence:** retain logs, requests/responses, checksums, workflow runs, and pass/fail records.
6. **Rollback boundary:** know which versions and data states are recoverable; never assume binary downgrades are safe after schema/database migrations.

## 3. Building a Compatibility Inventory

Before the maintenance window, assemble an inventory with assigned owners:

| Field | What to Record |
|---|---|
| Integration ID | System/client name |
| Owner | Responsible team/individual |
| Source version | Current Nexus version/build |
| Target version | Planned version/build |
| Repository | Hosted/Proxy/Group and format |
| Base URL | Public URL, context path, registry endpoint |
| API usage | Method/path, version, request/response fields |
| Authentication | Basic, User Token, service token, LDAP/SSO |
| Authorization | Principal, roles, privileges, content selectors |
| Client version | Maven/Gradle/npm/Docker/SDK/plugin version |
| TLS trust | CAs, JVM truststore, proxy certificates |
| Criticality | Blocker/high/medium/low |
| Test owner | Person executing and confirming post-upgrade |

### 3.1. Collecting from Multiple Sources

- CI pipeline definitions and reusable workflows.
- Build scripts, Maven settings, Gradle properties, `.npmrc`, pip configs.
- Container deployment manifests, `imagePullSecrets`, and registry mirrors.
- Reverse proxy/ingress/load balancer routing configurations.
- API client source code, scripts, and scheduled jobs.
- SSO/LDAP configurations and certificate inventories.
- Nexus plugin directories, installed extensions, and plugin vendor documentation.
- Monitoring exporters, backup jobs, cleanup/replication automation.

Locate integrations in source/config repositories without copying credentials into the inventory. Store secret references or secret names, never raw secret values.

### 3.2. Prioritizing by Criticality

Classify:

- **P0:** production release publish/resolve, authentication, database/blob access, active registry pulls.
- **P1:** CI builds, upstream proxies, administrative API automation, monitoring/backups.
- **P2:** reporting, developer conveniences, rarely used flows, or items with workarounds.

Do not open traffic until P0 integrations pass or have workarounds approved by owners and the change authority.

## 4. Checking Upgrade Paths and Breaking-Change Thresholds

Before upgrading, read:

1. Nexus Repository Upgrade Guide.
2. Nexus Repository Upgrade Paths.
3. Release notes for every crossed threshold and the target patch.
4. Known Issues & Upgrade Guidance.
5. System Requirements, Java compatibility, and database requirements.
6. Plugin vendor compatibility matrices.
7. REST API changelogs/deprecation notes.

Do not read only the target version's release notes if the upgrade crosses multiple thresholds. Each threshold may entail dedicated migrations, tasks, or configuration changes.

### 4.1. Key Nexus Milestones

| Milestone | Changes to Check |
|---|---|
| 3.70.x → post-3.70.x | OrientDB no longer supported from 3.71.0; must migrate to H2 or PostgreSQL before crossing |
| H2 1.x → H2 2.x | Requires database export/import per H2 upgrade workflow; import version range is limited |
| 3.71.0+ | Java 8/11 no longer supported; check Java runtime by version |
| 3.85.0+ | Must run Repair - Rebuild repository search after upgrading per upgrade guidance |
| 3.87.0+ | Official installers/images bundle Java 21; prior Java truststore is not automatically reused |
| 3.87.0+ | AWS SDK for S3 blob stores moves from AWS SDK for Java 1.x to 2.x; verify S3-compatible provider compatibility |
| 3.90.2+ | For self-hosted OrientDB migrations, Instance Migrator may be an option per upgrade paths |
| 3.93.2 | Supported Nexus 2 Upgrade Wizard target for documented workflows |
| 3.94.0+ | Do not use as Upgrade Wizard target from Nexus 2 |
| 3.96.0+ | Upgrade Wizard no longer available |

These milestones do not apply automatically to every deployment path. For example, the H2 import workflow only supports a specific Nexus range; if beyond that range, read current upgrade paths rather than following outdated guides.

### 4.2. Java Runtime and Truststore from 3.87

Official Nexus 3.87.0+ packages include a bundled Java 21 runtime. If the instance uses an external JVM via `APP_JAVA_HOME` or `INSTALL4J_JAVA_HOME_OVERRIDE`, determine the actual post-upgrade runtime.

In particular, the Java truststore from a prior installation is not automatically reused. CAs imported to trust:

- Maven/npm upstream proxies over HTTPS.
- LDAP/LDAPS identity providers.
- SAML/OIDC endpoints or reverse proxy certificates.
- S3-compatible object stores using custom CAs.
- Internal API integrations.

must be reconfigured for the new runtime using a Sonatype-supported approach. Verify certificate chains, SAN/hostnames, expirations, issuers, and trust anchors. Never work around TLS errors by disabling certificate verification.

Metrics exported from the JVM may also change across Java versions; adjust dashboards/alerts if metric names/labels/behavior change.

### 4.3. PostgreSQL and S3 Compatibility

For PostgreSQL:

- Verify the version remains supported by PostgreSQL and compatible with the target Nexus.
- Confirm the database user owns the database per Sonatype requirements.
- Confirm the `pg_trgm` module is present.
- Verify database connectivity, TLS, pooling, migration completion, and query behavior.
- Do not introduce pgpool/load balancing across multiple PostgreSQL writers into the topology if unsupported.

For S3-compatible blob stores, Nexus 3.87+ uses AWS SDK for Java 2.x. Check vendor endpoints, signature/auth behavior, path-style/virtual-hosted-style if configured, multipart uploads, bucket encryption, versioning, lifecycles, and error responses. Do not assume every implementation compatible with AWS SDK v1 works identically with v2.

## 5. Validating Plugins After Upgrading

### 5.1. Plugin Classification

| Category | Example | Verification Approach |
|---|---|---|
| Built-in capability | Components bundled with the Nexus distribution | Verify in target release notes and UI/API |
| Sonatype-supported extension | Extensions with a vendor support matrix | Verify version, edition, and license |
| Third-party community plugin | GitHub/Marketplace community plugins | Check maintainer releases, compatibility matrix, source/builds, and Nexus support policy |
| Custom internal plugin | Internally developed plugins | Rebuild/test against new APIs and Java runtime |

Sonatype states that community plugins are not officially supported; many do not work with newer Nexus versions or PostgreSQL mode. Do not treat a plugin loading without errors as proof of compatibility.

### 5.2. Plugin Inventory

Record:

- Plugin ID/name and version.
- Source/vendor and license.
- Tested Nexus versions.
- Java version/toolchain used to build.
- Nexus APIs/SPIs/internal classes the plugin depends on.
- Database mode and edition assumptions.
- Configs, scheduled jobs, REST endpoints, or UI contributions added by the plugin.
- Security privileges and data accessed by the plugin.
- Owner, replacement plan, and rollback method.

### 5.3. Checking Plugins Post-Upgrade

1. Check plugin directory/package and load status in startup logs.
2. Check whether the plugin appears in UI/API per vendor documentation.
3. Check for class loading, missing dependencies, `NoSuchMethodError`, linkage errors, and Java module/runtime issues.
4. Verify repository format/provider behaviors extended by the plugin.
5. Check tasks registered by the plugin and execution permissions.
6. Check plugin-specific endpoints/APIs, auth, and response schemas.
7. Run end-to-end use cases with a least-privilege principal.
8. Check logs/metrics and resource overhead.

Do not patch JAR/plugin binaries directly inside the Nexus installation directory to force a plugin to load. If the vendor does not provide a compatible build, disable/remove it per procedure and replace it with supported features or external solutions.

### 5.4. Plugin Go/No-Go

| Situation | Decision |
|---|---|
| Vendor confirms target Nexus/Java/DB and tests pass | Permitted to proceed |
| Plugin loads but functionality is untested | Insufficient evidence |
| Plugin depends on changed internal APIs | Block until rebuilt/replaced |
| Community plugin incompatible with PostgreSQL | Disable or replace before upgrading |
| Plugin unmaintained/lacks security fixes | Plan deprecation/removal |

## 6. Validating REST API Contracts

### 6.1. Saving OpenAPI Specs Before and After Upgrading

Before upgrading, download OpenAPI from the old instance:

~~~bash
curl --fail --silent --show-error \
  --output nexus-before-openapi.json \
  "https://repo.example.com/service/rest/swagger.json"
~~~

After upgrading, download again from the same public URL/context path:

~~~bash
curl --fail --silent --show-error \
  --output nexus-after-openapi.json \
  "https://repo.example.com/service/rest/swagger.json"
~~~

Record version/build/edition, timestamp, and SHA-256 for each file. Runtime OpenAPI is the contract published by the target instance itself. Online API Reference docs may reflect a different version.

### 6.2. Diffing the Contract

Use an approved OpenAPI diff tool or parser to compare:

- Added/removed paths and HTTP methods.
- OperationIds, tags, summaries, and deprecated fields.
- Path/query/header parameters, required flags, types, enums, and defaults.
- Request bodies, media types, and required fields.
- Response status codes, schemas, and nullable/optional behavior.
- Security schemes and security requirements.
- Pagination/continuation token fields.
- Format-specific search/upload/download schemas.

Classify changes:

| Change | Risk |
|---|---|
| Independent endpoint added | Usually additive; still check auth |
| Endpoint called by consumers removed | Breaking |
| New required field in request | Potentially breaking for older clients |
| Response field type/enum changed | Can break parsers |
| Security scheme/privilege changed | May cause integrations to lose access |
| Pagination semantics changed | Can cause inventory/backup scripts to miss data |
| Stricter URL/parser validation | Previously accepted malformed requests may return 400/404 |

Do not just diff raw JSON text; field ordering or generated operation IDs may shift without altering the contract. Perform a semantic diff.

### 6.3. Testing API Consumers

Create a test mapping:

| Consumer | API Used | What to Verify |
|---|---|---|
| CI inventory script | GET repositories/search/assets | Response schema, pagination, auth |
| Release automation | Upload/promote/tag | Request body, permissions, idempotency |
| Monitoring | Status/metrics | Path, privileges, metric labels |
| Cleanup automation | Policies/tasks | Criteria schema, task state/polling |
| Backup/DR tooling | Database/blob/task APIs if any | Contract, authentication, recovery evidence |
| Internal portal | Search/components/users | Field mapping and error handling |

### 6.4. Testing AuthN and AuthZ Separately

For each API consumer:

1. Test valid credentials.
2. Test expired tokens/invalid credentials.
3. Test under-privileged principals and confirm expected 403/denied.
4. Check role mappings, group memberships, and content selectors.
5. Verify responses do not leak out-of-scope data.
6. Test token rotation without pipeline downtime.

An endpoint appearing in Swagger/OpenAPI does not imply a given principal is authorized to execute it.

## 7. Checking API URL Parsing and Reverse Proxies

Nexus 3.81.0 moves to Jetty 12 with stricter URL parsing. Malformed requests that worked in older versions may return 404 after upgrading. Per RFC 3986, double quotes in query parameters must be percent-encoded as `%22`.

Examples:

~~~text
?repository=maven-releases
?repository=%22maven-releases%22
~~~

Verify:

- Query parameters are URL-encoded exactly once.
- Percent signs are not double-encoded into `%25`.
- Clients do not inject unnecessary quotes.
- Context paths and reverse proxy rewrites do not strip `/service/rest`.
- Forwarded headers, scheme, host, and base URL are accurate.
- Request body size/timeouts accommodate large artifact uploads.
- Redirect/download URLs resolve through the public URL.
- Proxies/WAFs do not unexpectedly rewrite or decode paths.

After upgrading, re-run URL tests from the exact CI runners/network segments that hit production. An administrator's browser succeeding does not prove agent runners share the same DNS, TLS, or routes.

## 8. Validating Maven, Gradle, and Java Tooling

### 8.1. Maven

Test flows:

1. Resolve dependencies from Maven Group.
2. Resolve parent POMs/BOMs and plugins.
3. Download snapshots and releases.
4. Publish snapshots to Snapshot Hosted.
5. Publish releases to Release Hosted.
6. Verify POMs, classifiers, sources/javadocs, and checksums if used.
7. Confirm redeploy policies remain accurate.

Check that Maven `settings.xml` server IDs match `distributionManagement`. If the Java runtime/truststore changed, verify CAs for Nexus and upstream repositories.

### 8.2. Gradle

Test:

- Plugin resolution and dependency resolution.
- Maven publications and generated POMs.
- Credentials providers/environment variables.
- Repository content filtering and metadata sources.
- Configuration cache/build cache if used by pipelines.
- Publication task naming and behavior.

Do not use a trivial project to represent all multi-project builds; pick a realistic service/library with plugins and internal dependencies.

### 8.3. JDK Truststore

Cross-check certificate chains used by:

- The Nexus Java process.
- Maven/Gradle clients.
- Plugins/custom Java tools.
- Jenkins/GitHub self-hosted runners.

Nexus 3.87+ bundled Java 21 may use a new truststore. Never assume CAs imported into an older JRE exist in the new runtime.

## 9. Validating npm, Python, NuGet, and Other Package Clients

### 9.1. npm

- npm login/auth token formats.
- `.npmrc` registry/group URLs and scope routing.
- Installing packages from hosted/group repos.
- Publishing packages to hosted repos.
- Dist-tag/version behavior.
- Integrity metadata and package tarballs.
- TLS CA/trust and proxy configuration.

### 9.2. Python/pip

- `index-url`/`extra-index-url`.
- Credential/token handling.
- Wheel/sdist downloads.
- Uploading via twine if used.
- Package version resolution and metadata.
- CA bundles/truststores.

### 9.3. NuGet

- `nuget.config` sources and credentials.
- Restoring packages and symbol packages if used.
- Push/delete policies per repository.
- TLS, API key/credential mappings.
- NuGet client/tool versions on runners.

Do not check only package GETs. Execute both restore and publish in staging using dedicated test artifact versions to verify the write path.

## 10. Validating Docker/OCI and Helm

Container integrations differ from Maven in several ways:

- Registry hostname/port and connector mappings.
- Docker login/token realm/challenge headers.
- Docker v2 manifests and multi-architecture manifest lists.
- Layer uploads/downloads and Range requests.
- Tag/digest identities.
- OCI artifact/media types.
- Reverse proxy paths/timeouts/body buffering.
- containerd, Kubernetes `imagePullSecrets`, and Helm OCI registry support.

### 10.1. Test Matrix

| Client/Flow | Test |
|---|---|
| Docker CLI | login, pull existing tag, push test tag, inspect digest |
| containerd/crictl | Pull image inside cluster/node runtime |
| Kubernetes | ImagePullSecret, rollout, and image digest verification |
| Helm OCI | login, push chart, pull/install chart |
| BuildKit | Build/push multi-layer image and cache behavior |
| OCI client | Artifact media type/manifest compatibility if used |

After upgrading, check connector/port mappings if using a dedicated Docker connector; registry URLs and reverse proxies do not necessarily match Maven repository URLs.

### 10.2. S3-Compatible Blob Stores

If upgrading to 3.87+, test upload/download/delete and multipart behavior with S3-compatible providers due to the AWS SDK v2 change. Test the object store from the Nexus process context, not just via CLI from another machine. Watch for provider errors, authentication signatures, timeouts, and throttling.

## 11. Identity, Certificates, and Security Integrations

Verify by principal type:

- Local user/password and User Tokens.
- Service account/token scope/expiration.
- LDAP bind, user/group search, and LDAPS certificates.
- SAML metadata, IdP certificates, assertion audience/claims.
- OIDC issuer/JWKS, redirect URIs, scopes, and claim mappings.
- Anonymous access policies.
- Realm ordering and fallback behavior.
- Role/privilege mappings and content selectors.

### 11.1. Role-Based Tests

| Principal | Read Hosted/Group | Publish Hosted | Admin API |
|---|---:|---:|---:|
| Consumer | Yes | No | No |
| CI publisher | As needed | Assigned repositories only | No |
| Auditor | Yes, within scope | No | Read-only per policy |
| Retention operator | As needed | No | Assigned cleanup/task scope |
| Nexus administrator | Per role | Yes | Yes |

Re-run negative tests to ensure the upgrade did not inadvertently widen permissions. Never grant `nx-admin` as a workaround for auth errors.

## 12. Validating UI, Tasks, and Monitoring Integrations

Nexus may change UI navigation, task names, API fields, or metric labels:

- Check One UI/Classic UI routes referenced in operator runbooks.
- Check that scheduled tasks exist, remain enabled, and retain their schedules.
- Check that custom tasks/plugins load and hold proper privileges.
- Check the Status API and writable status.
- Check the Metrics endpoint and `metrics-read` permissions.
- Check Prometheus/JMX/Support ZIP ingestion if used.
- Check alerts, dashboards, and SLO queries after Java/runtime changes.

Specifically, tasks or repair workflows may change display names/semantics across releases. Automation keyed on display names breaks easily; verify task types/IDs and target runtime APIs.

## 13. Post-Upgrade Validation Suite

### 13.1. Service-Level Smoke Tests

~~~bash
curl --fail --silent --show-error \
  "https://repo.example.com/service/rest/v1/status"
~~~

Check writable status per policy:

~~~bash
curl --fail --silent --show-error \
  "https://repo.example.com/service/rest/v1/status/writable"
~~~

HTTP 200 only proves the Nexus endpoint responds; it does not substitute for database, blob store, or client workflow tests.

### 13.2. Functional Matrix

| Flow | Expected Result | Evidence |
|---|---|---|
| Login/SSO | User authenticates accurately | Login event, principal identity |
| Browse repositories | Scoped list displays properly | API/UI output |
| Maven resolve | Downloads known-good dependency | Build log |
| Maven publish | Test artifact appears in Hosted | Component/asset record |
| npm install/publish | Install and publish succeed | npm output |
| Docker pull/push | Manifests/layers work | Digest and registry response |
| REST automation | Schema and authorization accurate | Contract test report |
| Proxy cache miss | Upstream fetch succeeds | Proxy logs/cached asset |
| TLS integrations | Trusted endpoint handshakes | Certificate chain check |
| Monitoring | Metrics/status populated | Dashboard/alert test |
| Backup task | Backup completes and restore-tests | Backup/restore record |

### 13.3. Repeatable Contract Tests

Tests should capture:

- Version/build recorded in test results.
- Endpoint/operation and test identity.
- Sanitized requests containing no credentials.
- Expected status/schema/semantic behavior.
- Dedicated test repositories and non-production artifact versions.
- Test data cleanup per policy.
- Logs, timestamps, and correlation/request IDs if available.

Never use destructive APIs or upload into production release Hosted repos for smoke tests.

## 14. Canary Rollout and Go/No-Go Criteria

After staging validation:

1. Select a low-risk group of clients/services.
2. Point the canary to the upgraded Nexus or new node per architecture.
3. Run a realistic round of build/download/upload/search operations.
4. Monitor auth failures, 4xx/5xx, latency, DB/storage, and proxy caches.
5. Expand consumer groups incrementally.
6. Complete rollout only after P0/P1 integrations pass and owners sign off.

### 14.1. Go Criteria

- Startup/health and database/blob stores are stable.
- Upgrade-required tasks completed.
- Critical plugins have compatibility evidence.
- API contract diffs reviewed and all P0 consumers pass.
- Auth/SSO/TLS/permissions pass.
- Key Maven/Gradle/npm/Docker/OCI flows pass.
- Backup/restore safety and rollback boundary confirmed.
- Monitoring/alerts operational.

### 14.2. No-Go Criteria

- P0 plugin fails to load or misbehaves.
- Production release CI publish/resolve fails.
- Docker/Kubernetes cannot pull currently deployed images.
- P0 API consumers receive 401/403/404 or fail schema parsing.
- Truststore causes upstream proxy/LDAP/SAML/S3 TLS failures.
- Search results inaccurate post-upgrade while repair/rebuild task has not completed.
- Database/blob store inconsistency or unverified backup recovery point.
- No tested rollback/recovery plan exists.

## 15. Rollback and Downgrade Limits

Rollback does not mean swapping the binary back to the older Nexus version. Upgrades may alter database schemas, H2 database formats, indexes, or state in backward-incompatible ways.

Before the maintenance window:

- Take an application-consistent backup per runbook.
- Save Nexus install/version, config, DB, blob stores, and node identity.
- Record API/plugin inventory and pre-upgrade OpenAPI spec.
- Retain the old deployment package/container image.
- Set a rollback decision deadline and owner.
- Determine whether database/blobs must be restored together instead of merely downgrading binaries.

If the target version has migrated the DB:

1. Do not start the old binary directly against an upgraded database unless Sonatype explicitly supports that downgrade path.
2. Stop rollout and preserve evidence.
3. Restore the database and blob stores from the same pre-upgrade recovery point if reverting to the old state.
4. Restore matching configs/node identity.
5. Verify old Nexus health and integration smoke tests.
6. Document that data generated after the backup may be lost per RPO.

If safe rollback is impossible, consider fixing forward on the target version per vendor guidance. Never manually reverse schemas or edit the database via SQL.

## 16. Post-Upgrade Troubleshooting

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Plugin fails to load | Java/API incompatibility, missing dependency | Startup logs, plugin compatibility matrix, vendor build |
| Plugin loads but endpoint fails | Internal SPI/API behavior changed | Contract tests, logs, and plugin source/vendor |
| REST client receives 404 | Endpoint absent/removed, context path, or URL encoding | Runtime OpenAPI, reverse proxy mapping |
| REST client receives 400 | Stricter request schema or URL parser | Parameter/body schema, RFC 3986 encoding |
| REST client receives 401 | Credential/token/realm/trust issue | Principal, token, auth realm, client config |
| REST client receives 403 | Effective privileges/content selectors changed | Role mapping and endpoint permissions |
| Search results missing/wrong | Upgrade threshold requires rebuilding repository search | Run Repair - Rebuild repository search per guidance |
| Maven/npm proxy TLS fails | New Java truststore missing CAs | Import/reconfigure CAs for target runtime |
| LDAP/SAML fails | Truststore or endpoint cert/metadata | Trust chain, IdP/LDAP config, and clock |
| Docker pull fails | Connector/port/realm/manifest behavior | Registry challenges, proxy/ingress, and client logs |
| S3 upload fails after 3.87 | AWS SDK v2 incompatible with provider | S3-compatible API, signatures, multipart, and provider logs |
| PostgreSQL upgrade error | Missing `pg_trgm`, wrong DB owner, or unsupported version | PostgreSQL requirements and database logs |
| Workflow publish fails | Credential scope/server endpoint/policy | Client config, role, Hosted URL, and deployment policy |
| Metrics dashboard missing series | Java/JVM metric names/labels changed | Compare metrics before/after and update dashboards |

## 17. Hands-On Exercise: Validating Compatibility After Upgrading Nexus

**Context:** An organization upgrades Nexus from a 3.8x release to self-hosted target 3.98.x. The deployment uses PostgreSQL, an S3-compatible blob store, Maven/npm/Docker repositories, LDAP, and two community plugins. CI includes GitHub Actions, Jenkins, and a Python script calling the REST API.

### Task A — Inventory and Upgrade Thresholds

1. Record source/target versions/builds/editions and database type.
2. Identify thresholds crossed: 3.85 search rebuild, 3.87 Java 21/truststore/AWS SDK, and any others along the path.
3. List plugins, API consumers, client versions, and owners.
4. Save pre-upgrade OpenAPI spec and plugin inventory.
5. Assess community plugin support and replacement plans.

### Task B — Staging Upgrade

1. Restore backups into staging matching DB/blob architecture.
2. Execute the upgrade procedure and required tasks.
3. Inspect startup logs, database migrations, and blob stores.
4. Reconfigure truststore/runtime CAs if needed.
5. Verify PostgreSQL `pg_trgm` and S3-compatible storage.
6. Save post-upgrade OpenAPI spec and run semantic diff.

### Task C — Integration Validation

1. Test plugin loading and key functions.
2. Test REST consumers by endpoint/role.
3. Test Maven/Gradle resolution and publishing.
4. Test npm install/publish.
5. Test Docker login/pull/push and Kubernetes pulls.
6. Test LDAP/SSO/TLS, monitoring, backup, and cleanup tasks.
7. Record test evidence and classify P0/P1/P2.

### Task D — Canary and Go/No-Go

1. Shift one CI consumer group to the target.
2. Run build/release tests and monitor latency/errors/auth.
3. Confirm search rebuild completed.
4. Verify all P0/P1 checks pass.
5. Rehearse rollback using the pre-upgrade snapshot in staging.
6. Compile a go/no-go report for the change authority.

### Deliverables

| Evidence | Contents |
|---|---|
| Compatibility inventory | Plugins/APIs/clients/owners/criticality |
| Upgrade threshold matrix | Migration steps and version milestones |
| OpenAPI diff | Path/schema/security changes |
| Plugin validation | Load status, functional tests, and support evidence |
| Client test report | Maven/Gradle/npm/Docker/REST |
| Identity/TLS report | LDAP/SSO/tokens/truststore |
| Canary report | Builds, publishes, latency, and errors |
| Rollback rehearsal | Restore point, duration, test results |
| Go/no-go decision | Owners, risks, and exceptions |

**Passing Criteria:** all critical integrations inventoried; plugins/APIs/clients have compatibility evidence; P0/P1 tests pass in staging/canary; breaking changes and upgrade tasks addressed; rollback rehearsed or forward recovery approved.

## 18. Production Checklist

- [ ] Source/target Nexus versions, build, edition, and database recorded.
- [ ] Upgrade path and release notes read for every threshold.
- [ ] Pre-upgrade backup/restore point verified.
- [ ] Plugins/community plugins/custom extensions inventoried with owners.
- [ ] P0/P1 plugins have compatibility evidence or replacement plans.
- [ ] Java runtime, bundled JVM, and custom truststores checked.
- [ ] PostgreSQL version, owner privilege, and `pg_trgm` verified.
- [ ] S3-compatible provider tested with AWS SDK v2 if crossing 3.87+.
- [ ] Required repair/rebuild search tasks completed.
- [ ] Before/after runtime OpenAPI specs saved and semantic diff reviewed.
- [ ] P0 API consumers passed contract/authorization tests.
- [ ] URL parsing, reverse proxy, and context paths tested from CI network.
- [ ] Maven/Gradle/npm/Python/NuGet clients tested within active scope.
- [ ] Docker/OCI/Helm/containerd/Kubernetes flows tested if used.
- [ ] LDAP/SAML/OIDC/service tokens and TLS trust verified.
- [ ] Monitoring/metrics/task/backup/cleanup integrations operational.
- [ ] Canary tests pass with error rates/latency within thresholds.
- [ ] No unapproved P0/P1 blockers remain.
- [ ] Rollback boundary and data-loss/RPO approved.
- [ ] Test logs, OpenAPI diff, and go/no-go record archived.

## 19. Official References

1. [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): self-hosted upgrade procedure and known issue guidance.
2. [Sonatype — Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): thresholds and mandatory upgrade steps.
3. [Sonatype — 2026 Self-Hosted Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html): release highlights, known issues, and upgrade guidance.
4. [Sonatype — System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): Java, PostgreSQL, `pg_trgm`, storage, and compatibility requirements.
5. [Sonatype — Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled Java 21 from 3.87 and external JVM/truststore.
6. [Sonatype — Upgrading to 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html): OrientDB/H2 migration and Java transition.
7. [Sonatype — Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html): supported/sunset versions and community plugin caveats.
8. [Sonatype — Upgrade from Nexus Repository 2](https://help.sonatype.com/en/upgrade-from-nexus-repository-2.html): Upgrade Wizard scope and restrictions.
9. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): runtime operation/schema cross-reference.
10. [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): semantic API contract model.

**Takeaway:** A functioning UI does not prove plugins, APIs, or CI clients are compatible. Inventory before upgrading, read all upgrade thresholds and known issues, save before/after runtime OpenAPI specs, verify Java/truststore, database, and blob stores, and run contract/functional tests for every P0/P1 integration. Expand traffic only once plugins, authentication, Maven/Gradle/npm/Docker/REST workflows, and monitoring pass; maintain restorable backups and a clear rollback boundary, and never arbitrarily downgrade binaries after a database migration.
