# Latency Spikes During Reloads, Config Changes, or Losing an Upstream

In the **NETWORK_PROXY_NGINX** module, Nginx accepts client requests and distributes them to upstreams. When reloading Nginx, modifying configuration, or losing an upstream connection, the service may still return HTTP 200 while latency rises noticeably. Users experience slow page loads, higher API p95/p99, occasional retries, or intermittent 502/504 errors.

Latency after a change does not necessarily mean syntax errors. Reloading spawns a new worker generation; new workers start with cold upstream connection pools. Old workers need time to drain active requests and connections. Edits to `location`, `proxy_pass`, timeouts, TLS, or caching can send requests down a different processing path. When an upstream disappears, traffic shifts onto surviving peers; if capacity falls short, latency climbs across the entire pool. Retries help recover from isolated failures yet can also amplify load.

To investigate accurately, compare before and after using matching request profiles, read access/error logs, upstream timings, connection counts, retries, and backend metrics. Pinpoint when latency began rising, which requests are affected, which peer handled requests, which worker generation processed them, and what changes took effect. **Never assume a reload caused slowness merely because slowness appeared right after the reload; gather stage-by-stage evidence.**

This lesson focuses on **latency spikes during reloads, config changes, or losing an upstream**, covering worker lifecycles on reload, connection reuse and cache warm-up, config diff impacts, passive health checks, retries/failover, spillover load onto surviving peers, timeout budgets, logging/metrics, a diagnostic workflow, and a lab reproducing reloads and upstream loss. The material integrates Nginx reverse proxying, upstreams/load balancing, TLS/HTTPS, caching, logging, and production operations.

After this lesson, you will be able to:

- Explain what happens when Nginx reloads and worker generations transition.
- Distinguish reload-induced latency from configuration behavior or backend slowness.
- Recognize fresh upstream connection pools and elevated TLS handshakes.
- Understand the effects of draining old workers, keepalives, and long-lived connections.
- Evaluate edits to `location`, `proxy_pass`, timeouts, caching, TLS, and load balancing.
- Diagnose traffic concentrating on surviving peers after losing an upstream.
- Read `$upstream_addr`/`status`/`connect`/`header`/`response` times to find slow peers.
- Assess retry amplification, passive failure detection, and backup servers.
- Compare latency and error rates before and after changes against proper baselines.
- Design controlled reloads/rollouts and explicit rollback criteria.
- Build a lab with primary/backup backends to verify reloads and failover.

## 1. Recognizing Symptoms and Scope of Impact

### 1.1. Common Symptoms

After a reload, config deploy, or upstream loss, you may observe:

- p95/p99 climbing for a few minutes even while p50 stays nearly flat.
- Brief spikes in 502/504 rates.
- Elevated upstream connect times due to fresh TCP/TLS connections.
- First requests hitting a peer slower than subsequent requests.
- Elevated CPU, connection counts, or queue depth on surviving backends.
- Higher retry counts; final status remains `200` yet `request_time` is high.
- Old workers lingering due to WebSockets, streaming, or slow requests.
- Higher cache `MISS` rates after changing cache zone/key/path.
- One route slowing down while other routes stay normal.
- Latency spiking on a single replica/availability zone or single hostname.

### 1.2. Distinguishing Latency from Error Rate

Higher latency does not mean requests fail. Requests may succeed slowly due to queues, connection setup, retries, or backend work. Conversely, early request timeouts can make average latency look lower while user experience worsens.

Monitor separately:

- Request rate.
- p50, p95, p99 latency.
- 2xx/3xx/4xx/5xx by route.
- 502, 503, 504, and Nginx log status 499.
- Upstream retries and peer selection.
- Active connections and connection reuse.
- Backend CPU, memory, queues, and dependency latencies.

### 1.3. Isolating by Route and Peer

Ask these questions:

- Are all virtual hosts slow or only one hostname?
- Are all locations slow or only API/static/cached routes?
- Is one upstream peer slow or the entire upstream group?
- Are only the first requests post-reload slow or all requests?
- Are only HTTPS-upstream requests affected?
- Does latency grow with concurrency or appear even under low load?
- Did a peer disconnect right when latency started rising?
- Did the config revision alter URI mappings, timeouts, cache keys, or headers?

If only initial requests per worker/peer are slow, suspect cold connection pools, DNS/TLS setup, or cache warm-up. If all requests hitting one peer are slow, inspect that backend. If all peers are slow, inspect shared dependencies or total traffic.

### 1.4. Timelines Are Key Evidence

Record exact timestamps:

1. Reload/deployment start time.
2. When new workers began serving.
3. When old workers began draining and exited.
4. When the first upstream failed.
5. When retries/502/504 climbed.
6. When latency returned to baseline or rolled back.

Synchronize clocks across Nginx, load balancers, and backends. Skewed clocks can mislead log correlation.

## 2. What Happens When Nginx Reloads?

### 2.1. Master and Worker Processes

Nginx uses a master process to manage worker processes. The master reads configuration, opens logs/listeners, and spawns workers. Workers accept connections and handle requests.

Upon receiving a reload (`HUP`), the master validates the new configuration. If valid, it spawns a new worker generation and instructs old workers to shut down gracefully. New workers accept new connections; old workers stop accepting new connections and finish in-flight requests/connections gracefully.

```mermaid
flowchart TD
    M[Master process] --> O[Old worker generation]
    M --> N[New worker generation]
    C[New client connections] --> N
    A[Existing requests and connections] --> O
    O --> D[Drain and exit]
    N --> S[Serve with new config]
```

Reloading is not a full server restart. However, it creates a window where two worker generations coexist and run different configurations simultaneously.

### 2.2. Invalid New Configuration

If Nginx cannot apply the new configuration, the master normally keeps running the old config. Old workers continue serving. A reload command may have been issued without proving the new config took effect.

Always run:

```bash
nginx -t -c /etc/nginx/nginx.conf
nginx -s reload -c /etc/nginx/nginx.conf
```

Then verify error logs, process states, config revision, and live endpoints. Across multiple instances/containers, confirm the right instances received the reload.

### 2.3. Old Worker Draining

Old workers continue holding active requests/connections after a reload. Long-lived activity includes slow HTTP requests, large uploads/downloads, long polling, WebSockets, gRPC streaming, SSE, or response streaming. Idle keepalive connections normally close during graceful shutdown; active in-flight requests or open streams keep old workers alive.

Old workers remaining present is not automatically a bug. However, rapid successive reloads accumulate multiple worker generations holding memory, file descriptors, and backend connections simultaneously.

### 2.4. worker_shutdown_timeout

`worker_shutdown_timeout` caps how long old workers stay in graceful shutdown:

```nginx
worker_shutdown_timeout 45s;
```

This directive sits in the `main` context. Once expired, Nginx forcefully closes remaining connections so workers exit. Choose a value aligned with request/stream deadlines and reconnect policies. Too short severs active streams; too long preserves old worker generations and resource usage.

This directive is not an API total timeout and does not guarantee backend business transactions finish cleanly.

### 2.5. Rapid Consecutive Reloads

If automation fires repeated reloads before old workers finish draining, multiple worker generations pile up in the process table. This inflates memory/FD usage, upstream connection counts, connection churn, and backend load.

Throttle reload frequency, batch config updates into single releases, and wait for old workers to drain before triggering subsequent reloads.

### 2.6. Reload vs. Quit and Stop

| Command | Behavior | Purpose |
|---|---|---|
| `nginx -s reload` | Loads new config, spawns new worker generation | Config changes |
| `nginx -s quit` | Graceful shutdown of entire Nginx | Controlled drain and stop |
| `nginx -s stop` | Fast shutdown | Immediate stop, may drop requests |
| `nginx -s reopen` | Reopens log files | Log rotation |

Never substitute `stop` for `reload`. When upgrading images/binaries, normally bring up new instances, shift traffic, drain old instances, and then stop them.

## 3. Connection Reuse and Post-Reload Effects

### 3.1. Upstream Keepalive

Nginx can keep idle upstream connections cached for reuse:

```nginx
upstream app_backend {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
    keepalive 32;
}

location /api/ {
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_pass http://app_backend;
}
```

The `keepalive` value is the maximum idle connections cached per worker process in that upstream group, not total connections across all of Nginx. Total connections can be much higher due to worker count and active connections.

### 3.2. Fresh Pools After Reload

Upstream keepalive caches are per-worker. A new worker generation starts with empty idle pools—meaning zero pre-warmed backend connections. Initial requests must open fresh TCP connections and, for HTTPS upstreams, run full TLS handshakes.

This can trigger temporary increases in connect time during warm-up, higher TLS handshake rates, larger backend accept queues, higher CPU from connection setup, and elevated p95/p99 briefly.

Subsequent requests speed up once connection reuse stabilizes. Compare initial requests against post-warm-up steady-state requests to isolate this effect.

### 3.3. Keepalive Is Not a Total Connection Limit

`keepalive 32` does not cap the upstream at 32 connections. It caps only idle cached connections per worker. Active connections and uncached connections still open as traffic demands.

Estimate potential idle connections by factoring worker count, upstream groups, and peers. Never multiply one keepalive figure by replicas carelessly without accounting for traffic and connection distribution.

### 3.4. TLS Session Reuse

When proxying to HTTPS upstreams, fresh connections require TLS handshakes. TLS session caches/resumption lower handshake overhead depending on configuration and backend support.

Inspect upstream keepalive, TLS session reuse, backend idle timeouts, TLS versions/ciphers, certificate verification, CPU, and handshake rates on both Nginx and backends.

Never disable upstream certificate verification to reduce latency. Keep trust verification intact and optimize connection reuse/session resumption per policy.

### 3.5. Connections Closed by the Peer

Backends or load balancers may close idle connections before Nginx reuses them. When Nginx attempts a stale connection, requests hit resets and retries. Inspect keepalive timeouts on both sides, error logs, and upstream attempts.

Avoid keeping idle connections in Nginx longer than an intermediary's timeout if that triggers frequent stale resets. Match server-side keepalive timeouts and observed behavior.

### 3.6. Client Keepalive vs. Upstream Keepalive

Client keepalive holds connections between clients and Nginx. Upstream keepalive holds connections between Nginx and backends. Reloads affect these two connection pools differently. Measure active/waiting client connections and upstream connect timings separately where metrics exist.

## 4. Cache and Warm-Up After Changes

### 4.1. Proxy Cache

Nginx proxy caching uses shared memory zones and filesystem cache files. When a reload keeps the same zone name/size and cache path, existing cache metadata stays usable across worker generations; do not assume every reload wipes caches completely.

Caches turn cold or drop hit ratios if changes alter `proxy_cache_path`/keys zone, cache key, cache path/volumes, TTL/validity, bypass/no-cache rules, Host/path mappings, cache namespaces, or purge policies.

### 4.2. Changed Cache Keys

If the cache key changes, requests start populating fresh entries even while old files sit on disk. Higher cache `MISS` rates send more traffic to backends. If backends lack capacity for cache warm-up, latency and error rates climb.

Test cache `HIT`/`MISS`/`BYPASS` before and after changes. Confirm keys isolate `Host`, URI, queries, and `Authorization`/cookies per policy. Never leak private responses across users.

### 4.3. Static File Cache vs. Application Cache

Distinguish browser/CDN caching, Nginx proxy caching, Nginx open file caching, and internal application caching. A config change can affect one tier without touching others.

If browsers serve stale content, that does not prove Nginx proxy cache is hitting. Inspect headers/logs/metrics from the exact cache layer.

### 4.4. Controlled Warm-Up

When warming caches after a rollout:

1. Select representative routes/keys.
2. Send warm-up requests at a bounded rate.
3. Avoid flooding concurrent requests for the same key to prevent cache stampedes.
4. Watch backend request rates and cache statuses.
5. Shift full traffic only once hit ratios and latencies stabilize.

Never warm an entire URL catalog at full blast if backends lack spare capacity.

## 5. Configuration Changes Can Alter Request Paths

### 5.1. Location Matching

Adding or editing locations can steer requests to different handlers. A new regex location can capture traffic ahead of ordinary prefix locations; a `^~` prefix blocks regexes. This can swap backends, caches, access policies, or timeouts.

Test overlapping routes and representative requests before and after diffs. Never check only status `200`; a backend can return `200` for the wrong route.

### 5.2. proxy_pass and URI Mapping

Changing a trailing slash in `proxy_pass` changes the URI sent upstream:

```nginx
location /api/ {
    proxy_pass http://api_backend;
}
```

Here, `/api/v1/items` normally keeps the `/api/` prefix upstream.

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

Here, the location prefix is replaced by `/` in `proxy_pass`, so the backend receives `/v1/items`.

If the new route hits a heavier backend handler or query, latency rises even with zero Nginx errors. Log normalized URIs and backend routes to verify.

### 5.3. Forwarded Headers and Identity

Changing `Host`, `X-Forwarded-For`, or `X-Forwarded-Proto` can make backends emit different redirects, load different tenant configs, miss caches due to altered keys, trigger different auth/routing, or apply rate limits/logs to different client IPs.

Test which headers the backend actually receives. Never trust arbitrary client-sent forwarded headers if Nginx has not validated trusted proxies.

### 5.4. Timeout and Retry Policies

Lowering `proxy_read_timeout` turns long `200` requests into `504`. Raising timeouts holds connections open longer, expanding concurrency and queues. Adding retry statuses increases tail latency via multiple attempts.

Review timeout/retry config diffs and test success, failure, client aborts, and idempotent vs. non-idempotent requests.

### 5.5. TLS and Certificates

Changing certificates, TLS protocols, ciphers, or upstream verification can slow or break handshakes. When proxying to HTTPS backends, verify SNI, trusted CAs, and connection reuse.

Never relax `proxy_ssl_verify` or disable hostname checks to paper over certificate errors. Diagnose using handshake traces and error logs.

### 5.6. Logging and Instrumentation

Adding access log fields, debug logging, or synchronous log pipelines increases disk I/O and CPU. Monitor log volume, disk throughput, collector backpressure, and buffer behavior. Avoid enabling verbose debug logs during peak traffic.

## 6. Losing an Upstream: Failover and Spillover Load

### 6.1. When a Peer Becomes Unavailable

Suppose an upstream group has three peers of equal capacity. Losing one peer shifts all traffic onto the two remaining peers. If the fleet runs near capacity, latency climbs across the pool even when failover succeeds.

If each peer handles 100 req/s and traffic sits at 250 req/s, three peers provide small headroom. Losing one drops nominal capacity to 200 req/s; queues and latency spike immediately. This is an illustrative capacity model, not a complete sizing formula.

### 6.2. Passive Failure Detection

NGINX Open Source offers passive failure handling via `max_fails` and `fail_timeout`:

```nginx
upstream app_backend {
    server 10.20.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=2 fail_timeout=10s;
    server 10.20.0.13:8080 max_fails=2 fail_timeout=10s;
}
```

Nginx observes failures on real user traffic. After hitting `max_fails` within `fail_timeout`, the peer is marked unavailable for `fail_timeout`. This is not a periodic active health probe.

### 6.3. NGINX Plus Active Health Checks

NGINX Plus supports active health checks in suitable configs. Active probes detect dead backends before user requests fail. Exact capabilities and syntax depend on edition/release.

Do not assume NGINX Open Source includes active health checks. Orchestrator/load balancer readiness probes are a separate health signal tier.

### 6.4. Backup Servers

```nginx
upstream app_backend {
    server 10.20.0.11:8080 max_fails=1 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=1 fail_timeout=10s;
    server 10.20.0.13:8080 backup;
}
```

`backup` peers receive traffic only when primary peers are unavailable per upstream state. Backups need adequate capacity and independent testing; otherwise failover simply transfers overload onto an undersized backend.

### 6.5. Retries and Tail Latency

For example, Nginx tries the first peer, waits nearly the full `proxy_read_timeout`, then retries a second peer. The request succeeds with `200`, yet total latency equals the failed timeout plus the second peer's processing time.

`proxy_next_upstream_tries` and `proxy_next_upstream_timeout` bound retry counts and total retry window. Never allow unbounded retries. Remember Nginx cannot switch responses once headers/body begin streaming to the client.

### 6.6. Retry Amplification

When many requests simultaneously hit a failing peer, they retry together onto surviving peers. Surviving peers absorb normal load plus retry traffic, building queues and triggering a loop of `latency → timeout → retry → overload`.

Signs:

- Upstream attempts per request climb.
- Surviving backends spike in CPU/queues.
- p99 climbs much faster than p50.
- Retry rates climb alongside 502/504s.
- Backup peers receive unusually high traffic shares.

Bound retries, use client backoff/jitter, add application circuit breakers, and provision capacity headroom. Nginx retry policies do not replace overload control.

### 6.7. Non-Idempotent Requests

Never carelessly retry side-effecting `POST`/`PATCH` calls. The backend may have committed before the response dropped. Retrying onto another peer duplicates mutations. Use idempotency keys and transactional safeguards in the application; never enable `non_idempotent` without explicit protection.

### 6.8. Peer Recovery and Slow Start

When a recovered peer rejoins, flooding it with full traffic immediately hits cold caches and can crash freshly restarted processes. NGINX Plus provides `slow_start` in supported configs; NGINX Open Source typically requires adjusting `weight` manually or using orchestrators/LBs supporting traffic ramp-up.

Return peers to service only after readiness and smoke tests, ramp traffic incrementally, and monitor latency.

## 7. Spillover Load and Capacity of Surviving Peers

### 7.1. Headroom Before Losing a Peer

If a fleet runs near saturation, losing one peer leaves insufficient capacity across survivors. Size headroom for peak traffic, bursts, retries, and deployment overlaps.

Look beyond average CPU. Inspect worker pools, connection pools, database max connections, memory, network throughput, and dependency quotas.

### 7.2. Weighted Load Balancing

If peers differ in capacity, configure weights accordingly:

```nginx
upstream app_backend {
    server 10.20.0.11:8080 weight=5;
    server 10.20.0.12:8080 weight=3;
    server 10.20.0.13:8080 weight=2;
}
```

Weights set relative distribution ratios; they do not guarantee exact proportions across small samples or with long-lived connections/affinity.

### 7.3. Keepalive and Connection Saturation

When a peer dies, idle/active connections to it break. Nginx opens connections to surviving peers; survivors must accept the extra connection surge. Inspect active/idle connections, accept rates, file descriptors, listen backlogs, upstream keepalives, database pools, and per-instance concurrency limits.

### 7.4. Queues and Backpressure

Nginx does not eliminate backend queues. If app servers, database pools, or message consumers saturate, requests continue backing up. Enforce concurrency caps, bounded queues, rate limits, and overload shedding at the right tiers.

NGINX Plus provides the upstream `queue` directive for queuing requests on peer saturation; do not assume it exists in NGINX Open Source. Overly deep queues merely shift latency forward and expire client deadlines.

### 7.5. Shared Dependencies

If all peers share a database/cache/external API, losing one peer shifts load—plus retries—onto the shared dependency. If the dependency is already saturated, extra retries or requests worsen the outage. Check dependency latencies before raising retry counts.

## 8. Measuring Latency Before and After Changes

### 8.1. Baseline

Before reloading or modifying config, record Nginx version/binary/modules/image digest, config revision/checksum, worker count and `worker_connections`, upstream peer list/weights/keepalives/health state, request rate/concurrency, per-route p50/p95/p99, 2xx/4xx/5xx counts, upstream timings, active connections, backend CPU/memory/queues, cache hit ratio, and TLS handshake rates if applicable.

### 8.2. Comparing Identical Workloads

Compare before and after using matching routes, methods, payloads, concurrency, cache states, and durations. If request mix shifts, percentiles can move even without config regressions.

Separate warm-up from steady state. Note when warm-up ends and exclude warm-up samples from steady-state baselines when evaluating steady-state performance.

### 8.3. Percentiles Instead of Averages Alone

Averages conceal severe slow tails. p95/p99 expose tail latency. Track histograms per route/upstream to spot specific slow peers or endpoints.

### 8.4. Post-Reload Observation Windows

| Window | Focus |
|---|---|
| 5–15 min pre-reload | Baseline |
| 0–1 min post-reload | Connection churn, worker transition, error spikes |
| 1–5 min | Warm-up and early steady state |
| 5–15 min | Confirm latency/errors return to baseline |
| After losing a peer | Failover, capacity, and retry impact |
| After peer recovery | Readmission and ramp-up |

Adjust windows for traffic volume and connection lifetimes. For WebSockets/gRPC, draining lasts much longer.

### 8.5. Do Not Aggregate Away Per-Replica Differences

If one replica carries config drift or isolated peers, cluster-wide averages hide the fault. Label metrics by instance, config revision, upstream peer, and route—while bounding label cardinality.

## 9. Logging and Timings to Isolate Root Causes

### 9.1. Recommended Access Log

```nginx
log_format latency_diag
    'time="$time_iso8601" '
    'request_id="$request_id" '
    'host="$host" uri="$uri" '
    'status=$status request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_header_time="$upstream_header_time" '
    'upstream_response_time="$upstream_response_time" '
    'connection=$connection connection_requests=$connection_requests';

access_log /var/log/nginx/latency-diag.log latency_diag;
```

Use `$uri` to avoid logging tokens/PII in query strings. Pass request IDs to backends:

```nginx
proxy_set_header X-Request-ID $request_id;
```

### 9.2. Interpreting Timings

| Variable | Indicator | Investigation Direction |
|---|---|---|
| `$request_time` | High total Nginx duration | Check client upload/download, upstream, and buffering |
| `$upstream_connect_time` | Connect time spikes post-reload | Cold connection pool, DNS, network, TLS handshakes |
| `$upstream_header_time` | Header time rises | Slow queues/handlers/DB/dependencies |
| `$upstream_response_time` | Much higher than header time | Slow body streaming, large payloads, throughput, chunk gaps |
| `$upstream_addr` | Specific peer dominates slow requests | Check that backend/zone/peer health |
| `$upstream_status` | Multiple attempts or error statuses before 200 | Retries/failover and peer failures |

During retries, upstream variables record multiple entries. A final status `200` can still hide an initial peer timeout.

### 9.3. Correlating with Application Traces

Pass request IDs through Nginx to backends and inspect queue wait, handler duration, database pool wait/queries, external dependency times, application retries, and response generation/streaming.

Nginx cannot identify slow database queries if backends emit no traces/metrics.

### 9.4. Error Logs by Timestamp

Look for `connect() failed`/`connection refused`, `upstream timed out while connecting`, `while sending request`, `while reading response header`, `upstream prematurely closed connection`, and `no live upstreams`.

Do not turn on broad debug logging in production just to gather data. Start with existing access/error logs and raise log levels selectively if required.

### 9.5. Worker/Process Metrics

Watch master/worker process counts, memory, file descriptors, active connections, and lingering old workers. `stub_status` reports `active`/`reading`/`writing`/`waiting` connections in Nginx; NGINX Plus exposes finer metrics/APIs depending on version.

Do not infer worker generations from PID numbers alone. Cross-reference process start times, deployment/config revisions, reload timestamps, and logs.

## 10. Diagnostic Workflow After Reload or Upstream Loss

1. **Identify changes:** record config revision, diff, Nginx version, reload timestamp, and peer states; verify the reload succeeded.
2. **Determine latency scope:** slice by route, host, method, instance, upstream peer, and client region; check if all requests slowed or only initial ones post-reload.
3. **Read access logs:** collect `request_time`, `upstream_addr`/`status`/`connect`/`header`/`response` times, `connection`, and request IDs; compare slow requests with baseline requests on the same route.
4. **Read error logs:** look for connect refusals/resets, timeout phases, invalid responses, or `no live upstreams`; match timestamps and peers.
5. **Inspect worker generations:** check whether old workers remain, whether reloads are looping, whether `worker_shutdown_timeout` is too long/short, or whether long-lived connections retain workers.
6. **Inspect connection reuse:** compare connect times and TLS handshake rates pre/post-reload; inspect upstream keepalive, backend idle timeouts, and connection churn.
7. **Inspect config diffs:** review `server`/`location`/`proxy_pass`, forwarded headers, cache keys/zones, timeouts/retries, TLS verification, logging, and load balancing.
8. **Inspect upstream health/capacity:** identify lost peers, passive failure states, retry attempts, spillover traffic, and remaining capacity; inspect CPU, queues, connection pools, databases, and shared dependencies.
9. **Reproduce safely:** use staging/lab matching Nginx version, config, and request profile; reproduce reloads or peer shutdowns.
10. **Fix and verify:** address root causes, run config/regression tests, roll out via canary/staged plan, and compare metrics to baseline; roll back if mandatory SLO/security gates fail.

## 11. Selecting Remediations by Root Cause

### 11.1. Old Worker Generations Linger Long

- Identify which connections retain workers: WebSockets, gRPC, uploads, long polling.
- Enforce session/deadline policies and client reconnects.
- Align `worker_shutdown_timeout` with SLAs.
- Cut unnecessary reloads and batch config updates.
- Drain instances at the load balancer before terminating during image replacements.

Never kill old workers just because processes remain visible; assess active connections and client impact first.

### 11.2. Cold Upstream Keepalive Pools

- Configure upstream keepalive properly.
- Verify HTTP version and `Connection` header.
- Preserve TLS session reuse where policy permits.
- Rate-limit warm-up.
- Monitor connect times and handshake rates post-reload.
- Ensure backends have capacity to accept fresh connections.

Never raise `keepalive` endlessly. Excessive idle connections consume FDs and backend resources.

### 11.3. Cache MISS Spikes

- Compare cache key/zone/path before and after.
- Confirm shared memory zones remain preserved.
- Rate-limit cache warm-up across representative routes/keys.
- Prevent cache stampedes with request coalescing/cache locks where fitting.
- Ensure `Authorization`/cookies never leak cross-user data.

### 11.4. Config Changed Routing or URIs

- Restore accurate URI mappings.
- Test exact/prefix/regex locations.
- Test trailing slashes and query parameters.
- Verify forwarded headers and backend routes.
- Run regression suites before subsequent reloads.

### 11.5. Lost Upstream Causes Spillover Overload

- Confirm the faulty peer and exclude it per health policy.
- Recalculate remaining pool capacity.
- Scale out or shed load if needed.
- Cap retries and concurrency.
- Re-admit recovered peers only after readiness/smoke tests.
- Ramp traffic back gradually instead of sending 100% immediately.

### 11.6. Slow Backends or Dependencies

- Fix queries, locks, pools, queues, or external APIs.
- Propagate deadlines.
- Enforce concurrency/queue bounds.
- Move multi-minute operations to asynchronous jobs.
- Avoid raising Nginx timeouts if doing so only holds requests open longer without fixing bottlenecks.

## 12. Controlling Rollouts and Rollbacks

### 12.1. Pre-Reload

- Save running config revision.
- Review diffs and included files.
- Run `nginx -t` with the exact binary/config.
- Confirm upstreams are healthy with sufficient capacity.
- Record baseline metrics.
- Stage rollback config.
- Define observation window and rollback thresholds.

### 12.2. Post-Reload

- Confirm the new config revision is active.
- Watch worker generations and old worker draining.
- Watch connect/header/response timings.
- Watch 502/503/504/499 rates and retry rates.
- Check backend CPU/queues/connections.
- Verify routing/TLS/cache behavior.
- Do not reload again while investigating why old workers haven't exited.

### 12.3. Rollback

If new configuration pushes latency/errors past thresholds:

1. Revert to the last known-good config revision.
2. Run `nginx -t`.
3. Reload the exact Nginx instance.
4. Confirm new requests execute under the old config.
5. Monitor worker generations, upstream timings, and error rates.
6. Retain the faulty config for post-incident analysis after removing it from production.

Rolling back Nginx config does not restore database/application state. If a deployment touched both the app and Nginx, roll back components in order matching dependencies and data compatibility.

### 12.4. Rollback Thresholds

Define thresholds by SLO/service: p95/p99 exceeding baseline over consecutive windows, 502/504 exceeding error budgets, abnormal retries/request spikes, surviving backends saturating CPU/connection/queue capacity, critical routes returning wrong statuses/bodies, or security/access-control regressions.

Do not adopt generic example thresholds as production policy. Establish thresholds before rollout and designate decision owners.

## 13. Lab: Nginx Reload and Failover on Losing an Upstream

This lab runs two Python backends (`primary` and `backup`) behind an isolated Nginx instance. We test normal requests, a slow in-flight request running on the old worker during reload, fresh requests hitting the new config revision, and failover after stopping `primary`.

**Requirements:** Linux lab with Nginx (HTTP proxy module), Python 3, and `curl`. Use primary port 19093, backup port 19094, and Nginx port 18086. Files reside in `/tmp/nginx-reload-upstream-lab`. All listeners bind only to loopback; never use production Nginx PID/config/log paths.

### 13.1. Creating Directories

```bash
mkdir -p /tmp/nginx-reload-upstream-lab/logs
```

### 13.2. Creating the Python Backend

Save `/tmp/nginx-reload-upstream-lab/backend.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import json
import sys
import time

ROLE = sys.argv[1]
PORT = int(sys.argv[2])

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        path = urlsplit(self.path).path
        print("role=%s method=%s path=%s" %
              (ROLE, self.command, path), flush=True)

    def do_GET(self):
        parsed = urlsplit(self.path)
        query = parse_qs(parsed.query)

        if parsed.path == "/health":
            self.send_json(200, {"role": ROLE, "status": "ready"})
            return

        if parsed.path == "/delay":
            try:
                seconds = float(query.get("seconds", ["5"])[0])
            except ValueError:
                seconds = 5.0
            seconds = max(0.0, min(seconds, 20.0))
            time.sleep(seconds)
            self.send_json(200, {
                "role": ROLE,
                "result": "completed",
                "seconds": seconds
            })
            return

        self.send_json(200, {
            "role": ROLE,
            "path": parsed.path,
            "query": parsed.query
        })

    def send_json(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        self.close_connection = True

server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
server.daemon_threads = True
print("role=%s listening=127.0.0.1:%s" % (ROLE, PORT), flush=True)
server.serve_forever()
```

### 13.3. Starting Primary and Backup

Open terminal A:

```bash
python3 /tmp/nginx-reload-upstream-lab/backend.py primary 19093
```

Open terminal B:

```bash
python3 /tmp/nginx-reload-upstream-lab/backend.py backup 19094
```

Keep both terminals open during the reload portion. Afterward we will stop `primary` to test failover.

### 13.4. Creating Nginx Config Revision 1

Save `/tmp/nginx-reload-upstream-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-reload-upstream-lab/nginx.pid;
error_log /tmp/nginx-reload-upstream-lab/logs/error.log info;
worker_shutdown_timeout 20s;

events {
    worker_connections 256;
}

http {
    log_format reload_lab
        'time="$time_iso8601" request="$request" '
        'status=$status request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time"';

    access_log /tmp/nginx-reload-upstream-lab/logs/access.log reload_lab;

    upstream app_backend {
        server 127.0.0.1:19093 max_fails=1 fail_timeout=5s;
        server 127.0.0.1:19094 backup;
        keepalive 16;
    }

    server {
        listen 127.0.0.1:18086;
        server_name reload-lab.test;

        add_header X-Config-Revision "rev1" always;

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_connect_timeout 1s;
            proxy_read_timeout 15s;
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 3s;
            proxy_pass http://app_backend;
        }
    }
}
```

Primary handles normal traffic; backup is used only when primary is unavailable per upstream state. Keepalive caches are per worker.

### 13.5. Validating and Starting Lab Nginx

```bash
nginx -t \
  -c /tmp/nginx-reload-upstream-lab/nginx.conf \
  -p /tmp/nginx-reload-upstream-lab/
```

Proceed only if config test passes:

```bash
nginx \
  -c /tmp/nginx-reload-upstream-lab/nginx.conf \
  -p /tmp/nginx-reload-upstream-lab/
```

### 13.6. Verifying Revision 1

```bash
curl -i http://127.0.0.1:18086/health
```

Expected result: HTTP `200`, header `X-Config-Revision: rev1`, and JSON `role: primary`.

### 13.7. Starting an In-Flight Request

Open terminal C:

```bash
curl -sS \
  'http://127.0.0.1:18086/delay?seconds=8' \
  -o /tmp/nginx-reload-upstream-lab/inflight.json &
```

Wait until the request reaches `primary` (observe terminal A) before reloading.

### 13.8. Creating Config Revision 2

In `nginx.conf`, update the revision header to:

```nginx
add_header X-Config-Revision "rev2" always;
```

Leave upstream settings unchanged in this step. Run config test:

```bash
nginx -t \
  -c /tmp/nginx-reload-upstream-lab/nginx.conf \
  -p /tmp/nginx-reload-upstream-lab/
```

### 13.9. Reloading Lab Nginx

```bash
nginx -s reload \
  -c /tmp/nginx-reload-upstream-lab/nginx.conf \
  -p /tmp/nginx-reload-upstream-lab/
```

New request:

```bash
curl -i http://127.0.0.1:18086/health
```

Expected result: revision 2 header and `role: primary`. The request started before reload stays on the old worker, which drains to complete that request.

### 13.10. Verifying the In-Flight Request

Wait for the 8-second request to finish:

```bash
cat /tmp/nginx-reload-upstream-lab/inflight.json
```

Expected result shows `role: primary` and `result: completed`. Inspect process lists/error logs to observe the old worker exiting after draining. If the old worker remains, inspect whether other requests/connections stay open.

### 13.11. Simulating Loss of Primary Upstream

Stop terminal A with Ctrl+C. Keep `backup` running in terminal B.

Send request:

```bash
curl -i http://127.0.0.1:18086/after-primary-loss
```

Nginx tries `primary`, hits a connection failure, and retries onto `backup` per policy. Expected result is HTTP `200` with `role: backup`. The access log shows multiple upstream attempts; the error log records the `primary` connection error.

Send another request within `fail_timeout` to observe passive failure state:

```bash
curl -i http://127.0.0.1:18086/after-primary-loss-again
```

Expected result is `backup` continuing to serve while `primary` remains marked unavailable.

### 13.12. Inspecting Timings and Logs

```bash
tail -n 50 /tmp/nginx-reload-upstream-lab/logs/access.log
tail -n 50 /tmp/nginx-reload-upstream-lab/logs/error.log
```

Compare pre-reload vs. post-reload requests, in-flight vs. new requests, upstream connect/header/response timings, `primary` failures and `backup` attempts, and final status vs. per-attempt `upstream_status`.

### 13.13. Restoring Primary and Stopping Lab

Restart `primary` in terminal A:

```bash
python3 /tmp/nginx-reload-upstream-lab/backend.py primary 19093
```

Wait until backend health is ready. Passive failure state expires after `fail_timeout`; re-test requests and confirm `primary` becomes eligible again per upstream state.

Stop lab Nginx gracefully:

```bash
nginx -s quit \
  -c /tmp/nginx-reload-upstream-lab/nginx.conf \
  -p /tmp/nginx-reload-upstream-lab/
```

Stop Python `primary`/`backup` with Ctrl+C. Confirm lab processes exited before deleting the directory. Never run these commands against production Nginx.

## 14. Troubleshooting by Symptom

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| p95 spikes right after reload, then drops | Cold upstream keepalive pool or cache warm-up | Connect time, handshake rate, cache `HIT`/`MISS` |
| p95 stays elevated long after reload | Config changed route/timeout/cache or overloaded backend | Config diff, URI/backend, application traces |
| Many old workers stay alive | Long-lived connections or overly frequent reloads | Process start times, WebSocket/gRPC, `worker_shutdown_timeout` |
| Connect time increases | TCP/TLS connection churn, DNS/network, or backend accept queue | `upstream_connect_time`, packet/network metrics |
| Header time increases | Slow backend queues/handlers/DB/dependencies | `upstream_header_time`, traces, pool waits |
| Response time rises while header time stays low | Body streaming/payloads/network throughput | Chunk intervals, response sizes, `upstream_response_time` |
| 502 spikes after losing a peer | Connection refused/reset and exhausted retries | Error log, `upstream_addr`/`status`, peer health |
| 504 spikes after losing a peer | Surviving peers overloaded or slow backend | Capacity, queues, read timeouts, dependencies |
| Final status 200 yet high latency | Retries succeeded after slow/failing first attempt | Upstream fields showing multiple attempts |
| Backup gets nearly all traffic | Primary unavailable or `fail_timeout` active | Passive failure state, primary logs |
| Peer recovers then latency spikes | Cold cache/connection pool or abrupt ramp-up | Readiness, connect rates, warm-up |
| Cache `MISS` spikes post-deploy | Cache key/zone/path changed | Config diff, cache status, hit ratio |
| Single route is slow | Changed `location`/`proxy_pass` or different backend handler | Location matching, backend URI, route trace |
| Every route is slow | Shared dependency, worker/resource limits, or concentrated traffic | DB/cache/network, CPU, active connections |
| 499 spikes | Client times out before Nginx or user aborts | Client deadlines, `request_time`, LB logs |
| Reload succeeds yet old behavior persists | Reloaded wrong instance or new config invalid/ignored | PID/config path, error logs, config revision |
| New workers run new config yet old backend behavior persists | Old workers still finishing received requests | Request timings, worker lifecycle, upstream logs |
| TLS handshakes spike | Reduced connection reuse/session resumption | TLS metrics, upstream keepalive, session cache |
| Error log rises while status stays 200 | Retries masked initial peer failures | `upstream_status`/`addr` and retry attempts |
| Latency isolated to one zone | Network path, DNS, or per-zone backend capacity | Metrics/traces by zone and peer |

### 14.1. 504 and 502 After Upstream Loss

502 usually indicates connect/reset/response failures. 504 usually indicates timeouts. When a peer drops, initial requests may try the dead peer and retry; requests return 200 from backup yet suffer higher latency. If the backup overloads too, requests turn into 504.

### 14.2. Old Workers Not Exiting

Check process start times and long-lived connections. If WebSocket/gRPC sessions lack deadlines, workers can linger long. Enforce sensible reconnect policies and `worker_shutdown_timeout`; never kill workers without assessing client impact.

### 14.3. Retries Hide Underlying Errors

A final status of `200` does not mean every peer is healthy. Inspect `upstream_status` and `upstream_addr` to catch failing primaries rescued by backups. Alert on peer failures and retry rates, not solely final statuses.

### 14.4. Do Not Reflexively Increase Timeouts

If backends queue up due to losing a peer, raising `proxy_read_timeout` only holds requests open longer and consumes connection slots. Restore capacity, shed load, or fix dependencies first; adjust timeouts only when SLAs demand it.

## 15. Applied Exercises with Answers

### Exercise 1. Does Reloading Stop All of Nginx?

**Answer:** No. Master spawns a new worker generation; old workers shut down gracefully after completing active connections.

### Exercise 2. Why Can Initial Requests After a Reload Be Slow?

**Answer:** New workers start with cold per-worker upstream keepalive pools requiring fresh TCP/TLS connections; caches or backend state may also need warm-up.

### Exercise 3. What Does worker_shutdown_timeout Solve?

**Answer:** Bounds how long old workers stay in graceful shutdown. Upon expiry, Nginx closes remaining connections so workers exit.

### Exercise 4. Does keepalive 32 Cap Total Upstream Connections at 32?

**Answer:** No. That caps maximum idle cached connections per worker in the upstream group; active connections and totals across workers can exceed 32.

### Exercise 5. Why Do Rapid Successive Reloads Cause Problems?

**Answer:** Prior worker generations may still be draining, leaving many processes alive holding memory/file descriptors/connections and causing connection churn.

### Exercise 6. Are Caches Always Wiped on Reload?

**Answer:** No. Shared cache zones/paths persist across reloads when configs stay compatible; changing keys/zones/paths/TTLs causes misses or new namespaces.

### Exercise 7. When One Upstream Drops, Why Do Surviving Peers Slow Down?

**Answer:** Traffic concentrates onto surviving peers, potentially exceeding capacity and inflating queues, CPU, connection pools, and dependency load.

### Exercise 8. Are max_fails/fail_timeout Active Health Checks?

**Answer:** No. In NGINX Open Source they are passive failure handling driven by live request failures.

### Exercise 9. Can Retries Raise p99 Even When Final Status Is 200?

**Answer:** Yes. Requests can wait through a timeout/failure on the first peer before succeeding on a subsequent peer.

### Exercise 10. Should Retries Be Enabled for Every POST?

**Answer:** No. The backend may have committed side effects before the response dropped. Enforce idempotency keys/transactional safety first.

### Exercise 11. What Does Elevated Connect Time Post-Reload Suggest?

**Answer:** Cold connection pools, increased TCP/TLS handshakes, DNS/network issues, or backend accept backlogs. Compare against header time and handshake metrics.

### Exercise 12. Header Time Rises While Connect Time Stays Flat?

**Answer:** Nginx connects to the backend quickly yet the backend stalls emitting headers; investigate queues, handlers, databases, and dependencies.

### Exercise 13. High Response Time Yet Low Header Time?

**Answer:** Backend streams body slowly, payloads are huge, or network throughput is low; check chunk intervals and buffering.

### Exercise 14. Why Must Backups Undergo Readiness and Capacity Testing?

**Answer:** Backups help during failover only if healthy and adequately sized. Otherwise they become a second overload failure point.

### Exercise 15. Does Final Status 200 Prove Primary Is Healthy?

**Answer:** No. Nginx may have failed on primary and succeeded via retry to backup. Check per-attempt `upstream_addr`/`status`.

### Exercise 16. Should You Warm Caches by Firing Every URL Simultaneously?

**Answer:** No. That triggers cache stampedes and overloads backends. Warm representative keys/routes at bounded rates.

### Exercise 17. When Should Config Be Rolled Back?

**Answer:** When mandatory latency/error/security gates fail, routing breaks, TLS/access policies break, or behavior becomes unpredictable; revert to the last known-good revision and verify endpoints.

### Exercise 18. Which Data Pinpoints the Slow Hop?

**Answer:** Request IDs, access/error logs, upstream connect/header/response timings, client/LB timings, backend traces, peer health, and resource metrics.

## 16. Investigation and Prevention Checklist

### Pre-Reload / Config Change

- [ ] Saved config revision and diff.
- [ ] Ran `nginx -t` with exact binary/config/prefix.
- [ ] Recorded per-route baseline p50/p95/p99 and error rates.
- [ ] Recorded upstream peer health, weights, and keepalive settings.
- [ ] Recorded active connections, worker counts, and backend capacity.
- [ ] Identified timeout/retry/cache/TLS/location changes.
- [ ] Prepared rollback config and stop criteria.

### Post-Reload

- [ ] Verified new config revision is active on the right instances.
- [ ] Monitored old worker generations and drain durations.
- [ ] Monitored connect/header/response timings.
- [ ] Monitored TCP/TLS connection churn and upstream keepalive reuse.
- [ ] Monitored cache `HIT`/`MISS` if caching changed.
- [ ] Monitored 502/503/504/499 and retry attempts.
- [ ] Monitored CPU, memory, file descriptors, and active connections.
- [ ] Compared warm-up against steady-state baselines.
- [ ] Avoided consecutive reloads while old workers remained undrained.

### Upon Losing an Upstream

- [ ] Identified failing peer via `upstream_addr`/`status` and error logs.
- [ ] Distinguished passive failure handling from active health checks.
- [ ] Checked retry counts and retry windows.
- [ ] Calculated remaining capacity after peer loss.
- [ ] Checked spillover traffic, queues, CPU, and connection pools.
- [ ] Confirmed backups are healthy and adequately sized.
- [ ] Avoided retrying unprotected non-idempotent operations.
- [ ] Re-admitted peers only after readiness/smoke tests.
- [ ] Ramped traffic and warmed caches gradually.

### Verification and Rollback

- [ ] Compared matching workloads before and after.
- [ ] Checked p95/p99 and error budgets.
- [ ] Inspected final status alongside all upstream attempts.
- [ ] Correlated request IDs with backend traces.
- [ ] Confirmed latency returned to baseline.
- [ ] Rolled back if mandatory gates failed.
- [ ] Verified every replica/instance received the right config revision.
- [ ] Saved evidence while redacting tokens/cookies/PII.

## 17. Summary

Latency spikes after reloads, config changes, or upstream loss can stem from multiple factors simultaneously. Reloading spawns a new worker generation; old workers drain while new workers start with fresh connection pools and potentially trigger TCP/TLS connection churn. Caches are not wiped by every reload, yet changes to zones/keys/paths/TTLs can lower hit ratios. Changes to locations/`proxy_pass`/headers can route requests to different backends or paths.

When an upstream fails, Nginx can retry onto other peers, yet spillover load and retry amplification can overload surviving peers. Final status `200` can still hide high latency caused by waiting on failed initial attempts. NGINX Open Source relies on passive failure handling; active health checks and slow-start features belong to NGINX Plus or require external load balancers/orchestrators.

Investigation must combine pre/post baselines, config diffs, worker lifecycles, upstream timings, error logs, peer health, backend traces, and capacity metrics. High connect times point toward connection/network/TLS setup; high header times point toward backend processing/queues/dependencies; high response times after headers point toward body streaming/throughput. Never rely solely on final statuses and never raise timeouts reflexively.

Sound operational practice validates configs before reloading, verifies revisions post-reload, monitors warm-up vs. steady state, bounds retries, ensures fleet capacity across peer loss, and defines explicit rollback gates. Upon peer recovery, restore peers only after readiness/smoke checks and ramp traffic under control.

## References

- [NGINX — Controlling nginx](https://nginx.org/en/docs/control.html)
- [NGINX — Core functionality: worker_shutdown_timeout](https://nginx.org/en/docs/ngx_core_module.html#worker_shutdown_timeout)
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — Upstream keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive)
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — NGINX Plus health checks](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-health-check/)
- [NGINX — NGINX Plus slow start](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-load-balancer/)
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [NGINX — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html)
- [Kubernetes — Pod Lifecycle and termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
