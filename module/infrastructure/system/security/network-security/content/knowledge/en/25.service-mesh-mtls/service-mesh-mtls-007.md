# Traffic Policies and Safe Retries in a Service Mesh and mTLS

A **traffic policy** is a set of rules controlling how a request is routed, load-balanced, time-bounded, retried, steered across zones, rate-limited, and handled when the destination service fails. A **safe retry** means retrying a request only under evaluated conditions regarding **business semantics, transaction state, time budget, system load, and security boundaries**, rather than retrying unconditionally on every HTTP 5xx or timeout.

In a **service mesh**, proxies beside workloads, on nodes, or at gateways can enforce part of traffic policies centrally. **mTLS** authenticates peers and protects data on mesh-managed connection segments; **NetworkPolicy/firewalls** constrain network paths; **OAuth/workload identity and applications** continue deciding resource access rights. None of these layers automatically turns a payment charge or data mutation into an operation safe to retry arbitrarily.

This lesson belongs to the **Service mesh and mTLS** chapter of the **SECURITY_NETWORK_SECURITY** module. Learners will connect traffic policies with **network segmentation, firewalls, VPNs, IDS/IPS, TLS/PKI, DNS security, cloud/Kubernetes networking, traffic analysis, and threat modeling**, then apply them to design systems that are **secure, resilient, and observable** while preventing small faults from cascading.

Examples use hypothetical services **`orders-api`**, **`inventory-api`**, **`payments-api`**, **`recommendation-api`**, and **`external-partner-api`**. Some configurations resemble Istio/Envoy for illustration; **exact CRDs, fields, and default semantics depend on version and deployment**. Apply only after verifying your running mesh configuration, organizational policies, and test results in an authorized environment.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **routing, load balancing, traffic splitting, timeouts, deadlines, retries, rate limiting, circuit breaking, outlier detection, and failover**.
2. Analyze the **client → ingress → proxy → service → downstream** flow and identify which policies act at each hop.
3. Explain why **mTLS authenticates channels and workloads** without guaranteeing that a retry is business-safe.
4. Select **retryable errors** based on HTTP/gRPC semantics, request context, connection state, and commit status.
5. Design **overall deadlines**, **per-try timeouts**, **maximum attempts**, **backoff, jitter, and retry budgets**.
6. Prevent **retry amplification**, retry storms, multi-service cascading failures, and misrouted load onto overloaded upstreams.
7. Restrict retries for **POST/PUT/PATCH/DELETE, money transfers, data writes, resource creation, and event processing**, using idempotency where appropriate.
8. Coordinate retries with **circuit breakers, connection pools, bulkheads, overload protection, and rate limits**.
9. Apply **workload identity/mTLS, JWT/AuthorizationPolicy, egress gateways, and NetworkPolicy** without allowing retries to cross trust boundaries.
10. Understand **traffic policy behavior across sidecars, ambient/sidecarless meshes, ingress, and egress proxies**, as well as bypass path risks.
11. Read **Istio-style `VirtualService`, `DestinationRule`, and `PeerAuthentication`** examples, distinguishing illustrative rules from production manifests.
12. Build **metrics, traces, audit logs, failure-injection tests, and runbooks** proving policies behave properly under failures.

## 2. What Does a Traffic Policy Include?

A service mesh typically offers several related yet distinct feature groups:

| Category | Core decision | Example |
| --- | --- | --- |
| **Routing** | Which version/destination receives the request? | `orders-api` calls `inventory-v2` |
| **Load balancing** | Which instance receives a valid request? | Round robin, least requests, consistent hash |
| **Traffic splitting** | What percentage goes to each subset? | 95% stable, 5% canary |
| **Timeout / deadline** | How long to wait for a request/attempt? | 800 ms total, 300 ms per attempt |
| **Retry** | When to retry, and how many times? | Only on connect failures prior to upstream processing |
| **Backoff / jitter** | Spacing between attempts? | Exponential backoff with controlled randomness |
| **Circuit breaking** | When to stop sending extra load to a failing/overloaded dependency? | Connection and pending-request limits |
| **Outlier detection** | Eject an anomalous endpoint from the pool with sufficient evidence? | Endpoint returning consecutive errors |
| **Rate limiting / quotas** | Who may consume how much capacity? | By caller/tenant/API |
| **Locality / failover** | Which zone/region receives traffic when another fails? | Prefer same zone, conditional failover |
| **Mirroring / shadowing** | Copy requests to an observation branch? | Only when data and side effects are safe |
| **Security policy** | Which identities/channels and permissions are accepted? | Strict mTLS, service identity allowlist |
| **Observability** | Which decisions are measured and traced? | Attempt count, timeouts, retry reasons, authZ denies |

**Do not cram every responsibility into a single policy.** A canary route rule does not replace Kubelet/Pod network isolation; mTLS does not enforce deadlines; circuit breakers do not guarantee exactly-once payment processing.

## 3. Architecture Diagram: Where Are Policies Enforced?

```mermaid
flowchart LR
    U["Client / User"]
    E["Ingress Gateway\nTLS, AuthN, WAF"]
    O["orders-api app"]
    PO["Mesh data plane\nRoute, retry, mTLS"]
    PI["Mesh data plane\nAuthN + policy"]
    I["inventory-api"]
    PP["Mesh proxy / Egress\nPolicy + TLS"]
    X["External partner API"]
    CP["Mesh control plane\nIdentity, config"]
    S["Telemetry / SIEM"]
    U -->|"HTTPS request"| E
    E -->|"Approved route"| O
    O --> PO
    PO <-->|"mTLS / policy"| PI
    PI --> I
    PO --> PP --> X
    CP -. "Certificate + routing configuration" .-> PO
    CP -. "Trust and authorization" .-> PI
    E -. "logs" .-> S
    PO -. "attempts and outcomes" .-> S
    PI -. "peer identity" .-> S
```

The diagram abstracts away the fact that ingress traffic may traverse its own data-plane proxy, and meshes intercept traffic differently. **Policy placement** is critical:

- **Client libraries** may retry before the proxy sees a new request.
- **Ingress gateways** may retry calls to `orders-api`.
- **`orders-api`'s outbound proxy** may retry calls to `inventory-api`.
- **`inventory-api`** may retry database queries.
- **External API clients** may carry their own default retries.

If every layer retries independently, total request volume multiplies dramatically even with small per-layer numbers.

### 3.1. Data plane is not control plane

The **data plane** processes live connections/packets/HTTP streams. The **control plane** distributes routes, certificates, trust bundles, and policies. Losing the control plane impacts rollouts/renewals, yet **does not automatically mean all data-plane connections fail immediately**; behavior depends on cached config, certificate TTLs, and mesh implementation.

Never "resolve a control plane outage" by **turning off mTLS or opening uncontrolled route bypasses**.

## 4. Request Flow and Where Retries Can Originate

An apparently simple call can involve multiple steps:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Ingress Gateway
    participant O as orders-api
    participant P as Mesh proxy
    participant I as inventory-api
    C->>G: Request with deadline / identity
    G->>O: Authenticated upstream request
    O->>P: GET inventory (logical operation)
    P->>I: Attempt 1
    I--xP: Connection reset before response
    Note over P: Retry policy + budget + deadline
    P->>I: Attempt 2 (only if allowed)
    I-->>P: 200 with stock result
    P-->>O: Final upstream response
    O-->>G: Business result
    G-->>C: Response
```

Distinguish a **logical operation** from a **transport attempt**:

- A user issues **1 business request**.
- Proxies may issue **2 or more upstream attempts**.
- The destination service may **have partially or fully processed** the prior attempt even if the proxy never saw a response.
- Caller and server log counts can differ due to retries, hedging, or connection failures.

**A lost response does not mean the server did not execute the action.** This is the single most important principle when deciding whether to retry writes.

## 5. mTLS Is a Peer Identification Layer, Not a Retry Guarantee

**Mutual TLS** lets supporting endpoints authenticate peers via workload certificates and protect transport. In a mesh, identities may tie to service accounts, workload certificates, or SPIFFE-compatible identities.

### 5.1. What mTLS can do

- Verify **peer certificate chains, validity, expected identities, and trust domains** when policies are correct.
- Protect confidentiality/integrity of data on mesh-managed TLS hops.
- Support **identity-based authorization** at proxies or services.
- Reduce spoofing based merely on IP addresses or Pod labels.
- Aid auditing of caller identity per connection/request within telemetry limits.

### 5.2. What mTLS does not do automatically

- Determine whether **`POST /charge`** committed after a timeout.
- Verify whether the end user is permitted to transfer funds.
- Pick optimal retry counts when backends overload.
- Ensure a service holding a valid certificate has bug-free business logic.
- Automatically protect **sidecar bypasses, `hostNetwork`, out-of-mesh egress, or plaintext local hops**.
- Eliminate application SSRF, token forwarding flaws, or SQL injection.

Thus **`STRICT` mTLS + AuthZ + safe retry** are three separate layers requiring independent verification.

## 6. Distinguishing Timeouts, Deadlines, Retries, and Cancellation

| Concept | Definition | Points to watch |
| --- | --- | --- |
| **Connection timeout** | Time limit to establish a TCP/TLS connection to upstream | Not necessarily the full request timeout |
| **Request timeout** | Maximum wait for a request per proxy/service | Depends on start point and accounting |
| **Per-try timeout** | Maximum time allowed for one attempt | Must fit comfortably within overall budget |
| **End-to-end deadline** | Final point at which the whole operation remains useful | Spans multiple hops, retries, and processing time |
| **Idle timeout** | Closes connection/stream after inactivity threshold | Especially critical for HTTP/2/gRPC/streaming |
| **Retry** | Issues a fresh attempt after a qualifying failure | Can multiply load and side effects |
| **Cancellation** | Signal that the caller no longer needs the result | Backend may still commit if cancellation is unsupported |
| **Hedging** | Sends parallel attempts when a request is slow | Differs from sequential retries; sharply boosts load |

### 6.1. Deadlines must derive from business needs

If a frontend endpoint has a **1-second** budget, you cannot allow:

- Ingress to wait 3 seconds.
- `orders-api` to wait 2 seconds on `inventory-api`.
- `inventory-api` to wait 5 seconds on the database.

Even if each tier looks locally "reasonable," combined time exceeds the **user's SLO**. Set deadlines at the outer edge and propagate/honor deadline context across supporting libraries/protocols.

### 6.2. A deadline is not an undo button

Caller cancellation or proxy timeout **does not roll back a backend transaction**. If the backend committed a write, subsequent attempts must use **idempotency/deduplication or transaction status queries**.

## 7. Which Errors Should Be Retried and Which Should Not?

A safe policy separates **failure cause** from **operation safety**.

| Error type | Retry by default? | Reason |
| --- | --- | --- |
| **DNS NXDOMAIN for bad hostname** | Usually no | Misconfiguration or nonexistent name |
| **TCP connect failure before request sent upstream** | Potentially, bounded | Unlikely to have side effects; verify failure point |
| **TLS invalid certificate / mTLS identity mismatch** | Never fix via retry | Trust/config issue needing remediation |
| **HTTP 401** | Never blindly retry same credential | AuthN invalid; handle token lifecycle separately |
| **HTTP 403** | No | AuthZ denied; retrying risks abuse noise |
| **HTTP 400/422** | Usually no | Invalid input/schema/business rules |
| **HTTP 404** | Usually no | Not a generic transient signal |
| **HTTP 409** | Depends on business protocol | May need state reconciliation, not blind retries |
| **HTTP 408** | Possibly in safe scenarios | Check what the server already processed |
| **HTTP 429** | Only per quota and `Retry-After`/budget | Immediate retries worsen rate limits |
| **HTTP 500** | Never apply globally | Backend may have executed side effects before failing on response |
| **HTTP 502/503/504 from proxy** | Possible for safe ops within budget | Must determine whether upstream received request |
| **gRPC `UNAVAILABLE`** | Possible for retryable calls within budget | Status alone is insufficient |
| **gRPC `DEADLINE_EXCEEDED`** | With caution | Deadline may have expired while server kept processing |
| **gRPC `PERMISSION_DENIED` / `UNAUTHENTICATED`** | Never retry unconditionally | Identity/authorization errors |
| **Backend overload / circuit open** | Generally reduce retries | Extra attempts crash the system faster |

This is a **guidance matrix**, not a universal mandate. Final choices depend on **HTTP semantics, business idempotency, request bodies, response lifecycles, hop visibility, SLOs, and dependency contracts**.

## 8. HTTP Methods and Idempotency

**Idempotent** means repeating an operation under the same conditions produces the same intended state impact as executing it once; it does not imply zero minor side effects like logs or metrics.

### 8.1. Method categories

| Method | Standard HTTP semantics | Behavior to verify |
| --- | --- | --- |
| **GET** | Safe/read-oriented, idempotent by HTTP spec | Do not retry if an API violates spec and GET causes key side effects |
| **HEAD** | Safe/read-oriented | Requires genuine backend support |
| **PUT** | Idempotent on resource state per standard semantics | Must clarify concurrency, versions/ETags, and workflows |
| **DELETE** | Idempotent in intended effect per standard semantics | Second response may differ; still check business logic |
| **POST** | Typically non-idempotent | Never auto-retry without an idempotency contract |
| **PATCH** | Not idempotent by default | Depends on patch document and concurrency logic |

**Do not configure mesh retries based solely on HTTP method.** An API exposing `GET /send-email` is poorly designed yet still causes side effects. Conversely, **`POST /payments`** can be designed retry-safe using idempotency keys and proper server-side deduplication.

### 8.2. Read requests also carry risks

Retrying read GETs can:

- Exhaust partner rate limits or quotas.
- Flood logging pipelines.
- Hammer an already overloaded database with heavy queries.
- Read from a **stale replica** or wrong tenant if routing drifts.
- Breach deadlines and cause cascading timeouts.

Therefore, **idempotency is necessary but not sufficient**.

## 9. Idempotency Keys for Write Operations

When an operation with side effects needs retries, the application should provide an explicit **idempotency contract** rather than leaving safety to proxies.

Example transaction creation request:

```http
POST /v1/payments HTTP/1.1
Host: payments.internal.example
Content-Type: application/json
Idempotency-Key: 8c61f833-demo-unique-operation

{"order_id":"order-001","amount_minor":25000,"currency":"VND"}
```

This is a structural example, not a real transaction. **`Idempotency-Key`** is a common API pattern, while exact header naming, size, TTL, scope, and enforcement depend on the service contract.

### 9.1. What must the server do?

1. Bind the key to **authenticated caller/tenant/operation**.
2. Store **key + request fingerprint + processing state** in an appropriately consistent store.
3. Guarantee **concurrent requests sharing the key** cannot execute twice.
4. Once complete, return the recorded outcome per policy.
5. If the same key arrives with a different body, **reject** rather than treating it as another operation.
6. Set TTL long enough for retry windows and recovery, without retaining indefinitely for no reason.
7. Maintain audits and visibility into deduplicated requests.

### 9.2. The decisive check sits in the transaction

If the server commits a payment and loses the response, a second proxy attempt with the same key receives the recorded outcome **without double-charging**. If idempotency lives only in one replica's memory, failing over to another replica still risks double-charging. Thus **persistent/concurrency-safe semantics** are needed, not just adding a header.

### 9.3. Retry keys differ from trace IDs

A **Trace ID** tracks a flow; an **idempotency key** identifies a business operation to deduplicate. They may correlate, yet never treat trace IDs as idempotency keys, as trace IDs can vary across retries or caller contexts.

## 10. Designing Time Budgets: Overall Timeout and Per-Try Timeout

Suppose an API allocates at most **900 ms** to check inventory. After subtracting network, parsing, and business logic, the proxy gets only part of that budget to call `inventory`.

Illustrative budget model:

```text
User-facing deadline:                  1200 ms
  Gateway processing + AuthN:           120 ms
  orders-api business handling:         180 ms
  inventory dependency total budget:    800 ms
  final response encoding/margin:       100 ms

inventory call:
  attempt 1: 250 ms
  backoff:    50 ms
  attempt 2: 250 ms
  backoff:    90 ms
  attempt 3: 160 ms (remaining useful budget)
  <= total 800 ms
```

These numbers are an **illustrative model**, not recommended defaults. Real designs must measure **p50/p95/p99 latency, SLOs, cross-zone variance, authentication overhead, and connection reuse**.

### 10.1. Conditional rules

- **Per-try timeout** must never push total attempts past the **remaining deadline**.
- Retry only while **useful time remains**, not simply because retry counters remain non-zero.
- Retry policies must account for **elapsed time + backoff + queueing + upstream response time**.
- Client-supplied deadlines must be bounded safely so untrusted clients cannot force **infinite timeouts** or pin resources too long.
- Once the deadline expires, **never start a new attempt**.

### 10.2. Overly short timeouts are also unsafe

Setting timeouts below normal p99 latency triggers mass retries of healthy requests, overloading upstreams and worsening latency further. **Timeouts protect budgets**, rather than forcing slow backends to run faster.

## 11. Backoff and Jitter to Prevent Synchronized Retries

Suppose 10,000 clients receive 503 simultaneously. If all retry after a **fixed 100 ms**, the system takes another massive spike right afterward.

**Exponential backoff** widens spacing across failures. **Jitter** adds controlled randomness so clients desynchronize.

### 11.1. Calculation model

```text
base_delay = 50 ms
max_delay = 2 s

exponential_cap(attempt) = min(max_delay, base_delay * (2 ** attempt))
next_delay = random_between(0, exponential_cap(attempt))

Stop retrying if:
  - retry budget exhausted, OR
  - remaining deadline insufficient, OR
  - failure is not retryable, OR
  - operation is not retry-safe
```

This is **illustrative pseudocode**, not a mandatory randomization algorithm across all service meshes. Check how your implementation handles backoff/jitter, especially if both apps and proxies retry.

### 11.2. `Retry-After` and rate limits

When a server returns **429 Too Many Requests** or **503 Service Unavailable** with **`Retry-After`**, clients may honor it per protocol where suitable. Still:

- Trust the header **only from trusted servers/gateways** and cap it reasonably.
- Never exceed the **client deadline**.
- Never use `Retry-After` to justify retrying **non-idempotent requests** lacking a contract.
- Enforce total retry quotas so queued waiting requests do not exhaust memory/connections.
- Preserve **tenant fairness** and observability.

A 429 is typically a **shed-load signal**, not an invitation to keep hammering.

## 12. Retry Budgets: Bounding by System Capacity

Setting **`maxAttempts = 3`** alone is insufficient. With 20,000 req/s baseline traffic and 80% failing twice, upstream load spikes dangerously while the backend is already degraded.

### 12.1. Two kinds of limits

1. **Per-request limit:** maximum attempts and deadline for each logical operation.
2. **Global/rolling retry budget:** within a window, retries stay capped at a fixed ratio/limit relative to original requests or total capacity.

Policy intent example:

```text
logical_request:
  attempts_total_upper_bound: 3
  deadline_ms: 800
  retry_on: transient_transport_errors_only

service_retry_budget:
  retry_attempts_must_be_bounded: true
  abort_retry_when_overloaded: true
  do_not_retry_for_authn_or_authz_failure: true
  monitor_retry_to_original_request_ratio: true
```

This is **policy intent**, not a ready Envoy/Istio/Linkerd config file. Products support retry budgets differently and may require SDK or gateway enforcement.

### 12.2. Retry budgets and fairness

One misbehaving tenant or client must not consume the entire service's retry capacity. Separate **budgets by caller/service/tenant or priority class** in multi-tenant setups. When budgets run dry, return observable errors and protect upstreams rather than hiding retries inside proxies.

## 13. Retry Amplification in Multi-Tier Architectures

Suppose each tier retries twice—up to **3 attempts** per request at that tier:

```text
Gateway -> orders-api:     up to 3 attempts
orders-api -> inventory:   up to 3 attempts per orders attempt
inventory -> database:    up to 3 attempts per inventory attempt

Worst-case downstream database attempts:
  3 * 3 * 3 = 27
for 1 original logical user request.
```

**27 is the worst case if attempts reach every tier and encounter retryable errors at each**, not a measured figure or guarantee that every request generates 27 calls.

### 13.1. Designate a single retry-owning layer

A practical strategy is assigning **one primary retry owner per dependency**:

- Gateways may retry when **upstream connects fail before dispatch**, under tight policy.
- Service client libraries often understand **idempotency and deadlines** better than the mesh.
- Mesh proxies can handle **transport retries** with strict bounds when apps cannot.
- DB drivers may have transaction retry logic; never stack them blindly with upper layers.

Document **retry ownership** so teams do not independently enable defaults unaware of other layers retrying.

### 13.2. One request can complete multiple times

If `orders-api` receives duplicate gateway retries of the same user request and executes side effects itself, blocking retries solely at `inventory` is **still insufficient**. **Entrypoint idempotency** and transaction boundaries must span every hop.

## 14. Circuit Breakers and Retries Must Coordinate

**Circuit breakers** curb sending requests to consistently failing or overloaded dependencies based on thresholds and state. Variants use **max active connections, pending requests, concurrency, ejection, or adaptive concurrency**.

### 14.1. Conceptual state model

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failures/overload threshold
    Open --> HalfOpen: Recovery probe allowed
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
```

This diagram shows the **classic circuit breaker pattern**; Envoy/mesh implementations often use **resource limits and outlier ejection** rather than providing identical three-state machines for every policy. Never assume every feature named "circuit breaker" shares identical semantics.

### 14.2. When the circuit breaker opens

Do not keep retrying the same dependency in ways that pile on load. Instead:

- Fail fast or return a controlled fallback if business logic permits.
- Reject new requests once concurrency/queue thresholds hit.
- Permit **recovery probes** at bounded rates where supported.
- Protect **critical traffic priorities** if tiered.
- Log explicitly **`circuit open`/`overflow`/`outlier ejected`** rather than generic "503."

### 14.3. Avoid unsafe fallbacks

Never route payment calls to a **test processor**, another tenant/region, or an endpoint lacking mTLS just to sidestep a circuit breaker. **Fallback targets must stay inside the same trust, data, and business policies.**

## 15. Connection Pools, Queues, and Concurrency Limits

Service mesh proxies maintain **TCP connection pools** and multiplex **HTTP/2 streams**, impacting latency, capacity, and retry behavior.

| Conceptual parameter | Risk if too low | Risk if too high |
| --- | --- | --- |
| **Max connections** | Queues and connect timeouts | Exhausts file descriptors/sockets/memory |
| **Max pending requests** | Premature rejections before true overload | Growing queues push latency past deadlines |
| **Max active HTTP requests/streams** | Underutilized capacity | Overloads backend memory/CPU |
| **Requests per connection** | Excessive new connection churn | Long-lived connections unbalance instances |
| **Idle connection timeout** | Connection churn, SNAT pressure | Idle sockets waste resources |
| **Max request duration** | Cuts valid long requests | Holds resources past deadlines |

### 15.1. Queueing before retrying

A request sitting 400 ms in a queue and retrying 400 ms more cannot meet a 500 ms user deadline. **Retry policies must account for total elapsed time.** Under queue overload, prefer **controlled fast rejection** rather than piling more requests into queues.

### 15.2. HTTP/2 is not immune to overload

HTTP/2 multiplexes many streams onto one connection, reducing TCP churn while concentrating **concurrency on the same upstream**. Bound streams/requests to real capacity; when a connection resets, assess how many streams fail and how retries react.

## 16. Outlier Detection: Avoiding Failing Endpoints Without False Isolation

**Outlier detection** spots endpoints exhibiting anomalous failure rates and **temporarily ejects them from load balancing** per policy.

Example:

- `inventory-v2` `replica-1` returns consecutive 503s due to DB connection errors.
- Other replicas remain healthy.
- The data plane stops selecting `replica-1` for a window and periodically checks recovery.

### 16.1. Risks

- Overly sensitive thresholds cause **mass ejection** when backends slow down together.
- Small replica counts mean ejecting one replica cuts capacity sharply.
- Universal **RBAC/mTLS policy** errors across all replicas can be misdiagnosed as unhealthy endpoints.
- If every endpoint gets ejected, some implementations enter **panic mode or fallback behavior**; know exact product behavior.
- App-level 5xx metrics alone fail to distinguish **client bugs**, overload, and server failures.

### 16.2. Pairing with readiness

Kubernetes **readiness probes** decide whether a Pod belongs in endpoints per health checks. Outlier detection is the **proxy's traffic-driven judgment**. They complement rather than replace each other. If an endpoint is unready due to broken dependencies, do not mask it with infinite retries.

## 17. Rate Limiting, Quotas, and Load Shedding

**Rate limits** bound request frequency, **concurrency limits** bound simultaneous execution, and **load shedding** drops excess work under overload.

### 17.1. Where to enforce limits?

- **Public ingress:** per client/user/IP/credential, curbing abuse and keeping fairness.
- **Service-to-service:** per workload identity, namespace, tenant, API route, and priority.
- **External partner egress:** bounded by partner contracts/quotas.
- **Sensitive operations:** amount/transaction velocity or business-specific guardrails.
- **Dependency concurrency:** cap simultaneous active work against DBs/APIs.

### 17.2. 429, 503, and retry reactions

When rate limiting returns **429**, clients should slow down and retry conditionally within budgets. When overload returns **503**, proxy retry storms worsen matters. Always:

1. Enforce **retry budgets**.
2. Retry only **semantically eligible errors**.
3. Honor **`Retry-After`** when trusted and within remaining time.
4. Apply **upstream backpressure** rather than unbounded queues.
5. Preserve **fairness** across tenants/critical flows.
6. Monitor **original request rate vs. attempt rate**.

## 18. Load Balancing and Retries Shift Load Distribution

Common endpoint selection algorithms include **round robin, least requests, random, locality-aware, and consistent hashing**. Each has trade-offs.

### 18.1. Retries can target the same or a different endpoint

A retry attempt may hit a **different endpoint** if policy/upstream LB permits. That avoids a sick replica yet risks inconsistency if:

- Replicas hold unsynchronized **local state**.
- Apps rely on **session affinity** without shared state.
- Requests have tenant pinning or data residency constraints.
- Outlier detection/traffic splitting sends retries to another subset.

**Retry routing must preserve trust domains, tenants, data bounds, and side-effect semantics.** Never let a second attempt bypass AuthZ or jump to an unauthorized cluster.

### 18.2. Consistent hashing is not an identity policy

A cookie or header used for sticky-session hashing may come from the client. Unchecked, it can be manipulated to skew load. **Never treat a consistent-hash key as proof of user authorization.**

## 19. Locality, Zone-Aware Routing, and Failover

Preferring the local zone reduces latency and cross-zone costs, yet zone failures require a **failover** plan.

```mermaid
flowchart TD
    OA["orders-api Zone A"]
    IA["inventory-api Zone A"]
    IB["inventory-api Zone B"]
    IC["inventory-api DR Region"]
    P["Traffic policy\nlocality + failover"]
    OA --> P
    P -->|"Preferred"| IA
    P -->|"Conditional failover"| IB
    P -. "DR only if approved" .-> IC
```

### 19.1. Before enabling cross-region failover

- Is the data/tenant permitted in the backup region?
- Are **mTLS trust bundles and service identities** valid cross-region?
- Do JWT **issuers/audiences/tenants** stay valid?
- Do routes, NetworkPolicy, cloud SGs, firewalls, and DNS permit the failover path?
- Are there **data residency, privacy, or compliance** restrictions?
- Do transactions need **cross-region synchronized idempotency stores/DB state**?
- Do costs and latency stay inside SLOs?

**Failover must never become blanket access to any endpoint capable of returning 200.**

## 20. Traffic Splitting, Canaries, and Retry Policies

Service meshes commonly split traffic between **stable and canary** subsets, e.g., 95% stable and 5% canary.

### 20.1. Interpreting the percentages accurately

- The 95/5 ratio typically governs **routing decisions** made by proxies per rules.
- If requests retry, **extra attempts** skew upstream attempt ratios away from logical request ratios.
- If the canary emits more errors, retries can redirect extra load onto it or push extra load onto stable.
- Small sample sizes will not reflect an exact 95/5 split.

### 20.2. Canary policies

1. Define whether **logical requests** or **upstream attempts** measure split ratios.
2. Keep **safe retry rules** aligned or explicitly documented for the canary.
3. Never let retries mask all canary 5xx errors during quality evaluation.
4. Track metrics by **subset, destination workload, attempt number, and final user response**.
5. Set clear stop/rollback thresholds rather than looking solely at post-retry error rates.
6. Verify authZ/mTLS on every subset.
7. Avoid mirroring **side-effecting operations** without data isolation and shadow-safe design.

### 20.3. Request mirroring creates new traffic

Mirroring dispatches **request copies** to another service for observation; if that backend writes databases, sends emails, or charges cards, business effects duplicate even though mirrored responses are dropped. Mirror requests only when targets are designed **not to cause real side effects** or sit inside isolated sandboxes.

## 21. gRPC: Retries Depend on Stream State

gRPC runs over HTTP/2 with distinct **status codes** like `UNAVAILABLE`, `DEADLINE_EXCEEDED`, `RESOURCE_EXHAUSTED`, `INTERNAL`, and `PERMISSION_DENIED`.

### 21.1. Unary RPC vs. streaming

- **Unary RPC:** one request, one response; retryable if the method is explicitly **idempotent/retry-safe**.
- **Client streaming:** caller already sent partial data; automatic retries risk resending or repeating side effects.
- **Server streaming:** caller already received partial responses; restarting from scratch creates duplicate records.
- **Bidirectional streaming:** two-way state is complex, usually requiring **application resume protocols**.

### 21.2. Commitment and transparent retries

Some gRPC clients support configurable retries or transparent retries under narrow conditions. Still, **never apply one retry rule across all gRPC methods**, and do not assume proxies understand stream contents or business commits.

**Partially streamed responses** require extreme care. Recovery typically requires **sequence numbers, offsets, checkpoints, deduplication, or resume tokens**.

### 21.3. gRPC deadlines

gRPC supports deadlines and propagation across languages/runtimes. Coordinate **caller deadlines, proxy timeouts, and server cancellation** so backends stop wasted work. **`DEADLINE_EXCEEDED`** does not prove the server never committed changes.

## 22. WebSockets, SSE, and Long-Lived Connections

Flows like **WebSockets**, **Server-Sent Events (SSE)**, gRPC streaming, and long polling behave differently from short HTTP requests.

### 22.1. Issues with proxy-level retries

- Upgraded/streaming connections hold **state and exchanged data**.
- Proxies cannot recreate full stream semantics by blindly retrying a TCP connection.
- Idle timeouts and connection lifetimes affect heartbeats/reconnects.
- Reconnecting clients may receive **duplicate messages** or miss events without offsets.
- Load balancing with sticky sessions and rollout draining must be tested.

### 22.2. Application-owned recovery

Design **reconnect protocols, resume tokens, last-event IDs, idempotent handling, and bounded backoff** in the application rather than turning on generic HTTP retries for streaming routes.

### 22.3. HTTP/3/QUIC

If ingress supports HTTP/3/QUIC, transport retries and connection migration follow different semantics than HTTP/1.1 over TCP. The mesh may terminate QUIC at the gateway and use HTTP/2/TCP upstream. Map **protocol termination** and exact retry limits per hop.

## 23. Security Traffic Policy: Never Retry Wrong Identities

A service mesh can check **mTLS peer identities** and **JWT/authZ policies** at ingress/sidecar/ztunnel/waypoint depending on architecture.

### 23.1. Failures you must never "fix" via retries

- **TLS certificate unknown CA / expired / SAN mismatch**.
- **mTLS principal disallowed by policy**.
- **JWT invalid signature, issuer/audience mismatch, or expired token**.
- **HTTP 401/403** from insufficient permissions.
- **Tenant mismatch** or unauthorized user.
- **Destination outside trust domain** or unapproved backup region.

If retrying against another endpoint returns 200, ensure **that endpoint enforces identical authentication, authorization, and data boundaries**. Never use "insecure fallback" to plaintext when mTLS fails.

### 23.2. Token forwarding

An access token issued for **`inventory-api`** must never be forwarded automatically to **`external-partner-api`** during a retry or failover. Check **audience, issuer, scope, holder-of-key/sender constraints**, and outbound header sanitization at proxies.

### 23.3. Host/SNI and certificate identity

When routing multiple upstreams under one service, know **SNI/Host/authority, TLS server certificates, and expected destination identities**. Retrying onto a different IP without validating hostname/identity risks MITM or misdelivery to the wrong app.

## 24. Coordinating NetworkPolicy, Firewalls, and Traffic Policies

**Kubernetes NetworkPolicy** enforces L3/L4 rules by Pod/namespace selectors. **Mesh routing/retry policies** operate at L7 within protected data planes. Both must align.

| Layer | Decision | Example |
| --- | --- | --- |
| **Cloud network firewall/SG** | Can clusters/nodes/subnets reach one another? | Only gateway → private node/service path |
| **Kubernetes NetworkPolicy** | Which Pods connect to which Pods/ports? | `orders-api → inventory-api` TCP/8080 |
| **mTLS** | Is the peer a trusted workload identity? | `orders/prod` principal |
| **Mesh authorization** | May that service identity call the route? | `orders` may GET stock |
| **Traffic routing/retry** | Endpoint selection, attempt count, deadline | No retry on `POST /charge` lacking idempotency |
| **App AuthZ** | Does the request have rights to the resource/tenant? | Order belongs to user |
| **DB/transaction protection** | Prevent double commits on retries? | Unique operation key + transactional state |

### 24.1. Never treat NetworkPolicy as an L7 retry policy

Standard NetworkPolicy does not define retry attempts, HTTP statuses, or per-try timeouts. Conversely, mesh traffic policies do not inherently stop **`hostNetwork`, unmanaged workloads, `NodePort`, secondary interfaces**, or all bypasses.

### 24.2. Ports and Service routing

When a Pod calls Kubernetes Service **port 80** backed by **targetPort 8080**, enforcement points can observe different ports/IPs due to proxy/service NAT. Inspect **actual CNI dataplane, sidecar interception, endpoint discovery, and Service port mapping** before declaring rules correct.

## 25. Egress Gateways and Partner Connectivity

Organizations may mandate all partner traffic traverse an **egress gateway** for DNS/TLS controls, service identity, auditing, and source-IP policies.

```mermaid
flowchart LR
    A["payments-api\nmTLS identity"]
    L["Mesh outbound data plane\nretry policy"]
    E["Approved egress gateway\nTLS/allowlist/logging"]
    N["NAT / Firewall\nPublic egress IP"]
    P["Partner payment API"]
    A --> L --> E --> N --> P
```

### 25.1. Additional retry checks at egress

- Does the partner enforce **rate limits/quotas** and `Retry-After`?
- Is there an **idempotency contract** for POST/charge calls?
- Does the **source IP allowlist** cover all HA/DR gateways?
- Do outbound credentials match the partner's **audience and trust**?
- Does policy accommodate changing DNS/CDN IPs?
- Is routing through the egress gateway truly **enforced**, or can Pods hit the Internet directly?
- Do gateway logs accidentally capture **Bearer tokens, API keys, or PII**?

### 25.2. An egress gateway alone is not a complete Internet firewall

If NetworkPolicy/cloud routes still permit direct Pod Internet access, a compromised app can skip the gateway. **Block bypasses via dataplane and network policies**, verified using authorized test workloads.

## 26. Istio `VirtualService`: Illustrating Routing, Timeouts, and Retries

The example below uses **illustrative Istio `VirtualService` structure**, without guaranteeing identical fields, API versions, or defaults across all clusters. Verify **installed CRDs, API versions, destination hosts, service ports, traffic policies, and mesh visibility** in your cluster.

Goal: requests to `inventory-api` from `orders` route to the matching Kubernetes Service with a bounded timeout and retries limited to specific transport errors.

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: inventory-route
  namespace: inventory
spec:
  hosts:
    - inventory-api.inventory.svc.cluster.local
  http:
    - match:
        - uri:
            prefix: /v1/stock
      route:
        - destination:
            host: inventory-api.inventory.svc.cluster.local
            port:
              number: 8080
      timeout: 800ms
      retries:
        attempts: 2
        perTryTimeout: 300ms
        retryOn: connect-failure,refused-stream
```

**Read carefully:**

- In the example, **`attempts`** follows that product/version's retry semantics; never assume it automatically caps total network attempts across all layers.
- **`timeout`** is the route-level limit and must coordinate with **caller deadlines** and other hops.
- **`connect-failure`/`refused-stream`** still require checking **whether the upstream received the request** per protocol/scenario.
- Matching **`prefix: /v1/stock`** can span multiple HTTP methods/paths; **never apply blindly to side-effecting POST/PATCH/DELETE**. In real deployments, separate **retry-safe methods and routes** explicitly; if policy lacks expressiveness, let the application own retries.
- This policy does not replace **`PeerAuthentication`, `AuthorizationPolicy`, or API resource authorization**.
- Use only on endpoints whose business contract confirms retry safety.

### 26.1. Separate methods and routes

If `/v1/stock` serves both GET and PATCH, one prefix-wide retry rule risks retrying PATCH unintentionally. Design instead:

- Route **`GET /v1/stock`** with bounded retries.
- Route **`PATCH /v1/stock`** with zero automatic proxy retries unless idempotency and failure modes are explicitly handled.
- Catch-all routes get **finite timeouts**, without inheriting retries by default.

### 26.2. Do not look only at YAML

When testing, verify **configs reached the right proxies, routes matched, and actual mesh traffic traversed proxies**, not merely that Kubernetes accepted the CRD.

## 27. Istio `DestinationRule`: Connection Limits and Outlier Detection

A **`DestinationRule`** specifies destination-level traffic policies such as load balancing, connection pools, and outlier detection, depending on Istio version/config.

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: inventory-destination
  namespace: inventory
spec:
  host: inventory-api.inventory.svc.cluster.local
  trafficPolicy:
    loadBalancer:
      simple: LEAST_REQUEST
    connectionPool:
      tcp:
        maxConnections: 100
      http:
        http1MaxPendingRequests: 100
        http2MaxRequests: 200
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 50
```

**These numbers are academic placeholders**, not production recommendations. Benchmark and test every parameter against replica counts, connections/streams, SLOs, and your Envoy version's outlier behavior.

### 27.1. When to reconsider settings?

- Inventory runs **1 replica**: ejecting that endpoint leaves zero backends.
- All replicas share authorization errors: outlier ejection cannot fix bad policies.
- Upstreams hold **long-running gRPC streams**: max requests/streams must fit.
- Retry load is surging: **retry budgets** and concurrency throttling are needed, not just ejection.
- Multi-zone clusters: locality/outlier ejection can shift traffic cross-zone, affecting cost and data residency.

## 28. Istio `PeerAuthentication` and `AuthorizationPolicy`: Independent from Retries

Strict namespace mTLS in Istio's model:

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: require-mtls
  namespace: inventory
spec:
  mtls:
    mode: STRICT
```

Workload-identity-based authorization for reading stock:

```yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: allow-orders-read-stock
  namespace: inventory
spec:
  selector:
    matchLabels:
      app: inventory-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/orders/sa/orders-api
      to:
        - operation:
            methods: ["GET"]
            paths: ["/v1/stock/*"]
            ports: ["8080"]
```

**Never copy these two manifests unchecked.** Verify:

- Real workload identity format/trust domain (never assume all meshes use **`cluster.local`**).
- Exact app/ServiceAccount/labels/ports/paths matching.
- Sidecar/ambient/waypoint enforcement supports L7 **`methods`/`paths`** checks at the expected location.
- How the **`ALLOW`** rule interacts when multiple policies select the workload.
- Plaintext/network bypasses are blocked along alternate paths.
- Essential DNS/metrics/health traffic is unaffected.
- **Retried requests never assume a different identity or forward tokens to the wrong target.**

### 28.1. L7 AuthZ does not replace business AuthZ

A proxy may let `orders-api` call `GET /v1/stock/*`, yet `inventory-api` must still verify **SKU/tenant/resource ownership** if required by business logic. Retrying a mesh-allowed request never grants higher privileges.

## 29. Linkerd, Envoy, and Other Mesh Models

Not every service mesh uses identical CRDs or retry defaults:

| Topic | What to verify in your product |
| --- | --- |
| **Istio/Envoy** | `VirtualService`/`HTTPRoute`, `DestinationRule`, proxy route configs, retry predicates, stats, outliers |
| **Linkerd** | Which version/API implements retry policies, route matching, timeouts, mTLS identity, policy enforcement |
| **Gateway API/mesh integrations** | `HTTPRoute`/`GRPCRoute` and retry/filter support per implementation/version |
| **Ambient/sidecarless mesh** | L4 identity at node-level proxy and L7 enforcement at waypoints/gateways |
| **Client-side SDKs** | Built-in retries/deadlines, gRPC retry service configs, backoff |
| **Cloud API gateways/LBs** | Upstream retry defaults, timeout behavior, rate limits, and logs |
| **External egress firewalls/proxies** | TLS origination/passthrough, route limits, external-hop retries |

**Feature names do not prove identical semantics.** One product may lack retry budgets/native FQDNs or skip per-route L7 policies in certain dataplane modes. Check docs/capabilities of **your exact version** and run positive/negative tests.

### 29.1. Never stack retry policies without auditing

When migrating from sidecar to ambient or changing gateways, a policy assumed active might **not apply to the new traffic path**. Verify enforcement at the **data plane** and watch attempts/latency, not merely CRD presence.

## 30. Security: Retries, Replay, and Anomaly Trails

Automatic retries intentionally repeat requests. In security, distinguish them from **malicious replay**, though both produce duplicate requests.

### 30.1. Replay protection and idempotency

- **Idempotency keys:** stop re-executing business actions when requests repeat.
- **Nonces/`jti`/replay caches:** restrict reuse of signed assertions/requests per protocol.
- **Token expiry/audience/sender binding:** protect credentials on intended hops.
- **Trace/request IDs:** assist correlation and investigation without blocking replay themselves.
- **Rate/concurrency limits:** curb abuse and retry storms.

These controls complement each other rather than **replacing one another**. A leaked valid bearer token can still be replayed within its lifetime unless sender-constrained or otherwise mitigated.

### 30.2. Never retry AuthN/AuthZ denials

When an initial attempt returns **401/403**, resending the exact same request/token rarely helps, instead adding load and masking identity errors. If a token expired, the client can **refresh tokens via a protected mechanism** and issue a new request when business rules allow; never let proxies bypass authentication or swap tokens silently.

### 30.3. Auditing logical requests and attempts

Logs should include **operation IDs** and **attempt numbers**. If a POST executes twice, you must be able to tell whether it was a valid retry, client duplicate, proxy double-dispatch, async redelivery, or fraudulent behavior.

## 31. Data Protection and Failover Policies

Retries and upstream failover can send **data to a different endpoint**. A mesh may be trusted inside one cluster while failover routes point into another environment.

Safety questions:

1. Do all selectable endpoints share the same **data classification and tenant boundaries**?
2. Do all enforce **mTLS identity verification and API AuthZ**?
3. Are credentials used only with matching **audiences/destinations**?
4. Are there **DNS, certificate SAN, SNI, or trust bundle** differences across regions?
5. Is user/payment data legally allowed in that failover region?
6. Do logs/traces in the backup region honor **retention and privacy** policies?
7. Is the idempotency store synchronized tightly enough to avoid double commits after failover?
8. Are **plaintext fallbacks or direct IPs** outside gateways blocked?

**Never treat failing over to a less-secure destination as a valid recovery technique.**

## 32. Pseudopolicy: Defining Boundaries for a Safe API

The config below is a **vendor-neutral design pattern**, not an executable Kubernetes/Istio manifest:

```yaml
policy_id: INVENTORY-READ-RETRY-SAFE
source_identity: spiffe://corp.example/ns/orders/sa/orders-api
destination_identity: spiffe://corp.example/ns/inventory/sa/inventory-api
route:
  method: GET
  path_prefix: /v1/stock/
transport:
  require_verified_mtls: true
  prohibit_plaintext_fallback: true
authentication:
  validate_expected_peer_identity: true
authorization:
  enforce_resource_access_at_application: true
  deny_cross_tenant_access: true
retry:
  enabled: true
  only_on_transient_transport_errors: true
  no_retry_on_401_403: true
  max_additional_attempts: 2
  per_try_timeout_ms: 250
  overall_deadline_ms: 800
  bounded_backoff_with_jitter: true
  retry_budget_policy: inventory-backend-budget
  stop_when_circuit_open: true
failover:
  allowed_localities: ["zone-a", "zone-b"]
  require_same_trust_and_data_policy: true
observability:
  log_logical_operation_id: true
  log_attempt_count_and_error_class: true
  redact_tokens_and_sensitive_payloads: true
```

For **`POST /charge`**, a separate policy is mandatory; you cannot simply change the method in the template above. Designs normally favor **application-level idempotency + server-side transaction state** and strict control over retrying after lost responses.

## 33. Observability: Measuring Logical Operations Separately from Upstream Attempts

A dashboard can report **99.9% request success** post-retry while the backend absorbs double the traffic. Measuring only final results hides simmering incidents.

### 33.1. Minimum metrics

| Metric | Purpose |
| --- | --- |
| **Logical request rate** | Operations initiated by callers/users |
| **Upstream attempt rate** | Total upstream dispatches from proxies, including retries |
| **Retry attempts / original requests** | Amplification factor and retry budget consumption |
| **Retry success rate** | Are retries genuinely recovering transient errors? |
| **Retry reason distribution** | Connect failures, resets, 503s, timeouts, gRPC statuses |
| **End-to-end latency p50/p95/p99** | User experience, not merely per-attempt proxy latency |
| **Per-attempt latency** | Which attempt/hop is slow? |
| **Timeouts and deadlines exceeded** | Where is the budget being burned? |
| **Circuit breaker overflows/opens** | Is the dependency protected or overloaded? |
| **Outlier ejections** | Which replicas were ejected and why? |
| **Pending requests / active connections** | Queueing and concurrency |
| **Rate-limited / rejected counts** | Backpressure and fairness |
| **mTLS handshake/identity failures** | Trust, certificate, or mesh configuration errors |
| **AuthN/AuthZ denies by caller and route** | Are requests rejected legitimately or erroneously? |
| **Locality/subset distribution** | Is canary/failover drifting from targets? |
| **Resource/tenant duplicate operations** | Were side effects executed multiple times? |

### 33.2. Label metrics without cardinality explosions

Use **service, route template, status class, normalized source identity, locality, and policy ID**. Never push **raw user IDs, arbitrary URLs, request IDs, or idempotency keys** into high-cardinality metric labels. Use logs/traces for per-request correlation.

### 33.3. Never look only at HTTP 200

A proxy might fail over from an unhealthy canary to stable and return 200. Users see no error yet **the canary remains broken**. Monitor **attempt-level errors**, not just final HTTP statuses.

## 34. Illustrative Event Log

```json
{
  "event_time": "2026-11-28T08:15:00Z",
  "logical_operation_id": "inventory-read-demo-001",
  "trace_id": "trace-demo-001",
  "caller_identity": "spiffe://corp.example/ns/orders/sa/orders-api",
  "destination_identity": "spiffe://corp.example/ns/inventory/sa/inventory-api",
  "method": "GET",
  "route_template": "/v1/stock/{sku}",
  "policy_id": "INVENTORY-READ-RETRY-SAFE",
  "mtls_peer_verified": true,
  "authorization_decision": "allow",
  "overall_deadline_ms": 800,
  "upstream_attempts": 2,
  "retry_reasons": ["connect_failure"],
  "retry_budget_allowed": true,
  "first_attempt_result": "connect_failure",
  "final_http_status": 200,
  "final_elapsed_ms": 412,
  "raw_token_logged": false,
  "request_body_logged": false
}
```

This is a **custom illustrative schema**, not default Envoy/Istio log output. Real investigations often require **per-attempt tracing spans, proxy access logs, application operation logs, service identities, and business transaction states** to reconstruct exact events.

### 34.1. Never log credentials

Never log raw **JWT/access tokens, API keys, mTLS private keys, sensitive idempotency keys, full payment payloads, or PII**. For correlation, use managed hashes/IDs with tight retention and access controls.

## 35. Diagnosing Route, mTLS, or Retry Failures

```mermaid
flowchart TD
    A["User/API reports timeout, 503, or duplicate request"]
    B{"Routed to right\nservice/subset/zone?"}
    C{"mTLS + identity +\nJWT/AuthZ pass?"}
    D{"Already processed\nupstream?"}
    E{"Is failure\nretry-safe?"}
    F{"Deadline/budget and\nbackend capacity remain?"}
    G["Bounded retry or\nerror per contract"]
    X["Fix route/DNS/Service discovery,\nnever open wildcard bypass"]
    Y["Fix certs/trust/permissions,\nnever retry 401/403"]
    Z["Investigate transaction state,\nidempotency/replay"]
    N["Return safe error/fallback;\ndo not retry"]
    V["Correlate proxy metrics,\napp logs, and traces"]
    A --> B
    B -- No --> X --> V
    B -- Yes --> C
    C -- No --> Y --> V
    C -- Yes --> D
    D -- Committed or uncertain --> Z --> V
    D -- Proven unprocessed --> E
    E -- No --> N --> V
    E -- Yes --> F
    F -- No --> N --> V
    F -- Yes --> G --> V
```

**The "proven unprocessed" branch is a very high bar.** On many network failures, the proxy **cannot be certain** whether the backend committed. Under uncertainty, retry only if the operation holds an **idempotency contract** or zero side effects are proven.

### 35.1. Distinguishing by symptom

| Symptom | Possibility | What to inspect |
| --- | --- | --- |
| **Immediate 503 from sidecar** | Missing endpoints, circuit overflow, or route error | Proxy response flags, endpoint discovery |
| **TLS handshake failure** | CA/SAN/trust domain, expired cert | mTLS peer identity/trust bundle |
| **401/403 after successful network connect** | AuthN/AuthZ policy | JWT issuer/aud, mesh policy, app RBAC |
| **504 or `DEADLINE_EXCEEDED`** | Overall/per-try timeout, slow backend | Deadline propagation, attempts, queue time |
| **Retry attempts spike as 5xx rises** | Retry storm | Original vs. attempt rate and budgets |
| **Final 200 yet DB load surges** | Hidden retries or multi-tier retries | Trace spans/connection counts |
| **POST executed twice** | Missing idempotency/double dispatch | Operation ID, DB transaction journal |
| **Only canary fails** | Canary config or dependency | Subset metrics, mTLS/AuthZ |
| **Only one AZ fails** | Locality/route/cert/firewall/health | Zone endpoints, failover rules |
| **gRPC streams drop post-rollout** | Timeout/connection draining/retry mismatch | Stream lifecycle, gRPC status |
| **429 from partner API** | Rate limit/quota | `Retry-After`, allowed rate, egress logs |
| **Connection pool overflow** | Queue/concurrency/capacity | Pending/active requests, circuit metrics |

## 36. Read-Only Configuration Inspection and Observation

Examples apply to a cluster or mesh where you hold **authorized admin read access**. Goals are observation only, without altering policies or generating out-of-scope traffic. Resource names and commands vary by tool version.

### 36.1. Kubernetes: inspect policies and endpoints

```bash
# Inventory traffic-policy resources in a cluster with matching CRDs.
kubectl -n inventory get virtualservices
kubectl -n inventory get destinationrules
kubectl -n inventory get peerauthentications
kubectl -n inventory get authorizationpolicies

# Read stored config YAML without altering cluster state.
kubectl -n inventory get virtualservice inventory-route -o yaml
kubectl -n inventory get destinationrule inventory-destination -o yaml

# Inspect Pods and service endpoints to match against routes.
kubectl -n inventory get pods -o wide --show-labels
kubectl -n inventory get services -o wide
kubectl -n inventory get endpointslices
```

**CRDs exist only if the mesh supports/installed them.** A CRD existing does not prove proxies received or matched the policy; inspect the proxy data plane.

### 36.2. Istio-specific inspection with authorized tools

```bash
# Illustrative observation commands; syntax and flags vary by version.
istioctl proxy-status

# Read route config pushed to the selected proxy in an authorized environment.
istioctl proxy-config routes deploy/orders-api -n orders

# Inspect clusters/endpoints to verify destinations and locality.
istioctl proxy-config clusters deploy/orders-api -n orders
istioctl proxy-config endpoints deploy/orders-api -n orders
```

`istioctl proxy-config` may require a specific Pod name rather than a Deployment depending on version/usage. If a command rejects a Deployment name, pick an **exact Pod name** per tool guidance; never assume a route does not exist merely because of a CLI syntax error.

### 36.3. Testing destination apps in the lab

```bash
# Status read request against an approved lab endpoint.
curl -I -v https://inventory.lab.example/health

# Verify TLS server identity with approved hostname/SNI.
openssl s_client \
  -connect inventory.lab.example:443 \
  -servername inventory.lab.example \
  -verify_hostname inventory.lab.example \
  -verify_return_error
```

- `curl -I` sends `HEAD`; endpoints disallowing `HEAD` may return `405`.
- Supply an appropriate trusted CA bundle for private PKIs to validate fully.
- Never enable **insecure TLS verification** just to make tests "pass."
- Never send real payment POSTs or intentionally trigger outages to count retries.

## 37. Runbook for Retry Storms or Recovery Failures

### Step 1 — Identify the nature of the failure

- Did user-facing error rates/latency spike, or only backend attempt counts?
- Did a deployment, route policy, gateway version, or certificate rotation just occur?
- Is the failure confined to **one destination, subset, zone, tenant, or mesh-wide**?
- Is the backend **overloaded**, still within capacity, or rejecting via TLS/AuthZ?
- Are there duplicate side effects requiring business incident handling?

### Step 2 — Preserve evidence

Collect **logical request IDs, per-attempt traces, proxy response flags, mTLS peer identities, retry reasons, route versions, circuit/connection limits, endpoint health, application commit status, and timestamps**.

Never copy tokens, private keys, or full sensitive payloads into tickets.

### Step 3 — Curb load amplification

When approved under the incident runbook:

1. **Reduce or disable amplifying retries**, keeping mTLS/AuthZ intact.
2. Bound upstream concurrency/queues and request rates.
3. Throttle anomalous callers/tenants if policy and impact allow.
4. Fix the actual failing dependency instead of hiding 503s with retries.
5. Inspect circuit breaker/outlier behavior and remaining endpoint capacity.
6. Retain **finite deadlines**; never remove timeouts entirely.
7. Never divert traffic to insecure or cross-tenant endpoints to "recover."

### Step 4 — Handle side effects

If payment/write requests may have run multiple times:

- Pause **automatic retries lacking idempotency contracts**.
- Inspect **transaction journals and deduplication stores**.
- Distinguish duplicate requests, double charges, duplicate events, and duplicate responses.
- Execute business-approved **reconciliation/compensation**, never ad-hoc re-sending or manual financial rollbacks.
- Notify incident owners and preserve audit trails.

### Step 5 — Controlled recovery

- Test routes/mTLS/AuthZ with both valid callers and callers expected to be denied.
- Verify original request rate, attempt rate, p95/p99 latency, 5xx/429s, backend CPU, and DB connections.
- Test on a canary or workload subset before broad rollout.
- Verify idempotency/deduplication using duplicate requests in the lab.
- Record policy/incident timeline, thresholds, owners, rollback steps, and follow-up actions.

## 38. Eight Real-World Scenarios

### 38.1. Case A — Retrying GET overcomes a transient connect failure

**Context:** an `inventory-api` replica restarts; a GET encounters a connect failure before the upstream receives the request. Mesh policy allows bounded retries onto another endpoint.

**Analysis:** read operation has a safe contract, budget/deadline remain, and the alternate endpoint shares trust domain/tenant.

**Expected result:** user receives a valid response; metrics record **`original operation=1`, `upstream attempts=2`** with zero unintended side effects. Investigate why the replica failed instead of treating retry success as a root fix.

### 38.2. Case B — Payment POST double-charges

**Context:** `payments-api` commits a transaction then times out returning the response; a namespace-wide policy causes the proxy to retry the POST.

**Cause:** missing idempotency key/deduplication or overly broad route matcher.

**Remediation:** stop auto-retrying non-idempotent POSTs, split routes by method/operation; implement **transaction-safe idempotency** and reconciliation. Never equate HTTP 504 with "unprocessed request."

### 38.3. Case C — 503 triggers a three-tier retry storm

**Context:** gateway retries 2 times, `orders-api` retries 2 times, `inventory` client retries 2 times; `inventory` overloads and latency climbs.

**Cause:** unclear retry ownership, amplified total attempts.

**Remediation:** pick one owning layer, global budgets, backoff/jitter, concurrency caps, load shedding, and original-vs-attempt dashboards. Ensure no catch-all fallback bypasses controls just to lower errors.

### 38.4. Case D — Proxies keep retrying mTLS failures

**Context:** `inventory-api` rotates its certificate and some callers hit **`unknown_ca`**; a broad retry policy triggers floods of failing TLS handshakes.

**Cause:** trust bundle/issuer propagation mismatch; retries cannot fix credential mismatches.

**Remediation:** restore **CA/trust bundles, certificate SANs, and identities**; never drop TLS verification or switch to plaintext. Exclude mTLS errors from retry predicates where supported.

### 38.5. Case E — Retries mask a 5% canary's failures

**Context:** canary emits frequent 503s; the mesh retries onto stable and returns 200. Dashboards showing only end-user 200s pass the canary.

**Cause:** lacking **attempt-level/subset telemetry**.

**Remediation:** track errors and attempts per subset, define rollback criteria, and prevent retries from masking release regressions.

### 38.6. Case F — Partner returns 429 yet egress keeps retrying

**Context:** an external partner enforces req/s caps, and the gateway immediately retries 429s under a broad 5xx/429 policy.

**Analysis:** repeated retries deepen quota exhaustion and risk longer blocks.

**Remediation:** enforce client-side quotas, bounded `Retry-After`, rate/fairness/retry budgets, and stop when deadlines expire. Never forward tokens to unauthorized alternate endpoints.

### 38.7. Case G — Failover into an unauthorized region

**Context:** primary region overloads; destinations fail over to a DR region whose database lacks synced idempotency state or cannot legally process that tenant's data.

**Risks:** duplicate transactions, data residency breaches, and authorization violations.

**Remediation:** constrain allowed localities/trust domains/tenant data policies; test DR for **idempotency store consistency, cert trust, and IAM** before enabling.

### 38.8. Case H — Timeout rollout severs gRPC streams

**Context:** a team applies one HTTP route timeout across both unary and streaming RPCs, cutting long-lived gRPC streams and triggering mass simultaneous client reconnects.

**Cause:** failing to separate long-lived stream semantics from per-request deadlines.

**Remediation:** route-specific timeout/stream handling, jittered reconnect budgets, resume tokens/checkpoints; test connection draining and avoid message duplication on replay.

## 39. Traffic Policy and Safe Retry Testing Matrix

| ID | Lab/authorized test condition | Expected result |
| --- | --- | --- |
| **T01** | Normal `inventory` GET | One logical request, one upstream attempt |
| **T02** | Connect failure prior to upstream receiving GET | Bounded retry succeeds, accurate trace |
| **T03** | Continuous connection failures on GET | Stops at max attempts/budget, no infinite loop |
| **T04** | Overall deadline shorter than per-try timeout | Never initiates attempts exceeding remaining deadline |
| **T05** | Per-try timeout occurs | Retries only if business semantics and budget permit |
| **T06** | Upstream returns 401 | Never retries same token; clear AuthN logs |
| **T07** | Upstream returns 403 | Never retries or falls back to an un-authorized endpoint |
| **T08** | Upstream cert has wrong CA/SAN | TLS rejects without dropping verification |
| **T09** | Client lacks allowed mTLS principal | Mesh denies; retries do not change identity |
| **T10** | Charge POST lacks idempotency contract | Mesh automatic retry stays disabled |
| **T11** | Charge POST with duplicate idempotency key | Backend executes side effect only once |
| **T12** | Duplicate key with altered body | Backend rejects per contract |
| **T13** | Two concurrent requests sharing idempotency key | Transaction-safe deduplication |
| **T14** | Backend commits then loses response | Caller safely queries status or replays |
| **T15** | Gateway and app both retry in lab | Amplification detected and capped |
| **T16** | Mass clients receive 503 simultaneously | Jitter/budget prevents synchronized retry storm |
| **T17** | Backend returns 429 with reasonable `Retry-After` | Backs off within budget/deadline |
| **T18** | Backend overload hits circuit limits | Sheds load instead of inflating retries |
| **T19** | Outlier endpoint fails repeatedly | Ejected per policy while preserving remaining capacity |
| **T20** | All endpoints fail | Never fails over to insecure/unapproved target |
| **T21** | Requests hit canary/stable split | Distinguishes logical ratio from attempt distribution |
| **T22** | Canary 5xx high yet post-retry final 200 | Canary attempt-level errors still trigger alerts |
| **T23** | Retried request hits another zone | Tenant, data residency, and mTLS remain valid |
| **T24** | Cross-region DR lacks idempotency state | Blocked/guarded or safe per contract |
| **T25** | Client token scoped only to service A | Never forwarded to service B on fallback |
| **T26** | Gateway egress policy while Pod tries direct outbound | Blocked by network restrictions |
| **T27** | Kubernetes NetworkPolicy denies destination | Mesh retries cannot bypass L3/L4 deny |
| **T28** | gRPC `UNAVAILABLE` on unary read-only RPC | Bounded retry while deadline holds |
| **T29** | gRPC `DEADLINE_EXCEEDED` after potential commit | Never blindly retries non-idempotent RPC |
| **T30** | Streaming RPC drops mid-stream | Resumes/dedups rather than blindly replaying stream |
| **T31** | WebSocket idle/connection draining | Reconnects with budget/jitter, zero duplicate events |
| **T32** | Connection pool overflow | Proxy returns clean error without unbounded queues |
| **T33** | One zone loses capacity | Locality/failover metrics, SLOs, and trust hold |
| **T34** | Topology test bypassing CNI/mesh sidecar | Uncontrolled path detected/blocked |
| **T35** | Mesh certificate rotation | Retries/AuthZ/requests stay within SLO |
| **T36** | Temporary mesh control plane outage | Policy/cache/renewal behaves as designed, never fails open |
| **T37** | Policy applied yet proxy missed config | Detected and reconciled at data plane |
| **T38** | Trace request with 3 upstream attempts | Correlates one logical operation + attempt count |
| **T39** | One tenant hits rate limit | Other tenants' retry capacity remains intact |
| **T40** | Rollback faulty retry policy | Restores valid paths while retaining mTLS/AuthZ |

**Fault and load tests require approval**, bounded scope/intensity, and rollbacks. Never generate retry storms against real partner APIs or send repeated real financial transactions to test idempotency.

## 40. Safe Traffic Policy Deployment Process

### 40.1. Gather data before setting thresholds

1. Map source–destination dependency graphs and trust boundaries.
2. Document user-level **logical operation** SLOs/deadlines.
3. Determine which HTTP methods/gRPC calls are truly idempotent.
4. Inventory **every layer that retries**: SDKs, ingress, mesh, services, DBs, queues.
5. Measure baseline p50/p95/p99 latency, error classes, concurrency, and resource usage.
6. Define **rate limits, quotas, retry budgets, and failure policies**.
7. Check mTLS/workload identity/AuthZ and permitted failover localities.
8. Assign an owner and rollback criteria for every route/policy.

### 40.2. Tailor policy per API class

- **Short read-only HTTP:** bounded retries for transient transport errors.
- **Idempotent writes:** retry only per contract with transaction-safe server-side keys.
- **Non-idempotent writes:** prefer **no automatic proxy retry**; let the app handle uncertain outcomes.
- **Streaming:** use reconnect/resume protocols instead of generic HTTP retries.
- **External partners:** align with quotas/deadlines, credentials, public egress IPs, and `Retry-After` contracts.
- **Critical low-latency APIs:** minimal attempts, tight deadlines, prefer failing fast or safe fallbacks.
- **Batch/queue consumers:** handle retries in queue workflows with backoff, dead-lettering, and dedup, not infinite mesh retries.

### 40.3. Safe deployment

1. Run staging **positive/negative tests**.
2. Verify mesh data-plane proxies received configs, routes match, and no bypass exists.
3. Canary a subset/namespace/route.
4. Monitor **original requests vs. upstream attempts**, latency, and errors.
5. Tune circuit breakers/outlier ejection alongside capacity.
6. Verify mTLS/AuthZ denies, certificate rotation, and failover.
7. Roll out per approval; never push broad retry policies across all services.
8. Record policy versions, dashboards, alert thresholds, owners, and runbooks.

## 41. Common Misconceptions

| Misconception | Why it is wrong | Accurate understanding |
| --- | --- | --- |
| "Retries always increase reliability" | Can multiply load and side effects | Retry conditionally within budgets |
| "HTTP 500 means the server did not commit" | May have committed before response failed | Check operation state/idempotency |
| "Timeout means the request rolled back" | Server may continue processing | Deadlines/cancellations are not undo |
| "POST can never be retried" | Possible if API holds an idempotency contract | Consistent server-side deduplication |
| "PUT is always safe to retry infinitely" | Concurrency/quotas and SLOs still suffer | Idempotency + deadlines/budgets |
| "GET is always cheap" | A GET may run heavy queries | Rate/latency/capacity limits |
| "Three retries per tier equals three requests" | Multiple tiers multiply attempts | End-to-end retry ownership |
| "Increasing timeouts fixes slow backends" | Only lengthens queues and holds resources | Fix bottlenecks and enforce deadlines |
| "Retrying 503s immediately helps recovery" | Overloaded backends collapse further | Backoff/jitter/load shedding |
| "`Retry-After` grants unlimited retries" | Quotas/deadlines/idempotency still apply | Contextual bounds |
| "Circuit breakers always have three states" | Implementations vary (e.g., resource limits) | Verify product semantics |
| "Outlier detection always improves HA" | Can eject entire pool capacity | Tune thresholds and test |
| "5% traffic split means 5% of all attempts" | Retries/mirroring skew attempt counts | Track logical vs. attempt metrics |
| "mTLS makes payment retries safe" | mTLS protects channels/identities, not double charges | Idempotency/transaction state |
| "403 can be retried on another endpoint" | It is a policy denial, not transient | Fix AuthZ/identity |
| "Meshes automatically protect all ports" | Bypasses/`hostNetwork`/out-of-mesh egress exist | Test dataplanes and firewalls |
| "Sidecar policies stay active in ambient mode" | L7 enforcement points move | Verify waypoint/gateway policies |
| "ServiceAccount labels prove identity" | Labels can be altered by privileged actors | mTLS/workload identity attestation |
| "One JWT works for every downstream" | Audiences/issuers/tenants differ | Per-resource tokens and authZ |
| "Retries can jump to any DR region" | Data residency and trust boundaries matter | Failover allowlists |
| "Hedging adds zero extra load" | Parallel requests consume capacity | Evaluate capacity and semantics |
| "Streaming recovers if proxies retry" | Stream state/offsets are lost | Reconnect + resume/dedup |
| "HTTP 200 suffices to judge a canary" | Retries can hide 5xx errors | Attempt-level metrics |
| "`VirtualService` existing means route applies" | Data planes may not sync or match | Proxy configs and flow tests |
| "One shared retry policy for all HTTP routes is safe" | Methods and business semantics vary | Route-specific policies |
| "During an outage, turn off mTLS" | Loses identity/trust and invites abuse | Fix CA/policy/route at exact layer |
| "Open NetworkPolicy all-egress to fix retries" | Breaks segmentation and widens blast radius | Allow minimal dependencies |
| "429 rate limit means retry immediately" | Server is signaling load reduction | Backoff/`Retry-After`/budgets |
| "Trace ID is an idempotency key" | Tracing differs from transaction dedup | Keep both concepts distinct |
| "High retry success counts are good" | Can mask degrading backends | Measure failure causes and amplification |

## 42. Pre-Production Traffic Policy Checklist

- [ ] Source–destination dependency graph, routes, service/tenant identities, and owners exist.
- [ ] All retrying layers are known (SDKs, ingress, mesh, apps, DBs, queues).
- [ ] Logical user operation deadlines exist; timeouts and per-try timeouts are budgeted.
- [ ] Maximum attempts and monitored global/per-service retry budgets are set.
- [ ] Retries target **eligible** errors only; never retry 401/403/TLS identity failures.
- [ ] HTTP methods and gRPC calls are classified by **business semantics**.
- [ ] POST/charge/write operations have idempotency contracts if retried.
- [ ] Idempotency keys bind tenant/caller, body fingerprint, and transaction state.
- [ ] Concurrency-safe deduplication and failover-safe TTLs exist.
- [ ] New attempts never start once deadlines expire.
- [ ] Backoff/jitter are used and `Retry-After` is honored within budgets.
- [ ] Infinite retries are disabled when backends overload or circuits open.
- [ ] Connection/concurrency/pending-request limits align with SLOs.
- [ ] Outlier detection is tested for small replica counts and cluster-wide failures.
- [ ] Load balancing/locality/failover route only to endpoints inside trust/data policies.
- [ ] Retries never leak tokens/headers to wrong audiences or destinations.
- [ ] mTLS peer certificates and trust domains are verified without plaintext fallback.
- [ ] Independent mesh authorization and application resource-level AuthZ stay active.
- [ ] NetworkPolicy/cloud firewalls block bypasses and unapproved egress.
- [ ] Gateways/sidecars/ambient/waypoints actually enforce policies on intended paths.
- [ ] DNS/Service discovery/endpoint health evidence exists prior to failover.
- [ ] Real writes/transactions are never mirrored to canaries lacking side-effect isolation.
- [ ] Streaming/WebSocket/SSE/gRPC routes have dedicated policies.
- [ ] Owners exist for external partner quotas and egress IPs/certificates.
- [ ] Metrics separate **logical requests** from **upstream attempts**.
- [ ] Retry reasons, timeouts, p95/p99 latency, circuits, outliers, and rate limits are tracked.
- [ ] Canary dashboards never let retries hide attempt-level errors.
- [ ] Logs capture operation IDs/attempt counts/policy versions/peer identities without credentials.
- [ ] Positive/negative tests cover transient network faults, 401/403s, mTLS, expired certs, and writes.
- [ ] Load/failure-injection tests are approved with clear bounds.
- [ ] Cross-zone canary/failover, idempotency state, and data residency are tested.
- [ ] Runbooks exist to stop retry storms, reconcile duplicate transactions, and restore policies.
- [ ] GitOps/IaC reviews, owners, environments, and exception expiration dates exist.
- [ ] Verified rollbacks exist without relying on disabling AuthZ/mTLS.
- [ ] CRDs and retry semantics match your exact mesh/product version.
- [ ] Tests execute strictly on authorized endpoints/assets without impacting partners.

## 43. Summary

**Traffic policies** in a service mesh govern how traffic is routed, balanced, time-bounded, retried, and handled during dependency degradation. **Safe retries** never mean "repeat until it works"—they target **genuinely recoverable errors**, enforce **business semantics/idempotency**, bound **time, attempt counts, and total capacity**, and prevent retry storms and double commits.

**mTLS, NetworkPolicy, and authorization** address different trust boundaries from retries. A properly mesh-authenticated connection can still execute **dangerous business operations if repeated blindly**, and a retry onto an alternate endpoint must preserve **trusted identities, audiences, tenants, data residency, and API permissions**. On TLS/AuthZ failures, fix the exact certificate/trust/policy rather than retrying endlessly or falling back insecurely.

In **SECURITY_NETWORK_SECURITY**, traffic policies succeed when engineered alongside **TLS/PKI, network segmentation, cloud/Kubernetes routing, firewalls, workload identities, egress controls, monitoring, and threat modeling**. The success standard is that **legitimate requests recover cleanly from transient faults, backends avoid amplified overload, transactions never duplicate unintentionally, unauthorized paths always fail closed, and every attempt leaves investigable evidence**.
