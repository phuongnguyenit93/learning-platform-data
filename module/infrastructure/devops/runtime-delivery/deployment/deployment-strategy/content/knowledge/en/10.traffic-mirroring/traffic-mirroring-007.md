# Isolating Resources So Testing Does Not Overload the Serving System

Traffic mirroring (also called shadow traffic) sends a copy of production requests to a test environment to evaluate a new version. Original requests still go to the serving system; responses from the shadow environment are not returned to users. This lets development teams observe how the new version handles real requests without directly changing the results users receive.

However, copying requests also means creating extra work. If shadow shares CPU, network, databases, queues, or external APIs with production, testing can slow down the serving system or trigger duplicate side effects. Therefore, this lesson focuses on designing **resource and data boundaries for the shadow environment**, capping copied traffic volume, and ensuring test requests cause no unintended impact.

## Learning objectives

After this lesson, learners can:

1. Distinguish traffic mirroring from Canary and Blue-Green.
2. Estimate additional load caused by request copying and choose a safe mirror rate.
3. Isolate compute, network, databases, queues, and external side effects for shadow workloads.
4. Use dedicated namespaces, ResourceQuota, LimitRange, NetworkPolicy, and node pools on Kubernetes.
5. Configure an Istio example to mirror a percentage of traffic to a shadow service.
6. Protect sensitive data, monitor results, and stop mirroring when thresholds are exceeded.

## 1. How does traffic mirroring work?

### 1.1. Original requests and copied requests

The router or proxy receives a request, sends the primary request to the Stable backend, and simultaneously generates a copy sent to the Shadow backend:

```mermaid
flowchart TD
    U[Client] --> R[Gateway / Proxy]
    R -->|Original request| S[Stable production]
    R -. 5% copy .-> H[Shadow workload]
    S -->|Primary response| R
    R --> U
    H -. Shadow response not returned to client .-> O[Metrics / Logs / Diff]
```

Responses from Stable continue determining what users receive. Shadow responses are discarded at the routing tier; they serve only observation, comparison, or testing. Dispatching shadow requests typically occurs asynchronously, yet still consumes resources at the proxy, network, and shadow backend.

### 1.2. How does mirroring differ from Canary?

| Criterion | Traffic mirroring | Canary |
| --- | --- | --- |
| Original requests | Still go to Stable | A portion of requests is routed to the new version |
| User responses | Served by Stable | Served by the selected version, potentially Canary |
| Goal | Observe how the new version handles copies of real requests | Evaluate the new version with real users/traffic |
| Side effects | Risk of duplicate execution if shadow writes data or calls external systems | New version performs real operations for routed requests |
| UX validation | Does not directly prove shadow responses work well for users | Can evaluate user-facing behavior directly |
| Primary risk | Additional load and duplicate side effects | Bugs directly impact the Canary user group |

Mirroring helps catch compatibility errors, crashes, performance issues, or processing discrepancies before promotion. It does not replace Canary when validating real responses, user experience, or transferring transaction authority to the new version.

### 1.3. What gets copied?

Depending on proxy and protocol, a copy may include method, path, headers, body, and partial request context. Determine:

- Are entire bodies copied or only specific request types?
- Which headers are kept, stripped, or transformed?
- Are authorization tokens, cookies, personal data, or payment details copied?
- Are streaming requests, WebSockets, gRPC streams, or large uploads mirrored?
- Do proxy retries generate additional copies?
- Does shadow receive the same correlation ID or a separate ID linked to the original request?

Do not assume mirroring copies only harmless subsets of data. Verify actual proxy behavior and data policies before enabling in production.

## 2. Calculating additional load before enabling mirroring

### 2.1. Estimating request rate

Let:

- \(R\): production requests per second.
- \(p\): mirror percentage, from 0 to 1.
- \(R_s\): average shadow requests per second.

When the router mirrors by request percentage:

\[
R_s \approx R \times p
\]

For example, production receives 2,000 requests/second and mirrors 5%:

\[
R_s \approx 2,000 \times 0.05 = 100\ \text{requests/second}
\]

Shadow must handle around 100 requests/second in addition to the main production workload. This is an average estimate; bursts, retries, long-running requests, and proxy selection behavior can shift actual load.

### 2.2. Estimating CPU and memory

If a shadow request consumes on average \(c\) CPU-milliseconds, approximate additional CPU load is:

\[
CPU_{cores} \approx \frac{R_s \times c}{1000}
\]

For example, 100 requests/second at 20 ms CPU per request:

\[
CPU_{cores} \approx \frac{100 \times 20}{1000} = 2\ \text{cores}
\]

This excludes sidecars, garbage collection, background tasks, cache warm-up, and varying request costs. Benchmark with representative workloads and budget headroom for peaks.

Memory usually depends on concurrency, payload size, caches, and connection pools. If shadow buffers large request bodies or processes queues slowly, queued requests can raise memory usage even at low average RPS.

### 2.3. Estimating network bandwidth

If the average request size is \(b\) bytes, approximate additional payload bandwidth from proxy to shadow is:

\[
Bandwidth \approx R_s \times b
\]

For example, 100 requests/second with 20 KB average payloads generates roughly 2 MB/s of shadow traffic, excluding headers, TLS, protocol overhead, and responses. Shadow responses may be discarded by the application layer yet still consume return network bandwidth between shadow and the proxy.

### 2.4. Do not look solely at RPS

Two flows with identical RPS can have vastly different resource costs. A lightweight cache read differs from generating a report, joining multiple tables, or processing large files. When selecting mirror rates, classify by:

- Route and method.
- Body/response size.
- Tenant or workload type.
- Database, queue, and external service access intensity.
- Processing duration and opened connections.
- Peak traffic, bursts, and retry rates.

Start with a small rate on low-risk routes and enforce concurrency limits. Increase only after measuring CPU, memory, network, downstreams, and production latency.

## 3. Isolating shadow resources

### 3.1. Compute isolation

Shadow workloads should have dedicated resource requests/limits to avoid exhausting nodes when test load spikes. Use:

- A dedicated namespace for shadow workloads.
- ResourceQuota capping total CPU, memory, Pod count, and storage requests.
- LimitRange setting default and max requests/limits per container.
- Dedicated node pools or tainted nodes so shadow does not co-locate with critical production workloads.
- Lower PriorityClass than production so shadow Pods are evicted first under node resource pressure, per cluster policy.
- Dedicated HPA with controlled min/max replicas; never let shadow autoscalers scale unboundedly.

Resource requests guide scheduling and reflect required capacity; limits enforce runtime caps. CPU limits can cause throttling; memory limits can cause OOMKill. Base values on benchmarks rather than setting them artificially low to make utilization look tidy.

### 3.2. Namespace, ResourceQuota, and LimitRange

Example capping total resources in the `shadow` namespace:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: shadow-budget
  namespace: shadow
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "12"
    limits.memory: 24Gi
    pods: "20"
```

Example setting defaults and bounds for containers:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: shadow-container-limits
  namespace: shadow
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 1
        memory: 1Gi
      max:
        cpu: "4"
        memory: 4Gi
```

These values are illustrative. Quotas apply to total namespace requests/limits; if quota runs out, Pods may fail to schedule or fail admission. LimitRange applies defaults/maxima to new containers and does not replace profiling each application's resource needs.

### 3.3. Dedicated node pool for shadow

For stronger isolation, create a node pool dedicated to shadow workloads with a taint such as `dedicated=shadow:NoSchedule`. Shadow Pods define matching tolerations and nodeSelectors:

```yaml
spec:
  nodeSelector:
    workload-tier: shadow
  tolerations:
    - key: dedicated
      operator: Equal
      value: shadow
      effect: NoSchedule
```

A dedicated node pool prevents CPU/memory contention and enables independent autoscaling/quotas. Configure taints on shadow nodes and ensure production Pods do not carry tolerations accidentally allowing scheduling onto this pool. A separate node pool does not automatically isolate databases, networks, storage, or cloud accounts; shared dependencies still require budgets.

### 3.4. Network and egress limits

NetworkPolicy can restrict shadow Pods to receiving traffic only from authorized proxies/gateways and connecting only to necessary dependencies. However, standard NetworkPolicy primarily enforces L3/L4 connectivity; it does not impose precise bandwidth caps or HTTP request rate limits. If bandwidth caps are needed, use CNI QoS, service mesh, node/network policies, or appropriate cloud networking features.

Never grant shadow open egress to the Internet or side-effecting production APIs. Allowlist only sandbox databases/queues/caches and required mocks. If real external APIs are used, enforce rate limits, separate credentials, and confirm no real transactions occur.

## 4. Isolating databases, queues, and side effects

### 4.1. Avoiding duplicate production data writes

This is the top risk of traffic mirroring. Original requests may be `POST /orders`, `POST /payments`, sending emails, or producing messages. If copies run identical write logic, a single user action can execute twice.

Safeguards:

- **Read-only mode:** shadow reads data only; all writes are blocked at the application layer or database role.
- **Database sandbox:** use a separate database/schema with synthetic data or anonymized snapshots.
- **Transaction rollback:** usable for certain internal tests, but insufficient if the app calls external systems or emits messages prior to rollback.
- **Side-effect adapters:** replace email, payment, webhook, SMS, and object storage with non-delivering mocks/sinks.
- **Idempotency and deduplication:** extra protection when duplicate processing is unavoidable, though not a substitute for side-effect isolation.
- **Request filtering:** mirror only safe routes/methods; exclude writes or irreversible actions.

Do not rely solely on an environment variable like `SHADOW_MODE=true` if code does not guard every write path. Verify enforcement at database permissions, queue credentials, and external service adapters.

### 4.2. Separate database or read replica

Common options:

| Option | Advantages | Risks / controls needed |
| --- | --- | --- |
| Dedicated sandbox database | Isolates writes and query load from production | Data may be stale; requires snapshots/seeding and anonymization |
| Dedicated read replica | Nearer-production data and enforceable read-only | Shadow still consumes replica CPU, I/O, and network; replication lag affects results |
| Separate schema on same database | Easy to create logically separated environment | Database compute/storage remain shared; permissions/schemas must be locked down |
| Production database with read-only role | Freshest data, writes blocked via role | Heavy queries still increase production load; requires query budgets and timeouts |

If the goal is avoiding overload on the serving system, a dedicated read replica offloads query pressure from primary yet still needs capacity and monitoring. An independent sandbox gives stronger isolation at the cost of data potentially diverging from live production state.

### 4.3. Queues and background workers

If a shadow consumer shares a production queue, it can compete for messages with real consumers or acknowledge messages ahead of main workers. Safe approaches:

- Use a dedicated queue/topic receiving copied messages, or disable consumers inside shadow.
- Use read-only/non-acking credentials if the broker supports an appropriate model.
- Never publish shadow messages to downstream production topics.
- Block schedulers/CronJobs from generating real work.
- Attach correlation IDs and shadow markers to separate logs/traces.

Never let shadow workers accidentally become competing consumers on the serving system. The goal is processing copies, not stealing original messages.

### 4.4. External APIs and irreversible actions

Services like payment gateways, email/SMS providers, customer webhooks, and third-party fulfillment APIs must be mocked or pointed to sandbox credentials. A shadow request must never create payments, send real emails, or trigger production webhooks merely to compare responses.

If live integration testing is mandatory, use test accounts, rate limits, and controlled test data. Define cleanup procedures and ownership beforehand. Never put production credentials in shadow without documented justification and approved controls.

## 5. Protecting data when mirroring requests

### 5.1. Data minimization

Production requests can contain personal data, tokens, cookies, addresses, payment details, or confidential data. Before mirroring:

- Strip `Authorization`, session cookies, and sensitive headers if shadow does not need them.
- Mask or tokenize sensitive fields in bodies.
- Do not mirror routes carrying special data without proper justification and controls.
- Restrict access permissions to shadow namespaces, logs, traces, and snapshots.
- Encrypt data in transit and at rest; apply short purpose-bound retention.
- Do not log full request bodies solely for comparison.

If the new version needs real data to reproduce a bug, review access rights, intended purpose, and data safeguards beforehand. Never assume copying traffic to another namespace anonymizes it.

### 5.2. Tokens and identity

Original request tokens may expire or carry production privileges. Shadow should not reuse those tokens to call external services or access out-of-scope resources. Replace tokens with dedicated shadow identities, least-privilege service accounts, and test data. If user context is needed to test logic, pass a controlled synthetic or pseudonymous identity.

### 5.3. Correlation IDs and shadow marking

Attach a shadow identifier such as `x-traffic-mode: shadow` at a trusted proxy or internal context. Never trust this header from clients; proxies add it and backends verify the caller's origin. Attach correlation IDs linking original requests and copies to compare logs/traces, but never put raw personal identifiers into metric labels.

## 6. Configuring traffic mirroring with Istio

### 6.1. Preparing the shadow workload

Example deploying shadow in a dedicated namespace:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-shadow
  namespace: shadow
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-shadow
  template:
    metadata:
      labels:
        app: catalog-shadow
        traffic-mode: shadow
    spec:
      containers:
        - name: app
          image: registry.example.com/catalog-api:next
          env:
            - name: SHADOW_MODE
              value: "true"
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-shadow
  namespace: shadow
spec:
  selector:
    app: catalog-shadow
  ports:
    - name: http
      port: 8080
      targetPort: http
```

`SHADOW_MODE` is only an example configuration flag. The application must genuinely disable production writes, external side effects, and background consumers when enabled; verify via tests and system permissions. Shadow workloads should use separate service accounts, secrets, databases, and queues.

### 6.2. Mirroring a portion of requests with Istio VirtualService

Istio VirtualService supports mirroring requests to an additional destination. Example sending primary requests to Stable and mirroring 5% to shadow:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: catalog-api
  namespace: production
spec:
  hosts:
    - catalog-api.production.svc.cluster.local
  http:
    - route:
        - destination:
            host: catalog-api.production.svc.cluster.local
            subset: stable
          weight: 100
      mirror:
        host: catalog-shadow.shadow.svc.cluster.local
        port:
          number: 8080
      mirrorPercentage:
        value: 5.0
```

This example requires a `DestinationRule` defining the Stable subset for the primary host. Production Pods must carry labels `app: catalog-api, version: stable`:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: catalog-api
  namespace: production
spec:
  host: catalog-api.production.svc.cluster.local
  subsets:
    - name: stable
      labels:
        version: stable
```

Service `catalog-api` must select appropriate production Pods; Service `catalog-shadow` in namespace `shadow` must exist, internal DNS must resolve, and the mesh must allow cross-namespace traffic. Verify Istio version, API schema, Gateway/sidecar configs, mTLS, and cluster AuthorizationPolicies. `mirrorPercentage` limits the proportion of mirrored requests; it does not directly cap shadow CPU or bandwidth.

### 6.3. Rate limiting across multiple layers

If a Gateway sends 10% of traffic to a route and a VirtualService mirrors 5% of that route, shadow receives roughly 0.5% of overall traffic. Calculate compounded percentages and measure actual request counts. Avoid configuring mirroring at both edge gateway and service mesh without a clear path diagram, as requests can be copied multiple times.

### 6.4. Checking status and traffic

Reference commands:

```bash
kubectl -n production get virtualservice catalog-api -o yaml
kubectl -n shadow get deployment,service,pods
kubectl -n shadow describe resourcequota shadow-budget
kubectl -n shadow get pods -o wide
```

Monitor shadow logs/metrics to confirm requests hit the right version at the expected rate without unintended writes or external calls. Never rely solely on manifest apply success.

## 7. Isolating network and dependencies on Kubernetes

### 7.1. NetworkPolicy restricting sources and destinations

Example allowing shadow Pods to receive requests only from selected proxy workloads in the `production` namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: shadow-ingress-from-production-proxy
  namespace: shadow
spec:
  podSelector:
    matchLabels:
      app: catalog-shadow
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: production
          podSelector:
            matchLabels:
              app: catalog-api
      ports:
        - protocol: TCP
          port: 8080
```

This example uses labels; if mirroring is performed by a gateway/sidecar with different labels, update the selector to match the actual source. NetworkPolicy takes effect only if supported by the CNI; verify other ingress/egress policies, DNS, and connections to shadow databases/queues. Never open cluster-wide ingress just for testing convenience.

### 7.2. Egress allowlist

Shadow should call only necessary dependencies. Create egress policies for DNS, sandbox databases, sandbox queues, and mock services; block production payments/emails/webhooks. If the CNI lacks FQDN policies, use IP/namespace selectors, egress gateways, or suitable firewalls. Rotating IPs on DNS and cloud endpoints require careful management of static IP allowlists.

### 7.3. Separate namespace alone is insufficient

Namespaces provide administrative boundaries and policy scoping, but do not isolate CPU, nodes, databases, or networks by themselves. Combine ResourceQuota, LimitRange, NetworkPolicy, RBAC, service accounts, node pools, and cloud-level quotas. If shadow and production share a primary database, shadow queries can still overload that database.

## 8. Choosing mirror rates and capping pressure

### 8.1. Start small and scale with control

An illustrative rollout plan:

| Stage | Mirror rate | Goal |
| --- | ---: | --- |
| Baseline | 0% | Measure production load and verify dashboards |
| Initial trial | 1% | Verify mirror path, side effects, and capacity |
| Low expansion | 5% | Observe errors across higher real-request volume |
| Medium expansion | 10–20% | Evaluate resources and downstreams under heavier load |
| High limit | Per approved budget | Use only once shadow is proven not to impact production |

You do not have to reach 100%. If the goal is checking compatibility or response diffs, a small rate with a representative sample may suffice. For full load testing, use a dedicated load-test environment rather than pushing production mirroring indefinitely.

### 8.2. Rate limits and concurrency limits

Beyond percentages, configure:

- Maximum RPS cap toward shadow.
- Concurrency cap on in-flight requests.
- Short timeouts for shadow requests.
- Body size caps or exclusions for large uploads.
- Sampling by route or cohort.
- Circuit breakers automatically halting mirroring when shadow or dependencies exceed thresholds.
- Bounded queues if proxies/apps handle shadow asynchronously.

Percentages are not absolute rate limits. During a production traffic spike, 5% of huge volume can still breach budgets. Combine percentage sampling with absolute limits and automatic shutoff on budget breach.

### 8.3. Protecting production when shadow overloads

Watch impacts on production proxies, nodes, network, databases, and downstreams. If production latency rises, proxy CPU spikes, packets drop, or dependencies saturate, lower the rate or stop mirroring before investigating. Never let shadow compete for critical resources or trigger retry storms.

Set lower priority for shadow workloads when the cluster supports it. However, evicting shadow Pods does not free database/network load for requests already dispatched; halt mirroring at the proxy/gateway source.

## 9. Comparing results and observability

### 9.1. What can be compared?

- Response status codes and error types.
- Shadow processing latency (excluded from user latency).
- Computation results or response bodies after normalizing dynamic fields.
- Logs, traces, exceptions, and dependency calls.
- CPU/memory usage, connections, and queues.
- Schema/serialization differences or API behavior changes.

Shadow responses do not return to clients, yet processing times and outputs must still be captured. If the proxy does not surface mirror responses to a comparison engine, instrument the gateway or backend to collect results.

### 9.2. Normalizing responses before diffing

Responses can validly differ due to timestamps, random IDs, list ordering, cache state, or data changing between two reads. Before diffing, define which fields carry business meaning and which need ignoring/normalizing. Never ignore critical differences such as amounts, authorization decisions, or transaction statuses.

### 9.3. Metrics and correlation

Tag `traffic_mode=shadow`, version, and route onto logs/traces. Track:

| Category | Metrics |
| --- | --- |
| Volume | Mirrored requests, actual mirror rate, dropped requests |
| Latency | Shadow p50/p95/p99, timeouts |
| Errors | Exceptions, 4xx/5xx, crashes, retries |
| Resources | CPU, memory, throttling, OOMs, network bytes |
| Dependencies | DB queries/connections, queue lag, caches, external calls |
| Production impact | Stable and proxy latency/errors before/after enabling mirroring |
| Data safety | Blocked writes, mocked external calls, detected side effects |

Never put user IDs, tokens, or sensitive data in metric labels. Use controlled request IDs/trace IDs to investigate specific cases.

## 10. Operational scenarios

### Scenario A — Shadow spikes primary database CPU

A team enables 20% mirroring on a reporting API. Shadow shares the primary database and runs heavy queries. Database CPU rises, raising production latency.

**Resolution:** lower or stop mirroring at the proxy, point shadow to a read replica or sandbox database, and cap query concurrency and timeouts. Re-measure load before raising rates again.

### Scenario B — Payment request executed twice

A `POST /payments` request goes to both Stable and Shadow. Both backends call the real payment provider.

**Resolution:** stop mirroring the write route, audit duplicate transactions, and reconcile. Shadow must use a payment sandbox/mock or no-side-effect mode; exclude payment requests from mirroring until safety is guaranteed.

### Scenario C — Shadow exhausts production nodes

The shadow autoscaler scales Pods rapidly, and the scheduler places them onto nodes running production. CPU contention slows Stable down.

**Resolution:** enforce quotas, max replica caps, resource requests/limits, low priority, and a dedicated node pool. Stop source mirroring when necessary; adding quotas alone fails to prevent contention if workloads still share nodes.

### Scenario D — NetworkPolicy blocks mirroring

The production proxy sends copies, but shadow receives nothing because ingress policies allow only a different Pod label.

**Resolution:** identify the actual connection source—sidecar, gateway, or node proxy—and update selectors accurately while keeping port/namespace scoped. Never open cluster-wide ingress as a quick fix.

### Scenario E — Response diff has many false positives

Stable and Shadow return identical business data but differ in timestamps, generated IDs, and field ordering.

**Resolution:** normalize non-meaningful fields, keep comparable business fields, and define schema-driven diff rules. Ensure value, permission, or business-status differences are never ignored.

## 11. Runbook for enabling and disabling traffic mirroring

| Step | Action | Criteria to proceed |
| --- | --- | --- |
| 1. Baseline | Measure production RPS, latency, errors, CPU, network, and dependencies | Dashboards and alerts active |
| 2. Isolate | Create namespace/node pool/quotas, sandbox databases, and sandbox queues | Shadow has no production write path |
| 3. Protect data | Mask/redact requests, strip tokens/cookies, enforce access and retention | Mirrored payloads comply with data policy |
| 4. Small trial | Enable 1% mirroring for safe routes | Shadow receives right requests, side effects blocked |
| 5. Evaluate | Compare results and measure resource usage | Production unaffected within thresholds |
| 6. Expand | Increase rate or routes per plan | Capacity and dependencies still have headroom |
| 7. Stop when needed | Set mirroring to 0% at gateway/mesh | New requests no longer copied |
| 8. Conclude | Reconcile logs/data, reclaim shadow resources | No remaining side effects or unexpected workloads |

During emergency shutoff, prioritize disabling the mirror rule at the proxy/gateway. Scaling shadow to 0 replicas stops processing, yet leaves the proxy generating requests that can trigger errors or queue backups; stopping the copying source is the primary control.

## 12. Checklist before, during, and after mirroring

### Before enabling

- [ ] Defined validation goal and allowed routes/methods for mirroring.
- [ ] Estimated added RPS, CPU, memory, network, and dependency load.
- [ ] Selected small initial rate with rate/concurrency caps and circuit breakers.
- [ ] Shadow uses dedicated namespace/quotas/limits and appropriate node pool.
- [ ] Databases/queues/storage/external APIs separated or safely constrained.
- [ ] All writes and side effects blocked, mocked, or routed to sandboxes.
- [ ] Payloads minimized, redacted, and access-controlled.
- [ ] Dashboards, alerts, correlation IDs, and mirror shutoff controls ready.

### During mirroring

- [ ] Verified shadow requests hit the intended version at the expected rate.
- [ ] Monitored shadow, proxy, network, and shared dependency resources.
- [ ] Monitored production latency/errors for indirect impact.
- [ ] Verified zero real writes, payments, emails, webhooks, or queue messages.
- [ ] Reduced/disabled mirroring whenever budgets or safety thresholds were breached.

### After stopping

- [ ] Confirmed mirror rate at 0 and zero new requests copied.
- [ ] Reconciled databases, queues, external sandboxes, and side effects.
- [ ] Revoked temporary credentials, allowlists, and access rights.
- [ ] Archived diff results, metrics, versions/digests, and release decisions.
- [ ] Deleted or retained shadow environment per retention policy.

## 13. Practice exercises

### Exercise 1 — Estimate shadow load

Production receives 1,500 requests/second. The team sets mirroring to 4%. On average, one shadow request consumes 15 ms of CPU. Estimate additional RPS and CPU cores under the simple model.

**Hint:** \(R_s = 1,500 \times 0.04 = 60\) requests/second. Approximate CPU is \(60 \times 15 / 1000 = 0.9\) cores, excluding overhead and peaks.

### Exercise 2 — Choose a database for shadow

The new version modifies reporting queries. Three options exist: primary with read-only role, dedicated read replica, or sandbox database from snapshot. Compare isolation level, data freshness, and cost.

**Hint:** a read-only role blocks writes yet still consumes primary resources; a replica offloads primary yet adds cost and replication lag; a sandbox provides strong isolation though data may lag and requires anonymization/seeding.

### Exercise 3 — Handle side effects

A `POST /orders` request writes to the database, publishes a message to a queue, and sends an email. Design shadow mode to test the new logic without creating real orders or emails.

**Hint:** use a sandbox database, dedicated queue or sink, email mock, and separate service account; or exclude write routes from mirroring. Check all side-effect branches, not just database write statements.

### Exercise 4 — Stop mirroring when production is impacted

After raising mirroring from 1% to 10%, Stable p95 latency rises 25%, database connections approach limits, and shadow shows no application errors. Identify the priority action.

**Hint:** lower/stop mirroring at the proxy/gateway source, confirm production returns to baseline, and investigate dependencies and connections. Never wait for shadow to crash before stopping, as the priority is protecting the serving system.

### Exercise 5 — Distinguish routing errors from quota errors

VirtualService is configured for 5% mirroring, yet shadow receives zero requests. Shadow Pods are Pending and the namespace reports exceeded ResourceQuota. List the investigation order.

**Hint:** verify mirror rules and route destinations; check quotas, Pod events, resource requests, and node capacity; adjust budgets or replicas per plan and re-test. Do not blindly expand quotas without assessing cluster impact.

## Key takeaways

- Traffic mirroring sends request copies to shadow; shadow responses do not decide user-facing responses.
- Mirroring adds load across proxies, networks, compute, and dependencies; percentages do not replace rate/concurrency caps.
- Isolate namespaces, quotas, node pools, databases, queues, and external APIs so shadow neither contends with nor side-effects production.
- Write requests require read-only modes, sandboxes, mocks, or exclusion from mirroring; never let production payments/emails/webhooks/queues run twice.
- Minimize sensitive data, strip unnecessary tokens/cookies, and enforce access/retention controls.
- NetworkPolicy restricts connection paths without imposing precise bandwidth caps; apply QoS/CNI/cloud controls when needed.
- Monitor both shadow and impact on Stable; disable mirroring at the source when production breaches thresholds.
- Mirroring supports pre-promotion validation, yet never replaces Canary when real user responses and experiences must be evaluated.
