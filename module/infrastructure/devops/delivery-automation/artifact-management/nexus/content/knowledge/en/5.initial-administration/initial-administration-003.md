# Determining Version, License, and System Status Information

## Lesson Objectives

Sonatype Nexus Repository stores and distributes artifacts across Maven, npm, Docker/OCI, and CI/CD pipelines. After installation, administrators must verify **the exact running version, actual license entitlements, and system service readiness** before handing endpoints to developers or runners.

In the **Initial Administration** chapter, this lesson covers:

- Identifying the Nexus Repository version/build, edition, deployment model (self-hosted/cloud), Java/runtime, database, and active serving nodes.
- Reading license information: entitlement type, validity dates, usage limits, granted features, and differences between Community Edition (CE), Pro, and Pro+.
- Checking system status via the admin UI and REST API, distinguishing **HTTP responsiveness**, **read readiness**, **write readiness**, and **end-to-end CI/CD functionality**.
- Producing an initial inventory record, setting up baseline alerts, and diagnosing common issues without disrupting artifact repositories.

> **Version Context:** Examples target Sonatype Nexus Repository 3.x, cross-referenced with Sonatype documentation as of 2026-11-30. Starting in 3.98, the Nexus One UI is the default; menu placement may differ in Classic UI or older releases. Focus on feature names (System Information, Licensing, Status/Metric Health, Usage Center) and verify the exact path in your running version.

## 1. Why Inventory Immediately After Installation?

Nexus may render a sign-in page while still not being ready for use. For example:

- The service returns HTTP 200 but is in **read-only** mode, so Maven downloads work while `mvn deploy` fails.
- Nexus booted from a different image than declared in the deployment manifest, leading operators to think an upgrade succeeded while the running version is still old.
- A Pro license is close to expiration; usability after expiration is severely impacted and must be addressed before the expiration date.
- A proxy repository shows Online, yet DNS/TLS to upstream is broken, blocking uncached dependency downloads.
- An HA cluster has multiple nodes whose configs/runtimes are out of sync.
- CE is nearing component or daily request limits, increasing release risk during CI traffic spikes.

Collect at least **three layers of information**:

| Layer | Questions to Answer | Primary Sources |
|---|---|---|
| **System Identity** | Which Nexus version is running, where, on which nodes, and on what runtime/database? | System Information, deployment manifests, release notes |
| **Entitlements & Limits** | CE or commercial? Is the license valid? Which features and load levels are permitted? | Licensing, Usage Center, contract/entitlement |
| **Actual Health** | Do reads/writes work, are nodes/repos healthy, and can CI fetch and publish packages? | Status/Metric Health, REST API, logs, infra monitoring, smoke tests |

A system is only production-ready when all three layers match organizational requirements and operational checks have passed.

## 2. Preparing Permissions and Inspection Scope

### 2.1. Sign In to the Right Instance

1. Confirm Nexus's **official URL**, environment (dev/staging/prod), and who owns DNS/TLS/load balancing.
2. Use an account granted administrative or status-viewing privileges under least-privilege rules. Viewing **System Information** in Sonatype Nexus requires the `nx-atlas` privilege.
3. On a fresh install, retrieve the initial admin password from `admin.password` in the data directory per the wizard, change it immediately, and decide the anonymous access policy. Never put initial passwords in tickets, screenshots, or Git repositories.
4. Record the inspection timestamp and the identity/environment used; a single domain name can route to different instances via a load balancer or reverse proxy.

**Security note:** System Information can expose environment variables, JVM properties, hosts/ports, and server paths. Exported JSON files, support zips, screenshots, and licensing API responses may contain internal details or corporate contact info. Share only through approved support channels with sensitive fields redacted.

### 2.2. Identify Deployment Type

| Deployment Type | Who Manages Runtime? | License Inspection |
|---|---|---|
| **Self-hosted** (VM, container, Kubernetes) | Organization's ops team; may span multiple nodes | Check `Settings → Licensing` (may sit under `System`) and the licensing REST API |
| **Nexus Repository Cloud (SaaS)** | Sonatype operates the service per subscription tier | Subscription/entitlement managed by Sonatype; Cloud UI **does not show a license file** like self-hosted |

Do not infer the edition solely from a Docker image name, hostname, or SSO availability; read the actual status/entitlement. In multi-node setups, inspect every node's configuration and cluster-wide status.

## 3. Identifying Version and Platform Configuration

### 3.1. Check Version via UI

In the UI, open **Settings → Support → System Information**. In Classic UI, this may appear under **Administration → Support**. System Information reports:

- **Nexus Repository version**: the actual running version/build—for example, `3.98.3` is purely a **formatting example**, not an assumption about your system.
- **Installed plugins**: plugins and integrations active on the instance.
- **Install directory and work/data directory**: helps verify where configuration, data, logs, and backups reside.
- **Application host/port, OS, JVM/runtime**: supports system requirement checks and troubleshooting.
- **System properties and environment variables**: helps spot configuration drift across environments.

In **HA/cluster** deployments, use the node selector on screen to inspect **each node**, not just the first one. You can use **Download as JSON** for internal inventory, but control access and scrub sensitive data before saving or sharing.

### 3.2. Cross-Check Version Against Deployment Source

The UI version is evidence of what is serving traffic. To verify why that version is running, cross-check:

- Kubernetes: running Pod image tag **and digest**, Deployment/StatefulSet, Helm release, and rollout history.
- VM/system service: binary/installation directory, service config, upgrade steps, and startup logs.
- Load balancer: active backend pool serving traffic, drained nodes, or stale nodes still carrying old config.
- Runbook/CMDB: expected version, deployment date, change owner, config commit, and pre-upgrade backup.

**Example:** Helm values changed from `3.97.x` to `3.98.x`, yet System Information still reports `3.97.x`. A Pod rollout may have stalled, traffic may still hit an older backend, or the update ran against the wrong environment. Always verify UI runtime state against deployment manifests rather than assuming manifests reflect reality.

### 3.3. Evaluate Support Lifecycle

Record full **major.minor.patch** (where applicable) and compare against the [Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html) table. Under published policy, a release line generally receives standard support for about **12 months** from initial release, followed by **6 months of extended maintenance** before sunset; always verify exact dates on the official table.

Before proposing an upgrade, read **release notes, known issues, upgrade guidance, and database/JVM requirements**. For instance, moving from legacy OrientDB-backed lines to modern Nexus 3 releases requires a corresponding data migration plan rather than merely swapping binaries/images and restarting. After upgrading, verify version, health checks, repository status, and real Maven/npm/Docker client tests.

Never treat "running the latest version" as a permanent conclusion. Record **observed version + timestamp + verification source** for auditability.

## 4. Identifying Edition and License Status

### 4.1. Distinguish Key Concepts

| Concept | Operational Meaning |
|---|---|
| **Version** | Running software version string, e.g., Nexus Repository `3.x.y` |
| **Edition/tier** | Product tier: CE, Pro, Pro+, or another commercial tier as applicable |
| **License/entitlement** | Granted usage rights, term, features, and quotas |
| **Subscription/billing** | Commercial contract terms and usage; may not be fully visible in the UI |
| **Feature configured** | Feature actively configured and working; distinct from a license merely granting **entitlement** to use it |

**Example:** Having a Pro+ license does not guarantee Repository Firewall protects every proxy. On self-hosted instances, Firewall also requires compatible integration/components and repository/policy configuration; entitlement does not replace functional acceptance testing.

### 4.2. View License in Self-Hosted UI

Sign in with an authorized account and open **Settings → Licensing** (in some layouts, **Settings → System → Licensing**). Per Sonatype documentation, the screen summarizes:

- License terms and granted solution/tier.
- Contact information for the license owner.
- Effective/expiration dates and usage metrics according to license type.
- **Historical Usage** or usage-based quota tabs/panels, where supported by edition and version.

**What to verify:** whether the license is active on the inspection date; whether tier and features satisfy HA/SSO/Firewall needs; whether usage aligns with the contract; and when proactive renewal is due.

For self-hosted Pro/Pro+/Enterprise, Sonatype requires a `.lic` license file to activate commercial features. A self-hosted install **without a commercial license** runs as Community Edition. Cloud is managed via service subscriptions and **does not use the same license file management UI**.

**Do not modify licenses just to "test" during an inventory check.** Upload/uninstall actions are impactful system changes. Sonatype documentation notes that uploading a license via UI requires a restart to take effect; perform it within a scheduled change window with verification tests.

### 4.3. Check License via API (Self-Hosted)

Nexus exposes a **read** endpoint for license details:

~~~http
GET /service/rest/v1/system/license
~~~

Example with `curl`, using an account with license-read permission; `-u ops-license-reader` prompts interactively for the password instead of embedding it in the command:

~~~bash
NEXUS_URL="https://nexus.example.org"

curl -fsS \
  -u ops-license-reader \
  -H 'Accept: application/json' \
  "$NEXUS_URL/service/rest/v1/system/license"
~~~

Per the [Licensing API](https://help.sonatype.com/en/licensing-api.html), the response may include fields such as:

~~~json
{
  "licenseType": "example-pro",
  "effectiveDate": "2026-01-01T00:00:00Z",
  "expirationDate": "2027-01-01T00:00:00Z",
  "maxRepoComponents": 0,
  "maxRepoRequests": 0,
  "features": "example"
}
~~~

The JSON above **only illustrates field shapes**—it does not represent a valid license, and **`0` does not mean unlimited**. Actual responses depend on version and contract and contain additional contact, fingerprint, and entitlement fields; interpret limits using contract/license docs and the UI. Store inventory records with **contact/fingerprint fields redacted** unless required.

If CE has no commercial license or the account lacks read rights, the endpoint may respond differently. Do not interpret an HTTP 404/401 on the license API as a system-wide Nexus outage. Distinguish **unauthorized access**, **no commercial license installed**, and **API path unavailable in the current version/edition** using the UI and official documentation.

### 4.4. Monitor Expiration and Consequences

For commercial licenses, track `expirationDate` and configure reminders ahead of expiration on your organization's schedule (e.g., **60, 30, and 7 days**). Sonatype warns that an expired license can cause Nexus Repository to become **disabled except for installing a new license or generating a support zip**, putting all dependency and release flows at risk.

When an expiration warning triggers:

1. Confirm the actual expiration date in the UI/API and contract.
2. Contact the subscription/license owner to prepare renewal.
3. Plan the license replacement according to self-hosted, HA/container, and restart requirements.
4. Afterward, verify the new license, health status, read/write capabilities, and pipelines.

In container/Kubernetes environments, license persistence can depend on data volumes and Java preferences; consult the [self-hosted installation guide](https://help.sonatype.com/en/install-nexus-repository.html) if a license disappears after a restart. In HA, verify the entire cluster as well as newly joined nodes.

### 4.5. Community Edition and Usage Center

Community Edition does not require a commercial license, though **EULA/onboarding** must be completed per instructions. Sonatype documents CE support up to **40,000 total components** and **100,000 requests/day**. Exceeding either limit **pauses adding new components** until usage drops back below both thresholds.

These metrics differ from build counts:

- A single `npm ci` or `docker pull` can generate **many HTTP requests** across metadata, manifests, and layers.
- A component is a component record tracked by Nexus on the instance, not simply project count or image tag count.
- **Usage Center** metrics are not strictly real-time: many indicators lag by up to an hour, and monthly metrics typically update daily.
- Pro or usage-based licenses display quotas differently from CE. In 3.80+, **Historical Usage** can be viewed under Licensing when supported.

For CE serving CI/CD, record at least **total components, requests/day, 30-day peak if available, growth rate**, and alert thresholds ahead of limits. Never delete artifacts blindly just to lower counts: review retention policies and rollback requirements first.

## 5. Checking Health from the UI

### 5.1. Status Checks and Alerts

In the new Nexus UI, open **Settings → Status** or click the **System Health Check** icon in the header bar. Some Classic UI screens/docs refer to **Settings → Support → Status** or **Metric Health**. Indicator meanings:

- **Green icon:** internal checks currently detect no failures within their scope.
- **Red icon or failing check row:** at least one issue requires inspection.
- After fixing a problem or starting a node, displayed status may **take a few minutes to update**.

In HA, the **Node Status** table can list node names and failures; inspect each node individually rather than relying solely on an aggregate color while one node is unhealthy.

Published Sonatype checks include:

| Check | What It Detects | Next Action |
|---|---|---|
| **Licensing / License Check** | Invalid, expired, or soon-to-expire license | Check Licensing, expiration date, contact license owner |
| **Read-Only Detector** | Instance is in read-only mode | Identify who enabled read-only and why before re-enabling writes |
| **Blob Stores Quota** | Soft quota limit reached on blob storage | Check actual disk capacity, quotas, cleanup, and alert thresholds |
| **Default Admin Credentials** | Bootstrap admin password still unchanged | Change password and secure admin access per guide |
| **File Descriptors / Available CPUs** | OS resources below recommended minimums | Check system requirements and host/container limits |
| **Scheduler** | Scheduled task configuration invalid | Inspect tasks and impact on cleanup, metadata, and maintenance |
| **Recent Version** | Notice to review newer Nexus releases | Check release notes, support status, and change windows |
| **Thread Deadlock / Transactions** | Signs of runtime/cluster errors or abnormal load | Gather logs, node/DB metrics, and follow incident runbooks |

Available checks vary by version and edition. **Do not try to clear every alert by restarting immediately**; read each check's message because issues like quotas, licenses, and infrastructure limits persist across restarts.

### 5.2. Inspect Individual Repositories

Open **Administration/Settings → Repository → Repositories** and review key repositories:

- **Hosted Maven/npm/Docker**: online, right URL, right blob store, and proper read/write permissions?
- **Proxy**: upstream URL, remote status, DNS/TLS, caching, and uncached package fetches working?
- **Group**: expected members, correct order, and client endpoints pointing to this group?

An Online status in the repository table **does not fully prove** all CI download/publish operations will succeed. Test with the exact clients, accounts, read/write paths, and formats. For example, Maven resolution through a group and publishing to a hosted repo are separate paths.

## 6. Checking Status via API

Sonatype provides endpoints for **health/readiness**. Call them from an authorized monitoring host hitting Nexus's real URL through the same proxy/ingress used by CI clients.

### 6.1. Read and Write Endpoints

| API | Purpose | HTTP 200 | HTTP 503 |
|---|---|---|---|
| `GET /service/rest/v1/status` | Checks if Nexus can serve **read requests** | Ready to serve reads | Cannot serve reads |
| `GET /service/rest/v1/status/writable` | Checks if Nexus can serve **reads and writes** | Ready for reads/writes per internal state | Cannot serve reads/writes, e.g., read-only |

Read-only check example:

~~~bash
NEXUS_URL="https://nexus.example.org"

curl -sS -o /dev/null -w 'read_http=%{http_code}\n' \
  "$NEXUS_URL/service/rest/v1/status"

curl -sS -o /dev/null -w 'write_http=%{http_code}\n' \
  "$NEXUS_URL/service/rest/v1/status/writable"
~~~

Interpreting example results:

| Result | Interpretation | Action |
|---|---|---|
| `read=200`, `write=200` | According to the app, Nexus is ready for reads and writes | Continue health checks, verify DB/blob, and run smoke tests |
| `read=200`, `write=503` | Likely read-only or write-restricted state | Check Read-Only Detector, logs, cluster state |
| `read=503`, `write=503` | Nexus not ready to serve traffic at check time | Check startup, logs, DB, nodes, and ingress |
| `401/403/302` | Auth or proxy/SSO blocking or redirecting | Verify endpoint policy, URL, and permissions before judging health |
| `502/504` from gateway | Proxy/load balancer cannot reach backend in time | Check backend pool, service, network/TLS |

HTTP 200 **is not a comprehensive database or disk test**. Sonatype explicitly documents that the Status API reflects Nexus internal state and **does not fully verify external database connectivity or disk writability**. Even when both read and write checks pass, still test a real repository transaction and monitor infrastructure independently.

For Kubernetes liveness/readiness probes, avoid relying on one endpoint to **automatically restart** the whole cluster when an external DB or upstream fails. Design probes carefully around fault tolerance, timeouts, and failover to avoid restart loops.

### 6.2. Internal Component Health Check API

In Nexus Repository **3.81 and newer**:

~~~http
GET /service/rest/v1/status/check
~~~

In versions **prior to 3.81**, documentation specifies the older path:

~~~http
GET /service/metrics/healthcheck
~~~

Modern example using a monitoring account with `nexus:metrics:read` privilege:

~~~bash
curl -fsS \
  -u ops-monitor \
  -H 'Accept: application/json' \
  "$NEXUS_URL/service/rest/v1/status/check"
~~~

The JSON payload contains health check objects, each with fields such as `healthy`, `message`, and error details if present. Check names and details vary by version and plugins. Abbreviated illustrative example:

~~~json
{
  "Read-Only Detector": {
    "healthy": true,
    "message": "Example status only"
  },
  "Licensing": {
    "healthy": true,
    "message": "Example status only"
  }
}
~~~

Actual check names and messages must come from the live server; the example above is **not** an immutable schema. For real alerts, capture the failing check and message, correlate logs/nodes, and avoid printing full stack traces to public monitoring channels.

### 6.3. Metrics API for Monitoring

Per Sonatype documentation, the metrics path changed in 3.81:

- **Before 3.81:** `GET /service/metrics/data`.
- **3.81 and newer:** `GET /service/rest/metrics/data`.

Both require `nexus:metrics:read` when enabled. Commonly useful metrics include:

- `nexus.analytics.component_total_count`: total components at sample time.
- `nexus.analytics.content_request_count`: repository request counts over the relevant window.
- Additional internal metrics by version/plugin; complement application metrics with host/container, database, and storage telemetry.

You can inspect read-only via CLI:

~~~bash
# For Nexus 3.81+; prompts for credentials per client configuration
curl -fsS -u ops-monitor \
  "$NEXUS_URL/service/rest/metrics/data"
~~~

Responses are typically large; parse the exact metric paths using an internal JSON processor. **Never rely on a single metrics sample to calculate total monthly requests**: align with how Sonatype defines measurement windows, update lag, HA aggregation, and Usage Center reporting.

## 7. End-to-End Verification Across Build and Release Paths

Nexus health must be evaluated along both paths: the **read path** and the **write path**.

~~~mermaid
flowchart LR
    CI["CI runner"] -->|"Resolve Maven/npm, pull Docker"| NRead["Nexus group/proxy/hosted"]
    CI -->|"Publish test artifact"| NWrite["Nexus hosted for testing"]
    NRead --> Upstream["Cache or upstream registry"]
    NWrite --> Verify["Verify version/checksum"]
    Verify --> Download["Re-download with read-only account"]
    Download --> Done["Confirm CI can consume artifact"]
~~~

### 7.1. Read Smoke Test (Safe, Suitable for Periodic Checks)

Pick a known permitted dependency. For instance, a Maven project configured to mirror/group through Nexus:

~~~bash
mvn -B -ntp -s settings.xml dependency:resolve
~~~

When testing the read path, run on a clean runner or control the local Maven cache so dependencies are not served purely from runner cache without hitting Nexus. Observe actual URLs, key responses, and logs on error.

Similarly, use `npm ci` on a project with a lockfile pointing to the npm group, or `docker pull` a test image through the Nexus-configured Docker registry endpoint. Each format has its own protocol and endpoint.

### 7.2. Write Smoke Test (Only in a Dedicated Test Repository)

Create a dedicated test hosted repository or an approved test namespace/version using a **restricted write service account** and a small uniquely tagged artifact:

1. CI runs a test build and publishes the test artifact to the target hosted repository.
2. Read the published metadata/version and checksum/digest and confirm response status.
3. Use a read-only account to download the artifact back and verify checksum/digest match.
4. Clean up test artifacts per the test repository's retention rules; **never delete real releases by mistake**.
5. Record latency, errors, job ID, and timestamp as a baseline for post-upgrade comparisons.

This test catches publish permission issues, blob storage errors, database failures, group routing problems, and read-path issues that the two status endpoints might not reveal. Never fall back to `admin` credentials "just to make it pass": if admin uploads succeed while the release job receives 403, the system has not passed acceptance.

### 7.3. External Monitoring Signals Outside Nexus

Monitor **independently** of the application:

- Free disk space, inodes, I/O latency, blob storage quota, and growth; for object storage, monitor availability and request errors.
- PostgreSQL/H2 per supported architecture: connections, storage usage, latency, transaction errors, and backups.
- CPU, RAM, threads, file descriptors, container restart counts, Pod readiness, JVM heap/GC.
- HTTP 4xx/5xx rates, request duration, Maven/npm/Docker traffic, upstream rate limits, DNS/TLS.
- Latest backup **and** **restore drill** results; HA does not replace backups.

## 8. Initial Inventory Record Template

Below is a template to complete right after installation. Example values are illustrative only, **not measurements from a real system**.

| Field | Sample Entry | Evidence |
|---|---|---|
| Timestamp and environment | `2026-11-30 09:00 +07 / staging` | Execution log |
| Primary endpoint | `https://nexus.example.org` | Verified DNS/ingress |
| Deployment model | `Self-hosted Kubernetes, 1 node` | Active Deployment/Pod |
| Observed Nexus version | `3.98.3` (example) | System Information |
| Edition / license | `Pro / licensed` (example) | Settings → Licensing |
| License expiration | `2027-03-31` (example) | Licensing/API |
| Runtime, database | `Bundled JVM runtime; PostgreSQL` (example) | System Information + infra |
| Data/blob storage | `Persistent volume / object storage` (example) | Config/monitoring |
| Status API | `read=200; writable=200` (example) | Live call result at verification time |
| Status checks | `0 failing checks` (example) | Status/Metric Health |
| Critical repositories | `maven-public, npm-all, docker-hosted` | Repository list + smoke test |
| Usage and limits | `component_count, requests/day, trend` | Usage Center |
| Smoke test | `read PASS, publish/re-download PASS` | CI logs + checksums |
| Backup/restore | `scheduled backup active; restore tested` | Backup system/runbook |
| Accountable owners | `Platform owner + license owner` | Internal directory |

Track **verifier, open action items, priority, and due date** separately. When sharing with other teams, omit secret usernames, sensitive license details, environment variables, and unnecessary internal paths.

## 9. Interpreting Anomalous Results

| Symptom | Possible Cause | First Check |
|---|---|---|
| UI login works, `status/writable=503` | Read-only mode, node not writable | Status Checks, read-only config, logs, and node status |
| `status=200`, Maven/npm resolve returns 404 | Wrong package coordinates, group missing member, proxy cache/upstream | Client URL, repository list, upstream, access permissions |
| `status=200`, CI publish returns 403 | Token/role lacks write permission, wrong hosted URL | Authenticate with the exact CI service account, check repo privileges |
| System Information shows unexpected version | Rollout incomplete or traffic hitting old node | Node selector, Pod image/digest, ingress/load balancer |
| Licensing API shows expired or UI warns | License expiring or expired | License owner, renewal record, license replacement plan |
| CE usage near threshold | Traffic spike or higher cache/component growth than expected | Usage Center, trends, safe cleanup, tier assessment |
| Both status checks return 200, yet reading new data fails | DB/blob/permission/upstream/metadata instability | Smoke test, logs, independent storage/DB metrics |
| Cluster flags a single red node | Unhealthy node still in pool or degraded | Node Status, that node's System Information, logs |
| License lost after container restart | Data or Java preferences not persisted | Volume mounts, `java.userPrefs` config, license persistence guide |
| Disk stays full after cleanup task completes | Soft-deleted blobs, compaction task, or retention settings | Blob metrics, task history, cleanup/compaction docs |

**Scenario A — CI can only read:** `/status` returns 200, `/status/writable` returns 503. While investigating, do not force the service out of read-only before knowing why; check alerts, backup/maintenance schedules, and operators who may have toggled state intentionally during a controlled upgrade.

**Scenario B — Valid license, yet feature does not work:** Licensing shows a commercial tier, yet Firewall integration or another Pro/Pro+ feature lacks expected behavior. Check **required version, entitlement, and integration/repository configuration**. Holding an entitlement does not guarantee a feature is enabled on every repository.

**Scenario C — System checks green, yet pipeline fails:** Status Checks are green, yet a first-time external `docker pull` fails. Inspect the Docker proxy endpoint, authentication, TLS, upstream connectivity, manifests/layers, and access logs. Nexus internal availability does not guarantee upstream registry availability.

## 10. Final Acceptance Procedure

An initial verification pass can follow this sequence:

1. **Confirm identity:** exact URL, environment, and active serving nodes.
2. **Record version:** System Information, plugins/runtime, database/blob store type; reconcile with deployment manifests and support lifecycle.
3. **Check license:** edition, validity, expiration date, quotas/usage; for Cloud, verify subscription via appropriate admin channels.
4. **Check UI Status:** critical checks, node health, and unresolved warnings.
5. **Check APIs:** version-appropriate HTTP read, writable, and check endpoints; distinguish app responses from proxy/SSO responses.
6. **Verify repositories:** hosted/proxy/group online, right format/members, and read/write permissions.
7. **Run smoke tests:** Maven/npm/Docker resolve; publish to a test repository and re-download verifying checksum/digest.
8. **Verify operations:** review usage, disk, database, logs, and essential tasks; verify backups and restore plan.
9. **Archive record:** save timestamped evidence, open issues, owners, and due dates. Do not mark acceptance as passed if production-impacting errors remain.

### Common Pitfalls to Avoid

- **"The web page opens, so the system is healthy."** The app may be read-only or failing artifact reads/writes.
- **"The manifest version is the running version."** Always verify live runtime state and every node.
- **"Buying Pro/Pro+ means all features are active."** Verify entitlements, configuration, and real functional tests.
- **"Status API 200 means database and disk are healthy."** Combine with infrastructure monitoring and actual repository transactions.
- **"CE having no license is an error."** CE needs no commercial license; complete EULA/onboarding and track usage limits.
- **"HA means no backup is needed."** HA does not recover from every accidental deletion or data corruption scenario.

## 11. Practice Exercise and Review Questions

### Exercise

You are handed a self-hosted Nexus instance serving Maven and Docker. The team reports an upgrade succeeded and CI is ready to release, though no acceptance record exists yet.

Complete the verification sheet:

1. Gather the **actual running version** and serving nodes, noting where you looked this up.
2. Determine the edition, whether the license is active, and—if commercial—how many days remain until renewal.
3. Call the read and write endpoints; assuming `read=200` and `write=503`, explain why publishing cannot pass yet.
4. Check that `maven-public` includes appropriate `maven-releases` and `maven-central-proxy` members; test dependency resolution with the CI account.
5. Plan a publish/re-download test of a dummy artifact in a dedicated test hosted repo without touching real releases.
6. Propose at least three alerts to monitor and one escalation scenario for the Platform/License owner.

**Evaluation cues:** verified version/edition with evidence; distinguishes app health from writability; checks group membership and permissions; monitors license expiry, usage limits, disk/blob capacity, and writability; includes smoke test results and escalation ownership.

### Quick Questions

**1. Why must System Information be collected from each node in a cluster?** Because nodes can differ in version/plugins/configuration, or a single node may still serve an older version despite an updated upgrade plan.

**2. Is `GET /service/rest/v1/status` returning 200 enough to confirm a Docker push pipeline will succeed?** No. You must also check writability, tokens, Docker endpoints, blob/DB health, and a publish test.

**3. What is the difference between CE and a commercial self-hosted license during inventory?** CE needs no commercial license file but has EULA/usage limits; commercial licenses grant feature entitlements, validity dates, and contract usage limits.

**4. When should you use `/service/rest/v1/status/check` instead of `/service/metrics/healthcheck`?** Starting from Nexus 3.81 and newer per Status API documentation.

**5. Why does a valid unexpired license still not guarantee Firewall is protecting repositories?** Because you also need the appropriate edition/version, required component integration, and policies configured on the target repositories.

## Official References

- [Sonatype — System Information](https://help.sonatype.com/en/system-information.html): location and contents of system inventory, `nx-atlas` privilege.
- [Sonatype — Status API](https://help.sonatype.com/en/status-api.html): read, writable, check endpoints, and scope limitations.
- [Sonatype — Status Checks](https://help.sonatype.com/en/status-checks.html): UI health, node status, and alert checks.
- [Sonatype — License Management](https://help.sonatype.com/en/license-management.html): self-hosted/cloud licensing, installing licenses, and expiration impact.
- [Sonatype — Licensing API](https://help.sonatype.com/en/licensing-api.html): `GET /service/rest/v1/system/license` endpoint and payload fields.
- [Sonatype — Usage Center](https://help.sonatype.com/en/usage-center.html): monitoring CE/Pro usage.
- [Sonatype — Usage Metrics](https://help.sonatype.com/en/usage-metrics.html): request/component counting methodology and metric latency.
- [Sonatype — Service Metrics Data API](https://help.sonatype.com/en/service-metrics-data-api.html): access permissions and versioned metrics paths.
- [Sonatype — Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html): version support lifecycle.
- [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): post-upgrade verification steps.
- [Sonatype — Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html): onboarding, initial password, and license persistence.
