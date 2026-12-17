# Using Proxy Logs and Metrics to Confirm Where Requests Were Denied or Misrouted

A `checkout` service calls `http://inventory.shop.svc.cluster.local:8080/api/items` and receives **HTTP 403**. The network team sees that the TCP connection to the Service address is still established and hastily concludes that "the inventory application is not granting permission". However, a `403` can be generated **right at the source sidecar**, **gateway**, **waypoint**, **destination sidecar**, an external authorization service, or **the inventory application**. Even with an HTTP 200, a request may still have **gone to the wrong backend version**, wrong subset, wrong zone, or wrong upstream route. To answer "who denied it or who misrouted it?", you cannot rely solely on a status code and a single line of `kubectl get svc`.

This lesson belongs to the **Service mesh** chapter, **NETWORK_TROUBLESHOOTING** module, aiming to train evidence-based isolation skills: confirming symptoms and scope, mapping the actual hops, collecting **access logs, response flags/details, route/cluster/upstream metadata, metrics, and traces** at the right proxy, and then correlating them with application logs and effective configuration. Only from there can you distinguish **DNS/IP/routing/TCP/TLS/HTTP**, policy, mTLS, or routing issues. The approach is **measure → compare → test hypotheses**, without disabling security or changing mesh policy by guesswork.

> **Scope:** detailed examples use **Istio/Envoy** because Envoy is common in meshes; the principles apply to other meshes, though commands, metrics, response flags, and control planes differ by **product, version, sidecar/ambient mode, and observability configuration**. Some meshes such as Linkerd use their own proxy and telemetry and do not have an Envoy admin API by default. Hostnames, namespaces, IPs, and request IDs in this lesson are illustrative. Only read workloads/proxies within authorized scope; access logs may contain sensitive paths, principals, IPs, and headers. **Do not unilaterally enable full-body logging, disable mTLS/authz, restart proxies, or modify a VirtualService** in production.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Draw the actual request path: **client → source proxy → mesh gateway/waypoint → destination proxy → backend application** and the return path.
2. Distinguish **proxy-generated local replies** from **backend/upstream-returned responses**, including HTTP 403, 404, 429, 502, 503, 504, and gRPC statuses.
3. Read Envoy access log fields such as `%RESPONSE_CODE%`, `%RESPONSE_FLAGS%`, `%RESPONSE_CODE_DETAILS%`, `%UPSTREAM_CLUSTER%`, `%UPSTREAM_HOST%`, `%ROUTE_NAME%`, `%REQUESTED_SERVER_NAME%`, and timing.
4. Identify the source of a policy denial: Istio AuthorizationPolicy, external authorization, JWT/authentication, mTLS identity, L7 HTTP filter, gateway route, or the application.
5. Identify **misrouting** by comparing route matches, VirtualService, DestinationRule/subsets, xDS effective config, clusters/endpoints, and backend identity, even when the response is 200.
6. Use `istio_requests_total` metrics, latency/byte metrics when present, Envoy upstream counters, route/cluster counters, trace spans, and application logs within **the same window and the same flow**.
7. Recognize differences between **sidecar** and **ambient ztunnel/waypoint**, TCP/TLS passthrough, gateways, and mesh-bypass traffic.
8. Use `kubectl`, `istioctl proxy-status/proxy-config`, proxy logs, and small timeout-bounded probes to isolate the cause without changing infrastructure on your own.
9. Assess instrumentation completeness: missing access logs, sampling, clock skew, retries/hedging, connection reuse, HTTP/2 multiplexing, NAT, and redaction.
10. Write an investigation report containing **confidence level**, last observed point of the request, responsible owner, and verification tests after an approved change.

## 2. First Rule: An HTTP Status Does Not Say "Who Generated It"

Suppose a client receives `HTTP/1.1 403 Forbidden`. Looking only at the status, you do not yet know whether the response came from:

| Possible response origin | Example | Signals to correlate |
| --- | --- | --- |
| Client-side library or local proxy | Request blocked before entering the mesh | Client error/localhost listener, source proxy log |
| **Source sidecar** | RBAC filter rejects egress | Source proxy local reply/response details |
| **Ingress/egress gateway** | Host/path mismatch, external auth deny | Gateway access log, route name, `response_code_details` |
| **Ambient waypoint** | L7 AuthorizationPolicy reject | Waypoint log/flow, policy match, and identity |
| **Destination sidecar** | L7 authz deny before app | Destination proxy local reply, no request at app |
| **Backend app** | Inventory handler actually returns 403 | App request ID, destination proxy upstream response |
| **Upstream middlebox** | WAF/reverse proxy outside the mesh returns 403 | Upstream identity/address, external gateway logs |

Not every system has all of these hops. **If the mesh has no source sidecar or L7 waypoint, do not assume that hop exists.** The client receiving `403` proves that some HTTP responder returned that code; it **does not prove the destination application processed the request**.

## 3. From Control Plane Intent to Data Plane Path

`VirtualService`, `DestinationRule`, `AuthorizationPolicy`, `PeerAuthentication`, mesh gateway resources, and Kubernetes Service/EndpointSlice describe **configuration intent**. A proxy actually processes requests based on **configuration that has been distributed and accepted**: routes, virtual hosts, clusters, listeners, endpoints, TLS contexts, filters, and policies. A valid manifest in the API **does not by itself prove the proxy on the relevant node received the xDS update**.

```mermaid
flowchart LR
    C["Client application"] --> SP["Source proxy<br/>sidecar / local redirect"]
    SP --> GW["Gateway / waypoint<br/>if traversed"]
    GW --> DP["Destination proxy<br/>if present"]
    DP --> A["Backend application"]
    CP["Mesh control plane<br/>desired config + xDS"] -. "listeners/routes/clusters/endpoints" .-> SP
    CP -. "config & policy" .-> GW
    CP -. "config & policy" .-> DP
```

**The actual path may differ from the diagram:** the source proxy may connect directly to the backend sidecar; an egress gateway appears only for traffic routed through it; ambient has **L4 ztunnel** and L7 waypoint (if applied) rather than a per-Pod Envoy sidecar. HostNetwork, bypass annotations, direct Pod IP calls, plaintext paths, and out-of-mesh traffic must be verified separately.

### 3.1. Four Layers of Evidence

1. **Declared:** manifests/Kubernetes resources describing the desired route/policy.
2. **Distributed:** control plane and proxy sync/status showing the config was sent/received.
3. **Programmed:** effective listeners, routes, clusters, endpoints, filter chains, and policies on the relevant proxy.
4. **Observed flow:** access logs/counters/traces/packets/app logs proving which hops a specific request traversed and where it terminated.

Do not promote evidence from (1) to (4) merely because a previous `kubectl apply` succeeded.

## 4. Mapping the Hops for Each Request Source

| Scenario | Possible path | Easy to mistake |
| --- | --- | --- |
| Sidecar Pod → Sidecar Pod | Source app → source Envoy → destination Envoy → target app | Skipping source proxy loses outbound deny evidence |
| Internet client → ingress | External LB → ingress gateway → destination proxy → app | LB may return errors before ingress |
| Pod → external service | Source sidecar → egress gateway (if policy) → external endpoint | Egress gateway is not mandatory for all egress |
| Sidecar → ambient | Source Envoy → ztunnel/waypoint per policy → backend | Each hop has different telemetry |
| Same-mesh ambient | Source ztunnel → destination ztunnel, possibly via waypoint | Not every ztunnel has L7 logs by default |
| HTTP/gRPC via gateway | Gateway Envoy → upstream cluster → Pod/app | 503 can come from gateway, destination proxy, or app |
| TLS passthrough | SNI-based L4 routing via gateway | Proxy cannot read HTTP path/status without terminating TLS |

**Separating inbound/outbound:** **source proxy outbound** and **destination proxy inbound** access logs may describe the same RPC from two perspectives. They do not necessarily share the same request ID if headers are not propagated or are replaced, and not every mesh logs both. With retries, **a single client request can generate multiple upstream attempts** and multiple log lines.

## 5. Locking Incident Coordinates Before Searching Logs

A diagnostic request lacking "from where to where" easily leads to reading the wrong proxy:

```text
Incident ID + UTC begin/end and timezone:
Cluster/context, namespace/source Pod/source node:
Destination service DNS, VIP/backend IP, port, protocol:
Client method/path/Host or :authority/SNI, request ID:
Traffic entry: Pod, external LB, ingress gateway, egress gateway:
Mesh product/version; sidecar or ambient enrollment:
Source/destination proxies actually present and ready:
Expected VirtualService route / DestinationRule subset/backend:
Observed HTTP status, gRPC status, TCP/TLS errno, elapsed:
Retry policy, upstream attempt count, connection reuse:
Source identity/principal, destination identity (redacted):
Log availability/sampling, clocks and trace context:
RBAC/host access and approved read-only probe budget:
```

Example of precise scoping:

> "From 09:14:00–09:15:00 UTC, Pod `checkout-7f...` in namespace `shop` on node A called `GET /api/items` with `:authority=inventory.shop.svc.cluster.local`, TCP/8080, through a source sidecar and destination sidecar; the client saw HTTP 403 for request ID `req-4a2`. We need to determine which proxy or application generated the 403."

Compare with:

> "Service mesh is blocking requests" — missing source, path, protocol, code-generation point, and timestamp.

## 6. Logs Are Only Meaningful When You Know Which Hop Recorded Them

Common log types:

| Source | Data type | What it can confirm | What it cannot yet confirm |
| --- | --- | --- | --- |
| Client app | URL, deadline, result, request ID | What the client observed | Which proxy blocked it |
| Source Envoy outbound access log | route/cluster/upstream selection, downstream result | How the source proxy handled the flow | Whether the backend app ran the handler |
| Ingress/egress gateway access log | virtual host, route, upstream cluster, response | What the gateway decided | Whether downstream hops completed |
| Waypoint L7 log | request/route/authz at the waypoint | Observed L7 behavior at the waypoint | Whether traffic bypassing the waypoint behaves the same |
| Destination Envoy inbound log | local deny/upstream app response | Whether the request reached the destination proxy | Whether the app committed business logic |
| ztunnel/sidecar L4 metrics | L4 connection, identity, byte/error details depending on implementation | Transport/proxy L4 observation | HTTP status/path if non-L7 |
| Backend app log | Handler, status, request/trace ID | What the app received and responded | Whether the client received the full response |
| External LB/WAF | External request handling | Error before mesh ingress | Inside-mesh path if it never arrived |

**A missing log line** has at least five explanations: the request never reached that hop, access logging is not enabled, a filter/sampling dropped the log, you are querying the wrong Pod/container/time, or the log pipeline dropped data. Therefore, **absence of log ≠ proof packet dropped**.

## 7. Key Fields in Envoy Access Logs

Envoy can emit access logs in text or structured JSON. A format sufficient to isolate an HTTP request (when the proxy has these fields configured) can include:

| Envoy format field | Meaning during analysis |
| --- | --- |
| `%START_TIME%` | Request timestamp at the proxy (include timezone) |
| `%REQ(X-REQUEST-ID)%` | Correlation ID header if present/propagated |
| `%REQ(:METHOD)%` | HTTP method |
| `%REQ(:AUTHORITY)%` | HTTP Host/authority used for virtual-host matching |
| `%REQ(X-ENVOY-ORIGINAL-PATH?:PATH)%` | Path/original path when rewritten (depending on support) |
| `%PROTOCOL%` | HTTP/1.1, HTTP/2... on downstream |
| `%RESPONSE_CODE%` | HTTP code sent to downstream |
| `%GRPC_STATUS%` | gRPC status if supported by command/telemetry |
| `%RESPONSE_FLAGS%` | Abbreviation reflecting error/condition recorded by Envoy |
| `%RESPONSE_CODE_DETAILS%` | Detailed description of code origin; implementation/filter-specific |
| `%CONNECTION_TERMINATION_DETAILS%` | Downstream connection termination details if present |
| `%ROUTE_NAME%` | Matched route (may be empty if unmatched) |
| `%UPSTREAM_CLUSTER%` | Envoy cluster selected |
| `%UPSTREAM_HOST%` | Actual upstream endpoint selected, if any |
| `%UPSTREAM_TRANSPORT_FAILURE_REASON%` | Reason for certain upstream transport/TLS failures |
| `%DOWNSTREAM_REMOTE_ADDRESS%` | Remote peer as seen by the proxy |
| `%DOWNSTREAM_DIRECT_REMOTE_ADDRESS%` | Direct peer, useful in trusted proxy chains |
| `%REQUESTED_SERVER_NAME%` | Downstream SNI if present |
| `%DURATION%` | Total downstream request duration (ms for this field) |
| `%RESP(X-ENVOY-UPSTREAM-SERVICE-TIME)%` | Upstream service time header if present, **not guaranteed present/accurate** |

Some fields, access log formatters, or filters may not exist in a given Envoy build. **Do not assume default Istio logs include every field.** If a field has `-`/null, record "not observed"—do not fill in a backend IP or route from desired state.

### 7.1. Sample JSON Format *for Explanation*, Not to Apply Unilaterally

```json
{
  "time": "2026-12-08T09:14:02.351Z",
  "request_id": "req-4a2",
  "method": "GET",
  "authority": "inventory.shop.svc.cluster.local",
  "path": "/api/items",
  "downstream_peer": "10.244.1.20:47112",
  "status": 403,
  "flags": "RBAC",
  "code_details": "rbac_access_denied_matched_policy[...redacted...]",
  "route": "inventory-route",
  "upstream_cluster": null,
  "upstream_host": null,
  "duration_ms": 2
}
```

**This is a hypothetical log**, not JSON that Envoy emits automatically. `status=403` combined with `flags=RBAC` and `code_details` suggests **a local proxy authorization denial** at the logging proxy, *especially if there is no upstream connection/host*. However, to name the exact rule/policy and hop, you still must confirm the **proxy instance, listener/filter chain, policy ownership, and destination app log**; external auth filters or custom local replies may use different details.

## 8. Distinguishing Local Replies from Upstream Responses Using Multiple Signals

**Local reply:** the proxy generates the HTTP/gRPC response directly (e.g., no route, RBAC deny, timeout before upstream, circuit breaking). **Upstream response:** a server/next proxy returns the response and the proxy forwards it to the client. This distinction matters because both can carry HTTP `503`.

| Signal | Suggests local reply | Suggests upstream response |
| --- | --- | --- |
| `%RESPONSE_CODE_DETAILS%` | `route_not_found`, `rbac_access_denied...`, or upstream connect error | `via_upstream` (when present) |
| `%UPSTREAM_HOST%` | Empty when no upstream was selected/opened | Has a selected endpoint |
| `%RESPONSE_FLAGS%` | `NR`, `RBAC`, `UH`, `UF`, `UT`... depending on error | `-` when upstream returns a normal response, though not absolute |
| Destination proxy/app log | Usually no request seen if blocked earlier | Corresponding log present if telemetry is sufficient |
| Upstream connection/attempt metrics | No attempt or failed attempt (depending on local reply) | At least one attempt |
| Request span/trace | Ends at proxy/filter before upstream | Contains downstream/upstream/backend spans |

**Never use a single field as an absolute verdict.** `UPSTREAM_HOST` may have been selected while the connection failed and the proxy generated a local `503`; destination app logs may be absent because access logging is disabled; `flags=-` does not prove all hops were healthy. Combine at least **source proxy log + destination proxy/backend log + route/cluster state + time/request ID**.

## 9. Response Flags: Directional Clues, Not an Automatic Diagnostic Table

Envoy commonly has a set of response flags; exact names/conditions should be checked for the Envoy version in use. Frequent examples:

| Flag | General meaning | Verification step |
| --- | --- | --- |
| `NR` | **No Route Found** / route mismatch | Listener, virtual host, `:authority`, path, SNI, effective route |
| `RBAC` | Rejected by HTTP/TCP RBAC filter | Authz rules, principal/identity, metadata, proxy policy |
| `UH` | **No Healthy Upstream** | Endpoint discovery, EDS/health, subset, outlier detection |
| `UF` | **Upstream Connection Failure** | TCP connect, upstream TLS/mTLS, route/NetworkPolicy, backend listener |
| `UT` | **Upstream Request Timeout** | Route timeout, retries, backend latency, upstream progress |
| `UO` | **Upstream Overflow** | Circuit breakers/limits, pending requests/connections |
| `UC` | **Upstream Connection Termination** | Upstream FIN/RST/close, server/proxy logs |
| `URX` | Retry limit exceeded | Retry policy, attempt logs, status, and upstream resets |
| `DC` | Downstream connection termination (in supported contexts) | Client abort/reset/network, capture/timeout/trace |
| `-` | No abnormal response flag recorded | Does **not** guarantee route/backend or business logic correctness |

This list is **non-exhaustive**: flags can appear in combination, some errors have more specific `response_code_details`, and not every flag maps 1:1 to a fixed HTTP status. For instance, `UF` can appear with `503`, but involve a backend socket/TLS failure—it does not prove "the server app returned 503". **Flag names do not replace logs/counters/packets at the failing hop.**

### 9.1. Distinguishing `NR` and `UH`

- `NR`: there may be **no matching route** for Host/path/SNI/port on the listener. Check virtual host domains, match precedence, and proxy config.
- `UH`: a route/cluster may have been selected, but there are **no usable healthy endpoints**. Check EDS, subset labels, readiness, outlier ejection, and endpoint locality.

A Kubernetes Service/EndpointSlice can have Ready Pods while Envoy still reports `UH` if the **proxy cluster/subset EDS differs** or the proxy has not received the update. Conversely, `NR` can occur even when all backends are healthy: the route matcher did not match the request, not a loss of IP connectivity.

## 10. Response-Code-Details Help Distinguish Causes, Not Identify Policies Alone

`%RESPONSE_CODE_DETAILS%` is typically more specific than `%RESPONSE_CODE%`: examples include `route_not_found`, `direct_response`, `via_upstream`, `upstream_reset_before_response_started{...}`, `upstream_response_timeout`, and `rbac_access_denied_matched_policy[...]`. **Actual strings depend on Envoy version, HTTP filters, extensions, and route configuration**; do not treat illustrative strings as the sole standard.

### 10.1. Example: Same 503, Four Sources

```text
Case A: status=503 flags=UH details=no_healthy_upstream
        cluster=outbound|8080|v2|inventory.shop.svc.cluster.local
        upstream_host=-

Case B: status=503 flags=UF details=upstream_reset_before_response_started{...}
        cluster=outbound|8080||inventory.shop.svc.cluster.local
        upstream_host=10.244.8.17:8080

Case C: status=503 flags=UO details=...pending_overflow...
        upstream_host=-

Case D: status=503 flags=- details=via_upstream
        upstream_host=10.244.8.17:8080
        backend app log: "GET /api/items returned 503"
```

These logs are **hypothetical simplifications** and do not guarantee a given Envoy build emits the exact details strings. Key point: A points to **no eligible endpoint**, B points to **upstream connection failure**, C points to **limits/circuit breaking**, and D has evidence that **upstream actually returned 503**. Status code alone tells you none of this.

### 10.2. When Fields Are Missing

If the log only contains `"GET /api/items 503"`, state: "Insufficient data to determine whether 503 was generated by the proxy or upstream." Correlate **proxy cluster/endpoint stats, upstream access logs, and request IDs/traces**, or ask the owner to add **non-sensitive metadata log fields** with a time limit rather than enabling full request/response body capture.

## 11. Metrics Complement Access Logs: Volume, Status, Origin, and Upstream

Logs answer "**which request went where?**"; metrics answer "**in what time window, how many errors occurred, at which proxy, and at which hop did they spike?**". Never read a cumulative counter since proxy startup and attribute the entire count to a 30-second incident.

### 11.1. Commonly Useful Metric Groups

| Group | Example/meaning | Pitfalls |
| --- | --- | --- |
| Service-mesh request counter | `istio_requests_total` by reporter/source/destination/response_code... if exported | Labels and modes vary by telemetry config/version |
| Request duration | Histogram/sum/count e.g. `istio_request_duration_milliseconds` (when present) | Milliseconds vs seconds, histogram buckets, sampling |
| Request/response bytes | `istio_request_bytes`, `istio_response_bytes` if configured | Bytes through proxy differ from app payload/overhead |
| Envoy downstream HTTP | `downstream_rq_4xx/5xx` per HTTP connection manager | Shows 4xx/5xx at proxy, does not tell who generated it from counter alone |
| Envoy upstream request | `upstream_rq_total`, `upstream_rq_5xx` or namespaced `cluster.*` counters | Aggregated by cluster, includes retry attempts, not unique client requests |
| Envoy upstream connection | `upstream_cx_connect_fail`, `upstream_cx_destroy...` | Reflects connection lifecycle only, does not always pinpoint policy |
| Cluster/pool circuit breaker | `upstream_rq_pending_overflow`, `upstream_cx_overflow` if present | Does not automatically mean a backend service outage |
| Endpoint/outlier | Health/ejection/EDS counts per cluster | "No healthy" can be due to subset/locality, not dead Pods |
| Proxy connections | Active connections, downstream/upstream open | Current gauge, not a request count |
| Proxy/authz filters | Deny/error/allow counters, ext_authz/rbac if exported | Not all filters export metrics or share naming |

**Important:** the names above are **common examples**, not a guaranteed catalog across every Istio/Envoy deployment. Names can be normalized, turned into Prometheus labels, or disabled via metrics filters; use the `/stats`/Prometheus/telemetry pipeline **that the system actually exports**, noting source/reporter and version.

### 11.2. PromQL Example Checking 403 by Reporter

```promql
sum by (reporter, source_workload, destination_service, response_code) (
  rate(istio_requests_total{
    destination_service="inventory.shop.svc.cluster.local",
    response_code="403"
  }[5m])
)
```

This is an **illustrative query**: labels may be absent, renamed, or use a different service FQDN value. Prometheus `rate` returns **events/second** over the window, not an absolute event count. If the query returns empty, verify telemetry/exporter targets and labels before stating "no 403s".

### 11.3. Two "Reporters" Are Not Two Independent Requests

In Istio telemetry, there are often `reporter="source"` and `reporter="destination"` dimensions when source/destination proxies record metrics. A single request traversing two proxies can create **two series reflecting the same RPC**. Summing both reporters indiscriminately will **double-count** depending on a dashboard's goal.

- The source reporter reflects what the source proxy observed; on a source local reject, **the destination reporter may not increment**.
- The destination reporter reflects the destination proxy if present/on the path and telemetry is active; an app reject can still appear in the destination reporter.
- Egress/ingress gateways can also emit metrics; these may be labeled with source/destination differently than expected in multi-hop flows.

**Read the actual labels** before inferring "two reports for one request means a retry"; it may simply be two telemetry observation points.

## 12. Response Code, Flags, Duration: One 5xx Chart Is Not Enough

A 503 in 2 ms and a 503 after 30 seconds tell very different stories:

| Observation | Priority hypothesis | What to check |
| --- | --- | --- |
| `NR`/404 in 1 ms | No route match at proxy | Host/path/listener/route |
| `RBAC`/403 in 1 ms | Authz deny at L7 filter | Source principal, rule/policy, proxy identity |
| Immediate `UH`/503 | Cluster has no eligible healthy endpoint | EDS/subset/locality/outlier |
| `UF`/503 after TCP connect fail | Upstream unreachable/TLS handshake fail | Endpoint, listener, mTLS, NetworkPolicy |
| `UT`/504 or 503 after timeout budget | Upstream request did not complete | Route timeout, backend latency, retries |
| HTTP `503` `via_upstream` after 10 ms | Upstream backend/gateway returned 503 | Upstream request ID/status/source |
| HTTP `200` but wrong version | Route/subset/weighted split/sticky | Upstream cluster/host and backend identity |

A 10 ms duration does not by itself prove "local response"; a fast upstream can also return 403 in 10 ms. A 30-second duration does not by itself prove packet loss; a hung backend, retry policy, circuit-breaker queue, proxy timeout, and DB latency can all contribute.

### 12.1. Distinguishing Total Downstream Time from Upstream Time

Envoy access logs can record `%DURATION%`, `%RESPONSE_DURATION%`, `%RESPONSE_TX_DURATION%`, and upstream timings depending on log format/version. These metrics have **different measurement definitions**; do not blindly add numbers together as "network latency" or subtract a field whose semantics are unclear. If a response includes `x-envoy-upstream-service-time`, that header may be populated by an upstream proxy, **not a standard clock across all applications**. Correlate spans/timestamps:

```text
Client starts    t0
Source proxy     downstream receive → upstream connect/attempt
Destination proxy inbound receive → app service
App backend      handler/DB/queue
Response         app → destination proxy → source proxy → client
```

If clocks across nodes are skewed, **do not compare absolute timestamps t2−t1** to compute one-way network delay without verifying synchronization. Use durations measured within the same process and request/trace relationships; record clock offsets.

## 13. Route Matching: When Requests Are Rejected with "No Route"

Envoy HTTP routing is typically layered: **listener/filter chain → HTTP connection manager → virtual host domains → route match → route action/cluster**. Matches can depend on `:authority`/Host, prefix/path, exact headers, method, query parameters, and sometimes SNI/filter chain or port. Requests to the same IP:port can still hit a **different route** if Host/path/headers differ.

### 13.1. Route Mismatch Scenario

```text
Expected:
  GET /api/items
  :authority=inventory.shop.svc.cluster.local
  route=inventory-v2

Actual request:
  GET /item
  :authority=inventory.default.svc.cluster.local

Source proxy access log:
  status=404 flags=NR details=route_not_found
  route=- upstream_cluster=- upstream_host=-
```

This is an example. Only when **the right proxy/log** and effective config show no match should you conclude the request stopped at the route matcher. Check client HTTP Host/`:authority`, path rewrites, SNI under TLS, listener/port, VirtualService hosts/gateways, and effective route order. **Do not edit Kubernetes Service selectors to fix a route mismatch.**

### 13.2. SNI, HTTP Host, and Destination IP Are Three Different Things

- **Destination IP:port** selects the transport endpoint and may match a listener/filter chain.
- **TLS SNI** is sent by the client in ClientHello when present, used for TLS/filter chain selection and certain TLS routing.
- **HTTP Host/`:authority`** is the value inside HTTP after TLS termination/as understood by the app proxy, used for virtual-host/route matching.

A TLS passthrough proxy cannot read the HTTP path/Host inside TLS, so **do not determine L7 routing from HTTP Host in an encrypted packet capture**. A `curl` command with `--resolve` or a literal IP can alter SNI/Host if misused: keep the expected hostname for a meaningful test.

## 14. VirtualService: Desired Route Differs from Envoy Effective Route

In Istio, a `VirtualService` can describe HTTP/TLS/TCP routing, route matches, rewrites, timeouts, retries, mirroring, and weighted destinations. However, accepted YAML in the cluster is only **input** to the Istio control plane; different proxies may see different route configs due to gateway binding, namespace/exportTo/Sidecar scoping, revisions, workload selectors, or sync lag.

### 14.1. Route Split Example, Read-Only Reference

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: inventory
  namespace: shop
spec:
  hosts:
    - inventory.shop.svc.cluster.local
  http:
    - name: inventory-items
      match:
        - uri:
            prefix: /api/items
      route:
        - destination:
            host: inventory.shop.svc.cluster.local
            subset: v1
          weight: 90
        - destination:
            host: inventory.shop.svc.cluster.local
            subset: v2
          weight: 10
```

If `GET /api/items` receives 200 from `v1`, that alone is not "misrouted" when v1 has weight 90. However, if the request carries a header dedicated to v2 and a higher-priority v2 match rule was declared first while the live proxy still chooses v1, check route order/effective config and actual headers. Weighted splitting is a **probabilistic/selection policy** and does not guarantee 9 out of 10 requests in a 10-request sample; connection pooling and sticky policies can also skew observations.

### 14.2. The Running Configuration Decides the Request

```bash
# Read-only commands, with a compatible istioctl version and an Envoy-enabled workload.
kubectl -n shop get virtualservice inventory -o yaml
istioctl proxy-status
istioctl proxy-config routes deploy/checkout -n shop -o json
istioctl proxy-config clusters deploy/checkout -n shop
istioctl proxy-config endpoints deploy/checkout -n shop
```

`istioctl` subcommands/options and support for `deploy/...` arguments may vary by release; use the exact Pod name from `kubectl get pods` when needed. With ambient **L4 ztunnel**, HTTP routes are not present in proxy-config like an Envoy sidecar by default; if a waypoint holds L7 configuration, select **the correct waypoint proxy**. If `istioctl proxy-status` reports out-of-sync, inspect logs/revision/connected state and relevant resource names instead of mass restarts.

## 15. Route Selects Right Host but Wrong Subset/Cluster

A `VirtualService` can route to `subset: v2`, and a `DestinationRule` defines subsets based on labels (e.g., `version: v2`). These must align with Pod/EndpointSlice labels and **cluster discovery** at the proxy.

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: inventory
  namespace: shop
spec:
  host: inventory.shop.svc.cluster.local
  subsets:
    - name: v1
      labels:
        version: v1
    - name: v2
      labels:
        version: v2
```

If the source access log records:

```text
route=inventory-items
cluster=outbound|8080|v2|inventory.shop.svc.cluster.local
upstream_host=10.244.8.17:8080
backend log from Pod inventory-v1: request_id=req-9b1, version=v1
```

This is an **anomaly to verify**, though do not immediately blame a proxy bug: Pod labels may be wrong (v1 image but labeled v2), the app log version string may not match the deployment, the endpoint map may be stale, the request may have traversed another gateway/proxy, or the two logs may not actually be from the same request. Check **Pod identity/IP/labels, DestinationRule subset labels, EDS endpoints of the v2 cluster, xDS sync, request ID, and timestamps**.

### 15.1. `UH` When a Subset Has No Endpoints

A cluster `outbound|8080|canary|...` may exist without any endpoint carrying the `canary` subset label. The proxy matches the route to this cluster and returns `UH`/503, while calling the **Service without a subset** or a direct PodIP still works. This is typically a **subset endpoint eligibility/programming** issue, not DNS or physical networking.

## 16. Finding the Misrouting Point via Route Name, Cluster, and Upstream Host

To confirm "wrong route", you need a **corroborated triad for the same request**:

1. **Expected destination:** route/subset/backend per business contract (canary header, version, locality, method/path).
2. **Proxy decision:** `ROUTE_NAME`, `UPSTREAM_CLUSTER`, request match headers, and retry attempts at the actual hop.
3. **Actual endpoint:** `UPSTREAM_HOST` along with backend Pod identity/version, app request ID, or trace.

| Result | Interpretation |
| --- | --- |
| Right route, right cluster, right backend | Properly forwarded per collected evidence; if failing, check backend |
| Route unmatched (NR) | Local route failure, no upstream target yet |
| Route matches v2, cluster is v1 | Suspect effective route/config differs from intent; inspect filters/rewrites and logs |
| Cluster v2, endpoint labeled v1 | Suspect subset labels/stale EDS/wrong label or confused app identity |
| Routed to egress gateway instead of direct external | May be correct per egress policy; inspect gateway logs next |
| Backend returns 200 from v1 when v2 expected | **Possible misroute**, but verify weights/affinity and rule matching |

**An HTTP 200 does not confirm traffic reached the desired backend.** That is why endpoint identity/cluster/route fields are essential in misrouting investigations.

## 17. Istio DestinationRule Without Subsets

A `DestinationRule` can also affect **connection pools, outlier detection, load-balancing policy, TLS settings, and locality**. A request routed to an "unexpected" endpoint can stem from:

- Load balancer selection among multiple valid endpoints.
- **Outlier detection** temporarily ejecting a set of backends.
- Locality-aware weighting/failover policy.
- Session affinity/consistent hashing or HTTP/2 connection reuse.
- Subset labels and deployment versions out of sync.
- Retry policy choosing a different endpoint for an attempt.
- Failover to another locality because local endpoints are unhealthy.

Check `DestinationRule`, upstream cluster health/ejection metrics, EDS status, upstream host per attempt, and client connection reuse. **Do not use a single-request sample to refute a weighted random algorithm**; when quantification is needed, use naturally collected large-sample logs instead of actively flooding production.

## 18. Rewrites, Redirects, Mirrors, and Retried Requests

A VirtualService rule can **rewrite path/authority**, **redirect**, **mirror traffic**, or **retry**. Therefore, the number of times a backend receives a request does not necessarily equal the number of client requests:

```text
Client: GET /api/items, request_id=req-123
Source Envoy: route=inventory-v2, rewrite /api/items → /v2/items
Attempt 1: backend v2 pod A, upstream reset before response
Attempt 2: backend v2 pod B, HTTP 200
Client receives: one HTTP 200
```

The source proxy may have **one downstream access log**, while upstream counters/attempt traces show **two attempts**. Backend A may log request 1 then reset; backend B logs request 2. Without recording retry/attempt count and backend host, it is easy to wrongly conclude "two different requests" or "proxy misrouted".

With **traffic mirroring**, a copy may go to a shadow backend; the shadow service receiving the request does not mean the client receives its response from there. Shadow/mirror logs must be tagged as not part of the primary response path.

### 18.1. Fields to Include in Retry Investigations

Depending on version/telemetry, log **upstream attempt count**, response flags/details, upstream host, retry reason, route timeout budget, and request ID. For example, Envoy formatters may support `%UPSTREAM_REQUEST_ATTEMPT_COUNT%`; do not assume every formatter is configured. If the proxy only logs the final host, use traces/cluster metrics/endpoint logs to see earlier attempts.

## 19. mTLS and Workload Identity: Failures Before Reaching the Application

In an mTLS mesh, proxies can authenticate peer workload identity (e.g., SPIFFE URI depending on implementation). **Upstream TLS handshake** failures, wrong certificates, SAN mismatches, differing trust domains/trust bundles, or PeerAuthentication mode mismatches can make a request fail **before the app receives HTTP**.

**Do not conflate:**

- **L4/TLS negotiation failure:** the proxy may log `UF`/transport failure or TLS/filter chain errors; an HTTP status is not guaranteed.
- **HTTP RBAC deny:** the proxy decrypts/receives and evaluates HTTP and generates 403 (or another code).
- **App authorization deny:** the backend processes the request and returns 403.

### 19.1. Sources to Inspect (Without Dumping Secrets)

```bash
kubectl -n shop get peerauthentication -o wide
kubectl -n shop get authorizationpolicy -o wide
kubectl -n shop get destinationrule -o wide
kubectl -n shop get serviceentry -o wide

# For Envoy sidecar, check if endpoint/cluster/route selects the right peer:
istioctl proxy-config clusters deploy/checkout -n shop
istioctl proxy-status
```

Do not paste `istioctl proxy-config secret` or full config dumps into tickets because they can contain **certificate metadata/identity and sensitive material**. When certificate verification is needed, coordinate with the owner using read-only **redacted certificate identity/expiry/trust info**, never extracting private keys. Do not switch `PeerAuthentication` to PERMISSIVE or disable mTLS just to make 403/503 errors disappear.

## 20. AuthorizationPolicy, ext_authz, and 403 Responses

A mesh can have multiple authorization layers:

| Layer | What may appear on deny | What to verify |
| --- | --- | --- |
| Istio AuthorizationPolicy at destination proxy | Local RBAC 403 before app | Proxy instance, effective RBAC config, source principal |
| AuthorizationPolicy at L7 waypoint | Waypoint rejects, destination app has no log | Waypoint selection/enrollment and policy target |
| RequestAuthentication/JWT validation | HTTP authentication failure per filter/config | JWT issuer/audience/time/key, request header presence |
| CUSTOM/external authorization service | External auth check deny/error/timeout | ext_authz filter/check logs, policy, failure mode |
| Gateway/WAF policy | Gateway local 403/404 or redirect | Gateway virtual host/filter rules |
| Backend app authorization | Backend log + upstream 403 response | App roles/claims/tenant/handler |

### 20.1. Confirming "Where Did the 403 Stop?"

1. Select the right source proxy log by Pod/node/time/request ID.
2. If source shows `RBAC` and **no upstream**, suspect **source local deny**.
3. If source shows an upstream cluster/host and `via_upstream`, follow the **destination proxy or waypoint log**.
4. If the destination proxy logs a `RBAC` local deny and the app has no request, suspect **destination policy**.
5. If the destination proxy logs an upstream `403` response along with a backend app log for the same request ID, it is an **app-generated 403** (subject to telemetry limits).
6. If external authorization is involved, distinguish proxy-local deny from the external check result versus a 403 from backend business logic.

**"No app log" only supports the conclusion when app logging has reliable coverage and the request ID is propagated.** An app that does not log 403s or a dropping log pipeline can create a false conclusion.

### 20.2. Policy Scope Is Not Only the Source Namespace

In Istio, authorization policies can attach to workloads, namespaces, gateways, or waypoint/targetRefs depending on API/mode/version; policy evaluation can use source principal, namespace, service account, IPs, HTTP method/path, JWT claims, and ports. A policy does not necessarily reside in the **source Pod's namespace**. When no policy appears in `shop`, check policies in the destination namespace, root namespace/mesh-wide scope, and gateway/waypoint within your permissions.

**Do not add ALLOW-all or modify workload labels** to "test" in production; that can break tenant segmentation. Only authorized policy owners should make changes with defined scope and rollback.

## 21. Ingress Gateway: Error Codes Can Appear Before the Backend

The ingress gateway is often the first mesh hop seeing HTTP from external clients (after DNS/external LB). Here the proxy can **reject host/path**, **block auth**, **select the wrong route/subset**, encounter **no healthy upstream**, or forward a 4xx/5xx response from the backend.

### 21.1. Mapping the Ingress Request Chain

```mermaid
flowchart LR
    U["User client"] --> L["External LB / WAF"]
    L --> I["Ingress gateway Envoy"]
    I --> D["Destination sidecar / waypoint"]
    D --> A["Application backend"]
```

If an **external LB generates 403/503**, the ingress gateway may never receive the request: do not cite gateway `access log=0` as evidence of backend timeout. If ingress sees the request and logs `NR`, check Gateway/VirtualService/HTTPRoute binding, hostname/SNI/listener, and effective route. If ingress has `upstream_cluster=...` but `UF`, check upstream TCP/TLS/network and destination proxy. If ingress logs `via_upstream`, continue to the next hop instead of blaming ingress.

### 21.2. Gathering Evidence at the Gateway

```bash
# Use the actual namespace/selector of the ingress gateway; this is an example.
kubectl -n istio-system get pods -o wide
kubectl -n istio-system logs <ingress-gateway-pod> \
  -c istio-proxy --since=15m --tail=200

# If using Istio Gateway/VirtualService, read-only:
kubectl -n shop get gateway -o wide
kubectl -n shop get virtualservice -o wide
```

Do not assume every ingress controller is Istio Gateway or that the container is named `istio-proxy`; Kubernetes **Gateway API**, NGINX/Envoy Gateway, managed LBs, and ambient deployments use different resources/proxies. Before reading logs, verify **which pod/port external requests actually enter** and which gateway API implementation owns it.

### 21.3. When Routing Is Wrong While Status Is Still 200

If ingress shows `ROUTE_NAME=payments-v1`, `UPSTREAM_CLUSTER=outbound|8080|v1|...`, and the backend logs `version=v1` for a request header intended for canary v2, this signals a **route match mismatch**. Check the actual headers passing through the external LB (an LB may strip/override them), route precedence/effective config, VirtualService gateways/hosts, subset labels, and the backend response for the exact request ID.

## 22. Egress Gateway, ServiceEntry, and Outbound Requests Leaving the Mesh

Outbound traffic to SaaS, external databases, or Internet APIs can traverse:

- App → source sidecar → **external host directly**.
- App → source sidecar → **egress gateway** → external host.
- App → ztunnel/waypoint → egress path depending on ambient/mesh config.
- App → a separate application-level HTTP proxy, potentially **bypassing the mesh**.

**Do not assume all outbound traffic goes through an egress gateway.** If the egress gateway log lacks the request, the path may not route through the gateway, traffic may bypass it, logging may be disabled, or the request may have been blocked earlier at the source proxy.

### 22.1. `REGISTRY_ONLY`, Missing ServiceEntry, and Blackhole/Passthrough

In Istio, outbound traffic policy/ServiceEntry can govern mesh-recognized destinations. Under certain configurations, a request to an unregistered host can hit blackhole/no-route behavior; under permissive configurations, it can passthrough to external IPs. **Do not use "NR = missing ServiceEntry" as the sole conclusion**: NR can also come from wrong Host/route/filter chain.

```bash
kubectl -n shop get serviceentry -o wide
kubectl -n shop get virtualservice -o wide
kubectl -n shop get destinationrule -o wide

# Effective outbound proxy config from the source Pod (if Envoy sidecar is present):
istioctl proxy-config clusters <source-pod> -n shop
istioctl proxy-config routes <source-pod> -n shop
```

Read configuration only; do not add a wildcard ServiceEntry or switch outbound policy to allow-any just to "test Internet access". Opening egress can violate data exfiltration controls.

### 22.2. A 502/503 from an External Upstream

The source proxy may select the egress gateway as upstream; the gateway then selects the external endpoint. If the source proxy logs `via_upstream 503` and `upstream_host=egress-gateway:port`, **the source proxy does not necessarily know downstream external DNS/connection problems**. You must read the egress gateway log by request ID or trace, then continue to external API logs/captures if authorized.

## 23. Ambient Mesh: L4 Ztunnel Differs from L7 Waypoint

In Istio ambient, workload traffic can pass through **ztunnel** (typically handling L4 security/forwarding, HBONE mTLS) and a **waypoint proxy** when L7 routing/policy/telemetry is needed. Having no per-Pod Envoy sidecar is **by design**, not an injection failure if the Pod is enrolled in ambient.

```mermaid
flowchart LR
    A["Source workload Pod"] --> SZ["Source ztunnel<br/>L4 / identity"]
    SZ --> W{"L7 Waypoint<br/>if traffic is steered"}
    W -->|Via waypoint| DZ["Destination ztunnel"]
    W -->|No waypoint| DZ
    DZ --> B["Destination workload"]
```

This diagram illustrates steering conceptually; **actual hops and order depend on ingress/egress, namespace enrollment, service vs workload path, waypoint attachment, waypoint mode, and Istio version**. Do not force all ambient traffic through a waypoint conceptually.

### 23.1. Instrumentation Characteristics

| Hop | What can be observed | What must not be inferred |
| --- | --- | --- |
| Source ztunnel | L4 connection/identity, HBONE peer/tunnel errors, bytes per implementation | HTTP route/path/403 if no L7 is involved |
| Waypoint | L7 request/route/authz/upstream cluster/status if traffic traverses it | That all namespace traffic is processed by the waypoint |
| Destination ztunnel | L4 identity/connection/return path | Backend business HTTP status |
| Backend app | Request handler/status, trace ID | That source ztunnel had the right route |

An L4 `AuthorizationPolicy` can be enforced at ztunnel; an L7 policy can be enforced at a waypoint where applicable. An L4 connection denial may **not produce an HTTP 403**, instead resulting in a TCP reset/timeout. Do not hunt for Envoy `RESPONSE_CODE_DETAILS` in ztunnel when it is not emitting Envoy HTTP access logs.

### 23.2. Verifying Workload Enrollment and Waypoint Applicability

```bash
# Read labels/annotations/namespace/Pods only; label names depend on release.
kubectl get namespace shop --show-labels
kubectl -n shop get pods -o wide --show-labels
kubectl -n shop get services -o wide --show-labels

# If istioctl has ambient subcommands for your version:
istioctl waypoint list -n shop

# Inspect ztunnel/waypoint Pods using the deployment's actual selectors:
kubectl -n istio-system get pods -o wide
```

Labels such as `istio.io/dataplane-mode=ambient` and `istio.io/use-waypoint` are clues in some Istio revisions; **do not infer enrollment from a single label** when CNI/waypoint config/revisions vary. Check control-plane/ztunnel workload config, waypoint association, and actual flow if authorized. Without an L7 waypoint path, missing L7 access logs can be **expected by design**.

## 24. HBONE and mTLS in Ambient: Failures Can Be L4

HBONE is Istio ambient's tunneling mechanism (e.g., HTTP CONNECT with per-hop mTLS) to carry traffic between ztunnels/waypoints. Traffic can be encrypted even when the application speaks cleartext HTTP inside. Capturing pcaps on a host interface shows only the outer tunnel/connection and **cannot directly read HTTP paths or statuses**.

If a client receives a connection reset instead of HTTP 403, check:

1. Workload enrollment and ztunnel steering/identity.
2. Source/destination ztunnel or waypoint attachment and health.
3. HBONE tunnel establishment and mTLS certificates/trust/peer identity via scoped logs.
4. L4 policy deny/transport reset/route.
5. If an L7 waypoint exists, whether that hop logged a route/RBAC local reply.
6. Backend app TCP listener and logs; the app may never have seen a SYN.

Do not disable ambient enrollment, policies, or mTLS in production to create an "easy-to-debug path". Removing the mesh alters security boundaries and eliminates the telemetry needed for comparison.

## 25. Linkerd and Non-Envoy Meshes: Apply the Principles, Not the Commands

Linkerd uses its own proxy and telemetry (typically linkerd2-proxy) with HTTP/gRPC/TCP classification, outbound destinations, route/service profiles, or policy resources depending on version. **`istioctl proxy-config`, `%RESPONSE_FLAGS%`, `KUBE-SERVICES`, or Envoy admin ports do not exist by default.**

The workflow stays the same:

- Client request ID/authority/path/status/timeout.
- Source Linkerd proxy metrics/logs and outbound destination/backend selection.
- Policy allow/deny/reason provided by the proxy or controller.
- Destination Linkerd proxy inbound classification/connection result.
- Backend app logs/traces.
- Service/endpoints/config revision and transport path.

Some read-only commands in a Linkerd environment (only when the matching-version plugin/CLI is already installed):

```bash
linkerd check --proxy
linkerd -n shop stat deploy
linkerd -n shop routes deploy/inventory
```

CLI flags, `routes` availability, and metric fields **vary by release and feature enablement**, so do not treat an "unknown command" error as proof of a broken mesh route. For Consul service mesh or Envoy Gateway, use their respective resources/admin telemetry. The question "**which logs are the source proxy and destination proxy?**" matters more than any specific tool name.

## 26. TCP, TLS Passthrough, and HTTP/2: Limits of HTTP Access Logs

A connection may not be **decoded to L7** by Envoy:

- Gateway configured for SNI-based TLS passthrough.
- TCP proxy filter (no HTTP connection manager).
- Raw TCP MySQL/Postgres protocols.
- HBONE or mTLS encrypted tunnel at an external capture point.
- QUIC/HTTP/3 paths not traversing an appropriately instrumented L7 HTTP proxy.

On these paths, the proxy may know only **downstream/upstream connections, bytes, resets, source/destination addresses, and SNI** (if visible)—not `:path`, HTTP response codes, or L7 request IDs.

### 26.1. The "No 403 Seen" Scenario

An HTTPS client receives 403 from an app after TLS termination at the backend, while an intermediate TCP proxy only logs bytes and connection close. **Absence of `403` in an L4 proxy log does not mean the request bypassed the proxy**; the proxy simply lacks visibility into HTTP statuses. You need backend/gateway L7 logs or client status, and for TCP/TLS isolation use connection counters/capture metadata.

### 26.2. gRPC Has Two Status Layers

In gRPC over HTTP/2, downstream may receive `:status=200` while the RPC fails with `grpc-status=7` (PERMISSION_DENIED), `14` (UNAVAILABLE), or `4` (DEADLINE_EXCEEDED). Inspect **trailers, gRPC status, deadlines/cancellation, retries, and proxy/app logs**. Do not summarize HTTP 200 as "all gRPC succeeded", and do not equate HTTP `403` with gRPC `PERMISSION_DENIED` across every deployment/translation.

## 27. Trace IDs: Request IDs Must Be Propagated, Never Guessed

To stitch logs across hops, you need a correlation key. Options include:

- `x-request-id` (if generated/preserved by the mesh/proxy and logged).
- W3C `traceparent`/`tracestate` with trace/span IDs from tracing instrumentation.
- B3 headers in deployments still using them.
- Organization-standard app-generated correlation IDs.
- Client timestamp/source tuple/Host/path/connection ID when no request ID exists.

**Not every proxy automatically propagates request IDs end-to-end.** Gateways may mint new IDs, auth proxies may strip headers, external systems may not trust client IDs, and a request retried across multiple upstream attempts can share the same ID. You must know the **propagation/trust policy** at each hop.

### 27.1. One Request Across Three Logs

```text
Client:
  09:14:02.350Z req-4a2 GET /api/items → HTTP 403

Source Envoy outbound:
  09:14:02.351Z req-4a2 route=inventory-default
  upstream=10.244.8.17:8080 code=403 flags=- details=via_upstream

Destination Envoy inbound:
  09:14:02.353Z req-4a2 code=403 flags=RBAC
  details=rbac_access_denied... upstream_host=-

Inventory app:
  no request ID req-4a2 found; other IDs around same time exist
```

**Supported conclusion:** the request reached the destination proxy and was denied there before reaching the app. However, only say "definitely the app did not see the request" when app logging is verified complete. The source line `via_upstream` describes a response **from the upstream proxy**, not necessarily that the upstream *application* generated the 403.

## 28. Finding Logs at the Right Proxy Without Overloading the System

### 28.1. Identify the Sidecar Container and Log in a Narrow Window

```bash
# Pod names are illustrative; read only in authorized namespaces.
kubectl -n shop get pods -o wide
kubectl -n shop get pod checkout-0 -o jsonpath='{.spec.containers[*].name}'
kubectl -n shop logs checkout-0 -c istio-proxy \
  --since=10m --tail=200

kubectl -n shop logs inventory-0 -c istio-proxy \
  --since=10m --tail=200
kubectl -n shop logs inventory-0 -c inventory \
  --since=10m --tail=200
```

If a Pod lacks `istio-proxy`, check **mesh injection/enrollment/ambient** and actual container names first; do not declare "proxy dead". `kubectl logs` only returns logs of the current container by default; use `--previous` only when logs from a prior restart are genuinely needed and authorized. If access logging is not enabled, container logs may contain only startup/errors rather than individual HTTP requests.

### 28.2. Pick a Wide Enough Time Window When Clocks Skew

`--since=10m` is relative to current time and server/client clocks; if an incident happened hours ago, log retention may be insufficient. Record an **absolute UTC window** and, if supported by the tool, filter with `--since-time` (RFC3339) plus an offset; do not fetch the "last 15m" for an incident at 02:00 UTC yesterday and claim the request never hit the proxy.

If a Pod recently restarted, check restart count, rollout time, and centralized log sinks/telemetry before treating an empty log as conclusive.

## 29. Envoy Effective State: Listeners, Routes, Clusters, Endpoints

Each proxy can receive different xDS resources by workload, sidecar scope, namespace, revision, and gateway association. Inspect resources **of the proxy that wrote the access log**, not just manifests.

| Envoy state | Question |
| --- | --- |
| Listener/filter chain | Which port/protocol did the request hit, and which TLS/TCP/HTTP filters apply? |
| Virtual host/route | Which route did `:authority`/path/headers match; are there rewrites/redirects? |
| Cluster | Which upstream service/subset/port/TLS policy was chosen? |
| Endpoints/EDS | Which endpoint IP:ports are healthy/eligible; is outlier ejection active? |
| Transport socket/TLS | Are mTLS and expected SAN/trust settings aligned? |
| Circuit breaker | Were pending requests/connection limits exceeded? |
| Control plane sync | Did the proxy receive the new version; is there NACK/STALE config? |

### 29.1. Read Commands with `istioctl` (When Environment Matches)

```bash
istioctl proxy-status
istioctl proxy-config listeners <source-pod> -n shop
istioctl proxy-config routes <source-pod> -n shop
istioctl proxy-config clusters <source-pod> -n shop
istioctl proxy-config endpoints <source-pod> -n shop
```

These commands read Envoy config via Istio mechanisms in supported versions; `proxy-config route` vs `routes` syntax may vary by release, so check `istioctl --help`/`istioctl proxy-config --help` on the **installed, authorized tool**. Do not use a CLI severely mismatched with the control plane and treat command parsing errors as Envoy being unhealthy.

### 29.2. Handle Config Dumps and Secrets Carefully

Envoy admin `config_dump` and cluster/route dumps can contain upstream hostnames/IPs, tenant metadata, TLS identity/cert references, and sensitive data. Do not expose Envoy admin ports publicly, and do not `curl /config_dump` and paste the entire file into a ticket. If truly necessary, the owner should extract **redacted listener/route/cluster fields** for the relevant proxy and timeframe.

## 30. Envoy Admin Stats and Prometheus: Read the Right Endpoint Without Exposing Admin

In some Istio sidecar setups, the Envoy admin interface may listen on a localhost port such as `15000`, while the proxy agent/Prometheus metrics endpoint may use a port such as `15090`. **Port numbers vary by product/version/mesh**, so do not treat these as fixed constants.

Preferred safe metric sources:

- Organization-authorized Prometheus/telemetry backends.
- Workload-scoped dashboards with `reporter/source/destination/response_code` labels.
- Envoy cluster/HTTP counters exposed by authorized exporters.
- Proxy config/state via read-only `istioctl`, rather than exposing the admin interface.

If viewing `/stats` on local admin is necessary, get owner approval, keep access **localhost-only/time-bounded port-forward**, and never bind `0.0.0.0` or expose a Service/Ingress to admin. `kubectl port-forward` creates a local listener/tunnel and is an operational action, not inherently "zero-impact"; follow security policy and close it immediately after viewing.

### 30.1. Counter Deltas Have Limited Meaning

For example, `upstream_cx_connect_fail` rising by 9 in 2 minutes on cluster inventory-v2 gives evidence of **upstream connection failures** on that counter, but does not prove 9 distinct HTTP requests failed (one request may retry; one connection carries multiple requests). If `downstream_rq_5xx` increases by 9 at the source proxy, those could be local replies or upstream responses; log details are required.

A proxy restart/reconfiguration can reset counters. **Never subtract before/after across two proxy instances** or across a reset and call a negative delta "network recovery". Record Pod UID/proxy uptime, cluster name, and counter epoch.

## 31. Matrix for Confirming the Denial Point by Status and Hop

When a client sees 4xx/5xx, a better question than "What error did the proxy return?" is **"which hop last saw the request, which hop generated the response, and was the next hop actually called?"**

| Client outcome | Source proxy | Middle hop | Destination proxy | App | Provisional conclusion |
| --- | --- | --- | --- | --- | --- |
| 403 | Local RBAC 403, no upstream | No request | No request | No request | Source proxy deny |
| 403 | `via_upstream` 403 | None/forward | Local RBAC 403 | No request | Destination/waypoint deny |
| 403 | `via_upstream` 403 | Forward | `via_upstream` 403 | App logs 403 with same ID | App-generated deny |
| 404 | Gateway `NR`, route null | Gateway creates local reply | No request | No request | Ingress route mismatch |
| 503 | `UH`, cluster has 0 healthy | No downstream needed | No request | No request | Cluster/endpoint eligibility |
| 503 | `UF`, upstream host selected | Connect/TLS attempt fails | May not receive | No request | Transport/upstream setup |
| 504 | `UT` after timeout | Upstream attempt(s) may have been sent | May have request | Slow app / or no log | Timeout budget, needs trace |

**These are reasoning patterns, not automatic laws:** access logs, flags, upstream host, and telemetry can be missing or differ; retries can make the upstream app see a request even though the proxy ultimately generates a local timeout; the destination proxy can return 503 before the app. Always record **observation limits**.

### 31.1. Conclusions in Three Confidence Levels

- **Observed:** "Source Envoy log `req-4a2` shows `403 RBAC` in 2 ms, `UPSTREAM_HOST=-`."
- **Supported hypothesis:** "The request was denied at the source proxy before calling the destination."
- **Stronger verification:** "Destination proxy and app have verified log coverage but do not see this ID, the source proxy RBAC filter log points to the matching policy, and a local reply trace was recorded."

Do not turn a "supported hypothesis" into a "certain root cause" without knowing sampling/log coverage or effective policy.

## 32. Matrix for Confirming Misrouted Requests Even When HTTP 200 Is Returned

**Misrouting** means the actual route/backend violates the desired intent, regardless of error status. To prove it, you need an **expected routing contract** (e.g., canary header goes to v2) and an **evidenced actual backend**.

| Expectation | Observation | Competing explanations |
| --- | --- | --- |
| Header `x-canary: true` → v2 | Source route=default, cluster=v1 | Header stripped/modified, route precedence, stale xDS |
| v2 cluster → Pods labeled version=v2 | `UPSTREAM_HOST` is a Pod with version=v1 | Wrong label/EDS config, stale app log version, retry/mirror |
| Direct external egress | Cluster=egress-gateway | May be intentional policy routing, not necessarily misroute |
| Local-zone traffic | Endpoint in another zone | Failover/outlier ejection/no eligible local endpoints |
| Weighted 90:10 v1/v2 request | 3 requests all hit v1 | Completely plausible probabilistically |
| Client GET path `/api/items` | Backend sees path `/v2/items` | May be expected due to route rewrite |

Without an expected mapping/route contract, calling something "misrouted" just because the upstream host is surprising can be wrong. Once the contract is verified, compare **actual request match inputs → effective route → selected cluster → selected endpoint → backend identity**, without stopping at the route YAML.

### 32.1. Headless Services and Direct PodIP Traffic

With a Kubernetes **headless Service** (`clusterIP: None`), DNS typically returns endpoint/PodIP addresses rather than a ClusterIP VIP. Clients may select a PodIP directly, so **not finding a Service VIP in kube-proxy** is expected. However, **connecting directly to a PodIP does not necessarily bypass the service mesh**: sidecars or the ambient dataplane may still intercept, enforce mTLS/policy, and route using Service/endpoint metadata depending on configuration. When investigating misrouted requests, record DNS answers, actual destination PodIP, source proxy cluster, effective route, endpoint identity, and actual L4/L7 path. Do not conclude there is no proxy just because there is no VIP.

## 33. 12-Step Workflow from Symptom to Fault Boundary

```mermaid
flowchart TD
    A["Client sees deny or wrong backend"] --> B["Record source/Host/path/protocol/ID/time"]
    B --> C{"Which proxy is on the actual path?"}
    C -->|Sidecar / gateway| D["Select source/outbound proxy"]
    C -->|Ambient| E["Select actual ztunnel/waypoint"]
    C -->|Bypass| F["Follow client, CNI, gateway, or app"]
    D --> G["Access log: flags/details/route/cluster/host"]
    E --> G
    G --> H{"Local reply here?"}
    H -->|Yes| I["Filter/route/policy/transport of this proxy"]
    H -->|No or unclear| J["Trace upstream next proxy/backend"]
    J --> K{"Which backend actually received it?"}
    K -->|Unknown| L["Effective xDS / EDS / trace / capture"]
    K -->|Known| M["Compare expected route, app request ID/status"]
    I --> N["Correlate metrics + policy + alternate causes"]
    L --> N
    M --> N
    N --> O["Conclusion with limits + owner + rollback/validation"]
```

1. **Define the exact symptom:** HTTP reject, gRPC status, TLS fail, timeout, or wrong backend.
2. **Frame the client/source:** namespace, Pod/node, network mode, method/path/authority/SNI, UTC timestamp.
3. **Determine the actual mesh path:** sidecar vs ambient, ingress/egress gateway vs direct, any bypasses.
4. **Record request ID/trace context:** whether it propagates across hops, and whether retries/redirects occurred.
5. **Read source proxy access log/metrics:** response code, flags, details, route, cluster, host, and duration.
6. **Separate local reply from upstream:** flags/details, upstream attempts, local filters, 403/503 provenance.
7. **If there is a next hop, follow that exact proxy:** gateway, waypoint, or destination sidecar per upstream metadata.
8. **Check effective config:** xDS listener/route/cluster/EDS, filter chain/policies, and sync status.
9. **Read backend logs:** confirm the request entered the app, plus status/handler/actual version and deadline.
10. **Correlate metrics:** rates/histograms by reporter, cluster, response code, flags, and attempt count.
11. **Test competing hypotheses:** DNS/TCP/TLS, NAT/routing, auth identity, NetworkPolicy, retries, sampling/clock/capture coverage.
12. **Report limits and plan:** last-seen hop, deny/misroute decision, owner, and validation after an approved change.

**Do not fire 1,000 probes in a row just to "get nicer logs".** A single read-only request with a timeout, request ID, and precise log window is usually a better first probe.

## 34. When Packet Capture Is Needed: Check Network Boundaries, Do Not Replace Route Logs

Access logs show which cluster/endpoints the proxy chose, but **do not prove packets crossed the physical network or reached the backend**. On `UF`/`UT`, use bounded packet captures or TCP/socket telemetry on both sides:

```bash
# Example ONLY on an authorized host/netns, known endpoint, 15s or max 60 packets.
sudo timeout -s INT 15s tcpdump -i eth0 -nn -s 160 -c 60 \
  'tcp and host 10.244.8.17 and port 8080'
```

Addresses and interfaces are illustrative; with sidecar loopback redirection, capturing on a Pod/host network interface may see the **DNATed/redirected leg**, not necessarily the original VIP. If traffic uses mTLS/HBONE, external packet captures show only encrypted TLS bytes, without HTTP path/status. Verify **source Pod/namespace, hook, interface, capture drop counters, timestamps, offloading, NAT/proxy termination, and direct return path** before saying packets never arrived.

**Two-sided evidence:** source proxy `UF` + outgoing TCP SYN on source node + no SYN on destination ingress (with verified capture) points toward network/path; source proxy `UF` + destination SYN/ACK followed by TLS alert suggests mTLS/trust mismatch. An "unseen" packet in a pcap is inconclusive if capture filters or clocks are wrong.

## 35. Scenario A — Source Sidecar Denies with RBAC 403

**Symptom:** Pod `checkout` calls inventory, client immediately gets HTTP 403. Source sidecar outbound access log shows:

```text
request_id=req-A12
downstream=checkout:50012
status=403 flags=RBAC
details=rbac_access_denied_matched_policy[...]
route=inventory-outbound
upstream_cluster=-
upstream_host=-
duration_ms=1
```

**Inference:** evidence points to a **local authorization deny at the source sidecar** before upstream; no need to change Kubernetes Service or PodIP routing. Still verify which policy actually applies to the source proxy (custom filters/EnvoyFilter can also block).

**Next checks:** effective RBAC config, source identity, required claims/method/path/host, AuthorizationPolicy/extension scope, and destination log coverage. Enabling allow-all just to test is wrong because it can break isolation.

## 36. Scenario B — Destination Sidecar Blocks 403, Source Only Sees Upstream 403

**Symptom:** Source Envoy access log `req-B03` records `code=403 flags=- details=via_upstream upstream_host=10.244.8.17:8080`. Destination sidecar inbound records `403 RBAC details=rbac_access_denied...`, `UPSTREAM_HOST=-`; the backend application does not log that ID.

**Inference:** the HTTP response was generated by the **destination proxy**; the source proxy merely **forwarded the 403 from the upstream proxy**, not from the application. Source `via_upstream` does not mean the upstream app created the 403.

**Next checks:** destination AuthorizationPolicy/identity/mTLS, effective filter chain, whether request ID propagated, and app log coverage. When the destination access log has the matching ID and matched policy, this gives solid grounds to hand off to the authz owner rather than blaming network packet loss.

## 37. Scenario C — Backend App Actually Returns 403

**Symptom:** Source log `req-C77` shows `403 flags=- details=via_upstream`, corresponding destination sidecar inbound shows the local app endpoint as upstream host with `details=via_upstream`, and backend application access log records `req-C77 GET /api/items → 403: user lacks scope inventory.read`.

**Inference:** the app actually received and denied the business request; the mesh transported the request to the app, which does not substitute for user authorization. This is **not an Istio RBAC deny** simply because the HTTP status is 403.

**Next checks:** token claims/application roles, identity propagation, and any authorization service used by the app. If a gateway alters identity headers, prove the trusted forwarding chain; never log raw bearer tokens or PII into incident reports.

## 38. Scenario D — Ingress 404 `NR` Due to Wrong `:authority`

**Symptom:** External client calls `GET /api/items` using `Host: api.internal.example` while the ingress effective virtual host only accepts `inventory.example.com`. Ingress access log `req-D04`: `404 NR details=route_not_found route=- upstream_host=-`. Destination sidecar and app see no request.

**Inference:** the request likely **reached ingress TCP/HTTP**, but **did not match any route** at the gateway. The fault does not lie in backend app availability.

**Next checks:** actual SNI/Host/`:authority`, Gateway/VirtualService binding, listener/filter chains, domain matching/rewrites, and config sync. Do not alter a DestinationRule subset when the request lacks a route.

## 39. Scenario E — `UH` 503 Because Canary Subset Is Empty

**Symptom:** The inventory Service and Deployment are healthy; direct PodIP returns HTTP 200. VirtualService routes canary traffic to subset `v2`; DestinationRule `v2` matches label `version: v2`, whereas deployed Pods carry `version: canary`. Source Envoy log `req-E51`: `503 UH details=no_healthy_upstream cluster=outbound|8080|v2|inventory...`.

**Inference:** the cluster exists but has **no eligible endpoints** matching the subset, not that the whole Service lacks Pods. The source proxy generated a local 503 before the app.

**Next checks:** effective cluster/EDS, Pod labels/EndpointSlice readiness, DestinationRule subset, policy/locality/outlier detection, and xDS sync. Owners confirm the label/route contract and propose a change with rollback; do not manually patch endpoints without control.

## 40. Scenario F — `UF` 503 Due to Upstream mTLS Handshake

**Symptom:** Source proxy has upstream endpoint `10.244.8.17:8080` and generates `503 UF`. Upstream transport failure reason/capture reveals a TLS handshake alert, destination proxy logs show an identity/trust error, and TCP SYN/SYN-ACK completed.

**Inference:** packets reached the transport peer; **TLS/mTLS failure** is better supported than "broken DNS" or "backend app returned 503". A network policy drop can also cause `UF` when no TLS alert exists; here, the alert strengthens the trust hypothesis.

**Next checks:** TLS origination mode, PeerAuthentication/DestinationRule compatibility, trust domain/CA/SAN/certificate lifecycle, and workload identity; do not print private keys and do not switch mTLS to PERMISSIVE outside change control.

## 41. Scenario G — `UO` 503 Due to Circuit Breaker / Queue Overflow

**Symptom:** During peak traffic, Source Envoy logs many `503 UO` entries with `upstream_cluster=inventory-v2`; Envoy cluster metric `upstream_rq_pending_overflow` rises, and active connections/pending queues hit limits. Backend app CPU is high, though some requests still return 200.

**Inference:** the proxy rejected some requests due to **resource/circuit breaker policy** before full upstream attempts, which does not mean the backend actively returned 503. This may result from load, overly low limits, or retry saturation.

**Next checks:** connection pool limits, concurrency, upstream pending/active counters, backend capacity, retry rate, and client load patterns. Do not raise limits or disable circuit breakers blindly, as that can push overload onto the backend.

## 42. Scenario H — `UT` 504 After Retries: Backend Received the Request

**Symptom:** Client sees 504 after deadline. Source Envoy `req-H90` logs `UT`/upstream timeout and attempt count 3; backend logs record the same request ID across two Pods, each handler taking 3–5 seconds, while the proxy route timeout is 2 seconds per attempt or overall budget depending on config.

**Inference:** the proxy **sent requests upstream**, possibly multiple times; the 504 may be a **proxy local timeout after upstream attempts**, not necessarily the backend returning 504. Retrying a non-idempotent method can cause side effects if misconfigured.

**Next checks:** exact effective route timeout/retry policy, per-attempt timing, backend DB/CPU, client deadline propagation, cancellation behavior, and request idempotency. Do not increase retries indefinitely, as that amplifies overload.

## 43. Scenario I — HTTP 200 but Route Picked the Wrong v1 Backend

**Symptom:** Canary contract requires requests with `x-canary: true` to reach inventory-v2. Client still gets `200`, but the response body shows `build=v1` and old behavior. Source proxy access log for `req-I04`:

```text
authority=inventory.shop.svc.cluster.local
path=/api/items
route=inventory-default
cluster=outbound|8080|v1|inventory.shop.svc.cluster.local
upstream_host=10.244.5.11:8080
status=200 flags=- details=via_upstream
```

**Inference:** the proxy **selected cluster v1**, though "misroute" is only confirmed once you verify the client actually sent the canary header and the effective route config should match v2. A gateway/load balancer might have stripped the header, route ordering may put default ahead of canary, header matching may differ in case/value, or rollout may be unsynced.

**Next checks:** actual request headers at the source proxy (redacted metadata only), route match order and effective xDS, VirtualService host/path/gateway, and app request ID/Pod identity. If a 90:10 split is active by design, a single request hitting v1 **is not by itself wrong**; you must prove an exclusive header-based rule.

## 44. Scenario J — Egress Proxy Reports `via_upstream 502` While Real Error Is at External Gateway

**Symptom:** `checkout` calls an external payment API. Source sidecar logs `502 flags=- details=via_upstream upstream_cluster=egress-gateway`. Egress gateway log `req-J52` shows `UF`, `upstream_host=203.0.113.10:443`, `upstream_transport_failure_reason=...TLS...`. The external API sees no HTTP request.

**Inference:** the source sidecar merely **forwarded the error from the egress gateway**; the gateway is the hop recording the upstream connection/TLS failure. Do not say "checkout generated 502" or "payment backend returned 502" when the HTTP request never reached the external app.

**Next checks:** egress gateway effective TLS origination settings, external hostname/SNI/cert/CA trust, DNS/routes, firewalls, gateway identity, and actual TLS alert. IP `203.0.113.10` is illustrative; do not add allow-all egress or a wildcard `ServiceEntry` to test.

## 45. Scenario K — Ambient Ztunnel Blocks at L4, No 403

**Symptom:** Two ambient-enabled Pods; client sees TCP connect timeout/reset to backend. No Envoy HTTP access log exists on the source Pod (no injected sidecar), and the waypoint sees no request either. Ztunnel telemetry/agent logs at the relevant hop show an L4 deny or rejected identity.

**Inference:** you cannot demand `403 RBAC` at L7 when the **request was blocked before HTTP** at L4. If no L7 waypoint sits on the path, missing HTTP route logs is normal. Error names in ztunnel telemetry depend on Istio version; do not force Envoy `RESPONSE_FLAGS` as the same schema.

**Next checks:** namespace workload enrollment, ztunnel route/HBONE peer identities, L4 policy scope, waypoint association/targetRefs, and direct app socket/ztunnel connection metrics and logs. Do not inject sidecars into all Pods merely to obtain access logs.

## 46. Scenario L — TLS Passthrough: Gateway Unaware of HTTP 403

**Symptom:** Client receives `HTTP 403` when calling HTTPS `api.example.com`. The gateway only forwards TCP/TLS by SNI without terminating TLS; logs show `downstream_cx_total`, upstream destination IP, byte counts, and connection close, with **no HTTP response code**. The backend TLS terminator/app logs the request ID and 403.

**Inference:** the gateway likely **forwarded the TCP stream properly**, but cannot inspect the HTTP payload inside TLS. Missing 403 in gateway logs **does not prove bypass or lost telemetry** under passthrough traffic.

**Next checks:** SNI→cluster routing, TCP connection/certificate on backend, encrypted handshake/byte captures, backend HTTP logs, and client result. If L7 policy diagnostics at the gateway are required, first verify whether the gateway **terminates TLS** by design—do not reconfigure it to decrypt on your own.

## 47. Scenario M — One Request ID Has Multiple Upstream Attempts

**Symptom:** Client sees a single `GET /api/items` return 200; source proxy logs `req-M77` and `upstream_request_attempt_count=3` (if exported). Backend A/B logs show the same ID three times—one 503 attempt, one reset, and one 200; source upstream cluster 5xx counters increase while downstream client 5xx does not.

**Inference:** a single downstream request was **retried**, not three separate client requests. `upstream_rq_5xx` metrics measuring upstream cluster attempts can increment even when the client ultimately receives 200.

**Next checks:** effective retry policy, per-attempt hosts/reasons, idempotency, timeout budget, request ID propagation, LB selection, and backend logs. Avoid concluding "proxy routed to the wrong backend" simply because attempts hit multiple endpoints if allowed by retry policy.

## 48. Scenario N — Proxy Path Rewrite Causes Backend 404, Not `NR`

**Symptom:** Client calls `GET /api/items` and source route matches `inventory-v2`. Envoy rewrites `/api/items` to `/v2/items`; the v2 backend app only registers `/items` and thus returns 404. Source Envoy logs `status=404 flags=- details=via_upstream route=inventory-v2 upstream_host=10.244.8.17`; app logs `GET /v2/items → 404`.

**Inference:** the route **matched** and upstream **was called**; the 404 was **returned by the application due to the rewritten path**—completely different from a local `NR/route_not_found` 404. Failing to inspect route rewrites and backend paths leads to fixing the wrong Kubernetes Service or firewall.

**Next checks:** VirtualService rewrite, actual `:path` before and after at proxy/app, proxy effective config, handler paths, and HTTP redirect/route precedence. Only owners should adjust path contracts with backward-compatibility testing.

## 49. Scenario O — New Control Plane Config While Proxy Remains Unsynced

**Symptom:** VirtualService switched canary routing from v1 to v2, and `kubectl get virtualservice` shows the new state. Checkout Pod on node A still logs route/cluster v1, while node B logs v2. `istioctl proxy-status` or agent logs show the node A checkout proxy still holds **STALE/NACK** route/cluster resources.

**Inference:** "Valid manifest" is insufficient; requests on node A may use **old effective xDS config** due to sync error, version skew, or invalid config. This is not necessarily traffic being misdirected by network gear.

**Next checks:** proxy resource version/nonce/ACK-NACK, config revision labels, proxy image/control-plane versions, xDS connectivity/reconciliation errors, effective route/cluster on both nodes, request IDs, and timestamps. Do not immediately restart the whole mesh or delete proxies; identify the NACK cause, owner, and rollback first.

## 50. Scenario P — Pod Bypasses Mesh Direct to Backend, Blamed on Sidecar

**Symptom:** On a Pod without an injected sidecar (or with an excluded outbound port/IP), the app calls a direct PodIP and gets 403 from the app. The diagnostic team checks `istio-proxy` access logs, finds nothing, and claims the mesh dropped the request. Client TCP/HTTP capture and backend app logs share the matching request ID.

**Inference:** the flow **never traversed the proxy being checked**. With no sidecar/waypoint on the path, **you cannot expect a proxy log** for that request; evidence shows the 403 came from the app.

**Next checks:** Pod annotations, namespace injection/ambient enrollment, excluded inbound/outbound ports, actual destination IP, kube-proxy/CNI, iptables redirects, proxy/container presence, and backend logs. Do not add a sidecar just to log requests before assessing security/traffic impact.

### 50.1. Summary Table of Scenarios A–P

| Case | Key symptom | Boundary with strong evidence |
| --- | --- | --- |
| A | Local RBAC 403 at source | Source sidecar |
| B | Source sees upstream 403, destination RBAC local | Destination proxy |
| C | Backend app logs 403 with same request ID | App authorization |
| D | Ingress `NR`/404 | Gateway route matcher |
| E | `UH`/503 for empty subset | Cluster endpoint eligibility |
| F | `UF`/503 and upstream TLS alert | mTLS/transport between proxies |
| G | `UO`/503 and pending overflow | Proxy circuit-breaker limits |
| H | `UT`/504, retry attempts reached app | Timeout/retry budget |
| I | HTTP 200, source picks v1 against contract | Effective route/header match |
| J | Egress gateway `UF`, source `via_upstream 502` | Egress gateway→external TLS |
| K | Ambient L4 deny, no HTTP 403 | ztunnel/identity policy |
| L | TLS passthrough, gateway lacks HTTP status | Backend L7, gateway is L4/TLS only |
| M | One ID has three upstream attempts | Retry amplification, not 3 clients |
| N | App 404 after path rewrite | Upstream application/route rewrite |
| O | xDS proxy stale after config change | Control-plane/sidecar sync |
| P | Bypassed proxy, app still returns 403 | Direct path/app, not mesh sidecar |

## 51. Comprehensive Lab: From Two Proxy Logs to Exact Denial Point

### 51.1. Topology, Permissions, and Goals

In an **authorized lab**, assume three workloads in namespace `shop`:

```text
checkout-0 (source app + Envoy sidecar)
    |
    | HTTP GET /api/items, :authority=inventory.shop.svc.cluster.local
    v
source Envoy outbound
    |
    +----> inventory-0 (destination Envoy inbound + app)
    |
    +----> inventory-1 (destination Envoy inbound + app)

VirtualService: traffic inventory → subset v1/v2
DestinationRule: subsets v1 and v2
AuthorizationPolicy: restrict inventory access by identity/path
```

You have **read-only** RBAC to inspect Service/Pods/VirtualService/DestinationRule/AuthorizationPolicy and `kubectl logs` for these three Pods, and are allowed **one read-only GET /api/items** with a timeout in the lab. You must not edit manifests, change policies, restart proxies, or enable full payload logging. If Envoy access logging is unconfigured, use the **hypothetical datasets** below rather than turning on production logging yourself.

**Goal:** for each request, determine (a) whether the source proxy issued a local deny, (b) whether a destination proxy hop existed, (c) whether the backend app received it, (d) whether actual route/cluster/host matched the contract, and (e) which metrics support or refute the conclusion.

### 51.2. Step 1 — Set Run ID and Scope Snapshot

```text
run_id=MESH-TRACE-001
window=2026-12-08T09:14:00Z..2026-12-08T09:16:00Z
source_pod=checkout-0, source_namespace=shop, source_node=worker-a
destination_service=inventory.shop.svc.cluster.local:8080/TCP
expected_request=GET /api/items, HTTP Host inventory.shop.svc.cluster.local
expected_identity=spiffe://cluster.local/ns/shop/sa/checkout
retry_budget=as effective route config, record observed attempts
log_policy=access log metadata only; no credentials or raw bodies
max_probe=one approved read-only GET; 3s connect, 12s total timeout
```

These are **hypothetical values**; timestamps, namespaces, identities, paths, and endpoints must be filled from an authorized environment. Never paste `Authorization`/JWT/PII/sensitive headers into tickets. With multi-node timestamps, capture UTC clocks and clock offsets when available.

### 51.3. Step 2 — Read-Only Config and Endpoints

```bash
kubectl config current-context
kubectl -n shop get pods -o wide
kubectl -n shop get svc inventory -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=inventory -o wide

# Custom resources must exist and user must have read permissions.
kubectl -n shop get virtualservice -o wide
kubectl -n shop get destinationrule -o wide
kubectl -n shop get authorizationpolicy -o wide

# Only if checkout-0 has an Envoy sidecar and compatible CLI:
istioctl proxy-status
istioctl proxy-config routes checkout-0 -n shop
istioctl proxy-config clusters checkout-0 -n shop
istioctl proxy-config endpoints checkout-0 -n shop
```

Record the **expected route/subset**, Pod labels, endpoint addresses/ready state, source/dest xDS sync, and timeout/retry configuration. If running ambient instead of sidecars, do not blindly run `istioctl proxy-config routes checkout-0`; identify the actual ztunnel/waypoint and use appropriate telemetry.

### 51.4. Step 3 — One Small Probe and Application Outcome

```bash
# Only when the endpoint is genuinely read-only and the source Pod has curl.
kubectl -n shop exec checkout-0 -c checkout -- curl -sS \
  -o /dev/null --connect-timeout 3 --max-time 12 \
  -H 'x-request-id: lab-req-001' \
  -w 'code=%{http_code} peer=%{remote_ip} total=%{time_total}s\n' \
  'http://inventory.shop.svc.cluster.local:8080/api/items'
```

**Custom request ID headers should only be injected in an authorized lab** to avoid spoofing trace IDs or colliding with production correlation. Some proxies rewrite/sanitize IDs, so verify the value actually traversed each hop rather than assuming it did. For `kubectl exec`, the `checkout` container may have a different name or lack `curl`; do not install tools or launch privileged debug Pods to force a test.

### 51.5. Step 4 — Collect Three Log Sources in the Same Window

```bash
kubectl -n shop logs checkout-0 -c istio-proxy \
  --since=10m --tail=200
kubectl -n shop logs inventory-0 -c istio-proxy \
  --since=10m --tail=200
kubectl -n shop logs inventory-0 -c inventory \
  --since=10m --tail=200
```

If multiple backend Pods exist, follow the selected upstream host to inspect the **right inventory Pod**, not just `inventory-0`. If a gateway/waypoint is present, add that exact proxy to the chain. Read logs after the probe completes and select an absolute incident window when needed; `--since=10m` is illustrative and insufficient for older incidents.

### 51.6. Dataset A — Denied at Destination Proxy

```text
Client:
  09:14:02.340Z lab-req-001 GET /api/items → HTTP 403

Source Envoy outbound:
  09:14:02.342Z lab-req-001 status=403 flags=-
  details=via_upstream route=inventory-default
  cluster=outbound|8080||inventory.shop.svc.cluster.local
  upstream_host=10.244.8.17:8080

Destination Envoy inbound (inventory-0):
  09:14:02.344Z lab-req-001 status=403 flags=RBAC
  details=rbac_access_denied_matched_policy[...]
  upstream_host=- duration_ms=1

Inventory application:
  09:14:02..09:14:03Z no entry lab-req-001
  known healthy requests in same window are logged
```

**Solution:** source `via_upstream` only means HTTP 403 came from the **next hop**, not necessarily the backend app. Destination inbound `RBAC` creates a local deny before the app with no upstream host, strongly pointing to **authorization at the destination Envoy**. Verify the exact identity/method/path/AuthorizationPolicy and effective RBAC; absent app logs serve as supporting evidence once log coverage is verified.

### 51.7. Dataset B — 200 but Request Went to Wrong Subset

Assume the contract: with header `x-canary: true`, routing must pick v2.

```text
Client:
  09:15:00.100Z lab-req-002
  GET /api/items, x-canary:true → HTTP 200

Source Envoy outbound:
  lab-req-002 status=200 details=via_upstream flags=-
  route=inventory-default
  cluster=outbound|8080|v1|inventory.shop.svc.cluster.local
  upstream_host=10.244.5.11:8080

Inventory-v1 backend app:
  lab-req-002 200 build=v1

VirtualService desired config:
  Rule 1: x-canary exact 'true' → v2
  Rule 2: default → v1
```

**Solution:** evidence shows **the request was routed to v1**. To call it "wrong", confirm that **the header actually reached the source proxy** and that effective VirtualService rule order still prioritizes canary. If the header was stripped at an upstream gateway or proxy config is stale, v1 selection stems from **effective inputs/config differing from intent**, not necessarily a broken LB algorithm. Check redacted headers, `proxy-config routes`, proxy sync, route rewrites/matches, Pod labels, and EDS.

### 51.8. Dataset C — 503 with Host Selected but Unconfirmed App Response

```text
Source Envoy:
  lab-req-003 status=503 flags=UF
  details=upstream_reset_before_response_started{...}
  cluster=outbound|8080|v2|inventory.shop.svc.cluster.local
  upstream_host=10.244.9.21:8080

Destination:
  no HTTP access log lab-req-003

Transport telemetry:
  TCP SYN/SYN-ACK completed, then upstream TLS alert
```

**Solution:** Envoy selected an upstream host but **received no valid upstream HTTP response**; a local 503 from connection setup/transport failure is strongly likely. The TLS alert suggests mTLS/certificate/trust mismatch. App log absence alone is insufficient proof; examine proxy TLS listener logs and packet/transport metadata rather than claiming the backend app returned 503.

### 51.9. Learner Completion Table Template

| Request | Proxy generating final code | Did backend app receive it? | Right route/cluster? | Confidence level |
| --- | --- | --- | --- | --- |
| `lab-req-001` | Destination proxy local RBAC 403 | Not seen; missing log is supporting evidence | Route to destination correct | Strong once authz/log coverage is verified |
| `lab-req-002` | Backend app 200 | Yes, v1 app log | Selected v1; may violate contract | Needs actual header and effective route |
| `lab-req-003` | Source proxy local 503 from UF | Unproven app received it | Cluster/host selected, transport failed | Stronger if TLS alert is correlated |

Learners must record **open competing hypotheses** instead of forcing all data into a single root cause.

### 51.10. Correlating Metrics and Concluding

Within the same window:

- `istio_requests_total{response_code="403"}` for `reporter=source` and `destination` may both rise for `req-001`; **do not sum them as two requests**.
- An increase in destination RBAC deny counters (if exported) supports local denial, provided metrics belong to the right proxy/container and did not reset.
- Source downstream 200 may increment for `req-002`, while actual route/cluster must come from access logs/traces.
- `upstream_cx_connect_fail`/TLS failures for the v2 cluster may rise for `req-003`; do not add connection errors to HTTP request counts.

Write the conclusion: "**Evidenced endpoint** is ...; **likely error-generating hop** is ...; **uncertainties** are ...; **next observation** is ...; **owner** is ...". Preserve request IDs, timestamps, source/destination Pod UIDs, response flags/details, and redact sensitive metadata.

### 51.11. Safety, Scope Narrowing, and Re-Measurement

After the owner fixes policy/route/mTLS in a maintenance window with a rollback plan, use a **new run ID** with the same source/Host/path/headers, timeout, mTLS mode, and route contract; re-collect client status, source/dest proxy logs, actual backend app identity, and error rates. Do not temporarily disable global AuthorizationPolicy or open the Envoy admin service publicly just to get logs faster.

## 52. Self-Check Exercises with Answers

### Exercise 1 — Is a 403 Enough to Prove Backend Denial?

Client sees HTTP 403 with no request ID. **Answer:** no. It could be a client-side proxy, source/destination sidecar, ingress/waypoint, external auth, or the app. You need correlation ID/timestamp, response flags/details, upstream host, and downstream logs.

### Exercise 2 — `RBAC` at Source Proxy

Source log `status=403 flags=RBAC upstream_host=-`. **Answer:** suspect proxy-local authz deny before upstream. Inspect effective policy/filter, identity, rule, and destination log coverage; do not edit backend routes to fix a 403.

### Exercise 3 — Source `via_upstream` 403, Destination `RBAC` 403

**Answer:** the destination proxy likely generated a local 403; source merely forwarded the upstream proxy response. This does not mean the inventory app returned 403.

### Exercise 4 — Destination Proxy `via_upstream` 403 and Matching App Log ID

**Answer:** evidence shows the backend app actually received the request and returned 403; check app authorization/claims. Do not blame Istio AuthorizationPolicy solely because the status is 403.

### Exercise 5 — Ingress `NR`/404 and Empty `upstream_host`

**Answer:** suspect no matching route/virtual host at ingress, with no upstream selected yet. Inspect actual `:authority`/path/SNI/listener and effective gateway route. Do not call the backend "Not Found" when the request never reached it.

### Exercise 6 — `UH`/503 with Route Present but No Healthy Endpoints

**Answer:** the route selected a cluster, but there are no eligible healthy upstreams. Check EDS, subset labels, endpoint readiness, outlier ejection, and xDS sync; direct PodIP may still succeed.

### Exercise 7 — `UF`/503 with `upstream_host=10.244.8.17`

**Answer:** the proxy picked a host, but connection setup/upstream connection failed; this does not prove the app returned 503. Check SYN/ACK, TLS/mTLS/transport errors, and listener/NetworkPolicy.

### Exercise 8 — `UO`/503 During Peak Hours

**Answer:** suspect upstream overflow/circuit breaker limits. Inspect pending/active connections, overload/backpressure, retry amplification, and app capacity; never disable circuit breakers arbitrarily.

### Exercise 9 — `UT`/504 and Upstream App Has Request ID

**Answer:** timeout likely came from the proxy deadline before the app responded; the app saw the request. Check route timeouts/retries, DB spans, cancellation/idempotency; do not assume packets were blocked by a firewall.

### Exercise 10 — `503 flags=- details=via_upstream`

**Answer:** evidence shows the proxy forwarded an upstream response, yet upstream could be a **gateway or destination sidecar** generating a local 503. Follow the next hop; do not blame the application without app logs.

### Exercise 11 — One Request Has Two Reporter Metrics

`istio_requests_total` shows one source sample and one destination sample for the same 403. **Answer:** this can be the same RPC reported by two proxies—do not count it as two requests. Filter by reporter per your measurement goal.

### Exercise 12 — Does an Empty Metrics Query Mean No Errors?

**Answer:** no. Telemetry exporters may be missing, labels may differ, sampling/filtering may drop data, the time window may be wrong, or the proxy may not be L7. Verify target/telemetry configuration and access logs.

### Exercise 13 — Does `duration_ms=1` Prove a Local Reply?

**Answer:** no. A nearby upstream can also reply quickly. Use flags/details, upstream attempts, route/cluster, and next-hop logs to confirm.

### Exercise 14 — HTTP 200 Status but Wrong Backend Version

Client expected v2, source logged cluster v1, and v1 app returned 200 for the same ID. **Answer:** proves actual v1 selection; verify the expected route contract, actual match headers, and effective config before concluding a bug.

### Exercise 15 — Weight 90:10, Three Requests All Hit v1

**Answer:** insufficient to prove broken distribution; small samples and affinity/keep-alive can skew results. Use naturally collected large-sample telemetry and note routing policy/connection behavior.

### Exercise 16 — `:authority` Differs from TLS SNI Hostname

**Answer:** these two fields operate at different layers; listener/filter chain/TLS routes may match SNI, whereas HTTP virtual hosts match `:authority` after TLS termination. Check actual fields and proxy protocol mode.

### Exercise 17 — Proxy Route v2 but Cluster v1

**Answer:** anomalous per contract; examine effective route action, per-attempt upstream cluster, EnvoyFilter/rewrites, config sync, and log format. Do not assume one field explains everything across multiple attempts/hops.

### Exercise 18 — DestinationRule Subset v2 Has No Pods Labeled `version=v2`

**Answer:** the subset cluster can have zero eligible endpoints and return `UH`. Verify DestinationRule/Pod labels/EDS/outlier detection; do not edit Service DNS.

### Exercise 19 — App Logs `build=v1`, Proxy Cluster Is v2

**Answer:** Pod labels may say v2 while running a v1 image/build, the app version log may be stale, or the log belongs to a different flow. Map the upstream IP to Pod UID/image/digest, labels, and request ID.

### Exercise 20 — ConfigMap/VirtualService Looks Right, Proxy Still Routes Old Way

**Answer:** desired config does not guarantee effective xDS state is synced. Inspect `istioctl proxy-status`/proxy-config, agent NACK/STALE, revisions, and node-specific state instead of mass mesh restarts.

### Exercise 21 — One Client Request, Three Backend Logs with Same ID

**Answer:** could be retries/mirrors or the client sending repeatedly. Check source downstream request count, upstream attempt counts, retry/mirror policies, timestamps, and idempotency.

### Exercise 22 — Mirror Receives Request While Client Gets Response from v1

**Answer:** mirrors normally do not control the primary downstream response. A shadow backend receiving a request does not prove the client-facing route changed.

### Exercise 23 — TCP Succeeds, `UF` Accompanied by Upstream TLS Alert

**Answer:** suspect mTLS/certificate/peer identity/transport socket mismatch; basic TCP routing succeeded in part. Do not label this a generic "network timeout" and do not disable validation to work around it.

### Exercise 24 — `AuthenticationPolicy` Does Not Exist in Source Namespace

**Answer:** do not rule out policies in destination/gateway/mesh root namespaces or external auth, and Istio's actual CRDs may be `AuthorizationPolicy`/`RequestAuthentication`/`PeerAuthentication`. Check the right resource scope and version.

### Exercise 25 — Ztunnel L4 Deny, No HTTP 403 Seen

**Answer:** connections blocked before HTTP may reset/timeout; L4 ztunnel does not necessarily emit HTTP access logs. Check L4 identity/policy/HBONE and waypoints if actually on the path.

### Exercise 26 — Ambient Pod Lacks a Sidecar

**Answer:** may be intentional ambient design. Check enrollment, ztunnel/waypoint association, traffic path, and telemetry; do not claim injection failed just because `istio-proxy` is absent.

### Exercise 27 — TLS Passthrough Gateway Records No HTTP Status

**Answer:** without terminating TLS/HTTP, the gateway cannot read inner status codes. Check backend L7 logs, SNI-based TCP routes, and encrypted transport; do not alter config to decrypt live payloads on your own.

### Exercise 28 — Linkerd Proxy Lacks Envoy `%RESPONSE_FLAGS%`

**Answer:** do not assume Linkerd uses Envoy formatters. Use Linkerd proxy metrics/policy reasons, inbound/outbound logs, and app traces for your version.

### Exercise 29 — Source Log Lacks Request ID While App Has One

**Answer:** the request ID may be minted at a gateway or the app, not propagated, or sanitized; correlate by timestamp, source/dest tuple, trace/span, or app correlation if authorized—never fabricate IDs.

### Exercise 30 — Client Closes Connection Before Backend Response

**Answer:** downstream close/reset can stem from client deadline/cancellation, proxy timeout, or network path; inspect downstream termination details, app latency/traces, and packet FIN/RST. Do not automatically assume "the backend never received it".

### Exercise 31 — `grpc-status=7` and HTTP/2 `:status=200`

**Answer:** the gRPC call has PERMISSION_DENIED despite HTTP 200; inspect trailers and mesh/app identity/authz instead of reporting every 200 as successful.

### Exercise 32 — Proxy Logs Missing Request Under 1% Sampling

**Answer:** absence may be due to sampling; verify metrics/trace sampling configuration and run an authorized bounded test. Never abruptly turn on full payload logging in production.

### Exercise 33 — `UPSTREAM_HOST` Empty on a 403 Response

**Answer:** could be a local deny before upstream, or missing formatter/metadata; check `RESPONSE_CODE_DETAILS`/`RBAC`/ext_authz and next-hop evidence before concluding.

### Exercise 34 — No Egress Gateway Logs, Source `NR`

**Answer:** the source proxy likely rejected the request before calling egress, or gateway logging is off. Inspect source routes/ServiceEntry, gateway association, and logging coverage rather than rushing to change external DNS.

### Exercise 35 — `bpftool/tcpdump` Shows No HTTP Path on HBONE Path

**Answer:** the L4 tunnel/mTLS encrypts payloads and the capture point has no L7 visibility; use waypoint/app logs/traces when authorized, or L4 connection metadata to isolate.

### Exercise 36 — Upstream Cluster Counter Increased After Recent Proxy Pod Restart

**Answer:** counters reset and instances change. Record proxy UID/uptime/cluster identity before taking deltas; do not treat negative numbers as "vanishing events".

### Exercise 37 — PromQL `rate(...[5m])` for 403 Equals 0.2

**Answer:** approximately **0.2 request events/second over the selected series**, not "0.2 requests". Multiplying by 300 seconds is only an estimate assuming steady rate; watch series/reporters and resets.

### Exercise 38 — `tcpdump` Sees SYN While HTTP Access Log Shows Nothing

**Answer:** TCP packets may not have reached the HTTP filter, TLS may have failed, traffic may use TCP passthrough, you checked the wrong proxy, logging may be disabled, or the capture hook differs. You need transport/TLS/filter-chain evidence; do not assume the app processed it.

### Exercise 39 — Need to Propose an AuthorizationPolicy Fix

**Answer:** only after isolating the exact policy/proxy/identity, obtaining owner approval for narrow scope, security review, rollback plan, and positive/negative traffic validation. Never switch to ALLOW-all just to test.

### Exercise 40 — After Fix, One GET Returns 200: Enough to Prove Fixed?

**Answer:** no. Verify the right route/subset/backend, all previously failing request types, source/node/namespace, mTLS/identity, metrics/error rates, retries, and negative authorization tests; re-measure over a comparable bounded window.

## 53. Frequently Asked Questions When Diagnosing with Proxy Telemetry

### 53.1. Seeing Only HTTP 403: Check AuthorizationPolicy First?

First determine the **origin of the response**. A 403 can come from app/backend, gateway, source/destination RBAC, or external auth. Read source proxy `RESPONSE_FLAGS`/`CODE_DETAILS` and follow upstream proxy and app logs by request ID. Prioritize AuthorizationPolicy/identity at a hop only after local RBAC deny evidence points there.

### 53.2. Why Does `kubectl get virtualservice` Look Right While Requests Hit Another Cluster?

VirtualService is desired config; a proxy may not have synced xDS yet, requests may match different host/headers/paths, another route order may win, rewrites or retries/failover may occur, the proxy may belong to a different namespace/mesh revision, or callers may bypass. Check the **effective route on the right proxy** and actual match inputs for the request rather than trusting manifests alone.

### 53.3. Is `NR` the Same as `UH`?

No. `NR` generally indicates **no matching route**; `UH` indicates **route/cluster exists but has no healthy eligible upstream**. Both can produce 4xx/5xx local replies yet require fixes at different layers.

### 53.4. Does Source `via_upstream` Mean the Backend Application Returned That Code?

No. A source proxy's "upstream" may be an ingress/egress gateway, waypoint, or **destination sidecar**, all capable of generating local replies before the app. Read the **actual next-hop log per `upstream_cluster`/`upstream_host`**.

### 53.5. Does Having an Upstream Host IP Mean the App Received the Request?

No. Envoy can **select an upstream endpoint** and then fail TCP connect, TLS handshake, or encounter a peer reset before HTTP. Verify upstream transport result, destination proxy/access logs, and app request ID.

### 53.6. Does HTTP `200` Mean Routing Was Correct?

No. App v1 can return 200 when the contract requires v2; a gateway can forward to the wrong service and still return 200. You need **`route_name` + `upstream_cluster` + `upstream_host` + backend identity/version + expected contract**.

### 53.7. Why Do Source and Destination Metrics Show Equal Counts of 403?

A single request can be reported by **both proxies** if the 403 comes from the destination app/proxy. Never add `reporter=source` and `reporter=destination` together to get request counts without accounting for double-reporting. On a source local deny, the destination reporter normally sees no request, though missing telemetry/sampling remains possible.

### 53.8. Does a `UF` During mTLS Always Mean a Broken CA?

Not absolutely. `UF` is broader than TLS; it can be TCP connect failure, backend reset, or policy/network error. Only raise confidence in an mTLS/trust hypothesis when TLS alerts/upstream transport failure reasons and identity/cert logs align. Never dump private keys or disable verification.

### 53.9. If Access Logging Is Off, Should We Turn It On Immediately Across All Sidecars?

No. Full logging increases CPU/IO, cardinality, and exposure of headers/paths. Prefer **existing telemetry, targeted logging, request ID/trace sampling, proxy stats, and small probes**. Enabling extra fields requires owner/security approval, TTL, retention, redaction, and rollback.

### 53.10. Can Packet Capture Tell Who Generated an HTTP 403?

Only if the HTTP payload is **readable** at the capture point and permitted by protocol. Under mTLS/HBONE/TLS passthrough, pcaps generally reveal only encrypted bytes and SEQ/ACK—never statuses, routes, or policies. Use L7 proxy/app logs/traces for HTTP semantics, and pcaps to confirm TCP/TLS packet paths and resets.

### 53.11. Why Does the Waypoint Have No Access Logs While Ambient Pods Connect Fine?

Traffic may **not traverse the waypoint** if not attached/steered by config; waypoint logging may be disabled; or it may be an L4-only path. Verify namespace/workload enrollment, waypoint association, actual routes, ztunnel metrics, and app logs. Do not apply sidecar/Envoy assumptions to every ambient workload.

### 53.12. How Does an Ingress HTTP `404` Differ from an App 404?

Ingress local `404 NR/route_not_found` usually selects no upstream. An app `404` has corresponding backend logs, proxy `via_upstream`, and an upstream host. Same status code, **completely different causes**; do not touch Kubernetes Service endpoints when the gateway failed to match Host/path.

### 53.13. If the Gateway Rewrites the Request ID, What Can We Conclude?

You cannot join solely on one ID string. Collect propagated trace/span IDs, gateway mapping logs if any, timestamps/5-tuple/authority/path, and app correlation; account for mTLS/HTTP2 connection reuse and retries. Without a reliable join key, mark entries **uncorrelated** rather than guessing two lines belong together.

### 53.14. Should We Use `istioctl proxy-config secret` to Debug Certs?

TLS secret/certificate data can be sensitive. Only authorized owners should inspect **redacted identity/expiry/trust metadata**, never dumping private key material. Under normal read-only troubleshooting, rely on transport failure reasons/agent logs and approved issuer/subject/expiry summaries.

### 53.15. How Do We Detect Mesh-Bypass Traffic?

Check injection/ambient enrollment, sidecar redirect/exclusions, workload network mode, actual peer/IP, proxy hop presence, CNI captures, and backend logs. **Missing proxy logs** alone do not prove bypass if logging is disabled; verify the real path.

### 53.16. Does an Upstream Counter Spike Coinciding with 503 Prove the Cause?

Not by itself. Aggregate counters can reflect multiple flows, retries, resets between snapshots, or other clusters. Align the same proxy instance/epoch, request time, upstream host/attempt, and application outcome. **Correlation does not automatically establish causation.**

## 54. Investigation and Handoff Report Template

The report's purpose is so another engineer can verify **which proxies were observed, who generated the code, which backend the request actually hit**, and why unapproved changes were avoided.

```text
INCIDENT / UTC WINDOW:
Source cluster/context, namespace, Pod, node, workload identity:
Client request ID/traceparent and propagation confidence:
Method, :authority/Host, path, SNI, IP:port, TLS/mTLS mode:
Observed client outcome: HTTP code / grpc-status / TCP/TLS errno:
Expected contract: route name, subset/version, endpoint target:
Path type: sidecar, ambient ztunnel/waypoint, ingress/egress, bypass:
First observed proxy, inbound/outbound listener/filter chain:
Each hop's proxy identity/namespace, UTC log times, clock offset:
Each hop's status, response_flags and response_code_details:
Each hop's route_name, upstream_cluster, upstream_host:
Upstream request attempts, retries, mirrored traffic, timeout:
Backend Pod IP/UID/version, app request ID/status/handler:
Effective VirtualService/DestinationRule/AuthorizationPolicy:
Service/EndpointSlice and actual endpoint eligibility if relevant:
xDS proxy-status/revision/config sync, route/cluster/EDS IDs:
L4 mTLS/HBONE identity, transport error, TLS alert if relevant:
Prometheus source/destination reporters, filter labels, window:
Envoy cluster/request/connection counters and instance uptime:
Trace spans/sampling, request IDs mapping across hops:
Packet capture points/filter/snaplen/drops, TCP SYN/ACK/reset:
First hop creating local reply OR last hop forwarding request:
Last point where request/response was observed and next uncertainty:
Evidence limitations: missing logs, sampling, wrong clocks, bypass:
Hypotheses supported and plausible alternatives:
Security/redaction/retention and who can access artifacts:
Responsible owner: mesh/authz/gateway/CNI/app/external:
Approved change, scope and rollback plan if any:
Post-change validation including negative security tests:
CLAIM CONFIDENCE: observed / supported / verified per-hop:
```

### 54.1. An Evidence-Backed Conclusion with Explicit Limits

> "Within 09:14:02–09:14:03 UTC, client `checkout-0` sent `GET /api/items` to `inventory.shop.svc.cluster.local:8080` with ID `req-4a2` and received HTTP 403. Source Envoy outbound log shows `status=403`, `flags=-`, `details=via_upstream`, selecting upstream `10.244.8.17:8080`. Destination Envoy inbound on that Pod has the matching ID, `status=403`, `flags=RBAC`, `code_details=rbac_access_denied...`, `upstream_host=-`. App logs on that Pod in the same window lack the ID, while other healthy request IDs were logged. Evidence strongly supports that the **destination proxy generated a local 403 before reaching the app**; the owner must verify effective AuthorizationPolicy/identity at the destination. Insufficient data exists to conclude whether all workloads or the entire mesh are affected. No route/NAT changes are needed before policy is clarified."

This conclusion **avoids calling 403 an application bug** merely because the source proxy logged `via_upstream`, and clearly states the confidence level of app-log absence.

### 54.2. Example Misroute Report with HTTP 200

> "Request `req-9b1` carried the canary header per client records; source proxy picked `route=inventory-default`, `cluster=v1`, `upstream_host=10.244.5.11:8080`, and backend `inventory-v1` returned 200. Desired VirtualService has a canary→v2 rule. This is a **mismatch between expected and observed route**, but does not yet prove an xDS bug: verify headers reaching Envoy, effective route order, gateway stripping, and proxy config revision before modifying policies. Receiving 200 does not confirm the right version."

### 54.3. An Unacceptable Conclusion

> "Client saw 503 so Istio is broken. Delete all AuthorizationPolicies, disable mTLS, and restart sidecars to test."

Wrong because `503` can be `UH`, `UF`, `UO`, `UT`, or an upstream 503; the generating hop is not yet identified. Meanwhile, disabling security and restarting many workloads destroys state, risks outages, and increases exposure.

### 54.4. Handing Off to the Right Owner Instead of Saying "Flaky Mesh"

| Evidence boundary | Appropriate owner | Minimum handoff evidence |
| --- | --- | --- |
| No route/VirtualService mismatch | Mesh routing/platform | Actual Host/path, effective route, xDS revision |
| RBAC deny at source/destination/waypoint | Security/mesh policy | Proxy/identity, matched filter/policy, request ID |
| EDS/subset `UH` | Service discovery/platform/app deployment | Cluster name, healthy endpoints, Pod labels/ready |
| mTLS `UF` | Mesh identity/security | Transport failure reason, peer identity/cert summary |
| Circuit breaker `UO` | Platform capacity/app owner | Cluster limits, pending overflow/traffic rate |
| Timeout `UT` | Mesh+backend app | Attempts, route timeout, backend trace/DB latency |
| Wrong gateway/external cluster | Egress/ingress mesh owner | Gateway route/cluster and actual external endpoint |
| Packet lost after selected upstream | CNI/host network | Two-point capture, route, TCP SEQ/ACK, timestamps |
| Application-generated 403/404/503 | Application team | Backend request ID, handler, auth/data dependency |

Even without write permissions, you can still deliver a high-quality investigation: report the **last observed packet/log checkpoint**, note missing data permissions, and propose specific measurements for the owner.

## 55. Completion Checklist and Takeaways

An investigation using **proxy logs and metrics to locate where requests were denied or misrouted** meets the bar when:

1. **Symptom and protocol are defined:** HTTP/gRPC status, TCP/TLS failure, timeout, route mismatch, or wrong backend within the exact UTC window.
2. **Source and actual path are mapped:** client Pod/namespace/node, sidecar vs ambient, gateways/waypoints, bypass/TLS passthrough, and external LB if present.
3. **Request identity is locked:** request/trace ID, Host/`:authority`, SNI, method/path, proxy/transport connection context, and retry policy.
4. **Status origin is never guessed from code alone:** distinguish `RBAC`/`NR`/`UH`/`UF`/`UO`/`UT` and `via_upstream` on the logging proxy.
5. **Correct source proxy outbound log is read**, recording status, flags, code details, route, cluster, upstream host, duration, ID, and timestamp.
6. **Next hops are followed** to gateway/waypoint/destination sidecar and app, without stopping at source `via_upstream` when upstream is another proxy.
7. **Local replies are proven** via filter/policy evidence and substantiated lack of upstream attempts, without citing absent app logs unless logging is complete.
8. **Actual route/backend is proven** via actual match inputs, effective route, cluster, EDS endpoint IP/Pod identity, and app version/logs for the same ID.
9. **Desired vs programmed state is checked:** VirtualService/DestinationRule/ServiceEntry/AuthorizationPolicy, xDS sync/revision, and listeners/filter chains/routes/clusters/endpoints.
10. **Metrics are interpreted accurately:** source/destination reporters, labels/version, rates vs cumulative counters, retries vs unique downstream requests, and proxy counter epoch.
11. **L4/L7 boundaries are respected:** ambient ztunnel and TCP passthrough do not necessarily have HTTP logs; HBONE/mTLS traffic appears encrypted in packet captures.
12. **Authn/authz sources are checked:** source principal, mTLS identity, JWT, external authorization, gateway policies, and app roles; do not lump every 403 into mesh RBAC.
13. **Competing hypotheses are tested:** DNS/IP/route/CNI/NetworkPolicy, TCP resets, TLS certificates, endpoint health, circuit breakers, backend queues/DB, timeouts, and connection reuse.
14. **Only authorized small probes are used:** a single timeout-bounded read-only GET, existing logs/metrics, budgeted capture metadata; never dump secrets, turn on verbose body logs, or expose admin endpoints.
15. **No guesswork edits are made:** never remove AuthorizationPolicies, disable mTLS, open allow-all egress, restart proxies, flush conntrack, or raise circuit limits without owner/rollback.
16. **Report is reproducible:** last-seen request hop, proxy generating local reply or upstream returning the code, actual route/backend, evidence IDs, missing telemetry, and confidence level.
17. **Post-change verification is approved:** test **both positive and negative authorization cases**, confirm right route/subset, backend identity, HTTP/gRPC outcome, error rates/retries, and zero regression on other traffic.

**Bottom line:** an **HTTP 403/503/504** does not tell you who denied it; an **HTTP 200** does not tell you it reached the right backend; an **absent access log** does not tell you packets were dropped. In a service mesh, only by stitching together **source proxy → gateway/waypoint (if any) → destination proxy → application** using **request identity, response flags/details, route/cluster/upstream host, time-aligned metrics, and logs** can you pinpoint the denial or misrouting boundary. That is the **NETWORK_TROUBLESHOOTING** mindset: layer-by-layer evidence across DNS → IP/routing → TCP/TLS → HTTP/gRPC, testing each hypothesis and changing configuration only after proving the cause.
