# Comparing Responses Under Differing Timing, Data, or Processing Order

> **Lesson scope:** Traffic Mirroring / Shadow Traffic in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson guides sending copies of production requests to a candidate version to compare behavior and responses, handling differences caused by timing, data, and processing order while controlling load, side effects, and sensitive information. The focus is building meaningful comparisons on Kubernetes or a service mesh before making a release decision.

## 1. What is Traffic Mirroring used for?

Traffic Mirroring is a technique that copies a portion or all of the requests going to the stable version (Stable) and sends the copies to a new version (Shadow). Stable continues processing real requests and returning responses to users. Shadow processes the copies so the operations team can observe logs, metrics, errors, and responses of the new version.

~~~text
                         ┌── Stable v1 ──> real response ──> Client
Client ──> Gateway/Proxy ┤
                         └── Shadow v2 ──> response for comparison only
                                            (not returned to Client)
~~~

The goal is testing v2 using request shapes and load close to production before shifting traffic. For instance, a team upgrades a checkout API from v1 to v2. Instead of routing 5% of users to v2 like Canary, the proxy continues sending 100% of real requests to v1 and copies 10% of requests to v2. Users still receive responses from v1; v2 responses are saved for analysis.

Traffic Mirroring is especially useful when:

- Changing frameworks, runtimes, database drivers, or data serialization formats.
- Rewriting an API and needing to compare responses between the two versions.
- Changing queries, caching, pricing algorithms, or search filters.
- Checking load capacity and candidate behavior under real requests.
- Catching differences that surface only with production data, tenants, or specific request sequences.

**Mirroring is not Canary.** Canary sends a portion of real requests to the new version and new responses can reach users. Mirroring sends copied requests for testing; Shadow responses are discarded and do not decide real request outcomes. Thus, Mirroring reduces direct risk to user responses, though it does not by itself prove v2 is safe to serve production.

## 2. Comparing Traffic Mirroring with other release strategies

| Technique | Real requests handled by | Response received by users | Primary goal | Risks to control |
| --- | --- | --- | --- | --- |
| **Traffic Mirroring** | Stable; copies are additionally sent to Shadow | Stable | Compare behavior/responses on near-real requests | Increased load, duplicate side effects, sensitive data |
| **Canary** | Stable and a percentage of requests to the new version | Version that handled the request | Evaluate user experience incrementally | Real users may encounter v2 bugs |
| **Blue-Green** | Routed environment | Active environment | Shift all or most traffic between two environments | Route switching, sessions, data, and rollback |
| **Rolling Update** | Ready Pods of old/new versions per selector | Pod handling the request | Gradually replace Pods per rollout progress | Both versions serving concurrently, API/schema compatibility |
| **Recreate** | No backend during replacement | Possible interruption | Stop old version then create new version | Downtime and recovery capability |

Mirroring can be combined with other techniques. For example, before Canary, the team mirrors 10% of traffic to v2 for comparison; once responses and business logic meet requirements, start Canary at 1% and step up gradually. Both stages have distinct goals and success criteria.

## 3. What causes two responses to differ?

Byte-for-byte response comparison often produces false alarms. Two versions can process the same request yet return different values due to timing, data, environment, or execution order. You must distinguish **harmless technical differences**, **contract-permitted differences**, and **business discrepancies requiring investigation**.

### 3.1. Timing-induced differences

Suppose two versions return:

~~~json
{
  "orderId": "ord-1001",
  "status": "CONFIRMED",
  "createdAt": "2026-11-30T09:00:00.120Z",
  "processedAt": "2026-11-30T09:00:00.150Z"
}
~~~

~~~json
{
  "orderId": "ord-1001",
  "status": "CONFIRMED",
  "createdAt": "2026-11-30T09:00:00.180Z",
  "processedAt": "2026-11-30T09:00:00.220Z"
}
~~~

Timestamp differences can stem from:

- Two backends processing the request at different times because mirroring is asynchronous.
- Different timestamp precision (milliseconds, microseconds, nanoseconds).
- Unsynchronized clocks across nodes/containers.
- One version using UTC while the other formats with a timezone offset.
- One field reflecting request arrival time while another reflects DB write time.
- Time depending on external data or services.

Determine what a timestamp means in the API contract. If a field merely describes processing time, compare deltas within an allowed threshold. If a timestamp governs transaction order, expiration, coupon validity, or accounting dates, do not omit it arbitrarily from comparison.

### 3.2. Differences from auto-generated IDs or values

One version may generate a different UUID, request ID, trace ID, sequence number, or token than the other. Differing values are not necessarily bugs if the contract permits fresh generation; however, IDs linking objects or idempotency keys can carry business meaning.

Example:

~~~json
{
  "result": "accepted",
  "requestId": "a7b1",
  "status": "PENDING"
}
~~~

~~~json
{
  "result": "accepted",
  "requestId": "f92c",
  "status": "PENDING"
}
~~~

If `requestId` is purely a trace identifier, it can be normalized or excluded from body comparison. If it is a persisted `orderId` used for querying, verify uniqueness, retrievability, and data linkage rather than blindly ignoring its value.

### 3.3. Differences from data changing between two executions

Stable may read data at time T1, while Shadow receives the copy slightly later and reads data at T2. In between, another user may update a profile, price, inventory, or order status.

Example:

- Stable sees 2 items left in inventory.
- Another transaction buys out the remaining stock.
- Shadow processes slightly later and sees 0 inventory.

Two different responses may both be correct given the data state each version observed. To evaluate logic, control snapshots or explicitly identify which data serves as the comparison baseline.

Sources of data drift include:

- Primary database changing continuously.
- Replicas experiencing replication lag.
- Stable and Shadow caches out of sync.
- Differing feature flags or configurations.
- Non-equivalent tenants, access rights, or test data.
- Background jobs mutating state between the two executions.

### 3.4. Differences from processing order

Traffic Mirroring does not guarantee copies execute simultaneously or in the exact same order as original requests. This matters especially for dependent request sequences:

~~~text
Request A: create cart
Request B: add item
Request C: checkout
~~~

If Stable receives A → B → C while Shadow receives B → A → C, results can differ because the cart state did not exist yet when B ran.

Common causes:

- Proxy dispatching copies asynchronously.
- Multiple workers processing in parallel.
- Retries causing a request to appear multiple times.
- Different queue partitions or consumer concurrency.
- Requests sharing a key arriving at different times.
- Event timestamps differing from processing timestamps.

If business logic depends on ordering, use correlation keys, sequence numbers, or order-preserving replay. Never conclude an algorithm is buggy purely from a response diff when input ordering differed.

### 3.5. Differences from environment and nondeterminism

- Random numbers or sampling algorithms.
- Values dependent on locale, timezone, or configuration.
- Database queries lacking `ORDER BY`, leaving result ordering non-guaranteed.
- Floating-point calculation variations across runtimes/CPUs or operation ordering.
- Cache hits/misses and warm-up state.
- External APIs returning time-varying outputs.
- Differing feature flags or secrets between environments.

Identify which factors belong to the contract, which are implementation details, and which must be pinned in the test harness.

## 4. Designing meaningful response comparisons

### 4.1. Layered comparison

Avoid a single PASS/FAIL verdict for an entire JSON payload. Split checks into layers:

| Comparison layer | Scope | Example |
| --- | --- | --- |
| Transport | HTTP status, timeout, protocol | 200 vs 500 is a critical discrepancy |
| Contract | Required fields, types, nullability, enums | v2 missing `orderStatus` field |
| Semantic | Business meaning of values | Total amount, order status, access rights |
| Structural | Object/array structure and data relationships | Missing item, duplicate item |
| Temporal | Timestamps, expiry, duration | Wrong timezone or validity window |
| Ordering | Order of items/events/steps | Search results or event sequence |
| Performance | Latency, CPU, memory, downstream calls | v2 p95 significantly higher |
| Side effect | DB writes, message publishes, payments, webhooks | Shadow creates real transactions |

A response can match structurally yet fail semantically. For example, both return 200 with a `total` field, yet v2 calculates the total without tax. Conversely, two responses with different `requestId`s but identical business outcomes may be considered equivalent.

### 4.2. Building normalization rules

Before diffing, normalize permitted variations:

- Strip or replace trace IDs, request IDs, and nonces used strictly for tracing.
- Normalize timestamps to UTC and consistent precision.
- Compare timestamps within tolerance if allowed by contract.
- Normalize numeric and currency formatting per business rules.
- Normalize object key order since key ordering in JSON objects has no meaning.
- Sort arrays only when the API contract defines that array as an unordered set.
- Normalize whitespace or text formatting if semantics are unaffected.

Example policy:

~~~yaml
comparison:
  ignoreFields:
    - traceId
    - requestId
    - debug.processedAt
  timestampFields:
    - path: createdAt
      timezone: UTC
      toleranceMs: 500
  unorderedArrays:
    - path: recommendations
      key: productId
  numericFields:
    - path: totalAmount
      tolerance: 0.01
  requiredEqualFields:
    - status
    - currency
    - orderId
~~~

This is an illustrative configuration for a custom diff tool, not a standard Kubernetes or Istio schema. Every rule must be approved by the service owner; do not blindly ignore all timestamps, IDs, or arrays just to inflate match rates.

### 4.3. Avoid over-normalizing

Ignoring a field simply because it fluctuates can mask real bugs. For instance:

- Ignoring `createdAt` can hide wrong-date persistence bugs.
- Ignoring `orderId` can hide duplicate order creation or broken linkage.
- Sorting every array can hide broken product priority ordering.
- Using an overly wide tolerance on `totalAmount` can hide billing calculation bugs.
- Ignoring `status` can hide v2 returning `CONFIRMED` instead of `REJECTED`.

Every ignore/tolerance rule must have a rationale, owner, endpoint scope, and tests confirming it does not suppress critical signals.

### 4.4. Comparing arrays faithfully to the contract

JSON objects are key-order independent, whereas arrays can represent ordered lists. Distinguish:

- **Ordered list:** order is part of the contract, such as workflow steps, transaction lines, or ranked results.
- **Unordered set:** order carries no meaning, such as tag sets or permission sets.
- **Multiset:** order does not matter but multiplicity does; duplicates must still be caught.

If an array is an unordered set, canonicalize by business key before diffing. If it is an ordered list, compare indices and order. If it is a multiset, compare element counts instead of turning it into a Set and losing duplicates.

## 5. Controlling timing during replay and comparison

### 5.1. Recording multiple timestamps

Each mirrored request should record:

- Original received time.
- Original response time.
- Shadow dispatch time.
- Shadow received time.
- Shadow response time.
- Data snapshot/version if available.
- Event time and processing time if the request emits events.

From these, compute:

```
mirrorDelay = shadowReceivedAt - originalReceivedAt
stableLatency = originalResponseAt - originalReceivedAt
shadowLatency = shadowResponseAt - shadowReceivedAt
responseCompletionDelta = shadowResponseAt - originalResponseAt
```

Do not use timestamps from two unsynchronized nodes to draw exact latency conclusions. For latency measurement, prefer monotonic clocks within the same process or clock-skew-corrected telemetry. Wall clocks help align timelines across systems but can drift.

### 5.2. Time-dependent logic

When logic depends on time, identify which timestamp is the business input:

- Time the request was created on the client.
- Time the request arrived at the Gateway.
- Time the backend received the request.
- Time the transaction committed.
- Effective time of the event.

A late-fee calculation API may need the transaction's event time, not the later time Shadow received the copy. If the new version uses processing time instead of event time, differing responses can expose a design flaw.

In test environments, inject clocks or use fixed timestamps to verify logic. In production shadowing, do not alter request timestamps if that field is real business data; keep the payload intact and log the mirror receipt time separately.

### 5.3. Semantic tolerances

Do not apply a single threshold to all timestamps. Example:

| Field | Suggested comparison | Reason |
| --- | --- | --- |
| `processedAt` | Delta within a small bound | Reflects backend processing instant |
| `createdAt` | Verify same transaction or business event | May be a critical business timestamp |
| `expiresAt` | Compare per expiration rules and timezone | A few seconds off can alter access rights |
| `eventSequence` | Must match order/relationship | Governs processing sequence |
| `latencyMs` | Compare p50/p95/p99 distributions | Avoid single-request comparisons ignoring load |

## 6. Controlling data differences

### 6.1. Snapshots and data parity

To compare logic fairly, both versions need equivalent data views. Use:

- Point-in-time consistent database snapshots.
- Read replicas with measured watermarks or replication lag.
- Fixed anonymized test datasets.
- Fixtures built from identical inputs and initial state.
- Read-only data copies dedicated to Shadow.
- Version markers or record versions showing whether data changed.

In production mirroring, Stable and Shadow normally do not execute against the exact same transaction snapshot. If business logic requires snapshot isolation, design dedicated data fixtures or replay harnesses rather than assuming the service mesh synchronizes databases.

### 6.2. Read-only shadow

For side-effecting requests, never let Shadow execute real actions. Options:

- Shadow runs through validation/calculation and skips committing.
- Use a separate database or schema for Shadow.
- Use fake/sandbox payment, email, webhook, and notification providers.
- Block outbound network access to side-effecting systems.
- Set a shadow-mode flag in the application and reject writes.
- Emit only logs/metrics representing intended mutations instead of executing them.

For example, a POST order-creation request is mirrored to v2. If v2 shares the DB and payment gateway, the copy can create a second order and charge twice—even though the Shadow response is discarded. Not returning a response to clients **does not mean zero side effects**.

### 6.3. Idempotency and duplicate requests

Mirroring, retries, and queue delivery can cause the same request to run multiple times. Shadow must:

- Use separate namespaces/idempotency keys or safe deduplication.
- Never reuse live keys against real payment systems.
- Separate databases, queues, and storage.
- Restrict service account permissions.
- Track processed requests to avoid unintended duplicate replay.

When the goal is comparing calculations, decouple pure computation logic from persistence and side effects. This allows running identical inputs through two implementations without producing two real transactions.

### 6.4. Sensitive data

Production requests can contain tokens, personal details, addresses, payment details, or private content. Before mirroring:

- Define data categories and permitted copy scope.
- Mask/tokenize sensitive fields if test validity remains intact.
- Encrypt transit and storage.
- Restrict who can read payloads, logs, and response diffs.
- Set retention and data deletion workflows.
- Never log raw tokens, secrets, or payment data.
- Use synthetic/anonymized data wherever possible.

Masking data can alter application behavior; for example, a fake email may bypass a real validation branch. Assess trade-offs and document result limitations.

## 7. Preserving order when comparing request sequences

### 7.1. Correlation keys and sequence numbers

For related requests, attach metadata to pair them properly:

- `correlationId`: groups requests belonging to one workflow.
- `requestId`: identifies each individual request.
- `idempotencyKey`: prevents duplicate execution per contract.
- `entityId`/`aggregateId`: business entity.
- `sequenceNumber`/`version`: event order.
- `originalTimestamp`: original business time.

Example order workflow:

~~~text
correlationId = checkout-abc
  sequence 1: CreateCart
  sequence 2: AddItem
  sequence 3: ReserveInventory
  sequence 4: ConfirmOrder
~~~

Shadow must receive requests in the same relative order or be able to buffer and process events by sequence. When mirroring independent HTTP requests, proxies do not automatically preserve ordering across an entire workflow.

### 7.2. Partitioning by aggregate

For event-driven systems, partition by `entityId`/`aggregateId` so events for the same entity execute sequentially within the same partition. However, partitioning must match the live system; changing partition keys alters ordering and concurrency.

### 7.3. Detecting missing, duplicate, and out-of-order requests

Do not only diff responses. Track statistics for:

- Original requests lacking a mirror copy.
- Mirrored requests dispatched multiple times.
- Shadow processing a later request before an earlier one.
- Skipped or duplicated events.
- Requests timing out before Shadow finishes.
- Responses failing to pair with original requests.

These are coverage and integrity metrics for the test. If requests are missing or reordered, you cannot conclude two versions are equivalent solely from the subset of paired responses.

## 8. Measuring and classifying response diffs

### 8.1. Recording each comparison pair

A comparison record should contain:

| Field | Meaning |
| --- | --- |
| `releaseId` | Release under test |
| `originalRequestId` | Stable request ID |
| `shadowRequestId` | Shadow request ID |
| `correlationId` | Workflow or event group |
| `endpoint`/`method` | Invoked API |
| `stableVersion`/`shadowVersion` | Both versions |
| `statusStable`/`statusShadow` | HTTP statuses |
| `latencyStable`/`latencyShadow` | Processing duration per backend |
| `payloadHash` | Hash of normalized payload or policy-approved fingerprint |
| `diffCategory` | TIME, DATA, ORDER, CONTRACT, SEMANTIC, PERFORMANCE |
| `diffSeverity` | INFO, WARNING, ERROR, CRITICAL |
| `dataVersion`/`snapshot` | Data version used for comparison |
| `mirrorDelay` | Delay from original request to Shadow |

Do not store raw bodies by default if bodies hold sensitive data. Store masked diffs, hashes, field paths, and metadata sufficient for investigation.

### 8.2. Classifying discrepancy severity

| Level | Examples | Action |
| --- | --- | --- |
| **INFO** | Different trace ID, different object key order | Normalize or ignore per policy |
| **WARNING** | Timestamp skew within tolerance, reordered unordered array | Verify contract and canonicalization rules |
| **ERROR** | Missing field, HTTP status mismatch, notable latency spike | Investigate before Canary |
| **CRITICAL** | Wrong total amount, wrong access control, data loss, duplicate side effect | Stop test, contain, and run incident process |

Diff rates must be computed over validly paired requests alongside coverage reporting. If only 60% of requests were mirrored or paired, a 99% match rate on the remainder does not reflect overall quality.

### 8.3. Metrics to monitor

- mirror attempted / mirror delivered / mirror completed.
- mirror drops, timeouts, and queue backlog.
- response status mismatches.
- semantic diff rate and contract diff rate.
- field-level mismatches by endpoint.
- missing/duplicate/out-of-order requests.
- Shadow p50/p95/p99 latency.
- CPU, memory, connection pools, and downstream load.
- side effects blocked/attempted.
- coverage by endpoint, tenant, region, and cohort.

Never treat mirror error metrics as Stable availability metrics. A Shadow error does not fail real requests, though it signals v2 is not ready.

## 9. Implementing Traffic Mirroring on Kubernetes with Istio

Plain Kubernetes Services lack a standard API for copying HTTP requests to another backend. Mirroring is typically provided by a service mesh, proxy, or API gateway. The example below uses Istio `VirtualService`; verify the installed Istio version and CRDs.

### 9.1. Separating Stable and Shadow Services

Assume namespace `demo-mirror`. Stable v1 has Service `checkout-stable`; Shadow v2 has Service `checkout-shadow`. Shadow Pods must run in a non-side-effecting mode with separate resources.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-stable
  namespace: demo-mirror
spec:
  selector:
    app: checkout
    version: v1
  ports:
    - name: http
      port: 8080
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-shadow
  namespace: demo-mirror
spec:
  selector:
    app: checkout
    version: v2
  ports:
    - name: http
      port: 8080
      targetPort: 8080
~~~

Stable and Shadow have separate selectors so the proxy can route primary and mirrored traffic independently. Do not expose Shadow Service on public ingress unnecessarily; restrict access via network policies and service identities.

### 9.2. Istio VirtualService mirroring 10% of requests

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: checkout
  namespace: demo-mirror
spec:
  hosts:
    - checkout.example.com
  http:
    - route:
        - destination:
            host: checkout-stable.demo-mirror.svc.cluster.local
            port:
              number: 8080
      mirror:
        host: checkout-shadow.demo-mirror.svc.cluster.local
        port:
          number: 8080
      mirrorPercentage:
        value: 10
~~~

In this example:

- Primary requests still route to `checkout-stable`.
- The proxy sends copies per the mirror percentage to `checkout-shadow`.
- Responses from `checkout-shadow` are not returned to clients.
- 10% is a traffic sampling setting; verify actual mirrored request counts via metrics.
- Mirroring is best-effort per proxy mechanics; do not assume every copy is delivered or completed.

To mirror 100% in a lab, set `mirrorPercentage.value` to `100` after confirming capacity and side-effect controls. Never start at 100% in production without assessing doubled load and downstreams.

### 9.3. Checking configurations and endpoints

~~~bash
kubectl -n demo-mirror get pods -l app=checkout,version=v1
kubectl -n demo-mirror get pods -l app=checkout,version=v2
kubectl -n demo-mirror get endpointslices \
  -l kubernetes.io/service-name=checkout-stable
kubectl -n demo-mirror get endpointslices \
  -l kubernetes.io/service-name=checkout-shadow
kubectl -n demo-mirror get virtualservice checkout -o yaml
~~~

Verify:

- Both Stable and Shadow have Ready endpoints.
- Service selectors target the right versions.
- VirtualService primary route still targets Stable.
- Mirror destination targets Shadow.
- No other route accidentally sends real users to Shadow.
- Shadow logs/metrics can distinguish mirrored requests.

### 9.4. Limitations of the Istio example

The manifest above illustrates basic HTTP mirroring. You must add `DestinationRule`, TLS, authentication, `AuthorizationPolicy`, `NetworkPolicy`, resource limits, and traffic policies suited to the environment. Some versions or proxies rewrite headers/hosts when mirroring; applications should not rely on those headers as sole proof of request identity.

Istio does not isolate DBs or side effects automatically. Shadow workloads must be designed and configured safely on their own. If header/body filtering, redaction, or request-order preservation is needed, a dedicated gateway/proxy/filter or replay service may be required; not every feature exists inside `VirtualService`.

## 10. Designing Shadow to prevent side effects

### 10.1. Application shadow mode

A Shadow application can accept configuration flags to:

- Allow validation, calculation, and serialization.
- Block transaction commits.
- Suppress emails, SMS, webhooks, or push notifications.
- Suppress real payment captures/refunds.
- Suppress real shipments, reservations, or external tickets.
- Record intended outputs into a separate comparison store.
- Log intended write operations as intents/logs.

Shadow flags must be tested to verify every side-effect path is blocked. Setting a flag only at the controller layer while a background worker still publishes messages is insufficient.

### 10.2. Separating dependencies

Prefer:

- Dedicated Shadow DB/schema or read-only account.
- Dedicated queues/topics or disabled consumers.
- Separate cache namespace.
- Sandbox providers for payments/emails/webhooks.
- Separate storage bucket.
- Least-privilege service account.
- Egress policies permitting only required dependencies.

If Shadow reads the production DB, evaluate query load and read permissions. If using a read replica, measure replication lag to explain data drift.

### 10.3. Load limits

Traffic Mirroring adds requests to Shadow. If Stable receives 10,000 requests/second and mirrors 50%, Shadow can receive roughly 5,000 requests/second before accounting for retries, fan-out, and request sizes. This is additional load, not redistributed load from Stable.

Implement:

- Starting with a small percentage.
- Capping concurrency and queue backlogs.
- Setting timeouts for Shadow requests.
- Avoiding unbounded retries.
- Applying rate limits/circuit breakers for dependencies.
- Monitoring CPU, memory, DB connections, and downstream QPS.
- Lowering or disabling mirroring whenever Shadow impacts Stable.

Never let Shadow exhaust connection pools, CPU, or quotas of shared systems. Separate resource requests/limits and quotas to bound blast radius.

## 11. Workflow for analyzing response diffs

A comparison workflow can follow these steps:

1. **Capture:** take original requests per policy, attaching `requestId`/`correlationId` and `releaseId`.
2. **Mirror:** send copies to Shadow, recording dispatch time and mirror rate.
3. **Collect:** gather responses, latencies, logs, and metadata from both versions.
4. **Pair:** match pairs via correlation/request ID; exclude unpaired records from comparison samples and report coverage.
5. **Normalize:** apply normalization rules for timing, IDs, numbers, and arrays per contract.
6. **Diff:** compare statuses, schemas, semantic fields, ordering, latency, and side effects.
7. **Classify:** assign category and severity; separate expected changes from bugs.
8. **Investigate:** check data snapshots, request ordering, configs, traces, and dependencies.
9. **Decide:** continue mirroring, adjust rules, fix v2, or stop testing.
10. **Release gate:** transition to Canary/Blue-Green only when guardrails pass and owners approve.

### 11.1. Example of a response diff

Stable:

~~~json
{
  "orderId": "O-100",
  "status": "CONFIRMED",
  "total": 125.50,
  "currency": "VND",
  "processedAt": "2026-11-30T09:00:00.120Z",
  "items": [
    {"sku": "A", "quantity": 1},
    {"sku": "B", "quantity": 2}
  ]
}
~~~

Shadow:

~~~json
{
  "orderId": "O-100",
  "status": "CONFIRMED",
  "total": 125.5,
  "currency": "VND",
  "processedAt": "2026-11-30T09:00:00.430Z",
  "items": [
    {"sku": "B", "quantity": 2},
    {"sku": "A", "quantity": 1}
  ]
}
~~~

Assessment:

- `total`: `125.50` and `125.5` may be equivalent if decimal/currency rules permit.
- `processedAt`: 310 ms offset; check tolerance and field semantics.
- `items`: order flipped; if the API contract enforces ordering this is a diff, whereas if unordered it can be canonicalized by SKU.
- `orderId`/`status`/`currency`: must match because they carry business meaning.

Do not conclude PASS just because three key fields match. Verify whether `orderId` represents the same transaction in Shadow or merely an independent write copy, and confirm zero side effects occurred.

### 11.2. Building a diff report

A good report summarizes:

| Metric | Example |
| --- | ---: |
| Stable requests | 100,000 |
| Mirror attempted | 10,000 |
| Mirror completed | 9,850 |
| Pairable responses | 9,800 |
| Coverage of mirror attempted | 98.5% |
| Contract mismatches | 12 |
| Semantic mismatches | 3 |
| Time-only differences | 420 |
| Order-only differences | 85 |
| Shadow timeouts | 150 |
| Critical side effects blocked | 0 |

Numbers are illustrative. Report both denominators and coverage rates; never report match rate alone if mirrors were dropped or failed to pair.

## 12. Criteria for stopping, continuing, and moving to Canary

### Continue Mirroring

- Coverage is sufficiently high and stable.
- Zero critical semantic/contract diffs.
- Timestamp/order diffs explained by contract.
- Shadow causes zero side effects.
- Resources and dependencies remain unaffected.
- Sufficient requests represent target endpoints, tenants, regions, and peak loads.

### Pause or reduce mirror rate

- Shadow latency rises and backlog grows.
- Mirror delivery drops or proxy overloads.
- Metric provider drops data.
- Requests carrying out-of-policy sensitive info are detected.
- Suspected side effects or shared dependency contention.
- Insufficient sample size to conclude.

### Stop testing immediately

- Shadow executes unplanned real payments/notifications/data writes.
- Data leak or out-of-scope access detected.
- Mirror load degrades Stable or critical dependencies.
- Critical response errors such as wrong totals, permissions, or transaction statuses.
- Request ordering or duplicates cause uncontrollable side effects.

### Move to Canary

Transition only when:

- Diff rule set approved by owners.
- Critical semantic/contract mismatches resolved.
- Shadow load measured and capacity ready for live traffic.
- Data and migrations compatible.
- Feature flags and rollback tested.
- Versioned dashboards/alerts ready.
- Guardrails and suitable starting Canary percentage configured.

Mirroring does not guarantee user-facing latency of v2 equals shadow latency in all conditions. Proxy dispatch, network paths, concurrency, and dependencies can differ; evaluate performance separately and then Canary with live traffic.

## 13. Practice: comparing Stable and Shadow

### Objectives

- Deploy two versioned backends.
- Mirror requests via Istio.
- Pair responses by correlation ID.
- Normalize timestamps, IDs, and arrays per contract.
- Classify diffs caused by timing, data, and ordering.
- Prevent Shadow from causing side effects.

### Lab prerequisites

- Test Kubernetes cluster with Istio sidecar/gateway and VirtualService CRD.
- Namespace `demo-mirror`.
- Services `checkout-stable` v1 and `checkout-shadow` v2.
- Demo app with versioned endpoints and correlation IDs.
- Log/metric store or response diff script.
- Shadow configured read-only or backed by a sandbox.
- Never mirror real payment requests or sensitive production payloads.

### Lab A — Mirror read-only requests

1. Deploy Stable v1 and Shadow v2.
2. Confirm both Services have Ready endpoints.
3. Apply VirtualService mirroring 10%.
4. Send a batch of GET/read-only requests through the hostname.
5. Verify clients receive v1 responses.
6. Check Shadow logs confirming copies arrive with correlation IDs.
7. Raise mirroring to 50% in the lab; monitor CPU, latency, and downstreams.
8. Lower rate to 0 and confirm no new mirrored requests arrive.

### Lab B — Compare timestamps and IDs

1. Send identical inputs to Stable and Shadow.
2. Collect responses and record receipt/processing times of each backend.
3. Generate a raw diff report.
4. Normalize `requestId`/`traceId` and timestamps within defined tolerances.
5. Re-compare and verify business fields remain checked.
6. Test altering an expiry-significant timestamp to confirm diffs are not suppressed.

### Lab C — Compare arrays and request ordering

1. Send workflow CreateCart → AddItem → Checkout.
2. Mirror requests with a shared correlation ID.
3. Intentionally delay the first request or send events out of order in the lab.
4. Inspect response diffs and sequence logs.
5. Add sequence numbers/buffering or order-preserving replay.
6. Confirm duplicates and out-of-order cases are detected separately.

### Lab D — Check side effects

1. Send a simulated POST order-creation request.
2. Confirm Stable writes to the lab sandbox.
3. Verify Shadow only computes/records comparison results without creating real transactions.
4. Intentionally trigger a side-effect branch in the lab to confirm guardrails detect it.
5. Disable mirroring, collect logs, and confirm zero unexpected data exists.

### Lab log

| Step | Mirror rate | Paired requests | Semantic diffs | Time/order diffs | Side effects | Decision |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Baseline | 0% | — | — | — | None | Prepare |
| Read-only | 10% | Record counts | Record counts | Record counts | None | Proceed |
| Increased | 50% | Record counts | Record counts | Record counts | None | HOLD/PASS |
| Fault injection | 50% | Record counts | Intentional | Intentional | Blocked | Investigate |
| Disabled | 0% | — | — | — | None | Complete |

## 14. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Treating Mirroring as Canary | Assuming users experienced Shadow responses | Distinguish response paths and test goals |
| Byte-for-byte JSON diffing | Many false positives from IDs, timestamps, key order | Normalize per contract then run semantic diff |
| Ignoring all timestamps | Masks expiry, transaction timing, or audit bugs | Define semantics of every field |
| Sorting all arrays | Masks priority ordering or workflow bugs | Canonicalize only contract-unordered arrays |
| Sharing DB and payment providers | Creates duplicate transactions/side effects | Shadow read-only, sandboxes, and separate dependencies |
| Omitting correlation IDs | Mispairs responses or fails to find pairs | Propagate request/correlation IDs |
| Ignoring data drift | Misleading conclusions when Stable/Shadow read different states | Snapshots, watermarks, and data versions |
| Mirroring 100% from the start | Spikes load and overwhelms dependencies | Ramp rates gradually and set caps |
| Looking only at response diffs | Misses latency, missing requests, and side effects | Monitor coverage, performance, ordering, and data |
| Logging full payloads | Leaks tokens and sensitive data | Mask, minimize, access-control, and set retention |
| Treating zero response diffs as sufficient | Coverage may be low or requests unmirrored | Report sample size, coverage, and missing/duplicates |
| Ignoring request ordering | Discrepancies caused by reordered workflows | Correlation, sequencing, and replay policies |

## 15. Knowledge self-check

1. In Traffic Mirroring, which version returns responses to clients?
2. Why can Shadow responses differ in timestamps even when both versions run identical logic?
3. When is sorting an array before comparison permitted?
4. Why should payment POST requests not be mirrored to a backend sharing the payment gateway?
5. If Stable and Shadow read the DB at different times, what evidence distinguishes data drift from a logic bug?
6. Why does pausing or disabling a mirror route not guarantee all in-flight requests have stopped?
7. Two responses share `orderId` but have different `total`s. Should this be ignored because timestamps differ?
8. Why report coverage alongside the response match rate?
9. Does Traffic Mirroring prove v2's user-facing performance?
10. What conditions must be met before transitioning from Mirroring to Canary?

**Reference answers:** (1) Stable; (2) asynchronous mirroring, clock skew, and differing processing durations; (3) only when the contract defines the array as unordered; (4) copies can trigger duplicate real transactions; (5) snapshots/versions/watermarks and data timelines; (6) open connections or already-dispatched requests may still complete; (7) no, `total` is a semantic field requiring investigation; (8) unpaired or dropped samples can skew match rates; (9) not completely, proxy paths and dependencies can differ; (10) critical diffs resolved, side effects blocked, coverage/load verified, data compatible, rollback and guardrails ready.

---

**Operational principle:** Traffic Mirroring is valuable only when response pairs are matched accurately, differences are evaluated against contracts, and Shadow produces zero unintended side effects. Normalize harmless variations while preserving vital business signals; measure coverage, timing, data, and ordering to know precisely what was verified before moving to Canary.
