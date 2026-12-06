# Distinguishing Dark Launch, Canary, and Shadow Traffic by Verified Behavior Scope

## 1. Three Ways to Introduce New Code to Production, Three Verification Scopes

Dark launch, Canary, and shadow traffic all help engineering teams evaluate a change in production before full expansion. However, they differ on the most important questions: **does the new code execute, which requests enter the new code, which response is returned to the user, and which side effects are allowed to happen?**

- **Dark launch:** new code or a new feature is deployed, but hidden or disabled for general users. Developers can verify deployment, configuration, startup health, and turn the feature on for internal/allowed groups. General users do not receive the new behavior yet.
- **Canary:** a portion of real user requests is handled by the new version. Responses from the new version are returned to users and can produce real production side effects. The goal is to verify release safety and quality under real usage conditions with bounded blast radius.
- **Shadow traffic:** production requests are mirrored to the new version to observe its processing. The stable version still produces the primary response returned to users; the shadow response is discarded. The goal is to validate compatibility, performance, or processing differences without letting shadow results drive user responses.

These three approaches are not interchangeable names for the same action. They can be combined in a single release plan, provided you explicitly define which requests are processed, which results take effect, and which side effects are permitted.

| Criterion | Dark Launch | Canary | Shadow Traffic |
| --- | --- | --- | --- |
| New code deployed? | Yes | Yes | Yes |
| New code executed? | No for general users; can be enabled internally or run in hidden mode | Yes, for a fraction of real requests | Yes, via mirrored requests |
| Who receives the new response? | Usually no general users; allowed groups may see the feature if enabled | Users within the Canary scope | No one receives shadow responses; primary response stays from Stable |
| Does new response affect user behavior? | No while disabled; potentially yes for enabled internal groups | Yes | Not directly |
| Production side effects | Only when the code path is triggered; must be controlled | Can occur like normal production requests | Must be blocked, mocked, or isolated to avoid duplicate effects |
| Primary goal | Deployment readiness, config, visibility/feature control | Release safety and quality on real traffic | Compare processing and compatibility on real requests without altering primary responses |

## 2. Dark Launch: Deploy First, Enable Behavior Later

### 2.1. How It Works

Dark launch separates two moments:

1. **Deploy:** put the new code, binary, or container into production while keeping the feature turned off or hidden from general users.
2. **Enable:** turn on the new behavior via a feature flag or allowlist for a controlled scope once the operations team is ready.

For example, the orders service deploys code supporting a new delivery method, but the `new-delivery-method` flag is off. New Pods start up, register metrics, read configuration, and pass health checks. Existing UI and APIs keep using the old behavior. When ready, the product team enables the flag for internal accounts to verify the flow before opening it to customers.

Dark launch is useful when you need to:

- Verify artifacts, configuration, secrets, permissions, and dependencies after deployment.
- Decouple code deployment timing from feature announcement timing.
- Prepare infrastructure or schemas before enabling behavior.
- Test the new flow using internal accounts or trial tenants.
- Use a feature flag as a kill switch to quickly shut off new behavior.

### 2.2. Dark Launch Does Not Mean Zero Code Execution

When a flag is off, only the new UI/API surface might be hidden; the code still boots, registers dependencies, builds caches, or loads models. Some systems run background tasks to verify readiness. Therefore, document the exact scope:

- Code is deployed but never enters the new processing branch.
- Code runs health/prewarm routines without serving business requests.
- Code is enabled for internal accounts and new responses appear only to that group.
- Code runs in the background against production data without emitting external results.

The last case requires assessing side effects and borders on shadow processing. If requests are duplicated and responses discarded, label it accurately as shadow traffic so operators do not misjudge impact.

### 2.3. Feature Flags and Enablement Controls

Example flag configuration:

~~~yaml
features:
  new-delivery-method:
    enabled: false
    allowed-tenants:
      - internal-qa
    rollout-percentage: 0
~~~

This structure is illustrative; actual feature flag systems may store rules in a separate service. Distinguish between:

- Globally enabled flags.
- Flags enabled by tenant/account/user cohort.
- Flags enabled for a percentage of users.
- Flags enabled by environment or internal staff group.

Flag change permissions must be controlled and audited. Do not let clients send an arbitrary header to be treated as an internal user. Cohorting must rely on trusted server-side identities/claims.

If flags are injected via environment variables, updating a ConfigMap does not cause running containers to pick up the new value; a new Pod rollout is needed. With a feature flag service or dynamic config, define caching, propagation time, disconnected behavior, and safe defaults.

### 2.4. What Can Dark Launch Verify?

| Can Verify | Cannot Conclude from Dark Launch Alone |
| --- | --- |
| Image runs, Pods are Ready, config/secrets load | General users will have a good experience |
| Runtime has permissions to reach dependencies | Dependencies can withstand real feature load |
| Flag toggles accurately per rules | Conversion or retention will improve |
| Internal accounts can complete the enabled flow | Compatibility across all client/tenant types |
| Dashboards and kill switch work | New code handles production request distribution without representative traffic |

Dark launch lowers risk by decoupling deployment from enablement, but it does not replace Canary releases or load/performance testing when real load verification is required.

## 3. Canary: A Portion of Real Requests Receive Responses from the New Version

### 3.1. How It Works

Canary deploys the new version alongside Stable and shifts a slice of production requests to the new group. Requests are processed normally; responses from Canary are returned to users and side effects can be written to databases, queues, or external services.

~~~mermaid
flowchart TD
    U[Production requests] --> R[Gateway / Router]
    R -->|95%| S[Stable v1]
    R -->|5%| C[Canary v2]
    S --> DS[(Production data)]
    C --> DS
    S --> US[Response from Stable]
    C --> UC[Response from Canary]
    US --> U
    UC --> U
    C --> M[Metrics / Logs / Traces]
    S --> M
~~~

The 95/5 split is just an example. Distribution can be by request, user, tenant, region, or authenticated header. Verify actual distribution ratios because sticky sessions, connection reuse, and retries can skew traffic away from configured weights.

### 3.2. Scope of Impact

Canary tests on the live serving path. If `v2` returns an incorrect response, users in the Canary group see that output. If `v2` creates orders, charges payments, or emits messages, those are real production actions.

Therefore, before opening Canary:

- Ensure schemas and data remain compatible with both `v1` and `v2` during the rollback window.
- Implement idempotency and retry controls for write operations.
- Separate metrics/logs by version and release ID.
- Define guardrails for errors, latency, resources, and business indicators.
- Ensure authority/ability to drop weight to 0 or route back to Stable.
- Ensure Stable retains enough capacity to absorb traffic upon rollback.

### 3.3. Weighted Routing Example with Istio

To distribute by request percentage, declare a `DestinationRule` with two subsets and a `VirtualService` setting weights:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: orders
  namespace: prod
spec:
  host: orders
  subsets:
    - name: stable
      labels:
        track: stable
    - name: canary
      labels:
        track: canary
---
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: orders
  namespace: prod
spec:
  hosts:
    - orders
  http:
    - route:
        - destination:
            host: orders
            subset: stable
          weight: 95
        - destination:
            host: orders
            subset: canary
          weight: 5
~~~

This example requires Istio to be installed, traffic flowing through the appropriate mesh/gateway, and the `orders` Service and `track` Pod labels to exist. Standard Kubernetes Service selectors cannot split request weights accurately. If using another ingress controller, Gateway API implementation, or cloud load balancer, verify the weighted routing semantics of that specific implementation.

### 3.4. What Can Canary Verify?

Canary verifies the new version against real requests and real outcomes:

- Error rates, timeouts, exceptions, and retries.
- p50/p95/p99 latency by route/region/version.
- CPU, memory, connection pools, and queue lag by track.
- API, data, and dependency compatibility under production traffic.
- Business KPIs such as checkout success, order creation, payment failures, and duplicates.

Canary uncovers regressions invisible to dark launches, at the cost of exposing cohort users to potential impact. Initial percentages, request types, and stop thresholds must match the risk profile.

## 4. Shadow Traffic: Processing Mirrored Requests Without Returning New Responses

### 4.1. How It Works

Shadow traffic (request mirroring) sends a copy of production requests to an experimental backend. The original request still goes to Stable, and Stable's response is returned to the user. The shadow backend processes the copy to capture responses, latency, errors, or resource usage; shadow responses are never used as the primary response.

~~~mermaid
flowchart TD
    U[Production request] --> R[Gateway / Mesh]
    R -->|Original request| S[Stable v1]
    S -->|Primary response| U
    R -.->|Mirrored request| H[Shadow v2]
    H --> X[Shadow metrics / response diff]
    X --> O[Internal observation]
    H -.-> Z[No response returned to user]
~~~

Shadowing fits scenarios where you want to:

- Compare processing outputs between `v1` and `v2` on identical inputs.
- Test new parsers, serializers, API contracts, or algorithms.
- Measure candidate latency and CPU under real production request distributions.
- Catch real-world input edge cases missed by synthetic tests.
- Evaluate compatibility before starting a Canary.

### 4.2. Shadow Responses Are Discarded, Yet Requests Still Consume Resources

Never assume shadow means "zero impact." Mirrored requests still consume CPU/memory, connections, network bandwidth, database queries, and quotas. If the candidate sends emails, processes payments, writes to a database, or publishes messages, side effects can occur twice even though the shadow response is dropped.

Before mirroring:

- Disable or stub payments, emails, SMS, webhooks, and side-effecting integrations.
- Use read-only databases, data replicas, or sandboxed transactions where appropriate.
- Isolate queues/topics and disable shadow consumers/schedulers.
- Enforce idempotency or deduplication for unavoidable operations.
- Cap mirror percentage, concurrency, timeouts, and retries.
- Control sensitive data, tokens, cookies, headers, and request bodies being mirrored.

If side effects cannot be prevented safely, do not mirror those requests. Mirror only read endpoints or generate sanitized synthetic requests.

### 4.3. Traffic Mirroring Example with Istio

An Istio `VirtualService` can send 100% of primary requests to Stable while mirroring a fraction to Shadow:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: orders
  namespace: prod
spec:
  hosts:
    - orders
  http:
    - route:
        - destination:
            host: orders-stable
          weight: 100
      mirror:
        host: orders-shadow
      mirrorPercentage:
        value: 25
~~~

The example illustrates mirroring 25% of requests to `orders-shadow`; the primary response still comes from `orders-stable`. In real deployments, ensure destination services exist, mesh routing applies, and verify field support for your Istio version. Some implementations alter headers or handling on mirrored requests; verify with tests.

The shadow backend must be built safely. Never assume the proxy automatically blocks database writes or external API calls. Mirroring only duplicates traffic at the routing layer; the shadow application can still run full logic and side effects unless separately controlled.

### 4.4. Comparing Responses

Response diffing can compare:

- HTTP status codes and error classes.
- JSON fields, schemas, and business values.
- Significant headers such as cache, content type, or version.
- Latency, timeouts, and response sizes.
- Computed values or record ordering.

Do not perform naive byte-for-byte comparisons if responses contain timestamps, random IDs, unstable ordering, or personal data. Normalize volatile fields and compare semantic fields. Do not log full requests/responses containing PII or secrets; apply redaction, sampling, access controls, and proper retention.

### 4.5. What Can Shadow Traffic Verify?

| Can Verify | Cannot Conclude from Shadow Alone |
| --- | --- |
| Candidate handles production request patterns | Users will accept or like the candidate response |
| Where candidate responses diverge from Stable | Conversion/retention impact of new responses |
| Latency and resources when processing copies | Exact production load if mirror rate or concurrency differs |
| Parser/API/dependency errors on real inputs | Safe side effects if shadow writes were isolated/disabled |
| Technical input/output compatibility | Canary will be safe once the candidate writes real data |

## 5. Comparison by Verified Behavior Scope

| Question | Dark Launch | Canary | Shadow Traffic |
| --- | --- | --- | --- |
| Is new code in production? | Yes | Yes | Yes |
| When does the new code path execute? | When flag/allowlist is on or hidden task triggers | When real requests route to candidate | When requests are mirrored to candidate |
| Do users see the new response? | Only enabled groups if exposed; general users do not | Yes, within Canary cohort | No; Stable remains the primary response |
| Does it write real data? | Depends on code path and config | Yes, like regular production requests | Should not; side effects must be blocked or isolated |
| Measures behavior on real inputs? | Not necessarily | Yes | Yes, via request copies |
| Measures user reaction to variants? | Insufficient if unexposed | Observable, though not a formal statistical experiment by default | No |
| Risk of users seeing new errors | Low when flag off and internal-only | Present within Canary cohort | Lower since shadow responses are dropped |
| Dependency/resource risk | Depends on whether code executes | Scales with candidate traffic | Scales with mirrored request volume |
| Best suited for verifying | Readiness, config, permissions, enablement | Reliability and business flows on real traffic | Processing/response diffing and performance on real inputs |

### 5.1. Choosing by Question to Answer

| Release Team Question | Appropriate Approach |
| --- | --- |
| Is code deployed, configured, and connected to dependencies? | Dark launch |
| Can the feature be turned on exclusively for staff or internal tenants? | Dark launch with allowlist/feature flag |
| Does the candidate process production requests identically to Stable without returning new responses yet? | Shadow traffic |
| Is the new version stable enough to serve real users? | Canary |
| Does the new version improve conversion or user experience? | Dedicated A/B testing, potentially run after safe release |
| Need more capacity without changing behavior or version? | Scaling—not dark launch, Canary, or shadow |

## 6. Data and Side-Effect Risks to Control

### 6.1. Databases and Transactions

With Canary, the candidate can write to the production database. Schemas must remain compatible with Stable if rollback is still required. New values unreadable by Stable can break reads/writes after routing back.

With Shadow, mirrored requests can execute write statements twice. Sharing a database lets shadow create duplicate records, mutate states, or hold locks that slow Stable. Prefer read-only databases, replicas, safe transaction rollbacks, or mocked dependencies. Note that a database rollback does not undo side effects sent outside the database.

With Dark launch, a disabled flag does not guarantee no migrations or background tasks run. Clarify what runs at application startup vs. what runs only when the flag is enabled.

### 6.2. Queues, Events, and Workers

- Canary workers may consume production messages and emit new events. Check event schemas, consumer compatibility, idempotency, and ownership.
- Shadow workers must not ack/commit production queue offsets or emit real events. Use isolated topics or safe replay.
- Dark launch can deploy workers scaled to 0 replicas or pause schedulers until enablement time.

### 6.3. Payments, Email, and External APIs

Shadow traffic can double-charge payment providers, double-send emails, or trigger duplicate webhooks unless the app distinguishes mirrored requests. Use sandboxes/mocks or side-effect-blocking adapters. Never assume dropping the HTTP response prevented the transaction.

Canary handles real traffic, so idempotency keys, reconciliation, and error handling are mandatory. For irreversible side effects, enforce stricter stop thresholds.

### 6.4. PII, Tokens, and Privacy

Mirrored requests may carry cookies, bearer tokens, addresses, emails, payment details, or personal data. Before duplicating:

- Mirror only necessary endpoints and fields.
- Redact tokens, cookies, secrets, and sensitive fields.
- Restrict log/trace read access and retention windows.
- Encrypt data in transit and at rest.
- Assess where shadow runs, including region and data residency rules.
- Never send real data into unauthorized environments.

If request data cannot be protected per policy, do not mirror it; use synthetic data or test inside approved environments.

### 6.5. Preserving Data Compatibility Across the Release Lifecycle

Dark launch, Canary, and Shadow can all run new code while Stable or legacy consumers still exist. Verify both schemas and actual data values:

- **Expand:** add new columns, fields, or structures in a way the current version can still read/write.
- **Migrate:** backfill or transform data in batches, idempotently, with invariant checks.
- **Contract:** remove old structures only once no running version, job, consumer, or rollback path requires them.

For Canary, new data written by the candidate must be understood by Stable if traffic routes back. For Shadow, block mirrored requests from mutating real data; use an isolated DB/schema or sandbox to test write paths. For Dark launch, an inactive flag does not stop pipeline or startup-hook migrations, so document which migrations execute prior to feature activation.

| Mechanism | Data Condition to Prove |
| --- | --- |
| Dark launch | Schema/config prepared without triggering unintended business behavior; flag off does not let the new path write data |
| Canary | Stable and Canary can both read data during the overlap window; side effects are idempotent and reconcilable |
| Shadow | Requests run against read-only/sandbox data; zero duplicate writes, messages, or external transactions |

## 7. Sequencing Dark Launch, Shadow, and Canary

The three mechanisms complement one another:

~~~mermaid
flowchart TD
    A[Build and test artifact] --> B[Dark launch: deploy, flag off]
    B --> C[Verify config, permissions, readiness]
    C --> D[Shadow: mirror requests safely]
    D --> E[Compare responses, errors, and latency]
    E --> F{Criteria met?}
    F -- Not yet --> G[Keep flag off, fix candidate]
    G --> C
    F -- Met --> H[Canary: open slice of real traffic]
    H --> I[Observe errors, data, and business KPIs]
    I --> J{Guardrails met?}
    J -- No --> K[Route traffic to Stable, turn off flag]
    J -- Yes --> L[Gradually expand / complete release]
~~~

This sequence is not mandatory for every release. Skip shadow if processing comparison is unnecessary, or skip dark launch for simple apps. Select steps according to risk level, change type, and observability maturity.

### 7.1. Responsibilities of Feature Flags

Feature flags can:

- Hide a feature after deployment.
- Enable for an internal allowlist.
- Quickly disable a faulty code path.
- Control enablement scope by tenant/cohort.

Feature flags do not automatically:

- Route requests between two Deployments.
- Mirror production traffic.
- Prevent side effects if the code path still runs.
- Guarantee schema/data compatibility.
- Replace health checks or traffic routing.

Flags require owners, safe defaults, audit logs, expiry/removal plans, and testing for flag-service unavailability. Avoid leaving experimental flags around indefinitely and creating unmanageable logic branches.

### 7.2. When to Stop Each Mechanism

| Mechanism | Stop Condition | Action |
| --- | --- | --- |
| Dark launch | Pod/health/config failure, unsafe flag evaluation, or unwanted side effects | Keep flag off, isolate code path, fix config, or roll back artifact |
| Shadow | Rising dependency load, side effects, PII leak, severe response diff | Drop mirror percentage to 0, shut down shadow backend, inspect data and logs |
| Canary | 5xx/latency/business KPIs breach guardrails, data or payment errors | Drop weight to 0/Stable, turn off flag if needed, reconcile side effects, decide rollback/roll forward |

## 8. Observability and Verification Criteria

### 8.1. Separate Metrics by Role

Label clearly:

- Release ID, version, digest, and config revision.
- Track: stable, canary, shadow.
- Feature flag/variant where applicable.
- Route, region, and request type.

Never use user ID, email, order ID, or request ID as high-cardinality metric labels. Detailed identifiers belong in access-controlled logs/traces.

### 8.2. Dashboards by Mechanism

| Mechanism | Focus Metrics | Required Evidence |
| --- | --- | --- |
| Dark launch | Pod Ready, startup, flag evaluation, config errors, dependency health | Feature remains off for general users; only permitted internal group enabled |
| Canary | Traffic share, 5xx, timeouts, p95/p99, CPU/request, business KPIs | Real requests hit candidate; candidate responses returned; guardrails pass |
| Shadow | Mirror rate, shadow request count, response diff, latency, resources, dependency load | Stable serves primary response; shadow response discarded; side effects blocked |

### 8.3. Avoiding False Conclusions

- Do not declare Canary safe from aggregate metrics alone; split stable vs. canary.
- Do not assume Shadow has no production impact without measuring dependency load and side effects.
- Do not claim Dark launch verified performance if the code path received no representative traffic.
- Do not compare response diffs if inputs, configs, or dependencies differed without noting it.
- Do not increase traffic when telemetry is missing, stale, or sample sizes are too small.

## 9. Kubernetes Lab

**Scenario:** The `orders` service has Stable `v1` and candidate `v2`. Learners need to deploy new code, verify hidden behavior, mirror requests, and then open Canary in a lab namespace.

### Part A – Dark Launch

1. Deploy image `v2` with the `new-checkout` feature flag off.
2. Verify Pods are Ready with the expected image digest, ConfigMap/Secret, and ServiceAccount.
3. Call existing endpoints and verify user responses still follow Stable behavior.
4. Enable the flag for an internal tenant in the lab environment.
5. Verify the new flow, metrics, and kill switch.

**Evidence to record:** flag state, enabled cohort, Pod health, config revision, and observed responses.

### Part B – Shadow Traffic

1. Create Service `orders-shadow` and candidate `v2` backend.
2. Configure the gateway/mesh to mirror a percentage of requests to shadow.
3. Keep primary responses coming from Stable.
4. Disable writes, payments, emails, queue consumers, and schedulers on shadow or point them to sandbox/read-only dependencies.
5. Compare statuses, semantic response fields, latency, and errors.
6. Drop mirror to 0 if load or side effects exceed thresholds.

**Evidence to record:** actual mirror percentage, response diffs, dependency load, PII controls, and proof side effects were blocked.

### Part C – Canary

1. Create a canary Deployment labeled `track=canary`.
2. Configure initial weighted routing at a small percentage.
3. Confirm Canary responses are returned for cohort requests.
4. Monitor error rate, p95/p99, resources, and business KPIs.
5. Step up weight through defined gates or shift back to Stable if errors breach thresholds.
6. Verify data written by Canary and rollback readiness.

**Evidence to record:** traffic weight, request count, response source, health gates, business outcomes, and promotion/rollback decision.

### Part D – Scenario Classification

For each scenario, identify the right mechanism and impact scope:

1. Code is deployed, but the feature is not yet enabled for users.
2. Candidate receives request copies; its responses are not returned.
3. 5% of real users receive responses from the new version.
4. HPA scales up Pod count while image and behavior remain unchanged.
5. Two UI variants are stably grouped to measure conversion.

**Completion criteria:** Learners accurately explain the differences among dark launch, Canary, and shadow traffic; identify which response takes effect; control side effects/data; and select metrics proving each mechanism's goal.

## 10. Pre-Enablement and Pre-Mirroring Checklist

### Dark Launch

- [ ] Artifact deployed with default flag in a safe state.
- [ ] Allowlist/internal cohort authenticated server-side.
- [ ] Config, secrets, dependencies, and runtime permissions verified.
- [ ] Owner, audit, kill switch, and flag removal plan exist.
- [ ] Background tasks and side effects identified.

### Canary

- [ ] Routing sends real requests to the intended candidate.
- [ ] Canary responses go to the right cohort and carry version labels.
- [ ] Schema/data compatible with Stable during rollback window.
- [ ] Error, latency, resource, and business guardrails defined.
- [ ] Stable retains capacity and rollback routing is tested.

### Shadow Traffic

- [ ] Primary responses still come from Stable; shadow responses discarded.
- [ ] Shadow does not write to production databases or trigger unintended production side effects.
- [ ] Payments, emails, webhooks, queues, schedulers, and workers isolated.
- [ ] PII, tokens, cookies, and request bodies protected.
- [ ] Mirror percentage, concurrency, timeouts, and retries bounded.
- [ ] Dashboards measure response diffs, latency, and dependency load.

**Key takeaway:** Dark launch controls behavior activation after code is deployed; Canary lets a fraction of real users receive responses from the new version; Shadow traffic lets the candidate process request copies while keeping primary responses from Stable. Pick the mechanism matching the behavior you need to verify, bound side effects and data impact, and only then expand scope.
