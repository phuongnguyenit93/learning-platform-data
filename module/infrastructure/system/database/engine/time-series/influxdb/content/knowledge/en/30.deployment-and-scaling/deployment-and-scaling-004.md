# Reverse Proxy, Load Balancing, and Readiness Checks

> **Chapter:** Deployment and Scaling  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Placing InfluxDB behind a reverse proxy/load balancer, routing read/write requests, implementing liveness/readiness checks using each generation's exact API, and handling timeouts, TLS, draining, and failover. Examples focus on InfluxDB Enterprise v1 and InfluxDB 3 Enterprise, while also clarifying the limitations of OSS 1.x, OSS 2.x, and InfluxDB 3 Core.

## 1. Role of the Reverse Proxy and Load Balancer

Telemetry applications typically need a stable endpoint for writing and querying data, even when multiple nodes exist behind it or nodes must be replaced during maintenance. Reverse proxies and load balancers sit between clients and InfluxDB to provide that entry point.

A **reverse proxy** accepts HTTP/HTTPS from clients and forwards requests to upstreams. It can terminate TLS, normalize hostnames/headers, enforce request size/timeout/rate limits, write access logs, measure latency, and hide backend addresses.

A **load balancer** distributes requests across one or more backends based on algorithms and node state. It can spread load across nodes sharing the same role, stop sending traffic to unready nodes, reintroduce nodes after consecutive passing health checks, and support connection draining during maintenance.

Both functions can reside in a single product such as HAProxy, NGINX Plus, Envoy, a cloud load balancer, or Kubernetes ingress/services. NGINX Open Source also performs reverse proxying and basic load balancing, though its active health checking differs from NGINX Plus.

~~~mermaid
flowchart LR
    A["Telegraf / SDK / Grafana"] --> B["DNS + TLS endpoint"]
    B --> C["Reverse proxy / load balancer"]
    C --> D["Write pool"]
    C --> E["Query pool"]
    D --> F["InfluxDB ingest/data nodes"]
    E --> G["InfluxDB query/data nodes"]
    F --> H["Storage / shared object store"]
    G --> H
    I["Health probes + metrics"] --> C
    I --> F
    I --> G
~~~

A proxy only forwards traffic. It does not create replication, consensus, shard placement, or storage failover. If only one InfluxDB OSS instance sits behind it, a proxy cannot turn that instance into an HA cluster.

## 2. Distinguishing Liveness, Readiness, and Health

| Check | Question Answered | Action on Failure |
| --- | --- | --- |
| Liveness | Is the process alive and able to respond? | May require a restart if the process is hung |
| Readiness | Can the node accept a specific request type right now? | Temporarily remove the node from the traffic pool |
| Health/diagnostic | Which internal component is failing and why? | Alert, investigate, and decide corrective action |

Do not use a single check for all three purposes.

For example, a node that just started and is replaying its WAL may be alive but not yet ready to serve queries. A query node may still respond on its health endpoint while object storage is failing; real queries would fail. A compactor node may not handle client queries/writes; its exclusion from write/query pools does not mean it is unhealthy.

**Health checks must align with the node's role.** In InfluxDB 3 Enterprise, ingesters and queriers serve different jobs; compactors are background nodes and are normally excluded from client pools.

## 3. HA Boundaries Across InfluxDB Generations

Before adding backends, identify the exact product and topology:

| Product | Deployment Model | Role of Reverse Proxy / Load Balancer |
| --- | --- | --- |
| InfluxDB OSS 1.x | Single instance; OSS 1.13 does not support clustering | TLS, stable endpoint, backend protection; does not provide data HA |
| InfluxDB Enterprise 1.x | Cluster of meta nodes and data nodes; has replication factor | Balances client traffic across data nodes on HTTP API port 8086 |
| InfluxDB OSS 2.x | Single OSS instance | Proxy/TLS and stable endpoint; do not balance across independent OSS instances |
| InfluxDB 3 Core | Single Core server | Proxy/TLS and stable endpoint; Core is not a multi-node Enterprise cluster |
| InfluxDB 3 Enterprise | Single-node or multi-node; nodes have ingest/query/compact/process modes | Can separate ingest and query pools, distributing traffic across same-role nodes |
| InfluxDB Clustered | Kubernetes deployment architecture with router/ingester/querier/compactor/GC | Use services/ingress and topology per Clustered product; do not substitute multi-server Enterprise configs |

InfluxDB OSS 1.13 does not support clustering. InfluxDB Enterprise v1 requires an external load balancer to route client traffic to data nodes. InfluxDB 3 Enterprise supports specialized nodes and instructs routing writes to ingesters and queries to queriers. See official references at the end of this lesson.

### 3.1. Proxying in Front of a Single OSS Instance

~~~text
Client -> TLS endpoint -> Reverse proxy -> InfluxDB OSS node
~~~

This pattern is useful when centralized TLS termination, a stable endpoint, request size/timeout controls, access logging, and network policies are needed.

It provides no data failover if the sole backend stops. You can maintain a standby host or restore procedure behind it, but shifting traffic to a standby is only safe when data, WAL, metadata, and write recovery have been architected for that setup.

Never configure multiple independent OSS 1.x or 2.x instances to receive writes simply because they share a backend pool. They maintain separate database states; a client could write a point to node A, query node B, and not see that point.

### 3.2. InfluxDB Enterprise 1.x

An Enterprise v1 cluster consists of meta nodes managing the metastore and data nodes storing shards and serving queries/writes. The load balancer accepts client HTTP traffic and forwards it to data nodes on default port 8086.

Design points:
- Place only data nodes in the HTTP client pool.
- Meta nodes are not HTTP query/write backends for applications.
- A cluster requires at least two data nodes; metadata HA typically uses three meta nodes to maintain quorum.
- Retention policy replication factors determine data redundancy; a load balancer does not replace the replication factor.
- A data node passing HTTP health checks does not guarantee all shards are available if replication or cluster state has issues.

Do not treat having three meta nodes as proof that all writes are protected. Configure an appropriate replication factor and verify shard queryability when one data node is lost.

### 3.3. InfluxDB 3 Enterprise

In multi-node Enterprise deployments, nodes share an object store and are configured with distinct modes:
- `ingest`: accepts writes and parses line protocol.
- `query`: executes queries and returns results.
- `compact`: runs compaction.
- `process`: runs Processing Engine plugins.

A topology can run multiple ingesters and multiple queriers. Route writes to the ingester pool and queries to the querier pool. If a node runs multiple modes such as `ingest,query`, it can participate in both pools.

Dedicated compactors do not handle normal client traffic. Per current clustering guidance, only one node in the cluster runs compaction at a time; monitor this node separately and do not add it to write/query backend pools just to inflate backend count.

~~~mermaid
flowchart TD
    A["Clients"] --> B["Public proxy"]
    B --> C["Write virtual host / path"]
    B --> D["Query virtual host / path"]
    C --> E["Ingester A"]
    C --> F["Ingester B"]
    D --> G["Querier A"]
    D --> H["Querier B"]
    E --> I["Shared object store"]
    F --> I
    G --> I
    H --> I
    J["Compactor"] --> I
~~~

## 4. Endpoint Design and Request Classification

Each InfluxDB generation uses different API paths. The proxy must preserve method, path, query string, and body.

| Generation / API | Common Write Endpoint | Common Query Endpoint |
| --- | --- | --- |
| InfluxDB 1.x | `POST /write`; v2-compatible `POST /api/v2/write` | `GET/POST /query` |
| InfluxDB 2.x | `POST /api/v2/write` | `POST /api/v2/query`; InfluxQL compatibility `/query` |
| InfluxDB 3 Core/Enterprise | `POST /api/v3/write_lp` | `GET/POST /api/v3/query_sql` or `/api/v3/query_influxql` |
| InfluxDB 3 compatibility API | `POST /api/v2/write`; v1 compatibility `POST /write` | Compatibility query path per enabled API |

These paths are server APIs, not arbitrary paths invented by the proxy. If clients use compatibility APIs, preserve those paths and confirm those endpoints are supported in the running version.

### 4.1. Splitting Read and Write Pools

With Enterprise 3, traffic can be split by API path:

- `/api/v3/write_lp`, `/api/v2/write`, `/write` → ingester pool.
- `/api/v3/query_sql`, `/api/v3/query_influxql`, `/api/v2/query`, `/query` → querier pool.

Route only paths supported by your topology. Administrative, health, metrics, backup, or configuration APIs must be routed under separate administrative policies; do not assume every path belongs on queriers.

Using a single virtual host for both reads and writes requires path-based routing. A simpler alternative is using two hostnames:
- `write.influx.example.internal` pointing to the ingester pool.
- `query.influx.example.internal` pointing to the querier pool.

Two hostnames clarify client configurations and network policies, though not strictly required if the proxy handles path-based routing.

### 4.2. Preserving Query Strings

Query parameters often specify the database, bucket, organization, precision, time range, or output format. For example:
- InfluxDB 2.x write: `?org=...&bucket=...&precision=ns`.
- InfluxDB 3 Core compatibility write: `?bucket=...&precision=...`.
- InfluxDB 3 SQL: database/query/format parameters per endpoint.

If a proxy rewrites URIs or strips query strings, the server may accept the request but write to the wrong database or fail with missing-parameter errors. Use upstream proxying without URI replacement to preserve request URIs as needed.

## 5. HTTP Reverse Proxy Principles

An InfluxDB proxy must handle these behaviors properly:

1. **Method:** preserve GET, POST, HEAD, and DELETE/PATCH as required by the API; never convert a POST write into a GET.
2. **Path:** do not strip prefixes or append unintended slashes.
3. **Query string:** preserve all parameters intact.
4. **Body:** forward the entire Line Protocol, Flux, SQL, or InfluxQL request body.
5. **Content-Type:** do not alter the query/write media type.
6. **Content-Encoding:** preserve the gzip header when clients compress Line Protocol.
7. **Authorization:** forward the Authorization header unaltered to InfluxDB.
8. **Host and forwarded headers:** forward an appropriate Host header and record scheme/client IP.
9. **Status codes:** preserve 4xx/5xx error codes so clients can distinguish auth, payload, and backend failures.
10. **Response streaming:** allow large query responses to stream incrementally if the workload requires it.

Never cache write requests, dynamic data queries, responses containing credentials, or admin endpoints. An HTTP cache in front of InfluxDB can serve stale data and skew latency and freshness observations.

## 6. NGINX Example for InfluxDB 3 Enterprise

The following example illustrates two separate pools. Backend addresses and certificates are placeholders; substitute your cluster's actual hostnames/IPs.

~~~nginx
upstream influxdb_ingesters {
    least_conn;
    server 10.20.1.11:8181 max_fails=3 fail_timeout=10s;
    server 10.20.1.12:8181 max_fails=3 fail_timeout=10s;
    keepalive 64;
}

upstream influxdb_queriers {
    least_conn;
    server 10.20.2.11:8181 max_fails=3 fail_timeout=10s;
    server 10.20.2.12:8181 max_fails=3 fail_timeout=10s;
    keepalive 64;
}

server {
    listen 443 ssl;
    server_name influx.example.internal;

    ssl_certificate     /etc/nginx/tls/influx.crt;
    ssl_certificate_key /etc/nginx/tls/influx.key;

    client_max_body_size 64m;

    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";

    proxy_connect_timeout 3s;
    proxy_send_timeout 300s;
    proxy_read_timeout 300s;

    location = /api/v3/write_lp {
        proxy_pass http://influxdb_ingesters;
        proxy_request_buffering off;
    }

    location = /api/v2/write {
        proxy_pass http://influxdb_ingesters;
        proxy_request_buffering off;
    }

    location = /api/v3/query_sql {
        proxy_pass http://influxdb_queriers;
        proxy_buffering off;
    }

    location = /api/v3/query_influxql {
        proxy_pass http://influxdb_queriers;
        proxy_buffering off;
    }

    location / {
        return 404;
    }
}
~~~

Key details to understand:
- `least_conn` distributes requests to the backend with fewer active connections; suitable when query durations vary widely, though it does not guarantee exact balance by CPU or bytes.
- `max_fails` and `fail_timeout` in NGINX Open Source are passive failure-handling mechanisms; they do not replace active readiness probes.
- `proxy_request_buffering off` streams the body directly to the backend. Once part of the body is sent, the proxy cannot safely replay the request to another node if the upstream fails.
- `proxy_buffering off` on query locations allows responses to stream progressively; measure impacts on clients and NGINX workers before enabling broadly.
- `client_max_body_size` must match the maximum batch size of Telegraf/SDKs and API limits; 64 MB is merely an example.
- `proxy_read_timeout` is the timeout between successive reads from upstream, not a cap on total query duration. Tune it to your query SLA and streaming behavior.

In production, route only the compatibility paths your applications actually use; add locations for administrative endpoints under dedicated network ACLs. Never leave a catch-all default route that accidentally sends admin APIs to the query pool.

## 7. Load Balancing: Choosing an Algorithm by Workload

| Algorithm | Distribution Method | Best Suited When | Limitations |
| --- | --- | --- | --- |
| Round robin | Rotates across backends | Homogeneous nodes, roughly uniform request cost | Heavy and light queries do not have equal cost |
| Least connections | Picks backend with fewest open connections | Long-running queries, varying connection durations | Connection count does not accurately reflect CPU or query size |
| Weighted round robin | Weighted backends receive proportionally more/fewer requests | Heterogeneous node specs or capacity | Static weights do not adapt automatically to shifting load |
| Least requests / EWMA | Based on in-flight requests or observed latency | Proxy supports it and workload fluctuates | Requires tuning and measurement; unavailable in all proxies |
| Consistent hash | Based on a key such as tenant or client | Intentional locality/caching or affinity required | Certain keys can create hotspots; node changes cause remapping |

Practical recommendations:
- Start with round robin for uniform nodes and relatively uniform requests.
- Use least connections for query pools when some queries run long.
- Use weighted routing if nodes differ in capacity and actual throughput has been measured.
- Do not use source-IP affinity simply for convenience; many agents behind NAT can pile onto a single node.
- Only enable sticky sessions if a specific application or feature demands it. Standard InfluxDB write/query APIs are token-authenticated and do not require sticky sessions by default.

In Enterprise 3, load balancing must respect roles. A querier does not become an ingester just because a proxy sends writes to it.

## 8. HAProxy Configuration and Active Health Checks

HAProxy can perform active HTTP health checks. Example for InfluxDB 2.x using the readiness endpoint:

~~~haproxy
frontend influxdb_https
    bind :443 ssl crt /etc/haproxy/certs/influx.pem
    mode http
    default_backend influxdb_v2_nodes

backend influxdb_v2_nodes
    mode http
    balance leastconn
    option httpchk
    http-check send meth GET uri /ready ver HTTP/1.1 hdr Host influx.internal
    http-check expect status 200

    default-server inter 2s fall 3 rise 2
    server influx-v2-a 10.30.1.11:8086 check
    server influx-v2-b 10.30.1.12:8086 check
~~~

InfluxDB OSS 2.x `/ready` returns 200 when ready and 503 during startup or shutdown. If your deployed version/config requires authentication for health details, verify actual behavior and supply appropriate probe credentials.

InfluxDB 1.x example using `/ping`, which returns 204 by default:

~~~haproxy
backend influxdb_enterprise_v1_data
    mode http
    balance roundrobin
    option httpchk GET /ping
    http-check expect status 204

    default-server inter 2s fall 3 rise 2
    server data-a 10.40.1.11:8086 check
    server data-b 10.40.1.12:8086 check
~~~

If a cloud load balancer only accepts HTTP 200, InfluxDB 1.x/Enterprise v1 supports `/ping?verbose=true` to return 200. Check your provider's requirements before changing the health path.

InfluxDB 3 Core/Enterprise requires authentication for `/health` by default. Conceptual HAProxy health check configuration:

~~~haproxy
backend influxdb3_ingesters
    mode http
    balance leastconn
    option httpchk
    http-check send meth GET uri /health ver HTTP/1.1 hdr Host influx.internal hdr Authorization "Bearer HEALTH_CHECK_TOKEN"
    http-check expect status 200

    default-server inter 2s fall 3 rise 2
    server ingest-a 10.50.1.11:8181 check
    server ingest-b 10.50.1.12:8181 check
~~~

Exact `http-check send` syntax depends on HAProxy version; validate with `haproxy -c` before reloading. Replace `HEALTH_CHECK_TOKEN` with a credential from a secret store. Protect configuration files from unauthorized users; never share an application admin token. Database-scoped tokens may lack permissions for the Enterprise health endpoint, so verify the endpoint with the supported token type.

Create a similar separate backend for query nodes. Do not add compactors to client backends.

## 9. Health Endpoints by Generation

Endpoint names and status codes differ; do not configure probes out of habit from another version.

| Version | Endpoint | Success Response | Meaning and Notes |
| --- | --- | --- | --- |
| InfluxDB 1.x / Enterprise v1 | `GET /ping` | 204 by default | Confirms server responds; HEAD supported; `?verbose=true` returns 200 |
| InfluxDB 1.x / Enterprise v1 | `GET /health` | 200 healthy, 503 unhealthy per health API | Includes JSON status details; verify exact version behavior |
| InfluxDB OSS 2.x | `GET /ping` | 204 | Uptime/status and version headers; does not replace readiness |
| InfluxDB OSS 2.x | `GET /health` | 200 healthy, 503 unhealthy | JSON with status/checks; 2.10+ includes health-auth-mode |
| InfluxDB OSS 2.x | `GET /ready` | 200 ready, 503 starting/shutting down | Suitable for startup/shutdown readiness |
| InfluxDB 3 Core/Enterprise | `GET /health` | 200 OK; 401/403 on bad auth/permission; 500 when unavailable | Checks service running; auth required by default |
| InfluxDB 3 Core/Enterprise | `GET /ping` | 200 with server info | Use GET; HEAD returns 404; returns version/build, not readiness |

### 9.1. InfluxDB 1.x

`/ping` returns 204 No Content by default. Adding `verbose=true` changes the status to 200 and returns additional details; documentation specifically notes this option for Google Cloud Load Balancing health checks.

Simple liveness probe:

~~~bash
curl -sS -o /dev/null -w "%{http_code}\n" \
  http://127.0.0.1:8086/ping
~~~

Expected result is 204. If a health checker requires 200:

~~~bash
curl -sS -o /dev/null -w "%{http_code}\n" \
  "http://127.0.0.1:8086/ping?verbose=true"
~~~

InfluxDB OSS 1.13 does not support clustering. Enterprise v1 uses a data/meta cluster and external load balancer. Never mix standalone OSS nodes into an Enterprise data node pool.

### 9.2. InfluxDB OSS 2.x

`/ping` checks availability and returns 204. `/ready` checks whether the instance is ready after startup; it returns 503 while starting up or shutting down. `/health` runs health checks and returns 503 if unhealthy.

Readiness probe example:

~~~bash
curl -sS -i http://127.0.0.1:8086/ready
~~~

Inspecting health details example:

~~~bash
curl -sS http://127.0.0.1:8086/health \
  -H "Authorization: Token $INFLUX_HEALTH_TOKEN"
~~~

Starting in OSS 2.10, `health-auth-mode` controls hiding check messages, measure groups, version, and commit for callers without operator permissions. This setting does not change HTTP status codes. Thus, proxies can rely on status codes while operations teams need privileged credentials to inspect error details.

### 9.3. InfluxDB 3 Core and Enterprise

`/health` returns `OK` when the service is running; this endpoint requires authentication by default. `/ping` returns version/build in headers and JSON body, but must use GET; HEAD returns 404.

Example checking Core health:

~~~bash
curl -i https://influxdb-node:8181/health \
  -H "Authorization: Bearer $INFLUX_HEALTH_TOKEN"
~~~

Example checking build/version:

~~~bash
curl -i https://influxdb-node:8181/ping \
  -H "Authorization: Bearer $INFLUX_HEALTH_TOKEN"
~~~

Do not use `/ping` as a readiness check if you need to know whether a node can handle queries/writes. It primarily provides server information. For Enterprise, check each node according to its role and add synthetic queries/writes to verify access to the shared object store.

## 10. What Should Real Readiness Actually Verify?

An HTTP 200 does not necessarily prove a node can serve application workloads. Design readiness across multiple layers:

| Layer | Check | Example |
| --- | --- | --- |
| Process | Process responds | `/ping` or `/health` |
| Startup | Recovery and startup gates completed | `/ready` on OSS 2.x |
| Role | Does node have the right mode for the pool? | Ingester handles writes; querier handles queries |
| Dependency | Storage, metadata, and cluster communication ready | Smoke query reading a small table |
| Application | Client-used tokens, routes, and APIs actually work | Send test write and query it back |
| Capacity | Node is not overloaded to the point of rejecting requests | Queue depth, latency, memory, and concurrency |

Never admit a node to a pool solely because its TCP port is open. TCP connect only proves a socket is accepting connections; it does not verify auth, object storage, query engine, or role.

### 10.1. Synthetic Query Check

For query pools, periodically run a tiny query against a dedicated probe database/table:

~~~sql
SELECT COUNT(*)
FROM readiness_probe
WHERE time >= now() - INTERVAL '5 minutes'
~~~

Even if the table has no data, the query succeeds and returns 0; the goal is to verify the query path and storage access. Do not run large scan queries on every health check, as probes themselves can overload an already stressed system.

### 10.2. Synthetic Write Check

For write pools, send a probe point to a dedicated database using a stable measurement, stable tags, and controlled timestamps. Query it back to verify end-to-end behavior.

Never write a new point every second with random tags into a production database; that inflates cardinality and pollutes data. Use a dedicated probe database with short retention and scheduled cleanup.

### 10.3. Avoiding Health-Check Storms

If hundreds of proxies/agents probe every 1 second, health endpoints can generate unnecessary load. Choose sensible intervals, jitter probe schedules, and avoid running deep probes too frequently.

A common starting configuration:
- Lightweight HTTP probe every 2–5 seconds.
- Mark unhealthy after 2–3 consecutive failures.
- Return node to pool only after 2–3 consecutive successes.
- Run deep synthetic query/write checks less often, e.g., every 30–60 seconds depending on SLA.

These are illustrative values. Measure fault detection time, recovery time, and probe overhead in your real environment.

## 11. TLS, Authentication, and Network Restrictions

Reverse proxies typically terminate TLS at public/internal endpoints. Backend TLS can also be used to protect traffic over internal networks.

Principles:
- Open backend ports only to proxies, health monitors, and required cluster components.
- Use certificates with SANs matching backend hostnames.
- Never disable certificate verification to bypass upstream errors.
- Preserve the Authorization header when proxying requests.
- Never log Authorization headers or tokens in access logs.
- Separate tokens for Telegraf, Grafana, query services, and health monitors.
- Do not expose health endpoints publicly just because they return no time-series data.
- For InfluxDB Enterprise v1, configure HTTPS/mTLS per version capabilities on data/meta nodes.
- For InfluxDB 3 Enterprise, scope tokens and RBAC to endpoints and roles; never reuse an admin token across every application.

Example headers to forward in NGINX:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header Authorization $http_authorization;
~~~

NGINX forwards request headers by default; the explicit Authorization directive makes the requirement clear. Do not inject or synthesize Authorization headers in the proxy config if clients supply their own tokens.

If TLS terminates at the proxy, restrict the network path from proxy to InfluxDB. If your threat model requires end-to-end encryption, enable HTTPS between proxy and backend and verify upstream certificates.

## 12. Timeouts, Body Size, and Streaming

Timeouts must reflect actual workloads:

- **Connect timeout:** time to establish TCP/TLS to backend.
- **Send timeout:** time for proxy to transmit request body to backend.
- **Read timeout:** time proxy waits for the next chunk of data from backend.
- **Client timeout:** time client waits for a response.
- **Query timeout:** execution limit enforced at the server or API if configured.

If the proxy read timeout is shorter than a valid query, clients receive 504 even though InfluxDB is still executing. If timeouts are too long, stalled connections tie up proxy resources. Set timeouts by workload class: interactive dashboards, long analytical reports, and write batches do not necessarily share the same value.

### 12.1. Large Request Bodies

Telegraf can aggregate many points into a single batch. If the proxy's body limit is lower than the batch size, requests are rejected before reaching InfluxDB.

- Measure p95 and maximum batch sizes.
- Set `client_max_body_size` or equivalent above valid maximums.
- Ensure the limit does not allow arbitrarily huge uncontrolled requests.
- Monitor 413 Request Entity Too Large responses.
- Preserve Content-Encoding when clients send gzip.

### 12.2. Large Query Responses

Queries may return many rows or stream over extended periods. Proxy buffering can increase latency before clients see data and consume temporary disk space.

Depending on API/client:
- Enable response streaming where appropriate.
- Consider disabling response buffering on query locations.
- Set read timeouts long enough for valid queries.
- Limit concurrency and output sizes at the query/server layer.
- Prevent one huge historical report from exhausting the dashboard connection pool.

### 12.3. Request Buffering and Retries

Disabling request buffering reduces disk staging and streams bodies immediately to backends. However, once a proxy sends part of a body, it generally cannot safely replay that request to another node if the upstream disconnects.

For write APIs, do not enable non-idempotent retries indiscriminately. Understand that the server may have committed the data while the response was lost; uncontrolled retries can duplicate data or overwrite values.

## 13. Retries and Write Idempotency

Clients, proxies, and load balancers can time out after a backend has already received a request. Not knowing whether a response reached the client does not mean the write failed.

Retry rules:
- Never retry 400, 401, or 403; fix the payload or permissions.
- For 429, honor `Retry-After` if provided and use exponential backoff with jitter.
- For 502/503/504 or connection errors, retry with limits when the operation is safe.
- Read queries are usually safe to retry, but account for duplicated cost and load.
- Retry writes only with proper idempotency design where the client controls point timestamps/identities.
- Never retry indefinitely when the entire pool is unhealthy.

In InfluxDB, point identity is determined by measurement, tag set, and timestamp. Resending the exact same point identity typically updates/merges fields according to engine write semantics. If every retry generates a new timestamp, the request creates new points and double-counts data.

For events, preserve stable event times or sequence identifiers from the source. If using event IDs as tags, evaluate cardinality and schema; store event IDs as fields if queries and deduplication requirements permit. A proxy cannot infer on its own that two requests represent the same event.

## 14. Connection Pooling and Keep-Alive

HTTP keep-alive reduces TCP/TLS handshake overhead and lets clients send multiple batches over reused connections.

Best practices:
- Enable keep-alive between proxy and backend.
- Size connection pools to match concurrency.
- Monitor connection limits and file descriptors.
- Avoid opening a new connection per point.
- Align idle timeouts across proxy, client, and backend.
- When draining a backend, stop assigning new connections and allow in-flight requests to finish within the drain window.

For long queries, least connections helps avoid piling active queries onto one node. For short write batches, round robin is often sufficient if ingesters have equal capacity.

Do not set keep-alive limits excessively high while ignoring file descriptor or memory constraints. Observe active connections, connection errors, and request queues before raising limits.

## 15. Draining Nodes Before Maintenance and Rolling Deployments

Upgrading or replacing a node should not abruptly sever in-flight requests.

Reference drain sequence:

1. Mark the node out of rotation in the load balancer so it receives no new requests.
2. Wait for active connections/requests to finish within the drain timeout.
3. Confirm write queues and client retries do not spike abnormally.
4. Stop or upgrade the node following the version's runbook.
5. Start the node and wait for readiness checks to pass.
6. Run role-appropriate smoke tests.
7. Reintroduce the node to the pool with slow start or initially lower weight.
8. Monitor latency, error rates, and throughput before ramping traffic.

For Enterprise v1, rolling upgrades may require stopping traffic to a data node, restarting, waiting for hinted handoff queues to drain missed data, and only then upgrading the next node. Never drain all data nodes at once.

For Enterprise 3, upgrade one node at a time following storage engine/version guidance. Never change node roles or compactor assignments arbitrarily while the cluster serves live traffic.

## 16. Monitoring Proxies and Backends

Monitor both the proxy layer and InfluxDB. Tracking backend CPU alone will not catch routing, TLS, or proxy timeout failures.

| Metric Group | Indicators to Track | Anomaly Signals |
| --- | --- | --- |
| Proxy traffic | Request rate, bytes in/out, status codes | Sudden spikes in 4xx/5xx |
| Upstream | Connect time, response time, retry count | 502/503/504 or connect timeouts |
| Backend health | Healthy/unhealthy counts, flapping | Backends repeatedly removed/re-added |
| Connections | Active/idle connections, queues | Pool exhaustion or growing backlog |
| InfluxDB writes | Write rate, write errors, batch latency | Increasing Telegraf retries, high write latency |
| InfluxDB queries | Query rate, p95/p99, timeouts, memory | Slow or rejected queries |
| Enterprise roles | Ingest/query node availability | A pool drops below required quorum/capacity |
| Storage dependency | Object-store latency/errors | Process health passes but queries/writes fail |
| Capacity | CPU, RAM, disk, network | Single node becomes a hotspot |

Logs should capture timestamp, request ID/correlation ID, normalized client address, upstream node, request path/method, status code, request duration, upstream connect/header/response times, and bytes sent/received.

Never log full query strings if they may contain sensitive data, and never log Authorization headers or tokens. Redact sensitive parameters and log only the path where appropriate.

## 17. Failure Scenarios and Analysis

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| Clients get 502 | Backend reset connection, proxy cannot connect | Check upstream connect errors, backend logs, and network |
| Clients get 503 | No healthy backends left or readiness failing | Check health check path, status code, and pool membership |
| Clients get 504 | Query exceeded proxy read timeout or backend stalled | Compare client timeout, proxy timeout, and server query duration |
| Writes return 413 | Proxy body limit smaller than batch | Measure batch sizes and adjust limit |
| Writes return 401/403 | Token stripped or lacks permissions | Check Authorization forwarding and permissions |
| Queries see partial data | Load balancer routes across standalone nodes or wrong cluster | Verify shared cluster/object store and topology |
| Nodes flap constantly | Probe too aggressive, timeout too short, or startup incomplete | Tune fall/rise thresholds, use readiness instead of liveness |
| Query pool healthy but queries fail | Object store, catalog, or query engine errors | Run synthetic query and check backend logs |
| Write pool healthy but data missing | Clients hitting wrong endpoint, database, or precision | Check path, query string, precision, and response body |
| Single node overloaded | Unsuitable algorithm, wrong weights, or heavy requests hitting one node | Compare per-node latency, CPU, connections, and request sizes |

If all backends are unhealthy, do not keep retrying infinitely against the same pool. Use circuit breakers or client backoff to relieve pressure while firing clear alerts.

## 18. Step-by-Step Implementation Workflow

**Step 1 — Define Topology**
- Record version, edition, storage engine, and node roles.
- Identify which backends are permitted to accept writes vs. queries.
- Catalog API paths used by Telegraf, SDKs, Grafana, and applications.

**Step 2 — Finalize Readiness Contract**
- Pick the version-appropriate endpoint.
- Define which status codes count as healthy/ready.
- Provision probe credentials if the endpoint requires them.
- Add synthetic query/write checks for critical dependencies.

**Step 3 — Configure Proxy**
- Configure TLS certificates and upstream TLS if required.
- Preserve method/path/query/body/headers.
- Set body size, timeouts, keep-alive, and buffering per workload.
- Create separate write and query pools when the cluster separates roles.

**Step 4 — Test Failover**
- Stop one backend in a test environment.
- Confirm the health checker removes the right node.
- Send writes/queries to the remaining pool.
- Restart the backend and confirm it rejoins only after readiness passes.

**Step 5 — Load and Limit Testing**
- Ramp concurrent writers and queries.
- Watch proxy queues, upstream latency, CPU, memory, and object store.
- Test large requests, long queries, and client retries.
- Set alert thresholds from baselines.

**Step 6 — Operations**
- Store proxy configurations in controlled version control.
- Manage tokens/certificates in a secret manager.
- Rehearse draining, failover, and rollback.
- Review topology when adding nodes or upgrading versions.

## 19. Practical Exercises with Answers

**Exercise 1 — OSS and Load Balancing.** Two independent InfluxDB OSS 2.x instances are placed in a round-robin pool. Why might a query miss recently written data?

**Answer:** The two instances maintain separate storage/state. A write can land on node A while the query hits node B. A reverse proxy does not synchronize data across instances.

**Exercise 2 — InfluxDB 1.x.** A health checker only accepts HTTP 200, but `/ping` returns 204 by default. How do you handle this?

**Answer:** Use `/ping?verbose=true` if the provider mandates HTTP 200, or configure the checker to accept 204. Do not mark a healthy backend down because of an expected status code mismatch.

**Exercise 3 — InfluxDB 2.x.** While a server is starting up, which endpoint indicates when the node can accept traffic?

**Answer:** `/ready`. It returns 503 during startup/shutdown and 200 when ready; `/ping` only checks basic availability.

**Exercise 4 — InfluxDB 3 Enterprise.** You have two ingesters and two queriers. How should pools be organized?

**Answer:** One write pool containing the two ingesters and one query pool containing the two queriers. Do not send writes to querier-only nodes.

**Exercise 5 — Compactor.** Should a compactor be added to the query pool to increase backend count?

**Answer:** No. The compactor performs background compaction, not client query serving. Monitor and scale it according to its own role guidelines.

**Exercise 6 — Retries.** A client times out after POSTing a write. Should it resend the batch with a fresh timestamp?

**Answer:** No. If the server committed the batch before the response was lost, a new timestamp creates distinct points. Keep point identity/timestamps stable and retry with limits.

**Exercise 7 — 504.** A query completes in 90 seconds, but the proxy read timeout is 30 seconds. What does the user see?

**Answer:** The proxy may return 504 before the server finishes. Align timeouts with query SLAs or constrain the query to fit.

**Exercise 8 — Readiness.** InfluxDB 3 `/health` returns 200, yet a synthetic smoke query fails on the object store. Should the node enter the query pool?

**Answer:** Not yet. `/health` confirms the service is running; dependency/query-path checks must pass before considering the node ready for live traffic.

**Exercise 9 — NGINX.** Are `max_fails` and `fail_timeout` in NGINX Open Source equivalent to active health checks?

**Answer:** No. They provide passive failure handling triggered by errors on proxied requests. Active readiness requires an external health checker or a product supporting active checks.

**Exercise 10 — Draining.** Before upgrading an Enterprise v1 data node, what should happen at the load balancer?

**Answer:** Stop routing new requests to the node, wait for in-flight requests to drain, restart/upgrade, verify node health and hinted handoff completion, and only then return it to the pool.

## 20. Production Checklist

| Item | Question | Pass Criteria |
| --- | --- | --- |
| Product | OSS/Enterprise/Core/Clustered and version identified? | No confusion over HA model |
| Topology | Do backends properly share cluster/storage? | No load balancing across standalone instances |
| Role routing | Writes/queries routed to matching roles? | Separate ingester and querier pools where required |
| Compactor | Compactor nodes excluded from client pools? | Monitored separately |
| Health endpoint | Path and status codes match version? | Probe passes only when node is truly suitable |
| Auth | Does health probe have appropriate permissions? | No shared admin tokens used |
| Readiness | Startup/readiness and synthetic checks present? | Does not rely solely on TCP connect |
| Fail thresholds | Appropriate fall/rise and intervals set? | No flapping |
| TLS | Client-to-proxy and upstream TLS configured as required? | Certificates verified |
| HTTP forwarding | Method/path/query/body/headers preserved? | API compatibility intact |
| Body size | Batch size fits proxy limits? | No unexpected 413 errors |
| Timeouts | Proxy/client/query timeouts consistent? | No spurious 504 errors |
| Streaming | Large query responses handled properly? | No excessive buffering |
| Retries | Write retries use idempotency and backoff? | No duplicate data from new timestamps |
| Connections | Keep-alive and pool capacity sized properly? | No socket/file descriptor exhaustion |
| Drain | Maintenance/rolling upgrade procedure exists? | In-flight requests complete cleanly |
| Observability | Proxy metrics and per-node metrics present? | Failing upstream identifiable |
| Security | Logs free of tokens/sensitive queries? | Credentials redacted |
| Failover drill | Backend outage and recovery tested? | Documented proof failover works |
| Runbook | Rollback and owner defined? | Service recovery is repeatable |

## 21. Official Reference Documentation

1. [InfluxDB 1 OSS — High availability](https://docs.influxdata.com/influxdb/v1/high_availability/) — OSS 1.13 does not support clustering.
2. [InfluxDB Enterprise v1 — Install data nodes](https://docs.influxdata.com/enterprise_influxdb/v1/introduction/installation/data_node_installation/) — minimum two data nodes and external load balancer requirement to port 8086.
3. [InfluxDB 1.x — System information](https://docs.influxdata.com/influxdb/v1/api/system-information/) — ping endpoint, default 204, and verbose mode.
4. [InfluxDB OSS 2.x — Health](https://docs.influxdata.com/influxdb/v2/api/health/) — health endpoint and 200/503 statuses.
5. [InfluxDB OSS 2.x — Ready](https://docs.influxdata.com/influxdb/v2/api/ready/) — 200/503 readiness during startup/shutdown.
6. [InfluxDB 3 Core — Server information](https://docs.influxdata.com/influxdb3/core/api/server-information/) — health, ping, authentication, and GET/HEAD behavior.
7. [InfluxDB 3 Enterprise — Multi-node cluster](https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/) — ingest/query/compactor topology and client routing guidance.
8. [InfluxDB 3 Enterprise — Configure specialized cluster nodes](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/) — node modes, scaling ingest/query, and monitoring.
9. [InfluxDB 3 Clustered — Customize cluster scale](https://docs.influxdata.com/influxdb3/clustered/install/customize-cluster/scale/) — router, ingester, querier, compactor, and GC scaling.
10. [InfluxDB 3 Core — All API endpoints](https://docs.influxdata.com/influxdb3/core/api/all-endpoints/) — v1/v2 compatibility and native v3 API paths.

> **Operational principle:** a proxy must preserve InfluxDB's HTTP contract; a load balancer must route requests only to ready nodes with the proper role; health checks must match the version's exact endpoints; and failover must be rehearsed. A stable endpoint is only valuable when the backend topology actually maintains consistent data and verified capacity to serve requests.
