# Access Logs, Inventory, and Bucket Activity Analytics on Alibaba Cloud OSS

> **Chapter:** Object Storage Service  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Building and operating Java/Spring Boot applications on Alibaba Cloud combining ECS/SAE/ACK, VPC, OSS, RDS, CDN, RAM authorization, monitoring, and cost control. This lesson focuses on **capturing object access evidence, inventorying stored data, and analyzing bucket activity** without compromising security, privacy, or recoverability.

## 1. Why Observe an OSS Bucket?

A `document-service` application stores invoices in OSS. Months later, the operations team faces four questions:

1. Why are customers downloading invoices from `/tenants/t-17/invoices/...` hitting `403 AccessDenied`?
2. Why are old invoices still consuming storage even though the app marked them `DELETED` in RDS?
3. Which buckets, prefixes, and datasets are driving rapid storage bill growth?
4. If unauthorized access is suspected, can we determine **who, when, from where, which action, and what outcome**?

No single data source answers all four. Usually you must combine:

- **Access logs:** record OSS requests per enabled logging features.
- **Inventory:** exports an object list with attributes at a specific snapshot/run.
- **Monitoring/metrics:** track trends in requests, latency, errors, storage, and traffic.
- **Audit/control-plane events:** trace who edited policies, public access, encryption, or lifecycle.
- **Application logs and RDS metadata:** map requests to tenants/files and business actions.
- **Billing/usage reports:** measure actual consumption and spend.

After this lesson, you will be able to:

1. Distinguish access logs, inventory, metrics, audit events, and business logs.
2. Design destination buckets, write permissions, collection schedules, retention, and safe log/inventory analytics.
3. Trace requests by timestamp, bucket, object key, operation, HTTP status, and request ID.
4. Query logs to diagnose `403`s, `404`s, traffic spikes, hot objects, and anomalous requesters.
5. Use inventory to inspect aged objects, storage classes, versioning, lifecycle, and capacity by prefix/tenant.
6. Combine Spring Boot + OSS + RDS + SLS/CloudMonitor for incident response and capacity planning.
7. Run a sandbox lab with synthetic data, permission tests, alerts, and recovery/rollback procedures.

**Scope:** Alibaba Cloud OSS offers logging, inventory, and monitoring capabilities whose settings, fields, permissions, limits, output formats, pricing, and regional support vary by Region and version. Examples here are conceptual illustrations—never unchangeable API syntax or Console steps. Always verify against official documentation for each feature in production.

## 2. Five Questions, Five Evidence Layers

| Question | Primary Observation Source | What That Source Does NOT Prove |
| --- | --- | --- |
| "Which GET request to OSS returned 403?" | OSS server access logs or matching request logging | Does not automatically pinpoint IAM/policy root cause |
| "Which objects exist in the bucket?" | OSS Inventory and live listings when needed | Does not reflect changes after the inventory snapshot |
| "Is the 4xx/5xx rate rising?" | CloudMonitor/OSS metrics, SLS analytics if configured | Cannot identify exact failing requests without logs |
| "Who modified the bucket policy?" | Audit trail / control-plane events | Does not replace per-object access logs |
| "Which files belong to tenant A?" | RDS metadata and application authorization | Does not prove objects still exist physically in OSS |

A request can traverse multiple hops:

```mermaid
flowchart LR
    Client["Browser / mobile"] --> CDN["CDN / reverse proxy\nif used"]
    CDN --> OSS["Alibaba Cloud OSS\nprivate bucket"]
    Client --> API["Spring Boot API"]
    API --> RDS[("RDS metadata")]
    API --> OSS
    OSS -. "Access records" .-> LogBucket["Target log bucket\nprotected"]
    OSS -. "Inventory snapshot" .-> InventoryBucket["Target inventory bucket"]
    OSS -. "Metrics" .-> Monitor["CloudMonitor / observability"]
    API -. "Business/audit logs" .-> SLS["Simple Log Service"]
    LogBucket --> Analytics["Batch analytics / lake / SLS"]
    InventoryBucket --> Analytics
```

This illustrates **conceptual flows**, not automatic wiring across every component. OSS access logging must be explicitly configured, and querying log files may require an ingestion pipeline. When a CDN serves a `HIT` without contacting OSS, **OSS access logs record no origin request**. Understanding end-user traffic requires pairing **CDN access logs** with OSS origin logs.

## 3. What Are Access Logs?

OSS **Server Access Logging** records details about requests processed by OSS within feature scope and conditions. Records typically carry fields useful for investigation—timestamp, bucket, object/key, operation, client address, request ID, HTTP status code, transferred bytes, or processing latency where supported.

Illustrative example of a log line **normalized by an internal pipeline**:

```json
{
  "time": "2026-11-29T03:15:22Z",
  "bucket": "lab-private-documents",
  "operation": "GetObject",
  "object_key": "tenants/t-17/invoices/demo-001.pdf",
  "http_status": 403,
  "request_id": "SYNTHETIC-REQUEST-001",
  "remote_ip": "192.0.2.25",
  "requester": "demo-principal",
  "response_bytes": 0,
  "latency_ms": 42
}
```

This is **not the official Alibaba Cloud OSS raw log format**. Exact field names, structure, encoding, operation strings, IPs, sizes, and latency fields must come from service documentation and real output files. IP `192.0.2.25` and the request ID above are synthetic documentation placeholders.

### 3.1. What Can Access Logs Investigate?

- `GET`/`HEAD`/`PUT`/`DELETE` and corresponding OSS operations.
- Unusual `403`, `404`, `429`, or `5xx` responses within logging coverage.
- Objects or prefixes read far more often than expected.
- Unfamiliar source IPs, odd hours, new user agents, or unexpected principals.
- Shifts in response size, transfer rates, and recorded latencies.
- Traffic breakdown across Spring Boot backends, CDN origin fetches, and signed URLs.
- Correlating incidents via **OSS request IDs** and app telemetry.

**Important caveat:** access logs prove what the logging system recorded. They do not automatically classify an action as malicious, guarantee every failed request logs identically, or capture CDN-cached reads that never hit OSS.

### 3.2. Are Access Logs Real-Time?

Do not assume so. With server access logging that **writes log objects into OSS**, log delivery incurs batching/lag per product mechanics. Operators must check delivery cadence, typical lag, and retry behavior. For minute-level incident detection, look at **real-time log query/analytics** services (where supported) or metrics/alerts. Never build instant security alerting solely on delayed batch log files.

### 3.3. Never Infer "No Log Means No Access"

A missing record can happen because:

- Logging wasn't enabled yet when the request occurred.
- Requests hit a CDN cache and never reached OSS.
- The analytics pipeline hasn't ingested up to that timestamp yet.
- Logs are still in the delivery window or blocked by target permissions/config.
- Queries filtered out a status, operation, prefix, or wrong timezone.
- Logging covers only a subset of operations or fields.
- Retention expired older logs.

In security investigations, state **visibility gaps explicitly** rather than claiming absolute proof of "zero access."

## 4. Configuring Access Logging Source and Target

Typical configuration decisions:

1. **Source bucket:** bucket holding objects to monitor, e.g., `acme-prod-documents`.
2. **Target bucket:** destination receiving log files per service rules, e.g., `acme-prod-audit-logs`.
3. **Log prefix:** namespace isolating sources and aiding lifecycle rules.
4. **Write permissions:** service principal/policy required by Alibaba Cloud OSS.
5. **Read permissions:** restricted to ops/audit teams; withhold from app runtime roles.
6. **Encryption and retention:** protect log objects matching data classification.
7. **Pipeline:** ingest new log files, normalize, and load into SLS, data lakes, or query engines.
8. **Validation:** generate test requests, wait through delivery intervals, and verify log files appear.

```text
Source bucket:  acme-prod-documents
Target bucket:  acme-prod-audit-logs
Logical prefix: oss-access/source=documents/
Consumers:      security-analytics-role, platform-observer-role
Retention:      approved logging policy
```

Bucket names are examples only—use globally valid unique OSS names and check Region constraints. Check whether the target bucket **must be in the same Region** and any cross-account constraints in the docs for your logging feature. Never design cross-Region delivery if unsupported.

### 4.1. Why Use a Dedicated Log Bucket?

- Keeps millions of log files out of customer business data.
- Separates log-reading rights from customer-data rights; app runtimes rarely need access-log reads.
- Enables independent lifecycle, retention, encryption, and cost tracking.
- Prevents business cleanup jobs from wiping audit evidence.
- Simplifies analytics pipelines with fixed prefixes.

If multiple source buckets share one target log bucket, separate prefixes by source and environment. **Never point log output back into a logged prefix that triggers recursive logging**—check behavior carefully if logging is also enabled on the target bucket to avoid infinite log storms.

### 4.2. Controls for Protecting Log Buckets

| Control | Objective |
| --- | --- |
| Private access + Block Public Access if supported | Prevent anonymous reads of log objects |
| RAM least privilege | Scope exact writer/reader permissions |
| Encryption/TLS | Protect logs at rest and in transit |
| Approved retention/lifecycle | Retain long enough for audits without boundless growth |
| Versioning / Object Lock if suited | Guard against premature deletion/overwriting of evidence |
| Policy change auditing | Detect disabling logging, widening permissions, or deleting logs |
| Delivery monitoring | Catch stalled deliveries or broken ingestion |
| Separate prod from non-prod | Keep developers out of real customer logs |

Access logs can capture IPs, object keys, timestamps, principals, Referers, and User-Agents depending on format. Treat **log files themselves as sensitive data**, never "harmless metadata."

### 4.3. Console/API Rollout Steps

Operational workflow:

1. Confirm owner and Region of the source bucket.
2. Create or select a compliant target log bucket.
3. Configure delivery/write permissions per official OSS docs.
4. Pick a log prefix and enable server access logging.
5. Save settings and verify the change audit event.
6. Trigger test `PUT/GET/HEAD` calls from a test principal.
7. Wait out the documented delivery interval and verify log files appear.
8. Confirm your parser handles the **real raw format** without silently dropping lines.
9. Configure alerts if log delivery stalls or lags per monitoring capabilities.
10. Codify the validated config in IaC/automation.

Enabling logging is never retroactive—it does not reconstruct historical requests from before activation.

## 5. Reading Access Logs Accurately

Interpret every log record in context:

| Dimension | Question | Caveat |
| --- | --- | --- |
| Timestamp | When did the request occur? | Normalize UTC/timezones |
| Operation/method | GET, PUT, DELETE, LIST, etc.? | HTTP method doesn't always map 1:1 to a single OSS operation |
| Bucket/object key | Which resource? | Keys may contain sensitive names or special encoding |
| HTTP status | 2xx, 3xx, 4xx, 5xx? | 403 has many causes; 404 isn't always an app bug |
| Request ID | Can we trace the exact failure? | Capture exact ID; never fabricate placeholders |
| Principal/identity | Which account/role? | Signed URLs or proxies can mask end-user identity |
| Client IP | Recorded network source? | May be proxy/CDN/NAT IP rather than end-user device |
| Request/response bytes | How much data transferred? | Distinguish object size from partial/network bytes |
| Latency | How long did it take? | Distinguish OSS server time from total client latency |

### 5.1. Distinguishing 403 from 404

**`403 AccessDenied`** can stem from RAM roles/policies, bucket policies, ACLs, Object Lock/conditions, encryption/KMS, or expired/mismatched signed URLs. Furthermore, security designs that hide object existence may return 403 without revealing whether the key exists. Capture both the official OSS error code and Request ID when present.

**`404 NotFound`/`NoSuchKey`** usually indicates a missing key/version, yet can also mean a delete marker, wrong endpoint/key/URL encoding, uncopied data, or RDS-OSS metadata drift. Never wipe data or grant `oss:*` just to bypass errors.

### 5.2. Request ID Connects Systems

OSS requests return an **OSS request ID** in headers/responses/SDK exceptions depending on API version. Log it for troubleshooting without logging signatures, credentials, or file contents.

Example investigation chain:

```text
Client request:
  app_trace_id = trace-72b1
  file_id      = f-1001
  tenant_id    = t-17

Application:
  API GET /files/f-1001
  authorization = allowed
  oss_request_id = <id from OSS response or exception>
  app_status = 502 due to OSS 403

OSS evidence:
  same request ID (if recorded)
  source bucket/key
  operation and HTTP status
  principal / request time

Control-plane audit:
  recent change to RAM role or bucket policy, if any
```

This is synthetic data, not a fixed log format. **App trace ID and OSS request ID are separate identifiers**; they link together only if your application or pipeline explicitly records the mapping.

### 5.3. Time Synchronization

Normalize to UTC inside data lakes/SLS for correlation; convert to Vietnam time (or local timezone) only in ops UIs when needed. Document source timezones and timestamp formats. Never compare raw Java server local timestamps directly against UTC access logs without aligning zones—a multi-hour offset ruins incident timelines.

## 6. OSS Inventory: Object Snapshot, Not Request Log

**OSS Inventory** periodically exports reports listing objects in a bucket per configuration. Records describe key, size, last modified, storage class, encryption/metadata, versions, and other fields supported by the service.

Key distinction:

- **Access log:** what requests *did* to objects.
- **Inventory:** what objects and attributes *existed* in the bucket at snapshot time.

An untouched object from years ago still appears in inventory. A failed `GET` against a nonexistent key appears in access logs (within logging scope) yet produces zero inventory rows.

### 6.1. Normalized Inventory Sample

```csv
bucket,key,size_bytes,last_modified_utc,storage_class,version_id
lab-private-documents,tenants/t-17/invoices/demo-001.pdf,184320,2026-11-01T10:00:00Z,Standard,illustrative-version-1
lab-private-documents,tenants/t-17/exports/tmp-001.csv,5242880,2026-10-02T03:00:00Z,Standard,illustrative-version-2
lab-private-documents,tenants/t-26/invoices/demo-002.pdf,204800,2026-11-03T12:00:00Z,Standard,illustrative-version-3
```

These columns and values represent a **team-normalized sample schema**, not a guaranteed default OSS inventory file format. Inventory outputs may produce manifests and sharded data files in varying formats/fields; consult current specs and clarify versioned/noncurrent inclusion when versioning is enabled.

### 6.2. What Inventory Excels At

1. Finding uncleaned temporary files.
2. Summing object counts and bytes by tenant/prefix/dataset.
3. Spotting huge files or aged files orphaned from business catalogs.
4. Auditing storage classes and encryption status where supported.
5. Reconciling physical OSS objects against RDS metadata before migrations or cleanups.
6. Planning lifecycles, replication/DR, and cost allocation.
7. Measuring copy/migration coverage after accounting for snapshot timing.
8. Inspecting noncurrent versions when supported by inventory scope.

Inventory **is not a real-time query**. To verify a recent upload or deletion, call `HEAD`/`GetObject`/version listings with authorized credentials rather than relying on an older inventory snapshot.

## 7. Designing Inventory Jobs and Output Storage

An inventory configuration specifies:

- **Source bucket** to scan.
- **Whole bucket or specific prefix/scope** per supported filters.
- **Export schedule** supported by OSS and target freshness.
- **Current objects only vs. versioned/noncurrent inclusions** where available.
- **Supported metadata fields** to include.
- **Output format** and manifest/part parser logic.
- **Destination bucket/prefix**, matching Region, permissions, and encryption constraints.
- **Retention** of historical inventory runs.
- **Owners and consumers** with scoped read access.
- **Monitoring** for failed jobs or delayed outputs.

```mermaid
flowchart LR
    Source["OSS source bucket\nprivate documents"] --> Job["Scheduled inventory job"]
    Job --> Dest["Inventory output bucket\nprotected prefix"]
    Dest --> Parse["Validate manifest and files"]
    Parse --> Lake["Normalized inventory table\nsnapshot_date"]
    Lake --> Cost["Storage / cost analytics"]
    Lake --> Audit["Orphan / retention analysis"]
    Lake --> DR["Migration / reconciliation"]
```

**Protect the destination:** inventory listings expose every object key, tenant structure, and data layout. Never write a private bucket's inventory into a public asset bucket/CDN origin or leave output readable by unapproved principals.

### 7.1. Freshness Goals and Report Limits

Scheduled inventory captures a **conditional observation**, not an atomic database-style transaction snapshot across concurrent writes. When diffing two runs, account for scan timing, lag, and objects created or deleted mid-scan.

Key reconciliation tables by `snapshot_date`, `job_id`, or manifest ID. Never merge multiple inventory outputs into one flat current-state table without tracking snapshot periods.

### 7.2. Versioning Alters Object Counts

Versioned buckets store multiple revisions per key. When analyzing:

- Distinguish **logical key counts** from **physical version/object counts**.
- Identify current versions, noncurrent versions, and delete markers per supported fields.
- Account for unpruned old versions in billable storage.
- Remember unversioned key deletes leave older versions intact.
- Respect retention/Object Lock blocking deletions during protection windows.

Never declare "all tenant data deleted" merely because current objects disappeared from inventory—verify all versions, backups, and replicas per policy.

## 8. Distinguishing Metrics, Access Logs, and Audit Trails

OSS integrates with Alibaba Cloud observability and auditing, each source carrying distinct granularity, latency, and scope.

| Source | Question Answered | Granularity | Not a Substitute For |
| --- | --- | --- | --- |
| OSS server access logs | Which bucket/object requests ran, with what status? | Per-request within logging scope | Account-wide control-plane audit |
| OSS inventory | Which keys/sizes/classes/versions exist? | Per-object per scheduled run | Real-time request tracing |
| OSS/CloudMonitor metrics | Are errors, latency, requests, or traffic spiking? | Aggregated dimensions | Individual request logs |
| ActionTrail / audit events | Who/what changed resources and configs? | Supported control/data events | Not a default full data-plane access log |
| SLS / application logs | Which APIs did Spring Boot call for which user/tenant? | App-instrumented business logs | Does not prove OSS object existence without checking OSS |
| Billing reports | How much storage/requests/traffic was consumed? | Usage and cost totals | Per-request access authorization analysis |

### 8.1. ActionTrail Scope

Audit trails track administrative actions (when supported/recorded), such as bucket policy, lifecycle, or logging edits. A `GetObject` access log and a policy-edit event are distinct evidence types. To audit data-plane APIs via ActionTrail, verify **which exact events/APIs ActionTrail supports and explicitly enable data events** rather than assuming all OSS requests appear automatically.

### 8.2. Role of SLS

**Simple Log Service (SLS)** serves as a central search, analytics, and alerting hub once ingestion is configured. Example pipeline:

```text
OSS access log objects
    → parser/ingest pipeline
    → normalized events / index
    → SLS queries, dashboards, alerts

Spring Boot JSON logs
    → application log collection
    → app_trace_id, tenant_id, operation
    → correlated dashboard
```

If OSS supports native real-time logging integration with SLS for your product/account, evaluate that official path over custom batch pipelines—verifying **support, permissions, field mappings, quotas, and costs** rather than assuming it works "out of the box" unconfigured.

## 9. Observability Architecture Across Spring Boot, OSS, and CDN

Users downloading via signed URLs bypass the backend during actual byte transfers:

```mermaid
sequenceDiagram
    actor User as Tenant t-17 Client
    participant API as Spring Boot
    participant DB as RDS
    participant OSS as OSS private bucket
    participant CDN as CDN (optional)
    participant Logs as Access log destination
    User->>API: Request download file f-1001
    API->>DB: Verify tenant ownership + grant
    DB-->>API: Bucket/key metadata
    API-->>User: Short-lived Signed URL
    alt Client calls OSS directly
        User->>OSS: GET signed URL
        OSS-->>User: Object or 4xx
        OSS-->>Logs: Log request per delivery schedule
    else Client routes via CDN
        User->>CDN: GET
        alt Cache HIT
            CDN-->>User: Cached response
        else Cache MISS
            CDN->>OSS: Origin GET
            OSS-->>CDN: Object or 4xx
            CDN-->>User: Response
            OSS-->>Logs: Log origin request
        end
    end
```

**Two critical points:**

1. When the backend issues a signed URL the client never clicks, app logs show "download authorized" while OSS sees **zero actual GETs**.
2. On CDN HITs, OSS origin access logs show **nothing**; measure true end-user downloads via CDN logs/analytics with matching semantics, and never blindly sum CDN hits and origin misses as unique user traffic.

### 9.1. Correlation Data Model

Application events should log non-sensitive context:

```json
{
  "time": "2026-11-29T03:16:00Z",
  "event": "file.download.authorized",
  "trace_id": "trace-72b1",
  "tenant_id": "t-17",
  "file_id": "f-1001",
  "bucket_alias": "private-docs-sg",
  "operation": "GetObject",
  "decision": "allow",
  "actor_type": "authenticated-user"
}
```

When the app calls the OSS SDK directly, also log the SDK-returned **OSS request ID** on success or exception. When only issuing signed URLs, never fabricate a request ID for a client GET that hasn't run.

**Never log full signed URLs**, signature query strings, AccessKeys, session tokens, RDS passwords, or invoice payloads. Use bucket aliases in shared logs while keeping real mappings restricted to authorized internal registries.

## 10. Binding App Traces and OSS Request IDs in Java

This snippet shows **business-context logging via clean abstractions** in Spring Boot without coupling to a specific OSS Java SDK class.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class FileDownloadService {
    private static final Logger log =
            LoggerFactory.getLogger(FileDownloadService.class);

    private final FileMetadataRepository repository;
    private final FileAuthorizer authorizer;
    private final OssGateway gateway;

    public FileDownloadService(
            FileMetadataRepository repository,
            FileAuthorizer authorizer,
            OssGateway gateway) {
        this.repository = repository;
        this.authorizer = authorizer;
        this.gateway = gateway;
    }

    public DownloadResult download(
            String fileId,
            AuthenticatedPrincipal principal,
            String traceId) {

        FileRecord file = repository.requireById(fileId);
        authorizer.assertCanDownload(principal, file);

        try {
            DownloadResult result = gateway.get(
                    file.bucket(), file.objectKey());

            log.info(
                    "event=file_download_result traceId={} tenantId={} fileId={} ossRequestId={} status={}",
                    traceId,
                    file.tenantId(),
                    fileId,
                    result.ossRequestId(),
                    "success");
            return result;
        } catch (OssGatewayException ex) {
            log.warn(
                    "event=file_download_result traceId={} tenantId={} fileId={} ossRequestId={} errorCode={}",
                    traceId,
                    file.tenantId(),
                    fileId,
                    ex.ossRequestId(),
                    ex.errorCode());
            throw ex;
        }
    }
}
```

`FileMetadataRepository`, `FileAuthorizer`, `OssGateway`, `DownloadResult`, and `AuthenticatedPrincipal` are **project-defined interfaces/types**, not a standalone compilable app. A concrete adapter wrapping your OSS Java SDK handles responses, status codes, request IDs, streaming, retries, timeouts, and closing resources properly.

**Avoid logging full `file.objectKey()` on every request** if keys can carry PII or sensitive names. Opaque file IDs and internal tenant IDs suffice for correlation; authorized operators can look up bucket/key via RDS when investigating.

### 10.1. What If the SDK Retries?

One Java business call can emit **multiple physical OSS requests** due to HTTP/SDK retries:

- One `trace_id` can map to multiple OSS request IDs.
- "Client operation count" does not equal OSS billable request count.
- If PUT succeeded before client timeout, retries need idempotency, fixed keys, and overwrite safeguards.
- During debugging, inspect app logs, request IDs, and retry behavior rather than just the final HTTP status.

### 10.2. Memory, Logs, and Privacy

For large uploads/downloads, stream bytes instead of buffering in memory or logging payloads. Never dump object bodies into SLS "for quick debugging," never log byte arrays, and scrub stack traces that might expose signed URLs or auth headers. Scope log reads by role and enforce retention.

## 11. Normalizing Log Data Before Querying

Raw access logs vary in encoding, whitespace, version-specific fields, timezones, and missing attributes. Maintain a **validated normalized schema**.

Illustrative logical table:

| Normalized Field | Type | Purpose |
| --- | --- | --- |
| `event_time_utc` | timestamp | Request timeline |
| `ingest_time_utc` | timestamp | Detect pipeline lag |
| `source_bucket` | string | Target bucket |
| `object_key` | string | Accessed object (restrict read access) |
| `operation` | string | Operation type |
| `http_status` | integer | 2xx/4xx/5xx outcomes |
| `request_id` | string | Pinpoints single OSS request |
| `principal_id` | string | Recorded identity (if present) |
| `remote_ip` | string | Client IP seen by OSS |
| `response_bytes` | bigint | Traffic metering |
| `latency_ms` | number | Latency where recorded |
| `source_log_object` | string | Source log object for lineage |
| `parser_version` | string | Tracks parsing rules |

**Keep both timestamps:** request time for activity, ingest time for pipeline lag. Plotting late-arriving logs by ingest time creates phantom request spikes.

### 11.1. Data Hygiene and Error Controls

- Parse strictly per **real raw log specs**—never split blindly on spaces if fields contain quoted/escaped values.
- Track schema version, parser version, and source object.
- Monitor row counts, invalid lines, duplicates, and ingest lag.
- Never silently drop requests with Unicode or encoded slashes in keys.
- Mask/redact sensitive fields only per approved privacy policy so investigations remain viable.
- Deduplicate re-ingested files using request ID + context rather than assuming request ID alone is globally unique across all systems.
- Route unparseable lines to a secured dead-letter/quarantine dataset rather than silently dropping them and reporting "zero 403s."

### 11.2. Raw Zone vs. Analytics Zone

Tiered storage layout:

```text
raw/oss-access/source=docs/yyyy/mm/dd/...
    -> raw logs, narrow access, dedicated retention

normalized/oss-access/date=YYYY-MM-DD/...
    -> normalized, schema-checked, partitioned data

aggregates/daily-bucket-summary/...
    -> GET/PUT/403/404 counts, bytes, latency, tenant breakdown
```

Every tier needs an explicit retention/deletion policy. Never purge raw logs before investigation windows close, yet avoid retaining PII-bearing raw logs indefinitely without justification.

## 12. Querying Requests with SQL

The queries below target the **hypothetical `oss_access_normalized` table** above once loaded into a compatible SQL engine. **They are not native OSS SQL APIs** and are not guaranteed to run verbatim in SLS SQL, MaxCompute, or EMR without dialect/schema adjustments.

### 12.1. Daily HTTP 4xx/5xx Rates

```sql
SELECT
    CAST(event_time_utc AS DATE) AS event_date,
    source_bucket,
    COUNT(*) AS requests,
    SUM(CASE WHEN http_status BETWEEN 400 AND 499 THEN 1 ELSE 0 END)
        AS http_4xx,
    SUM(CASE WHEN http_status BETWEEN 500 AND 599 THEN 1 ELSE 0 END)
        AS http_5xx
FROM oss_access_normalized
WHERE event_time_utc >= TIMESTAMP '2026-11-01 00:00:00'
  AND event_time_utc <  TIMESTAMP '2026-12-01 00:00:00'
GROUP BY CAST(event_time_utc AS DATE), source_bucket
ORDER BY event_date, source_bucket;
```

**Interpretation:** rising 4xx/5xx counts warrant triage; 404s may reflect missing client keys, while 403s point to permissions or anomalous probing. Never lump all 4xxs together and blame OSS availability. Adjust explicitly if your engine returns non-UTC timestamps.

### 12.2. Hot Operations and Objects

```sql
SELECT
    source_bucket,
    object_key,
    operation,
    COUNT(*) AS request_count,
    SUM(COALESCE(response_bytes, 0)) AS total_response_bytes
FROM oss_access_normalized
WHERE event_time_utc >= TIMESTAMP '2026-11-28 00:00:00'
  AND event_time_utc <  TIMESTAMP '2026-11-29 00:00:00'
  AND http_status BETWEEN 200 AND 299
GROUP BY source_bucket, object_key, operation
ORDER BY request_count DESC;
```

**Caveat:** top objects in **origin logs** may not match top end-user downloads if CDN cache HITs absorb most traffic. Object keys may also expose PII—shared dashboards should group by prefix or pseudonymize keys.

### 12.3. Spotting Unusual 403 Sources

```sql
SELECT
    remote_ip,
    principal_id,
    source_bucket,
    COUNT(*) AS forbidden_requests
FROM oss_access_normalized
WHERE http_status = 403
  AND event_time_utc >= TIMESTAMP '2026-11-29 00:00:00'
  AND event_time_utc <  TIMESTAMP '2026-11-30 00:00:00'
GROUP BY remote_ip, principal_id, source_bucket
HAVING COUNT(*) >= 20
ORDER BY forbidden_requests DESC;
```

The threshold `20` is strictly a lab example. Production baselines must account for source, time of day, principal, CDN/NAT gateways, and auth behavior. One NAT IP can serve thousands of legitimate users—never auto-block IPs solely from high 403 counts here.

### 12.4. Latency by Operation

```sql
SELECT
    source_bucket,
    operation,
    COUNT(*) AS observed_requests,
    AVG(latency_ms) AS avg_latency_ms,
    MAX(latency_ms) AS max_latency_ms
FROM oss_access_normalized
WHERE latency_ms IS NOT NULL
GROUP BY source_bucket, operation;
```

Average and max never replace p95/p99. Compute percentiles where your SQL engine supports them, and remember **OSS server latency** differs from total user download time over the Internet, CDN, or Spring Boot.

## 13. Analyzing Inventory with SQL

Assume the pipeline loads normalized inventory into:

```text
oss_inventory_normalized(
  snapshot_date,
  bucket,
  key,
  size_bytes,
  last_modified_utc,
  storage_class,
  version_id,
  is_current_version,
  is_delete_marker
)
```

Fields like `is_current_version` and `is_delete_marker` belong only if your live inventory output actually provides them; otherwise leave null/omitted and avoid drawing version conclusions.

### 13.1. Total Storage by Prefix/Tenant

```sql
SELECT
    bucket,
    CASE
        WHEN key LIKE 'tenants/t-17/%' THEN 't-17'
        WHEN key LIKE 'tenants/t-26/%' THEN 't-26'
        ELSE 'other'
    END AS tenant_group,
    COUNT(*) AS object_rows,
    SUM(size_bytes) AS total_bytes
FROM oss_inventory_normalized
WHERE snapshot_date = DATE '2026-11-28'
GROUP BY
    bucket,
    CASE
        WHEN key LIKE 'tenants/t-17/%' THEN 't-17'
        WHEN key LIKE 'tenants/t-26/%' THEN 't-26'
        ELSE 'other'
    END
ORDER BY total_bytes DESC;
```

This illustrates **two tenants only**. In a SaaS with thousands of tenants, use a normalized key parser joined against your RDS/warehouse tenant registry rather than hand-written `CASE` statements. On versioned buckets, clarify whether totals reflect current versions, all versions, or billable storage per product rules.

### 13.2. Locating Aged Temporary Files

```sql
SELECT bucket, key, size_bytes, last_modified_utc
FROM oss_inventory_normalized
WHERE snapshot_date = DATE '2026-11-28'
  AND key LIKE 'tenants/%/exports/temp/%'
  AND last_modified_utc < TIMESTAMP '2026-10-01 00:00:00'
ORDER BY last_modified_utc;
```

**Never delete immediately from this query.** Check retention, ownership, active multipart/processing jobs, legal holds, versioning, and app events. Because inventory lags, a file might have moved, changed, or already expired—always revalidate live before deleting.

### 13.3. Reconciling Inventory with RDS Metadata

With `file_records(file_id, tenant_id, bucket, object_key, state)`, join snapshots via data integration:

```sql
SELECT
    f.tenant_id,
    f.file_id,
    f.bucket,
    f.object_key,
    f.state
FROM file_records_snapshot f
LEFT JOIN oss_inventory_normalized i
       ON i.bucket = f.bucket
      AND i.key = f.object_key
      AND i.snapshot_date = DATE '2026-11-28'
WHERE f.state = 'AVAILABLE'
  AND i.key IS NULL;
```

This yields an **investigation list**, not automatic proof of lost objects. A fresh upload may post-date the inventory snapshot, or RDS and inventory timestamps may differ. Next steps: run authorized OSS `HEAD`, check versioning/delete markers, endpoints/Regions, and migration logs.

## 14. Joining Inventory and Access Logs

To locate large objects that are rarely read, join **inventory** with a multi-day access log window:

```text
Inventory (snapshot T):
  object key, size, last modified, storage class

Access logs (window T-30d → T):
  object key, GET count, response bytes

Join on:
  bucket + exact object key (+ version if both sources provide it)
```

Use cases:

- Recommend storage-class transitions after checking lifecycles and retrieval SLAs.
- Spot hot public assets suited for CDN offloading.
- Flag stale multipart/temporary exports for cleanup.
- Profile object access patterns per tenant.

**Interpretation risks:**

1. An object with zero OSS GETs may be served heavily via CDN cache HITs.
2. If logging wasn't active for the full 30 days, "0 GETs" proves nothing.
3. An issued signed URL never clicked produces zero GETs; issuance lives in app logs.
4. Inventory captures one instant while access logs span weeks; object versions may have changed meanwhile.
5. Exact-key joins must normalize URL encoding and operation types accurately.

Report **"no observed OSS accesses in the captured log set"** rather than **"nobody ever used this file."**

## 15. Tracking Multiple Tenants and Environments

In shared buckets partitioned by `tenants/<id>/...`, bucket-level metrics alone cannot isolate tenant traffic. Combine logs and business metadata:

| Source | How to Attribute Tenant | Limitation |
| --- | --- | --- |
| Inventory | Parse trusted tenant ID in key and join registry | Valid only if naming convention stays strict |
| OSS access log | Parse prefix/key, map role/principal and context | Requests to shared assets don't map 1:1 to tenants |
| Spring Boot logs | Tenant from authenticated principal, file ID, and trace | Direct signed-URL GETs bypass Spring Boot |
| CDN logs | Routing/key/path or signed token mapping if feasible | CDN HITs never reach OSS origin logs |
| Billing | Bucket/Region/account allocated via internal meters | Not every charge splits cleanly per tenant |

**Avoid tenancy mistakes:** never attribute tenants from untrusted client query strings. Server-generated keys and RDS metadata define ownership. Restrict viewer access on key-bearing logs since keys can leak customer identities or workflows.

### 15.1. Separating Prod and Non-Prod

Production logs must never land in buckets readable by non-prod developers by default. Separate cleanly:

```text
prod-docs-bucket     → prod-audit-bucket / access/prod-docs/
stg-docs-bucket      → nonprod-log-bucket / access/stg-docs/
dev-sandbox-bucket   → nonprod-log-bucket / access/dev-sandbox/
```

This is a logical naming convention—verify target bucket, Region, and exact OSS permissions. Across accounts, use tested cross-account policies rather than broad admin grants.

### 15.2. Tenant-Specific Log Retention

Avoid creating a log bucket per tenant if quotas/costs don't justify it. However, when contracts demand different audit access or retention per tenant, consider dedicated buckets/prefixes or partitioned data lakes with enforced access and lifecycle controls—proving isolation at storage/analytics layers rather than relying on dashboard UI filters.

## 16. Security, Privacy, and Compliance When Storing Logs

Access logs and inventories are both valuable and sensitive:

- IPs and timestamps can qualify as personal data under regulations.
- Object keys can reveal emails, filenames, customer codes, contract numbers, or tenant IDs.
- Request URIs/queries may hold remnants of signed URLs and tokens; never expose raw logs on public dashboards.
- Access logs reveal user/principal behavior and should be access-controlled strictly by purpose.
- Inventories reveal data layouts and customer file volumes.

**Design safeguards:**

1. Separate raw logs from anonymized/aggregated datasets.
2. Apply RAM least privilege, TLS/at-rest encryption, and KMS as needed.
3. Restrict exports, downloads, and dashboard sharing.
4. Set retention aligned with audit needs, legal mandates, and privacy limits.
5. Audit who edits log bucket policies, deletes log objects, or changes inventory jobs.
6. If analyzing IPs, aggregate or restrict access per data policy.
7. Never log complete signed URLs, secrets, or file bodies in app logs.
8. Test anonymous access and cross-environment isolation.
9. If a log bucket is discovered exposed, trigger incident response—lock access and audit exposure before deleting evidence.
10. Keep logs, replicas, and backups within mandated data residency boundaries.

### 16.1. Preventing Tampering/Deletion of Evidence

When audit evidence must remain immutable for a fixed period, evaluate **versioning, Object Lock/retention controls, and auditing** per service capabilities—never assume a private ACL alone suffices. Under mandatory retention, verify deletion rules for objects, noncurrent versions, delete markers, and admins.

A lifecycle rule purging logs after N days can violate legal or investigative holds. Review retention edits with auditing and plan for unexpected log growth.

### 16.2. Avoiding Accidental Secret Logging

Some apps pass signatures, tokens, or auth flags in query strings. **Never claim raw OSS access logs do or do not capture specific query parameters** without inspecting real output first. Configure pipelines so raw logs stay locked down while daily queries use sanitized fields. Where regulations require keeping raw logs intact, tighten access rather than stripping investigative context blindly.

## 17. Cost of Logs, Inventory, and Analytics

Enabling observability creates additional charges:

| Component | Cost Drivers to Measure |
| --- | --- |
| OSS log objects | Storage bytes and applicable PUT/GET/LIST calls |
| Inventory output | Storage and inventory job charges per service pricing |
| SLS ingest/index | Ingest volume, storage, indexing, queries, and alerts |
| Data lake/warehouse/compute | Scanned GB, batch compute time, partitioning overhead |
| Cross-region copies | Transfer/replication and destination charges if configured |
| KMS | Key usage and cryptographic API calls |
| CDN logs | Separate log pipeline for end-user traffic |
| Backup/retention | Versioning, object lock, noncurrent versions |
| Auditing/monitoring | Metrics/logs and tooling per plan/Region |

Review **current pricing** for your exact Alibaba Cloud product, Region, and plan. Never claim access logging or inventory is totally free—storing, reading, transferring, and querying outputs all incur potential costs.

### 17.1. Logical Estimation Example

Suppose a bucket serves 20 million requests/month and normalized records average 400 bytes:

```text
20,000,000 requests × 400 bytes ≈ 8,000,000,000 bytes
≈ 8 GB (decimal) of event data, excluding overhead/replicas/indexes

Total observability cost:
  raw log storage
+ ingest/indexing
+ queries/dashboards/alerts
+ aggregate storage
+ transfer traffic
+ KMS/replication if any
```

**400 bytes/record is purely an exercise assumption**, not real OSS raw log size. Actual size varies with schema, compression, traffic, User-Agents, paths, and service overhead. Measure real samples before locking budgets and retention.

### 17.2. Cutting Costs Without Losing Investigative Power

- Retain raw logs per approved windows; normalize and partition by date/bucket.
- Power common dashboards from hourly/daily aggregates instead of scanning raw logs repeatedly.
- Cap high-cardinality tags like request ID or object key in CloudMonitor metrics.
- Move aged logs to colder storage classes aligned with retrieval needs.
- Enable sampling **only on analytics streams permitting it**—never drop audit-mandated records.
- Watch for duplicate inventory runs or re-ingested pipelines.
- Set quotas, budgets, and alerts across SLS, OSS log buckets, and data lakes.

**Never delete critical security logs just to trim a bill** without checking retention and incident needs.

## 18. Operational Dashboards and Alerts

Useful dashboards separate **business performance**, **access errors**, **data footprint**, and **pipeline health**.

### 18.1. HTTP/OSS Request Dashboard

- Request count by operation and bucket.
- 2xx/4xx/5xx rates over time.
- 403/404 rates and anomalous top principals/IPs where available.
- Response bytes and average/p95 latencies per available fields.
- SDK/app retry counts.
- Direct OSS requests vs. CDN origin fetches where distinguishable.

### 18.2. Inventory/Capacity Dashboard

- Object counts and total bytes by bucket, prefix, and storage class.
- Current vs. noncurrent version ratio where available.
- Footprint of temp files and retention-overdue objects.
- Top tenants by bytes when mappings are reliable.
- Discrepancies between RDS metadata and inventory.
- Rate of `AVAILABLE` records failing spot-check `HEAD`s.
- Replication backlog/status if supported.

### 18.3. Pipeline Health Dashboard

- Delay from request timestamp to pipeline ingestion.
- Count of newly delivered log objects versus expectations.
- Timestamp of last completed inventory run.
- Missing output/manifest files or schema parse errors.
- Row counts, duplicate rates, and invalid parse rates.
- Gaps caused by lifecycle, permissions, wrong Region, or bad endpoints.
- Pipeline retries/DLQs and days since last snapshot.

### 18.4. Thresholded Alerts with Context

| Alert | Signal | Check Before Concluding |
| --- | --- | --- |
| 403 spike | 403 rate above baseline | Recent deploy, IAM edit, expired signed URLs |
| OSS 5xx spike | 5xx rate or latency over threshold | Service health, endpoint/network/client retries |
| Delayed log delivery | Missing fresh logs past SLA | Don't confuse zero traffic with broken pipeline |
| Inventory job failed | Missing manifest/snapshot on schedule | Job config, target permissions, quotas, Region |
| Rapid capacity growth | Bytes/object count outpacing trend | New release, versioning churn, upload leak, multipart |
| Retention drift | Aged objects past schedule in inventory | Lifecycle rules, holds/exceptions, parser bugs |
| Policy altered | Sensitive config audit event | Check for approved change ticket |
| SLS bill spike | Ingest/index/retention over budget | Log volume, heavy queries, high-cardinality indexes |

Never lock accounts or delete objects automatically from a single alert anomaly. Route alerts through triage, owners, and verification runbooks.

## 19. Runbook: Investigating an OSS 403 in Spring Boot

**Scenario:** a user in tenant `t-17` reports invoice download failures.

### 19.1. Gather Application-Side Evidence

1. Record UTC time window, file ID, tenant ID, trace ID, and HTTP status returned to client.
2. Check authorization: does RDS/business ACL allow this principal to view the file?
3. Identify exact bucket, Region, object key, and version used by the backend.
4. If the backend called OSS directly, grab the OSS request ID from the response/exception.
5. For signed URLs, confirm method/host/key/TTL and whether the client actually sent the GET—never paste full signed URLs into tickets.
6. Check recent deploys, credential rotations, or edits to RAM roles, bucket policies, or KMS.

### 19.2. Cross-Check OSS Evidence

1. Query **source bucket** access logs in that window, filtering by operation/status/request ID.
2. If logs haven't arrived, check delivery lag and pipeline health before assuming zero requests.
3. Inspect exact OSS error details via request ID through authorized diagnostic channels.
4. Check ActionTrail/audit events for policy edits.
5. Verify RAM/STS/bucket policy/ACL/KMS permissions for the actual principal.
6. If behind CDN, check HIT/MISS status and origin request logs.
7. For missing objects, run authorized `HEAD`/version listings and diff against RDS/inventory.

### 19.3. Fix and Re-Verify

- Fix the exact permission or object mapping—never grant `oss:*`.
- Test the same file with both an authorized principal and an unauthorized principal to verify isolation.
- Re-check HTTP statuses, audit logs, and request IDs afterward.
- If caused by incomplete uploads, fix verification so records never mark `AVAILABLE` early.
- Update runbooks, dashboards, and tests to prevent regression.

**Incident closeouts require evidence:** exact timestamp, failing layer, error code, actor/context, and verified fix—never write "OSS broke" when a signed URL simply expired.

## 20. Lab: Enabling Logging, Inventory, and Analyzing a Test Bucket

**Prerequisites:** authorized Alibaba Cloud account permitting bucket creation and OSS logging/inventory configuration, supported Region, cost budgets/alerts, and mock principals. Never use production buckets, real customer data, or sensitive credentials.

### 20.1. Set Up Source and Target

Provision or use dedicated buckets for:

```text
Source bucket (private):      lab-documents-<unique-suffix>
Access log destination:       lab-observability-<unique-suffix>
Inventory output prefix:      inventory/source=lab-documents/
Access log output prefix:     access/source=lab-documents/
Application tenant IDs:       t-17, t-26 (synthetic)
```

Use globally valid OSS names. If sharing one target bucket for both outputs, check feature support, Region rules, writer rights, and prefix separation. Grant reads strictly to lab operators; keep targets private.

### 20.2. Generate Synthetic Objects and Requests

Upload test objects:

```text
tenants/t-17/invoices/demo-001.pdf
tenants/t-17/exports/temp/export-001.csv
tenants/t-26/invoices/demo-002.pdf
public-assets/logo-v1.svg
```

Files contain synthetic data only. Execute a sequence:

1. Valid `PutObject` for tenants `t-17` and `t-26`.
2. Several valid `GetObject` calls.
3. `HeadObject` on an existing key.
4. Request a nonexistent key to trigger not-found errors.
5. Use an **intentionally unauthorized principal** to generate a denied request.
6. If versioning is on, upload a second revision of a lab object.
7. Never break security policies or open public access just to produce logs.
8. Record UTC timestamps, source bucket, demo principal, and outcomes.

When calling via `ossutil` or SDKs, use current syntax and scoped credentials—never embed access keys directly in commands saved in shell history or reports.

### 20.3. Enable and Verify Access Logging

1. Enable logging from source bucket to target/prefix via official UI/API.
2. Verify target writer permissions, Region, and encryption.
3. Re-run the request sequence after enabling logging.
4. Wait through the documented delivery schedule.
5. Confirm log files appear in the target bucket.
6. Inspect the actual raw format and map a parser into the normalized schema.
7. Match a `403` or `404` test request back to its request ID where recorded.
8. Measure delivery lag in minutes/hours (never assume real-time).

### 20.4. Enable Inventory

1. Create an inventory configuration on the source bucket with appropriate scope, metadata, and output settings.
2. Pick a supported schedule and protected target prefix.
3. Wait for completion; inspect the manifest/outputs and read rights.
4. Parse one snapshot into the normalized table.
5. Sum object counts, total bytes, prefixes, storage classes, and versions where available.
6. Upload another object afterward and note why the prior snapshot lacks it.
7. For live state checks, use authorized OSS `HEAD`/List calls.

### 20.5. Build Reports and Alerts

- Top 403/404 operations by source.
- Request counts and response bytes by operation.
- Object counts/bytes by tenant prefix.
- Reconcile one inventory item against a mock RDS record.
- Check growth of temporary files and items needing review.
- Design alerts for log delivery lag and overdue inventory snapshots.
- Estimate expected budget for target storage, queries/ingest, and retention.

### 20.6. Acceptance Matrix

| Check | Expectation |
| --- | --- |
| Correct source/target | Never logs into production or public buckets |
| Access logging enabled | Log files arrive per supported schedule |
| GET/PUT/HEAD tests | Operations recorded within logging scope |
| 403/404 requests | Root cause traceable via request ID/identity/context where present |
| Parser | Reads real raw format without silent row drops |
| Inventory | Scheduled outputs match manifest and verified schema |
| `t-17`/`t-26` prefixes | Tenant object stats never cross-contaminate |
| Versioning | Distinguishes current vs. all versions if applicable |
| Auth | Principal `t-26` cannot read `t-17` data |
| CDN | Understands OSS origin logs omit edge HITs |
| Log bucket privacy | Anonymous GET blocked; proper RAM roles |
| Monitoring | Alerts separate zero traffic from pipeline lag |
| Cost | Models storage, requests, and analytics spend |
| Cleanup | Lab resources cleaned per policy without wiping retained evidence |

## 21. Decision Matrix: Which Source for Which Goal?

| Goal | Primary Source | Supporting Sources |
| --- | --- | --- |
| Debug a failed OSS call | SDK response/exception + OSS request ID | Access logs, RAM/bucket policies, ActionTrail |
| Identify principal accessing an object | Access logs (if field supported) | App auth logs, STS/role events |
| Investigate public bucket exposure | Audit/control-plane events | Bucket policy snapshots, resulting access logs |
| Catch sudden 5xx spikes | CloudMonitor/metrics and real-time logs if available | Batch access logs |
| Sum capacity by prefix | Inventory | Billing/storage metrics and live listings |
| Find abandoned tenant files | Inventory + RDS metadata | `HEAD`, lifecycle, version listings |
| Estimate per-tenant costs | Inventory + request/traffic logs + business metadata | Actual billing, CDN logs |
| Measure CDN asset downloads | CDN access logs/analytics | OSS origin logs to measure MISS/origin load |
| Verify DR replication coverage | Replication monitoring + object checks | Source/target inventories and RDS metadata |
| Determine when an object was deleted | Access/audit logs per scope + versioned state | RDS business logs, object metadata |
| Prove observability pipeline health | Output freshness, ingest metrics, parser DLQs | Synthetic test requests, inventory schedules |

Picking the right source prevents two classic mistakes: **using inventory instead of access logs** or **quoting OSS origin requests as total user downloads when CDN caches most traffic**.

## 22. Production Checklist for OSS Observability

- [ ] Buckets classified by environment, tenant group, and Region with clear owners.
- [ ] Access logging, inventory, and metric coverage defined per bucket tier.
- [ ] Source/target buckets and prefixes verified for permissions, Region, and feature support.
- [ ] Log/inventory buckets private with encryption and Block Public Access configured.
- [ ] Least-privilege RAM roles for writers/consumers; no wildcards on app runtimes.
- [ ] Log retention, inventory retention, and legal requirements formally approved.
- [ ] Monitoring tracks log delivery lag, inventory job health, parser errors, and missing data.
- [ ] Raw logs and normalized analytics preserve lineage, schema, and version tracking.
- [ ] Object keys, IPs, and requesters in logs protected per data privacy policy.
- [ ] Signed URLs, AccessKeys, tokens, DB passwords, and file bodies excluded from app logs.
- [ ] Correlation between app trace IDs and OSS request IDs implemented where feasible.
- [ ] Dashboards track 4xx/5xx, request counts, latency, bytes, and storage growth.
- [ ] Reporting separates direct traffic, CDN HITs, and CDN origin MISSes.
- [ ] Inventories carry explicit timestamps and version scopes; stale snapshots never treated as live truth.
- [ ] Runbooks cover 403, 404, 5xx, missing data, and suspicious requesters.
- [ ] Drift detection covers access logging, bucket policies, and audit controls.
- [ ] Lifecycle, versioning, and restore plans cover log and inventory buckets too.
- [ ] Billing/usage reports reconcile against observability cost estimates.
- [ ] Tests prove unauthorized principals cannot read private logs or inventories.
- [ ] Failure drills cover broken pipelines, delayed logs, and stale snapshots.
- [ ] Reporting completion alone is never treated as a full compliance/security audit without verifying all control layers.

## 23. Self-Check Questions and Design Exercise

1. How do access logs and OSS Inventory differ?
2. Why doesn't "file exists in inventory with zero GETs in access logs" prove the file goes unused?
3. Why do OSS access logs miss CDN cache HITs?
4. How do OSS request IDs and Spring Boot trace IDs differ, and how do you correlate them?
5. What security controls must a logging target bucket enforce?
6. Why shouldn't application runtime roles read raw access logs?
7. On which prefixes can inventory help find expired files, and when must you re-run `HEAD`/List before deleting?
8. How should multi-version object capacity be reported in inventory analyses?
9. Does a spike in 403s prove an attack? What else must you check?
10. ActionTrail traces bucket policy changes, yet which request logs can it not replace?
11. With signed URLs, why doesn't "URL issued" prove a file was downloaded?
12. When zero access logs arrive for hours, how do you distinguish low traffic from a broken delivery pipeline?
13. What privacy risks arise when object keys embed emails or personal record IDs?
14. Why is raw log GB insufficient for budgeting observability costs?
15. Why can RDS metadata and OSS inventory diverge after uploads or migrations?
16. What lag caveats apply when comparing inventories across two Regions to verify replication?
17. With 2,000 tenants in a shared bucket, how do you avoid cost allocations relying on client-sent tenant IDs?
18. When should you use CloudMonitor metrics instead of waiting for batch logs?
19. How do you protect the integrity of audit evidence?
20. How do you test access logging and inventory in a lab without exposing real customer data?

**Capstone Exercise:** An invoice management platform runs Spring Boot on ECS/ALB; RDS maps `file_id → object_key`; invoices reside in private OSS while public images go through CDN. The system spans `dev`, `staging`, `prod`, with prefix-isolated tenants. Design:

1. Source buckets and log/inventory target buckets by environment/Region.
2. RAM/STS permissions and protection for raw logs and inventories.
3. Correlation across application traces, OSS request IDs, and CDN events.
4. Normalized schema and dashboard queries for 403/404s, hot objects, and storage growth.
5. Snapshot-dated reconciliation between RDS metadata and OSS inventory.
6. Pre-cleanup verification across versioning, lifecycle, and overdue objects.
7. Alerts for delivery lag, parser failures, and log budget overruns.
8. Runbook for invoices marked present in RDS yet returning OSS 404.
9. Data-redaction controls keeping IPs, tenants, and filenames out of shared dashboards.
10. Validation ensuring observability **never misreports** CDN traffic or data freshness.

**Pass criteria:** learners distinguish request evidence, object snapshots, metrics, and audit events; implement logs/inventory with least privilege; interpret sources and caveats accurately; and deliver cost-conscious dashboards/runbooks without leaking customer data.

## 24. Official Documentation to Consult in Production

Prioritize documentation matching your exact **Alibaba Cloud OSS product, Region, and API/Console version**:

- **OSS Server Access Logging:** request scope, formats/fields, destination buckets, target permissions, log prefixes/delivery latency, enabling/disabling logging.
- **OSS Inventory:** creating configurations, schedules, output manifests, supported fields/formats, versioning scopes, target requirements, job status.
- **OSS Monitoring / CloudMonitor:** request rates, latency, 4xx/5xx, storage/object metrics, granularity, data delays, and alert rules.
- **Alibaba Cloud Simple Log Service:** ingestion/indexing, dashboards, query dialects, retention, alerting, and pricing.
- **Alibaba Cloud ActionTrail:** supported OSS control-plane/data-plane events, filtering, retention, and audit setup.
- **OSS RAM Policies / STS / Bucket Policy / Block Public Access:** securing log buckets and inventory outputs, scoped list/read/write permissions.
- **OSS Versioning / Lifecycle / Object Lock:** noncurrent versions vs. delete markers, retention, and compliant deletions.
- **OSS Replication / OSS Inventory / Billing:** regional residency, replication lag, storage classes, request metering, and cost allocation.
- **Alibaba Cloud CDN:** access logs and distinguishing edge HITs from OSS origin fetches.
- **Spring Boot / OSS Java SDK:** request IDs, HTTP exceptions, retries, streaming, privacy-safe logging, and correlation IDs.

**Final principle:** **Access logs record observed requests; inventory captures object state per snapshot; metrics show trends; audit events track configuration changes; application logs provide business context.** Only by combining layers properly—while respecting each source's lag and scope—can you operate OSS buckets securely, measure costs accurately, and investigate incidents reliably.
