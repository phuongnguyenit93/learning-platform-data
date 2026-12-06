# Protecting Sensitive Data in Logs, Metrics, and Diagnostic Information

Observability helps operations teams understand system behavior through logs, metrics, traces, Kubernetes Events, and diagnostic data. These datasets are typically collected centrally, retained longer than Pod lifespans, and shared across teams. If an application accidentally writes tokens, passwords, session cookies, or personal data into telemetry, a minor logging mistake turns into a platform-wide data exposure incident.

Protecting telemetry must start at data creation. Never log full requests/responses hoping downstream pipelines will strip every sensitive field. Data may pass through stdout, node log files, agents, queues, collectors, exporters, indexes, trace backends, backups, and support downloads before the final filter ever runs.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, workloads are continuously deployed and replaced across clusters. Logs and metrics track rollouts, scheduling, self-healing, and incidents, yet they can also leak configuration, identities, topology, and user data. This lesson covers minimizing data at the source, sanitizing logs/metrics/traces, restricting access, and managing diagnostic data lifecycles.

## 1. Why Can Telemetry Become a Data Leak Source?

Telemetry is shipped off Pods so it stays queryable after Pods are deleted. A single log line can traverse many components:

~~~mermaid
flowchart LR
    A["Application / container"] --> B["stdout / stderr"]
    B --> C["Node log files"]
    C --> D["Agent / Collector"]
    D --> E["Queue / buffer"]
    E --> F["Log or trace backend"]
    F --> G["Index, dashboard, alert"]
    F --> H["Archive / backup / export"]
    G --> I["Operators and support teams"]
    H --> J["Diagnostic bundle / external share"]
~~~

A sensitive value written at the first step can proliferate into multiple copies. Deleting a record from a dashboard does not erase copies sitting in queues, archives, backups, or exports downloaded by users.

### Data Frequently Logged by Mistake

- Authorization headers, cookies, session IDs, bearer tokens, and API keys.
- Database passwords, connection strings, private keys, and environment credentials.
- Emails, phone numbers, physical addresses, usernames, or customer IDs.
- Request/response bodies, forms, uploaded files, and message payloads.
- Payment, financial, or sensitive business records.
- SQL statements containing literal values, query parameters, or user input.
- Full URLs with query strings holding tokens, emails, or verification codes.
- File paths, bucket names, tenant names, internal hostnames, and infrastructure topology.
- Stack traces or exception messages exposing configuration values and input data.

Not every identifier is a secret, but stable identifiers can link many activities to a person or tenant. Classify data by identifiability, linkability, and impact if exposed.

## 2. Classifying Data Before Deciding to Record It

A telemetry policy should specify which fields are allowed, which must be transformed, and which must never be collected.

| Data category | Examples | Default handling |
|---|---|---|
| Non-sensitive operational | Service name, version, namespace, HTTP status class | May be recorded per approved schema |
| Technical identifiers | Pod UID, trace ID, request ID, node name | Record only when needed for investigation; restrict access and retention |
| Personal data | Email, phone number, address, name | Omit from telemetry or replace with a token |
| Authentication secrets | Passwords, API keys, cookies, bearer tokens, private keys | Never record; if found, redact and handle as a security incident |
| Business payloads | Order contents, payment details, message payloads | Record minimal metadata only; never log payloads by default |
| Sensitive infrastructure data | Internal IPs, hostnames, database names, cloud resource IDs | Record only within required scope; restrict viewers |
| Deep diagnostic data | Heap dumps, core dumps, environment dumps, packet captures | Collect only with approval, store separately with short retention |

### Data Minimization Principle

Before adding a field to logs or traces, ask:

1. Which specific operational question does this field answer?
2. Can a status, error code, or event type replace the raw value?
3. Does the value need to persist across multiple requests or days?
4. Who needs access and for how long?
5. If exposed, could outsiders identify users, steal credentials, or infer topology?

Without a clear operational purpose, do not collect the field. Collecting less data upfront is safer and cheaper than scrubbing copies after replication.

## 3. Designing Safe Structured Logging

Structured logging stores logs as named, typed fields, typically in JSON. This simplifies filtering, aggregation, and per-field policy enforcement.

Example of a suitable operational log:

~~~json
{
  "timestamp": "2026-12-02T10:15:30Z",
  "severity": "INFO",
  "service.name": "orders-api",
  "service.version": "2.4.1",
  "deployment.environment": "production",
  "event.name": "order.accepted",
  "http.request.method": "POST",
  "http.route": "/v1/orders",
  "http.response.status_code": 202,
  "duration_ms": 42,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "req-7c1f..."
}
~~~

This example captures route template, status, duration, and correlation identifiers for request tracing. It omits raw bodies, authorization headers, cookies, and payment details.

### Log Route Templates Instead of Full URLs

Do not log full URLs by default:

~~~text
/reset-password?email=person@example.com&token=secret-value
~~~

Log the route template and non-sensitive attributes instead:

~~~json
{
  "http.route": "/reset-password",
  "http.request.method": "POST",
  "http.response.status_code": 204
}
~~~

Query strings can hold access tokens, emails, password reset codes, or search terms. If diagnosing a parameter is required, log only the parameter name or an explicitly normalized, allowlisted value.

### Never Log Full Request and Response Bodies

Debug middleware often dumps headers, bodies, or form data. Never enable such middleware in production without a strict field allowlist. If partial payload logging is truly needed:

- Select only fields with a concrete operational purpose.
- Strip credentials, personal information, and unnecessary business data.
- Enforce size and data-type limits.
- Never log uploaded files, message contents, or payment fields.
- Use error codes and processing states instead of raw payloads.

### Use Stable Error Codes

Never pass raw exceptions or user input directly into metric or log messages if they might contain secrets. Use stable error codes and store sanitized stack traces under restricted access.

Example:

~~~json
{
  "severity": "ERROR",
  "event.name": "dependency.request_failed",
  "error.type": "DatabaseUnavailable",
  "error.code": "DB_CONNECT_TIMEOUT",
  "dependency.name": "orders-db",
  "retryable": true
}
~~~

Detailed exceptions may be logged separately only after stripping connection strings, SQL parameters, sensitive file paths, and payload contents.

## 4. Redaction, Masking, Tokenization, and Hashing

Data transformation techniques serve different goals. Choosing the wrong one breaks investigations or creates a false sense of security.

| Technique | Result | When suitable | Limitations |
|---|---|---|---|
| Redaction | Drops field or replaces with `[REDACTED]` | Credentials, cookies, private keys | Removed values cannot be queried |
| Masking | Retains a portion, e.g., `xxxx1234` | Limited visual identification | Remaining characters may still identify records in small datasets |
| Tokenization | Replaces value with a vault-backed lookup token | Need event correlation without storing raw values | The vault becomes a sensitive asset requiring strict controls |
| Hashing | One-way transformation into a digest | Comparing or detecting duplicates in specific cases | Low-entropy values can be reversed via dictionary attacks |
| HMAC | Keyed hash with a secret key | Generating stable pseudonyms within a bounded scope | Key exposure enables linking/spoofing; requires rotation management |

### Redaction at the Source

Redaction should occur before data leaves the application or before logs hit stdout/stderr. Collector filters are a secondary safeguard, not the sole line of defense.

Example log-structure sanitization helper:

~~~python
SENSITIVE_FIELDS = {
    "password",
    "authorization",
    "cookie",
    "set-cookie",
    "access_token",
    "refresh_token",
    "api_key",
    "client_secret",
    "private_key",
}

def sanitize(value):
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if key.lower() in SENSITIVE_FIELDS:
                cleaned[key] = "[REDACTED]"
            else:
                cleaned[key] = sanitize(item)
        return cleaned
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    return value
~~~

This illustrates sanitizing structured objects. Real applications must also handle field aliases, nested structures, header case variations, query strings, URLs, connection strings, exceptions, and unstructured text payloads. A field-name list or regex alone cannot guarantee safety.

### Do Not Use Masking to Protect Credentials

For passwords, tokens, and private keys, never retain partial characters. Strip the entire value. Masking better suits non-credential business references when limited recognition helps operators—such as the last four digits of an order reference.

### Hashed Identifiers Can Still Re-Identify Users

Emails, phone numbers, and IDs belong to small or predictable value spaces that can be brute-forced by hashing candidate lists and comparing digests. When stable pseudonyms are needed for log correlation, consider HMAC with a separately managed secret key scoped per tenant or purpose, backed by a rotation plan.

Never store the HMAC key in the same logs or telemetry system. When rotating keys, decide whether new identifiers may break continuity with old ones or require a controlled migration path.

## 5. Protecting Metrics and Avoiding High Cardinality

Metrics are stored as time series. Every combination of metric name and label values creates a distinct time series. Putting user data or unique identifiers into labels simultaneously explodes cardinality and exposes sensitive data to broad query systems.

### Labels Should Never Hold Per-Request Identifiers

Avoid:

~~~prometheus
http_requests_total{user_id="customer-92831",email="person@example.com",request_id="req-abc123"} 1
~~~

Prefer:

~~~prometheus
http_requests_total{service="orders-api",method="POST",route="/v1/orders",status_class="2xx"} 1
~~~

Good labels come from small, bounded value sets:

- Service or workload name.
- HTTP method.
- Route template rather than raw URL.
- Status class or stable error code.
- Allowlisted dependency name.
- Controlled region or cluster name.

Avoid labels containing emails, user IDs, session IDs, request IDs, trace IDs, raw URLs, SQL queries, exception messages, or any value nearly unique per request.

### Cardinality Can Cause Operational Outages

If a metric has 5 methods, 20 routes, 6 status classes, and 4 regions, the maximum combinations equal:

~~~text
5 x 20 x 6 x 4 = 2,400 time series
~~~

Adding `user_id` with millions of values scales cardinality with user count, spiking RAM, CPU, storage, query times, and cost. It also replicates personal data inside the metrics backend.

### Histograms and Buckets

Histograms measure latency distributions without recording per-request IDs. Choose buckets matching SLOs and application behavior; avoid dynamic labels or unbounded bucket counts.

Exemplars attach a trace ID to a metric sample to jump from metrics to traces. Trace IDs are technical identifiers, yet traces themselves may contain sensitive attributes. Exemplars must inherit the same access control and retention policies as the trace backend.

## 6. Protecting Distributed Traces and Context Propagation

Traces follow a request across services. Span attributes and span events can capture URLs, headers, database statements, exceptions, and message metadata. Auto-instrumentation can capture far more attributes than implementers expect.

### Record Only Necessary Span Attributes

Typically useful attributes:

- `service.name`, `service.version`, `deployment.environment`.
- HTTP method, route template, and response status.
- Normalized dependency/service name.
- Error type or error code.
- Duration and retry status.

Never place in spans:

- Authorization headers, cookies, tokens, and passwords.
- Full request/response bodies.
- SQL bind parameters or queries with sensitive literals.
- Emails, phone numbers, or personal data unless strictly required.
- Raw URLs with query strings.
- Message payloads or uploaded file contents.

### Baggage Must Be Controlled

OpenTelemetry baggage propagates across multiple services via context propagation. A value placed in baggage can end up on many spans or be forwarded to external dependencies. Never use baggage to carry credentials, personal data, or sensitive business payloads.

Propagate only allowlisted keys with strict size limits and clear purposes. Never copy entire HTTP header maps into baggage.

### Sampling Does Not Replace Redaction

Head or tail sampling only decides which traces to keep. A sampled trace can still contain secrets. Redaction must run prior to export or storage; sampling is never a substitute for scrubbing sensitive data.

### OpenTelemetry Pipeline Example

A Collector pipeline can use processors to delete known sensitive attributes prior to export. Exact syntax depends on Collector version and instrumentation attribute names:

~~~yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [otlp/backend]
~~~

This illustrates an attributes processor; verify exact attribute keys and emitted telemetry schema in your environment. Not all instrumentation packages use identical attribute names or header representations. Collector-level deletion should be a defense-in-depth layer alongside preventing sensitive attributes in the application itself.

## 7. Kubernetes Logs, Events, and Audit Logs

In Kubernetes, telemetry comes from more than just applications.

### Container Logs

The container runtime captures stdout/stderr and kubelet manages log files on nodes. A DaemonSet agent reads those files and ships them to a central backend. Therefore:

- Never write Secrets or raw payloads to stdout/stderr.
- Restrict read permissions on node log files.
- Configure log rotation so logs do not linger indefinitely on nodes.
- Encrypt transport from agents to backends.
- Never mount host log directories into untrusted workloads.

### Kubernetes Events

Events aid diagnosis of scheduling, image pulls, probes, evictions, and controllers. Event messages can reveal resource names, images, nodes, or error details. Never assume Events are benign; enforce appropriate read permissions and retention.

### API Audit Logs

Audit logs record who called the Kubernetes API, what action occurred, on which resource, and the outcome. They are essential for investigating RBAC, Secret, Pod, and workload modifications.

Audit policies offer multiple logging levels, such as:

- `None`: do not log events matching the rule.
- `Metadata`: log request metadata without request/response bodies.
- `Request`: log request body.
- `RequestResponse`: log both request and response bodies.

Never apply `Request` or `RequestResponse` broadly across all resources. Logging request/response bodies for Secrets or credential-bearing resources leaks secrets into the audit backend. Prefer `Metadata` for sensitive resources, and log bodies only when explicitly justified and protected.

Ship audit logs to storage where ordinary workloads cannot alter or delete them. Restrict audit read permissions as well, since audit logs reveal usernames, IPs, namespaces, resources, and administrative patterns.

### Avoid Exporting Full Object YAML During Diagnostics

`kubectl get secret -o yaml` returns base64-encoded Secret data—not encrypted secrets. Never paste this output into tickets, chats, or diagnostic bundles. For Pods and Deployments, YAML can expose environment variables, internal endpoints, Secret names, volumes, and security settings; filter down to needed fields before sharing.

## 8. Designing Safe Diagnostic Bundles

A diagnostic bundle is a package collected for troubleshooting or sharing with external support. It may contain logs, manifests, Events, metric snapshots, thread dumps, heap dumps, core dumps, and configurations.

### Data Allowlist

Prefer collecting:

- Timestamps, normalized cluster/namespace, and workload names.
- Pod status, restart counts, reasons, and owner references.
- Image names/digests and versions.
- Resource requests/limits, probes, and scheduling conditions.
- Reviewed Event reasons/messages.
- Redacted logs within the required time window.
- Aggregated metrics by service/route/status class.
- Controlled trace IDs or request IDs when needed for tracing.

Never collect by default:

- Full Secret objects or environment dumps.
- Tokens, cookies, private keys, kubeconfigs, or cloud credentials.
- Full request/response bodies.
- Unapproved heap/core dumps.
- Full production network packet captures.
- Database dumps or volume snapshots holding user data.

### Pre-Sharing Checks

1. Identify the recipient and support purpose.
2. Narrow collection to the relevant time window and workload.
3. Redact credentials, PII, and unnecessary payloads.
4. Inspect compressed archives, filenames, metadata, and embedded contents.
5. Encrypt the bundle and transmit over approved channels.
6. Set access expirations and auto-delete when expired.
7. Audit who creates, downloads, and shares bundles.

Adding a password to a zip file does not make it secure. Protect decryption keys separately, limit recipients, and avoid leaving bundles in broadly accessible locations.

### Heap Dumps and Core Dumps

Dumps can contain passwords, tokens, sessions, request data, and in-memory caches. Collect them only to answer a specific diagnostic question. Store them in an encrypted, restricted-access location with short retention; never send dumps over chat or standard ticketing systems.

## 9. Telemetry Access Controls

Telemetry often aggregates multiple services and tenants. Access control must follow least privilege.

### Role Separation

| Role | Appropriate access |
|---|---|
| Service developer | View sanitized logs/traces for assigned services and environments |
| On-call/SRE | Access telemetry required for operations, with auditing |
| Security/incident response | Access audit and investigative data per formal process |
| External support | View only approved, time-limited diagnostic bundles |
| Telemetry platform admin | Manage backend infrastructure; does not automatically need read access to all payloads |

Never share a single team-wide account. Enforce SSO, MFA, RBAC scoped by tenant/service/environment, and audit queries/exports.

### Tenant Isolation

If multiple teams or customers share an observability backend, verify tenant boundaries at:

- Ingestion endpoints and telemetry shipping credentials.
- Labels/attributes used for tenant routing.
- Query APIs, dashboards, and alert rules.
- Exports, archives, and backups.
- Admin/debug endpoints.

Never trust a self-reported `tenant_id` label if any workload can spoof another tenant's label. Tenant identity should be authenticated at the gateway/collector or stamped from trusted metadata.

### Break-Glass Access

Emergency access to sensitive telemetry requires:

- Justification and incident ID.
- Approver or policy-governed approval workflow.
- Automatic permission expiration.
- Complete auditing of queries and exports.
- Post-incident review.

Never leave debug access permanently enabled for convenience.

## 10. Retention, Encryption, and Data Lifecycle

Each telemetry type requires retention aligned with its purpose:

- Operational logs retained for troubleshooting and audit windows.
- Low-cardinality aggregated metrics retained longer than raw events since per-request identifiers are absent.
- Traces retained shorter than logs if volume is large or context-rich.
- Diagnostic bundles and dumps given very short retention.
- Audit logs retained longer as dictated by organizational policy.

Never apply one blanket TTL across all data. Account for hot storage, archives, backups, replicas, exports, and local downloads.

### Encryption

- TLS or mTLS for transport across applications, agents, collectors, and backends.
- Encryption at rest for indexes, object storage, queues, and backups.
- Manage encryption keys separately from workload runtime permissions.
- Rotate keys and credentials on schedule or after incidents.
- Restrict decrypt/export privileges.

Encryption protects data at rest and in transit, yet anyone authorized to query after decryption still sees the plaintext. Therefore, encryption never replaces redaction, access control, or data minimization.

### Data Deletion and Copies

When a field or record must be deleted, trace everywhere copies reside:

- Collector queues and retry buffers.
- Backend indexes and object storage.
- Replicas and archives.
- Backup snapshots.
- Exported diagnostic bundles.
- Caches, dashboard snapshots, or reports.

Some systems cannot immediately purge records from immutable backups; document when backups age out and restrict access in the meantime. Never claim data is completely purged while retention copies still exist.

## 11. Temporary Debugging Without Exposing Data

When an issue is hard to reproduce, developers may want to enable debug logging or capture sample requests. This is when exposure risk peaks.

A controlled debugging workflow:

1. Define the exact question to answer, e.g., why a dependency returns 403.
2. Raise log level for a single service and a short timeframe.
3. Log only error codes, route templates, dependency names, and trace IDs.
4. Never turn on body/header dumps across live traffic.
5. If a sample request is needed, use synthetic or anonymized data.
6. Bound sampling, duration, and authorized viewers.
7. Automatically revert the log level when the window expires.
8. Review collected data and purge it per policy.

When reproducing requests, build synthetic payloads matching the shape and size without real user data. This tests parser bugs, timeouts, or scheduling without copying customer data into debug environments.

## 12. Detecting and Responding When Telemetry Leaks Sensitive Data

When tokens, passwords, or PII turn up in logs, treat it as a data incident until scope is verified.

### Response Steps

1. Identify the data type, service, timeframe, and origin.
2. Stop further leakage by fixing logging/instrumentation or disabling the offending pipeline.
3. Map every destination where data traveled: nodes, collectors, queues, backends, archives, backups, and exports.
4. For usable credentials, revoke/rotate them immediately at the issuing system.
5. Restrict access to affected logs/indexes during investigation.
6. Delete or quarantine data as supported by retention tools and policies.
7. Check query/export audit logs to see who accessed the exposed records.
8. Re-test redaction and add regression tests.
9. Document root cause and update logging schemas/policies.

### Do Not Just Delete the Log Line from the Dashboard

If a token hit stdout, the agent may have shipped it to the backend and archives. Deleting an index does not invalidate the token. Revoke credentials first, then remediate telemetry copies in priority order based on system capabilities.

### Distinguishing Redaction from Rotation

- Redaction stops new sensitive data from being stored or displayed.
- Rotation/revocation invalidates leaked credentials.
- Deletion/quarantine cleans up existing copies.

These three actions address different facets of the incident and all three may be necessary.

## 13. Testing Telemetry Policies

Policies only hold up when tested automatically and continuously.

### Logger Unit Tests

Supply mock inputs with fake sensitive fields and assert outputs omit original values:

~~~python
SENSITIVE_FIELDS = {
    "password",
    "authorization",
    "cookie",
    "set-cookie",
    "access_token",
    "refresh_token",
    "api_key",
    "client_secret",
    "private_key",
}

def sanitize(value):
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if key.lower() in SENSITIVE_FIELDS:
                cleaned[key] = "[REDACTED]"
            else:
                cleaned[key] = sanitize(item)
        return cleaned
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    return value

def test_logger_redacts_credentials():
    event = {
        "event": "login.failed",
        "email": "person@example.test",
        "authorization": "Bearer test-secret",
        "reason": "invalid_password",
    }
    safe = sanitize(event)
    rendered = str(safe)

    assert "test-secret" not in rendered
    assert "person@example.test" not in rendered
    assert safe["authorization"] == "[REDACTED]"
~~~

This example tests known keys. Add tests for nested objects, header casing, URL query strings, exceptions, SQL parameters, and malformed payloads.

### Metric Schema Checks

- Reject labels named `user_id`, `email`, `request_id`, or `session_id`.
- Constrain label values with allowlists.
- Enforce cardinality budgets on key metrics.
- Alert on unexpected spikes in active time series.
- Verify metric exporters never serialize full request contexts.

### Trace Checks

- Send test requests carrying dummy tokens and cookies.
- Inspect span attributes, events, exceptions, and baggage.
- Verify the Collector drops prohibited fields before export.
- Verify exemplars only reference policy-compliant traces.
- Re-check auto-instrumentation after upgrading library versions.

### Diagnostic Bundle Checks

Run scanners on bundles before uploading:

- Scan for token, private key, password, and connection string patterns.
- Detect unauthorized emails or phone numbers.
- Check YAML/JSON files, compressed logs, and filenames.
- Verify access controls, encryption, and expirations.

Pattern scanners can miss encoded or transformed data. Combine allowlist schemas, automated tests, and manual review for high-sensitivity bundles.

## 14. Kubernetes Example: Safe Logging and Access Controls

Workloads should log to stdout/stderr using a structured schema, never logging Secrets or environment dumps. Pods can use a dedicated ServiceAccount with token auto-mounting disabled when they do not call the Kubernetes API:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.1
          env:
            - name: LOG_FORMAT
              value: json
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

If an application needs the Kubernetes API, enable token mounting intentionally with least-privilege RBAC. Never grant Secret read access just for logging.

### Restricting Log Access via Kubernetes RBAC

`get` permission on `pods/log` allows reading Pod logs within the granted scope. Never grant it broadly to all users or service accounts. Example Role permitting Pod log reads within a namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-log-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

Binding this Role to an on-call group must follow organizational RBAC procedures. Permission to read Pod logs does not automatically scrub sensitive contents inside those logs; applications must still redact before writing.

### Scoped Log Queries

Example fetching recent logs for one workload:

~~~bash
kubectl logs deployment/orders-api -n shop --since=15m
~~~

Pull only the required timeframe and workload. Before pasting output into tickets or sharing externally, review contents and strip sensitive fields. Never run `kubectl get secrets -o yaml` or full environment dumps as a routine diagnostic step.

## 15. Secure Telemetry Implementation Checklist

| Layer | Check |
|---|---|
| Application | Logger enforces clear schema; never logs request/response bodies or credentials by default |
| Redaction | Field allowlists and tests cover headers, URLs, exceptions, and nested payloads |
| Metrics | No PII or request IDs in labels; cardinality budgets enforced |
| Traces | No secrets in attributes/events/baggage; auto-instrumentation audited |
| Kubernetes | Separate policies for Pod logs, Events, and audit logs; log-read RBAC restricted |
| Collector | Defense-in-depth filtering processors; TLS pipelines and dedicated credentials |
| Backend | SSO, RBAC, tenant isolation, audited queries/exports |
| Retention | Per-telemetry-type TTLs; backups/archives covered in lifecycle |
| Diagnostic bundles | Allowlists, redaction, encryption, defined recipients, and expirations |
| Incident response | Playbooks for revoking credentials, locating copies, and purging leaked data |

## 16. Common Misconceptions

**"Internal logs aren't sensitive."** Logs can hold tokens, PII, SQL, hostnames, and topology. Limiting access to internal staff does not eliminate risk.

**"The Collector strips secrets so the app can log everything."** Data hits node files or buffers before reaching the Collector. Redaction must start at the source.

**"Base64 in Kubernetes Secrets is encryption."** Base64 is merely encoding. Enforce RBAC, encryption at rest, key management, and log/export controls.

**"Hashing emails makes them anonymous."** Emails can be reversed via dictionary attacks. HMAC or tokenization may fit better, though hashed IDs remain linkable data requiring protection.

**"Metrics are just numbers so they can't contain personal data."** Label values are arbitrary strings; user IDs, emails, or request IDs can easily sneak into metrics and blow up cardinality.

**"Trace sampling removes sensitive data."** Retained traces can still carry sensitive data. Redact before export and storage.

**"Deleting a log from the dashboard deletes the data."** Queues, archives, backups, and diagnostic bundles may still hold copies.

**"Heap dumps are purely technical data."** Dumps can contain passwords, tokens, sessions, and in-flight request data sitting in RAM.

## 17. Self-Check Questions

1. Why must sensitive data be stripped before logs leave the application?
2. Distinguish redaction, masking, tokenization, hashing, and HMAC.
3. Why should raw URLs and request bodies not be logged by default?
4. Why are `user_id` or `request_id` unsuitable as Prometheus labels?
5. Across which components can span attributes and baggage propagate sensitive data?
6. Why does trace sampling not replace redaction?
7. What risks does an audit policy of `RequestResponse` pose for Kubernetes Secrets?
8. How should allowlists and expirations be configured on diagnostic bundles?
9. When an API token is found in logs, why must you both rotate the credential and handle telemetry copies?
10. Design a test verifying a logger strips authorization headers and user emails.

Protecting sensitive data in observability starts with collecting only what is needed, sanitizing at the source, and keeping telemetry schemas bounded. Combining redaction, metric cardinality controls, trace attribute policies, RBAC, tenant isolation, encryption, retention, and incident response keeps logs, metrics, and diagnostics operationally valuable without turning them into an unintended secret store.
