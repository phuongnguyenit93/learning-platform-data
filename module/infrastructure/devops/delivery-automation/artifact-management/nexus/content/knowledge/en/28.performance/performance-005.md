# Optimizing Data Paths and Reverse Proxy Configuration for Large Files

## 1. Objectives and Context

Nexus Repository routinely receives and distributes artifacts ranging from a few KB to multiple GB: Maven packages, npm tarballs, NuGet packages, Raw installers, and container image layers. When Nexus sits behind a reverse proxy or load balancer, the data path gains multiple hops. Improper proxy configuration can cause rejected uploads, slow downloads, request timeouts, excessive temporary disk writes, or clients retrying entire files.

The goal is to keep data flowing smoothly from clients to Nexus and back, control proxy resource usage, reduce unnecessary retries, and preserve artifact integrity.

This lesson guides you through optimizing request/response buffering, streaming, request body size limits, timeouts, keepalive, HTTP/TLS, large downloads, HTTP Range/resume where supported, Docker/OCI uploads, monitoring, benchmarking, troubleshooting, and rollout.

**Scope:** Examples illustrate Nexus Repository 3 behind an Nginx reverse proxy. Proxy directives, connectors, Docker endpoints, HTTP behavior, and upload limits depend on proxy/Nexus versions, repository formats, topology, and clients. Test on staging and verify version-specific documentation before changing production. Do not treat a single generic Nginx configuration as optimal for every format.

## 2. Data Flow and Bottleneck Locations

```mermaid
flowchart LR
    C["CI / Developer client"] --> P["Edge proxy / WAF"]
    P --> L["Load balancer"]
    L --> R["Reverse proxy"]
    R --> N["Nexus connector"]
    N --> D["Database metadata"]
    N --> B["Blob store"]
    N --> U["Upstream repository"]
    B --> N --> R --> L --> P --> C
```

Large uploads traverse client → proxy → Nexus → blob store; downloads traverse the reverse direction. Each hop may apply TLS, buffering, body-size limits, idle timeouts, rate limits, or connection limits.

When an upload fails, identify how far the bytes traveled:
- Client failed to connect to the proxy.
- Proxy rejected the body due to size or WAF policy.
- Proxy received the body but failed to forward it to Nexus.
- Nexus received the request but the connector/repository rejected it.
- Nexus failed to write the blob due to storage/quota.
- Response timed out after the server finished receiving, causing the client to retry and create duplicate requests.

Do not conclude a storage failure solely from HTTP 502/504. Correlate status codes, request IDs, byte counts, and timestamps across the client, every proxy hop, and Nexus.

## 3. Measuring a Baseline Before Optimizing

Select representative payloads per format and measure artifact size, concurrent requests, upload/download duration, throughput, p50/p95/p99 latency, HTTP status, retry count, proxy upstream time, request time, bytes in/out, proxy temporary disk, memory, connection count, Nexus CPU/heap/GC, and blob store read/write latency.

| Workload | Suggested Payload | Concurrency | Metrics to Record |
| --- | ---: | ---: | --- |
| Maven publish | 100–500 MB | 1, 5, 10 | Upload time, 4xx/5xx, proxy temp disk |
| npm tarball | 10–100 MB | 10, 30 | Download p95, cache hits, retries |
| Raw download | 1–5 GB | 1, 3 | Throughput, timeouts, checksum |
| Docker push | Multiple layers, 1–5 GB total | 1, 5 | Layer upload duration, retries, 413/5xx |
| Docker pull | Multi-layer image | 5, 20 | Pull duration, read latency, egress |

These size ranges are just a suggested test suite. Use data resembling real traffic and avoid benchmarking with small files only.

### 3.1. Throughput Is Not Just Bandwidth

Client-side throughput depends on the slowest link: client, WAN, edge proxy, internal network, Nexus, blob store, or upstream. Proxy buffering can let a client finish uploading quickly into the proxy while the proxy continues writing slowly down to Nexus; client completion does not guarantee the artifact is already committed in the repository.

Measure end-to-end until the client receives a successful response and verify checksums from a consumer endpoint. Track both proxy time and Nexus/storage time to see where time is spent.

## 4. Request Buffering and Streaming During Uploads

A reverse proxy can buffer the request body before or while forwarding it upstream. Behavior depends on the proxy and configuration.

### 4.1. Request Buffering Enabled

With buffering, the proxy can receive the body into memory/temp files before or while forwarding. Advantages include decoupling client speed from upstream to some extent, reducing dependence on client connections during backend processing, and allowing the proxy to inspect/process requests per its behavior.

Disadvantages:
- Consumes proxy temporary disk and I/O.
- May add latency before upstream receives the full body.
- Multiple concurrent large uploads can fill the temp volume.
- Client sees connection success while upstream is still processing.
- Internal retries are not automatically safe for every HTTP method/upload semantic.

### 4.2. Request Buffering Disabled / Streaming

Streaming forwards the body upstream as bytes arrive, reducing the need to store entire requests in temp storage. However, the upstream connection must stay alive for the entire transfer; slow clients can hold workers/connections longer; cancellation and slow-client behavior must be tested; WAF/middleware requiring the full body may be incompatible.

Do not disable buffering across the entire proxy solely for large artifacts. Apply it per location/repository after testing, keeping buffering on other endpoints.

### 4.3. Response Buffering During Downloads

Response buffering decouples upstream/client speeds, but consumes temp disk and can affect Range/resume/caching. Disabling buffering can stream bytes to clients earlier, yet holds upstream connections open longer and increases pressure on Nexus.

Base the decision on file size, concurrent downloads, temporary disk capacity, client speeds, Range support, and upstream caches/CDNs.

## 5. Request Body Size Limits

The Nginx `client_max_body_size` directive limits the body size a server/location accepts. If lower than the uploaded file, the proxy can return HTTP 413 before Nexus processes it. Other proxies/WAFs/load balancers also enforce their own limits.

Example configuration per location:

```nginx
server {
    listen 443 ssl;
    server_name repo.example.org;

    location /repository/raw-releases/ {
        client_max_body_size 5g;
        proxy_pass http://nexus-upstream;
    }
}
```

The `5g` value is illustrative only. Choose a limit fitting the largest permitted artifact, format/client, storage quota/headroom, concurrent uploads, and anti-abuse policy. Do not set an unlimited limit server-wide if only one repository needs large uploads. Raising body limits does not make the backend faster.

## 6. Timeouts and Connection Lifecycle

| Timeout | Location | Impact |
| --- | --- | --- |
| Client connect timeout | Client to proxy | Cannot connect to endpoint |
| Proxy upstream connect timeout | Proxy to Nexus | Cannot establish upstream connection |
| Proxy read timeout | Proxy waiting for upstream to send data | Transfer may abort if no data arrives within timeout |
| Proxy send timeout | Proxy sending body to upstream | Slow uploads may be cut off |
| Load balancer idle timeout | LB | Connections idle too long are closed |
| Client overall timeout | Package manager/CI | Entire operation is terminated |

In Nginx, `proxy_read_timeout` and `proxy_send_timeout` generally define the interval between two consecutive I/O operations, not a hard cap on total request time. Check the documentation for your exact proxy version.

Example:

```nginx
location /repository/raw-releases/ {
    proxy_connect_timeout 30s;
    proxy_send_timeout 600s;
    proxy_read_timeout 600s;
    proxy_pass http://nexus-upstream;
}
```

`600` seconds is just an example. Set timeouts based on the slowest acceptable transfer, idle behavior, and other hops. Overly long timeouts hold connections when clients hang; overly short timeouts trigger retry storms.

### 6.1. Aligning Timeouts Across Hops

If Nginx waits 10 minutes but the load balancer closes connections after 60 seconds, transfers still break at minute one. Tabulate timeouts across client, CDN/WAF, LB, reverse proxy, Nexus connector, and storage. Configure compatible values and test with prolonged transfers.

### 6.2. Keepalive and Connection Reuse

Keepalive reduces TCP/TLS setup overhead across multiple requests to the same host. Depending on the proxy, configure an upstream keepalive pool and HTTP version. Ensure upstream supports connection reuse; connection headers do not accidentally force closes; pool size fits concurrency/file descriptors; idle timeouts align across proxy/LB/upstream; and too many connections are not opened to Nexus.

Keepalive does not speed up blob reads/writes when storage is the bottleneck; it mainly lowers connection overhead for workloads with many small requests.

## 7. HTTP Version, TLS, and Compression

### 7.1. HTTP/1.1 and HTTP/2

HTTP/2 multiplexes multiple requests over a single client-proxy connection, though not every hop must use HTTP/2. Nginx can accept HTTP/2 from clients and proxy upstream using HTTP/1.1. Check Nexus connector and proxy integration by version.

Do not enable a new protocol assuming it is always faster. Benchmark with the same workload and verify concurrency and package client/Docker registry compatibility.

### 7.2. TLS

TLS adds CPU/handshake cost while protecting credentials and artifacts. Optimize via TLS session resumption where appropriate, valid certificate chains, TLS termination/re-encryption per policy, keepalive, and monitoring handshake latency/CPU/certificate errors.

Do not disable certificate verification or downgrade TLS versions to boost benchmarks. If TLS terminates at the proxy, protect the internal hop via network controls or TLS to Nexus per policy.

### 7.3. Compression

JARs, npm tarballs, ZIPs, image layers, and already-compressed packages rarely shrink further with HTTP compression; compressing them wastes CPU and adds latency. Text metadata/API responses can benefit from gzip/Brotli if clients/proxies support it.

Do not apply compression across all content types. Measure CPU, bytes transferred, and latency; avoid compressing already-compressed or encrypted content. Never alter artifact bytes during proxy processing.

## 8. Large Downloads, Range, and Resume

HTTP Range lets clients request a portion of a representation; the server can return `206 Partial Content` if the endpoint supports it. Resumption depends on the Nexus endpoint, proxy, cache, and client.

Verify:
- Whether the response includes `Accept-Ranges: bytes`.
- Range requests return `206` and a valid `Content-Range`.
- `ETag`/validators remain stable across fetches.
- The proxy does not strip `Range`/`If-Range`.
- Caches do not serve corrupted partial responses.
- Clients actually resume instead of restarting from byte 0.

```bash
curl --fail --show-error \
  --header "Range: bytes=0-1048575" \
  --dump-header - \
  --output first-megabyte.bin \
  "https://repo.example.org/repository/raw-releases/tool/1.2.0/tool.tar.gz"
```

If an endpoint does not support Range, the server may return the full representation with `200` or behave differently. Never concatenate segments without verifying validators, offsets, and final checksums. After resuming, compute the full-file checksum against a trusted manifest/release record.

### 8.1. Retry and Resume Are Different

Retry resends a request after an error; resume continues from already-received bytes if client/server support it. PUT uploads/package publishes are not always idempotent or resumable. Check API/client semantics before enabling automatic upload retries to avoid duplicate publishes or overwriting releases.

## 9. Nginx Reverse Proxy: Illustrative Configuration

This example preserves public paths and forwards to the Nexus upstream. It illustrates the tuning groups; replace hosts/paths/limits/timeouts and verify context paths and connectors.

```nginx
upstream nexus_backend {
    server nexus-internal:8081;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name repo.example.org;

    ssl_certificate     /etc/nginx/tls/repo-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/repo-private-key.pem;

    location /repository/raw-releases/ {
        client_max_body_size 5g;

        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Host  $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port  $server_port;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;

        proxy_connect_timeout 30s;
        proxy_send_timeout 600s;
        proxy_read_timeout 600s;

        proxy_request_buffering off;
        proxy_buffering off;

        proxy_pass http://nexus_backend;
    }
}
```

This is an illustrative configuration for one Raw location. Do not copy this block verbatim to Docker connectors, Maven, npm, or all of Nexus without measuring/testing. `proxy_request_buffering off` and `proxy_buffering off` change how requests/responses stream; evaluate temp storage, WAF, retries, slow clients, and upstream connection occupancy.

### 9.1. Items to Verify

- Context path and `proxy_pass` URI semantics.
- Forwarded headers overwritten by the edge proxy; do not trust client-supplied headers.
- Upstream keepalive works for your Nginx version/config.
- Body-size limits match WAF/LB/Nexus policies.
- Timeouts are compatible across all hops.
- Buffering disabled only on tested endpoints.
- Storage and network have enough throughput for expected concurrency.
- Logs do not contain `Authorization`, `Cookie`, or tokens.
- Private/authorized content is not cached without reviewed policies.

## 10. Docker/OCI Uploads Require Separate Testing

Docker push typically sends multiple upload requests across multiple layers and may use upload sessions and multi-step requests. Registry connectors, token realms, paths, and ports may differ from regular UI/repository URLs.

Optimizing Docker:
- Identify Docker connectors/hostnames/ports and reverse proxy routes.
- Check body limits at every hop against the largest layer.
- Ensure the proxy does not mis-rewrite upload paths/session tokens.
- Check idle timeouts during layer uploads and finalize/commit steps.
- Keep TLS and Bearer challenges/token realms working.
- Track layer upload durations, retries, and 401/403/413/5xx.
- Evaluate push/pull concurrency and storage read/write throughput.

Do not apply Raw location rules to Docker if the connector uses a separate port/host. Test `docker login`/push/pull by digest; a `200` status on one layer does not prove the full image pushed cleanly.

## 11. Caching and CDNs for Downloads

Caching can offload Nexus when the same artifact is downloaded repeatedly. However, artifact repositories contain public/private content, version metadata, and auth. Misconfigured caching can serve stale versions or leak private artifacts.

Before caching:
- Distinguish immutable repository/paths from mutable metadata/tags.
- Separate public from authenticated/private content.
- Verify cache keys include host, path, and necessary query parameters.
- Handle `Authorization`/`Cookie` and cache bypass per policy.
- Configure distinct TTLs for immutable releases vs mutable metadata.
- Ensure purge/invalidation works if policy permits overwrites.
- Test Range/206, ETag, and conditional requests.
- Check cache hit-ratio logs without recording secrets.

Never cache authenticated responses or private repositories by default. A CDN does not replace the source of truth for checksums; consumers must still verify against release manifests/lockfiles.

## 12. Monitoring and Alerting

| Layer | Metrics/Logs | Anomaly Signals |
| --- | --- | --- |
| Client/CI | Upload/download duration, retries, checksum failures | Repeated transfers or hash mismatches |
| Edge proxy | Request time, bytes in/out, 413/429/499/502/504 | Body limits, aborts, upstream timeouts |
| Reverse proxy | Upstream connect/header/response time, temp disk | Slow Nexus or full temp volume |
| Load balancer | Active connections, idle timeouts, resets | Connections closed mid-transfer |
| Nexus | Request p95/p99, statuses, repository/format | Backend errors or queue pressure |
| Blob store | Read/write latency, throughput, quota, errors | Storage bottlenecks |
| Host | CPU, memory, disk I/O, network | Proxy/Nexus host saturation |

Log variable names and metrics vary by proxy/Nexus version. Nginx access logs can record request time, upstream connect time, and response time; avoid logging credentials or tokenized queries.

Baseline-driven alerts:
- Rising 413s: mismatched body size policy.
- Rising 499s: client timeouts/cancellations or flaky network.
- Rising 502/504s: upstream connection/response timeouts.
- High temp disk: buffering or many concurrent transfers.
- Rising transfer p95: network, proxy, or blob store bottleneck.
- Rising retries/checksum errors: transfer interruptions or content inconsistency.

## 13. Controlled Benchmarking and Tuning

1. Choose sufficiently large test artifacts per format.
2. Measure sequential uploads/downloads first.
3. Step up concurrency gradually (e.g., 1, 5, 10).
4. Record throughput, p95/p99, errors, retries, proxy temp disk, CPU, and blob latency.
5. Test slow networks/client aborts and near-timeout transfers.
6. Test Range/resume if supported by the endpoint.
7. Test Docker multi-layer push/pull separately.
8. Verify checksums after downloads.
9. Compare and choose configurations meeting SLOs/capacity.
10. Save config/version/test results for rollback.

Do not benchmark production by uploading random files to release repositories. Use test repositories and scoped credentials; clean up test artifacts per policy.

### 13.1. Symptom-Based Tuning

| Symptom | Priority Experiment |
| --- | --- |
| 413 before Nexus sees the request | Compare body limits across proxy/WAF/LB |
| Sharp rise in proxy temp disk | Measure buffering, temp path, concurrency; test scoped streaming |
| 504 on long transfers | Compare timeouts across all hops and upstream progress |
| Client abort 499 | Check client timeouts, network, and download rates |
| Nexus healthy yet throughput low | Check proxy/network/storage backend |
| High storage latency | Reduce concurrency, investigate backend I/O/quotas |
| Many slow small requests | Check keepalive/TLS handshakes |
| Docker push fails at finalize | Check upload session paths, timeouts, and connector routing |

Change only one group of variables at a time to isolate effects. Keep baselines and rollback plans ready.

## 14. Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| Upload 413 | `client_max_body_size` or WAF/LB limit | Identify which hop returns 413 and check body size |
| Upload resets mid-transfer | Send timeout, LB idle timeout, network reset | Correlate connections and byte counts |
| Download 504 | Proxy read timeout or slow Nexus/storage | Upstream time, Nexus request, blob read latency |
| 502 on large upload | Upstream closed connection, buffer/temp failure | Proxy error log, temp disk, and Nexus logs |
| Rising 499s | Client closed connection before proxy | Client timeouts/retries and download speeds |
| Proxy temp disk full | Request/response buffering and high transfer count | Buffer policy, temp path, disk quota |
| Low throughput despite low CPU | Network/storage bottleneck or throttling | NIC, RTT, storage latency/queues |
| Corrupted resumed file | `Range`/`If-Range`/`ETag` changed or wrong proxy cache | `206` status, `Content-Range`, validators, hashes |
| Docker push fails while Raw upload works | Different connector/path/token realm | Registry endpoint, challenge, upload session |
| Upload succeeds yet client times out | Server finished receiving but response was cut off | Check asset existence and hash; avoid blind republishing |
| Only large files fail | Body limit, timeout, quota, or temp storage | Failure threshold and limits at each hop |
| Retries create duplicate publishes | Client method not idempotent/resumable | Semantics, version policy, and request IDs |

### 14.1. Failed Large-Transfer Runbook

1. Record client, repository, format, artifact size, request ID, and timestamp.
2. Collect redacted status/error bodies.
3. Identify which hop returned the error: edge, WAF, LB, reverse proxy, or Nexus.
4. Compare request bytes received/sent and upstream timings.
5. Check body-size limits, timeouts, buffers/temp disk, and connection resets.
6. Check Nexus request/task logs and blob store capacity/latency.
7. If the server may have received the entire artifact, look up the exact version/path and verify checksums before retrying.
8. For Docker, check upload sessions/layer/manifest digests.
9. Fix one configuration in staging and replay the same payload.
10. Roll out via canary, monitor errors/retries/latency, and save the rollback config.

Never blindly retry a release upload without knowing whether the previous request already committed.

## 15. Practice Scenarios

**Scenario A.** A 4 GB Raw upload immediately returns 413.

**Answer:** Identify which proxy/WAF/LB returned 413; check its corresponding body limit. Adjust per repository location and policy, then test payloads near and above the threshold.

**Scenario B.** An upload reaches 70% and then times out at exactly 60 seconds.

**Answer:** Locate the hop with a 60-second idle timeout; compare proxy send/read timeouts, LB idle timeouts, and client timeouts. Check whether upstream is still receiving bytes before retrying.

**Scenario C.** The proxy temporary volume fills up during parallel CI publishing.

**Answer:** Measure request buffering, concurrency, temp file usage, and disk I/O. Reduce concurrency or test scoped streaming; do not disable buffering system-wide without verifying WAF/client semantics.

**Scenario D.** An 8 GB download is slow while uploads remain fast.

**Answer:** Focus on the response path: blob read latency, network egress, proxy response buffering, CDN/cache, and client receive rate. Measure p95 throughput and test Range if supported.

**Scenario E.** `curl` resume produces a file with an incorrect checksum.

**Answer:** Check that the server returned `206`, `Content-Range`, and matching validators; verify segments come from the same representation. Re-download from the canonical endpoint if byte alignment cannot be proven.

**Scenario F.** Docker push returns 504 on the finalize-layer step while Raw PUT succeeds.

**Answer:** Docker connectors use distinct upload sessions/routes. Check the token realm, request path, timeouts, and proxy rewrites on that connector; do not assume Raw configurations apply.

**Scenario G.** The client times out, yet the artifact is already in Nexus.

**Answer:** Confirm whether the server committed using the exact path/version and checksum. Do not blindly republish the same version; log the response failure and adjust timeout/retry semantics.

## 16. Acceptance Checklist

- [ ] Upload/download baseline exists by format and realistic size.
- [ ] Every proxy/WAF/LB hop and its per-hop limits are mapped.
- [ ] Request buffering/streaming chosen per endpoint/workload.
- [ ] Temporary disk has quotas, capacity alerts, and monitoring.
- [ ] Body-size limits accommodate the largest artifact without being unbounded.
- [ ] Connect/send/read/idle/client timeouts are compatible.
- [ ] Keepalive/connection reuse benchmarked and file descriptors verified.
- [ ] HTTP version, TLS, and compression tested for compatibility/performance.
- [ ] Range/resume tested with `206`, `Content-Range`, and checksums if used.
- [ ] Docker/OCI connector, upload sessions, and token realms tested separately.
- [ ] Proxy caching enabled only with reviewed content/auth policies.
- [ ] Logs capture request/upstream timings without credentials.
- [ ] Nexus/blob store/host metrics correlated with proxy metrics.
- [ ] Benchmarks step up concurrency and have canary/rollback plans.
- [ ] Upload retries depend on idempotency and checking committed artifacts.
- [ ] Runbooks exist for 413, 499, 502, 504, temp disk full, and checksum mismatches.

## 17. Conclusion

Optimizing a reverse proxy for large artifacts requires examining the full data path from client through edge/WAF/load balancer, reverse proxy, and Nexus connector down to the blob store. Request/response buffering, body limits, timeouts, keepalive, HTTP/TLS, compression, and Range/resume all affect performance and reliability; changing one directive can shift pressure from the proxy to Nexus or vice versa.

Measure baselines by format/size/concurrency, apply configurations per tested location/connector, and monitor proxy temp disk and upstream timings alongside Nexus/blob metrics. Docker/OCI must be tested separately because upload sessions and registry routes can differ from Raw/Maven. After transfers, verify artifacts by checksum; on timeouts, check whether the server already committed before retrying. Canary rollouts with runbooks and rollbacks boost throughput while preserving artifact integrity.
