# Choosing Mirroring Points and Limiting the Copied Request Rate

> **Chapter:** Traffic Mirroring  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practice traffic shifting, health checking, release observation, ensuring data compatibility, and rolling back on Kubernetes or cloud.

Traffic mirroring sends a copy of production requests to a shadow backend to test a new version using realistic data and request shapes. Original requests still go to the backend serving users; responses from shadow are not used to answer clients. This lets the team observe how the new version behaves before shifting real traffic.

The effectiveness of mirroring depends on two decisions. **The mirroring point** determines which requests are seen and in what state when copied. **The mirror rate** determines how many additional requests are sent to shadow. Picking the wrong point can miss target flows or copy unauthenticated requests; setting the rate too high can increase load, cost, and data risk.

After this lesson, learners can:

- Choose a mirror location at the gateway, ingress, service mesh, or application tier based on testing goals.
- Determine whether requests are copied before or after authentication, routing, transformation, and rate limiting.
- Calculate additional request load, bytes, and fan-out from the mirror rate.
- Choose sampling by percentage, route, cohort, or deterministic hash.
- Set caps for RPS, bytes, payload size, concurrency, and mirror duration.
- Prevent shadow from causing real side effects, leaking data, or recursively mirroring itself.
- Observe mirror successes/failures and distinguish mirroring from Canary.

## 1. How does mirroring work?

A request entering the system can follow this flow:

```mermaid
flowchart TD
    A[Client sends request] --> B[Proxy / mirror point]
    B --> C[Stable backend processes original request]
    C --> D[Stable response returned to client]
    B -. Sampled copy .-> E[Shadow backend]
    E --> F[Logs, metrics, and test results]
```

The proxy or application creates a copy and sends it to the shadow backend. The original path continues serving the client normally. In the standard mirror model, the shadow response is discarded and does not replace the stable response.

This means:

- Users still receive results from the stable backend.
- Shadow may process the same request, but must not alter the outcome of the original request.
- Mirroring can increase load on the network, proxy, CPU, memory, databases, and shadow dependencies.
- Shadow failures generally do not fail the original request, though they can cause indirect impact if both backends share dependencies or resources.
- Mirroring does not prove the new version can safely serve users; it primarily checks request ingestion and processing under near-real conditions.

### 1.1. Mirroring vs. Canary and load balancing

| Mechanism | Original requests | Copied requests | Response client receives | Primary goal |
|---|---|---|---|---|
| Load balancing | Distributed to a backend per policy | No copies required | From the selected backend | Distribute load across serving backends |
| Canary | A portion of requests shifts to candidate | No request duplication required | From stable or candidate depending on request | Test candidate with a slice of real users |
| Traffic mirroring | Still go to stable | A copy is sent to shadow | From stable | Observe candidate before switching production responses |

If 10% of requests are mirrored, stable still receives 100% of original requests and shadow receives roughly an extra 10% copies. This is not a 90/10 traffic split. If shadow is configured for 100% mirroring, stable still receives original requests and shadow receives an additional copy for every eligible request.

## 2. Choosing the mirroring point

The mirroring point determines the scope and state of copied requests. Define the testing goal before choosing the location: external requests, post-auth flows, internal service-to-service requests, or a specific producer's behavior.

### 2.1. At the edge or API gateway

The gateway sees client requests before forwarding them to downstream services. This location fits when testing a new API with externally facing request shapes.

**Advantages:**

- Can select by hostname, path, method, header, tenant, or API type.
- Easy to set centralized mirror percentages and load limits before requests reach backends.
- Can normalize headers, correlation IDs, and data redaction policies before sending to shadow.

**Limitations to check:**

- If mirroring happens before authentication, shadow may receive unauthenticated requests or sensitive tokens.
- If mirroring happens after authentication, only requests passing that step are copied; verify the actual gateway filter order.
- With TLS passthrough, the gateway cannot inspect HTTP contents to filter by path/body unless a suitable decryption component exists.
- Requests later rejected, rate-limited, or rewritten downstream may still be mirrored if the mirror point precedes those steps.

Choose the gateway when the goal is testing inbound APIs and the gateway supports sampling, redaction, timeouts, and load limits.

### 2.2. At the ingress controller

Ingress is the cluster entry point for HTTP/HTTPS traffic. Mirroring at ingress works well when testing a Kubernetes service with requests from outside the cluster.

**Advantages:** close to the target service, easy to configure per host/path, and can leverage the ingress controller's mirror feature.

**Limitations:** features and annotations are inconsistent across ingress controllers. An NGINX Ingress configuration does not necessarily apply to Traefik, HAProxy, or Gateway API implementations. Confirm whether the controller supports request/body mirroring, sampling rates, and how it handles shadow upstream failures.

Do not assume every Kubernetes Ingress has mirroring built in by default. Standard Service selectors only pick serving endpoints; they do not duplicate requests.

### 2.3. At the service mesh or sidecar proxy

A service mesh can mirror requests between internal services or from a gateway to workloads. This location fits when testing a new service version without changing primary routing.

**Advantages:**

- Can be applied per service, route, destination, or percentage.
- Provides proxy-level metrics and traces to observe stable/shadow.
- Can test east-west flows between services inside the cluster.

**Limitations:**

- Understand which requests pass through sidecars/gateways and which bypass the mesh.
- Mirror rules may apply across multiple hops; if uncontrolled, one request can be copied multiple times.
- Headers, identities, and metadata added or transformed by the proxy may differ from the original request.
- HTTP-layer mirroring does not automatically support all TCP protocols, streaming, or message brokers.

Choose the mesh when testing internal services and the organization has standardized routing/telemetry through the mesh.

### 2.4. At the application or client tier

An application or SDK can create copies after decrypting, authenticating, and normalizing requests. This fits when precise business-flow selection is needed or when mirroring events/messages rather than just HTTP requests.

**Advantages:** full business context, ability to filter by task type, and schema-aware stripping of sensitive fields.

**Limitations:** requires modifying, testing, and maintaining mirror code; may increase latency or coupling if copies are sent synchronously. If sent asynchronously, bound queues/buffers and handle backpressure.

Choose the application tier when proxies lack sufficient context or when testing structured messages, events, jobs, and business workflows.

### 2.5. Location selection table by goal

| Goal | Suggested mirror point | Questions to verify |
|---|---|---|
| Test public API with post-auth requests | API gateway after required auth/filters | Have tokens been stripped or replaced with shadow credentials? |
| Test route into a Kubernetes service | Ingress/gateway | Does the controller mirror the exact paths and intended percentage? |
| Test calls between microservices | Service mesh sidecar/gateway | Do requests traverse the mesh and avoid re-mirroring at other hops? |
| Test events/queues/jobs | Producer or consumer adapter | How are ordering, acks, deduplication, and side-effect prevention handled? |
| Test requests after business transformation | Application tier after normalization | Is the raw original payload needed for comparison, or only the normalized form? |
| Test unauthenticated requests or policy denials | Separate lab environment | Is there clear justification and synthetic data to avoid exposing information? |

No single mirror point fits every system. Map the request path and mark the order of TLS termination, authentication, authorization, rate limiting, routing, transformation, retries, and mirroring before configuring.

## 3. Defining which requests are allowed to be copied

Do not mirror all requests by default. Create clear filtering policies by request type and safety level.

### 3.1. Filtering by route and method

You might mirror only:

- Specific read APIs like `GET /catalog/*` or `GET /search`.
- A subset of endpoints representing the target workload.
- An approved test tenant/cohort.
- Requests carrying a specific header/version to test compatibility.
- Requests whose payloads stay below size and processing-time limits.

Be cautious with `POST`, `PUT`, `PATCH`, `DELETE`, and side-effecting requests. Even though shadow responses are discarded, the shadow backend can still write data, send emails, emit events, or call payment providers. Only mirror these requests when shadow has suitable dry-run, read-only, or mocked dependency safeguards.

### 3.2. Filtering by processing stage

The mirror point can sit before or after these pipeline stages:

| Stage in request pipeline | Mirror before stage | Mirror after stage |
|---|---|---|
| TLS termination | Usually only copyable at tunnel/transport level if proxy supports it | Can filter HTTP method, path, and headers after decryption |
| Authentication | May receive unauthenticated requests and raw credentials | Receives only authenticated requests; must still sanitize tokens before mirroring |
| Authorization | May copy requests later rejected by policy | Can copy only authorized requests if filter order is right |
| Rate limiting | May mirror requests that get rate-limited later | Can mirror after allow decisions |
| Rewrite/transform | Shadow receives original payload/URL | Shadow receives transformed request shape |
| Routing/retry | May mirror before upstream selection | Can mirror per specific route or destination; avoid unintended duplication on every retry |

Filter ordering varies by gateway/proxy. Never infer it solely from feature names; verify via configuration, traces, and representative test requests.

### 3.3. Excluding unsuitable requests

Usually exclude or handle separately:

- Health checks, readiness/liveness probes, and synthetic monitors that do not represent user traffic.
- Requests with overly large bodies, uploads/downloads, or long-lived streams.
- WebSockets and gRPC streaming if the tool does not accurately mirror their semantics.
- Endpoints creating transactions, sending notifications, or mutating state when shadow lacks safe mode.
- Requests containing unhandled passwords, session cookies, access tokens, payment data, or personal info.
- Retries of the same request if you do not want to multiply shadow load.
- Requests from internal sources already mirrored at an earlier hop.

The exclusion list must align with testing goals. Too broad an exclusion drops important requests; too narrow an exclusion sends unintended data or side effects into shadow.

## 4. Choosing and calculating the mirror rate

### 4.1. Copied request rate

Let:

- \(N\): number of eligible original requests in a time interval.
- \(p\): mirror ratio, expressed from 0 to 1.
- \(N_m\): expected number of copied requests sent to shadow.

Estimate:

\[
N_m \approx N \times p
\]

For example, a service receives 20,000 requests/second and mirrors 5%:

\[
N_m \approx 20,000 \times 0.05 = 1,000\ \text{requests/second}
\]

Stable still processes 20,000 original requests/second; shadow receives roughly 1,000 additional requests/second. If 100% is mirrored, shadow receives roughly 20,000 additional requests/second—not 100% replacing stable.

### 4.2. Calculating byte load

Request percentage does not always equal byte percentage. If mirrored requests have larger bodies than average, bandwidth increase can exceed the request percentage.

Let \(B\) be total eligible request bytes in a time interval:

\[
B_m \approx B \times p
\]

This estimate holds when sampling is unbiased by size. When sampling by route or payload type, calculate bytes per group separately.

For example, 5% of requests consisting mostly of 10 MB image uploads can push mirrored byte volume far above 5% of total traffic. Therefore, set both RPS caps and bytes/second plus payload-size caps.

### 4.3. Calculating fan-out and retries

If a request is mirrored to multiple shadow backends, load multiplies by destination count. If the proxy retries mirrors or the app resends copies on error, actual attempts can exceed projections.

Simple estimate:

\[
N_{\text{shadow}} \approx N \times p \times F \times A
\]

Where \(F\) is the number of shadow destinations per selected request and \(A\) is average send attempts including retries. In a baseline design, keep \(F=1\) and avoid mirror retries unless clearly justified and bounded.

### 4.4. Choosing rates by shadow capacity

Do not start at the theoretical maximum shadow can handle. Start low, measure load, and step up gradually.

| Stage | Reference rate | Goal |
|---|---:|---|
| Internal check | 0.1–0.5% | Verify routing, headers, payloads, and telemetry |
| Initial step | 1% | Confirm shadow handles real requests without overloading |
| Small expansion | 5% | Observe diverse routes and representative data |
| Medium expansion | 10–25% | Evaluate performance, dependencies, and comparison results |
| High shadow load | Up to 100% when capacity suffices | Test nearly the entire workload while stable still serves original requests |

These figures are examples only. On high-traffic APIs, 0.1% can still generate thousands of requests/second. On low-traffic services, 10% may produce only a few requests per minute—insufficient for sampling.

## 5. Sampling strategies and load limits

### 5.1. Random per-request sampling

Each eligible request has probability \(p\) of being mirrored. This is simple and suitable for general sampling.

Advantages:

- Expected rate matches configuration as request volume grows.
- No cohort state tracking required.
- Quickly adjustable based on load.

Limitations:

- Over short windows, actual percentage can fluctuate.
- Can miss low-traffic routes or tenants.
- Does not guarantee related requests within a single transaction are all picked.

### 5.2. Deterministic hash-based sampling

Hash a request ID, tenant ID, or stable key and select if the result falls below a threshold. For example, pick 5% when a hash normalized to 0–99 is less than 5.

Advantages:

- The same key typically yields the same sampling decision across hops or runs.
- Easy to form consistent cohorts for comparison.
- Can select representative tenant or request subsets without maintaining large allowlists.

Limitations:

- Skewed key distributions create unrepresentative samples.
- Using tenant ID means all traffic for selected tenants might exceed projections.
- Never use raw personal data as a key; use protected internal IDs or proper hashes.

### 5.3. Sampling by route or request type

Different endpoints can have different rates:

| Request group | Example policy | Reason |
|---|---:|---|
| `GET /catalog/*` | 10% | Read-only, low side-effect risk, representative of workload |
| `GET /search` | 2% | Heavy queries requiring search backend load limits |
| `POST /checkout` | 0% or dry-run only | Financial transactions and side effects |
| `/health`, `/metrics` | 0% | Not representative of user requests |
| Large uploads | 0% or payload-capped | Avoid bandwidth and buffer memory spikes |

Per-route rates control risk, but can skew samples away from true traffic distribution. When analyzing results, document which routes were mirrored and each group's rate.

### 5.4. Adaptive sampling and hard caps

Percentage alone does not protect shadow during traffic spikes. Combine:

- **RPS cap:** limit copied requests per second.
- **Byte cap:** limit mirror bandwidth.
- **Concurrency cap:** limit concurrent in-flight requests to shadow.
- **Payload cap:** skip or handle separately bodies exceeding a size threshold.
- **Timeout:** stop waiting or drop copies if shadow fails to respond within bounds.
- **Circuit breaker:** pause mirroring when shadow errors, overloads, or dependency thresholds trip.
- **Queue/buffer bound:** if mirroring asynchronously via a queue, bound capacity and define drop/backpressure policies.

For example, configure 5% capped at 500 copies/second. If original traffic hits 20,000 requests/second, the effective rate is throttled to 2.5% during that spike. Emit metrics for both sampled requests and successfully sent copies to distinguish sampling from cap drops.

### 5.5. Avoiding duplicate sampling across hops

If the gateway already mirrored a request, downstream sidecars should not re-mirror the same request unless the intent is capturing another copy at a later stage. Use internal metadata or headers to mark shadow requests, and configure routes to exclude shadow traffic from mirror policies.

Never trust an arbitrary client-sent header to bypass policies or mark shadow traffic. Proxies should strip/overwrite internal headers at trusted boundaries and accept only values generated by the routing system.

## 6. Protecting data and preventing side effects on shadow

Mirroring can send production payloads to another system. Before enabling, treat shadow as a receiver of production data and apply corresponding safeguards.

### 6.1. Data sanitization

- Strip `Authorization`, session cookies, API keys, and credential headers.
- Mask or replace personal data, payment details, and sensitive fields per schema.
- Do not log full bodies unnecessarily; limit log/trace retention and access permissions.
- Use TLS between proxy and shadow, authenticate service identities, and restrict network access.
- Mirror only fields required for testing objectives.

If testing logic depends on sensitive data, use synthetic data or an approved environment with access controls and retention limits. Never copy production secrets or credentials to shadow just to make requests pass.

### 6.2. Isolating side effects

The shadow backend needs a safe mode:

- Read-only database or separate database holding a copy/synthetic data.
- No outbound emails, SMS, push notifications, or webhooks.
- Payment/shipping/identity providers replaced by stubs or sandboxes.
- No publishing events to production topics; use a dedicated shadow namespace/topic.
- Disable schedulers, consumers, and background jobs outside test scope.
- Use idempotency keys and deduplication if duplicate processing could arise.

Merely setting an `X-Shadow: true` header is insufficient to block side effects if the application does not inspect and enforce shadow mode server-side. IAM roles, network policies, and credentials must prevent shadow from reaching production write systems accidentally.

### 6.3. Handling requests that cannot be replayed verbatim

Some requests carry nonces, timestamps, one-time signatures, streams, or short-lived tokens. Copying them verbatim may cause shadow to reject them or consume single-use tokens. Determine:

- Whether separate credentials can be generated for shadow.
- Whether tokens need replacement with equivalent test identities.
- Whether the request can be replayed safely.
- Whether timestamp, nonce, or signature fields must be stripped or transformed.
- Whether transformation invalidates representativeness of the test.

Do not modify requests arbitrarily and then conclude the new version handles production data correctly. Document every transformation in the release test plan.

## 7. Configuring traffic mirroring on Kubernetes with Istio

Standard Kubernetes Services have no built-in field for mirroring requests. With Istio, a mirror destination and percentage can be declared in a VirtualService. The example below keeps all original traffic on stable and mirrors 5% of requests to shadow:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: catalog-api
  namespace: prod
spec:
  hosts:
    - catalog.example.com
  http:
    - route:
        - destination:
            host: catalog-stable
            port:
              number: 8080
      mirror:
        host: catalog-shadow
        port:
          number: 8080
      mirrorPercentage:
        value: 5.0
```

This example assumes:

- The cluster has Istio and corresponding CRDs installed.
- Both `catalog-stable` and `catalog-shadow` Services exist in the target namespace.
- The shadow backend has adequate capacity and produces no production side effects.
- The route is HTTP; protocol and payloads are supported for mirroring by the proxy.

`mirrorPercentage` caps the proportion of requests mirrored per Istio's configuration. It does not split 5% of original traffic away from stable. Stable still receives original requests; shadow receives selected copies additionally. Verify exact behavior against the running Istio version and live metrics.

### 7.1. Splitting routes that need mirroring

To mirror only certain endpoints, place specific routes before the catch-all route and attach `mirror` only there. Example:

```yaml
http:
  - match:
      - uri:
          prefix: /catalog/
    route:
      - destination:
          host: catalog-stable
          port:
            number: 8080
    mirror:
      host: catalog-shadow
      port:
        number: 8080
    mirrorPercentage:
      value: 2.0
  - route:
      - destination:
          host: catalog-stable
          port:
            number: 8080
```

This is an abridged `http` block illustrating route ordering. Integrate it into a complete VirtualService and verify route matches do not accidentally cover unintended endpoints.

### 7.2. Verification before applying

```bash
kubectl -n prod get virtualservice catalog-api -o yaml
kubectl -n prod get service catalog-stable catalog-shadow
kubectl -n prod get endpointslice -l kubernetes.io/service-name=catalog-shadow
istioctl analyze -n prod
kubectl -n prod apply --dry-run=server -f virtualservice-mirror.yaml
```

After applying in an authorized environment, monitor:

```bash
kubectl -n prod apply -f virtualservice-mirror.yaml
kubectl -n prod get virtualservice catalog-api -o yaml
kubectl -n prod get pods -l app=catalog-shadow -w
```

Configuration inspection commands do not prove payloads are copied properly. Send test requests with a correlation ID, verify stable receives exactly one original request, shadow receives copies according to sampling, and clients receive responses from stable.

## 8. Observing and comparing shadow results

### 8.1. Metrics for the mirror pipeline

Track at least:

| Metric | Meaning |
|---|---|
| `mirror_eligible_requests_total` | Requests eligible under filters |
| `mirror_sampled_requests_total` | Requests selected by rate |
| `mirror_sent_requests_total` | Copies actually dispatched |
| `mirror_dropped_requests_total` | Copies dropped due to caps, timeouts, errors, or circuit breakers |
| `mirror_bytes_total` | Total bytes sent to shadow |
| `shadow_inflight_requests` | Concurrent requests at shadow |
| `shadow_request_duration` | Processing time at shadow |
| `shadow_error_rate` | Shadow error rate |
| `shadow_dependency_saturation` | Load on DB, cache, queues, and upstreams caused by shadow |

Metric names depend on the proxy and application. Standardize `service`, `route`, `version`, `release`, and `reason` labels to distinguish drop causes. Avoid high-cardinality labels such as raw URLs, user IDs, or request IDs.

### 8.2. Comparing stable and shadow results

Shadow responses are usually not returned to clients. If the goal is comparing contents or business outcomes, add a safe collection mechanism:

1. Attach a shared correlation ID to both the original request and copy.
2. Record normalized outcomes at both stable and shadow in a test environment.
3. Strip tokens, PII, and sensitive data before storing.
4. Compare statuses, schemas, key fields, business decisions, and processing durations.
5. Record meaningful differences while ignoring timestamps, randomly generated IDs, or unstable fields per clear rules.

Do not store full production responses unless necessary and backed by proper retention policies. For sensitive data, prefer comparing hashes/summaries or masked results.

### 8.3. Limitations in interpreting results

Mirroring shows that shadow can process selected requests under test conditions. It does not prove:

- All user journeys work, because sampling may miss rare routes.
- Candidate can handle full load if the mirror rate is low.
- Candidate responses are right for users if only logs are inspected without comparing outcomes.
- Production side effects and data are safe if shadow shares dependencies.
- Clients can switch to candidate without TLS, session, DNS, or connection issues.

After mirroring, a controlled Canary or Blue-Green step is still required to validate real responses on live traffic once release gates pass.

## 9. Procedure for scaling up and stopping mirroring

A reference workflow:

1. **0% — preflight:** verify shadow, credentials, dependencies, data, metrics, and kill switch.
2. **0.1–0.5% — path check:** confirm correct routing, payloads, sanitized headers, and correlation IDs.
3. **1% — small load test:** measure requests/bytes, error rate, latency, and dependencies.
4. **5% — increase diversity:** check more routes/cohorts, compare results, and inspect discrepancies.
5. **10–25% — representative load test:** increase only if shadow has headroom and causes no side effects.
6. **Up to 100% — full replay:** execute only when shadow is sized for all original requests plus overhead, can drop safely, and never writes to production.
7. **Stop:** set rate to 0, confirm copies stop arriving, and handle backlogs/buffers per policy.

At every step, increase only when all conditions hold:

- Actual RPS and bytes remain within budget.
- Shadow has no critical errors or saturation.
- Stable is unaffected in latency, error rate, or dependencies.
- Payloads are sanitized and side effects isolated.
- Measured mirror rate closely matches target; any drops have clear explanations.

### 9.1. Immediate stop conditions

Stop mirroring or drop the rate to 0 when:

- Shadow drives load above thresholds on shared databases, caches, queues, or upstreams.
- Unauthorized credentials, PII, or unapproved payloads are detected going to shadow.
- Shadow causes unintended real data writes, transactions, or notifications.
- Proxy buffers/queues fill up, memory spikes abnormally, or original requests suffer.
- Mirror loops or fan-out multiply copies unexpectedly.
- Stable error rate or latency rises due to mirroring impact.

The kill switch should reside at the routing or policy control layer so mirroring can be disabled quickly without redeploying applications. After disabling, check mirror sent/dropped metrics and verify no new requests reach shadow.

## 10. Practice: choosing a mirror point and controlling the rate

Practice in staging or a cloud sandbox. Use synthetic data; shadow must never write to production or call real external services.

1. **Draw the request pipeline.** Record the order of TLS termination, auth, authorization, rate limit, rewrite, routing, retries, and existing mirror points.
2. **Choose the target.** Decide whether to test a public API, internal service, or event/worker; justify choosing gateway, ingress, mesh, or application tier.
3. **Define request scope.** Build a route/method allowlist and a denylist for health checks, sensitive requests, large bodies, or unisolated side effects.
4. **Prepare shadow.** Use the candidate image, dedicated credentials, read-only/synthetic database, notification/payment stubs, and separate queue namespace.
5. **Calculate budget.** From RPS, bytes/request, payload size, and concurrency, calculate shadow requests/bytes at 0.5%, 1%, 5%, 10%, and 25%.
6. **Enable low rate.** Configure 0.5% or 1%; verify stable receives original requests and shadow receives only selected copies.
7. **Measure and scale.** Record sampled/sent/dropped counts, bytes, latency, errors, and dependencies; scale only with sufficient headroom.
8. **Verify data hygiene.** Send requests with test tokens/cookies and confirm credentials are stripped or replaced before reaching shadow.
9. **Check loops and retries.** Send requests across multiple hops; confirm a request is not recursively mirrored or fanned out unintentionally.
10. **Drill the kill switch.** Increase shadow load safely to threshold, disable mirroring, and confirm stable remains uninterrupted.
11. **Compare results.** Use correlation IDs to cross-check stable and shadow responses/logs; document meaningful discrepancies.

Results table:

| Metric | Result |
|---|---|
| Mirror point and filter order | … |
| Allowed routes/methods | … |
| Excluded routes/requests | … |
| Configured rate / measured rate | … |
| Original RPS / mirrored RPS | … |
| Original bytes / mirrored bytes | … |
| Max payload size | … |
| Concurrency and timeout caps | … |
| Sampled / sent / dropped requests | … |
| Shadow errors and latency | … |
| Impact on stable/dependencies | … |
| Response or business outcome diffs | … |
| Blocked or detected side effects | … |
| Time from kill switch to 0 mirror traffic | … |

**Completion criteria:** learners can explain why a mirror point was chosen; calculate added load by requests, bytes, and fan-out; prove hard caps exist on the mirror rate; confirm shadow creates no production side effects and receives no out-of-policy data; and disable mirroring rapidly when guardrails are breached.

## 11. Checklist before enabling traffic mirroring

- [ ] Testing objective and mirror point in the request pipeline identified.
- [ ] Verified whether requests are mirrored before/after auth, authorization, rewrite, and rate limit.
- [ ] Allowed routes/methods and exclusion list declared.
- [ ] Shadow uses dedicated credentials and lacks out-of-scope production write access.
- [ ] Tokens, cookies, PII, and sensitive data are stripped or handled per policy.
- [ ] Side effects such as payments, emails, webhooks, queues, and schedulers are isolated.
- [ ] RPS, bytes, payloads, concurrency, fan-out, and retries calculated.
- [ ] RPS/byte caps, timeouts, circuit breakers, and queue/buffer bounds configured.
- [ ] Mechanisms exist to prevent recursive mirroring or duplicate mirroring across hops.
- [ ] Metrics distinguish eligible, sampled, sent, dropped, and shadow errors.
- [ ] Stable and dependencies are unaffected by copied load.
- [ ] Correlation IDs and safe result comparison mechanisms exist.
- [ ] Kill switch, on-call owner, and immediate stop conditions defined.
- [ ] Confirmed mirroring is not confused with Canary or traffic splitting.

**Operational principle:** place the mirror point where requests already carry the right test context and data is protected; start with a small rate; cap requests, bytes, and concurrency; isolate side effects; and scale only when metrics prove shadow has capacity and stable is unaffected.
