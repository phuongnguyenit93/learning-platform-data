# Impact of Sampling, Retention, and Access Control on Results

A search in Jaeger can return full traces, partial traces, or zero results. Empty results do not necessarily mean a request never ran. Data may have been dropped by sampling, expired past retention, not yet written or indexed, or the current user may lack permission to read that data scope.

In Jaeger v2, applications typically emit spans via OpenTelemetry/OTLP, the ingest pipeline processes and writes data to storage, and the Query Service reads data for Jaeger UI and Query API searches. The three factors—sampling, retention, and access control—take effect at different stages:

- **Sampling** decides which traces/spans are kept to continue into the pipeline or storage.
- **Retention** decides how long stored data remains intact and queryable.
- **Access control** decides which users or clients can read data and what scope they can view.

Understanding these three factors separates traces that were never stored, traces deleted per policy, and traces that exist yet remain hidden under your current permission scope.

## 1. Search results reflect queryable data

Jaeger UI does not search directly across every running application. The UI sends requests to the Query Service; the Query Service reads backend storage and returns traces matching the search criteria, retained data, and request permissions.

General flow:

~~~text
Application + OpenTelemetry SDK
        |
        | span / OTLP
        v
SDK sampling (if configured)
        |
        v
Jaeger v2 ingest pipeline
  receiver -> processors -> storage exporter
        |                       |
        | sampling/filter       v
        |                  Trace storage
        |                       |
        |                 retention / TTL
        |                       |
        +-----------------------+
                                v
User -> UI / Query API -> Query Service
                    |
                    v
            Authentication / authorization
                    |
                    v
           Results within allowed scope
~~~

This diagram illustrates logical control points; authentication may sit at an ingress, API gateway, proxy, or backend layer depending on deployment. Sampling usually lives in the SDK or collector processors. Retention is usually managed by storage/backend. The Query Service can only return data provided by storage that the request is authorized to read.

Search results therefore depend simultaneously on:

1. Whether traces/spans were created and exported.
2. Whether sampling and processors kept the data.
3. Whether the exporter wrote successfully to the right storage.
4. Whether data remains within retention and indexes are ready.
5. Whether the user queries the right environment, tenant, or authorized scope.
6. Whether service, operation, time range, tags, and duration filters exclude the trace.

## 2. How sampling affects traces appearing in search

Sampling reduces the volume of tracing data transmitted and stored. When a trace is dropped before reaching storage, Jaeger cannot find it. This is intentional policy behavior, not necessarily a pipeline failure.

### Head sampling in the OpenTelemetry SDK

Head sampling decides early, typically when the root span starts. If the sampler does not select the trace, the SDK may neither record nor export its spans. When that happens:

- Trace IDs may still appear in application logs if log correlation writes them before or independently of export decisions.
- Jaeger has no trace to return if no spans were sent and persisted.
- Searching by service, operation, or trace ID cannot recover data dropped in the SDK.
- The fraction of traces visible in Jaeger is usually lower than total requests handled by the application.

With parent-based sampling, the parent's decision propagates to child spans through trace context. This keeps traces consistent across services, yet also means a trace dropped at entry will not appear in downstream services either.

### Tail sampling in the collector

Tail sampling defers the decision until the collector receives spans for a trace within a wait window. Processors can prioritize keeping traces with error statuses, high durations, or matching attributes. Traces not meeting policies are not forwarded to the storage exporter.

If an expected trace is missing, check:

- Did SDK head sampling drop the trace before sending?
- Is the tail sampling processor enabled in the pipeline?
- Are spans of the same trace routed to the same tail-sampling instance?
- Did spans carrying the error status or required attributes arrive before the decision timeout expired?
- Does the policy actually match the emitted span/resource values?
- Did buffers or memory limits evict/drop the trace?

Tail sampling evaluates only spans that reach the processor. It cannot recover spans dropped by the SDK, lost on the network, or filtered out by an upstream collector.

### Complete traces vs. partial traces

Sampling or export failures can leave a trace with only partial spans. For instance, the API gateway span is stored while the payment service branch is missing. Causes can include inconsistent downstream samplers, broken context propagation, exporter failures, or span-filtering processors.

Do not immediately conclude a service was never called just because its span is missing from the trace. Check that service's logs, trace IDs at each hop, sampling policies, and exporter errors. If a downstream service starts a new trace ID due to context loss, searching by the original trace ID will not show that new trace.

## 3. Retention determines how long traces are kept

Retention is how long storage keeps data before deleting it or making it unavailable per policy. Once a trace expires past retention, the Query Service cannot return it even though the original request ran and spans were written cleanly.

Retention is usually configured in backend storage or the data management layer. Exact settings depend on storage type and Jaeger v2 deployment; do not assume every backend uses the same variable or TTL configuration method.

### How does retention affect lists and search results?

- Older traces disappear when looking up by trace ID.
- Services or operations with only historical data may vanish from query catalogs once data is purged or indexes update.
- A running service may not appear if it emitted no traces within the retained timeframe.
- Dashboards or trace links saved longer than retention may point to traces that no longer exist.
- Increasing the UI time range cannot bypass storage retention limits.

For example, storage keeps traces for only seven days. A request from ten days ago has expired. Searching by trace ID, service, and operation returns empty; this behavior aligns with storage policy.

### Retention is not the same as time range

Time range is a query filter chosen by the user. Retention is the boundary of data actually remaining in the backend.

| Concept | Controlled by | Effect |
|---|---|---|
| Time range / lookback | User or querying client | Selects the interval to search within available data |
| Retention / TTL | Storage/backend or retention policy | Determines whether old data is still kept or deleted |
| Index refresh / visibility | Storage and Query Service | Affects when newly written data becomes searchable |

If the time range is 30 days yet retention is only seven days, queries can return data only from the last seven days. Conversely, if the time range is one hour, a trace from two hours ago will not appear even if retention is 30 days.

### Ingest and indexing delay

A newly exported trace may not show up immediately in the UI due to batch processors, exporter queues, storage writes, or index refreshes. This is data visibility delay, distinct from retention. If a trace is missing right after a request, wait an interval appropriate for your backend and retry while checking ingest and storage errors.

Do not extend retention to fix indexing or exporter bugs. Retention keeps data longer after it is written; it cannot make unwritten traces appear.

## 4. Access control can restrict search results

Jaeger UI and Query API are read interfaces for tracing data. In shared environments, access must be controlled so users view only traces within their authorized scope.

Jaeger can be deployed behind an ingress, reverse proxy, API gateway, or platform authentication layer. Storage backends may also have their own credentials and authorization controls. Exact mechanisms depend on architecture; do not assume every Jaeger v2 build provides the same built-in RBAC or multi-tenancy model.

### Common control layers

| Layer | Role | Control examples |
|---|---|---|
| UI / Ingress / API gateway | Authenticate users and protect endpoints | OIDC, sessions, access tokens, allowlists |
| Authorization layer | Decide which APIs and scopes a user/group may access | Roles, groups, tenants, project scopes |
| Query Service | Execute queries for accepted requests | API limits and backend readers |
| Storage backend | Protect direct read/write data access | Credentials, roles, index/database permissions |
| Kubernetes network | Restrict which workloads can connect | NetworkPolicy, Service exposure, namespace isolation |

Putting the UI behind a login gate is insufficient if the Query API remains reachable directly from another network. Secure all data-reading endpoints—including service/operation lists and trace retrieval endpoints—and restrict direct storage access.

### Results vary by permission

Depending on implementation, when a user lacks permission, the system may:

- Return 401 Unauthorized if unauthenticated or token is invalid.
- Return 403 Forbidden if authenticated yet unauthorized.
- Return only data inside authorized tenants/projects.
- Block the request at the gateway before reaching Query Service.

Some multi-tenant systems return an empty list when the current tenant scope has no matching data, even though the trace exists in another tenant. This is tenant/access-scope behavior, not proof the trace was sampled out or expired.

There is no universal rule that every permission failure returns 403. A proxy may return 404, redirect to a login page, or hide resources to avoid leaking data existence. Inspect response statuses, headers, gateway logs, and request identity before concluding.

## 5. Distinguishing empty results from access errors

When Search returns no traces, inspect both UI output and the HTTP requests the UI sends to the Query API.

| Symptom | Possibility | Next check |
|---|---|---|
| API returns 200 with empty list | No matching data in query scope; sampling, retention, filters, or tenant scope | Relax filters, check trace ID, retention, and tenant |
| API returns 401 | Missing or expired authentication | Re-authenticate, check tokens/cookies |
| API returns 403 | User authenticated yet unauthorized | Check roles, groups, and policies |
| API returns 404 | Wrong path, base path, or gateway intentionally hides resource | Check routes and gateway logs |
| API returns 5xx | Query Service, storage, or proxy error | Check logs and health of dependencies |
| UI keeps redirecting | Session/cookie or auth proxy callback misconfiguration | Check domain, TLS, cookies, and identity provider |
| Only some services appear | Differing scopes/tenants or ingested data | Compare permissions and trace resources |

An HTTP 200 with an empty list does not prove a user has permission to see all data. If the authorization layer filters by tenant, empty results may reflect an allowed scope containing no matching traces. Verify using a test account with known permissions and a trace ID created inside the target tenant.

## 6. Combining all three factors when investigating a missing trace

Sampling, retention, and access control can affect a single search simultaneously. Check in order to avoid misattributing the cause:

1. **Verify identity and query scope.** Confirm you are signed into the right user, project/tenant, environment, and cluster.
2. **Check whether API calls are permitted.** Inspect response statuses, gateway logs, and Query Service logs.
3. **Relax search filters.** Clear operation, tags, and duration; widen the time range within retained data bounds.
4. **Check retention.** Confirm the trace timestamp falls inside the window the backend still retains.
5. **Check sampling.** Verify SDK samplers, tail sampling policies, and processor filters.
6. **Check ingest/storage.** Confirm receivers accept spans, exporters write to the right backend, and indexes are ready.
7. **Query by trace ID.** Use the full trace ID via UI/API within the right permission scope.

If a trace ID was logged yet cannot be found, the log only proves the application had context at logging time. It does not prove the SDK exported spans, the collector retained the trace, or storage still holds the data.

## 7. Example: trace dropped by sampling

An application uses 10% head sampling. A request gets a valid trace ID and logs record it. The sampler decides not to select the trace, so the SDK never exports spans. An operator opens Jaeger, picks the right service and time range, and finds nothing.

Verification steps:

- Inspect sampler configuration in the exact application process.
- Confirm the request fell into the unsampled group.
- Check exporter logs or aggregate metrics to confirm the SDK did not emit the trace.
- Send a sampled test request in a test environment and confirm the trace appears.

In this case, raising retention or altering Query API settings will not help because the data was never sent to storage. If error traces must be kept, consider tail sampling and ensure the SDK does not drop traces requiring evaluation beforehand.

## 8. Example: trace expired past retention

A trace was written cleanly to storage, yet policy retains data for only seven days. An operator grabs a trace ID from a ten-day-old ticket and searches Jaeger. The Query Service returns empty.

Verification steps:

- Check the request timestamp and active retention period.
- Confirm the backend deleted data per TTL or lifecycle policy.
- Check snapshots/archives if your organization maintains separate long-term storage.
- If longer investigations are required, adjust retention or archive policies before data expires.

You cannot recover a trace merely by widening the time range once the backend has deleted it. Recovery is possible only when backups/archives or copies still exist.

## 9. Example: trace exists yet user lacks permission

Suppose two teams share one Jaeger Query Service. Team A can read project commerce; Team B can only read project payments. A commerce trace is stored cleanly, yet a Team B user looks up that trace ID.

Depending on the authorization layer, the request may be denied or scoped strictly to payments data. The user may see empty results even though the trace exists in storage.

To verify:

1. Check the active user and group membership.
2. Inspect the tenant/project scope applied by the gateway or authorization layer.
3. Use a test account with commerce permissions to query the same trace ID.
4. Compare gateway/Query Service responses and logs without leaking trace contents to unauthorized users.
5. Grant least-privilege access if the user has a valid business need.

Do not grant read access to all storage just to resolve a single trace request. Use group, project, or tenant scopes aligned with your platform's authorization model.

## 10. Searching via the Query API within authorized scope

Common read endpoints on the Jaeger Query API:

| Endpoint | Purpose |
|---|---|
| `GET /api/services` | List services with queryable data |
| `GET /api/operations?service=...` | List operations for a service |
| `GET /api/traces` | Search traces by criteria |
| `GET /api/traces/{traceID}` | Retrieve a trace by ID |

Example querying services and traces:

~~~bash
# Service list
curl -i http://localhost:16686/api/services

# Operation list for a service
curl -i --get http://localhost:16686/api/operations --data-urlencode 'service=order-service'

# Retrieve trace by ID
curl -i http://localhost:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736
~~~

These examples assume the Query Service is exposed at `localhost:16686` without extra authentication. In environments with gateways, TLS, or authentication, use URLs and credentials per organizational guidance. Never record real tokens in shell history or share logs containing tokens.

The API can support time, duration, service, operation, and tag parameters. `start` and `end` in the Jaeger Query API typically use Unix microseconds; do not pass OTLP nanosecond timestamps into those parameters without converting. Even with a valid request, results remain governed by sampling, retention, and access scope.

## 11. Designing retention aligned with investigation goals

Retention should reflect operational goals, storage cost, trace volume, and compliance rules. Key questions to answer:

- How many days after an incident do operations teams typically need to investigate?
- Do error or slow traces need longer retention than normal traces?
- Does the backend support retention policies per index, tenant, or data tier?
- How fast does storage grow with traffic volume and span size?
- Are archives/snapshots available for investigating older incidents?
- Within what timeframe must sensitive data be deleted?

Do not assume Jaeger v2 provides one uniform retention setting across every storage backend. Elasticsearch/OpenSearch, Cassandra, ClickHouse, or other backends each have distinct TTL/lifecycle mechanisms and operational procedures. Configure per your backend's documentation, verify data actually gets purged on schedule, and monitor storage usage.

Sampling and retention are separate levers. Sampling reduces data before storage; retention deletes stored data after a period of time. Raising retention will not bring back sampled-out traces, and raising sampling rates will not keep traces longer.

## 12. Designing secure access control for Jaeger UI/API

Traces can contain URLs, internal service names, error details, SQL metadata, and business attributes. Read access to traces should be treated as access to internal operational data.

Principles:

- Place Jaeger UI and Query API behind proper authentication.
- Enforce role-, group-, project-, or tenant-based authorization if supported by your platform.
- Protect APIs as well, not just UI pages.
- Restrict direct storage access and issue separate credentials for readers and writers.
- Use TLS across untrusted network paths.
- Use NetworkPolicy or firewalls to restrict which workloads can reach query endpoints.
- Avoid exposing the Query API publicly without authentication and authorization.
- Do not write full trace responses into access logs if they might hold sensitive data.
- Periodically review permissions and revoke access when users change teams or leave projects.

When using multi-tenancy, ensure tenants are determined by a trusted mechanism such as identity claims or gateway-injected headers. Never allow clients to pick an arbitrary tenant header unless the backend validates it; otherwise, users could access data outside their granted scope.

## 13. Symptom and cause matrix

| Symptom | Sampling | Retention | Access control / scope |
|---|---|---|---|
| Trace ID in logs yet missing in UI | Trace may not have been exported or tail sampler dropped it | Data may have expired | User may not belong to the tenant holding the trace |
| Service does not appear | No spans retained for that service | Service data expired | Catalog restricted by scope |
| Trace has only partial spans | Some spans dropped or trace split | Older segments expired in backends with differing lifecycles | Subset of data outside user's allowed scope |
| API returns 401/403 | Not a sampling symptom | Not a retention symptom | Authentication or authorization failed |
| API returns 200 yet empty | Trace not stored or did not match filters | Trace no longer in storage | Current tenant/scope has no matching data |
| New trace appears slowly | Tail sampling awaiting decision | Usually not retention | Gateway or policies may add latency, check separately |

This matrix is only a guide. A single symptom can stem from multiple concurrent causes. Use trace IDs, timestamps, API responses, and per-layer logs to verify.

## 14. Checklist before concluding a trace is lost

1. Confirm the full trace ID and request timestamp in UTC.
2. Confirm the active user, role, tenant/project, and target environment.
3. Call the Query API and check HTTP status rather than relying only on the UI.
4. Temporarily clear operation, tags, and duration; expand the time range appropriately.
5. Check storage retention/TTL for the timestamp when the trace occurred.
6. Check SDK head samplers and collector tail sampling policies.
7. Check whether the OTLP receiver, processors, exporter, and backend accepted/wrote data.
8. Confirm the Query Service reads the exact backend that ingest writes to.
9. If the trace has partial spans, compare trace ID, parent span ID, service, and sampling per service.
10. Record evidence and classify the outcome: unexported, sampled/filtered out, expired past retention, unauthorized, unindexed, or wrong filters.

Do not change sampling rate, retention, and access permissions all at once while investigating. Adjust one factor at a time within controlled testing bounds to see which change actually alters results.

## 15. Key principles to remember

- Sampling determines which traces are kept before storage; dropped traces cannot be recovered by the Query Service.
- Tail sampling evaluates only spans reaching the collector; routing and wait timeouts affect completeness.
- Retention determines how long stored data survives; widening the time range cannot reach expired data.
- Indexing/ingest delays can prevent brand-new traces from appearing immediately, distinct from sampling and retention.
- Access control can block API calls or restrict results by role, project, or tenant.
- HTTP 401, 403, 404, 5xx, and empty 200 carry distinct meanings; inspect responses and gateway logs.
- Do not assume every Jaeger v2 deployment shares the same RBAC/multi-tenancy model; verify the actual protection layers.
- Protect UI, Query API, and storage alike; apply least-privilege read access and appropriate TLS.
- Verify with trace IDs alongside timestamps, logs, and metrics; aggregated metrics do not confirm an individual trace.

Jaeger search results sit at the intersection of traces retained by sampling, data still within retention, query scope, and user read permissions. When a trace is missing, verify permissions and scope first, check time range and retention next, and then trace back through sampling and the ingest pipeline. This classification prevents mistaking intentionally sampled-out traces, expired traces, or scoped-out traces for data loss incidents.
