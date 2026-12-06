# Protecting Secrets in Logs, Metrics, Traces, and Monitoring UIs

## 1. Why can observability become a data leak vector?

When operating Kubernetes, logs, metrics, and traces help track Pods, Deployments, Services, networking, storage, and autoscaling. However, any telemetry collected for incident diagnosis can become a source of exposure if applications accidentally write passwords, API tokens, customer information, or transaction payloads into telemetry.

For instance, a failing payment request might cause an application to:

- Write full HTTP headers, including `Authorization` and `Cookie`, to **logs**.
- Add `user_id`, `session_id`, or `api_key` to **metric labels**.
- Record `url.full`, SQL statements containing input values, or request bodies in **trace spans**.
- Display those fields in **dashboards, alerts, screenshots, shared links, or on-call notifications**.

Even when Kubernetes Secrets, RBAC, and NetworkPolicies are configured, a copy of sensitive data can still sit inside observability systems where broader groups hold read permissions than on the origin system.

**Core principle:** collect only the data needed to answer operational questions; strip sensitive data **before it is emitted or before it leaves the application**; and enforce additional filtering and reviews across Collectors, storage, queries, and UIs.

**Learning objectives:** identify data that must never be emitted into telemetry, design low-risk logs/metrics/traces, configure defense-in-depth filtering, secure monitoring interfaces, and execute a response workflow if a leak is detected in a cluster.

## 2. Data flow model and control points

An observability pipeline typically spans multiple locations where data may be stored or forwarded:

```mermaid
flowchart LR
    A["Request / business data"] --> B["App on Pod"]
    B -->|"stdout, log files"| C["Log collector"]
    B -->|"/metrics"| D["Prometheus / metrics backend"]
    B -->|"OTLP spans"| E["OpenTelemetry Collector"]
    C --> F["Log backend"]
    E --> G["Trace backend"]
    D --> H["Dashboard / query / alert"]
    F --> H
    G --> H
    H --> I["Email, chat, shared links,<br/>screenshots, exports"]
```

**Risk does not stop at primary storage.** A secret written to a log can persist in container stdout buffers, node log files, centralized log storage, backups, dashboard caches, exported files, and sent notifications. Removing a field from a dashboard does not automatically erase existing copies.

| Location | Example exposed data | Priority control |
| --- | --- | --- |
| Application | Headers, payloads, exception messages containing tokens | Do not log sensitive fields; allowlist safe attributes |
| Log/trace/metrics collector | Sensitive fields from apps or auto-instrumentation | Filter, delete, or mask as a secondary defense layer |
| Telemetry transport | Observability data crossing namespaces/clusters | TLS, authentication, NetworkPolicy, send authorization |
| Backend | Long-lived data, broad queries, backups | RBAC/tenant isolation, encryption at rest, retention |
| Dashboard/alerts | Panels, templates, annotations, notifications leaking details | Appropriate view permissions, minimal alert content, restricted sharing |
| Incident response | `kubectl logs`, trace exports, screenshots in tickets | Safe sharing and deletion procedures; never copy secrets |

## 3. Classifying information before instrumentation

Not all internal data is a secret, but much of it needs protection because it can identify users, expose infrastructure, or aid attackers. A straightforward policy:

| Information class | Examples | Include in telemetry? |
| --- | --- | --- |
| **Credentials/secrets** | Passwords, API keys, Bearer tokens, JWTs, session cookies, private keys, connection strings with passwords | **No**; strip at the source |
| **Personal/sensitive data** | Emails, phone numbers, account numbers, card numbers, personal records | Only with clear purpose and legal/access basis; off by default |
| **Transaction payloads** | Full request/response bodies, SQL statements with literal values, message payloads | Do not record verbatim; use result codes or summary attributes |
| **Infrastructure metadata** | Cluster, namespace, Pod, service version, node, route | Can be used under control; still restrict access |
| **Bounded diagnostic info** | Standardized error codes, HTTP status classes, duration, retry counts | Usually suitable if free of secret values |
| **Correlation IDs** | Trace ID, Span ID, randomly generated request ID | Can be stored in logs/traces for investigation; not access credentials |

**Distinguish "masking" from "not collecting":** replacing a password with `****` in a dashboard is insufficient if the original password is already stored in the log backend. The safer approach is not emitting the password in the first place. If an investigation requires special details, design a collection mechanism with explicit scope, duration, and access controls.

Never assume a field is harmless simply because it is named `error`, `message`, or `url`. Its value may include user input, headers, SQL queries, or internal application details.

## 4. Safe logging: structured collection and bounded data

### 4.1. Do not log full requests, responses, or environments

These practices frequently cause leaks:

- Printing entire request headers, cookies, authorization contexts, or bodies.
- Dumping all environment variables for debugging, especially when Pods mount secrets via `env` or `envFrom`.
- Logging database URLs with usernames/passwords, connection strings, cloud SDK tokens, or runtime configs at startup.
- Logging library exception messages verbatim without inspection; messages can include queries, URLs, parameters, or secrets.
- Enabling verbose HTTP access logs with full query strings or debug logging for authentication libraries.

Illustrative Java example:

```java
// Unsafe: headers and payload may contain credentials or PII.
log.error("Payment failed, headers={}, request={}",
          request.getHeaders(), request.getBody(), exception);

// Safer: log only information needed for investigation.
log.warn("checkout_failed route={} error_code={} trace_id={}",
         "/checkout",
         "PAYMENT_TIMEOUT",
         Span.current().getSpanContext().getTraceId());
```

In the second example, `error_code` is an application-controlled classification code, not an unvetted `exception.getMessage()`. The snippet assumes OpenTelemetry and a placeholder-supporting logger. When stack traces are needed, record them only on approved paths after reviewing their contents and access scope.

### 4.2. Designing log schemas with allowlists

Example structured log:

```json
{
  "timestamp": "2026-11-29T02:15:03Z",
  "level": "WARN",
  "service": "checkout",
  "namespace": "shop-prod",
  "event": "payment_timeout",
  "route": "/checkout",
  "status_code": 504,
  "retry_count": 2,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

The `trace_id` field enables trace correlation and does not substitute for authentication/authorization. Fields like `customer_email`, `authorization`, `cookie`, `raw_payload`, and `db_password` are absent.

**Allowlisting** means proactively choosing which fields are permitted. Regex-based **denylisting/redaction** can serve as an extra defense layer, but easily misses new header names, novel token formats, multiline data, or nested sensitive JSON fields.

### 4.3. Notes on Kubernetes container logs and Events

`kubectl logs` reads container stdout/stderr retained by the runtime; if code prints secrets there, anyone with log-read permissions can see them even before a log collector filters the data. Kubernetes Events (`kubectl get events`, `describe pod`) can also contain error messages and infrastructure metadata, so they must be treated as access-controlled operational data.

For workloads needing production debugging, prefer time-bound log level increases scoped to a specific module/case while keeping output in a safe format; restore settings afterward. Do not enable body or environment dumps cluster-wide for a single failing request.

## 5. Metrics: preventing leaks via labels and exemplars

Prometheus typically stores metrics as time series identified by name and **labels**. Each distinct label combination creates a separate time series. Putting tokens, emails, user IDs, session IDs, or request IDs into labels both leaks data and causes **high cardinality**, consuming RAM, storage, and query resources.

Example **to avoid**:

```text
checkout_requests_total{user_email="alice@example.test",session_id="s-unique-8248",api_key="secret-demo-value"} 1
```

**Better** example:

```text
checkout_requests_total{service="checkout",route="/checkout",result="timeout",version="1.8.3"} 27
```

The `route` field should be a route template such as `/orders/{id}`, not a path containing specific order numbers. Suitable labels are usually `service`, `namespace`, HTTP method, normalized route, status class, bounded error categories, and release version if controlled in count.

| Check item | Risk | Practice |
| --- | --- | --- |
| Labels populated from request data | Tokens/PII enter time series | Allow only controlled value sets |
| `url.full`/dynamic paths as labels | Exposes query strings, raises cardinality | Use templated `http.route` |
| Labels holding Trace ID/Request ID | Nearly one series per request | Keep IDs in logs/traces; never in metric labels |
| Exemplars linking metric → trace | Trace ID/metadata accompanies metric data | Protect view permissions on exemplars and trace backend |
| `/metrics` endpoint | Unauthorized parties can read system info | Restrict connections, authenticate, and use TLS where appropriate |
| Alerts using all labels | Sensitive data sent to email/chat | Include only normalized fields in notifications |

**Exemplars** let you jump from a latency measurement to a matching Trace ID, but they do not make trace data safe to expose publicly. Metric query permissions and trace backend access must be governed consistently.

If a sensitive label is discovered, stopping its emission only affects new data. Historical data may remain in TSDBs, remote write targets, backups, and caches; follow data-exposure cleanup procedures under your retention policy.

## 6. Traces: limiting data in spans, events, and baggage

Traces show which ingress, Pod, Deployment, namespace, and dependencies a request traversed. Metadata such as `service.name`, `service.version`, `k8s.namespace.name`, and `k8s.pod.uid` aid rollout troubleshooting, yet spans can also carry sensitive data if instrumented improperly.

### 6.1. Choosing trace attributes intentionally

| Instead of recording | Record |
| --- | --- |
| `http.request.header.authorization`, `http.request.header.cookie` | Do not collect these two headers |
| `url.full` with query parameters containing tokens | `http.route` such as `/orders/{id}` and HTTP status |
| Entire payment JSON body | Operation name, status, elapsed time, standardized error code |
| `db.statement`/`db.query.text` with personal data or secrets | Operation name, query group, database system, and duration |
| Unvetted `exception.message` | Error type and controlled error code; details only in authorized channels |
| User email as a span attribute | Non-reversible grouping identifier, if genuinely required |

OpenTelemetry **`baggage`** can propagate across service boundaries in HTTP headers. Therefore, never place passwords, API keys, session tokens, personal data, or sensitive identifiers into baggage. Tracing headers are not a channel for secrets.

**Span events** and exception records must also be inspected, not just span attributes. Auto-instrumentation libraries may attach HTTP headers, SQL text, or exceptions depending on configuration; review your library version's defaults and enable only fields actually needed.

### 6.2. Sampling is not a security control

Head sampling or tail sampling reduces trace volume, **not exposure risk**: any retained request can still hold full tokens or personal data. Never use "we only store 1% of traces" as justification for recording credentials.

The right order is **strip unnecessary data at the source → sanitize further in collection → enforce access/storage controls → sample per observability budget**.

## 7. OpenTelemetry Collector: a limited secondary filter layer

The Collector can receive OTLP and process certain attributes before forwarding to a backend. The example below uses OpenTelemetry Collector Contrib's **attributes processor** to delete a set of sensitive attributes from spans and log records:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 5s
    limit_mib: 256
    spike_limit_mib: 64
  attributes/remove_sensitive:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: http.response.header.set_cookie
        action: delete
      - key: url.full
        action: delete
      - key: db.statement
        action: delete
      - key: db.query.text
        action: delete
      - key: user.email
        action: delete
  batch: {}

exporters:
  otlphttp:
    endpoint: https://telemetry.example.internal

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/remove_sensitive, batch]
      exporters: [otlphttp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, attributes/remove_sensitive, batch]
      exporters: [otlphttp]
```

**Critical limitations of this example:**

1. This processor only removes **attributes with matching keys** on data it processes. It **does not automatically sanitize** text/JSON log bodies, span events, resource attributes, metric labels, URLs, or exceptions embedded in other fields.
2. Data has already traveled from the application to the Collector before filtering; if that transit path is unprotected, Collector filtering does not resolve in-transit risk.
3. Libraries may use varying old/new attribute names, so an example denylist never covers everything. Dedicated filtering, transforms, or allowlist policies tested on real data are required.
4. `https://telemetry.example.internal` is only a placeholder; replace with a real endpoint, TLS, and authentication. Processor/exporter names and schemas depend on your actual Collector distribution and version.

In production, monitor **log bodies**, **resource attributes**, **span events**, **baggage**, **metric datapoint labels**, and data from other pipelines such as Fluent Bit or Prometheus remote write. Never declare a system free of secrets simply because one processor deletes a handful of keys.

A stronger strategy is defining an **allowed telemetry schema** at the source (which fields may be emitted), combined with Collector filtering and testing using representative fake values.

## 8. Kubernetes Secrets, RBAC, ServiceAccounts, and NetworkPolicies

### 8.1. Kubernetes Secrets are not inherently safe to print

Kubernetes `Secret` objects can store sensitive data for Pods to reference via `secretKeyRef` or volume mounts. The `data` field in Secret YAML is **Base64-encoded for representation**, not a cryptographic security mechanism. Encryption at rest (`etcd` encryption at rest/KMS), API access controls, and connection security must be configured and verified per cluster.

Example of a Pod referencing a Secret by name:

```yaml
env:
  - name: PAYMENT_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: payment-credentials
        key: token
```

This is a way to **reference** a secret; it does not permit placing the value of `PAYMENT_API_TOKEN` into logs, spans, or metrics. When debugging, avoid running `printenv`, dumping process environments, or printing configs containing secrets.

When only workload metadata is needed to enrich telemetry, the Collector normally needs **read access to Pods/namespaces/owner references**, not Kubernetes Secrets. Never grant `get/list/watch secrets` to an observability ServiceAccount just to obtain Pod or Deployment names.

### 8.2. Role-based separation across layers

At least three permission layers must be distinguished:

- **Kubernetes RBAC:** Who can view Pods, Events, logs, Secrets, and cluster configuration?
- **Observability backend:** Who can query logs, metrics, and traces for which namespaces/tenants/services?
- **Dashboard/notification UI:** Who can view panels, edit queries, create public links, export data, or alter alert destinations?

A user permitted to view a "checkout latency" dashboard does not automatically need access to query full request logs across all namespaces. Conversely, Kubernetes namespace read access does not automatically enforce tenant isolation in Loki, Tempo, or Prometheus; query authorization must be configured in the backend and application layers accordingly.

For workloads that do not call the Kubernetes API, consider disabling automatic ServiceAccount token mounting; for Collectors needing Kubernetes metadata, use a dedicated ServiceAccount with only the required permissions. Avoid sharing cluster-admin accounts across applications, Collectors, and dashboards.

### 8.3. Protecting endpoints and network paths

`/metrics` endpoints, OTLP `4317/4318`, log ingestion, and backend APIs should be restricted via appropriate network paths. Being inside the cluster does not mean every Pod is trustworthy.

Example NetworkPolicy **allowing only Pods in namespace `shop-prod` to send to OTLP ports on a Collector** labeled `app=otel-collector` in namespace `observability`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: restrict-otel-collector-ingress
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: otel-collector
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: shop-prod
      ports:
        - protocol: TCP
          port: 4317
        - protocol: TCP
          port: 4318
```

This manifest is a **template**, not a universal policy for every cluster. It affects only selected Pods and traffic to the specified ports; it does not configure egress, TLS, or authentication. Your CNI must support NetworkPolicy enforcement; if the Collector also serves other namespaces or agents/gateways, adjust ingress sources accordingly so telemetry is not broken.

Use TLS and proper authentication between collectors, agents, and backends. NetworkPolicy does not replace encryption, and HTTPS does not clean secrets already written into logs beforehand.

## 9. Monitoring interfaces: dashboards, alerts, shared links, and exports

Data can be exposed **after querying**, even when the backend has basic access controls. Controls needed:

| Component | Risk | Design rule |
| --- | --- | --- |
| Log panels and tables | Displaying `message` containing payloads or secrets | Show only safe fields on shared dashboards; restrict raw log queries |
| Dashboard variables | Allowing selection of out-of-scope namespaces/tenants | Enforce authorization in the backend; UI dropdowns are not authorization |
| Data source/query editor | Users running arbitrary queries outside permitted panels | Authorize queries at the datasource/tenant level, not just by locking panels |
| Alert labels/annotations | Template expansion exposing URLs, emails, tokens in notifications | Include only error codes, service name, timestamp, and links to authenticated UIs |
| Email/chat/webhook alerts | Data persisted in external channels outside the backend | Never send raw logs, sensitive trace attributes, or secrets |
| Public links/snapshots/exports | Bypassing UI authorization context; creating static copies | Disable or restrict public sharing per policy |
| Dashboard screenshots in tickets | Sensitive data copied outside the monitoring system | Redact information before sharing and verify ticket permissions |
| Dashboard API keys/service accounts | Overly broad query permissions or leaked tokens | Grant least privilege, store securely, rotate, and audit |

In Grafana or similar UIs, permissions on **folders/dashboards** and permissions on **data sources/backends** may be separate layers. Do not rely on a `namespace=shop-prod` filter inside a panel query for data isolation when users can still run arbitrary queries.

A **safe alert** might state: "`checkout` in `shop-prod` exceeded 5xx threshold for 10m; see internal dashboard". Avoid embedding full log events with request headers or customer context into on-call channel messages.

Retention for logs, metrics, and traces should reflect investigation needs, legal requirements, and data classification; restrict access to backups, snapshots, exports, and audit trails. Because caches or secondary copies may exist, shortening retention on the primary backend does not guarantee all existing copies are erased.

## 10. Testing for leaks with canary dummy data

In test environments, you can verify the system does not leak secrets using **clearly fake values**, such as `CANARY_TOKEN_NOT_REAL_12345`. Never test with real production tokens.

**Step 1 — List observation points.** Include stdout/container logs, log agents, OTLP Collector, Prometheus metric labels, trace backend, dashboards, alert previews, webhooks, and exports if applicable.

**Step 2 — Send a test request** containing the canary in a field policy requires stripping (e.g., a fake HTTP authorization header). Exercise a controlled failing flow to verify exception and retry paths as well.

**Step 3 — Check logs and traces.** Search for the canary in authorized stores; confirm the request produces expected metrics and traces without exposing raw headers/bodies in spans, events, resources, or log bodies. Check application and Collector behavior to verify where the data was blocked.

**Step 4 — Check metrics.** Inspect labels generated by the request. Confirm no series exists with emails, tokens, user IDs, session IDs, or URLs carrying arbitrary values.

**Step 5 — Check the UI.** Open dashboards with a limited test account; verify panels, data sources, query editors, shared links, alert previews, and notifications do not access out-of-scope data.

**Step 6 — Re-verify after changes.** After updating instrumentation or Collector config, send a request with a new canary and verify outputs. Ensure previously exposed test data is handled separately under retention and incident policies.

Note that not finding a canary in one system **does not prove absolutely** that all data paths are safe. Pair testing with configuration reviews, instrumentation checks, third-party library audits, and regression tests on every major change.

## 11. When secrets have already entered observability

Example: the `checkout` app accidentally logged `Authorization`, the log collector shipped it to the backend, and a dashboard allowed reading raw messages.

Response workflow scaled to organizational impact:

1. **Contain and limit spread:** disable the leaking log/trace statement, tighten query and sharing permissions; stop copying sensitive data into tickets or chat.
2. **Identify data type and scope:** which token, which field, which namespace/service, which timeframe, and every destination it reached (stdout, log backend, traces, remote-write metrics, alert notifications, exports, backups).
3. **Revoke/rotate exposed credentials:** invalidate tokens, change passwords, or revoke sessions as appropriate. Deleting records alone does not make an exposed secret safe again.
4. **Fix the source:** update instrumentation, loggers, and exception handlers, and test with fake values; add Collector filtering if needed.
5. **Handle stored data:** follow retention policies, controlled deletion procedures, and each backend/backup's capabilities; do not promise total erasure if copies exist outside managed systems.
6. **Review access and related events:** audit who queried, exported, or shared the data; assess impact and follow organizational data-incident reporting procedures.
7. **Verify and prevent recurrence:** test with fake canaries across success/failure paths, verify read permissions, and add checks to release reviews.

When applying fixes to production, preserve diagnostic capability: after remediation, confirm logs still retain `error_code`, metrics retain error rates/latency, and traces retain necessary spans—without sensitive data.

## 12. Real-world scenario: one bug causing leaks in three places

Suppose `checkout` handles `POST /orders` and release `1.8.3` enables overly broad debug logging:

1. The logger prints `request.headers`, placing tokens in **logs**.
2. Middleware emits `http_requests_total{customer_email="..."}`, storing emails in **metric labels**.
3. Instrumentation attaches full `url.full` with query strings containing session IDs, putting sensitive data in **traces**.

Meanwhile, an error dashboard shows raw logs and an alert template copies raw messages. Even if a Collector deletes `http.request.header.authorization` on spans, exposed data still remains in **stdout/log bodies**, **metric labels**, and **alerts**.

To fix the root cause properly:

- **Application:** stop logging headers/bodies, emit controlled `error_code` and normalized routes; restrict metric labels to finite value sets; prevent traces from capturing `url.full` with sensitive queries.
- **Collector/ingestion:** add appropriate controls per signal, inspecting log bodies and span events—not just a span attribute list.
- **Kubernetes:** review Pod log read permissions, ServiceAccounts, telemetry endpoints, and network paths.
- **Backend/UI:** restrict raw log queries, enforce tenant/namespace isolation, and fix alert templates and sharing paths.
- **Incident:** revoke exposed tokens, identify all possible copies, and evaluate historical access.

After fixing, you still need visibility into checkout error rates, p95 latency, post-rollout Pod state, and failing request traces to support safe operations. Data protection and observability must be designed together.

## 13. Pre-production observability security checklist

| Verification question | Expected outcome |
| --- | --- |
| Does the logger print headers, bodies, secrets, env vars, or raw exceptions? | No; emits only controlled diagnostic fields |
| Do metric labels contain user-supplied data or unique IDs? | No; uses route templates and finite status groups |
| Do span attributes/events/baggage hold passwords, tokens, payloads, or sensitive queries? | No; fields restricted at instrumentation |
| Does the Collector filter the right signals without confusing log bodies with attributes? | Explicitly verified for logs, traces, metrics, and running version |
| Are telemetry protocols and metric endpoints protected? | TLS/auth and NetworkPolicy/ingress matched to topology |
| Does the Collector have Secret read permissions beyond real need? | No; least-privilege RBAC for required metadata only |
| Does the query backend enforce tenant/namespace isolation at the data layer? | Yes; not reliant solely on dashboard dropdowns |
| Do alerts, exports, snapshots, or screenshots risk exposing data? | Sharing policies and permission tests in place |
| If a secret leaks, can spread be traced and credentials revoked? | Runbooks, audits, rotation, and retention policies exist |
| After removing sensitive data, are incident-response signals still sufficient? | SLI metrics, log error codes, and correlatable traces remain |

**Takeaway:** For Kubernetes, good observability supports operating Deployments and Pods under desired state, but monitoring systems must never become a second secret store. Protection begins with the **application and telemetry schema**, continues through **Collector, network, RBAC, and backend**, and extends to **dashboards, alerts, and sharing practices**. Incident response must also account for copies replicated before the leak was detected.
