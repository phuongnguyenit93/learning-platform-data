# Verifying Functionality After an Upgrade or Restore

After upgrading or restoring Sonatype Nexus Repository, seeing the process start up only confirms part of the system's health. Repositories may be unreachable, blob stores may not be properly attached, user permissions may have shifted, proxies may fail to reach upstream, or artifacts may be missing even though the admin UI opens.

Before reopening full build and release traffic, operations teams need a repeatable verification workflow. This workflow validates everything from the service layer, repositories, database, and blob stores through live Maven, npm, Docker, and CI/CD account operations. Following a backup restore, it must also verify consistency between metadata and artifact payloads.

This lesson applies to self-hosted Nexus Repository 3. Some Status API paths, repair tasks, and administration screens vary across versions; verify against your running version before automating.

After this lesson, learners can:

- Build a post-upgrade and post-restore verification checklist.
- Use the Status API appropriately and understand the limits of health checks.
- Verify repositories, blob stores, databases, access permissions, and upstream connectivity.
- Run upload/download smoke tests with Maven, npm, and Docker.
- Verify artifact integrity via file sizes and checksums.
- Distinguish configuration issues from scenarios requiring data repair.
- Decide when to reopen traffic and record acceptance evidence.

## 1. Verification scope and completion criteria

Upgrades and restores have different triggers, yet both must prove the service works properly with existing data.

- **Post-upgrade:** confirm the new version boots cleanly, migrations succeed without errors, repositories and client integrations continue working, and pre-upgrade artifacts remain accessible.
- **Post-restore:** confirm database, blob stores, and configuration were restored from aligned timestamps; components, assets, permissions, and read/write operations meet RPO/RTO.
- **Post-failover or node replacement:** confirm healthy nodes serve requests, failed nodes are drained from traffic, shared data remains readable/writable, and returning nodes introduce no inconsistencies.

Structure verification in layers:

| Layer | Question to answer | Evidence |
|---|---|---|
| Process and API | Has Nexus started and can it accept requests? | Startup logs, HTTP status, Status API |
| Repository | Are required hosted, proxy, and group repositories in the right state? | Repository status, configuration, and URLs |
| Storage and database | Can Nexus read/write metadata and blobs? | Health checks, storage metrics, upload/download tests |
| Authentication and authorization | Do users and service accounts retain intended permissions? | Logins and operations using test accounts |
| Artifact integrity | Do old and new artifacts have intact content? | File downloads, sizes, SHA-256/checksums |
| Client integration | Can live pipelines resolve, pull, and publish? | Maven/npm/Docker smoke tests |
| Operations | Are tasks, logs, alerts, backups, and HA working? | Task history, logs, monitoring, failover tests |

Reopen traffic only once mandatory checks commensurate with service criticality pass and any remaining discrepancies have assigned owners and remediation deadlines.

## 2. Verify Nexus completed startup

### 2.1. Read post-startup logs

Start with logs from the exact instance or node just upgraded/restored. On self-hosted installations, the main log typically lives at:

~~~text
$NEXUS_DATA/log/nexus.log
~~~

Inspect messages immediately following service start, particularly lines covering:

- Database connections, schema migrations, and migration failures.
- Blob store initialization and filesystem or object storage permissions.
- Repository initialization and repository configuration.
- TLS, keystores, truststores, reverse proxies, and connectors.
- Plugins, capabilities, task scheduler, and extensions.
- `FATAL`, `ERROR`, and `WARN` entries directly tied to critical components.

Messages such as `Started Jetty Server` and `Started Sonatype Nexus Repository` indicate startup completed, but they do not replace functional checks. An instance can open its HTTP port while repositories or backend storage still have issues.

For HA deployments, collect logs from every node. Never read only the first node's logs and assume the entire cluster is healthy.

### 2.2. Use the Status API

Nexus Repository exposes endpoints to check instance status. Query through the hostname/port used by monitoring or load balancers, and query individual nodes directly when isolating faults.

**Read status:**

~~~bash
curl -i http://localhost:8081/service/rest/v1/status
~~~

This endpoint checks whether the instance can serve read requests. HTTP 200 indicates ready to serve reads; HTTP 503 indicates not ready.

**Writable status:**

~~~bash
curl -i http://localhost:8081/service/rest/v1/status/writable
~~~

This endpoint checks read and write availability—meaning the instance is not in read-only mode. HTTP 200 indicates readable/writable; HTTP 503 indicates this condition is not met.

**System status checks:**

~~~bash
curl -i http://localhost:8081/service/rest/v1/status/check
~~~

Starting with Nexus Repository 3.81, the Check endpoint uses `/service/rest/v1/status/check`. Earlier versions prior to 3.81 used `/service/metrics/healthcheck`. The response lists system status check results matching Settings → Support → Metric Health (or Status in the Classic UI).

Understand the limits of these endpoints:

- They report internal status visible to Nexus, not full hardware or infrastructure health.
- Status and Writable do not prove an external database or blob store meets latency, capacity, and throughput requirements under production load.
- An HTTP 200 does not confirm clients can access a specific repository, that artifacts exist, or that proxy upstreams work.
- The Check endpoint provides additional system checks, yet database, storage, and client flows still require dedicated monitoring and verification.

Never rely on a single endpoint to decide when to reopen production traffic. Combine the Status API with repository status, logs, storage monitoring, and smoke tests.

## 3. Check repositories and blob stores

### 3.1. Confirm repository status

Log into the Nexus UI with an admin account and open **Administration → Repository → Repositories** (menu location may differ between the modern UI and Classic UI).

Check each critical repository:

- Name and format match pre-upgrade/pre-restore state.
- Repository type is hosted, proxy, or group as intended.
- Repository is marked Online when meant to serve traffic.
- Attached Blob Store matches the design.
- Groups retain all members in the intended order.
- Proxies have accurate Remote Storage URLs and can reach upstream.

Repository statuses carry different meanings by type:

| Repository | Status | Interpretation |
|---|---|---|
| Hosted or group | Online | Repository is enabled and serving. |
| Hosted or group | Offline | Repository is disabled in configuration. |
| Proxy | Online - Uninitialized | Newly created proxy; connection not yet initialized. |
| Proxy | Online - Ready to Connect | Ready to connect to remote. |
| Proxy | Online - Remote Available | At least one successful request to remote occurred. |
| Proxy | Online - Remote Manually Blocked | Configuration blocks requests to remote. |
| Proxy | Online - Remote Auto Blocked and Unavailable | Auto-block is halting requests because remote is unreachable. |
| Proxy | Online - Remote Unavailable | Remote is unreachable and proxy does not use auto-block. |

A proxy showing Online does not necessarily have a healthy upstream. In particular, Remote Manually Blocked or Remote Auto Blocked and Unavailable must be evaluated against operational intent. Cached artifacts may still succeed while uncached components fail.

### 3.2. Check blob stores and database

The database holds metadata and configuration; blob stores hold artifact payloads. Both must reflect a consistent state. After a restore, the database may reference missing blobs, or blobs may exist without database metadata.

Verify:

- Blob Stores are configured and repositories point to the right stores.
- Available capacity, quotas, read/write errors, and storage latency.
- Filesystem mounts or object storage credentials function properly.
- External PostgreSQL accepts connections without connection or migration errors.
- Critical repositories can download existing artifacts and store test artifacts.
- Node ID and required settings were restored to proper locations if restoring or migrating hosts.

The Blob Stores UI displays storage status and metrics. However, status/metrics may not update immediately if a blob store disconnects after startup; some details refresh only during startup. Therefore, monitor storage at the filesystem/cloud layer and run live read/write checks.

Never trigger data repair simply because the UI shows a suspicious metric. First pinpoint where database, metadata files, and binaries diverge, gather logs, and draft a reviewable remediation plan.

## 4. Verify login and access permissions

Upgrades or restores can affect security realms, LDAP/SAML/OIDC integrations, user mappings, roles, privileges, or service accounts. A successful admin login does not prove CI/CD accounts retain required permissions.

Verify by account category:

1. Log in using both the primary admin account and a backup admin account.
2. If using an external security realm, log in with a non-admin user managed by the external directory.
3. Confirm users can read authorized repositories and are denied on unauthorized repositories.
4. Confirm service accounts can execute required build operations.
5. Confirm publisher accounts can write only to designated hosted repositories.
6. Verify tokens, certificates, secrets, and truststores remain valid.

Use approved test accounts or service accounts. Never record passwords or tokens in shell history, logs, sign-off documents, or shared tickets.

Test both directions:

- **Positive tests:** valid accounts complete permitted operations.
- **Negative tests:** unprivileged accounts cannot publish, delete, or access out-of-scope repositories.

Negative tests uncover roles accidentally broadened when restoring security configurations.

## 5. Upload and download smoke tests

Smoke tests must validate live operations through the exact endpoints used by CI/CD and developers. Use a dedicated test repository or coordinates so live releases are never overwritten.

### 5.1. Check hosted repositories

Select an appropriate hosted repository and create a test artifact with a unique name/version, for example:

~~~text
com.acme.validation:post-recovery-check:2026.11.30-01
~~~

Upload using the appropriate client or UI if the format supports it. Confirm:

- Upload returns HTTP 200 or 201 per the API/client used.
- Component appears under Browse or Components.
- POM, metadata, and binary display accurately.
- Re-downloading the artifact succeeds.
- Downloaded file size and SHA-256 match the uploaded file.

Never use an existing production release as upload test data. If the repository enforces Disable redeploy, use fresh coordinates for each test run.

### 5.2. Check group repositories

Download the same artifact through the group consumers use. If direct hosted downloads succeed while the group fails to return the artifact, check:

- Whether the hosted repository belongs to the group.
- Whether the group is Online.
- Whether member repositories match format and expected order.
- Whether content selectors or read privileges block the request.
- Whether clients point to the right group URL post-upgrade.

The goal is proving the read endpoint used by pipelines works, not merely testing direct hosted URLs.

### 5.3. Check proxies and upstreams

For proxy repositories, select one known dependency and, when safe to test, one uncached component. Confirm:

- The proxy reaches its Remote Storage URL.
- Uncached component requests fetch from upstream.
- The component appears in the Nexus cache.
- Subsequent requests are served by Nexus per cache policy.
- Metadata and checksums remain intact.

Testing only cached components does not prove upstream connectivity works. For proxies, verify Remote Available status and outbound request logs.

## 6. Format-specific client verification

Run a minimal CI test job using the same endpoints, credentials, TLS, and tools as production pipelines. Examples below use illustrative repository names; substitute real URLs.

### 6.1. Maven

Verify dependency resolution through the group:

~~~bash
mvn -B -ntp -U -Dmaven.repo.local=target/validation-m2 dependency:get -Dartifact=org.apache.commons:commons-lang3:3.14.0 -DremoteRepositories=nexus::default::https://nexus.example.com/repository/maven-public/
~~~

If upload verification is required, deploy a fresh test coordinate to a Maven hosted repository:

~~~bash
mvn -B -ntp deploy
~~~

Run deploy from a test project with a unique version and `distributionManagement` targeting the exact hosted repository. Never run deploy from a production project just to test an endpoint.

Then re-download the POM/JAR, compare SHA-256, check metadata, and run a build consuming the artifact through the group.

### 6.2. npm

Check effective registry configuration and package query functionality:

~~~bash
npm config get registry
npm ping --registry=https://nexus.example.com/repository/npm-group/
npm view lodash version --registry=https://nexus.example.com/repository/npm-group/
~~~

If testing publish, use a test package with a unique version targeting an npm hosted repository. Confirm the package appears in Nexus, install it back via the npm group, and inspect package contents. Never republish production names/versions as smoke tests.

### 6.3. Docker Registry

Check the Registry API:

~~~bash
curl -i https://docker.example.com/v2/
~~~

A 401 response carrying `WWW-Authenticate` can be a normal authentication challenge. Continue checking the realm and logging in with a test account:

~~~bash
docker login docker.example.com:18443
docker pull docker.example.com:18443/team/known-image:validation
~~~

If pushing is needed, build or tag a test image with a unique tag and push to a test Docker hosted repository. Then pull it back through the expected consumer endpoint and verify the digest. Confirm connector port, hostname, and TLS certificate match published endpoints.

### 6.4. Check other formats

If Nexus serves NuGet, PyPI, Raw, Helm, or other formats, pick at least one read and one write operation appropriate for each repository. Use the format's native client and endpoint; do not assume Maven URLs or Docker connectors apply universally.

## 7. Verify artifact integrity post-restore

Following a restore, seeing components listed in a repository is not enough to prove binaries are intact. Pick a representative sample of artifacts, prioritizing:

- Heavily used production releases.
- Large artifacts.
- Components published shortly before backup.
- Artifacts residing across each blob store.
- Components accessed through proxies/groups.
- Key POMs, JARs, npm packages, and Docker images.

Download each artifact and compare against checksums captured before the upgrade/backup. Without a baseline, compare against an authoritative release source or an independent backup.

SHA-256 example:

~~~bash
sha256sum payment-api-2.4.0.jar
~~~

For Docker, use image digests to compare pulled manifests/images against expected digests. For npm, check package tarballs or lockfile integrity fields. For Maven, verify both POMs and binaries, not only JARs.

If database and blob store backups were taken at different times, missing metadata or missing binaries can occur. Never automatically delete or re-upload artifacts before determining the mismatch type. Collect:

- GAV or package/image coordinates.
- Associated repository and blob store.
- Artifact download URL.
- Expected and actual size and checksum/digest.
- Client logs, Nexus logs, and backup/restore timestamps.
- Whether the component exists in database, metadata files, and binary blobs if your procedures support checking.

## 8. Data repair post-recovery

Data repair resolves discrepancies between database rows, metadata files, and binaries in blob stores. It is a data recovery task, not routine smoke testing.

In Nexus Repository 3.84.0, the UI renamed these tasks:

| Old name | Name from 3.84.0 |
|---|---|
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |

These tasks replace the Reconcile Component Database From Blob Store flow for supported recovery scenarios. On older versions, names and workflows may differ; consult version-specific documentation.

Safe procedure:

1. Confirm a genuine database/blob store discrepancy exists rather than a connectivity or permission error.
2. Preserve logs, backups, and recovery timestamp records.
3. Identify affected blob stores, repositories, and component time windows.
4. Create **Repair - Data Repair Plan** to generate and review proposed actions.
5. Inspect the plan details to identify metadata recreation, row recovery, missing-binary reports, or soft-delete actions.
6. Run **Repair - Execute Data Repair Plan** only after review and approval.
7. Read execution results via API, re-inspect components, and download artifacts to verify.
8. Archive the plan, execution output, and follow-up component list.

Plans can be reviewed before execution; you do not need to execute just to preview planned actions. In some cases, tasks can only report missing binaries because no payload remains to recover. Data repair cannot reconstruct lost artifact bytes without a valid copy.

Never schedule repair tasks as routine maintenance. For database failures or widespread inconsistencies, follow Sonatype Support guidance before executing. Data repair tasks modify metadata/component state; ensure backups and a recovery plan are in place before running.

## 9. Check tasks, logs, and operational integrations

After an upgrade/restore, audit **Settings → Tasks**:

- Critical tasks still exist on their intended schedules.
- Tasks are not disabled or failing due to configuration/credential issues.
- Cleanup policies are not deleting artifacts that must be kept.
- Backup, compaction, repair, or maintenance tasks fit the new version.
- No obsolete or duplicate tasks remain after migration.

Do not blindly trigger every task just to test them. For tasks that delete data or alter metadata, inspect configuration, history, and scope prior to execution.

Monitor relevant logs and metrics:

| Component | Signals to watch |
|---|---|
| Nexus application | Startup, exceptions, threads, request errors, response latency |
| PostgreSQL | Connectivity, connection count, latency, transaction errors, and capacity |
| Blob store | Read/write errors, latency, quotas, available space, and replication |
| Proxy/upstream | Remote availability, timeouts, DNS, TLS, and HTTP errors |
| Reverse proxy/load balancer | Backend health, TLS, redirects, timeouts, and status codes |
| CI/CD | Resolve/publish/pull success rates, retries, and job durations |

For HA, open Settings → Support → Status and inspect the Node Status table. Confirm every node shows healthy status, no backend errors exist, and remaining nodes handle traffic if one node is removed. When fronted by a load balancer, check health checks, session/routing behavior, and perform controlled failover tests within an approved test window.

## 10. Reopen traffic in stages

Do not reopen traffic to all publishers simultaneously as soon as the first smoke test passes. Follow a controlled reopening flow:

~~~mermaid
flowchart TD
    A["Nexus startup complete"] --> B["Status API and logs pass"]
    B --> C["Repository, database, blob store pass"]
    C --> D["Auth and permission checks"]
    D --> E["Upload/download smoke tests"]
    E --> F["Checksums and data pass"]
    F --> G["CI/CD canary succeeds"]
    G --> H["Reopen production traffic"]
    H --> I["Monitor and close sign-off"]
~~~

A practical sequence:

1. Enable administrative and monitoring access.
2. Run read tests using consumer accounts.
3. Run canary upload/download tests against test repositories.
4. Run CI test jobs with Maven/npm/Docker per active formats.
5. Reopen consumers by team or environment.
6. Reopen publishers after confirming permissions and deployment policies.
7. Monitor errors, latency, and storage over an agreed stabilization window.
8. Close the change window once metrics return to baseline.

If any mandatory check fails, keep corresponding traffic restrictions in place, document impact scope, and resolve the root cause. Never sign off solely because UI login works or the Status API returns 200.

## 11. Common scenarios

| Symptom | Possible cause | How to isolate |
|---|---|---|
| Nexus returns 200 yet builds fail | Status endpoint only checks request handling, not repositories, permissions, or artifacts | Run client tests with real endpoints and service accounts. |
| Repository shows Offline | Repository disabled or configuration not properly restored | Check the Online checkbox, logs, and repository settings before enabling. |
| Proxy Online yet fails to fetch new packages | Remote unavailable, auto-block, TLS/DNS, or caching | Inspect Remote status, Remote Storage URL, outbound network, and logs. |
| Hosted upload succeeds yet group fails download | Hosted missing from group, group offline, or read permissions blocked | Inspect group membership, order, and permissions. |
| Admin can log in yet CI hits 401/403 | External realm, service account, token, or role misconfigured | Test the service account and compare privileges per repository. |
| Component appears yet binary download fails | Blob store improperly attached, missing blob, or metadata/database mismatch | Inspect storage, download sample artifacts, and compare hashes. |
| Restore missing recent components | Database and blob store backed up at different timestamps | Generate a Data Repair Plan, review report, and follow recovery instructions. |
| Health check red despite read API returning 200 | A system check or dependency is degraded | Inspect status/check details, logs, and database/storage monitoring. |
| HA nodes green yet requests intermittent | Load balancer, network, DB, or blob store issue | Check each node, backend health, and shared dependency latency. |
| Tasks fail post-upgrade | Settings, permissions, or task types changed across versions | Read task logs and release notes; avoid uncontrolled retries. |

## 12. Post-upgrade or post-restore acceptance checklist

**Service and infrastructure**

- [ ] Nexus completed startup; logs show no critical migration or storage errors.
- [ ] Status API read and writable endpoints report expected states.
- [ ] Status/check has no unassessed failures.
- [ ] PostgreSQL and blob stores are reachable; capacity and latency meet baseline.
- [ ] Every HA node and load balancer is healthy.

**Repositories and security**

- [ ] Critical hosted, proxy, and group repositories are in expected states.
- [ ] Groups retain exact members and ordering.
- [ ] Proxies connect to required upstreams.
- [ ] Admin, external users, and service accounts can log in.
- [ ] Read/write/delete permissions match assigned roles.

**Artifacts and clients**

- [ ] Canary upload to hosted repository succeeded.
- [ ] Canary download via hosted and group succeeded.
- [ ] Proxies fetch uncached components.
- [ ] Maven resolve and deploy tests succeeded.
- [ ] npm install and publish tests succeeded if format is used.
- [ ] Docker pull/push tests succeeded if format is used.
- [ ] Critical artifacts match baseline sizes and checksums/digests.

**Operations**

- [ ] Critical tasks have proper schedules and statuses.
- [ ] Post-change backups scheduled and verified.
- [ ] Data repair planned and executed only for confirmed discrepancies.
- [ ] Monitoring, alerting, and centralized logging active.
- [ ] CI/CD canary passed and acceptance record documented.
- [ ] Owner, traffic reopening timestamp, and exceptions documented.

## References

- [Sonatype: Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html) — post-upgrade checklist, repository status, upload/download, user authentication, and log checks.
- [Sonatype: Status API](https://help.sonatype.com/en/status-api.html) — Status, Writable, and Check endpoints; path differences before and after version 3.81.
- [Sonatype: Repository Management](https://help.sonatype.com/en/repository-management.html) — repository status and proxy remote states.
- [Sonatype: Blob Stores](https://help.sonatype.com/en/blob-stores.html) — blob store status, metrics, and status update limits.
- [Sonatype: Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — backup scope for database, blob stores, node ID, and filesystem.
- [Sonatype: Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) — restoring data by database/storage type and consistency requirements.
- [Sonatype: Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html) — planning and executing repairs when database, metadata, and binaries are out of sync.
- [Sonatype: Validating Your HA Deployment](https://help.sonatype.com/en/validating-your-ha-deployment.html) — node status, system information, and support zip in HA.
