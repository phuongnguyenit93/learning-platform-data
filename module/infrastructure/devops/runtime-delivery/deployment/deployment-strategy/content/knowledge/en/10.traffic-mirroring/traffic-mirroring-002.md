# Distinguishing User-Serving Responses from Evaluation-Only Responses

> **Chapter: Traffic Mirroring.** In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checking, release observation, ensuring data compatibility, and rolling back on Kubernetes or cloud. This lesson explains traffic mirroring (shadow traffic): **requests are copied to a test version for observation, but responses from the copy are not used to answer users**.

## 1. Two responses with different roles

During a release with traffic mirroring, a single real request can be sent to two destinations:

- **Primary response:** the response from the actively serving version (Stable/Primary). This is the response the router returns to the client and determines the user experience.
- **Shadow response:** the response from the version receiving the copied request (Shadow/Mirror). This response serves only measurement, testing, and comparison; the router does not use it to reply to the client.

Example:

```text
                         +--> Stable v2.4 --> Primary response --> Client
Client --> Gateway ------|
                         +--> Shadow v2.5 --> Shadow response --> Metrics/log
                                                       |
                                                       +--> Not returned to Client
```

Suppose a client sends an order fee calculation request. Stable v2.4 processes the request and returns the result as usual. The Gateway simultaneously copies the request to Shadow v2.5. The new version runs its fee logic and emits metrics on results, latency, errors, or discrepancies. Even if Shadow returns a different result, that response does not replace Stable's response.

This is the crucial distinction:

| Characteristic | Primary response | Shadow response |
| --- | --- | --- |
| Source | Actively serving version | Version receiving copied requests |
| Received by users? | Yes | No |
| Determines request outcome | Yes | No |
| Purpose | Serve business functionality | Evaluate new version with near-real traffic |
| Do errors directly affect client responses? | Yes | Normally no, though indirect impact can occur via shared resources/dependencies |
| Used as release gate evidence? | Yes | Possible, provided shadow environment limitations are understood |

Traffic mirroring is commonly called **shadow traffic** or **request mirroring**. It lets you observe how a new version processes real requests without transferring user-serving authority to that version yet.

## 2. How does traffic mirroring differ from Canary and weighted routing?

All three approaches can send requests to a new version, but the responses and impact on users differ:

| Deployment approach | Requests to the new version | Is the new version's response returned to users? | Primary goal |
| --- | --- | --- | --- |
| Weighted Canary | A percentage of requests is routed to the new version instead of the old one | Yes, for requests routed to the new version | Test the new version on a slice of real users and traffic |
| Fixed cohort Canary | Requests from an assigned user/tenant group go consistently to the new version | Yes, for the Canary cohort | Keep experience consistent and evaluate by user group |
| Traffic mirroring | Request copies are additionally sent to the new version while original requests still go to Stable | No; shadow responses are discarded | Check compatibility and processing behavior before shifting traffic |

Example with 1,000 requests:

- Weighted Canary 10%: about 100 requests go to the new version instead of Stable; 100 responses from the new version are returned to clients.
- Mirroring 10%: original requests still go to Stable; about 100 copies are additionally sent to Shadow; clients still receive responses from Stable.
- Mirroring 100%: every original request is copied to Shadow, so the Shadow backend may receive load nearly equal to the Stable backend if traffic and copying conditions are equivalent.

Do not call 10% mirroring "10% of users are using the new version." Users are still served by Stable. Mirroring also does not fully prove user-experience behavior because Shadow responses do not traverse the full client-return path like real serving.

## 3. When should you use traffic mirroring?

Mirroring is appropriate when you need to observe a new version with near-real requests without granting it authority to return responses yet:

- Search, ranking, or calculation logic changes where results must be compared against the old version.
- Runtime, framework, database driver, or serialization library upgrades.
- Query or data-access changes needing latency and error checks on real data.
- API contract transitions, event mapping, or data-reading schema changes.
- Checking throughput capacity and CPU/RAM usage of the new version under production traffic patterns.
- Evaluating parse errors, timeouts, or behavior on request combinations hard to reproduce with synthetic tests.

Mirroring is most effective when Shadow can run near-production logic while being isolated enough to prevent unintended side effects. If requests mutate data, issue payments, send emails, or produce messages, copies can repeat actions. A safe shadow mode must be designed before enabling it.

### 3.1. What mirroring cannot prove

Mirroring alone does not prove:

- Clients will receive correct responses once switched to the new version.
- End-to-end user response times will meet SLOs.
- Canary will have enough capacity when actually serving traffic and returning responses.
- Sessions, cookies, retries, streaming, and long-lived connections behave like production.
- Request side effects are executed exactly once.
- Database writes from the new version are compatible with the old version.
- The new version works well under full traffic load.

Shadow typically measures processing time at the new backend, without the response returning to the client. That latency does not equal end-to-end latency. When user experience needs evaluation, a Canary actually serving a slice of requests is required after shadow tests pass.

## 4. What are Shadow responses used for?

Because Shadow responses are not returned to clients, the team must actively collect evidence from Shadow:

1. **Processing outcomes:** success/failure status, business codes, exception types.
2. **Latency:** backend processing time, database query duration, and downstream call duration.
3. **Resources:** CPU, memory, GC, connection pools, threads, queues.
4. **Result comparison:** new logic outputs versus Primary outputs after normalizing unstable fields.
5. **Compatibility:** requests are parsed, validated, and processed without schema or permission errors.
6. **Data:** readable invariants, no unintended writes or unexpected side effects.

Standard proxy mirroring discards Shadow responses and does not automatically compare payloads with Primary. If a response diff is needed, the application or a separate test harness must record both outputs, normalize them, and generate comparison reports. Avoid storing entire raw responses if they contain personal data, tokens, or sensitive information.

### 4.1. Comparing results meaningfully

Suppose two versions calculate an order total:

| Field | Stable response | Shadow response | Assessment method |
| --- | --- | --- | --- |
| `order_id` | `ORD-1001` | `ORD-1001` | Must match |
| `currency` | `VND` | `VND` | Must match |
| `subtotal` | 100,000 | 100,000 | Must match |
| `discount` | 10,000 | 12,000 | Explain discrepancy against new rule |
| `total` | 90,000 | 88,000 | Compare against expected business rule |
| `generated_at` | timestamp A | timestamp B | Can be ignored in diff |
| `request_id` | Original ID | Copy ID | Normalize before comparison |

Not every difference is a bug. Classify them:

- Fields that must be equal per contract.
- Fields allowed to differ due to the new algorithm.
- Unstable fields such as timestamps, trace IDs, random tokens.
- Sensitive fields that must not be written to logs/diffs.
- Fields appearing only in the new version that require checking old consumers.

Response diffs should produce statistics by discrepancy type and severity rather than merely dumping two JSON payloads and asking operators to read them manually.

## 5. Biggest risk: requests executed twice

Mirroring copies requests; it does not understand business semantics. If an original request creates an order and the shadow request also runs an insert, the system may create two orders. If both call a payment provider, the customer may be charged twice.

Side effects to identify:

| Side effect | Risk when mirroring | Mitigation |
| --- | --- | --- |
| Database writes | Duplicate rows, overwrites, mutating production data | Read-only account, database clone/snapshot, block write paths |
| Payments/refunds | Double charging or double refunding | Stub/mock provider, sandbox credentials, block outbound traffic |
| Email/SMS/push | Sending duplicate notifications to users | Disable sender or route to a test sink |
| Queues/events | Publishing duplicate messages and triggering consumers | Do not publish to production topics; use separate broker/topics |
| Webhooks/external APIs | Calling partners twice | Egress policy, mock server, idempotency in test environment |
| File/object storage | Overwriting, deleting, or creating duplicate files | Isolated bucket/prefix, read-only permissions |
| Schedulers/jobs | Running duplicate background tasks | Disable schedulers in Shadow |
| Audit/analytics | Recording a single event twice | Tag as shadow and exclude from business metrics |

### 5.1. Safe patterns

**Read-only shadow:** Shadow only reads data and is prohibited from writing to databases or external systems. This is a simple choice when the goal is testing parsing, queries, and calculations.

**Isolated data copy:** Shadow uses a database clone/snapshot or de-identified copy. This allows testing write paths without affecting production, though data may not reflect the latest state.

**Stubbed side effects:** Shadow runs application logic, but payments, emails, webhooks, and queues are replaced with safe stubs/sinks. You must verify no egress path bypasses the stubs.

**Application shadow mode:** Code recognizes shadow requests and runs calculation logic only, without committing or emitting side effects. This flag must be authenticated by a trusted gateway; never trust client-sent headers.

Do not rely solely on a header like `X-Shadow: true` that any client could spoof. The gateway must strip inbound headers, then attach authenticated internal metadata or use a dedicated route/service identity.

### 5.2. When testing write paths is necessary

If the goal is testing migrations or write logic, use a separate data environment and controlled copies. You can write to a shadow database and compare results with Primary without causing production side effects. If reading production data is unavoidable, grant read-only permissions and block write paths at both the database and downstream levels.

Do not assume automatic transaction rollback is sufficient: triggers, sequences, external calls, queue publishes, or stored procedures can produce side effects that are not undone with the transaction.

## 6. Sensitive data and access control

Traffic mirroring can copy bodies, headers, cookies, authorization tokens, and identifying information. Shadow can therefore receive sensitive data identical to original requests.

Before enabling, you must:

- Identify which data will be copied: paths, queries, headers, bodies, file uploads.
- Strip or tokenize authorization headers, cookies, and secrets if not needed.
- Mask PII per policy; use synthetic data whenever possible.
- Encrypt traffic and restrict the network path to Shadow.
- Grant least privilege to Shadow's service account and database identity.
- Do not log raw payloads in logs, traces, or response diffs by default.
- Set short retention and audit access permissions.
- Check storage regions and cross-border data rules if applicable.

If sensitive data cannot be removed while still testing behavior, obtain proper internal approval before mirroring. Do not copy all production traffic just because the router configuration allows it.

## 7. Additional load and impact on Stable

Mirroring increases processing work. If Shadow receives 100% copies, the new backend may need to handle additional request volume nearly equal to Primary traffic. When both backends share a database, cache, or downstream service, Shadow can increase load on dependencies and affect Stable itself.

Example:

| Mirror rate | Original requests | Expected Shadow requests | Total requests handled by app |
| ---: | ---: | ---: | ---: |
| 0% | 100,000 | 0 | 100,000 |
| 5% | 100,000 | 5,000 | 105,000 |
| 10% | 100,000 | 10,000 | 110,000 |
| 50% | 100,000 | 50,000 | 150,000 |
| 100% | 100,000 | 100,000 | 200,000 |

These are theoretical request counts assuming each request is copied once and excluding retries. Actual cost also depends on payload size, processing time, caching, queries, connection pools, and side effects.

### 7.1. Start with a small rate

A safe plan typically follows:

1. Run smoke/synthetic tests on Shadow.
2. Start mirroring at 1–5% of traffic.
3. Monitor Stable CPU, memory, database queries, connection pools, and error rates.
4. Increase to 10%, 25%, or higher when capacity suffices.
5. Mirror 100% only when resource budget allows and side effects are isolated.

Rates must be based on real load and dependency limits. 10% large requests with 20 MB bodies can consume far more resources than 10% small requests.

### 7.2. Shadow failure can cause indirect impact

Normally, Shadow responses are not returned to clients and Shadow errors do not alter Primary responses. However, Shadow can still:

- Consume CPU/memory on shared nodes and cause throttling.
- Exhaust database connection pools or query limits.
- Increase cache misses or evict Stable data.
- Call shared downstreams and exceed rate limits.
- Cause queue backlogs or storage contention.
- Cause network congestion.

Therefore, constrain Shadow resource requests/limits, connection pools, concurrency, and egress. Monitor Stable as well to detect cross-impact. Never treat "response discarded" as "zero risk."

## 8. Configuring traffic mirroring on Istio

Standard Kubernetes Services have no built-in weighted mirror field. A service mesh or gateway can perform request mirroring. The following example uses an Istio VirtualService: original requests go to Stable, and a percentage is mirrored to Shadow.

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: orders-api
  namespace: production
spec:
  hosts:
    - orders-api
  http:
    - route:
        - destination:
            host: orders-api-stable
            port:
              number: 8080
          weight: 100
      mirror:
        host: orders-api-shadow
        port:
          number: 8080
      mirrorPercentage:
        value: 10.0
```

Meaning:

- `route` sends original requests to Stable with weight 100.
- `mirror` declares the destination receiving copied requests.
- `mirrorPercentage` limits the percentage of mirrored requests, here 10%.
- Shadow responses are not used as client responses; clients receive results from Stable.

This is an example configuration for Istio HTTP routing. Verify the API version, gateway/sidecar, destination service, port, subset, and access permissions for the running Istio version. Do not apply as-is to TCP or every protocol type.

### 8.1. Isolating Shadow with a separate Service and Deployment

Create a dedicated Service for Shadow to apply policies and monitor easily:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-shadow
  namespace: production
spec:
  selector:
    app: orders-api
    track: shadow
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api-shadow
  namespace: production
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
      track: shadow
  template:
    metadata:
      labels:
        app: orders-api
        track: shadow
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api:2.5.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SHADOW_MODE
              value: "true"
```

The `SHADOW_MODE` variable is only an example; the application must actually enforce safe mode. Configure separate NetworkPolicy, ServiceAccount, database permissions, and downstream stubs. If Shadow shares the production database, restrict it to read-only when the goal is only evaluating read logic.

### 8.2. Disabling mirror and verifying

When the test ends or adverse effects appear, remove the mirror section or set the percentage to 0 as supported by the controller. For example, update the VirtualService via a reviewed manifest:

```yaml
      mirror:
        host: orders-api-shadow
        port:
          number: 8080
      mirrorPercentage:
        value: 0.0
```

After applying, verify:

- New requests no longer reach Shadow.
- Active requests/connections on Shadow have drained.
- Shadow workers/schedulers are no longer running.
- No queues or side effects are being generated.
- Load on Stable and dependencies has returned to normal levels.

Do not delete the Deployment immediately if logs need to be kept or investigated. Once sufficient evidence is collected, scale down and clean up configurations per procedure.

## 9. Distinguishing Primary and Shadow errors in observability

Metrics and logs must carry role labels:

- `traffic_role=primary`
- `traffic_role=shadow`
- `release_version=2.4.0` or `2.5.0`
- `mirror_policy=10pct` or policy revision

Label names must follow existing telemetry conventions. Avoid putting user IDs, raw request IDs, or sensitive data into high-cardinality labels.

| Observation | Interpretation |
| --- | --- |
| Primary succeeds, Shadow fails | Users still receive Primary response; new version has an issue to investigate |
| Primary fails, Shadow succeeds | Users still receive errors from Primary; Shadow success does not rescue the request |
| Both succeed, responses differ | Compare business rules and expected behavior |
| Shadow latency high, Primary stable | Possibly due to new code or Shadow resources; determine root cause |
| Primary latency rises when mirror is enabled | Shadow may be contending for shared resources or downstreams |
| No Shadow metrics | Insufficient evidence; check routes, telemetry, and sampling |

### 9.1. Decoupling response diff from the response path

If you want to compare responses:

1. Correlate Primary and Shadow using an internal correlation ID.
2. Collect normalized results from both versions.
3. Strip timestamps, random IDs, and unstable fields.
4. Mask PII/secrets.
5. Generate diffs by field and severity.
6. Store summaries/metrics; store sample payloads only if policy allows.

Never swap a Primary response for a Shadow response just because Shadow replied faster or had fewer errors in one test. Switching responses to users is a separate Canary/traffic cutover step requiring release gates and rollback capability.

## 10. Limitations of request mirroring

| Limitation | Impact |
| --- | --- |
| Requests copied asynchronously/best-effort depending on proxy | Shadow may not receive every request; do not use to prove exact counts |
| Shadow responses are discarded | Cannot measure end-to-end user experience from those responses |
| Streaming and long-lived connections | Not all proxies fully mirror stream semantics |
| Large request bodies | Increases network, memory, and buffer pressure |
| Authentication/authorization | Shadow may lack context or receive inappropriate tokens |
| Side effects | Requests may perform duplicate actions |
| Shared dependencies | Shadow can impact Stable |
| Sampling | Mirrored request sample may not be representative if sampling is flawed |
| Data freshness | Shadow and Stable may read different state due to timing or replica lag |

Traffic mirroring is supplementary evidence; it does not replace unit/integration/contract tests, load tests, security tests, or user-serving Canary releases.

## 11. Procedure for enabling, observing, and disabling traffic mirroring

### Phase A — Preparation

1. Define the goal: test parsing, logic, latency, queries, or response diffs.
2. Define endpoints and mirror rate; avoid enabling full traffic initially.
3. Confirm requests are permitted to be copied and handle sensitive data.
4. Block side effects: read-only DB, mock providers, separate queues, disabled schedulers.
5. Budget CPU/RAM/network/connections and constrain Shadow.
6. Set up Primary/Shadow-separated metrics and correlation IDs.
7. Define pause/stop conditions and on-call owners.

### Phase B — Enable at a small rate

1. Deploy Shadow with verified artifact digest and configuration.
2. Run smoke tests directly against Shadow.
3. Enable mirroring at 1–5%.
4. Verify original requests still go to Primary and client responses come from Primary.
5. Verify Shadow receives copied requests and responses do not reach clients.
6. Verify side effects, database permissions, and egress.

### Phase C — Increase the rate

1. Monitor Shadow error rate, latency, and resources.
2. Monitor Primary to detect cross-impact.
3. Compare normalized responses/results.
4. Inspect sample requests by endpoint/region/cohort.
5. Increase rate when sample size and capacity suffice.
6. Stop or lower mirroring if Shadow impacts Stable.

### Phase D — Wrap-up

1. Disable mirroring or proceed to an actual Canary if evidence meets requirements.
2. Verify no new requests reach Shadow.
3. Drain connections and stop background tasks.
4. Summarize results, discrepancies, errors, and test limitations.
5. Store release metadata and next decision.

## 12. Practice: testing a new fee calculation version

### Context

`billing-api` Stable v4.2 is serving 100% of billing requests. The team developed Shadow v4.3 changing how discounts are applied. They want to use real traffic to compare results before letting a group of customers use the new version.

Requirements:

- Stable continues returning responses to all users during the mirror phase.
- Shadow only calculates results—no invoice creation, no payment capture, and no production event publishing.
- Start mirroring at 5%, potentially increasing to 20% if safe.
- Compare totals, currency, discounts, and business errors.
- Do not log raw payment tokens or personal information.

Measurements after 10 minutes at 5% mirroring:

| Metric | Primary v4.2 | Shadow v4.3 |
| --- | ---: | ---: |
| Requests processed | 50,000 | 2,480 |
| Error rate | 0.15% | 0.8% |
| p95 backend latency | 120 ms | 190 ms |
| Average CPU | 42% | 61% |
| Differing total results | — | 37 requests |
| Payment captures | 50,000 transactions on primary flow | 0 |

### Tasks

1. Explain why clients still receive responses from v4.2 even though v4.3 processed the copies.
2. Decide whether to increase mirroring to 20%.
3. Classify the 37 differing responses and identify which fields must match.
4. Verify Shadow cannot call the payment provider or emit production events.
5. Propose metrics and stop conditions.
6. Identify evidence required before transitioning from mirroring to Canary.

### Suggested solution

Do not increase mirroring yet because Shadow's error rate is higher than Primary's and there are 37 unexplained fee calculation differences. User responses still come from v4.2 because the router keeps the Primary route at 100%; Shadow only receives copies and its responses are discarded. Classify discrepancies by discount rules, currency, rounding, and input data; verify whether differences are intentional changes or calculation bugs.

Verify using read-only database permissions, egress policies blocking payment providers, separate queues/topics or no publish permissions, and tests proving Shadow mode invokes no side effects. Increase mirroring only when error rate/latency stabilize, discrepancies are explained, resources are sufficient, and Primary is unaffected. Before Canary, test write data compatibility, session/API contracts, and rollback capability; Canary will return v4.3 responses to some users so it requires stricter release gates.

## 13. Traffic mirroring acceptance checklist

### Response path

- [ ] Original requests still go to Primary.
- [ ] Clients receive responses from Primary.
- [ ] Shadow responses are discarded and do not alter client responses.
- [ ] Metrics/logs distinguish primary and shadow.
- [ ] Response diffs use proper normalization and correlation IDs.

### Data safety and side effects

- [ ] Shadow does not capture payments or send real notifications.
- [ ] Database permissions match the objective (read-only or data copy).
- [ ] Queues, events, webhooks, and schedulers are isolated.
- [ ] Sensitive headers/cookies/tokens/PII are filtered or protected.
- [ ] Egress and service accounts follow least privilege.

### Capacity and observability

- [ ] Mirror rate starts small and can be adjusted/disabled quickly.
- [ ] Shadow resources are constrained.
- [ ] Primary suffers no latency/error increase from shared dependencies.
- [ ] Request volume, errors, latency, CPU, memory, and connection pools are monitored.
- [ ] Sampling sufficiently represents the endpoints and traffic types under test.

### Wrap-up

- [ ] Mirroring disabled and route updates verified.
- [ ] Connections drained; Shadow workers and schedulers stopped.
- [ ] Discrepancies and test limitations summarized.
- [ ] Transition to Canary only with dedicated release gates and rollback plan.

## Key takeaways

Traffic mirroring sends a copy of requests to a test version. **The Primary response continues serving users; the Shadow response is used only for observation and evaluation.** Thus, mirroring lets you test new code with near-production traffic without transferring response-serving authority to it.

To use it safely, prevent duplicate side effects, protect sensitive data, cap Shadow load, and monitor impact on Stable. Shadow responses help detect bugs or business discrepancies, but do not by themselves prove end-to-end user experience or capacity for full traffic. Only once evidence meets requirements should the team move to Canary or cutover under a separate release gate.
