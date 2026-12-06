# Verifying Login, Artifact Downloads, and Publishing After Recovery

> **Chapter:** Backup and Recovery  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts across build and release pipelines; covering hosted/proxy/group repositories, Maven, npm, Docker registries, retention, access permissions, CI/CD, backups, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Build a layered post-restore verification suite: database, blob stores, configuration, identities, and consumer endpoints.
2. Confirm administrative accounts, LDAP/SSO accounts, and service accounts can log in with the right permissions.
3. Check online repositories, download artifacts from hosted/group/proxy, and publish a canary to hosted.
4. Compare checksums before/after recovery to confirm content remained unaltered.
5. Distinguish metadata/database errors from blob store, TLS, authentication, authorization, and routing issues.
6. Understand verification differences between H2 and PostgreSQL deployments, as well as the impact of node IDs.
7. Create an acceptance matrix, retain evidence, and reopen production traffic only after critical gates pass.

## 1. Purpose of Post-Recovery Verification

Seeing the Nexus UI start up proves only that the application launched. It does not prove consumers can fetch the right artifacts, publishers can write new content, or the database and blob stores are consistent.

Post-restore verification must answer five questions:

1. **Control plane:** Did Nexus start, and did the database and required configuration load properly?
2. **Identity:** Can admins, external realm users, and service accounts authenticate?
3. **Authorization:** Can each identity read/write only its assigned repositories and actions?
4. **Content integrity:** Do components, assets, and bytes exist, download cleanly, and match checksums?
5. **Operational path:** Do real clients connecting via DNS, TLS, reverse proxies, groups/proxies, and publish endpoints succeed?

~~~mermaid
flowchart TD
    A["Restore complete in recovery environment"] --> B["Startup + DB/blob consistency"]
    B --> C{"Repositories Online?"}
    C -->|No| X["Hold traffic; investigate storage/database"]
    C -->|Yes| D["Admin + LDAP/SSO + service-account login"]
    D --> E["Authorization positive/negative tests"]
    E --> F["Download hosted/group/proxy artifacts"]
    F --> G["Checksum and metadata comparison"]
    G --> H["Publish unique canary to hosted"]
    H --> I["Readback through consumer endpoint"]
    I --> J{"All acceptance gates pass?"}
    J -->|No| X
    J -->|Yes| K["Owner approval and controlled traffic restoration"]
~~~

Execute write-based verification steps in an isolated recovery environment or within an approved change window. Never use existing production packages/versions as canaries and never overwrite real artifacts.

## 2. Before Testing: Confirm the Recovery Point

You must know exactly which backup was restored before interpreting results.

Collect:
- Nexus version, edition, and build number pre/post-recovery.
- Database type: PostgreSQL or H2; external database/provider if applicable.
- Blob store names, storage types (file/object storage), and mount locations.
- Database and blob store snapshot/backup timestamps.
- Data directory, application directory, and restored configuration.
- Node ID from `$data-dir/keystores/node/`.
- Target RPO/RTO, selected recovery point, and potential data loss window.
- Repository list, formats, owners, and expected statuses.
- Pre-incident digests/sample manifests if available.

Sonatype requires backing up the database and repository data/blob stores close together in time to minimize skew. The database holds references to blobs; if the two sources fall out of sync, components may have metadata without content, or blobs may exist without database records.

### 2.1. Confirm the Node ID

Each Nexus instance has its own unique node ID. Sonatype instructs preserving node ID files in:

~~~text
$data-dir/keystores/node/
~~~

The node ID must remain in the right location before starting up after restore/migration so features like blob storage metrics and Nexus Firewall reports continue functioning per product guidance.

Verify:
1. The node ID directory was restored from the right backup.
2. Files exist with read permissions suitable for the user running Nexus.
3. Do not generate/delete/swap node IDs to troubleshoot an unidentified repository issue.
4. If restoring to another host/node, follow Sonatype runbooks for topology and node identity.

A valid node ID does not replace DB/blob consistency checks; it is one part of the verification suite.

## 3. Database and Blob Stores Must Share a Recovery Point

Backup/restore procedures depend on the database:

| Component | PostgreSQL-Backed Deployment | H2-Backed Deployment |
| --- | --- | --- |
| Database | Use PostgreSQL-native backup/PITR or supported infrastructure mechanisms | Back up database per Sonatype-guided H2 procedures |
| Blob store | Back up file/object storage matching the database recovery point | Back up matching blob stores at the same time as the database backup |
| Application/data config | Restore configuration, data directory, and required secrets | Restore configuration, data directory, and data per guidance |
| Node ID | Preserve in exact location | Preserve in exact location |
| Consistency | DB and blob stores must be near the same timestamp | Never mix DB files from different timestamps; restore matching blob stores |

### 3.1. PostgreSQL

For PostgreSQL-backed deployments, use PostgreSQL-native backup/restore procedures or backup capabilities supported by the infrastructure provider. Verify the database recovered to the exact recovery point and Nexus connects using the corresponding configuration/secrets.

Do not pair an old database dump with a newer blob store or vice versa without a Sonatype-supported reconciliation plan. If using PITR, record the target timestamp, WAL/archive status, and post-restore database check results.

### 3.2. H2

For H2, Sonatype provides offline backup guidance while Nexus is stopped: stop the service, back up all of `$data-dir/db`, configuration, and matching blob stores, storing them in one backup set.

The `Admin - Backup H2 Database` task can create an export; while the task runs, database write access is temporarily suspended. Schedule appropriately to minimize consumer impact.

When restoring H2:
- Stop Nexus before replacing database files per corresponding procedure.
- Use all database files from a single point in time; never mix stray files.
- Restore blob stores from the exact backup timestamp.
- Place node ID files back in `$data-dir/keystores/node/` before starting.
- Start up and verify startup/logs along with consistency.

### 3.3. If Database and Blob Stores Diverge

Nexus stores artifacts across multiple layers: binaries in storage, metadata files alongside binaries, and rows in the database. Unsynchronized restores can create skew across layers.

Starting in Nexus Repository 3.84.0, data repair tasks were renamed in the UI:

| Old Name | New Name from 3.84.0 |
| --- | --- |
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |

These tasks create and execute reconciliation plans scoped by appropriate blob stores/repositories/time ranges. Use them strictly per Sonatype guidance and deployment runbooks/support; do not run repair arbitrarily in production as trial-and-error. Repair does not substitute for proper backups and cannot guarantee recovering all lost data.

## 4. Verifying Startup and Repository Status

After startup:

1. Confirm the service/process is not in a restart loop.
2. Log into the UI via the expected hostname.
3. Open **Administration → Repository → Repositories**.
4. Inspect each repository's status, expecting `Online`.
5. Verify blob store/repository mappings and storage mounts.
6. Check required tasks and their `completed`/`failed` statuses.
7. Read `$data-dir/log/nexus.log` around startup time.

Scan logs for `FATAL`, `ERROR`, and `WARN` messages related to database corruption, failed migrations, blob stores, filesystems, authentication, repository initialization, or components failing to initialize. Minor unrelated warnings may not block the service, but must be logged and evaluated.

### 4.1. Status Endpoints

Version-appropriate status endpoints can be queried:

~~~bash
curl --fail --silent --show-error --max-time 5 \
  https://nexus.example.com/service/rest/v1/status

curl --fail --silent --show-error --max-time 5 \
  https://nexus.example.com/service/rest/v1/status/writable
~~~

`/status` checks read readiness; `/status/writable` checks read/write readiness. These two checks do not replace inspecting individual repositories. When an environment is intentionally kept read-only during recovery, record that state in the change ticket and do not treat write probe failures as unexpected errors.

## 5. Verifying Administrative Login

Admin login is a mandatory gate, though insufficient on its own.

Check:
1. Primary admin account can log into the UI via the official hostname.
2. Credentials are stored in the secret manager/password vault per policy.
3. Admin roles/privileges are intact and were not unintentionally reset.
4. Break-glass or backup admin accounts, if mandated by organizational policy, still work.
5. Admins can view repositories, statuses, tasks, and logs needed for operations.
6. Log out and log back in to avoid relying on stale cached sessions.

Do not use admin password reset instructions as a routine test step. If admin access is lost, execute a separate credential recovery procedure with backups, approvals, and database/version-specific guidance.

## 6. Verifying LDAP/SSO and Regular Users

If Nexus integrates with external security realms, confirm realm configs and external dependencies remain functional post-restore.

Minimum tests:

| Identity | Test | Expected Outcome |
| --- | --- | --- |
| LDAP/SSO developer | Log into UI or supported client | Authentication succeeds and user/group mapping matches |
| Repository reader | Browse/read assigned repository | Read succeeds |
| Publisher | Publish to assigned hosted repo | Write allowed only within scope |
| Unauthorized user | Attempt read/write outside scope | Denied |
| Disabled/revoked user | Log in or call API | Old permissions no longer usable per policy |

Check user/group mappings, nested roles/direct grants if used, LDAP connection/bind/search, and realm order. A user being able to log in does not prove read/write permissions are accurate.

Do not substitute admin credentials for an LDAP user during testing; doing so hides external realm or role mapping failures.

## 7. Verifying CI/CD Service Accounts

Service accounts typically connect Nexus to build pipelines. Post-restore, clients may fail even if the admin UI works.

For each account:
- Verify usernames/tokens/API keys or auth mechanisms remain valid.
- Verify realm/token flows match clients (Maven, npm, Docker, NuGet...).
- Verify read permissions on groups/proxies required for dependency resolution.
- Verify publish permissions exist strictly on target hosted repositories.
- Check secret injection, certificate trust, and endpoint URLs on CI runners.
- Run a small test build using the exact pipeline client/runtime.

Never print credentials into logs to prove login. Record the identity used, repository URL, client version, HTTP/result summary, and correlation ID if present.

### 7.1. Separating Read and Publish Tests

Read-only identities must download dependencies without being able to publish. Publisher identities must publish to the right hosted repo without writing to out-of-scope repositories.

Positive/negative tests:

| Identity | Operation | Expected Outcome |
| --- | --- | --- |
| CI consumer | Resolve Maven/npm dependencies via group | Succeeds |
| CI consumer | Publish to hosted | Denied |
| CI publisher | Publish canary to assigned hosted | Succeeds |
| CI publisher | Publish to another hosted repo | Denied |
| Developer reader | Download authorized release | Succeeds |
| Unauthorized user | Read private repository | Denied |

## 8. Verifying Downloads from Hosted, Group, and Proxy Repositories

Downloads must be tested across all three repository types because each represents a distinct data path:

- **Hosted:** verifies internal artifacts recovered from blob stores and the database.
- **Group:** verifies members, routing, metadata, and consumer permissions post-restore.
- **Proxy:** verifies cached components download cleanly; if testing cache misses, verifies upstream/TLS/DNS/networking remain functional.

### 8.1. Selecting Test Artifacts

Select a representative artifact set prior to restore:

| Type | Example | Checks |
| --- | --- | --- |
| Maven release | POM + JAR + sources/classifiers if present | Coordinates, asset list, and SHA-256 |
| npm package | Package tarball and metadata | Version, integrity, download |
| Docker image | Manifest, config, and layers | Pull by tag/digest, inspect digest |
| Raw bundle | Versioned archive | Path, size, checksum/signature |

Prefer artifacts whose checksums/digests were saved in pre-incident release manifests or backup validation reports. Do not rely solely on hashes computed post-restore without an independent reference value.

### 8.2. Testing Downloads via Hosted and Group

Maven example:

~~~bash
mvn -B -U dependency:get \
  -Dartifact=org.example:payments-api:2.8.1 \
  -DremoteRepositories=nexus-hosted::default::https://nexus.example.com/repository/maven-releases/

mvn -B -U dependency:get \
  -Dartifact=org.example:payments-api:2.8.1 \
  -DremoteRepositories=nexus-group::default::https://nexus.example.com/repository/maven-public/
~~~

In actual tests, configure credentials/TLS via protected Maven settings. Run in a clean workspace to avoid false passes served from a local repository cache without hitting Nexus.

npm example:

~~~bash
npm view @example/health-probe version \
  --registry=https://nexus.example.com/repository/npm-all/
~~~

Pick a known probe version and download its tarball to verify integrity. Test the group endpoint rather than merely opening files in a browser.

### 8.3. Testing Proxy Caches

For an already cached component, verify proxy download. To test a cache miss, use a valid test coordinate not yet cached that is allowed to be fetched from upstream; confirm Nexus can reach the remote.

Do not purge production caches just to force a cache miss during acceptance. Use a lab repository or dedicated test fixture. If upstream is unavailable, clearly record that the proxy path has not been verified end-to-end.

## 9. Verifying Publishing After Recovery

Uploads must be tested with a **unique canary artifact**, without overwriting existing versions/paths.

Procedure:

1. Choose a test hosted repository or approved test namespace/package.
2. Create a unique version/path tied to the recovery test ID.
3. Compute the file's SHA-256 before uploading.
4. Publish using a least-privilege service account.
5. Confirm the client reports upload success.
6. Search for the component/asset via UI or Search API.
7. Download back via the hosted URL and via the group URL if groups serve consumers.
8. Compute post-download SHA-256 and compare with pre-upload value.
9. Confirm a read-only consumer can download; confirm the read-only identity cannot publish.
10. Document the canary and clean it up per policy after acceptance finishes, if permitted.

Raw hosted example to verify bytes:

~~~bash
printf 'nexus-restore-canary-2026-11-30\n' > restore-canary.txt
sha256sum restore-canary.txt

curl --fail --silent --show-error \
  --user "$NEXUS_PUBLISH_USER:$NEXUS_PUBLISH_PASSWORD" \
  --upload-file restore-canary.txt \
  https://nexus.example.com/repository/raw-restore-test/restore-check-2026-11-30/restore-canary.txt

curl --fail --silent --show-error \
  --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" \
  --output restore-canary.downloaded.txt \
  https://nexus.example.com/repository/raw-restore-test/restore-check-2026-11-30/restore-canary.txt

sha256sum restore-canary.downloaded.txt
~~~

This example requires a pre-created Raw hosted repository and a properly privileged service account. In actual acceptance, use unique test IDs; never overwrite the same path across reruns.

### 9.1. Do Not Rely Only on HTTP Success

HTTP 200/201 or client success confirms only that the protocol request was accepted. You must also verify:

- The component and assets appear in the right repository.
- Asset counts match the manifest.
- Sizes and SHA-256 checksums match.
- Downloads through consumer endpoints succeed.
- Package clients can parse metadata and install/resolve.
- Existing release versions and permissions were not unexpectedly altered.

## 10. Comparing Checksums and Data Pre/Post-Restore

For critical artifacts, fetch files post-restore, compute checksums, and compare against pre-restore references.

~~~bash
sha256sum payments-api-2.8.1.jar
~~~

On PowerShell:

~~~powershell
Get-FileHash .\payments-api-2.8.1.jar -Algorithm SHA256
~~~

Build a comparison manifest:

| Artifact | Pre-Restore SHA-256 | Post-Restore SHA-256 | Result |
| --- | --- | --- | --- |
| `payments-api-2.8.1.jar` | `a1...` | `a1...` | PASS |
| `payments-api-2.8.1.pom` | `b2...` | `b2...` | PASS |
| `base-image` manifest digest | `sha256:c3...` | `sha256:c3...` | PASS |

Hashes must be compared against values stored independently prior to the incident or signed release manifests. Hashing the same post-restore file twice provides no independent comparison.

For OCI images, compare manifest/config/layer digests per registry semantics. The hash of an exported tar file does not necessarily equal the image's manifest digest inside the registry.

## 11. Verifying Proxy Metadata and Upstreams

Restores must also inspect proxy repositories:

1. Proxy repository displays `Online`.
2. Existing cached components download cleanly.
3. Cache misses to upstream succeed if required by acceptance.
4. Upstream TLS certificates, DNS, outbound proxies, and credentials remain accurate.
5. Negative caches or metadata caches do not skew test results.
6. Groups containing proxy members resolve cleanly via consumer endpoints.

If upstream is temporarily unavailable, you may confirm cached downloads, yet must not conclude the entire proxy path is ready for new components. Document this limitation in the recovery report.

## 12. Checking Repositories, Tasks, and Metadata

Beyond logins and file downloads, check operational structure:

- Repository list and recipes/formats are accurate.
- Repository status is `Online` and blob store mappings are exact.
- Group memberships, member ordering, and URL paths are correct.
- Routing/reverse proxies/connectors/ports are accurate.
- Cleanup, backup, repair, and scheduled tasks have proper configs/schedules.
- Certificates, truststores, realms, LDAP/SSO integrations, and token flows work.
- Repository permissions and anonymous access were not loosened.
- Search API returns downloadable components/assets.

Do not run cleanup, repair, or compaction merely to prove tasks can run. Inspect configs and states; execute data-modifying operations only within an approved recovery plan.

## 13. Networking, TLS, and Reverse Proxies

A consumer might log in directly on the Nexus host yet fail over the published hostname due to proxies or certificates.

Verify from the actual consumer network zone:

1. DNS resolves the hostname to the expected endpoint.
2. TLS certificate has matching SANs, is unexpired, and has a trusted chain.
3. Reverse proxy preserves `Authorization`, `WWW-Authenticate`, `Host`, and required paths.
4. Request body size limits/timeouts accommodate large artifacts.
5. Redirect/download URLs point to consumer-reachable hostnames.
6. Docker bearer challenge/token endpoints are reachable if using a Docker registry.
7. CI runners have the right truststores/CAs—not just an admin workstation browser.

Never pass `curl -k` or disable hostname verification to mark TLS as passing.

## 14. Acceptance Matrix and Reopening Criteria

Use a comprehensive matrix to avoid missing a layer:

| Group | Test | Passing Requirement |
| --- | --- | --- |
| Startup | Nexus service, logs, status endpoints | Service stable; no unresolved critical errors |
| Database | Connectivity, migration/schema, and integrity per guidance | No unresolved DB/corruption errors |
| Blob store | Mounts, mappings, access, consistency | Blob stores online and accessible |
| Node ID | Files in place and valid node identity | Preserved per backup plan |
| Repositories | All expected repositories | `Online` |
| Admin | Primary + break-glass if applicable | Login and admin operations succeed |
| External users | Regular LDAP/SSO users | Login and group mappings succeed |
| Service accounts | CI reader/publisher | Auth and permissions accurate |
| Hosted download | Internal artifacts | Downloads and checksums pass |
| Group download | Consumer endpoints | Resolve/download with real clients |
| Proxy cache | Cached components | Downloads pass |
| Proxy upstream | Cache miss test if required | Upstream fetch passes or limitation documented |
| Publish | Canary to hosted | Upload, search, readback, checksums pass |
| Authorization | Negative tests | Out-of-scope operations denied |
| TLS/network | DNS, certificates, reverse proxy | Consumer path passes |
| Logs/tasks | Nexus logs, task statuses, warning review | No critical errors without mitigation |

### 14.1. Go/No-Go

Consider reopening production traffic only when:

- DB and blob stores share a consistent recovery point or discrepancies were repaired per guidance.
- Repositories needed by consumers are online.
- Admins and critical identities can log in.
- Read/write permissions match scopes.
- Critical artifact downloads match reference checksums/digests.
- Canary publish and readback succeed in hosted test.
- Group endpoints work with real clients.
- Logs have no unexplained critical errors.
- DNS/TLS/reverse proxy and monitoring are verified.
- Service owner and incident/recovery commander approve go/no-go.

If only the read path passes while the write path fails, you may keep read-only mode if permitted by the business continuity plan; never reopen publisher traffic based solely on `/status` returning 200.

## 15. Post-Restore Troubleshooting

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Cannot log into UI | Missing admin credential, realm, or config | Check user state, realms, startup logs, and backup config |
| Admin logs in, LDAP user fails | Different LDAP URL/bind/group mapping or trust | Check external connectivity, realm config, and certificates |
| Service account 401 | Wrong token/password/realm/client config | Verify credential rotation and auth flows |
| Service account 403 | Role/group mapping or privileges improperly restored | Compare repository/action grants |
| Repository offline | Wrong blob store mount, database mapping, or config | Check logs, storage paths, and DB refs |
| Component visible but download 404/5xx | Missing blob, permissions, or path/proxy error | Check assets, blob stores, and request logs |
| Download succeeds but checksum differs | Blob corruption, wrong backup point, or different artifact version | Quarantine artifact, compare pre-restore manifest and DB/storage consistency |
| Post-restore publish fails | Write readiness, storage/quota, permissions, or reverse proxy | Test canary, writable status, and upload logs |
| Group misses hosted artifact | Member config/order or group metadata/cache | Inspect group and test hosted directly |
| Proxy cache hit works but cache miss fails | Upstream DNS/TLS/credentials/networking | Test remote storage from Nexus server |
| Metrics/Firewall reports missing post-migration | Node ID not properly restored | Check `$data-dir/keystores/node/` per docs |
| Duplicate/partial assets | Pre-incident upload only partially completed | Cross-check asset list/manifest; never blindly redeploy |
| DB/blob mismatch | Backups taken at different times | Halt changes, consult data repair plan and Sonatype Support |

### 15.1. When Inconsistency Is Detected

1. Keep the instance safe; consider read-only/traffic isolation per incident plan.
2. Record repository, component, asset ID/path, logs, and timestamps.
3. Never delete blobs manually or edit the database directly.
4. Compare database backup, blob snapshot, and metadata file timestamps.
5. Determine the recovery point and scope of skew.
6. Use `Repair - Data Repair Plan`/`Execute Data Repair Plan` per version and Sonatype guidance, or contact Support for database corruption.
7. Re-run download/checksum and client tests after repair.

## 16. Practice Lab: Post-Recovery Nexus Acceptance

**Context:** A Nexus lab has been restored from backup. It has Maven hosted/group, Maven proxy, npm hosted/group, and a Docker registry. The Platform team must sign off on an acceptance record before reopening pipelines.

### Task A — Confirm Recovery Foundation
1. Record Nexus version/edition, database type, and backup timestamps.
2. Confirm DB/blob store recovery points are nearly synchronized.
3. Inspect the node ID directory.
4. Check startup logs and repository statuses.
5. Record any incomplete tasks/checks.

### Task B — Authentication and Authorization
1. Log in as admin.
2. Log in as an LDAP/SSO developer.
3. Run tests for CI reader and publisher.
4. Confirm read-only identities cannot publish.
5. Confirm publishers cannot write outside their hosted scope.
6. Check anonymous access per policy.

### Task C — Downloads and Integrity
1. Pick a Maven release with a pre-restore SHA-256.
2. Download directly from Maven hosted.
3. Download the same version via Maven group using a clean workspace.
4. Download an npm package via npm group.
5. Pull a Docker image by digest.
6. Compare checksums/digests against baselines.

### Task D — Upload/Readback
1. Create a unique canary package/version or Raw path.
2. Publish with a dedicated service account.
3. Search for the asset/component post-publish.
4. Download back using a reader account.
5. Compare pre/post SHA-256.
6. Record results and clean up the canary per lab policy.

### Task E — Proxy and Consumer Paths
1. Download a cached component.
2. Test a cache miss to an upstream test fixture if required by scope.
3. Check DNS/TLS/reverse proxy from the runner.
4. Run Maven/npm/Docker tests using real client versions.
5. Monitor `nexus.log`, `request.log`, and task logs.

### Acceptance Record

| Field | Data to Record |
| --- | --- |
| Restore ID | Change/incident ID |
| Nexus version/edition | Version and build number |
| Database | DB type, backup/PITR timestamp |
| Blob stores | Names, storage types, snapshot timestamps |
| Node ID | Backup location and verification |
| Repository state | Expected/Online/exceptions |
| Authentication | Admin, LDAP/SSO, service accounts |
| Authorization | Positive/negative tests |
| Downloads | Hosted/group/proxy and client versions |
| Integrity | Pre/post SHA-256 or OCI digests |
| Publish | Canary ID, hosted target, result |
| Readback | Search, download, and checksum |
| Network/TLS | DNS, SANs, trust chain, reverse proxy |
| Logs | Reviewed startup warnings/errors |
| Data repair | Tasks/plans/results if applicable |
| Go/no-go | Owner, approval, limitations, and timestamp |

### Self-Assessment Questions
1. Why does Nexus UI starting up not prove data recovered completely?
2. What timing relationship must database and blob store backups satisfy?
3. Where is the node ID stored and what functions does it support?
4. How does H2 offline backup differ from PostgreSQL-native backup?
5. Why must admin, LDAP users, and service accounts be tested separately?
6. How do you distinguish authentication success from authorization success?
7. Why download the same artifact from both hosted and group?
8. Why is a clean workspace important when testing Maven downloads?
9. What verification steps must follow HTTP success for an upload canary?
10. Where must reference checksums come from to provide independent value?
11. How did data repair task names change starting in Nexus 3.84.0?
12. What go/no-go conditions must pass before reopening publisher traffic?

## 17. Key Takeaways

- **A restore is technically complete only once identities, repositories, content, and consumer workflows are verified.** Green UIs or status endpoints are insufficient.
- Database and blob stores must be backed up/restored at near-simultaneous recovery points; if skewed, metadata and binaries can become inconsistent.
- Preserve the node ID in `$data-dir/keystores/node/` prior to startup per Sonatype guidance.
- H2 and PostgreSQL have distinct backup/restore procedures; for H2, use all database files from the same timestamp and matching blob stores.
- Starting in Nexus 3.84.0, data repair tasks have new names; use `Repair - Data Repair Plan` and `Execute Data Repair Plan` per version guidance.
- Test admin, LDAP/SSO, and service accounts separately; verify both positive and negative authorization.
- Test downloads from hosted, group, and proxy; use real package clients and clean workspaces/caches.
- Publish a canary with a unique version/path to hosted, search, read back, and compare pre/post SHA-256/digests.
- Inspect startup logs, verify repositories `Online`, DNS/TLS/reverse proxies, storage, and upstreams before go/no-go.
- Never edit DB/blobs directly or run repair/cleanup arbitrarily; preserve evidence and consult Sonatype Support for corruption/inconsistencies.

## References

- [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html)
- [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)
- [Sonatype — Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html)
- [Sonatype — Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html)
- [Sonatype — Upgrade Nexus Repository: Post-Upgrade Validation](https://help.sonatype.com/en/upgrade-nexus-repository.html)
- [Sonatype — Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html)
- [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html)
