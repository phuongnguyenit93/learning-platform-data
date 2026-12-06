# Defining Route Recovery Mechanisms When the Routing System Fails

## 1. Why Do We Need a Routing Recovery Plan?

The routing system delivers user requests to the right serving service and version. In cloud-native architectures, that path can traverse DNS, CDN/WAF, load balancers, API Gateways, Kubernetes Ingress/Gateway, service meshes, Services, and Pods. A failure in any link along the chain can render the application unreachable even while Pods remain healthy.

**Routing recovery** is the ability to restore requests to a verified path when the current route, routing controller, or dataplane fails. A recovery plan must answer:

- Which component is failing: DNS, control plane, proxy/data plane, load balancer, Gateway/Ingress, service mesh, or backend?
- Which traffic is impacted and what backup paths remain?
- Can we revert to the last-known-good route, or must we fail over to another region/cluster?
- Who holds authority to change routes, how is the new config verified, and what are the stop criteria?
- How do we ensure fallbacks preserve TLS, authentication, authorization, rate limits, and security policies?

Not every outage calls for a route change. If a backend is unhealthy, shifting traffic to another backend can help; if DNS or the gateway control plane is broken, swapping application images will not fix the root cause. Diagnosing the exact failing layer cuts recovery time and avoids cascading changes.

## 2. Understanding the Layers in a Request Path

A common path:

```mermaid
flowchart LR
    U[Client] --> D[DNS]
    D --> E[CDN / WAF]
    E --> L[Load Balancer]
    L --> G[Ingress / Gateway]
    G --> M[Service Mesh / Proxy]
    M --> S[Kubernetes Service]
    S --> P[Backend Pod]
    P --> X[Database / Queue / Downstream API]
```

Each layer plays a distinct role:

| Layer | Responsibility | Failure Examples |
| --- | --- | --- |
| DNS | Resolve hostname to address/target | `NXDOMAIN`, wrong record, unreachable resolver |
| CDN/WAF | Terminate TLS, filter requests, cache, and forward | Origin unreachable, bad policy, broken certificate |
| Load balancer | Pick backends, health check, distribute connections | Listener/target error, all backends marked down |
| Gateway/Ingress | Enforce host/path/header rules, auth, and routing | Invalid route, controller stops reconciling |
| Service mesh | East-west routing, retries, timeouts, mTLS | Proxy crash, stale xDS/config sync, blocking policy |
| Kubernetes Service/EndpointSlice | Select matching Pod endpoints | Mismatched selector, empty endpoints, or NotReady Pods |
| Backend | Execute business requests | Crash, saturation, database or dependency outage |

### 2.1. Distinguishing Control Plane and Data Plane

The **control plane** generates, validates, distributes, and syncs routing configurations—for example, Kubernetes API server, Gateway controller, Ingress controller, service mesh control plane, or cloud management APIs.

The **data plane** directly receives and forwards requests—for example, Envoy proxies, ingress proxies, cloud load balancers, or network appliances.

The two planes can fail independently:

- The control plane becomes unreachable while the dataplane continues running the last received config. Some implementations keep serving last-known config; exact behavior depends on product, cache lifetimes, and dataplane health.
- The control plane is healthy while the dataplane crashes, loses network connectivity, or exhausts resources; valid configs cannot help traffic pass through a broken proxy.
- The control plane pushes a bad config; healthy dataplane proxies faithfully enforce a broken route.

Therefore, inspect both configuration control and actual request forwarding. An API returning healthy status does not prove the live traffic path works.

## 3. Classifying Failures Before Choosing a Recovery Mechanism

### 3.1. DNS Failures

Symptoms:

- Hostname fails to resolve or resolves to an old address.
- Some clients connect while others fail due to differing caches.
- DNS provider health checks do not reflect actual origin health.

Remediation path:

- Inspect authoritative records, resolvers, TTL, health checks, and DNS provider status.
- Confirm the replacement endpoint has a valid TLS certificate for the hostname.
- If using DNS failover, account for TTL and real resolver/client caching durations.
- Never expect a record change to move all active connections instantly; connection pools and DNS caches can retain old addresses.

### 3.2. Load Balancer or Gateway Failures

Symptoms:

- Listeners reject requests or targets/backends are marked unhealthy.
- Host/path routes fail to match or gateways return 404/503.
- Controllers cannot create or update listeners, targets, or routes.
- Certificates, TLS policies, WAF rules, or authentication policies are invalid.

Remediation path:

- Inspect listeners, certificates, backend health, target registration, and route status.
- Verify whether the controller can reconcile configurations.
- If the dataplane is still running, inspect the currently active route configuration.
- Restore the last-known-good route revision or switch to a backup gateway.

### 3.3. Service Mesh or Proxy Failures

Symptoms:

- Sidecar/gateway proxies crash or fail to receive updated configs.
- mTLS handshakes, certificates, or authorization policies fail.
- Retries/timeouts amplify load or circuit breakers trip too broadly.
- Replicas hold inconsistent proxy configurations.

Remediation path:

- Check proxy status, control-plane connectivity, config sync, and certificates.
- Determine whether the failure is isolated to one proxy, one zone, or the whole mesh.
- Retain the last valid route if the implementation supports it.
- Fail over to a backup gateway/route only if the alternate path enforces equivalent security policies.

### 3.4. Kubernetes Service or EndpointSlice Failures

Symptoms:

- Service exists but has zero Ready endpoints.
- Selector mismatches Pod labels after a manifest edit.
- Broken readiness probes remove all Pods from the Service.
- EndpointSlice controller or node networking malfunctions.

Remediation path:

- Check selectors, Pod labels, Ready conditions, and EndpointSlice.
- Separate unready backends from broken Service routing.
- If a selector was modified by mistake, restore the verified selector.
- Never force unhealthy Pods into endpoints solely to raise endpoint counts.

### 3.5. Backend or Dependency Failures

Symptoms:

- Gateway receives requests while backends return 5xx or timeouts.
- Databases, queues, caches, or external APIs saturate.
- A new version introduces data errors or business-logic bugs.

Remediation path:

- Inspect health and telemetry by backend, version, and region.
- Shift traffic to a stable backend if it has spare capacity and data compatibility.
- If a shared dependency is down, routing to another Pod may not help.
- Do not fail over to another region if that region still depends on the same failing database or dependency.

## 4. Types of Route Recovery

### 4.1. Last-Known-Good Route

Last-known-good is the most recent routing configuration that passed verification and is known to work. When a new route edit breaks traffic, operations restore this revision.

Requirements:

- Route configurations have explicit versions/revisions.
- Change history and approvers are recorded.
- You can verify the dataplane actually received the restored route.
- Old routes still point to existing, healthy, compatible backends.
- Security policies, certificates, and dependencies remain valid.

Last-known-good is not necessarily the oldest route; it is the most recent revision verified in practice. If old backends were already deleted or credentials revoked, reverting to an old config can cause new failures.

### 4.2. Failing Over to a Backup Backend or Zone

A route can define primary and secondary backends. Once health checks legitimately disqualify primary, traffic shifts to secondary.

Verify that:

- Secondary is genuinely isolated from the active failure.
- Capacity is large enough to absorb the shifted load.
- Data replication and consistency meet requirements.
- Sessions, caches, and connections can rebuild or continue.
- Health checks are not overly sensitive, causing flapping back and forth.

If both backends share a broken database, compute failover will not restore business functionality.

### 4.3. Failing Over Across Regions or Clusters

Multi-region failover switches hostnames or load balancer targets to another region. This carries a wide blast radius and requires prior rehearsal:

- Standby region already has deployments and configs at the right version.
- DNS, certificates, WAF, routes, secrets, and IAM are ready.
- Database replication lag stays within agreed RPO.
- Rules clearly designate the active writer region to prevent split-brain.
- Queues, schedulers, webhooks, and background workers do not double-process across regions.
- A failback plan exists for when the primary region recovers.

Never trigger automatic active-active bidirectional failover without clear fencing, leader election, and ownership. Two regions accepting writes simultaneously risk data conflicts or corruption.

### 4.4. Fallback Routes and Maintenance Pages

When primary backends cannot serve, you can:

- Serve a static maintenance page via CDN/object storage.
- Route certain read operations to a read-only backend if data remains consistent.
- Buffer deferrable requests in a durable queue.
- Return structured errors with `Retry-After` so clients retry cleanly.

Fallbacks should degrade functionality explicitly and report status honestly. Never pretend a request succeeded if data was not persisted. Never route to an unauthenticated endpoint or bypass WAF/TLS just to push requests through.

### 4.5. Fail-Open vs. Fail-Closed

This is a security and business decision, not purely a performance trade-off:

- **Fail-closed:** reject requests when authentication, authorization, or critical policies are unavailable. Appropriate for sensitive actions like payments, personal data, or administration.
- **Fail-open:** permit certain requests when auxiliary checks fail. Consider only for low-risk, pre-approved paths such as public cached content.

Never use fallback routes to bypass authentication, authorization, mTLS, tenant checks, or rate limits. If equivalent security policies cannot run on the backup path, deny requests cleanly instead.

## 5. Designing Resilient Routing

### 5.1. Eliminating Single Points of Failure

Depending on availability targets, consider:

- Multiple gateway/proxy replicas spread across nodes and zones.
- Load balancers or ingresses with independent health checks.
- Redundant control planes with reliable API access.
- DNS providers offering health-based failover or authoritative redundancy.
- Stable/secondary backends in separate zones or regions.
- Network paths and certificate renewals free of single-machine or single-operator bottlenecks.

Running multiple replicas does not automatically provide HA if all replicas share the same node, zone, subnet, control plane, or dependency. Audit real failure domains.

### 5.2. Health Checks Must Reflect Serving Readiness

Distinguish:

- **Liveness:** is the process wedged and needing a restart?
- **Readiness:** can the backend accept new requests?
- **Startup:** has the app finished booting?
- **Gateway/LB health check:** does the backend pass the router's serving checks?
- **Synthetic check:** do simulated requests succeed end-to-end across the full traffic path?

Overly simplistic checks mark backends healthy even when disconnected from databases. Overly broad checks take down every backend when a non-essential dependency blips. Select dependencies based on what serving requests actually require.

Tune failure thresholds, intervals, and recovery thresholds to avoid flapping. Newly recovered backends may need warm-up and slow-start rather than receiving 100% traffic immediately.

### 5.3. Managing Timeouts, Retries, and Circuit Breakers

Retries help requests bypass transient backend failures, yet unbounded retries amplify load. Design:

- Per-hop timeouts and overall deadlines.
- Retries restricted to transient failures and safe/idempotent operations.
- Exponential backoff with jitter.
- Retry budgets capped per request or per service.
- Circuit breakers to stop calling failing backends temporarily.
- Outlier detection/ejection where supported, capped by maximum ejection percentage.

Never blindly retry payments or order creation without idempotency keys. A timed-out request may have succeeded on the backend before its response dropped.

### 5.4. Versioning Route Configs and Using Last-Known-Good

Every route change should record:

- Revision or commit ID.
- Diff between prior and new config.
- Rationale and approver.
- Syntax/schema validation results.
- Route status and dataplane sync verification.
- Synthetic test results post-apply.
- Command or procedure to restore the previous revision.

Prefer GitOps or declarative version-controlled configs. When rolling back, revert to the verified commit/revision and let the controller reconcile. If an emergency manual edit in a cloud console is unavoidable, record it and sync back to declarative source once stable so controllers do not overwrite the fix.

## 6. Route Recovery on Kubernetes

### 6.1. Inspecting State Before Making Changes

These read-only commands help isolate the failing layer in namespace `prod`:

~~~bash
kubectl config current-context
kubectl -n prod get gateway,httproute
kubectl -n prod get ingress
kubectl -n prod get services
kubectl -n prod get endpointslices
kubectl -n prod get pods -o wide
kubectl -n prod get events --sort-by=.lastTimestamp
kubectl -n prod describe gateway
kubectl -n prod describe httproute
~~~

Gateway API resources may reside in a different namespace or not be installed; adjust commands to available API resources. Inspect status conditions such as `Accepted` and `Programmed` when exposed by the controller, along with controller and dataplane logs.

### 6.2. Inspecting Services and EndpointSlice

~~~bash
kubectl -n prod get service orders -o yaml
kubectl -n prod get endpointslice -l kubernetes.io/service-name=orders -o wide
kubectl -n prod get pods -l app=orders --show-labels
kubectl -n prod get pods -l app=orders
~~~

If the Service selector is `app=orders` while new Pods carry only `app=orders-v2`, EndpointSlice can end up empty. Restore selectors or labels from verified manifests. Never edit labels ad hoc when multiple versions coexist; verify routes point to the intended track.

### 6.3. Example HTTPRoute Pointing Back to Stable

Simplified Gateway API example routing all `orders` traffic back to the stable Service:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders
  namespace: prod
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - orders.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: orders-stable
          port: 80
          weight: 100
~~~

This illustrates a fallback state; the Gateway, Service, listener, namespace policies, and controller must exist. Specific Gateway implementations may require extra config. `HTTPRoute` backend weights express weighted splitting across backends and do not automatically provide health-aware failover in every controller. Check your implementation's health/failover features.

### 6.4. Recovering Routes via GitOps

Procedure:

1. Identify the last route commit/revision that passed verification.
2. Review the diff and confirm backends referenced in that revision still exist.
3. Revert the declarative source to the last-known-good revision using your GitOps workflow.
4. Wait for controller reconciliation and check status conditions.
5. Check EndpointSlice/backend health and run synthetic requests against the production hostname.
6. Monitor error rates, latency, and traffic distribution post-recovery.

Never assume a Deployment rollback also rolls back Gateway/Ingress configs. Routes, workloads, ConfigMaps/Secrets, and database migrations each carry separate histories.

### 6.5. When the Gateway Controller Is Down

If the controller fails while the dataplane still serves the last valid config, avoid rapid route edits because the controller cannot apply them. Check:

- Is the proxy/gateway data plane still accepting requests?
- Which config revision is currently active?
- Can controller replicas or API access be restored?
- Is a backup gateway preconfigured and tested?

If the dataplane also fails, switch to the rehearsed backup gateway/load balancer or fallback page. Never keep creating new route objects while the controller cannot reconcile; that only widens the gap between desired state and actual state.

## 7. Routing Recovery on Cloud Platforms

Cloud providers vary in naming and automation, yet the core workflow includes:

1. Check health of listeners, target/backend pools, and load balancers.
2. Identify the last working route/rule/certificate revision.
3. Check quotas, IPs, target registrations, subnets, and network policies.
4. Switch to a preconfigured backup target group/backend pool once health checks pass.
5. For DNS failures, trigger prepared failover records and verify TTL/caching.
6. Send synthetic requests from multiple network regions.
7. Watch error rates, latency, backend distribution, and lingering connections.

Example with primary/secondary target groups:

~~~text
Public Listener
    |
    +-- Primary target group (orders-blue)
    |
    +-- Secondary target group (orders-green)

When primary fails health gates:
    1. Confirm secondary is healthy and has capacity
    2. Update listener rule or failover policy
    3. Verify live requests reach secondary
    4. Monitor errors, latency, and data
~~~

Command syntax and automatic failover capabilities vary by provider. Never apply one cloud's commands or assumptions to another platform without verifying semantics.

### 7.1. DNS Failover and Practical Limits

DNS failover updates records to point to a backup region or endpoint. However:

- Resolvers and clients may cache records longer than declared TTLs.
- Clients with open connection pools do not re-query DNS immediately.
- DNS health checks may verify endpoint reachability without validating full business transactions.
- Backup targets must carry valid host certificates and complete routing/security policies.
- Failback must avoid flapping when the primary region is intermittent.

For services needing rapid cutover, use a global load balancer or traffic manager with health-aware routing rather than DNS alone. Regardless of tool, rehearse actual client-observed cutover times.

## 8. Protecting Data and User Sessions During Route Recovery

### 8.1. A Route Switch Is Not a Data Rollback

Shifting requests from backend A to B changes only the path. It does not automatically:

- Undo committed transactions.
- Recall messages already published to queues.
- Reverse sent emails, SMS, payments, or webhooks.
- Sync sessions or caches across regions.
- Repair corrupted writes.

Before switching routes, verify whether the backup backend shares the database or uses its own, where the writer lives, and current replication lag. If the new backend wrote data the old backend cannot parse, rolling back routes can perpetuate business errors.

### 8.2. Sessions and Long-Lived Connections

Requests can hold state across calls:

- In-memory cookies/sessions on a single backend.
- Long-lived WebSockets or gRPC streams.
- HTTP keep-alive connections pinned to old targets.
- Unfinished long uploads/downloads.
- Clients holding stale DNS caches or old IPs.

During a route switch:

- Use shared session stores or stateless tokens where architecture allows.
- Implement connection draining and graceful shutdown.
- Leave sufficient overlap for active requests to complete.
- Size stickiness carefully; avoid trapping users on broken backends too long.
- Verify WebSocket reconnect and retry behaviors.

Never sever connections mid-flight during non-idempotent transactions unless outcomes can be reconciled. Clients may retry after timeouts and trigger duplicate transactions.

### 8.3. Schema and Data Compatibility

When route recovery moves from `v2` back to `v1`, ensure `v1` understands current schemas and data values. The Expand–Migrate–Contract pattern maintains compatibility:

- Expand schema before deploying the new version.
- Migrate data under control while verifying invariants.
- Contract only after old backends/consumers are gone and the rollback window closes.

If incompatible data changes already occurred, consider rolling forward, transforming data, or restoring with RPO assessment. Never execute a route rollback purely from a dashboard alert without evaluating data state.

## 9. Observability and Recovery Verification Criteria

### 9.1. Signals to Monitor

| Category | Metrics / Logs / Events | Purpose |
| --- | --- | --- |
| Availability | Request success, 5xx, timeouts, synthetic checks | Confirm user access is restored |
| Routing | Route revision, backend distribution, target health, controller sync | Confirm configs applied accurately |
| Latency | p50/p95/p99, connect time, TLS handshake | Detect slower alternate paths |
| Capacity | RPS, concurrency, CPU/memory, connection pools | Confirm backup backends handle load |
| Dependency | DB, queues, caches, external APIs, DNS | Separate routing failures from dependency outages |
| Security | TLS errors, auth failures, denied policies, WAF events | Ensure fallbacks do not weaken security |
| Data/business | Duplicates, failed transactions, invalid states, reconciliation | Confirm recovery introduced no data corruption |

### 9.2. Synthetic Tests Must Traverse the Real Path

Internal health endpoints check only backends. To verify routing, synthetic checks must hit the exact public hostname, listener, and gateway clients use, from appropriate network locations.

Verify:

- DNS resolves to the intended endpoint.
- TLS certificate and hostname validate cleanly.
- Authentication/authorization still function.
- Requests reach the expected backend/release ID.
- A safe read operation succeeds.
- A controlled synthetic write succeeds if the write path needs verification.
- Zero redirect loops, 404/503 spikes, or retry storms occur.

### 9.3. Incident Closure Criteria

Declare routing recovered only when:

- The right route revision is applied across the dataplane.
- Synthetic requests over the public path pass from required regions.
- Error rates and latencies return within SLO over a sustained stability window.
- Backend distribution matches targets with no abnormal unhealthy endpoints.
- Authentication, TLS, WAF, and policies remain fully enforced.
- Databases, queues, and business KPIs show no side effects or data corruption.
- A follow-up plan exists to reconcile temporary overrides back into GitOps/cloud desired state.

## 10. Routing Incident Response Runbook

### Step 1 – Confirm Impact Scope

1. Record start time, affected hostnames, routes, regions, clients, and failing request types.
2. Check synthetic monitors and per-layer dashboards.
3. Determine whether the outage is global or isolated to one zone, backend, or route.
4. Freeze unrelated route changes during investigation.

### Step 2 – Isolate the Failing Layer

1. Does DNS resolve properly?
2. Do CDN/WAF/LBs receive requests and pick targets?
3. Are Gateway/Ingress/mesh controllers reconciling and dataplanes synced?
4. Does the Service have Ready endpoints?
5. Are backends and dependencies healthy?

Never shift routes before verifying the destination backend can serve and holds enough capacity.

### Step 3 – Choose Recovery Action

| Root Cause | Primary Action |
| --- | --- |
| Bad new route config | Restore last-known-good revision |
| Gateway controller down, dataplane running | Preserve active config, restore controller, verify sync |
| Gateway/data plane failing | Switch to rehearsed backup gateway/LB |
| Primary backend failing | Fail over to verified stable/secondary backend |
| DNS broken | Restore record or trigger prepared DNS failover |
| Shared dependency down | Shed load, degrade gracefully, or return controlled errors; do not blindly swap backends |
| Region outage | Run multi-region failover runbook; check writer/fencing and replication lag |

### Step 4 – Apply and Verify

1. Record the current route revision and pre-change evidence.
2. Use an authorized identity and approved procedure.
3. Wait for controller/dataplane convergence.
4. Check target health, EndpointSlice, route status, and certificates.
5. Run synthetic requests over the public path.
6. Watch metrics, logs, traces, and business KPIs post-change.

### Step 5 – Stabilize and Close

1. Confirm SLOs hold steady long enough.
2. Audit data, queues, transactions, and sessions.
3. Sync temporary overrides into desired state or cleanly revert emergency changes.
4. Document timeline, root cause, detection/recovery times, and impact.
5. Add missing failover tests, alerts, or guardrails.

## 11. Practice Scenario: Route Recovery for the Orders Service

**Context:** the `orders` service runs on Kubernetes with public traffic flowing through Gateway API and `orders-stable`. The team just updated the route to point to `orders-canary`, but the Gateway controller failed to apply the update; some requests return 503. The stable backend remains Ready.

### Part A – Diagnosis

1. Verify DNS and TLS for the production hostname.
2. Inspect Gateway/`HTTPRoute` status conditions and controller logs.
3. Inspect Services and EndpointSlice for stable and canary.
4. Verify which route revision the dataplane is actively running.
5. Confirm the stable backend is healthy, sufficiently provisioned, and reachable.

### Part B – Recovery

1. Diff the current route against the last-known-good revision.
2. Revert `HTTPRoute` to the stable backend via the managed declarative source.
3. Wait for controller reconciliation or confirm the dataplane receives the config.
4. Inspect route status, EndpointSlice, and backend health.
5. Send synthetic requests to the production hostname from at least two network locations.

### Part C – Impact Verification

1. Compare 5xx rates, timeouts, and p95/p99 before and after recovery.
2. Check whether any requests that reached canary wrote data or published messages.
3. Reconcile duplicate orders/payments and queue backlogs.
4. Confirm auth, TLS, WAF, and rate limits remained active throughout.

### Part D – Additional Failure Drills

1. Simulate an unhealthy stable backend while the Gateway stays healthy.
2. Simulate a misconfigured DNS record or resolver cache retaining an old IP.
3. Simulate the Gateway controller losing API connectivity while the dataplane keeps serving.
4. Simulate losing one zone and evaluate backup zone capacity.
5. Measure time to detect, route switch time, client recovery time, and data exposure bounds.

**Completion criteria:** learners distinguish control-plane, data-plane, backend, and DNS failures; choose appropriate fallbacks or failovers; restore versioned routes; prove live requests work over the production path; and confirm security, data, and sessions remain intact.

## 12. Routing Recovery Design and Testing Checklist

### Design

- [ ] Traffic path diagram and failure domains are documented.
- [ ] Control plane and data plane have independent health checks and alerts.
- [ ] Versioned route revisions and verified last-known-good configs exist.
- [ ] Backup backends/zones/regions have adequate capacity and compatible dependencies.
- [ ] DNS TTLs, caches, connection draining, and session behaviors are accounted for.
- [ ] Fallbacks never skip TLS, authentication, authorization, WAF, or rate limits.

### Operations

- [ ] Runbooks define decision owners, execution permissions, and rollback triggers.
- [ ] Synthetic tests run over the public traffic path.
- [ ] Retries, timeouts, circuit breakers, and health thresholds have safe bounds.
- [ ] Multi-region setups define writer ownership, fencing, RPO/RTO, and failback plans.
- [ ] Route changes are versioned and synced with GitOps/cloud desired state.

### Drills

- [ ] Tested bad route configs and restoring last-known-good.
- [ ] Tested control-plane unavailability and data-plane unavailability.
- [ ] Tested backend failover, DNS failover, and zone/region failover as applicable.
- [ ] Verified data, queues, sessions, and side effects after route switches.
- [ ] Measured detection time, route switch time, and client-observed recovery time.

**Key takeaways:** routing recovery is more than swapping a backend URL. Isolate the right failing layer, select a backup path independent of the outage, restore a last-known-good configuration, and verify real requests end-to-end across the traffic path. Fallbacks must preserve security, data compatibility, and observability; when no safe path exists, returning controlled errors is better than sending traffic to an unverified destination.
