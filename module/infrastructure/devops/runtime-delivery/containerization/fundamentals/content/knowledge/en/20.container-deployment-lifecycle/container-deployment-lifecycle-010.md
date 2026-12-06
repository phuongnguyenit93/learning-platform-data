# Single-Host Version Replacement and Measuring Service Disruption

In the chapter **Safe Application Deployment and Update Lifecycle**, this lesson explains how to replace an application version with a new version on the same host and how to measure the window during which the service fails to meet requests. On a single host, constraints on ports, CPU, RAM, storage, and instance counts directly link the replacement strategy to downtime. Distinguish stop-then-start container replacement from running two versions in parallel and shifting traffic through a reverse proxy.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, as well as distinguish containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. When updating on a single host, the objective is controlling when traffic intake stops, preserving required data, verifying the new version, and maintaining a clear rollback path.

## 1. What is single-host version replacement?

Version replacement means bringing a new image/configuration online on a host currently running an older version. A typical workflow includes:

1. Prepare the new version's image and configuration.
2. Check resources, ports, networks, volumes, and dependencies.
3. Stop or drain traffic from the old version per the chosen strategy.
4. Create and start the new container.
5. Wait for readiness, verify requests, and check dependencies.
6. Shift all traffic to the new version.
7. Retain rollback capability and remove the old version only after stability is confirmed.

On a single host, containers share the kernel and compete for the same machine's resources. Running old and new versions in parallel can reduce disruption, but requires extra RAM/CPU, separate ports or network routing, and data compatibility across both versions.

## 2. Measuring downtime with a clear metric

Service downtime is the interval during which a representative client cannot complete a critical operation under the service contract. A container may show `Up` while the API returns errors; conversely, the old container may stop while a reverse proxy continues serving requests via the new version. Therefore, never measure downtime using container state alone.

With a periodic probe, you can define:

- `t_last_success`: the last timestamp at which the client received a successful response from the active version.
- `t_first_success`: the first timestamp at which the client received a sustained successful response from the new version after replacement.
- `observed_gap = t_first_success - t_last_success`.

This is the client-observed disruption gap. If probes run every 1 second, precision for both timestamps is bounded by the check interval and timeout. Measure from multiple angles: health/readiness endpoints, synthetic business requests, reverse proxy logs, and error/latency metrics.

### 2.1. Intervals that compose downtime

With a stop-first workflow, the disruption gap typically consists of:

```text
T_gap ≈ T_stop_old + T_create_start_new + T_ready_new + T_route
```

This is an estimation model when steps execute sequentially without standby instances. In practice, some steps can be pre-staged or overlapped; measure rather than treating the formula as a fixed SLA.

| Component | Contents | How to reduce duration |
|---|---|---|
| Stopping old version | Stop accepting requests, drain, and exit process | Graceful shutdown, suitable timeout |
| Creating/starting new version | Create container, mounts, network, and start process | Pre-pull image, pre-stage config/volumes, trim startup work |
| Waiting for readiness | App warm-up, dependency connect, data load | Optimize startup, purpose-built health checks |
| Shifting traffic | Proxy/load balancer updates upstream | Fast routing switch, pre-validate configuration |
| Client recovery | Safe request retries after transient errors | Timeouts, backoff retries, and idempotency |

### 2.2. Planned downtime and failed deployments

Planned downtime is an expected disruption scheduled and communicated during maintenance windows. A failed deployment occurs when the new version fails readiness or errors after receiving traffic, forcing operators to roll back or forward-fix. Both impact availability, yet must be logged separately for root-cause analysis.

## 3. Stop-first: stop the old version then start the new one

This is a straightforward strategy often used when a single-host service has one container and one fixed host port.

```mermaid
flowchart TD
    OLD[Old version serving]
    DRAIN[Stop accepting new requests / drain]
    STOP[Stop and remove old container]
    NEW[Create and start new container]
    READY[Verify readiness]
    ROUTE[Allow traffic]
    OLD --> DRAIN --> STOP --> NEW --> READY --> ROUTE
```

Docker CLI example:

```bash
docker pull registry.example.com/orders-api:1.5.0
docker stop --time 30 orders-api
docker rm orders-api
docker run -d \
  --name orders-api \
  --restart unless-stopped \
  -p 127.0.0.1:8080:8080 \
  --env-file ./config/orders-api.env \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  registry.example.com/orders-api:1.5.0
```

The image is pre-pulled so download time does not occur while the service is down. The old container stops with a 30-second grace period; then the new container starts using the same port and volume. This command sequence illustrates the workflow; verify volumes and prior configuration before running on stateful systems.

### 3.1. Advantages and limitations

Advantages:

- Simple to implement and understand.
- Requires only one host port for the service.
- Does not require running two application versions simultaneously.
- Consumes fewer resources than blue-green.

Limitations:

- Creates an outage gap between stopping the old container and the new container becoming ready.
- In-flight requests can fail without draining or client retries.
- If the new image fails to start, downtime extends until rollback finishes.
- Cannot validate the new version with live traffic before stopping the old version without a separate endpoint/port.

Stop-first suits internal apps accepting maintenance windows, low-traffic workloads, or services with robust client retries. It is unsuitable when high availability is required without failover.

## 4. Graceful shutdown and connection draining

Stopping a container should not mean killing the process instantaneously. The runtime sends a stop signal (usually SIGTERM) and waits for the grace period before sending SIGKILL if the process fails to exit.

Applications should handle shutdown in sequence:

1. Flip readiness to not-ready or deregister from load balancers.
2. Stop accepting new requests/messages.
3. Let in-flight requests complete within a time limit.
4. Close connection pools, consumers, and background resources.
5. Exit the process before the grace period expires.

In Compose:

```yaml
services:
  api:
    image: registry.example.com/orders-api:1.5.0
    stop_grace_period: 30s
```

`stop_grace_period` sets how long Compose waits for a container to stop before forcing termination. Set it longer than reasonable drain durations, yet short enough not to hang deployments on stuck processes. If an app ignores SIGTERM or lacks a readiness signal, lengthening the grace period does not create graceful shutdown by itself.

### 4.1. Connection draining at the reverse proxy

Reverse proxies/load balancers can stop routing new requests to the old upstream while waiting for open connections to complete. Configure timeouts and keep-alives appropriately. For WebSockets, streaming, or long-lived requests, enforce time caps and client reconnect handling.

### 4.2. Workers and message consumers

Workers must stop fetching new messages, finish or return active messages per broker semantics, and close consumers. If killed mid-flight, ensure retries do not create duplicate side effects; idempotency and acknowledgment strategies are critical.

## 5. Port bindings determine parallel execution capability

Two containers can both listen on port `8080` inside their own network namespaces. However, if both publish the same host IP/port/protocol, they conflict.

Old version example:

```bash
docker run -d --name api-old -p 127.0.0.1:8080:8080 example/orders-api:1.4.0
```

The new version cannot simultaneously publish `127.0.0.1:8080` while the old version holds it. Two ways to run in parallel:

- Bind a different host port for the new version, such as `127.0.0.1:8081:8080`, then switch the reverse proxy to the new port.
- Avoid publishing ports directly on app containers; place the reverse proxy on the same user-defined network and switch upstreams by service/container name.

Two-port example:

```bash
docker run -d --name api-blue -p 127.0.0.1:8080:8080 example/orders-api:1.4.0
docker run -d --name api-green -p 127.0.0.1:8081:8080 example/orders-api:1.5.0
```

The proxy can test green on port 8081 and then swap upstream from 8080 to 8081. After confirming new traffic succeeds, retain blue through the rollback window before stopping it.

## 6. Single-host blue-green

Blue-green keeps the serving version (blue) running while spinning up the new version (green) alongside it on the same host. A reverse proxy or another routing layer chooses which version receives traffic.

```mermaid
flowchart TD
    CLIENT[Client]
    PROXY[Reverse proxy]
    BLUE[Blue: current version]
    GREEN[Green: new version]
    CHECK[Health/readiness verification]
    SWITCH[Switch upstream to green]
    CLIENT --> PROXY
    PROXY --> BLUE
    PROXY -. after verification .-> GREEN
    GREEN --> CHECK --> SWITCH
    SWITCH --> PROXY
```

Steps:

1. Keep blue serving traffic.
2. Create green with the new image/config on its own port or network endpoint.
3. Run health checks and smoke tests directly against green.
4. Verify dependency connectivity and data compatibility.
5. Switch the proxy/load balancer to green.
6. Monitor errors, latency, and business metrics.
7. If issues occur, switch the proxy back to blue.
8. After a stability period, stop blue.

### 6.1. Reverse proxy version-switching example

Suppose a host proxy listens on port 80, while blue and green listen internally on port 8080 in separate containers. The proxy can target separate upstreams:

```nginx
upstream orders_api {
    server 127.0.0.1:8080;
}

server {
    listen 80;
    location / {
        proxy_pass http://orders_api;
    }
}
```

While testing green, the proxy can target port 8081 separately. Once green is ready, update upstream to `127.0.0.1:8081` and trigger a graceful proxy reload. Validate syntax before reloading and confirm the proxy picked up the new upstream.

These addresses and configs illustrate a single-host setup. In real deployments, use a Docker user-defined network so the proxy reaches services via DNS instead of publishing every app port on the host.

### 6.2. Blue-green is not free

On a single host, running two versions simultaneously consumes roughly the combined resources of both. If the host barely has RAM for one replica, green may trigger OOM or starve blue during warm-up. Check capacity before choosing blue-green.

Blue-green also does not guarantee data rollback. If green writes schemas or data incompatible with blue, switching traffic back to blue can worsen failures. Design backward-compatible migrations and write rules for the coexistence window.

## 7. Distinguishing downtime from new-version verification time

Blue-green creates preparation time for green while blue keeps serving. That window is not downtime if blue handles requests cleanly. Observed downtime mainly arises if proxy reloads disrupt connections, the new upstream is unready at switch time, or open connections get dropped.

| Phase | Blue receives traffic? | Green receives traffic? | Counts as downtime? |
|---|---:|---:|---|
| Build/pull new image | Yes | No | No, if blue stays healthy |
| Create/start green | Yes | Not yet | No, if blue keeps serving |
| Test green | Yes | Probes/smoke tests only | No, if blue keeps serving clients |
| Switch upstream | May taper off | Starts receiving | Possible brief gap or connection errors |
| Green serving steadily | No longer needed | Yes | No |
| Stop blue after verification | No | Yes | No, once traffic shifted cleanly |

Never claim "zero downtime" solely because two containers run in parallel. Measure client request success, check connection draining, and account for long-lived traffic types.

## 8. How to measure the disruption window

### 8.1. Synthetic requests from a client

Run periodic probes from an external machine or representative client:

```bash
while true; do
  date -Is
  curl -sS -o /dev/null -w 'http=%{http_code} total=%{time_total}\n' \
    --max-time 2 http://app.example.test/health/ready || echo 'request_failed'
  sleep 1
done
```

Record the timestamp of the last successful response before the switch and the first sustained successful response after the switch. With a 1-second probe, accuracy has at least one cycle plus timeout margin; higher frequencies require weighing probe load.

### 8.2. Classifying outcomes

Do not count only timeouts as downtime. Agree on which codes count as success:

- HTTP 2xx normally represents success for check endpoints.
- HTTP 3xx may be success or failure depending on contract.
- HTTP 4xx usually indicates request/client/auth issues rather than service outage.
- HTTP 5xx usually indicates server/proxy serving failure.
- TCP resets, DNS failures, and timeouts are connection errors.

For business APIs, use a synthetic request with test data and verify response correctness rather than merely checking HTTP 200 on a static endpoint.

### 8.3. Measuring via logs and metrics

Cross-reference:

- Reverse proxy access/error logs showing which upstream served requests and status codes.
- Application logs showing startup, readiness, dependency reconnects, and shutdown.
- Request rate, error rate, latency percentiles, and active connection metrics.
- Container event/start/stop timestamps.
- Health check transitions and route switch timestamps.

Client-side measurement is the primary signal for user experience; internal logs explain root causes and break down phase durations.

## 9. Single-host Compose: stop-first and blue-green

### 9.1. Stop-first with a single service

A simple Compose service:

```yaml
services:
  api:
    image: registry.example.com/orders-api:1.5.0
    restart: unless-stopped
    stop_grace_period: 30s
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - orders-data:/var/lib/orders

volumes:
  orders-data:
```

After updating image/config:

```bash
docker compose config
docker compose pull api
docker compose up -d api
docker compose ps
```

Compose stops and recreates the old container to apply the new image/config. With one replica and a shared host port, a gap occurs between old container stop and new container readiness. Duration depends on shutdown, startup, and readiness.

### 9.2. Two blue/green services in the same Compose project

To run in parallel, declare two separate services and publish ports only via the proxy:

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "80:80"
    volumes:
      - ./proxy/conf.d:/etc/nginx/conf.d:ro
    networks:
      - app-net

  api-blue:
    image: registry.example.com/orders-api:1.4.0
    networks:
      - app-net

  api-green:
    image: registry.example.com/orders-api:1.5.0
    networks:
      - app-net

networks:
  app-net:
    driver: bridge
```

The proxy reaches `api-blue:8080` or `api-green:8080` on the internal network. Only the proxy publishes port 80 on the host. Start green, test internal endpoints, then update the proxy upstream to green.

In Compose, service names resolve via Docker DNS on the shared network. When configuring proxies, verify how the proxy resolves DNS and reloads upstreams; some proxies resolve upstream names only at startup/reload rather than continuously. After switching, monitor requests and retain blue for rollback.

### 9.3. Two separate Compose projects

You can use distinct project names such as `orders-blue` and `orders-green` attached to an operator-created external network. This separates project lifecycles, but requires clear management of network names, DNS aliases, volumes, and resources. Never allow two projects to write the same database schema or state files unless the app explicitly supports concurrent runs.

## 10. Data and migrations while two versions coexist

Blue-green is safe only when both versions can coexist within data and dependency constraints.

### 10.1. Database schema compatibility

If green requires a new schema, blue may still be running and writing data. Migrations should follow expand/contract:

1. Add new columns/tables/indexes compatibly with old code.
2. Deploy code reading/writing the expanded schema.
3. Convert or backfill data.
4. Switch traffic to the new version.
5. Drop old schema in a later release once no old code remains.

Never drop or redefine columns blue still uses. Never run two migration jobs concurrently without locks/idempotency.

### 10.2. Shared volumes and file state

If blue and green mount the same named volume read-write, both versions can edit files simultaneously. Assess locking, file formats, atomic writes, and compatibility. Without multi-writer support, allow only one version to write during transition.

### 10.3. Sessions and caches

If sessions live in container memory, clients switching from blue to green lose sessions or get logged out. Use external session stores, stateless tokens, or sticky routing during transition. Cache keys/schemas must also stay compatible if shared across versions.

### 10.4. Message queues and scheduled jobs

Two running versions can spawn duplicate consumers or schedulers executing identical jobs. Use consumer groups, leader election, distributed locks, or idempotency. For singleton jobs, decouple worker rollouts from web traffic switches.

## 11. Single-host capacity and limits

Running blue and green together requires capacity for both simultaneously:

- RAM for processes, heaps, native memory, and page caches.
- CPU for startup/warm-up while blue keeps serving.
- Disk space for image layers, writable layers, logs, and volumes.
- Network bandwidth for pulling images while serving traffic.
- Separate host ports or network endpoints per version.
- Connection pool/database capacity for temporarily doubled instances.

If the host lacks RAM, green may OOM or spike blue's latency. If the database only supports one connection pool's worth of connections, two versions running together can hit connection limits. Budget total resources for both versions plus daemon/proxy before rolling out.

On a single host, blue-green reduces deployment downtime but does not protect against host failure. Power loss, kernel panic, or storage failure affects both blue and green. True high availability requires separate failure domains across multiple hosts/zones.

## 12. Readiness, health checks, and traffic switching

Do not switch traffic merely because the new container is `Up`. Verify:

- The process started and stayed up.
- Liveness shows internal progress.
- Readiness shows the instance can take new requests.
- Required dependencies perform needed operations.
- Smoke tests pass through the actual network/proxy path.
- Error rates and latency meet thresholds.

Docker health checks mark containers healthy/unhealthy per configured command, yet do not control proxy routes on their own. Operators or orchestrators must drive traffic using readiness signals. Never let readiness probes cause side effects such as writing real data or dispatching transactions.

### 12.1. Single-host canary

Instead of shifting 100% of traffic immediately, a proxy supporting weighted upstreams can route a small fraction of requests to green. Monitor error rates, latency, and business metrics, scaling up as stability holds. Canaries require managing sessions, data, and rollback paths.

### 12.2. Traffic switching and connection draining

After changing upstreams, new connections hit green while existing connections may persist on blue. Wait for connection draining to complete before stopping blue. For WebSockets or streaming, set separate drain timeouts or prompt client reconnects.

## 13. Rollback and criteria for stopping the old version

Do not delete blue immediately after switching traffic. Retain it for an observation window long enough to catch delayed issues, while ensuring it receives no unintended traffic and runs no duplicate workers/jobs.

Rollback steps may include:

1. Stop routing new traffic to green.
2. Switch upstream back to blue.
3. Confirm request success and latency return to normal.
4. Handle open requests on green per drain policy.
5. Verify data written by green stays compatible with blue.
6. Stop green after preserving logs and diagnostic details.

Define rollback triggers upfront, for example:

- Readiness fails to pass within max startup duration.
- 5xx rate exceeds threshold over an observation window.
- p95/p99 latency breaches SLO.
- Dependency or database connection errors spike.
- Business checks fail expected outputs.

If green executed a breaking migration, code rollback alone may be unsafe. Rely on tested backups, forward-fixes, or data restore plans.

## 14. Comparing single-host strategies

| Strategy | How it works | Expected downtime | Resources | Key requirements |
|---|---|---|---|---|
| Stop-first | Stop old then start new on same port | Gap spanning shutdown/startup/readiness | Lower | Acceptable maintenance window, client retries |
| Start-first on different port | Start new on new port, verify, switch proxy | Very low; depends on proxy switch/drain | Two instances temporarily | Separate ports/routes and proxy |
| Blue-green | Both versions run, switch all traffic | Potentially zero HTTP gap with clean routing/drain | Higher, ~2x instances | Data/session compatibility and spare capacity |
| Canary | Shift partial traffic to new version, ramp up | Often avoids full outage; partial error exposure | Higher during overlap | Weighted routing and strong metrics |
| In-place restart | Restart same container/image/config | Gap during process restart | Low | No image or create-time config changes |

No strategy has a fixed downtime number. Measure from the client side across startup, readiness, proxy, connection draining, dependencies, and retries.

## 15. Lab: measuring stop-first and blue-green downtime

Run on a lab machine using test apps and never a production database.

### 15.1. Prepare an app with a version-identifying endpoint

The test app should expose a version endpoint, such as:

```json
{"service":"orders-api","version":"blue"}
```

The new version returns `green`. You can build two images or pass different `APP_VERSION` env values as long as the endpoint reports the configured startup value.

### 15.2. Measure stop-first

1. Run blue on host port 18080.
2. From a client, poll readiness every second and log timestamp/status.
3. Pre-pull the green image.
4. Stop and recreate the container on the same host port.
5. Record the timestamps of the last successful response and the first sustained successful response.
6. Compute the observed gap and tally errors/timeouts.

Do not measure only how long `docker compose up` takes to return; the command often finishes before the app is ready under its business contract.

### 15.3. Measure blue-green

1. Keep blue serving on the current host port or upstream.
2. Start green on a separate port or internal network endpoint.
3. Verify green with direct readiness checks and smoke tests.
4. Switch the reverse proxy to green.
5. Keep sending synthetic requests to measure errors/latency across the switch.
6. Retain blue to switch back if metrics breach thresholds.
7. After stability holds, drain and stop blue.

Compare `observed_gap`, error counts, p95 latency, and host resource usage between both methods.

### 15.4. Verify data

If both versions share a volume/database, confirm both can read data during overlap. Prevent two workers from processing identical jobs without deduplication.

## 16. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Downtime lasts longer than recreate time | Unaccounted readiness, dependency startup, or proxy routing | Measure to first successful business response and break down phases |
| New container `Up` but clients still fail | App unready or upstream not updated | Check readiness and proxy config |
| Cannot run blue and green together | Both publish same host IP/port/protocol | Use separate ports or internal network behind proxy |
| Proxy switches to green then returns 502 | Green unready, wrong DNS/upstream, or port not listening | Probe green directly and check proxy upstream |
| Active requests reset when stopping blue | No connection draining or overly short grace period | Flip readiness first, drain, and raise timeout appropriately |
| Blue and green write conflicting data | Incompatible schema/file format or job behavior | Expand/contract, single-writer, locks, and idempotency |
| Green causes host out-of-memory | Insufficient capacity for two concurrent instances | Measure headroom, limit resources, or use stop-first/another host |
| Code rollback fails database queries | Migration broke backward compatibility | Backups, compatible migrations, and forward-fix/restore plans |
| Reported zero downtime yet users hit errors | Checked only container/proxy, not business requests | Use synthetic transactions and client-side metrics |
| Blue keeps running jobs after traffic switches | Workers/schedulers decoupled poorly from web traffic | Disable old schedulers, leader election, or separate worker rollouts |

## 17. Single-host version replacement checklist

**Pre-deployment**

- Record current image digest, config version, and running version.
- Define maximum acceptable downtime.
- Check host ports, networks, volumes, and resource capacity.
- Pre-pull new image if using stop-first.
- Verify health/readiness endpoints and smoke tests.
- Back up data and evaluate schema compatibility.
- Define rollback triggers and retention time for the old version.

**During deployment**

- Flip readiness/not-ready and drain if behind a proxy.
- Stop old version honoring grace period, or retain blue in blue-green.
- Start new version on separate port/endpoint when running in parallel.
- Wait for readiness and verify dependencies.
- Shift traffic under control.
- Monitor error rates, latency, logs, and resource usage.

**Post-deployment**

- Measure actual client-observed disruption gap.
- Confirm business requests succeed.
- Verify data integrity and no duplicate background workers.
- Retain old image/config for rollback per retention policy.
- Stop old version only after connection draining and observation complete.
- Record timestamps, errors, decisions, and rollout outcomes.

## 18. Conclusion

On a single host, stop-first is simple yet usually introduces a disruption window between stopping the old version and the new version reaching readiness. Blue-green or start-first via separate ports/networks lets you stage and verify the new version while the old version keeps serving, then shift traffic via a reverse proxy. This cuts downtime significantly, at the cost of extra resources and requiring data, session, worker, and dependency compatibility during coexistence.

Measure downtime from the client perspective using the last successful request before replacement and the first sustained successful request afterward. Combining graceful shutdown, readiness, connection draining, port routing, metrics, and rollback criteria accurately characterizes disruption and helps select the deployment strategy suited to single-host constraints.
