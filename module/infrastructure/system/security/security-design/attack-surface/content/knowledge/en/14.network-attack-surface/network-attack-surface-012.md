# Health Endpoint

A health endpoint checks the status of an application or service so load balancers, orchestrators, monitoring systems, or operational platforms know whether an instance is starting, alive, and ready to serve traffic. Common endpoints include liveness, readiness, and startup probes. Some systems also expose dependency health or diagnostic endpoints for incident troubleshooting.

These endpoints appear simple because they often return only a status like healthy or unhealthy. However, they sit on the boundary between applications and operational infrastructure. Poorly designed health checks can leak internal information, overload dependencies, trigger cascading restarts, skew load balancer states, or create uncontrolled access paths into systems.

In network attack surface management, health endpoints must be inventoried as distinct entry points: who can call them, from which networks, which components they inspect, what data they return, whether requests cause side effects, and how infrastructure reacts when checks fail. Even internal-only endpoints require controls because internal networks can be compromised or misconfigured.

This lesson covers distinguishing liveness, readiness, and startup; designing bounded dependency checks; protecting endpoints from unauthorized access and information disclosure; integrating with Kubernetes, load balancers, and monitoring; handling graceful shutdown; testing failure behaviors; and maintaining health endpoints in the attack surface inventory.

## Learning Objectives

After this lesson, you can:

- Explain the role of health endpoints in operations and the network attack surface.
- Distinguish liveness, readiness, startup, dependency health, and diagnostic endpoints.
- Select appropriate signals for each type of health check.
- Prevent liveness from depending on databases or external services that trigger cascading restarts.
- Restrict response payloads so topologies, secrets, or sensitive details are not disclosed.
- Control network exposure, authentication, authorization, and rate limits.
- Configure reasonable timeouts, thresholds, intervals, and failure behaviors.
- Integrate health checks with Kubernetes, load balancers, and monitoring.
- Design dependency checks with caching, concurrency limits, and timeouts.
- Handle startup, readiness transitions, and graceful shutdown.
- Test health endpoints in authorized environments and track changes.

## 1. Health endpoints in service architecture

Health endpoints provide status signals to components outside the application. Callers are typically kubelet, container platforms, load balancers, service discovery, synthetic monitors, or monitoring systems.

A well-designed health endpoint answers a single specific operational question. It should never become a catch-all API dumping every internal detail of the system.

Reference flow:

~~~mermaid
flowchart LR
    O[Orchestrator / kubelet] -->|Probe| H[Health endpoint]
    L[Load balancer] -->|Readiness check| H
    M[Monitoring] -->|Status check| H
    H --> A[Application state]
    H --> D[Selected dependency signals]
    O -->|Restart or keep running| P[Pod / process lifecycle]
    L -->|Route or stop traffic| S[Service endpoints]
~~~

Health checks directly govern infrastructure behavior. A failing response can cause load balancers to pull instances out of rotation, orchestrators to restart containers, or alerting systems to trigger incidents. Therefore, status definitions and failure behaviors must be designed together.

### 1.1. Endpoint types and purposes

| Type | Primary question | Common failure behavior |
|---|---|---|
| Liveness | Is the process still running and able to continue? | Orchestrator may restart the instance |
| Readiness | Can this instance accept business requests right now? | Load balancer/orchestrator stops routing traffic to the instance |
| Startup | Has the application completed initialization? | Other probes may be deferred; startup failure can trigger restart |
| Dependency health | Are selected dependencies meeting requirements? | Displays component status or influences readiness per policy |
| Diagnostic | Why is the system experiencing trouble? | Used for troubleshooting with restricted access |
| Synthetic check | Do critical user flows work from an external perspective? | Triggers alerts or coordinates failover by design |

Avoid collapsing all of these into a single endpoint when callers have different needs and privileges. Liveness should remain simple and stable; diagnostics may contain sensitive detail and require tighter protection.

## 2. Liveness probes

Liveness answers whether a process remains healthy enough to continue its lifecycle or has entered an unrecoverable state. In Kubernetes, consecutive liveness probe failures beyond the threshold cause kubelet to restart the container.

### 2.1. Appropriate signals

Liveness may check:

- The HTTP server still handles health requests.
- Event loops or runtimes are not completely hung.
- Primary workers remain active.
- The application is not in a known deadlock state.
- Essential internal process components still respond.

Liveness does not need to prove every dependency is healthy. An application can remain alive even if a database briefly drops connections; restarting every instance does not fix the database and can worsen the outage.

### 2.2. Avoiding dependency cascades

If liveness queries databases, caches, message brokers, and external APIs, a dependency outage can mark every instance dead simultaneously. The orchestrator restarts instances, spiking new connections, startup load, and pressure on the struggling dependency.

Example scenario:

1. Database becomes overloaded.
2. Every pod's liveness probe queries the database.
3. Probes time out or error.
4. Orchestrator restarts multiple pods.
5. Restarting pods open new connections and run warm-up queries.
6. Database bears heavier load and recovery takes longer.

Liveness should reflect the process's ability to self-recover. Dependency health belongs in readiness or a dedicated status endpoint, depending on how requests rely on those dependencies.

### 2.3. Liveness is not a security check

A passing liveness response does not prove the application is secure, data is consistent, or all requests will succeed. It is strictly a signal for instance lifecycle decisions. Never use a passing liveness check as justification to skip authorization, validation, or operational controls.

## 3. Readiness probes

Readiness answers whether an instance can accept business traffic at the current moment. An unready instance may still be running normally while finishing startup, draining for shutdown, or lacking a mandatory dependency.

### 3.1. Appropriate signals

Readiness may check:

- HTTP listeners and internal routing are ready.
- Required configuration has loaded and validated.
- Connection pools can serve requests.
- Essential dependencies respond or match supported degraded modes.
- The application has not begun graceful shutdown.
- Workers or consumers have reached the required ready state.

Include a dependency in readiness only if requests routed to the instance truly cannot succeed when that dependency fails. An API reading an optional cache can fall back to the database; a payment API may not be ready if its payment provider or ledger store is down.

### 3.2. Readiness does not require every feature to be healthy

An application may have degraded secondary features while still serving core functionality. If global readiness is overly strict, a non-critical dependency failure can pull every instance out of load balancers.

Split readiness by workload or service boundary where helpful. For example, read APIs and payment-processing workers can check different dependency sets. Overall status should reflect the actual traffic the instance serves rather than a flat checklist of all dependencies.

### 3.3. Readiness state transitions

Readiness should define explicit states:

- Starting: initialization incomplete.
- Ready: able to accept traffic.
- Not ready: temporarily unable to accept traffic.
- Draining: shutting down and refusing new requests.
- Degraded: non-essential functions impaired while serving partial traffic, if supported by architecture.

Define state transition semantics and propagation delays across the application, orchestrator, service discovery, and load balancers. When readiness flips to false, in-flight traffic may still be running; applications must finish active requests per shutdown policy.

## 4. Startup probes

Startup probes verify whether an application has finished initializing. In Kubernetes, configuring a startup probe defers liveness and readiness probes until the startup probe succeeds.

Startup checks help applications with slow boot times, internal migrations, schema loading, or warm-up phases. They prevent liveness from firing prematurely and restarting processes before startup finishes.

Startup probes should:

- Allow sufficient time budgets for normal startup.
- Avoid waiting indefinitely on external tasks.
- Distinguish slow startup from unrecoverable failures.
- Never return config details or secrets in responses.
- Configure appropriate timeouts and failure thresholds.
- Be tested under cold starts, high load, and slow dependencies.

Never run migrations or cause side effects on every startup probe invocation. Startup tasks need separate, idempotent, coordinated mechanisms.

## 5. Dependency health

Dependency health reflects the state of external components an application relies on, such as databases, caches, message brokers, identity providers, object storage, or third-party APIs.

### 5.1. Classifying dependencies

| Dependency type | Examples | Evaluation question |
|---|---|---|
| Critical synchronous | Database required for all write requests | Can requests succeed if the dependency fails? |
| Critical asynchronous | Message broker for required events | Can it queue locally, retry, or degrade safely? |
| Optional | Cache or recommendation service | Is there a safe fallback? |
| External provider | Payment, email, identity API | Are timeouts, circuit breakers, and alternate flows present? |
| Control plane | Config service, secret manager | Can the app continue running with current config? |

### 5.2. Choosing how to check status

Dependencies can be assessed in several ways:

- TCP or TLS connection establishment.
- Application protocol returning a valid response.
- Lightweight read-only query completing.
- Connection pool able to allocate connections.
- Circuit breaker state (open or closed).
- Consumer lag or queue depth within operational thresholds.

A successful TCP connect does not prove business operations work. Conversely, deep test queries create load. Pick the lightest check sufficient to answer the operational question.

### 5.3. Do not turn health checks into load tests

Probes execute repeatedly across many instances and callers. If each probe runs heavy queries, scans queues, or fans out across external services, health checking itself can generate substantial load.

Limit checked dependencies, execution times, frequencies, concurrency, and response sizes. Avoid unbounded fan-out health checks.

## 6. Diagnostic endpoints

Diagnostic endpoints expose deeper operational detail for troubleshooting, such as dependency status, versions, queue lag, connection pools, cache state, or subsystem errors. These carry far higher information-disclosure risk than liveness/readiness probes.

Information to withhold from public access includes:

- Hostnames, internal IPs, ports, and topologies.
- Database names, schemas, queues/topics, and buckets.
- Usernames, service accounts, or tenants.
- Secrets, tokens, connection strings, or certificate details.
- Stack traces, exception messages, and filesystem paths.
- Feature flag settings or sensitive deployment metadata.
- Exact versions of potentially vulnerable components when unnecessary.

Separate minimal probe responses from detailed diagnostics. Diagnostics must be reachable solely from management networks or authorized observability systems with authentication, authorization, and auditing.

### 6.1. Tiered response detail

Minimal probe response example:

~~~json
{
  "status": "ok"
}
~~~

Internal diagnostic response example:

~~~json
{
  "status": "degraded",
  "components": {
    "database": "ok",
    "message_broker": "timeout",
    "cache": "ok"
  },
  "checked_at": "2026-11-28T10:00:00Z",
  "correlation_id": "health-7f31"
}
~~~

This structure is illustrative only. Even internal responses should omit hostnames, connection strings, exception details, and secrets. Return stable component codes and high-level statuses; obtain deep troubleshooting data via access-controlled logs and traces.

## 7. Response design and HTTP semantics

Health endpoints require stable contracts so callers interpret them reliably.

### 7.1. HTTP status codes

Typically:

- `200 OK`: check passed per endpoint criteria.
- `503 Service Unavailable`: instance not ready or mandatory component unavailable.
- `500 Internal Server Error`: endpoint processing error; avoid using interchangeably for normal "not ready" states.
- `404 Not Found`: path absent or endpoint not exposed on that listener.
- `401/403`: caller unauthenticated/unauthorized on protected endpoints.

Align status codes with probe tooling. Some load balancers allow custom matchers; never assume every tool treats only `200` as healthy or handles `3xx` identically.

### 7.2. Minimal bodies

Liveness/readiness bodies normally require only a status or short code. Avoid returning stack traces, exception text, dependency URLs, IPs, hostnames, or configuration data.

Never report "healthy" before authorization or traffic readiness is complete. Conversely, avoid failing readiness for trivial optional dependencies.

### 7.3. Caching and response headers

Health responses should reflect live or current cached dependency status per contract. Use `Cache-Control: no-store` to prevent intermediaries from serving stale responses. When caching dependency checks internally, distinguish internal status caching from HTTP response caching.

Never allow CDNs or shared proxies to cache one instance's readiness response and serve it for another instance. Verify headers and routing end-to-end.

## 8. Protecting network exposure

Health endpoints must be callable by kubelet, load balancers, or monitoring agents. That does not mean they belong on the public Internet.

### 8.1. Access segmentation

- Bind health listeners to internal interfaces or internal network paths where architecture permits.
- Restrict source networks/security groups/firewall rules to exact callers.
- Separate health listeners from public application ingress where needed.
- Never expose diagnostic ports to the Internet.
- Enforce Kubernetes NetworkPolicies or equivalents restricting access to necessary components.
- Review service types, ingresses, gateways, and load balancer rules.
- Never rely on private IPs alone as authentication.

### 8.2. Authentication and authorization

Orchestrator-called liveness/readiness probes may require lightweight mechanisms supported by the platform. When probe endpoints lack authentication, minimize response bodies and tightly restrict network sources. Diagnostic endpoints require stronger authentication and distinct permissions.

Options include:

- mTLS between monitoring agents and diagnostic services.
- Workload identities or tokens dedicated to monitoring.
- Internal reverse proxies authenticating callers.
- Network policies paired with minimal responses.
- Dedicated read-only health diagnostic roles.

Never share an admin credential for probes. Never allow health endpoints to execute admin actions like restarts, cache flushes, or config edits.

### 8.3. Host headers and request routing

If health checks route based on `Host` or forwarded headers, never trust arbitrary client values. Configure explicit allowed hosts and trust proxy headers solely from verified proxies.

Health endpoints must never redirect to request-supplied URLs. Dynamic redirects or callbacks can introduce SSRF or trick probes into checking unintended hosts.

## 9. Safe dependency checks

Health checks can cause harm if they query unbounded dependencies or accept targets from callers.

Principles:

- Define checked dependencies strictly in trusted configuration.
- Never accept arbitrary hostnames, URLs, IPs, or ports via query parameters.
- Enforce short, explicit timeouts.
- Cap retries; probes generally should not perform deep retries.
- Cap concurrency and use single-flight or status caching where appropriate.
- Never scan ports or call multiple endpoints just to verify health.
- Never transmit credentials to hosts outside allowlists.
- Never query cloud metadata services or link-local addresses during probes.
- Use circuit breakers and fallbacks to avoid fan-out when dependencies fail.
- Mask connection details in logs and responses.

If a health endpoint accepts a component parameter, allow only allowlisted component names and return high-level statuses only. Never let callers pass URLs for the endpoint to fetch, which turns health checks into SSRF proxies.

### 9.1. Caching dependency state

Dependencies can be checked asynchronously in the background with the latest status cached for rapid endpoint responses. This lowers load and prevents synchronous probes from blocking requests. Track check timestamps and status age; if data grows stale, return unknown/stale per contract.

Never let cached healthy statuses persist indefinitely. Enforce TTLs, handle refresh failures, and monitor sample age.

### 9.2. Timeouts and retry budgets

Total health check execution time must be shorter than the caller's timeout. If callers time out first, statuses get misread or probes pile up. Budget timeouts per dependency and overall.

Illustrative reference:

| Component | Illustrative timeout | Notes |
|---|---|---|
| Local process check | Very short | Makes no network dependency calls |
| Readiness dependency check | Few hundred ms up to SLO budget | Essential dependencies only |
| Diagnostic check | Can be longer, still bounded | Internal authorized callers only |
| Probe interval | Per platform and load | Avoid excessively tight polling |
| Cache TTL | Shorter than acceptable staleness | Track sample age |

Actual thresholds must reflect measured latency and deployment platforms; never copy example values blindly across apps.

## 10. Kubernetes probes

Kubernetes supports `startupProbe`, `livenessProbe`, and `readinessProbe`. Kubelet executes configured probes and updates container/pod state; readiness controls whether a pod serves as an active Service endpoint.

### 10.1. Behavioral differences

| Probe | On success | On exceeding failure threshold |
|---|---|---|
| `startupProbe` | Marks startup complete; other probes begin | Container may be restarted |
| `livenessProbe` | Container considered alive | Kubelet restarts container |
| `readinessProbe` | Pod considered ready for traffic | Pod marked not ready and removed from matching endpoint routing |

Readiness failure does not restart containers. Liveness failure can trigger restarts. Startup probes shield slow-booting apps from premature liveness checks.

### 10.2. Configuration example

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-api
spec:
  containers:
    - name: api
      image: example/api:stable
      ports:
        - name: http
          containerPort: 8080
      startupProbe:
        httpGet:
          path: /health/startup
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 36
      livenessProbe:
        httpGet:
          path: /health/live
          port: http
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
      readinessProbe:
        httpGet:
          path: /health/ready
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 2
~~~

This example shows structure only—not universal defaults. Tune `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, success/failure thresholds, and startup budgets to actual boot time, latency, and availability goals. Avoid overly frequent probes or tight timeouts causing false negatives.

### 10.3. Probe handlers and access permissions

Kubernetes HTTP probes support custom HTTP headers and schemes. Ensure kubelet can reach endpoints over actual network paths. If authentication is mandatory, review probe capabilities and protect credentials in manifests/secrets. Avoid putting tokens in headers where possible; prefer minimal endpoints on network paths restricted to kubelet or nodes.

Never open public ingress solely so kubelet can invoke probes. Distinguish container ports, Service ports, Ingresses, and node-level probe paths.

## 11. Load balancers and service discovery

Load balancers rely on health checks to decide which backends receive traffic. Service discovery pulls instances from endpoint lists when readiness changes.

Define:

- Health check protocol, path, and port.
- Success status matchers.
- Timeouts and intervals.
- Healthy/unhealthy thresholds.
- Source IPs or security groups of health checkers.
- TLS certificate validation and SNI when health checks use HTTPS.
- Behavior when all backends are unhealthy.
- Handling of open connections when a backend is removed.
- Differences between internal health checks and external synthetic checks.

A TCP-only check may report healthy even when an app fails to process requests. Deep endpoint checks may create load or false negatives. Match check depth to routing goals.

### 11.1. Health checks and fail-open/fail-closed

Some load balancers fail open when every backend marks unhealthy or apply alternate fallback rules. Read platform-specific semantics and test them. Never assume unhealthy status guarantees zero traffic.

For sensitive services, explicitly define whether requests should be rejected, failed over regionally, or routed under emergency fallback when zero backends pass health checks. Document this decision in runbooks.

## 12. Graceful shutdown and readiness draining

When an instance prepares to shut down, readiness must switch to not ready before the process exits so new traffic stops arriving. The application then finishes in-flight requests, stops consumers, and closes connections cleanly.

Reference sequence:

1. Receive shutdown signal or `preStop` event.
2. Transition internal state to draining.
3. Readiness endpoint returns not ready.
4. Service discovery/load balancers stop routing new requests.
5. Application finishes active requests within the grace period.
6. Workers stop accepting new jobs and finish or release leases per policy.
7. Close connection pools, flush telemetry, and exit process.
8. If the grace period expires, handle timeouts and cleanup per policy.

Readiness must flip early enough for infrastructure to propagate endpoint updates. A drain delay may be necessary depending on platform propagation speed, rather than guessing arbitrary fixed sleeps without measuring propagation.

Never fail liveness immediately upon draining if that causes the orchestrator to restart the process instead of letting it shut down cleanly.

## 13. Rate limiting and abuse prevention

Health endpoints are lightweight yet can be called frequently or abused to stress dependencies if performing deep checks.

Controls:

- Restrict access sources at the network layer.
- Limit request rates and concurrent requests.
- Reject caller-specified arbitrary check targets.
- Cache dependency state and cap refresh concurrency.
- Cap response sizes and execution durations.
- Avoid verbose logging on every passing probe if noisy.
- Separate monitoring traffic from user traffic.
- Alert on abnormal probe rates or unfamiliar callers.

Setting rate limits too low can trigger false orchestrator failures when multiple legitimate probes arrive simultaneously. Size limits around expected callers and intervals rather than arbitrary thresholds.

## 14. Health endpoints and sensitive information

Public endpoints can become reconnaissance channels if responses reveal component state or internal configuration. Attackers can deduce technologies, versions, hostnames, dependencies, and windows of service degradation.

Never return:

- Exact framework, database, or broker names and versions unnecessarily.
- Hostnames, private IPs, ports, and topologies.
- Database/schema/table names.
- Queue/topic/bucket names or internal service URLs.
- Credentials, tokens, keys, or certificate private material.
- Stack traces or exception messages.
- Filesystem paths, environment variables, or config dumps.
- User/tenant identifiers or business data.
- Detailed deployment metadata unnecessary for callers.

Return generic error codes and correlation IDs so operators can look up logs. Detailed diagnostics require dedicated privileges and must stay off public ingress routes.

### 14.1. Timing and side channels

Response times can inadvertently disclose slow dependencies or internal states. Keep public endpoints simple without synchronous deep checks. Never return per-dependency timing breakdowns to unauthorized callers.

## 15. Health endpoints are not comprehensive monitoring

A health endpoint checks a narrow set of conditions at one instant. It does not replace metrics, logs, traces, synthetic monitoring, alerting, or SLOs.

| Tool | Question |
|---|---|
| Health endpoint | Does this instance meet specific operational readiness criteria? |
| Metrics | How is the system performing on latency, errors, and resource usage? |
| Logs | Which events and errors occurred? |
| Traces | Which components did a request traverse and where did latency occur? |
| Synthetic monitoring | Can external users complete critical flows? |
| SLO/error budgets | How well does the service meet reliability targets over time? |

Avoid stuffing excessive logic into health endpoints to turn them into dashboards. Use dedicated telemetry for deep diagnostics with proper access control.

## 16. Health endpoints in microservices architectures

In multi-service systems, health endpoints can be queried across layers: kubelet, load balancers, service meshes, API gateways, and monitoring agents. Prevent circular dependencies.

For example, service A checks B's health; B checks C; C checks A. Under synchronous checks, one failure causes timeout cascades and deadlocks. Health endpoints should return local state or a chosen dependency set rather than recursing across the entire service graph.

Principles:

- Each service owns its own health contract.
- Never let health checks call back into callers or form circular dependencies.
- Select critical dependencies aligned with the service's function.
- Enforce total timeouts and circuit breakers.
- Avoid checking all downstreams on every probe.
- Track the full dependency graph using separate telemetry.
- Split readiness by workload where appropriate.
- Prevent an optional service from pulling the entire platform out of traffic.

## 17. Network segmentation and service meshes

Health endpoints may be probed over pod networks, node networks, service mesh sidecars, or load balancers. Each layer alters source identity, TLS termination, and request paths.

Review:

- Do NetworkPolicies or firewalls allow exact callers to reach the health port?
- Do sidecars intercept health paths or require mTLS?
- Do kubelet probes bypass the service mesh per configuration?
- Do load balancer health checkers use dedicated source IP ranges?
- Are diagnostic paths routed through public gateways?
- Do ingresses rewrite paths or redirect health requests?
- Are TLS certificates/SNI validated accurately?
- Can clients spoof proxy headers?

Never disable mTLS or network policies globally just to make probes pass. Carve narrow exceptions by identity, port, and path with documented owners and justifications.

## 18. Handling errors and unknown states

Health checks encounter timeouts, DNS errors, TLS failures, connection pool exhaustion, partial responses, and unknown states. Define deterministic outcomes for each case.

Example internal states:

- Healthy: checks succeeded.
- Unhealthy: mandatory condition failed.
- Degraded: service serves partial functionality.
- Unknown: no fresh sample available or indeterminable.
- Starting: initialization incomplete.
- Draining: refusing new requests.

Never map every exception to healthy. Nor map every dependency error to liveness failure. Map internal states to HTTP codes consistently per endpoint contract.

If a diagnostic store or monitoring backend fails, liveness must not depend on it. Avoid synchronous logging from health endpoints to failing backends if that causes the probe itself to fail.

## 19. Testing health endpoints within approved scope

Testing uses non-disruptive environments, workloads, and test callers. Never generate heavy load or intentionally crash production dependencies without separate explicit approval.

### 19.1. Endpoint contracts and responses

- Verify every endpoint has a clear purpose.
- Check status codes and response bodies against contracts.
- Verify responses omit secrets, hostnames, private IPs, and stack traces.
- Check redirects, cache headers, and content types.
- Confirm endpoints reject caller-supplied target URLs/hosts.
- Confirm internal errors do not leak details to public callers.

### 19.2. Network exposure and access control

- Confirm health ports are reachable solely from approved callers.
- Verify diagnostic endpoints enforce proper identity and roles.
- Confirm public ingresses do not route diagnostic paths.
- Verify firewalls/NetworkPolicies open only needed sources and ports.
- Confirm `Host`/forwarded headers cannot alter routing outside policy.
- Verify mTLS or workload identity matches live configuration.

### 19.3. Probe semantics

- Delay startup in a test environment and confirm `startupProbe` prevents premature restarts.
- Fail an optional dependency and confirm liveness remains passing.
- Fail a mandatory dependency and confirm readiness reflects policy.
- Confirm process deadlocks or local server failures are caught by liveness.
- Verify readiness flips to not ready during draining.
- Confirm readiness failure does not trigger unintended container restarts.
- Check false positives/negatives near timeout thresholds.

### 19.4. Timeouts, load, and cascades

- Send probes at expected frequencies and measure overhead.
- Simulate slow dependencies in test environments.
- Verify timeouts and concurrency limits enforce bounds.
- Confirm multiple instances do not create simultaneous dependency-check bursts.
- Confirm cached statuses do not stay stale indefinitely.
- Verify circuit breakers and fallbacks avoid call loops.
- Confirm rate limits do not block legitimate callers.

### 19.5. Orchestrators and load balancers

- Confirm kubelet or load balancers call the exact path/port.
- Verify success matchers and thresholds.
- Test all-backends-unhealthy behavior against fail-open/fail-closed policy.
- Confirm pods leave service endpoints when marked not ready.
- Verify graceful shutdown and connection draining.
- Confirm probes are not misdirected by redirects or caches.
- Verify service meshes/network policies do not block valid callers.

### 19.6. Stop conditions

Halt testing if probes trigger cascading restarts, drain all backends unexpectedly, overload dependencies, expose live data, or hit out-of-scope endpoints. Record environment, caller identity, endpoint, timestamp, status code, and correlation ID—never secrets or sensitive diagnostic payloads. Escalate contacts per Rules of Engagement.

## 20. Example: API service running on Kubernetes

An API service requires a database for reads/writes, a cache for acceleration, and a message broker for publishing events. Cache is optional; database is mandatory for most requests; broker is mandatory only for order creation.

Reference design:

| Endpoint | Checks | Caller | Response |
|---|---|---|---|
| `/health/startup` | Config, routes, and initialization complete | Kubelet | Minimal, 200 once started |
| `/health/live` | Process/event loop running | Kubelet | 200 when process can continue |
| `/health/ready` | API ready for current traffic; database pool ready | Kubelet/internal LB | 200 or 503 |
| `/internal/health/dependencies` | High-level database, cache, broker state | Authorized internal monitoring | Limited detail, audited |
| Metrics endpoint | Counters, latency, queue lag | Monitoring agent | No credentials or payloads |

Rules:

- Cache failure never fails liveness; app falls back or keeps readiness true if requests succeed.
- Database failure flips readiness false when core API functions cannot run.
- Broker failure flips readiness false for mandatory publishing workers; read APIs remain ready if workloads/routes are separated.
- Liveness never calls the database or broker.
- Dependency diagnostics enforce timeouts, status caching, and ignore request-supplied hosts.
- On shutdown, readiness flips false before the process stops accepting new requests.

Tune Kubernetes probe settings to startup time and SLOs. Never apply one deep-check probe uniformly across workloads.

## 21. Health endpoint control record template

The YAML below illustrates documenting health endpoints for a service. Adjust values to match actual platforms and traffic flows.

~~~yaml
health_endpoints:
  service:
    id: orders-api
    owner: platform-api-team
    environment: production
  endpoints:
    startup:
      path: /health/startup
      purpose: initialization_complete
      caller: kubelet
      response_detail: minimal
    liveness:
      path: /health/live
      purpose: process_can_continue
      checks:
        - local_runtime
      dependency_calls: forbidden
      caller: kubelet
      response_detail: minimal
    readiness:
      path: /health/ready
      purpose: accept_business_traffic
      critical_dependencies:
        - database_pool
      optional_dependencies:
        - cache
      caller:
        - kubelet
        - internal_load_balancer
      response_detail: minimal
    diagnostic:
      path: /internal/health/dependencies
      purpose: operational_diagnostics
      authentication: workload_identity
      authorization: monitoring_read_role
      network_scope: management_network
      response_detail: restricted
  network:
    public_ingress: false
    allowed_sources:
      - cluster_probe_network
      - monitoring_subnet
    tls: required_by_platform_policy
  controls:
    timeout_ms: policy_defined
    interval_seconds: policy_defined
    failure_threshold: policy_defined
    rate_limit: enabled
    dependency_cache_ttl_seconds: policy_defined
    caller_supplied_target: forbidden
    response_cache: disabled
  lifecycle:
    readiness_false_on_draining: true
    graceful_shutdown: required
    connection_drain: required
  logging:
    log_secrets: false
    log_full_diagnostic: false
    record_caller_and_result: true
  review:
    last_verified: "2026-11-28"
    test_suite: health-endpoint-security
~~~

Set `policy_defined` values based on latency, startup duration, probe frequency, SLOs, and orchestrator requirements. Never copy templates blindly as universal defaults.

## 22. Monitoring metrics

Health endpoints should be monitored alongside application and infrastructure metrics. Useful metrics:

| Metric | Meaning |
|---|---|
| Probe success/failure rate | Pass/fail ratio per endpoint type |
| Probe latency | Response time per health check |
| Readiness transition count | Frequency of instances flipping ready/not ready |
| Liveness restart count | Container/process restarts triggered by liveness |
| Startup duration | Time from process start to startup success |
| Dependency check latency | Latency of individual dependency checks |
| Dependency status age | Age of latest cached health sample |
| Probe request rate | Probe frequency by caller/source |
| Unauthorized health access | Denied diagnostic requests |
| Health response size | Response payload sizes and sudden shifts |
| Backend healthy count | Count of backends eligible for traffic |
| Drain completion time | Time from draining start to process exit |
| Probe-induced load | CPU, connection, and request overhead from health checks |

Track by service, endpoint, instance, caller, and dependency. Rising liveness failures may indicate resource exhaustion or probe timeouts; correlate application metrics and node state before concluding process bugs.

## 23. Common mistakes

**Using one deep check for both liveness and readiness.** Slow dependencies can cause orchestrators to restart instances en masse. Separate purposes and inspect only matching components.

**Letting liveness call databases or external APIs.** Dependency failures do not mean processes are dead. Keep liveness local and self-recoverable.

**Returning full dependency details on public endpoints.** Responses disclose topology and internal tech stacks. Separate diagnostics and restrict permissions.

**Exposing health ports to the Internet for easy monitoring.** Endpoints become reconnaissance points and abuse targets. Restrict network paths and callers.

**Letting callers pass URLs for health checks.** Turns endpoints into SSRF proxies. Enforce server-side dependency allowlists.

**Probing too frequently or setting timeouts too low.** Probes generate excessive load and false negatives. Measure latency and configure calibrated thresholds.

**Performing deep retries inside probes.** Transient glitches multiply into storms of requests. Cap retries and use caching/circuit breakers.

**Marking readiness false on optional dependency errors.** Pulls working instances out of service unnecessarily. Classify dependencies by function and fallbacks.

**Using readiness in place of liveness.** Hung instances may appear alive if readiness reads stale state. Define independent process-health signals.

**Skipping graceful shutdown.** Instances get pulled late or active requests drop mid-flight. Flip readiness early and drain connections.

**Caching health responses in shared proxies.** One instance's state gets served for another. Avoid HTTP response caching or isolate properly.

**Treating health endpoints as full monitoring.** A probe never replaces metrics, logs, traces, synthetic checks, and SLOs.

## 24. Health endpoint review workflow

A review can follow this sequence:

1. List every health, probe, status, diagnostic, and metrics endpoint on the service.
2. Identify callers: kubelet, load balancers, service mesh, monitoring agents, or human operators.
3. Record listeners, interfaces, ports, paths, protocols, ingresses, and network zones.
4. Classify each endpoint as startup, liveness, readiness, dependency health, or diagnostic.
5. Document every check condition, dependency, timeout, retry, cache, and failure behavior.
6. Verify liveness lacks deep external dependencies or cascading restart triggers.
7. Verify responses disclose no secrets, topology, hostnames, versions, or stack traces.
8. Review authentication, authorization, mTLS, source allowlists, and rate limits.
9. Verify Kubernetes probes, load balancer matchers, service discovery, and fail-open/fail-closed behavior.
10. Verify graceful shutdown, readiness draining, and connection handling.
11. Test timeouts, dependency failures, startup delays, unauthorized callers, and probe load within approved scope.
12. Record findings, evidence, owners, priorities, and remediation deadlines; update the attack surface inventory.

Every health endpoint requires an owner, purpose, caller list, network exposure, response contract, dependency set, timeout, threshold, access policy, and test evidence. Maintaining this data enables operations and security teams to know which endpoints are open, who calls them, and how probe failures affect availability.

## Conclusion

Health endpoints are operational entry points capable of influencing routing, restarts, and service resilience. Secure design separates liveness, readiness, and startup around their exact questions; keeps liveness simple; limits readiness to essential dependencies; restricts diagnostic details; controls callers via network policies and identities; sets balanced timeouts, thresholds, caches, and rate limits; and handles graceful shutdown and connection draining. Inventorying health endpoints alongside callers, network paths, response contracts, and failure behaviors reduces internal disclosure, avoids probe-induced outages, and preserves stable service delivery.
