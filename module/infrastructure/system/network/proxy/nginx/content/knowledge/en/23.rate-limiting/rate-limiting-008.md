# Using Dry Run Mode to Evaluate Impact Before Blocking

## 1. Why Run Dry Run Before Enforcing Limits?

Traffic rate limiting helps protect Nginx and backends from bursts, bots, misbehaving clients, or single traffic sources consuming excessive resources. However, thresholds chosen solely by guesswork can block legitimate users—especially when multiple users traverse NAT, CDNs, or corporate proxies.

Nginx provides **dry run** mode for both common limiting mechanisms:

- `limit_req_dry_run`: evaluates request rate per zone of `limit_req`.
- `limit_conn_dry_run`: evaluates concurrent connections per zone of `limit_conn`.

In dry run, Nginx still computes and records over-threshold requests/connections in the shared memory zone without actually delaying or rejecting them. This lets operators observe which requests would be affected if enforcement were turned on.

Dry run is a policy measurement phase. It helps answer:
- How many requests will exceed the rate threshold?
- How many clients will exceed the connection threshold?
- Which routes, tenants, IPs, or user groups are affected?
- Are legitimate peak-hour bursts flagged excessively?
- Is the proposed threshold too low or is the classification key grouping unrelated users?

Dry run does not prove thresholds will fit forever. Future traffic, client retry behavior when blocked, and load distribution across multiple Nginx instances can differ from the observation window. Therefore, measure on representative workloads, analyze false positives, tune policies, and only then transition to controlled enforcement.

This lesson belongs to the **Rate Limiting** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content extends to caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend diagnostics.

**Learning Objectives:**

- Distinguish request rate limits from concurrent connection limits.
- Understand precisely what dry run records and what it does not do.
- Configure `limit_req_dry_run` and `limit_conn_dry_run`.
- Read `$limit_req_status` and `$limit_conn_status` in access logs.
- Establish a baseline and analyze requests/connections that would be affected.
- Detect false positives caused by NAT, proxies, wrong keys, or traffic bursts.
- Transition from dry run to enforcement in stages with rollback capability.
- Recognize observation limitations across multiple Nginx instances and long-lived protocols.

## 2. Two Limit Types to Evaluate Separately

### 2.1. Request Rate Limit with limit_req

`limit_req` limits request processing speed per key. The module uses the leaky bucket algorithm to control average pace and bursts.

Example:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client_rate:10m rate=5r/s;

    server {
        location /api/ {
            limit_req zone=per_client_rate burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
~~~

In this example:
- The key is the binary client address.
- The baseline rate is 5 requests per second per key.
- `burst=20` permits a number of requests above the baseline rate to enter the burst bucket.
- `nodelay` processes requests within burst immediately instead of waiting for the bucket leak pace; requests exceeding burst capacity are still rejected when enforcement is active.

Without `nodelay`, requests exceeding the rate can be delayed. In dry run, requests that would be delayed or rejected still execute immediately without `limit_req`-induced delay.

### 2.2. Concurrent Connection Limit with limit_conn

`limit_conn` limits concurrent connections per key:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_client_conn:10m;

    server {
        location /downloads/ {
            limit_conn per_client_conn 5;
            proxy_pass http://download_backend;
        }
    }
}
~~~

This example allows at most 5 counted connections per client address in the zone. Nginx does not count every open TCP socket: for HTTP, a connection is counted only while a request is being processed and all request headers have been read. For HTTP/2 and HTTP/3, each concurrent request counts as a separate connection for `limit_conn` purposes.

When enforcement is active, over-limit requests are rejected with the configured status. In dry run, Nginx still records the over-threshold event without blocking requests.

### 2.3. Never Substitute One Metric for the Other

| Mechanism | Question Answered | Problem Example |
|---|---|---|
| `limit_req` | How fast is a key sending requests? | Bot calling an API rapidly in a short interval |
| `limit_conn` | How many active requests/connections is a key holding at once? | Client opening many simultaneous downloads or slow requests |

A client can generate high RPS with very short requests without holding many connections. Another client can send few requests yet hold many long streams/downloads open. Therefore, evaluate both policies separately.

## 3. How Does Dry Run Work?

### 3.1. Mechanism of limit_req_dry_run

Configuration:

~~~nginx
limit_req_dry_run on;
~~~

When enabled:
- Nginx still inspects keys and state in the shared memory zone.
- Nginx still calculates requests exceeding rate or burst.
- Threshold breaches are recorded as dry-run events.
- Requests are neither delayed nor rejected by `limit_req`.
- The backend still receives requests normally if other processing layers allow them.

The directive is valid in `http`, `server`, and `location` contexts. Default is `off`. Introduced in Nginx 1.17.1.

### 3.2. Mechanism of limit_conn_dry_run

Configuration:

~~~nginx
limit_conn_dry_run on;
~~~

When enabled:
- Nginx still tracks connection counts per key in the shared memory zone.
- Over-limit connections are still counted as over-threshold.
- Nginx does not reject connections/requests solely due to `limit_conn`.
- The backend and downstream processing layers still receive traffic.

The directive is valid in `http`, `server`, and `location` contexts in the HTTP module, defaults to `off`, and appeared in Nginx 1.17.6.

### 3.3. Dry Run Is Not Disabling the Module

If you remove `limit_req` or `limit_conn` from the config, Nginx stops running the algorithm and no longer records breaches. Dry run keeps the policy and zone active to measure hypothetical outcomes without executing blocking actions.

Because state is still tracked in shared memory:
- The zone still needs capacity sized for the key count.
- Traffic still incurs CPU and tracking overhead.
- Logs and metrics still require storage, retention, and processing pipelines.
- An undersized zone or excessive keys can still cause operational issues.

Hence dry run reduces the risk of false blocks, without eliminating the cost of tracking and storing state.

### 3.4. Dry Run Does Not Simulate Client Behavior After Being Blocked

When enforcement is active, clients may receive 429/503, slow down, retry, or disconnect. In dry run, clients still get normal responses from the application and continue sending traffic.

Thus, dry-run flagged request counts are estimates based on current traffic. After enforcement starts, changed client behavior can alter request distributions and breach counts.

## 4. Nginx Versions and Observation Statuses

### 4.1. Version Milestones

| Feature | Introduced Version |
|---|---:|
| `limit_req_dry_run` | 1.17.1 |
| `limit_conn_dry_run` in HTTP | 1.17.6 |
| `limit_conn_dry_run` in Stream | 1.17.6 |
| `$limit_req_status` | 1.17.6 |
| `$limit_conn_status` in HTTP/Stream | 1.17.6 |

Check the running binary:

~~~bash
nginx -v
nginx -V 2>&1
~~~

Do not check only the OS package version. Confirm the exact binary/process the service actually runs and that required modules are built/loaded.

### 4.2. Values of limit_req_status

The `$limit_req_status` variable reflects rate-limit evaluation:

| Value | Meaning |
|---|---|
| `PASSED` | Request did not exceed threshold |
| `DELAYED` | Request delayed when enforcement is active |
| `REJECTED` | Request rejected when enforcement is active |
| `DELAYED_DRY_RUN` | Request would be delayed if enforcement were active |
| `REJECTED_DRY_RUN` | Request would be rejected if enforcement were active |

In dry run, the two `_DRY_RUN`-suffixed values are key indicators for quantifying policy impact. Responses still proceed normally past `limit_req`; the HTTP status returned to the client can be 200/2xx or another application status.

### 4.3. Values of limit_conn_status

The `$limit_conn_status` variable reflects connection-limit evaluation:

| Value | Meaning |
|---|---|
| `PASSED` | Within limit |
| `REJECTED` | Connection/request rejected when enforcement is active |
| `REJECTED_DRY_RUN` | Would be rejected if enforcement were active |

In dry run, `REJECTED_DRY_RUN` does not mean Nginx closed or rejected the connection. It describes what would occur if dry run were turned off.

### 4.4. Distinguishing Limit Status from HTTP Status

Never infer limiting solely from `$status`:
- A request with `$limit_req_status=REJECTED_DRY_RUN` can still have HTTP status 200.
- A request with HTTP 429 could come from the application, WAF, or another gateway layer.
- A request with HTTP 503 could come from upstream unavailability, maintenance, or another policy.
- `$limit_conn_status=REJECTED_DRY_RUN` indicates the connection threshold was crossed during measurement, not that the response was blocked.

Always log limit status, HTTP status, request path/route, normalized key, and timestamp together.

## 5. Preparing Policy Before Enabling Dry Run

### 5.1. Identify the Protection Target

Before choosing thresholds, identify what needs protection:
- Auth/login APIs against password-guessing bursts.
- CPU- or database-intensive search endpoints.
- Download endpoints holding connections long and consuming bandwidth.
- Backends with bounded connection pools.
- Entire virtual hosts with finite request/connection capacity.
- Preventing one tenant or API key from consuming most resources.

Each target may need a different key, zone, and threshold. Do not apply the same rate to login, search, health check, and download endpoints if load profiles differ.

### 5.2. Choose a Key Representing the Identity to Limit

Common keys:
- `$binary_remote_addr`: per client IP; compact and suitable for network-level limits.
- `$server_name`: per virtual host, suited to cap total server traffic.
- Authenticated tenant/account/API key variable: per business identity, if generated and verified securely.
- Composite of multiple variables: when policy must isolate route/tenant while keeping cardinality bounded.

If Nginx sits behind a CDN/load balancer, restore client IP from trusted proxies before using addresses as keys. Otherwise, all users may share the proxy key. Raw client-sent `X-Forwarded-For` is never a trusted key.

With empty keys, requests are not counted in the zone. If using `map` to construct tenant keys, decide explicitly whether missing/invalid requests should be skipped, grouped together, or rejected by authentication/validation.

### 5.3. Define Scope and Inheritance

`limit_req_zone` and `limit_conn_zone` are declared in the `http` context. Enforcement and dry-run directives can sit in `http`, `server`, or `location` in the HTTP module.

`limit_req` directives are inherited from the outer level if and only if the current level declares no `limit_req` directives. `limit_conn` follows the same inheritance rule. When adding a location with its own limit, check whether `server`/`http` limits remain inherited.

Place dry run in the same scope as the policy under evaluation, or at a parent scope intentionally. Inspect the effective config via `nginx -T` to confirm which directives apply to which locations.

### 5.4. Choose Zone Size and Key Cardinality

Shared memory zones store state per key. A key per IP, user, token, or combination can create huge numbers of distinct states.

Assess:
- Unique keys within a traffic window.
- IPv4/IPv6 ratio.
- Active tenant/API key count.
- Zone size and worker/process count.
- Zone-full behavior per module/version.
- Number of Nginx instances and traffic distribution.

Do not size zones solely by requests per second. A system with many unique clients can require many states even at low RPS.

### 5.5. Record a Baseline Before Measuring

Save at least:
- Nginx version and build options.
- Zone/key/threshold/burst/delay configuration.
- Target routes/hosts.
- Request volume and concurrent connections.
- Status codes and p50/p95/p99 latency if available.
- Backend CPU, queues, connection pools, and error rates.
- Cache state and other limiting layers.
- Time window, peak hours, and traffic types.

A baseline helps separate a new policy's impact from existing system fluctuations.

## 6. Configuring HTTP Dry Run and Access Logs

### 6.1. Evaluating Request Rate and Connection Limits Together

The following example evaluates both policies for an API route:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=api_rate:20m rate=10r/s;

    limit_conn_zone $binary_remote_addr
        zone=api_connections:20m;

    log_format limit_observe
        'time=$time_iso8601 '
        'client=$remote_addr '
        'host=$host '
        'request="$request" '
        'status=$status '
        'req_limit=$limit_req_status '
        'conn_limit=$limit_conn_status '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status';

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            limit_req zone=api_rate burst=30 nodelay;
            limit_req_dry_run on;
            limit_req_status 429;
            limit_req_log_level notice;

            limit_conn api_connections 20;
            limit_conn_dry_run on;
            limit_conn_status 429;
            limit_conn_log_level notice;

            access_log /var/log/nginx/api-limit-observe.log limit_observe;

            proxy_pass http://api_backend;
        }
    }
}
~~~

Explanation:
- `limit_req_zone` creates the shared state area for the request rate policy.
- `limit_conn_zone` creates the state area for counted requests/connections.
- `limit_req` and `limit_conn` declare the thresholds under evaluation.
- Both dry-run directives enable observation mode.
- `limit_req_status 429` and `limit_conn_status 429` configure statuses for when enforcement activates; they do not turn dry-run responses into 429.
- The access log records both HTTP status and each module's evaluation outcome.

This configuration is illustrative. Adjust upstreams, routes, rates, bursts, connection caps, and zone sizes to match workload. Place `log_format` in `http`; `access_log` can go in `server`/`location` matching collection scope.

### 6.2. How to Read Logs in Dry Run

Log example:

~~~text
time=2026-12-06T10:15:01+00:00 client=203.0.113.25 host=api.example.test request="GET /api/search?q=nginx HTTP/1.1" status=200 req_limit=PASSED conn_limit=PASSED request_time=0.042 upstream=10.0.1.21:8080 upstream_status=200
time=2026-12-06T10:15:02+00:00 client=203.0.113.25 host=api.example.test request="GET /api/search?q=nginx HTTP/1.1" status=200 req_limit=REJECTED_DRY_RUN conn_limit=PASSED request_time=0.038 upstream=10.0.1.21:8080 upstream_status=200
time=2026-12-06T10:15:03+00:00 client=203.0.113.25 host=api.example.test request="GET /api/search?q=nginx HTTP/1.1" status=200 req_limit=REJECTED_DRY_RUN conn_limit=PASSED request_time=0.041 upstream=10.0.1.21:8080 upstream_status=200
~~~

The second and third lines show requests that would be rejected if enforcement were on. Yet the current responses were still proxied upstream and returned HTTP 200. Never rely on `status=200` alone to conclude a policy never hit its threshold; read `req_limit`.

A request can have `req_limit=PASSED` yet `conn_limit=REJECTED_DRY_RUN`, or vice versa. That is why both statuses should be logged separately.

### 6.3. Do Not Turn Access Logs into Sensitive Data Stores

`$request` can contain query strings, tokens, or personal data. In production, consider:
- Logging route templates instead of full URLs/queries.
- Never logging `Authorization`, `Cookie`, or payloads.
- Using request IDs to correlate with backend logs.
- Restricting file and log system read permissions.
- Setting retention and rotation.
- Logging only fields required for policy analysis.

If route grouping is needed, use a route variable supplied post-authentication by the app/gateway, or map known routes. Never place dynamic raw URLs in high-cardinality metric labels.

### 6.4. Log Level and Status Variables Serve Different Roles

`limit_req_log_level` and `limit_conn_log_level` govern error-log verbosity for limit events. They do not replace access logs containing `$limit_req_status` and `$limit_conn_status`.

Access logs allow:
- Counting total requests.
- Counting `PASSED` and `DRY_RUN` statuses.
- Grouping by client, host, route, and upstream.
- Comparing limit events with response status and latency.

Error logs help during investigation yet should not be the sole source for computing impact ratios. Too high a log level generates heavy log volume; too low a level drops needed events. Verify your exact version and test in staging.

### 6.5. Lab: Generating a Burst and Reading Dry-Run Status

Run in staging against a safe, fast GET endpoint using one load-generating host so all requests share the client IP. Keep `limit_req_dry_run on` and `limit_req zone=api_rate burst=30 nodelay`.

Generate a moderate parallel request burst:

~~~bash
seq 1 100 | xargs -P 20 -I{} curl -sS -o /dev/null -w '%{http_code} ' https://api.example.test/api/health
~~~

In dry run, HTTP responses are still handled normally by the backend. Then count flagged requests:

~~~bash
grep -c 'req_limit=REJECTED_DRY_RUN' /var/log/nginx/api-limit-observe.log
grep -c 'req_limit=DELAYED_DRY_RUN' /var/log/nginx/api-limit-observe.log
~~~

Do not expect a fixed rejection count: scheduler timing, request arrival jitter, generator speed, and concurrent traffic sharing the key all affect results. Verify the log covers only this test run's window and client key.

In a separate staging pass, switch `limit_req_dry_run off` while keeping zone/key/rate/burst identical, then resend the same workload. Once burst is exceeded, requests can receive the status set by `limit_req_status` instead of reaching the backend. Compare served requests, 429/503s, latency, and retries. Turn dry run back on after the test if enforcement is not yet deployed.

## 7. Dry Run for Stream Connection Limits

### 7.1. When Is Stream Dry Run Needed?

The Stream module limits TCP/UDP connections per key. This scenario differs from HTTP request rates:
- A TCP session can persist for a long time.
- A database/custom-protocol connection can hold a slot for extended durations.
- One source IP can open too many parallel connections.
- Nginx may proxy TCP/UDP without parsing HTTP requests.

The Stream module supports `limit_conn_dry_run` since Nginx 1.17.6. There is no corresponding `limit_req_dry_run` directive in the Stream module.

### 7.2. Stream Dry Run Example

~~~nginx
stream {
    limit_conn_zone $binary_remote_addr zone=tcp_clients:10m;

    log_format stream_limit_observe
        'time=$time_iso8601 '
        'client=$remote_addr '
        'server=$server_addr:$server_port '
        'status=$status '
        'conn_limit=$limit_conn_status '
        'session_time=$session_time '
        'bytes_in=$bytes_received '
        'bytes_out=$bytes_sent '
        'upstream=$upstream_addr';

    server {
        listen 9000;

        limit_conn tcp_clients 10;
        limit_conn_dry_run on;
        limit_conn_log_level notice;

        access_log /var/log/nginx/stream-limit-observe.log stream_limit_observe;

        proxy_pass tcp_backend;
    }
}
~~~

In Stream:
- `limit_conn_zone` is declared in the `stream` context.
- `limit_conn` and `limit_conn_dry_run` go in `stream` or `server`.
- When exceeding the threshold in dry run, connections are still proxied; status is logged as `REJECTED_DRY_RUN`.
- When enforcement is enabled, the Stream module closes over-limit connections rather than returning an HTTP status.
- Session logs capture duration and byte counts; they have no request URI or HTTP status.

If using PROXY protocol/Real IP in Stream, verify trusted sources before using `$binary_remote_addr` as key. Listeners accepting PROXY protocol must allow connections only from trusted proxies.

To test HTTP `limit_conn_dry_run`, use a large file download endpoint in staging and run parallel downloads from the same client IP. Throttle client download speed so requests stay active long enough; `conn_limit=REJECTED_DRY_RUN` logs reveal requests exceeding the hypothetical threshold. For Stream, open multiple TCP sessions to the test listener from the same source IP and hold them open; inspect `conn_limit=REJECTED_DRY_RUN` in the Stream access log. With enforcement on, Stream closes over-limit connections, while HTTP returns the configured status. Never run heavy load tests on production.

### 7.3. Distinguishing HTTP and Stream Connection Counting

HTTP `limit_conn` counts requests actively being processed after request headers finish; HTTP/2 and HTTP/3 count each concurrent request as one connection for module purposes. Stream `limit_conn` applies to TCP/UDP connections/sessions per key.

Do not share one identical connection threshold across both modules if workloads differ. WebSocket starts as an HTTP Upgrade and becomes a long-lived session; how Nginx counts it under HTTP `limit_conn` must be tested on your exact version and traffic. For Stream TCP proxies, connection lifetime and active sessions are measured directly.

## 8. Aggregating Statuses and Calculating Impact Ratios

### 8.1. Counting Dry-Run Statuses

From access logs, aggregate separately:
- Total evaluated requests.
- `PASSED`.
- `DELAYED_DRY_RUN`.
- `REJECTED_DRY_RUN`.
- Total 2xx/4xx/5xx HTTP statuses.
- Route, host, tenant, or client group.
- Upstream response time and latency.

For `limit_conn`:
- `PASSED`.
- `REJECTED_DRY_RUN`.
- Session/request duration.
- Connection counts per key within the window.
- Host/listener and protocol.

Never merge `DELAYED_DRY_RUN` with `REJECTED_DRY_RUN`. They represent two distinct impacts: requests that would be slowed down vs. requests that would be rejected.

### 8.2. Hypothetical Rejection Ratio

A simple metric:

\[
\text{Dry-run reject rate} =
\frac{\text{REJECTED\_DRY\_RUN}}{\text{Total evaluated requests}} \times 100\%
\]

For rate limits, also report the hypothetical delay ratio:

\[
\text{Dry-run delay rate} =
\frac{\text{DELAYED\_DRY\_RUN}}{\text{Total evaluated requests}} \times 100\%
\]

For connection limits:

\[
\text{Dry-run connection reject rate} =
\frac{\text{REJECTED\_DRY\_RUN}}{\text{Total evaluated connections}} \times 100\%
\]

Denominators must match the exact module, route, and measurement window. If a single request is evaluated across multiple zones, do not sum events as unique requests. One request can be flagged by multiple policies.

### 8.3. Analyze by Cohort Rather Than Totals Alone

A low overall reject rate can hide a small cohort suffering heavy impact. For example:
- System-wide, only 0.2% of requests are flagged.
- One tenant has 18% of requests flagged.
- One search route has 12% of requests flagged during peak.
- One office IP range is flagged because many users share NAT.

Break down by:
- Route/endpoint.
- Host/virtual host.
- Tenant/account when the key is authenticated.
- Client IP or subnet.
- IPv4/IPv6.
- Peak vs. off-peak hours.
- Cache HIT/MISS/BYPASS.
- Request method and response size.

Guard against high-cardinality metric labels. Use logs to investigate specific IPs; metrics dashboards should group with bounded cardinality.

### 8.4. Flagged Request Rate Does Not Equal Blocked User Rate

One client may generate thousands of requests; another generates one. Request reject rate is not user reject rate. If fairness per user/account is the goal, also track unique affected identities as a share of total active identities.

Likewise, connection reject rate is not affected-user rate: one user can open many connections and account for most events.

### 8.5. Correlating Against Backend Impact

In dry run, over-threshold requests/connections still proceed. Therefore:
- The backend still bears the load of requests that would have been rejected.
- CPU, queues, database pools, and latency still reflect full traffic.
- Never conclude enforcement is unnecessary just because the backend happens to survive right now.
- Also never conclude a threshold is good merely because dry-run event counts are high; the key/zone or threshold might be wrong.

Place event counts alongside backend saturation, SLOs, and resource-protection needs. Dry run measures policy impact, not sole capacity testing.

## 9. Causes of False Positives

### 9.1. NAT, CGNAT, and Shared Networks

If the key is `$binary_remote_addr`, many users behind the same NAT/CGNAT share one bucket. An office, campus, or mobile carrier can generate substantial legitimate traffic from one public IP.

Signals to inspect:
- Many distinct users/accounts share the same client IP.
- Request rate rises simultaneously during business hours or peak times.
- One subnet is flagged far more than other groups.
- Users report errors despite normal individual account activity.

Remediation:
- Verify the Real IP trust chain before changing thresholds.
- Consider quotas by authenticated API key/account/tenant.
- Optionally pair a broader IP limit with a tighter per-account limit.
- Never switch to raw XFF as key to work around NAT; unverified headers can be spoofed.

### 9.2. Incorrect Client IP Restoration

If Nginx sits behind a CDN/load balancer without accurate Real IP config, every request may use the proxy's address as key. Dry run will then show massive simultaneous threshold breaches.

Before lowering or raising rates:
1. Log `$remote_addr` and `$realip_remote_addr`.
2. Check trusted proxy CIDRs.
3. Verify whether the proxy overwrites or appends the header.
4. Test direct client requests carrying spoofed XFF.
5. Use client IP as key only after confirming restoration works.

Dry run cannot detect a wrong key by itself. It simply simulates the policy on whatever key the configuration supplies.

### 9.3. High-Cardinality or Mis-Scoped Keys

If keys include URLs with query strings, request IDs, or random tokens, each request can create a separate state. Rate limiting then fails to group requests per protected identity and the shared zone can grow rapidly.

If the key is only `$server_name`, all clients in the virtual host share one bucket. That works as an aggregate server policy, not a per-client rate limit.

Verify:
- Does the key represent the intended client/account/tenant?
- Does it include per-request varying values?
- Can empty values cause requests to go uncounted?
- Does unique key count fit zone size?
- Is the key built from authenticated and normalized data?

### 9.4. Legitimate Bursts and Scheduled Traffic

Traffic spikes are not always abuse. They can stem from:
- Clients loading a page and firing parallel API calls.
- Applications retrying after transient network errors.
- Periodic cron jobs starting simultaneously.
- Cache expirations sending many requests upstream together.
- Mobile apps syncing when devices come back online.
- WebSocket reconnect storms after a proxy/backend restart.

Analyze dry-run events by time, route, and client type. Thresholds must reflect supported workloads and backend capacity, not simply eliminate every burst.

### 9.5. Retries Can Amplify Traffic

When clients hit timeouts or 5xx errors, immediate retries can raise RPS further. If enforcement later returns 429/503 yet clients lack backoff, a retry storm can continue.

During evaluation:
- Check client/SDK retry rates.
- Inspect request IDs to distinguish fresh requests from retries.
- Check `Retry-After` if provided by policy/application.
- Recommend exponential backoff and jitter on clients.
- Distinguish legitimate retries from bots/abuse.

Dry run emits no blocking responses, so it does not reveal how clients react to actual 429/503s.

### 9.6. Endpoints with Vastly Different Processing Times

A `10r/s` rate may fit a cached read endpoint yet be far too high for report generation or heavy database writes. Conversely, a health check endpoint may need exclusion from client quotas or its own policy.

Group endpoints by:
- CPU/database cost.
- Processing time and response size.
- Sensitivity to bursts.
- Retryability/idempotency.
- Operational role such as health check/metrics.
- Upstream SLOs and capacity.

Never extrapolate dry-run results from one route to set thresholds for every location.

## 10. Multiple Nginx Instances and Shared Zone Scope

### 10.1. Shared Memory Zones Are Shared Within One Instance

Workers of the same Nginx instance share zones declared with `limit_req_zone` or `limit_conn_zone`. However, one instance's local zone does not automatically synchronize with zones on other Nginx machines.

For example, in a system with 3 Nginx nodes behind a load balancer:
- Each node has its own zone.
- A client distributed across all 3 nodes can be evaluated in each separate zone.
- Effective cluster-wide limits can exceed the per-node configured threshold.
- Dry-run logs must be collected from all nodes to understand total traffic.

Do not simply sum states into one cluster-wide bucket; each node evaluated requests based on its local history.

### 10.2. Sticky Sessions and Uneven Distribution

If the load balancer keeps a client on the same node, the client hits local limits more consistently. If traffic is distributed randomly, one client's requests can split across nodes so each node sees only part of the rate.

Evaluate:
- Load balancing algorithm.
- Session affinity/stickiness behavior.
- Traffic share per node.
- Nodes going offline or joining the cluster.
- Retries/failover shifting requests across nodes.
- Config or zone-size drift between nodes.

Dry run reflects only the running node's config and traffic. Ensure every node runs the same policy version when comparing.

### 10.3. When Cluster-Wide Limits Are Required

If requirements call for a cluster-wide quota by account/API key, Nginx open source local shared memory does not provide cluster-wide synchronized counters out of the box. You may need:
- An API gateway or WAF with distributed rate limiting.
- Application-level quotas backed by a shared state store.
- An edge system with centralized quotas.
- A dedicated policy service.

Never assume `sync` in zone configuration solves cross-host synchronization automatically; Nginx's commercial zone sync option has specific prerequisites/limitations and does not replace designing global quotas.

### 10.4. Comparing Results Across Nodes

Dry-run reports should include:
- Event counts per node.
- Traffic share per node.
- Flagged clients/tenants per node.
- Config revision and deploy timestamps.
- Node restarts/reloads during the measurement window.
- Differences in proxy trust chains or key normalization.

If one node shows unusually high event rates, inspect traffic distribution, config drift, zone state, and upstream routing before altering global thresholds.

## 11. Choosing Observation Duration and Designing Baselines

### 11.1. Do Not Observe Only a Short Window

One quiet hour is insufficient to evaluate a full day's policy. Pick an observation window covering:
- Peak business hours.
- Off-peak hours.
- Batch jobs or sync schedules.
- Weekend/start-of-week traffic if patterns differ.
- Known campaign/release events.
- Short bursts and sustained load.

For services with weekly or seasonal cycles, the window should cover a representative cycle or be supplemented with replay/load tests for unrepresented periods.

### 11.2. Minimum Baseline

Before dry run, record:
- Total requests and RPS per route.
- p50/p95/p99 latency.
- HTTP statuses and upstream error rates.
- Active connections and session duration.
- CPU/memory/network/backend queues.
- Cache hit/miss ratios if routes are cached.
- Unique client/tenant counts.
- Traffic per node and per hour.

After enabling dry run, keep the same dashboards and add the two limit status variables. That reveals whether policy events cluster around high-load actors or touch normal traffic mistakenly.

### 11.3. Ground Thresholds in Capacity and SLOs

Thresholds should derive from:
1. Measured capacity of the backend/route.
2. Latency/error-rate SLOs.
3. Legitimate request/connection counts per identity.
4. Application-generated bursts.
5. Headroom required when a node/dependency fails.
6. Client retry and timeout behavior.

Never set thresholds simply because a number is common in Internet examples. `5r/s` might be too low for a read API yet too high for a heavy-transaction write endpoint.

### 11.4. Running Multiple Candidate Policies Under Control

You can observe rate limits and connection limits simultaneously, provided statuses are logged separately. If multiple zones evaluate a request, it may be flagged in one zone and not in another.

When comparing threshold candidates:
- Hold key and workload constant.
- Change one threshold or burst at a time.
- Record config revision.
- Compare dry-run ratios per route/client.
- Avoid creating excessive zones just to test every threshold simultaneously.

### 11.5. Never Change Thresholds Mid-Run Without Recording Timestamps

When modifying rate, burst, key, or zone, log the timestamp and config version. State inside shared zones can persist across reloads depending on how zones are retained and configured; pre/post results must be split along change timestamps.

If you need a clean comparison, plan a new zone or appropriate warm-up period; never wipe/reset production state solely for cleaner graphs if doing so disrupts active enforcement.

## 12. Procedure to Transition from Dry Run to Enforcement

### Step 1 — Verify Keys and Trust Boundaries

Confirm client IP or account key comes from an authenticated source. Verify Real IP, trusted proxies, NAT, and empty-key behavior.

### Step 2 — Choose Target Routes and Trial Thresholds

Start with one endpoint or route group having clear protection goals. Pick candidate rate, burst, connection cap, and status code.

### Step 3 — Enable Dry Run

Add `limit_req_dry_run on` and/or `limit_conn_dry_run on` in the right scope. Keep `limit_req`/`limit_conn` directives so Nginx evaluates policies.

### Step 4 — Collect Logs and Metrics

Capture `$limit_req_status`, `$limit_conn_status`, HTTP status, client/tenant, route, upstream, latency, and node. Protect logs from sensitive data.

### Step 5 — Analyze False Positives

Look for flagged legitimate client groups, NAT, batch routes, health checks, retry storms, and traffic peaks. Adjust keys or thresholds if policies misfire.

### Step 6 — Estimate Hypothetical Impact

Compute would-be rejected requests/connections, would-be delayed requests, unique affected identities, and distribution across routes/nodes. Compare against SLOs and capacity.

### Step 7 — Canary Enforcement

Turn on enforcement for one route, one node group, or one traffic slice first. Monitor 429/503s, client errors, retries, backend load, and support signals.

### Step 8 — Expand Gradually

If the canary holds steady, roll out by group. Maintain config versioning, dashboards, and clear rollback criteria.

### Step 9 — Roll Back When Criteria Are Breached

If false positives, 429/503s, or latency cross rollback thresholds, switch back to dry run or disable policy enforcement per change management. Verify both status codes and client behavior post-rollback.

### Step 10 — Continue Tuning

Traffic evolves with releases, campaigns, user growth, and architecture changes. Re-evaluate after major shifts; never treat one dry run as permanent validation.

## 13. Enforcing and Rolling Back in Configuration

### 13.1. From Dry Run to Enforcement

Once ready to block, switch:

~~~nginx
limit_req_dry_run off;
limit_conn_dry_run off;
~~~

Keep the evaluated zone, key, thresholds, and policy intact. Rejection status codes can be declared explicitly:

~~~nginx
limit_req_status 429;
limit_conn_status 429;
~~~

In HTTP, requests rejected by `limit_req`/`limit_conn` receive the configured status. With Stream `limit_conn`, over-threshold connections are closed; there is no HTTP response code.

### 13.2. Rolling Back to Dry Run

If enforcement causes false positives or user impact, revert:

~~~nginx
limit_req_dry_run on;
limit_conn_dry_run on;
~~~

After editing configuration:
- Run `nginx -t`.
- Reload per operational procedure.
- Confirm new workers use the intended config.
- Monitor status variables and error logs.
- Confirm clients are no longer blocked by this policy.

Dry run only disables delay/reject actions for the corresponding module. Other policies such as ACLs, WAF, auth, upstream errors, or CDN rate limits can still reject requests.

### 13.3. Use Clear Status Codes and Guide Clients

HTTP rate limiting typically uses `429 Too Many Requests`. `503` is the default of Nginx limit modules if unchanged; `503` can be mistaken for a service-unavailable outage. Pick statuses aligned with API contracts and monitoring.

Applications/gateways can send `Retry-After` when the wait interval is known. Nginx does not automatically infer a suitable retry timestamp for every leaky bucket policy. If that header is needed, design and test how it is generated; never hardcode a value pretending every client will be served at that exact time.

### 13.4. Rollback Does Not Mean Deleting the Zone

Keeping zones and policies in dry run allows continued measurement. Deleting or renaming zones can discard tracked state history and alter post-reload behavior. Change zones only when key/schema/capacity changes justify it and impacts are planned.

## 14. Limitations of Dry Run

### 14.1. Cannot Measure Blocked Client Reactions

Clients in dry run never receive 429/503 from limit modules, so backoff, retries, or UX under enforcement are unobserved. A canary is needed to verify real behavior.

### 14.2. Does Not Protect the Backend During Measurement

Over-threshold traffic still hits the backend. If the system is overloaded or facing severe abuse, do not extend dry run just to gather samples; deploy approved temporary mitigations such as edge/WAF, ACLs, circuit breakers, or suitable upstream limits.

### 14.3. Not a Global Counter Across Multiple Nodes

Shared memory zones do not auto-share state across open source Nginx instances. Results must be analyzed per node and load balancing topology. Cluster-wide quotas require distributed state or application/gateway solutions.

### 14.4. Cannot Detect Wrong Keys by Itself

If all clients collapse into one proxy key or keys have excessive cardinality, dry run simply computes against that flawed key. Verify identity before interpreting metrics.

### 14.5. Does Not Simulate All Module Ordering and Interactions

A request traverses multiple layers: access, auth, limit, cache, proxy, upstream. Dry-run status describes only the corresponding limit module. Never use it in place of end-to-end logs or integration tests.

### 14.6. Does Not Replace Load and Capacity Testing

Dry run observes live traffic against current policies. Controlled load testing creates repeatable bursts/peaks and identifies capacity limits. Combine both when selecting thresholds grounded in real traffic and system capacity.

## 15. Practice Exercises with Suggested Answers

### Exercise 1 — Request Returns 200 Yet Is Flagged

Access log records `status=200 req_limit=REJECTED_DRY_RUN`.

**Question:** Was the request blocked?

**Hint:** No. The dry-run status indicates the request would have been rejected if enforcement were on. The response was still processed, and HTTP 200 does not contradict the limit event.

### Exercise 2 — Separating Delay and Reject

A location has 1,000 requests with `PASSED`, 100 `DELAYED_DRY_RUN`, and 20 `REJECTED_DRY_RUN`.

**Hint:** Report delay candidates and reject candidates separately. Reject rate across 1,120 evaluated requests is 20/1,120; delay rate is 100/1,120. Verify denominator and counted request types.

### Exercise 3 — One Office IP Flagged Heavily

Dry run shows one IP with 15% `REJECTED_DRY_RUN` requests, yet many distinct accounts use that IP.

**Hint:** Check NAT/CGNAT and client IP restoration. Authenticated account/tenant quotas paired with a wider abuse-preventing IP limit may be needed.

### Exercise 4 — All CDN Requests Flagged

All requests through the CDN share the same `$remote_addr`.

**Hint:** Nginx may not be restoring client IPs or the trust chain is wrong. Inspect trusted CIDRs, CDN/LB headers, and log `$realip_remote_addr`.

### Exercise 5 — Rate Limit and Connection Limit Differ

A client sends 2 requests/second yet holds 30 concurrent downloads.

**Hint:** Rate may be low while concurrent connections are high. Analyze `limit_conn` dry run and session durations; do not simply tweak request rate.

### Exercise 6 — Dry Run Does Not Lighten Backend Load

After enabling dry run, backend CPU stays high despite many `REJECTED_DRY_RUN` requests.

**Hint:** Expected behavior: dry run does not reject requests. The backend still receives traffic; use canary enforcement or other mitigations if load exceeds capacity.

### Exercise 7 — Three Nginx Nodes

Each node has a `10r/s` per-IP rate limit, and clients are split evenly across three nodes.

**Hint:** Local zones can permit roughly three times the single-node threshold depending on distribution. Evaluate per node; use a global rate-limit service if a cluster-wide quota is required.

### Exercise 8 — Enabling Enforcement Triggers Retry Storm

After returning 429, clients retry immediately and request counts climb.

**Hint:** Clients need backoff/jitter policies, optionally `Retry-After` when wait duration can be determined, and threshold/burst review. Dry run did not expose this retry behavior.

### Exercise 9 — Excessive Log Volume

Access logs capture query strings containing tokens and line counts surge during dry run.

**Hint:** Strip sensitive data from logs, drop unneeded fields, use route templates, apply rotation/retention, and sample deliberately. Keep enough logs to analyze events.

### Exercise 10 — Deciding When to Switch to Enforcement

One day of dry run records zero events, yet weekends carry heavy batch traffic.

**Hint:** Insufficient evidence. Observe representative traffic cycles, run replay/load tests for batches, and test via canary before enabling everywhere.

## 16. Pre-Enforcement Checklist

- **Goal:** Are routes/resources to protect and abuse vectors clearly identified?
- **Key:** Does the key represent the true, authenticated client/account/tenant?
- **Real IP:** Have trusted proxies, XFF/PROXY protocol, and `$remote_addr` been verified?
- **Zone:** Are shared memory size and key cardinality sufficient for traffic?
- **Policy:** Are rate, burst, delay/nodelay, and connection caps grounded in capacity/SLOs?
- **Scope:** Are directives applied to the right hosts/locations? Was inheritance checked with `nginx -T`?
- **Version:** Does the binary support `limit_req_dry_run`, `limit_conn_dry_run`, and required status variables?
- **Logging:** Are `$limit_req_status`, `$limit_conn_status`, HTTP status, route, node, and latency captured?
- **Privacy:** Do logs avoid tokens, cookies, payloads, and sensitive queries?
- **Sampling window:** Were representative peak, off-peak, batch, and burst windows observed?
- **False positives:** Were NAT, CGNAT, IPv4/IPv6, health checks, retries, and tenants analyzed?
- **Multi-node:** Were all Nginx nodes aggregated and local-zone boundaries understood?
- **Backend:** Were events correlated with CPU, queues, database pools, latency, and error rates?
- **Client behavior:** Were retry/backoff behavior and status code contracts checked?
- **Canary:** Is there a plan to turn on enforcement by route/node/traffic slice?
- **Rollback:** Are config revision, owner, rollback thresholds, and return-to-dry-run steps ready?

## 17. Summary

1. **Dry run evaluates policies without enforcing delays or rejections.** Nginx still records over-threshold states in the shared memory zone.
2. **`limit_req_dry_run` is for request rates.** It distinguishes requests that would be delayed or rejected.
3. **`limit_conn_dry_run` is for concurrent connections.** In HTTP and Stream, it records over-threshold connections without blocking.
4. **Read status variables rather than HTTP status alone.** `REJECTED_DRY_RUN` can pair with a 200 response because the request still processed.
5. **Separate delay candidates and reject candidates.** They have different impacts once enforcement turns on.
6. **Keys and trust boundaries determine measurement quality.** NAT, CDN, proxies, and key cardinality can skew results.
7. **Shared zones are local per Nginx instance.** Cluster-wide quotas require distributed state or application/gateway solutions.
8. **Dry run does not protect the backend during observation.** Over-threshold traffic still reaches upstreams.
9. **Roll out enforcement via canary.** Monitor 429/503s, retries, latency, backend saturation, and user feedback.
10. **Preserve rollback capability and review periodically.** Thresholds should be revisited whenever traffic, apps, or topology change.

Dry run turns a guessed limit into a data-verified policy. Verify keys and trust boundaries, observe representative traffic, analyze affected cohorts, and then roll out enforcement in stages. Once blocking, continue monitoring client retries and backend load to tune policies against real-world behavior.

**Official References:**

- [Nginx HTTP limit_req module — limit_req_dry_run and status variable](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [Nginx HTTP limit_conn module — limit_conn_dry_run and status variable](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html)
- [Nginx Stream limit_conn module — limit_conn_dry_run](https://nginx.org/en/docs/stream/ngx_stream_limit_conn_module.html)
- [Nginx HTTP log module — log_format and access_log](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx Stream log module — log_format and access_log](https://nginx.org/en/docs/stream/ngx_stream_log_module.html)
- [Nginx Real IP module — trusted proxy configuration](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [Nginx Rate Limiting — official NGINX Community Blog](https://blog.nginx.org/blog/rate-limiting-nginx)
