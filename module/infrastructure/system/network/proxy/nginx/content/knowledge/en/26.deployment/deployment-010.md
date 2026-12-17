# Readiness, Liveness, and Startup Ordering Between Proxy and Application

Nginx can start cleanly while the backend application behind it is still loading configuration, connecting to databases, or warming up caches. Conversely, an application may be healthy while Nginx failed to load new configuration or open its listening port. Checking only whether a process is running risks sending traffic to an unready component; using a deep check for every probe can cause a dependency hiccup to restart containers repeatedly.

For reliable operations, distinguish **liveness** (is the process alive), **readiness** (is it ready to accept traffic), and **startup** (is it still initializing). At the same time, recognize that startup ordering in `systemd`, Docker Compose, or Kubernetes solves only part of the problem. Nginx needs to know where backends live and how to behave when backends are unready; load balancers or orchestrators need to know which instances can accept traffic.

This lesson builds a layered health-check model, explains how to implement appropriate probe endpoints, coordinates startup ordering, and covers handling unready backends when Nginx acts as a reverse proxy.

## 1. Three Health Check Concepts

### 1.1. Liveness: Is the Process Still Functioning?

Liveness answers: **is the component still running and able to make progress?**

For Nginx, a basic liveness check sends an HTTP request to an internal listener expecting Nginx to return a static response. If Nginx fails to accept connections or fails to respond within the timeout, the probe marks the process unhealthy.

Liveness should not depend on databases, Redis, or external backends when failures in those dependencies do not mean the Nginx process is deadlocked. If a backend disconnects and Nginx's liveness fails too, the orchestrator may continuously restart Nginx even though restarting cannot fix the backend. Cascading restarts add load and widen outages.

In applications, liveness endpoints should check internal conditions needed to keep running—such as an active event loop or non-deadlocked workers. Avoid calling critical external dependencies from liveness probes.

### 1.2. Readiness: Can It Accept Traffic Yet?

Readiness answers: **is the component ready to serve its assigned requests?**

An application process can be running yet unready because it:

- Has not finished migrations or loading configuration.
- Has not opened its HTTP listener yet.
- Has not established required dependency connection pools.
- Has not loaded required models, rules, or datasets.
- Is draining before shutdown or deploying a new version.

When readiness fails, the load balancer or orchestrator should stop routing new traffic to that instance. The process keeps running to finish startup or recover.

For Nginx, readiness may confirm Nginx opened its listeners and loaded the expected config. If an Nginx instance fronts a single mandatory local backend, overall service readiness may consider that backend's state. If Nginx distributes traffic across multiple independent backends, one unhealthy backend does not necessarily make Nginx itself unready; healthy peers can still serve traffic.

### 1.3. Startup: Is the Application Initializing Normally?

Startup probes protect applications with slow initialization. They give the app a predefined startup budget before liveness and readiness checks take effect.

For instance, an app needing 90 seconds to load data would be killed by a liveness probe starting too early. A startup probe grants adequate initialization time. Once startup succeeds, normal periodic liveness and readiness checks begin.

Startup is not a permanent healthy state. If initialization fails to complete within the startup budget, the orchestrator restarts the container per policy.

### 1.4. Comparing the Three Probes

| Type | Question | On Failure | Appropriate Check Scope |
|---|---|---|---|
| Liveness | Is the process alive? | May restart container/process | Internal process health |
| Readiness | Can instance accept traffic? | Temporarily stop sending traffic to instance | Listeners, config, and required serving conditions |
| Startup | Has initialization finished? | Restart if startup budget exceeded | Startup completion criteria |

Never reuse a single endpoint for all three when different failures require different actions. A generic `/health` endpoint cannot clarify whether the process needs restarting or merely temporary removal from the load balancer.

## 2. Layered Health Checks in an Nginx Architecture

A reverse proxy architecture has at least three distinct layers to observe independently:

1. **Nginx process:** master/workers alive and accepting connections.
2. **Application instance:** backend initialized and able to serve requests.
3. **End-to-end service:** client requests traversing DNS, TLS, Nginx, backends, and required dependencies.

Diagram:

~~~mermaid
flowchart TD
    C[Client or Load Balancer] --> N[Nginx]
    N --> A1[Application instance A]
    N --> A2[Application instance B]
    A1 --> D[(Database / Dependency)]
    A2 --> D
    P1[Liveness probe] --> N
    P2[Readiness probe] --> N
    P3[Application readiness] --> A1
    P3 --> A2
    P4[Synthetic end-to-end check] --> C
~~~

### 2.1. Checking the Nginx Process

A static endpoint answered directly by Nginx confirms listeners and workers are processing HTTP requests. Since it does not call backends, it succeeds even when apps are temporarily unavailable.

Example:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /nginx-live {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location = /nginx-ready {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        return 404;
    }
}
~~~

Both endpoints behave identically here because this example solely checks whether Nginx responds. In real environments, readiness may include conditions around activated releases or config states managed by the deployment system. Never create a readiness endpoint that blindly returns 200 and treat it as proof all routes and backends work.

On standalone Linux hosts, the probe listener can bind loopback as shown. If probes originate from another container or Kubernetes `kubelet`, bind an address the probe can reach. Specifically, Kubernetes HTTP probes target the Pod IP; a listener bound solely to `127.0.0.1` will miss those requests. Bind an internal port on the Pod interface, exclude it from public Services, and restrict access via `NetworkPolicy` or firewalls.

### 2.2. Checking Application Readiness Directly

Applications should expose a dedicated readiness endpoint, such as `/readyz`. It can verify:

- HTTP listener is active.
- Application config is loaded.
- Mandatory connection pools are ready.
- Essential dependencies for served requests are reachable.
- The app is not draining or shutting down.

If an app uses a database only for non-essential features, weigh the policy carefully. Tying readiness to that database can pull the entire app from traffic during database blips, even for routes that need no database. Readiness should reflect ability to serve assigned traffic, not optional dependencies.

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"ready"}
~~~

When unready, return a failure status such as 503:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"status":"starting"}
~~~

Never return 200 merely because the process opened a port. When readiness checks dependencies, use short timeouts, cap check rates, and ensure probes do not overload dependencies.

### 2.3. End-to-End Checks

An external synthetic check hits the real hostname across DNS, TLS, Nginx, and backends. It confirms real user flows yet must never serve as a container liveness probe.

Example:

~~~bash
curl -fsS https://app.example.com/health/synthetic
~~~

Synthetic endpoints should test representative, controlled behavior. Never execute real transactions, send emails, place orders, or mutate persistent records on every probe. Use read-only requests or safe test transactions that clean up cleanly.

If a synthetic check fails, investigate DNS, certificates, load balancers, Nginx, backends, or dependencies. It reveals users may be affected without automatically pinpointing the failing layer.

## 3. How Does Nginx Handle Unready Backends?

Nginx does not automatically know an app finished starting simply because an upstream exists in configuration. If the backend is not listening or refuses connections, Nginx returns 502. If the backend accepts connections yet fails to respond in time, Nginx returns 504.

Distinguish **application health checks** from **upstream peer selection mechanisms**.

### 3.1. Passive Health Checks in NGINX Open Source

NGINX Open Source tracks errors encountered during live traffic and temporarily marks peers unavailable using `max_fails` and `fail_timeout`.

Example:

~~~nginx
upstream app_backend {
    server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
}

server {
    listen 8080;
    server_name app.internal;

    location / {
        proxy_pass http://app_backend;
        proxy_connect_timeout 2s;
        proxy_read_timeout 15s;
        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
    }
}
~~~

- `max_fails=2` defines unsuccessful attempts within `fail_timeout` before marking a peer unavailable.
- `fail_timeout=10s` sets both the error-counting window and the duration the peer stays marked unavailable after crossing the threshold.
- `proxy_next_upstream` lists conditions allowing Nginx to try another peer.
- `proxy_next_upstream_tries` limits total peer attempts.

Values are examples; tune to backend latencies and behavior. Defaults are typically `max_fails=1` and `fail_timeout=10s`. If an upstream group has only a single server, `max_fails` and `fail_timeout` have no effect removing that peer from the group.

This is **passive health checking**: Nginx learns from failures in real traffic. It does not probe backends proactively before routing requests. When a backend restarts, initial requests may fail before peer state updates.

Exercise caution with retries. By default, Nginx does not retry non-idempotent requests like `POST` once sent upstream, unless explicitly allowed via `non_idempotent`. Never enable blind retries because the backend may have processed the action while the response dropped; retrying can cause duplicate transactions.

### 3.2. Active Health Checks in NGINX Plus

NGINX Plus supports active health checks via the `health_check` directive in the proper context. Nginx sends periodic probe requests to peers and marks them unhealthy based on probe results.

Illustrative example:

~~~nginx
upstream app_backend {
    zone app_backend 64k;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

server {
    listen 8080;

    location / {
        proxy_pass http://app_backend;
        health_check uri=/readyz interval=5s fails=2 passes=2;
    }
}
~~~

This example targets NGINX Plus; the `health_check` directive is absent in standard NGINX Open Source. Check syntax and supported parameters for your NGINX Plus version. Backend `/readyz` must reflect genuine readiness without side effects.

Active health checks catch dead peers even with zero client traffic. Still, choose appropriate timeouts, intervals, and fail/pass thresholds. Overly frequent probes add load; overly sparse probes delay detection. A health endpoint returning 200 without verifying serving conditions creates false positives.

### 3.3. Health Checks Do Not Replace Orchestrator Readiness

NGINX Plus can mark an upstream peer unhealthy, yet that does not update Pod or container status in Kubernetes. Conversely, Kubernetes readiness pulls Pods from Service endpoints while Nginx using static peer lists or cached DNS might still target stale addresses.

Establish a single source of truth for service discovery:

- Kubernetes Service/DNS or endpoint discovery.
- Dynamic DNS with a matching resolver.
- Peer lists updated via a control plane.
- NGINX Plus API or upstream management system.
- External load balancers with dedicated health checks.

Avoid managing peer lists independently across out-of-sync layers. Verify DNS TTLs, DNS cache durations, and how your Nginx version updates upstream addresses.

## 4. Startup Ordering on systemd Hosts

On Linux hosts, `systemd` can coordinate the application service and Nginx. However, understand that **startup order** differs from **application readiness**.

### 4.1. After and Wants Are Not Health Checks

Example drop-in for Nginx:

~~~ini
[Unit]
Wants=network-online.target app.service
After=network-online.target app.service
~~~

- `Wants=` asks `systemd` to pull listed units into the startup transaction.
- `After=` orders startup: Nginx starts after listed units finish their start jobs.
- `network-online.target` only helps when a matching wait-online service is enabled and configured properly.

If the app service uses `Type=simple`, `systemd` considers it started immediately once the process forks. This does not prove the app opened listeners or connected to databases. If the app supports `Type=notify` and sends `READY=1` via `sd_notify` upon finishing initialization, `systemd` knows when the app is genuinely ready.

Example app service supporting notify:

~~~ini
[Unit]
Description=Application backend
After=network.target

[Service]
Type=notify
NotifyAccess=main
ExecStart=/opt/app/bin/server
TimeoutStartSec=120
Restart=on-failure

[Install]
WantedBy=multi-user.target
~~~

The application must actually emit `READY=1`; declaring `Type=notify` without sending notifications prevents the service from completing startup properly.

### 4.2. When to Use Requires?

If Nginx is meaningful only while the local app service runs, you can configure:

~~~ini
[Unit]
Requires=app.service
After=app.service
~~~

`Requires=` creates a stronger dependency than `Wants=`. It prevents Nginx from starting if `app.service` fails activation and couples their stop/restart lifecycles more tightly. Use it only when that policy is desired.

If Nginx must start to serve static assets, health endpoints, or maintenance pages while the backend is down, avoid hard dependencies blocking Nginx startup. Let Nginx start independently and manage overall service readiness at the load balancer or monitoring layer.

### 4.3. Inspect Units and Actual Ordering

Useful commands:

~~~bash
systemctl cat nginx
systemctl cat app.service
systemctl show nginx -p After -p Wants -p Requires
systemctl status nginx app.service
journalctl -u nginx -u app.service -b
~~~

`systemctl cat` displays main units and drop-ins. `systemctl show` reveals loaded dependencies. `journalctl` lets you compare startup timestamps across both services.

Never use `sleep 30` as a readiness check. Fixed sleeps are too short under load and needlessly slow when apps start fast. To wait for readiness, use `Type=notify`, a bounded readiness gate with timeout, or have the load balancer admit traffic only after probes pass.

## 5. Startup Ordering with Docker Compose

Docker Compose uses `healthcheck` to determine service health and long-form `depends_on` with `condition: service_healthy` to wait until dependencies turn healthy before launching dependent services.

Example:

~~~yaml
services:
  app:
    image: example/app:1.4.0
    expose:
      - "8080"
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8080/readyz"]
      interval: 5s
      timeout: 2s
      retries: 12
      start_period: 20s

  nginx:
    image: nginx:stable
    ports:
      - "80:80"
    depends_on:
      app:
        condition: service_healthy
~~~

In this example:

- The health check executes inside the `app` container targeting its own loopback.
- Compose waits for `app` to become healthy before launching the dependent Nginx container.
- Nginx proxies to `app:8080` via Compose network DNS/service name.

`curl` must exist inside the app image. Minimal images lacking `curl` should use available health tools or a tiny dedicated binary. Do not assume host tools exist inside containers.

Short-form `depends_on` governs only container startup order, not readiness. `condition: service_healthy` requires a declared `healthcheck` and support in your Compose version. Do not assume other modes like Swarm stacks behave identically to Docker Compose.

Startup checks in Compose do not replace ongoing supervision. If `app` turns unhealthy after Nginx is running, Nginx continues receiving requests and returning upstream errors. Add monitoring, suitable restart policies, and service-level readiness/load balancing.

## 6. Readiness and Liveness in Kubernetes

Kubernetes provides three container probe types:

- `startupProbe`: allows slow applications time to initialize.
- `readinessProbe`: controls whether a container/Pod receives traffic via Services.
- `livenessProbe`: determines whether a container needs restarting.

### 6.1. Example Pod with Nginx Sidecar and Application

The following Pod runs Nginx and the application as two containers. Nginx proxies to the app over loopback since both share the Pod's network namespace.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-with-nginx
  labels:
    app: app-with-nginx
spec:
  containers:
    - name: nginx
      image: nginx:stable
      ports:
        - name: http
          containerPort: 80
        - name: probe
          containerPort: 8081
      readinessProbe:
        httpGet:
          path: /nginx-ready
          port: probe
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 2
      livenessProbe:
        httpGet:
          path: /nginx-live
          port: probe
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3

    - name: app
      image: example/app:1.4.0
      ports:
        - name: app-http
          containerPort: 8080
      startupProbe:
        httpGet:
          path: /startupz
          port: app-http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 24
      readinessProbe:
        httpGet:
          path: /readyz
          port: app-http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 2
        successThreshold: 2
      livenessProbe:
        httpGet:
          path: /livez
          port: app-http
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
~~~

In this configuration:

- Nginx readiness tests only its internal listener and response capability.
- The app startup probe grants roughly 120 seconds per period and failure threshold, excluding scheduling/other timeouts.
- App readiness checks whether the app can serve traffic.
- App liveness checks only whether the process remains alive.

A Pod becomes Ready only when all required containers in the Pod are Ready. While `app` is unready, Services omit the Pod from traffic endpoints. Nginx's liveness stays green while `app` initializes, avoiding needless Nginx restarts.

### 6.2. Probe Listeners Must Be Reachable by kubelet

Kubernetes HTTP probes target the Pod IP and declared port. If the Nginx health listener binds only `127.0.0.1:8081`, `kubelet` generally cannot reach it via the Pod IP.

Example probe server block:

~~~nginx
server {
    listen 8081;
    server_name _;

    location = /nginx-live {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location = /nginx-ready {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        return 404;
    }
}
~~~

Port 8081 need not be exposed on public Kubernetes Services. Restrict access via `NetworkPolicy` aligned with your cluster's probe sources. Never assume `kubelet` HTTP probes originate from `127.0.0.1`.

Exec probes running inside containers can call loopback, yet require suitable tools inside the image. Choose HTTP vs. exec probes based on image contents, networking, and security policy.

### 6.3. Designing Probe Thresholds and Timings

Common fields:

| Field | Meaning |
|---|---|
| `initialDelaySeconds` | Wait before first probe when no startup probe exists |
| `periodSeconds` | Interval between probes |
| `timeoutSeconds` | Max wait per probe attempt |
| `failureThreshold` | Consecutive failures before marking probe failed |
| `successThreshold` | Consecutive successes to recover; readiness may use values > 1 |

When a `startupProbe` is present, liveness and readiness probes stay paused until startup succeeds. Approximate startup budget equals `failureThreshold * periodSeconds`; actual start timing and probe timeouts also affect total duration.

Pick values from observed startup data:

- Keep `periodSeconds` reasonable if health checks consume resources.
- Set `timeoutSeconds` above normal response times without making it indefinite.
- Set `failureThreshold` tolerant of brief jitter while still detecting outages promptly.
- Setting readiness `successThreshold` > 1 avoids re-admitting flaky instances on a single transient success.
- Ensure the startup budget covers cold starts, data loading, and normal recovery.

Liveness and startup probes typically use `successThreshold: 1`; readiness can be stricter. Never copy thresholds blindly from unrelated apps with different startup profiles.

## 7. Preventing Cascading Failures from Health Checks

### 7.1. Do Not Put Every Dependency in Liveness

Suppose Nginx and the app are running, while the database temporarily stops responding. If app liveness checks the database and fails, Kubernetes repeatedly restarts the app. Concurrent restarts across replicas wipe connection pools, spike startup load, and hinder database recovery.

Separate responsibilities:

- **Liveness:** confirms the process can keep running.
- **Readiness:** checks essential conditions to receive traffic.
- **Dependency monitoring:** tracks databases, queues, caches, and external APIs independently.
- **Synthetic checks:** validate full user paths across layers.

If the database is mandatory for every request, readiness may reflect it. When dependencies flap, use timeouts and circuit breakers in the application to shed load instead of restarting endlessly.

### 7.2. Do Not Let Probes Generate Heavy Load

Health endpoints must avoid heavy queries, fan-out calls, or full dataset loads. At high probe frequencies across many replicas, expensive checks become a major load source.

Good designs typically:

- Check local listeners or lightweight internal state.
- Check critical dependencies using minimal operations and short timeouts.
- Cache dependency check results briefly when appropriate.
- Keep deep diagnostic checks separate from restart-triggering probes.
- Suppress access logs on high-frequency probes if unneeded, while retaining metrics or dedicated logs for probe observability.

### 7.3. Avoid Dependency Loops

Some designs introduce circular dependencies:

1. Nginx readiness calls `/readyz` through Nginx itself.
2. `/readyz` proxies to the backend.
3. Backend readiness queries an endpoint routed through Nginx.
4. Probes pass only when every component already passes, deadlocking startup.

Always probe each layer's endpoint directly. Nginx probes test Nginx; app probes test the app; synthetic checks test the full chain. Never use a public proxied route as liveness for all containers.

## 8. What Happens When Apps Start Slowly or Backends Disconnect?

| Scenario | Liveness | Readiness | Appropriate Action |
|---|---|---|---|
| App performing initial data load | Deferred until startup probe passes | Unready | Grant adequate startup budget; withhold traffic |
| App process running yet mandatory DB unavailable | Usually still passes if process healthy | May fail per serving policy | Remove instance from traffic; monitor DB separately |
| One upstream peer fails while others stay healthy | Nginx stays alive | Nginx may stay ready | Mark failed peer down and keep serving via healthy peers |
| All backends fail | Nginx may stay alive | May need to pull Nginx from traffic if critical routes fail | Alert on upstreams; tie readiness to service policy |
| Nginx worker hangs | May fail | Fails | Restart or recover Nginx via supervisor |
| Bad new config rejected on reload | Old process may stay alive | Static endpoint may still succeed | Pipeline must check config/release; do not rely solely on probes |
| External clients blocked by DNS or LB fault | Internal probes may pass | Internal probes may pass | Synthetic checks and external-layer monitoring |

One critical detail: Nginx can reject a bad config reload while continuing to serve the old config. Static liveness and readiness endpoints will still return 200. To confirm the intended release is active, pipelines must verify `nginx -t`, reload outcomes, release markers, or deployment metadata beyond simple probes.

### 8.1. When All Upstreams Are Unready

If Nginx starts before the app, requests arriving while the backend is not yet listening receive 502. Mitigate this by:

- Withholding Nginx from load balancers until app readiness passes.
- Having apps expose accurate readiness endpoints.
- Using upstream service discovery instead of hardcoding volatile addresses.
- Using active health checks when your edition supports them and proactive detection is needed.
- Serving controlled maintenance pages or responses on key routes.
- Setting sensible timeouts so requests do not hang when backends are down.

Never configure `proxy_next_upstream` for unbounded retries. Keep retries bounded and respect request idempotency.

## 9. Controlled Startup and Shutdown Sequences

A typical startup sequence:

1. OS initializes required networking and mounts.
2. Secrets/certificates and configs are provisioned.
3. Application starts and completes initialization.
4. Application reports readiness success.
5. Nginx starts or is permitted to receive traffic.
6. Load balancer/orchestrator admits the instance to the pool.
7. Monitoring tracks errors, latency, and dependencies.

When Nginx runs independently in front of multiple backends, Nginx may start first while remaining outside traffic pools until required readiness gates pass.

### 9.1. Shutdown and Connection Draining

During deployments or stops, ordering matters too:

1. Mark the instance unavailable for new traffic via readiness or load balancer control plane.
2. Wait for load balancers to stop sending new requests and drain connections per timeout.
3. Send graceful shutdown/reload signals to Nginx.
4. Let workers finish in-flight requests within the shutdown deadline.
5. Stop the application after Nginx no longer needs the backend for active requests.
6. Confirm processes exited cleanly with no unexpected severed requests.

Nginx supports graceful worker shutdown upon receiving proper signals; drain durations must align with load balancer, client, and app timeouts. For WebSockets or long-lived streams, draining needs tailored policies because connections do not finish as rapidly as standard HTTP requests.

### 9.2. Timeouts Must Align Across Layers

For example, if the load balancer cuts connections at 30s while the app needs 60s to finish a request, clients lose responses despite backend progress. If the orchestrator waits only 5s before killing the container, draining workers get terminated early.

Timeout alignment table:

| Layer | Parameters to Check |
|---|---|
| Client | Request timeout, retry policy |
| External load balancer | Idle timeout, connection draining |
| Nginx | `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout`, graceful shutdown |
| Application | Request deadline, shutdown grace period |
| Orchestrator | `terminationGracePeriodSeconds`, readiness transition |

Order timeouts according to max allowed processing time and protocol behavior. Avoid blindly cranking up every timeout, which holds connections and resources open too long.

## 10. Troubleshooting Readiness, Liveness, and Startup Issues

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Container restarts continuously on DB outage | Liveness depends on DB | Decouple liveness from dependencies and inspect probe events |
| Pod Running yet not Ready | App readiness failing or sidecar container unready | Check individual container conditions and readiness endpoints |
| Nginx returns 502 right after boot | Backend not listening yet or service discovery stale | Check app startup, DNS, upstreams, and error logs |
| Nginx liveness passes yet API fails | Probe only checks static Nginx response | Check app readiness and synthetic routes separately |
| Kubernetes probe times out | Listener bound wrong interface, wrong port/path, or slow endpoint | Curl from Pod IP and inspect probe events |
| Compose starts Nginx before app | Short-form `depends_on` or app missing healthcheck | Use `condition: service_healthy` and verify Compose version |
| `systemd` `After=` still hits unready app | App uses `Type=simple` and hasn't finished startup | Switch to `Type=notify` or add bounded readiness gate |
| NGINX Plus marks healthy peer down | Wrong health URI, short timeout, or overly sensitive threshold | Check API peer state, health check logs, and endpoint |
| NGINX OSS keeps hitting failed backend | Passive check hasn't hit threshold or single-peer upstream | Check `max_fails`, `fail_timeout`, and single-server upstream behavior |
| Reload failed yet readiness stays 200 | Probe only checks process; old workers still serving | Check `nginx -t`, reload outcome, and release ID |

### 10.1. Diagnostic Commands

Check Nginx:

~~~bash
sudo nginx -t
sudo systemctl status nginx
sudo journalctl -u nginx -b --no-pager
curl -i http://127.0.0.1:8081/nginx-live
curl -i http://127.0.0.1:8081/nginx-ready
~~~

Check backend directly from host:

~~~bash
curl -i --max-time 2 http://127.0.0.1:8080/readyz
~~~

Substitute real addresses and ports. If backends run in containers, test from the matching network namespace; host loopback is not necessarily container loopback.

Check Kubernetes:

~~~bash
kubectl get pods
kubectl describe pod app-with-nginx
kubectl get endpointslices
kubectl logs app-with-nginx -c nginx
kubectl logs app-with-nginx -c app
~~~

`describe pod` reveals probe events, container statuses, and restart reasons. `EndpointSlice` shows which Pods are selected by Services. If a Pod is Running yet unready, inspect readiness per container and its endpoints.

Check Docker Compose:

~~~bash
docker compose ps
docker inspect --format '{{json .State.Health}}' CONTAINER_NAME
docker compose logs app nginx
~~~

Replace `CONTAINER_NAME` with the actual container name. Inspect app health status and logs before investigating Nginx.

## 11. Practice Lab: Coordinating Proxy and App Startup Ordering

**Scenario:** A host runs an Nginx reverse proxy and a web application. The app needs time at startup to load configs and initialize connection pools. During that window, Nginx must not be placed into the load balancer as ready. When the app experiences transient errors, Nginx must not be restarted repeatedly.

**Steps:**

1. Decide which processes need liveness, which components need readiness, and how long app startup takes.
2. Implement `/livez` in the app checking only process health.
3. Implement `/readyz` checking minimal traffic-serving conditions; return 503 when unready.
4. Configure Nginx with an internal probe listener exposing `/nginx-live` and `/nginx-ready`, excluded from public Services.
5. Configure the upstream pointing to the app; set timeouts, passive failures, and idempotent-safe retries.
6. If using `systemd`, configure `After`, `Wants`, `Requires`, and `Type` for the app service. Use `Type=notify` only if the app genuinely emits `READY=1`.
7. If using Docker Compose, configure an app `healthcheck` and `depends_on.condition: service_healthy` on Nginx.
8. If using Kubernetes, configure separate `startupProbe`, `readinessProbe`, and `livenessProbe`; confirm probes reach the right interface and port.
9. Start Nginx before the app is ready in staging; observe 502s and confirm the load balancer holds user traffic off the instance.
10. Let the app finish startup; confirm readiness passes and the instance enters the pool.
11. Temporarily stop the test database or backend; verify liveness keeps passing while the process is alive, whereas readiness reflects serving policy.
12. Restore the dependency; verify readiness recovers and traffic resumes normally.
13. Stop or restart the app controllably; verify how Nginx handles active connections, logs, and draining.
14. Document chosen probe intervals, timeouts, failure thresholds, startup budgets, and readiness criteria.

Example internal Nginx probe endpoints:

~~~nginx
server {
    listen 8081;
    server_name _;

    location = /nginx-live {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location = /nginx-ready {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }
}
~~~

Example upstream configuration for two backends:

~~~nginx
upstream app_backend {
    server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
}

server {
    listen 80;
    server_name app.example.com;

    location / {
        proxy_pass http://app_backend;
        proxy_connect_timeout 2s;
        proxy_read_timeout 15s;
        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
    }
}
~~~

Both configs are examples. In Kubernetes, probe listeners must bind an address reachable by `kubelet`; on standalone hosts, loopback often suffices. Readiness design must match your architecture—never treat a static 200 from Nginx as proof backends are ready.

**Completion criteria:**

- Can distinguish startup, liveness, and readiness.
- Created dedicated endpoints for Nginx and the application.
- Can explain why liveness should not depend on all backends.
- Configured appropriate startup ordering for `systemd` or Compose/Kubernetes.
- Can explain the difference between ordering and readiness.
- Can distinguish NGINX Open Source passive health checks from NGINX Plus active health checks.
- Chose timeouts and probe thresholds from real startup timings.
- Verified behavior when backends are unready and upon dependency recovery.
- Prepared a drain and shutdown plan to avoid severing requests.

## 12. Self-Check Questions

1. How does liveness differ from readiness in the action the system takes when a probe fails?
2. Why is a startup probe useful for slow-starting applications?
3. Why should Nginx liveness not fail solely because a backend temporarily disconnects?
4. What conditions should an application readiness endpoint check?
5. Why does a static 200 response from Nginx not prove backends are ready?
6. Does `After=` in `systemd` guarantee an app is ready to serve requests?
7. What requirement must an app meet for `Type=notify` to signal startup completion to `systemd`?
8. How does short-form `depends_on` in Docker Compose differ from `condition: service_healthy`?
9. How does Kubernetes handle Pod traffic when readiness fails?
10. How do NGINX Open Source passive health checks detect failed peers?
11. Why can retrying `POST` requests cause duplicate side effects?
12. When should synthetic end-to-end checks be used instead of liveness probes?
13. Why must readiness, connection draining, and termination grace periods be coordinated during shutdown?

Readiness, liveness, and startup describe three distinct states of a service. Check each layer for its true purpose so Nginx stays up during transient backend blips, applications receive traffic only when genuinely ready, and orchestrators restart processes only when unrecoverable. Combine health endpoints, startup ordering, upstream failure handling, and connection draining to deploy proxies and applications in a controlled manner.
