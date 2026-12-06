# Health Checks at the Load Balancer and Application Layers

When deploying a multi-instance service, the system must know which instances can accept traffic and which are failing or need to be drained from the serving pool. A load balancer typically sends active health checks to backends. The application itself can also expose health endpoints reporting startup state, serving readiness, and process health.

These two checking layers are closely related but serve different purposes. Checks at the load balancer determine whether a backend receives traffic through the load balancer. Checks inside the application reflect internal process state and business-processing readiness. If poorly designed, a slow dependency can eject every backend from the pool; conversely, a backend may appear healthy even though the application cannot process requests.

## 1. Two Health Check Locations

**Load-balancer health checks** are executed by the load balancer, reverse proxy, ingress controller, or gateway. This component periodically probes backend addresses and ports, then uses the result to decide whether to keep forwarding requests to each backend.

**Application health checks** are exposed by the service itself, often through endpoints like `/health/live`, `/health/ready`, or `/health/startup`. The application can check process health, initialization progress, connection pools, dependency reachability, or required business conditions.

| Aspect | Load balancer layer | Application layer |
|---|---|---|
| Executing component | Load balancer, proxy, ingress, or gateway | Process/service or internal agent |
| Observed target | Backend target and ability to accept connections/requests | Internal application state and processing capability |
| Impact on failure | Typically stops selecting backend for new traffic | Depends on endpoint: reports unready, alerts, or triggers orchestrator actions |
| Scope | A target, pool, or endpoint group | A process, instance, or service capability |
| Limitation | Does not prove all business logic works | Does not prove the client-to-load-balancer network path works |

For example, `orders-api` runs four replicas behind a load balancer. The app reports readiness once it can process order requests. The load balancer continues probing each replica from its own network vantage point. If one replica stops answering health checks, the load balancer stops sending new traffic to it while the other three keep serving.

## 2. Active and Passive Checks

Load balancers commonly use **active health checks**: generating periodic requests or connections to backends without waiting for live traffic. Active checks detect unready new backends or unresponsive backends during low-traffic periods.

Some proxies and gateways also perform **passive health checks**: observing outcomes of real traffic, such as connection errors, timeouts, or error response rates. If a backend fails repeatedly, the system can deprioritize or temporarily eject it.

| Check type | How it works | Advantages | Limitations |
|---|---|---|---|
| Active | Periodic probes from load balancer to backend | Detects failures even at low traffic; validates new targets before entering pool | Generates probe traffic; prone to false positives if timeouts or thresholds are overly aggressive |
| Passive | Evaluates live request outcomes | Reflects real execution path; needs no dedicated probe endpoint in some systems | Slow to detect issues when traffic is idle; may need multiple failed requests before flagging |

Both mechanisms complement each other. Active checks confirm backends still answer an expected probe; passive checks provide signals from live traffic execution. Do not treat a single HTTP error as proof to eject a backend, as that error may stem from a malformed request or invalid client input.

## 3. Choosing the Right Probe for the Network Layer

Load balancers can probe backends at several levels:

- **TCP check:** attempts a TCP handshake to the target IP and port. Confirms something is listening, but does not prove the app handles HTTP or business logic.
- **HTTP check:** sends an HTTP request to a configured path and evaluates status codes or response content per platform capabilities.
- **HTTPS check:** same as HTTP but over TLS. Ensure certificates, SNI, hostname, and trust chains match probe configuration.
- **Protocol-specific check:** some systems support protocol-level probes such as gRPC or custom service protocols.

Choose a probe deep enough to verify the backend can serve the pool's workload. If the backend is an HTTP API, a TCP check may be too shallow: the port stays open even when an event loop is deadlocked. An HTTP check hitting a readiness endpoint better reflects serving ability—provided the endpoint stays lightweight and predictable.

With HTTPS, health checks can fail due to TLS misconfiguration even when the app is working. Verify the load balancer sends the right `Host` header, SNI, and path. A backend hosting multiple virtual hosts can return `404` if probes omit the expected hostname.

## 4. Designing Endpoints for Load Balancers

Endpoints used by load balancers should have a clear contract, respond fast, and avoid depending on user request payloads. A simple readiness endpoint can return `200` when ready and a non-success status when it needs to stop accepting new traffic.

Example response:

```http
GET /health/ready HTTP/1.1
Host: orders.internal

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"status":"ready"}
```

When an instance is draining or still initializing, the endpoint can return `503 Service Unavailable`. Do not unconditionally return `200` just to stop the load balancer from ejecting targets. If the service cannot handle requests routed by that pool, continuing to accept traffic increases user errors.

Health endpoints should follow these principles:

- Require no regular user login, while restricting access via network or appropriate security policies.
- Never return secrets, connection strings, sensitive internal hostnames, stack traces, or config details.
- Perform no data writes, message publishing, payments, or side effects.
- Return small, fast responses with clear timeouts and no heavy queries.
- Keep status codes and schemas stable so probes never break unexpectedly.
- Separate load-balancer endpoints from detailed diagnostic endpoints restricted to operations.

If the endpoint checks dependencies, check only those strictly required to serve the pool's traffic type. A catalog read API should not mark an entire instance unhealthy just because an email service is down.

## 5. Distinguishing Readiness, Liveness, and Load Balancer Health Checks

Readiness and liveness are typically consumed by orchestrators or container platforms; load balancer health checks govern routing at a different layer.

- **Readiness:** can the instance accept new work? Failure typically removes the instance from serving endpoints while keeping the process running.
- **Liveness:** is the process capable of continuing? Failure may cause the orchestrator to restart the container.
- **Load balancer health check:** from the load balancer's vantage point, is the backend eligible to receive pool traffic?

Results can diverge temporarily. For instance, an app reports ready, yet the load balancer hasn't completed enough successful probes to send traffic. Conversely, a load balancer may keep marking a target healthy for a few seconds after readiness fails because probe intervals and state updates haven't finished.

Avoid pointing load balancer health checks at a liveness endpoint by default. Liveness usually only checks that the process is alive; an alive process may not yet be ready to serve. For HTTP backends, the readiness endpoint is typically the better choice once semantics and network access are verified.

## 6. Configuring Intervals, Timeouts, and Healthy/Unhealthy Thresholds

Load balancers typically expose parameters such as:

| Parameter | Meaning | Impact of chosen values |
|---|---|---|
| Interval | Time between probes | Too short adds load and noise sensitivity; too long delays failure detection |
| Timeout | Wait duration for a single probe | Too short causes false negatives; too long delays target ejection |
| Unhealthy threshold | Consecutive failed probes before marking unhealthy | Low threshold reacts fast but risks false ejection; high tolerates blips but detects slowly |
| Healthy threshold | Consecutive successful probes before returning to healthy | Prevents flapping into/out of the pool; can slow traffic recovery |
| Initial/registration delay | Grace wait or special handling for new targets | Gives apps startup time before being judged |
| Expected response | Accepted status codes, body, or protocol responses | Must match the health endpoint contract |

For example, a target might be marked unhealthy after three consecutive failed probes. With a 10-second interval, actual detection time depends on when the failure occurs within the cycle and per-probe timeouts. Do not calculate detection time merely by multiplying interval by threshold while ignoring timeouts and probe schedules.

Select values based on measured latency, startup times, recovery targets, and platform characteristics. High-traffic services may prioritize fast detection, yet if all targets experience a brief CPU spike simultaneously, overly sensitive probes can eject the entire pool and cause an outage.

## 7. Handling New Targets and Draining Targets

When adding a new target, ensure startup and readiness complete before the load balancer routes traffic. Platforms may use states such as `initial`, `pending`, `healthy`, or equivalents. Registration time and probe-success time can differ.

When replacing an old target, transitioning to unhealthy is not always identical to traffic draining. Some load balancers support deregistration delays or connection draining to let existing connections finish for a bounded window after target removal starts.

Replacement workflows should coordinate:

1. Create the new target and wait for app readiness.
2. Wait for the load balancer to mark the new target healthy.
3. Begin removing the old target from new-traffic routing.
4. Wait an appropriate deregistration/drain duration matching request and long-lived connection needs.
5. Verify no traffic or work remains active on the old target.
6. Stop the old instance via graceful shutdown.

Stopping old targets before the load balancer recognizes new targets as healthy can drop capacity or leave the pool temporarily empty. Holding old targets too long without limits slows rollouts and wastes resources. Tune drain durations to request timeouts, stream lifespans, and load balancer limits.

## 8. Avoiding False Positives and False Negatives

**False positives** occur when a healthy target is marked unhealthy despite being able to serve—caused by overly tight probe timeouts, a congested health endpoint, probes traversing a different path than live traffic, or a transient optional dependency issue.

**False negatives** occur when an unhealthy target is marked healthy despite failing real requests—for instance, a TCP port remains open while worker pools are dead, a static handler returns `200` while business routes fail, or probes send a different `Host` header and hit another virtual host.

To reduce both error types:

- Use endpoints reflecting real serving capability without executing full end-to-end transactions on every probe.
- Run probes over the exact network path and protocol used by the load balancer.
- Base timeouts, intervals, and thresholds on observed operational data.
- Exclude optional dependencies whose failure does not prevent core serving.
- Run separate smoke tests or synthetic transactions at lower frequencies to verify business flows.
- Combine health states with live traffic metrics, error rates, and latency.
- Verify fail-open or fallback behavior when all targets become unhealthy, as platforms differ significantly here.

Health checks are routing signals, not absolute proof of service quality. They belong alongside metrics, logs, traces, and business validation.

## 9. Multi-Layer Health Checks in Real Architectures

A user request may traverse DNS, CDN, edge load balancer, ingress, service mesh, and the application. Each layer may evaluate different conditions. If layers use inconsistent endpoints or thresholds, overall behavior becomes hard to explain.

Example:

```mermaid
flowchart TD
    U[Client] --> E[Edge load balancer]
    E --> I[Ingress / internal proxy]
    I --> S[Service endpoint]
    S --> A[Application instance]
    A --> D[(Database)]
    A --> C[(Cache)]
    E -. active check .-> I
    I -. backend check .-> S
    S -. readiness .-> A
    A -. dependency status .-> D
```

Here, the edge load balancer may probe ingress; ingress probes the backend service; and the orchestrator monitors Pod readiness. The application tracks database and cache status. Each signal should answer a specific question and have a clear owner.

If the database fails, the application can fail readiness to stop taking database-dependent requests while keeping liveness green so the process can retry connections. If ingress cannot reach Pods due to a broken network policy, internal app health checks still pass while ingress probes fail. Identify which layer detects each failure and what action it triggers.

## 10. Example HTTP Backend Health Check Configuration

A conceptual load balancer config might define protocol, port, path, interval, timeout, and accepted status codes:

```yaml
backendPool:
  name: orders-api
  protocol: HTTP
  port: 8080
  healthCheck:
    path: /health/ready
    method: GET
    expectedStatus: [200]
    intervalSeconds: 10
    timeoutSeconds: 3
    unhealthyThreshold: 3
    healthyThreshold: 2
```

This is an illustrative structure, not a universal schema across providers. Field names, status code ranges, threshold calculations, and deregistration windows vary by load balancer. Check your platform documentation and test actual behavior before going to production.

With the config above, `/health/ready` must return `200` when ready for traffic, and a failure code while starting or draining. It should not expose database details, secrets, or internal configuration.

## 11. Observing and Diagnosing Inconsistent States

A frequent issue occurs when an app reports ready while the load balancer marks it unhealthy—or when the load balancer reports healthy while live requests repeatedly fail. When investigating, align signals from both layers at the same timestamp.

Information to gather:

- Target health state in the load balancer and state-transition timestamps.
- Probe failure reason: timeout, connection refused, TLS error, unexpected status code, or invalid response.
- Probe source IP, destination IP/port, protocol, `Host` header, SNI, and path.
- Direct endpoint call results from a network location near the load balancer.
- App readiness/liveness states and orchestrator events.
- Request rate, latency, error rate, and connection count per target.
- Network policies, firewalls, security groups, routes, and certificate chains.
- Logs carrying correlation IDs or target IDs to link probes with runtime events.

Do not curl an endpoint from your laptop or a random host in the same VPC and assume the load balancer can reach it. Probe network paths, DNS, security groups, and source IPs may differ. Test from the actual network position and identity of the health-checking component.

## 12. Security and Limiting Health Check Information

Health endpoints must be reachable by checking components without leaking system internals. A public endpoint dumping dependency lists, hostnames, full versions, credential statuses, or stack traces exposes internal architecture to outsiders.

Appropriate controls:

- Restrict health check access to trusted network ranges, security groups, or identities where supported.
- Return minimal payloads like `healthy`, `ready`, or status codes; keep detailed diagnostics on authenticated internal endpoints.
- Never return passwords, tokens, private keys, connection strings, or user data.
- Rate-limit health endpoints and ensure probes cannot trigger heavy load on dependencies.
- Log abnormal administrative access without recording sensitive payloads.
- Ensure health endpoints cannot mutate state or trigger unauthorized drains.

If a load balancer must call an authenticated endpoint, use platform-supported credentials and rotation. Avoid embedding long-lived tokens in fragile configs or forcing public endpoints to bypass all access controls.

## 13. Example: API Ready Yet Marked Unhealthy by Load Balancer

Suppose `orders-api` has three replicas. All three Pods report readiness success, yet the load balancer marks a target unhealthy with HTTP `404`.

An investigation might proceed as follows:

1. Check the target health reason and confirm the probe requests `GET /health`.
2. Inspect the application and find it only serves `/health/ready`, so the load balancer's path does not exist.
3. Verify the probe uses the right port and confirm application readiness needs no changes.
4. Update the load balancer probe path to `/health/ready` and check the `Host` header if virtual hosts are used.
5. Wait for the required consecutive successful probes for the target to become healthy.
6. Check live requests, error rates, and latency once traffic resumes to that target.

In another case, calling the endpoint inside the Pod returns `200`, yet the load balancer times out. Inspect security groups/firewalls, routes, network policies, TLS, and endpoint load. Pod-internal readiness does not prove the path from the load balancer to the Pod is open.

## 14. Two-Layer Health Check Design Checklist

Before releasing, verify:

- [ ] It is clear which component performs health checks at each layer.
- [ ] Load balancer health checks verify the right protocol, port, path, `Host`, and TLS/SNI.
- [ ] Routing health endpoints reflect traffic-serving capability, not merely process liveness.
- [ ] Readiness, liveness, and startup probes have distinct responsibilities.
- [ ] Probes are lightweight, fast, side-effect-free, and add minimal load.
- [ ] Optional dependencies do not trigger whole-pool ejection.
- [ ] Intervals, timeouts, and healthy/unhealthy thresholds are tuned using measured data.
- [ ] Appropriate startup/registration delays protect newly launched targets.
- [ ] Connection draining / deregistration delays accommodate active requests and streams.
- [ ] Behavior when one or all targets become unhealthy has been tested.
- [ ] Metrics and logs capture target states, probe failure reasons, and live traffic.
- [ ] Endpoints do not leak secrets, internal configs, or sensitive data.
- [ ] Tests have been executed from the load balancer's actual network path.
- [ ] Business requests are verified after targets transition to healthy.

## 15. Common Mistakes

- **Checking only the TCP port:** the port may be open while the app cannot handle requests.
- **Using liveness as the load balancer check:** an alive process may not yet be ready to serve traffic.
- **Always returning `200`:** prevents the load balancer from detecting warming-up or draining instances.
- **Checking every dependency in every probe:** one optional dependency failure can eject the entire pool.
- **Too-short timeouts or too-low thresholds:** causes targets to flap between healthy and unhealthy on transient noise.
- **Misconfigured `Host`/SNI:** probes hit a different virtual host or fail TLS even though the backend works.
- **Assuming readiness replaces traffic draining:** open connections may still route to old instances.
- **Ignoring fail-open behavior when all targets are unhealthy:** platform routing under total failure may surprise you.
- **Health endpoints leaking internal details:** expands attack surface and exposes sensitive topology.
- **Testing endpoints only from an admin machine:** ignores load balancer source IPs and network paths.

Health checks at the load balancer and application layers must cooperate to answer two questions: can the backend accept traffic over the current network path, and can the application process its assigned work? When endpoints, thresholds, routing behaviors, and draining workflows align consistently, systems eject failing backends, admit healthy backends on time, and minimize deployment disruptions.
