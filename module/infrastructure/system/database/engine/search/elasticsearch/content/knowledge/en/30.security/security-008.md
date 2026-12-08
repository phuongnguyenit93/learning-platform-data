# Audit Logging and Data Access Traceability

In a shared Elasticsearch system, determining who accessed data, which requests executed, why requests were denied, and when security changes occurred are critical operational requirements. During an incident, teams must correlate the application-layer identity with the action Elasticsearch received and the authorization outcome.

Elasticsearch provides audit logging to record events related to authentication, authorization, access denials, and security configuration changes. Audit logs help answer questions such as which user called an API, which index a request targeted, whether the action was granted or denied, and which node or address the request originated from. For end-to-end traceability, combine audit logs with API gateway, application, and centralized logging systems.

Audit logging records security events at the request and action level. It does not automatically duplicate full responses, does not guarantee logging every returned document, and does not replace authorization controls. If business requirements demand knowing exactly which records an end user viewed, the application must add business-layer telemetry paired with proper data protection policies.

## 1. What Problems Does Audit Logging Solve?

Audit logging produces a structured trail of security-relevant activity. Properly configured, logs can assist with:

- Investigating unauthorized access, leaked credentials, or anomalous behavior.
- Identifying which user, service account, or API key invoked an action on which index.
- Distinguishing authorized requests from denied requests.
- Tracking successful/failed authentications and `run_as` usages.
- Detecting security configuration changes such as users, roles, or role mappings.
- Correlating Elasticsearch events with request IDs, trace IDs, and application logs.
- Providing evidence for audits, incident investigations, and retention policies.

Audit logs are most valuable when each request uses a distinct identity, system clocks are synchronized, logs are shipped to independent storage, and events are searchable by time, user, action, index, and request identifier.

### 1.1. Distinguishing Log Types

| Log Type | Primary Purpose | Questions Typically Answered |
| --- | --- | --- |
| Audit log | Records authentication, authorization, and security actions | Who called which action, on which resource, and was it granted or denied? |
| Elasticsearch server log | Records node activity, runtime errors, and operational events | What error did the node hit; which component started or failed? |
| Slow log | Records slow queries or indexing exceeding configured thresholds | Which query or operation had high processing time? |
| Deprecation log | Records usage of deprecated APIs or settings | Which components must be updated before upgrading? |
| Application/API gateway log | Records business user, endpoint, tenant, and request flow | Which business operation did the end user execute? |

Slow logs are not audit logs: a very fast query can still require auditing. Application logs also do not replace Elasticsearch audit logs because a request can be denied at the Elasticsearch layer after passing the gateway.

### 1.2. Scope and Limitations of Audit Events

Audit events typically indicate the identity recognized by Elasticsearch, the request or action type, involved resources, and the security check result. Exact details vary across REST requests, transport actions, event types, and Elasticsearch versions.

Do not interpret an `access_granted` event as proof that a specific set of documents was returned to the client. The event indicates the action was authorized by security rules at that time; it is not a full record of every document, field, or response body. Similarly, `access_denied` shows a request was blocked, but understanding business intent requires combining application logs and request context.

Audit event scope, output format, and options can depend on Elasticsearch version, configuration, and subscription/license. Before deploying to production, check documentation for your exact version and environment entitlements.

## 2. Event Categories to Monitor

Elasticsearch can emit multiple categories of audit events. The event names below are commonly used; verify the supported list and exact names against your running version.

| Event | Meaning | Investigation Scenario |
| --- | --- | --- |
| `authentication_success` | Authentication succeeded | Identify the principal and realm that authenticated a request |
| `authentication_failed` | Authentication failed | Detect wrong credentials or password-guessing activity |
| `realm_authentication_failed` | Realm authentication failed | Investigate connectivity or realm configuration issues |
| `access_granted` | Action authorized | Track successful access at the action/request level |
| `access_denied` | Action denied | Detect users or service accounts accessing out-of-scope resources |
| `anonymous_access_denied` | Anonymous access denied | Detect requests lacking valid identities |
| `run_as_granted` | Impersonation request approved | Trace both actor and effective identity |
| `run_as_denied` | Impersonation request denied | Detect out-of-scope `run_as` usage |
| `security_config_change` | Security configuration modified | Track changes to users, roles, or role mappings via supported APIs |
| `tampered_request` | Request detected as potentially tampered with | Investigate invalid or altered requests |
| `connection_denied` | Connection refused | Inspect connection policies or access sources |

### 2.1. Why Track Both Successes and Failures?

Logging only `access_denied` helps detect authorization errors, but cannot answer who legitimately read data. For data access traceability, consider `access_granted` for auditable actions alongside related authentication and `run_as` events.

Logging every successful event can produce high log volume, especially in search systems handling many short requests. Therefore, identify sensitive indices, service account types, auditable actions, and retention requirements before choosing event includes. If auditing every access to a group of indices is required, test that the actual configuration emits events for representative requests.

### 2.2. Tracking Identities and `run_as`

In production, use separate users or service accounts per application and function. When every application shares one administrative account, audit logs cannot distinguish the true business origin of requests.

With `run_as`, retain both the identity executing the request (actor) and the identity the request represents (effective user). When investigating, do not check only the final username; verify who requested impersonation, where `run_as` permission originated, and whether the effective identity matches the business scope.

API keys should also be provisioned per application or workload with least privilege and clear lifecycle management. If events include API key IDs or metadata, retain those fields in centralized logging to distinguish credentials operating under the same username.

## 3. Enabling Audit Logging in Elasticsearch

Audit logging is configured per node in `elasticsearch.yml`. Illustrative configuration to record authentication, authorization, access denial, and security change events:

```yaml
xpack.security.audit.enabled: true

xpack.security.audit.logfile.events.include:
  - authentication_success
  - authentication_failed
  - realm_authentication_failed
  - access_granted
  - access_denied
  - anonymous_access_denied
  - run_as_granted
  - run_as_denied
  - security_config_change
  - tampered_request
  - connection_denied

# Enable only after assessing risks of data in request bodies.
xpack.security.audit.logfile.events.emit_request_body: false
```

This is a starting configuration that must be checked against your actual version and subscription. For high-traffic systems, select event groups matching your audit goals to control volume and processing cost. If the goal is tracing authorized data reads, do not accidentally exclude `access_granted` from the configuration.

### 3.1. Applying the Configuration

Audit settings are configured at the node level. Update configurations on the nodes requiring auditing per your cluster's deployment workflow, verify version compatibility, and perform a planned restart. After nodes start, confirm audit logging is enabled and events appear in the corresponding audit log file.

Elasticsearch typically writes audit events to a separate file inside the node's log directory (`path.logs`). Exact filenames, locations, rotation rules, and access permissions depend on installation method and logging configuration. Never assume audit files reside at the same path on every machine; verify the actual path on each node.

### 3.2. Selecting Event Includes Intentionally

Logging only failures produces less volume, but fails requirements to trace authorized access. Logging every event can generate excessive volume, complicating storage and search.

Build an event matrix aligned with objectives:

| Objective | Events to Consider |
| --- | --- |
| Detect credential brute-forcing | `authentication_failed`, `realm_authentication_failed`, `connection_denied` |
| Track reads/writes on sensitive indices | `access_granted`, `access_denied` |
| Track impersonation | `run_as_granted`, `run_as_denied` |
| Track security changes | `security_config_change` and related version-supported events |
| Track anonymous or anomalous requests | `anonymous_access_denied`, `tampered_request` |

After selecting events, verify in practice using controlled test requests. Never rely solely on settings being accepted at node startup; confirm corresponding events are written, contain required fields, and reach centralized storage.

## 4. Audit Event Contents and How to Read Them

Audit logs are typically written as JSON for automated parsing. Depending on the event and version, fields can include timestamp, node, cluster, event type/action, request, user, origin, indices, authentication realm, and opaque ID.

The example below illustrates a normalized structure explaining the fields to retain. Field names in raw audit files may differ:

```json
{
  "@timestamp": "2026-11-29T10:15:20.123Z",
  "cluster": { "name": "orders-prod" },
  "node": { "name": "es-data-02", "id": "node-id-02" },
  "event": {
    "category": "database",
    "action": "access_granted",
    "outcome": "success"
  },
  "user": {
    "name": "svc-orders-api",
    "roles": ["orders_reader"]
  },
  "source": { "ip": "10.20.4.15" },
  "elasticsearch": {
    "audit": {
      "indices": ["orders-2026.11"],
      "request_method": "POST",
      "request_path": "/orders-*/_search",
      "opaque_id": "orders-api:request-8f2a"
    }
  }
}
```

When reading an event, look for answers across these information groups:

| Group | Fields to Retain After Parsing/Normalization | Meaning |
| --- | --- | --- |
| Time | `@timestamp` or original timestamp | When the node emitted the event; normalize timezones |
| Origin node | Cluster, node ID, node name | Identifies the node recording the request |
| Action | Event type, action, outcome | What kind of request occurred and whether it was granted or denied |
| Identity | User, roles, realm, API key ID if present | Who Elasticsearch authenticated |
| Access source | Origin/address or source IP | Where the request arrived from the node's perspective |
| Resource | Related index or alias list | Which data the request targeted |
| Request correlation | Request ID, opaque ID, trace ID if present | Connects the event to application/gateway logs |
| Impersonation | Actor and effective user if `run_as` used | Distinguishes caller from represented identity |

Not every event includes every field. Ingest pipelines should preserve the raw event for investigation while adding normalized fields for search, dashboards, and alerts. Do not drop original fields simply because you mapped them to ECS or an internal schema.

## 5. Tracing Requests Across Layers

A search request typically passes through an application, API gateway, or reverse proxy before reaching Elasticsearch. To stitch these logs together, generate a correlation identifier at the entry point and propagate it end-to-end.

### 5.1. Using `X-Opaque-Id`

Applications can send the `X-Opaque-Id` header with a unique value per request:

```http
POST /orders-*/_search
Authorization: ApiKey <API_KEY>
X-Opaque-Id: orders-api:request-8f2a
Content-Type: application/json

{
  "size": 10,
  "query": {
    "term": {
      "status": "paid"
    }
  }
}
```

`X-Opaque-Id` links Elasticsearch requests with application or gateway logs when recorded in both places. Generate values unlikely to collide, enforce internal length conventions, and never put secrets, tokens, emails, or personal data into the header.

In applications using distributed tracing, you can also propagate trace IDs and span IDs per your tracing standard. Do not assume trace IDs automatically appear in every audit event; test your running version and pipeline. `X-Opaque-Id` and trace IDs can coexist with distinct roles.

### 5.2. Correlating Audit Logs with Application Logs

Application logs should capture sufficient business context for investigation without copying full sensitive payloads:

- Authenticated user or principal at the application layer.
- Tenant or business scope the request is authorized to access.
- Request ID/opaque ID and trace ID.
- Business operation, endpoint, expected index alias, and timestamp.
- Aggregate hit count or processing status if appropriate.
- Success/failure outcome and normalized error code.

Elasticsearch audit logs add the Elasticsearch identity, actual action, involved indices, and authorization outcome. When both layers share a correlation ID, teams can trace from a business operation straight to the corresponding Elasticsearch request.

### 5.3. Be Careful with IP Addresses and Proxies

If Elasticsearch receives connections only through a reverse proxy, the address in audit events may reflect the peer address seen by the node—typically the proxy. Retain proxy access logs to know the original client and request path. Trust forwarded headers only from explicitly configured trusted proxies; never treat arbitrary client-supplied headers as proof of source IP.

Synchronize clocks across gateways, applications, Elasticsearch, and logging systems using NTP or standard infrastructure time sync. Clock skew can scramble event timelines even when correlation IDs match.

## 6. Shipping Audit Logs to a Centralized System

Audit files on individual nodes help local troubleshooting, but are insufficient for a production cluster. If a node fails, is deleted, or is compromised, logs stored solely on that node can be lost or tampered with. Ship logs to independent storage using Elastic Agent, Filebeat, Logstash, or your organization's log collector.

General flow:

```mermaid
flowchart LR
    A[Application / API Gateway] -->|Request ID, trace ID| B[Elasticsearch nodes]
    B -->|Audit JSON files| C[Log shipper]
    A -->|Application logs| C
    C -->|TLS, authentication| D[Central logging / SIEM]
    D --> E[Search, dashboard, alert]
    D --> F[Retention / immutable archive]
```

### 6.1. Example: Collecting JSON Files

When audit logs are written in NDJSON, a Filebeat `filestream` input can start like this. Paths are illustrative; substitute each node's actual `path.logs`:

```yaml
filebeat.inputs:
  - type: filestream
    id: elasticsearch-audit
    paths:
      - /var/log/elasticsearch/*_audit.json
    parsers:
      - ndjson:
          target: ""
          add_error_key: true
```

In production, configure authenticated TLS output, manage certificates, verify file read permissions, monitor shipper state, and ensure log rotation does not drop events. If the file format is not NDJSON or uses a custom wrapper, adapt the parser to raw events instead of assuming every line is standalone JSON.

### 6.2. Retaining Raw Events and Normalizing Schemas

Ingest pipelines can normalize fields such as:

- `event.action`, `event.outcome`, `event.category`.
- `user.name`, `user.roles`, `source.ip`.
- `elasticsearch.audit.indices`, `elasticsearch.audit.request_path`.
- `elasticsearch.audit.opaque_id`, `elasticsearch.audit.realm`.
- `host.name`, `cloud.*`, `observer.*` depending on environment.

Exact field names are choices of the pipeline and integration. Keep raw messages or raw events to preserve original evidence and allow re-parsing when schemas evolve. Verify mappings so searchable/aggregatable fields have consistent types; avoid letting the same field alternate inconsistently between string, object, or array.

### 6.3. Partitioning and Retention

Audit logs are append-heavy and queried by time. Store them in data streams or daily/weekly indices based on event volume and retention policy. Consider:

- Storage sizing from events/second, average size, and retention days.
- Replicas, snapshots, and recovery capabilities of the central logging system.
- ILM/data stream lifecycle to roll over and delete data on schedule.
- Encryption in transit and at rest, log read permissions, and separation of administrative duties.
- Storing an independent copy or immutable archive if investigations require tamper-resistance.

Never store audit logs solely inside the same Elasticsearch cluster being audited. If the cluster loses administrative access or goes down, you could simultaneously lose both data and evidence. Use an independent destination or an architecture capable of receiving logs when the source cluster fails.

## 7. Searching and Detecting Anomalous Behavior

After ingestion, build dashboards and alerts around identity, action, outcome, index, source IP, and time. Examples below assume the pipeline normalized events to ECS and stored audit events in the `logs-security.audit-*` data stream.

### 7.1. Finding Denied Access Attempts

```http
GET logs-security.audit-*/_search
{
  "size": 100,
  "sort": [
    { "@timestamp": { "order": "desc" } }
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "event.action": "access_denied" } },
        { "range": {
            "@timestamp": {
              "gte": "now-24h",
              "lte": "now"
            }
        }}
      ]
    }
  }
}
```

### 7.2. Tracking a Service Account on Sensitive Indices

```http
GET logs-security.audit-*/_search
{
  "size": 100,
  "sort": [
    { "@timestamp": { "order": "desc" } }
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "user.name": "svc-orders-api" } },
        { "term": { "event.action": "access_granted" } },
        { "term": { "elasticsearch.audit.indices": "orders-2026.11" } },
        { "range": {
            "@timestamp": {
              "gte": "now-7d",
              "lte": "now"
            }
        }}
      ]
    }
  }
}
```

This query works only if the ingest pipeline maps index names into `elasticsearch.audit.indices` with a type suitable for exact matching. If your schema uses different field names or data types, adjust the query to match the actual mapping.

### 7.3. High-Value Alert Rules

Signals worth considering for a SIEM or alerting system:

- Repeated `authentication_failed` events from one user, API key, or network source in a short interval.
- A service account that normally reads one index beginning to access multiple or other sensitive indices.
- Spikes in `access_denied` following an application release or role mapping change.
- `security_config_change` outside approved change windows.
- `run_as_granted` or `run_as_denied` from applications not designed to use impersonation.
- Authorized access from unusual network sources, times, or nodes relative to baseline.
- A single request ID exhibiting excessive retries or unusual actions in a short window.

Do not alert on single isolated events if that behavior is normal in your environment. Establish baselines per service account, index group, batch schedule, and deployment window to reduce false positives.

## 8. Protecting Audit Logs and Sensitive Log Data

Audit logs contain sensitive data about identities, network addresses, index structures, and system operations. Anyone with read access to audit logs can infer data layouts and organizational activity; therefore, govern log access like security-sensitive data.

### 8.1. Restricting Request Bodies

By default, do not log request bodies without a clear justification. Search bodies can contain usernames, emails, order IDs, search terms, or personal data. Some API bodies contain sensitive configurations or payloads.

If enabling `xpack.security.audit.logfile.events.emit_request_body`, specify which events truly require bodies, who may read logs, how sensitive fields are masked, retention periods, and storage impact. Never treat audit logs as a copy of queries or document sources.

### 8.2. Protecting Files and Transport

- Restrict audit file read permissions to the log-collecting service account and authorized operators.
- Use TLS and authentication when shipping logs to centralized systems.
- Apply dedicated permissions for audit dashboards, indices/data streams, and export functions.
- Monitor file deletion, permission changes, or shipper stoppages on source nodes.
- Store logs in an independent system; use immutable storage if audit integrity requires it.
- Synchronize clocks and preserve node/cluster details to identify originators.

### 8.3. Retention and Privacy

Audit log retention should align with legal, contractual, security policy, and investigation requirements. Too short a retention risks losing evidence before an incident is detected; indefinite retention increases personal data exposure and storage cost. Define rollover, snapshot, archive, and controlled deletion schedules.

Never grant audited personnel full permissions to modify or delete the audit storage system. Separate duties among Elasticsearch admins, log pipeline admins, investigators, and retention approvers. Log administrative actions on the audit system in an independent storage platform.

## 9. Testing Audit Logging

Before rolling out to production, create a test plan using test users and test indices. Never use administrative accounts or sensitive production data to trigger test failures.

| Test Case | Action | Expected Verification |
| --- | --- | --- |
| Successful authentication | Call API with valid user/service account | Success authentication event recorded per config |
| Failed authentication | Use invalid test credential | Failure event recorded; no plaintext credential logged |
| Permitted access | Read an index granted by role | `access_granted` recorded if included |
| Denied access | Call an index outside role scope | `access_denied` and related resource recorded if emitted |
| Run as | Execute request on behalf of another user in test | Both actor and effective user captured |
| Security change | Modify a test role or role mapping | Security change event recorded as supported by version |
| Correlation | Send request with `X-Opaque-Id` | Event correlates with application/gateway logs |
| Log forwarding | Generate events and inspect central data stream | Events arrive completely, parse cleanly, raw fields kept |
| Rotation/retention | Generate enough logs to trigger rotation/rollover in test | Zero event loss; proper file permissions and lifecycle |

After testing, confirm both log quality and pipeline continuity: accurate timestamps, clear origin nodes, correctly parsed indices/actions, working alerts, and detection when a shipper stops sending. A log file existing on a node does not prove the central audit system is receiving complete data.

## 10. Investigating a Data Access Event

When alerted that an account may have read out-of-scope data, follow a structured sequence:

1. Identify the timeframe, user/API key, sensitive index, and request ID from the alert or application logs.
2. Query audit events by user, opaque ID, action, and time window; gather both related success and failure events.
3. Inspect realm, roles, API key identity, and `run_as` metadata to confirm the effective identity.
4. Cross-reference source IP in audit logs with gateway/proxy access logs; verify whether traffic followed expected paths.
5. Check application logs for tenant, business operation, query context, and aggregate hit counts.
6. Check recent security configuration changes around that window, including users, roles, and role mappings.
7. If you need to know which exact documents were returned, use business telemetry or application-layer logging designed for that purpose; never infer document lists from `access_granted`.
8. Preserve original evidence, record investigation queries and collection timestamps, and follow your organization's incident response process.

When discovering compromised credentials or active unauthorized access, perform containment per security procedures: disable or rotate affected credentials, narrow privileges, block access sources where appropriate, and preserve logs before making changes. Afterward, determine impacted data scope, timeframe, and related systems.

## 11. Common Errors and Fixes

### Seeing Only Failure Events, No Successful Access

Check whether `xpack.security.audit.logfile.events.include` contains `access_granted` and the required authentication events. After updating, test a permitted request and verify the raw audit file contains the event. A dashboard missing events can also result from pipeline parsing or filtering mistakes.

### Audit Logs Missing After Enabling Settings

Check configuration on the exact node, node status after restart, startup logs, license/subscription, `path.logs` path, file write permissions, and event include settings. Updating only one node leaves requests hitting other nodes unlogged as expected.

### Audit Logs Growing Too Large

Measure event rates by action type, node, and service account. Review event includes, suppress noise using version-supported filters, eliminate redundant requests, and design rollover/retention. Do not blindly remove `access_granted` if it is a core audit requirement.

### Cannot Correlate Requests with Application Logs

Verify `X-Opaque-Id` is sent by the application, preserved by proxies, and retained in raw audit events. Ensure the ID is not regenerated across retries if grouping them into one business action; you can attach a separate attempt ID to distinguish individual calls.

### Audit Events Missing Index or User Fields

Not all events share the same structure. Inspect raw events first, then update ingest pipelines to handle variants while preserving the raw payload. Never treat an absent field in an event as an empty value with business meaning.

### Logs Present on Nodes but Missing Centrally

Check file read permissions, file rotation, shipper registry/state, backpressure, parse errors, TLS/authentication, and ingest limits. Monitor event counts at source and destination; configure alerts when no new logs arrive from a node for an unusual interval.

## 12. Implementation Checklist

- [ ] Define audit objectives, sensitive index groups, required events, and subscription/license support.
- [ ] Enable audit logging on all monitored nodes and verify events are written.
- [ ] Include `access_granted` if authorized access traceability is required, alongside failure and security change events.
- [ ] Use dedicated users, service accounts, and API keys per workload; avoid shared accounts.
- [ ] Preserve both actor and effective user when using `run_as`.
- [ ] Propagate `X-Opaque-Id` or correlation IDs across gateways, applications, and Elasticsearch.
- [ ] Ship audit logs to independent centralized storage over protected connections.
- [ ] Preserve raw events, normalize schemas, and verify mappings of searchable fields.
- [ ] Restrict request bodies, mask sensitive data, and restrict read permissions on audit logs.
- [ ] Configure retention, snapshots/archives, and immutable storage per policy.
- [ ] Build dashboards/alerts for authentication failures, access denials, sensitive index access, and security config changes.
- [ ] Test event coverage, log forwarding, rotation, alerts, and correlation with application logs.
- [ ] Remember that audit events do not log full per-document read histories; add application-level auditing when business requirements demand it.

Audit logging is valuable only when events are captured completely, tied to accurate identities, shipped to secure storage, and correlated with real request flows. Good design lets teams determine who performed which action on which index, detect anomalous changes, and investigate incidents with verifiable evidence.
