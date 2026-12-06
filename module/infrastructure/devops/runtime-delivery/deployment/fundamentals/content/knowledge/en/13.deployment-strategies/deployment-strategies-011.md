# Mirroring Test Traffic (Shadow Traffic) and Controlling Side Effects

When preparing to release a new version, testing with synthetic data may not fully reflect how real users send requests. Shadow traffic lets you forward a copy of live requests to a candidate version to observe how it behaves. Responses from the shadow version are collected for analysis, yet never returned to users and never replace responses from the serving version.

This approach evaluates the new version on realistic traffic samples before transferring user-serving responsibility. However, duplicating requests can also duplicate side effects: database writes, emails, payments, published messages, cache updates, or partner API calls. Without controls, one request could create two transactions or unintentionally mutate production data.

Within **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, shadow traffic is a pre-expansion verification technique. This lesson covers distinguishing shadow traffic from replay and canary, organizing mirroring pipelines, comparing outputs, and isolating side effects so testing does not impact users or live business state.

## 1. What Is Shadow Traffic?

Shadow traffic (also called traffic mirroring or request mirroring) copies a fraction of requests passing through the live system and sends those copies to another backend. The primary backend still processes requests and returns responses to clients. The shadow backend processes copies to emit observational telemetry such as status codes, latency, errors, logs, traces, and business outputs.

Basic flow:

1. Client sends a request to the current gateway or service.
2. Gateway forwards the original request to the stable version.
3. Gateway duplicates the request and sends the copy asynchronously to the shadow version.
4. Stable response returns to the client as normal.
5. Shadow response is logged and compared only, never used as the client response.

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway / traffic mirror"]
    G --> S["Stable version"]
    S --> C
    G -. "Request copy" .-> H["Shadow version"]
    H --> O["Logs / metrics / traces / comparator"]
    O --> R["Result analysis"]
~~~

This diagram illustrates logical flow. Mirroring can happen at the gateway, reverse proxy, service mesh, message broker, or application layer. Verify that the implementation sends copies asynchronously, enforces rate limits, and guarantees shadow responses never reach clients.

### 1.1. Shadowing Is Not Shifting Traffic

In a canary rollout, a slice of real requests shifts to the new version and its responses return to users. In shadow traffic, requests are copied so the new version runs in parallel without affecting primary responses.

| Technique | Requests Sent to New Version | Response Returned to Client | Primary Goal |
|---|---|---|---|
| Shadow traffic | Copies of requests | No | Observe behavior on live traffic |
| Canary | Routed real requests | Yes | Validate new version with a user subset |
| Blue-green | Traffic switched between two environments | Yes | Environment-level version cutover |
| Recorded traffic replay | Previously recorded requests replayed later | No, unless in an isolated test env | Repeatability and comparison over time |

Shadow traffic does not prove every business flow is safe. It only provides evidence for requests, data, states, and dependencies actually observed. Rare paths, batch jobs, crons, background tasks, or long-lived states still need dedicated testing.

## 2. Distinguishing Live Mirroring from Recorded Replay

Both techniques often complement each other yet have distinct traits.

### 2.1. Live Traffic Mirroring

Live mirroring copies ongoing requests and sends them to the shadow version nearly in real time. It closely reflects current traffic distributions, headers, payload sizes, and client behavior.

Advantages:

- Uses real requests without manually scripting every scenario.
- Surfaces diverse input data and rare edge cases.
- Enables comparing stable and candidate in the same time window.
- Catches parsing, latency, API compatibility, and load issues.

Limitations:

- Hard to reproduce identical data state for both versions.
- Requests may contain sensitive data or credentials.
- Side effects can execute twice.
- Mirrored traffic can cause sudden load spikes.
- Time-, order-, or session-dependent flows can be hard to compare.

### 2.2. Recorded Traffic Replay

Replay records requests or events in a controlled format and replays them later into a test environment. Replay is helpful when running identical inputs repeatedly, comparing two versions, or testing a fix after an incident.

Advantages:

- Replays identical inputs at controlled speed and order.
- Supports regression testing and bug investigation.
- Can speed up or slow down replay to test capacity.
- Easy to select representative sets or failure-inducing requests.

Limitations:

- Recorded data can go stale and stop representing current traffic.
- Without sanitization, replay stores become high-risk data repositories.
- Replay may fail to recreate original session state, event ordering, or dependency replies.
- Accelerated replay creates load patterns differing from production.

### 2.3. Choosing the Right Technique

Live mirroring fits observing a candidate against live traffic. Recorded replay fits repeatability and input control. A workflow can combine both: replay first for known cases, then low-volume shadow traffic to observe live requests.

## 3. Architecture of a Shadow Traffic Flow

A shadow pipeline must specify where requests copy, how copies travel, where the candidate runs, how dependencies isolate, and how results are stored.

### 3.1. Components

| Component | Responsibility |
|---|---|
| Traffic source | Receives original requests from clients or upstream |
| Mirror point | Creates copies per sampling/filtering policy |
| Mirror transport | Sends copies to shadow backend, typically asynchronously |
| Shadow service | Processes requests using the candidate version |
| Side-effect guard | Blocks, mocks, or redirects side effects to sandboxes |
| Dependency sandbox/read replica | Provides test data state and isolated services |
| Result collector | Captures status, latency, errors, traces, and response metadata |
| Comparator | Compares stable and shadow outputs per rules |
| Observability | Release-tagged dashboards, alerts, logs, and metrics |

### 3.2. Decoupling the Primary Flow from the Mirror Flow

Original requests take priority. If the shadow backend is slow or down, primary requests must finish normally. Therefore:

- Mirroring should run asynchronously or non-blockingly relative to the primary response.
- Enforce buffer/queue limits and concurrency bounds.
- When mirror queues fill up, drop or sample per policy rather than stalling the primary path.
- Shadow timeouts must be independent of primary request timeouts.
- Shadow errors must never alter client status codes or responses.
- Emit metrics for mirror accepted, dropped, failed, and backlog counts.

Some implementations send mirrors synchronously at the transport layer even without awaiting responses. Verify actual behavior, as copying large bodies or waiting on upstream sockets can still add primary latency.

### 3.3. Tying to Release Metadata

Each mirrored request should carry metadata identifying:

- Release ID and candidate version.
- Stable version and shadow version.
- Service, environment, region, and route.
- Request receipt timestamp.
- Sampling rule and mirror policy revision.
- Correlation ID or a new trace ID for the shadow branch.
- Execution outcome and side-effect guard status.

Do not reuse trace/span IDs in ways that trick observability tools into merging original and shadowed executions into one trace. Keep a shared correlation ID for linking while generating distinct span or execution IDs for the shadow branch.

## 4. Controlling Side Effects

This is the most critical requirement of shadow traffic. Original and shadowed requests may carry identical payloads yet must never trigger the same business mutation twice.

Side effects are actions altering external state beyond computing a response, such as:

- `INSERT`/`UPDATE`/`DELETE` operations in databases.
- Creating orders, charging payments, issuing refunds, or making reservations.
- Sending emails, SMS, or push notifications.
- Publishing messages or events to queues/topics.
- Calling partner APIs that can trigger transactions.
- Writing shared caches or updating search indexes.
- Sending webhooks, creating tickets, or triggering workflows.
- Writing files to shared buckets or modifying resource state.

Never assume `GET` requests are side-effect-free. An API might violate HTTP conventions and mutate data on `GET`. Evaluate actual application and dependency behavior rather than relying on HTTP methods alone.

### 4.1. Layers of Side-Effect Protection

Combine multiple safeguards:

1. **Read-only access:** grant the shadow service read-only database or read-replica permissions, with no write privileges.
2. **Sandbox dependencies:** use separate test accounts, endpoints, and data for payments, email, SMS, and external APIs.
3. **Side-effect adapters:** swap email senders, event publishers, or transaction handlers with adapters that record intent without executing.
4. **Network egress policies:** block shadow workloads from reaching side-effecting production endpoints.
5. **Credential separation:** never provide production credentials to the shadow service.
6. **Feature/config guards:** enable shadow mode to disable write handlers, schedulers, and background jobs.
7. **Data isolation:** use database clones, sanitized snapshots, or separate schemas for write-testing paths.
8. **Auditing:** log every blocked, mocked, or allowed side effect.

Setting a single `SHADOW=true` environment variable is insufficient protection if code skips checking it in some path or still holds production credentials. Combine infrastructure permissions, networking, and dependency isolation for defense in depth.

### 4.2. Never Write to the Production Database

A safe pattern lets the shadow version read from a read replica or dedicated test copy. If the candidate needs to test write logic, route writes to a separate database, isolated schema, or ephemeral environment with prepared data.

Never let the shadow version write to the production database under the assumption you will "delete the rows later." Some mutations cannot be cleanly reversed, such as financial records, triggers, audit logs, sequences, CDC events, or outbound notifications.

When testing migrations or write logic, use approved snapshots/copies, synthetic data, or masked data, and verify outcomes in an isolated environment.

### 4.3. Blocking Messages, Events, and Background Jobs

A shadow service might launch consumers or schedulers identical to production. If both stable and shadow consume a queue, messages can be processed twice or yield unwanted results.

Safeguards:

- Disable production consumers in shadow mode.
- Use separate queues/topics for testing.
- Block publishing to production topics.
- Disable crons and scheduled jobs on shadow instances.
- To test consumers, mirror messages into an isolated environment.
- Use idempotency and deduplication in live business logic, but never rely on them as an excuse to let shadow write to production.

### 4.4. Indirect Side Effects

A request might call Service A, which publishes an event, causing Service B to send an email and Service C to update records. Blocking direct writes inside the shadow service alone is insufficient if downstream services receive live calls.

Map dependencies and trace side effects across the entire call chain. For dependencies that cannot be sandboxed, apply deny-by-default network egress or replace them with stubs/adapters.

## 5. Handling Data and Credentials in Mirrored Requests

Live requests can contain personal data, tokens, cookies, addresses, payment details, or sensitive business payloads. Mirroring requests expands where sensitive data is processed and stored.

### 5.1. Data Minimization

- Mirror only routes and fields needed for the test goal.
- Strip `Authorization` headers, session cookies, API keys, and tokens before forwarding copies.
- Mask or tokenize personal data per policy.
- Do not mirror request bodies containing payment details or secrets without approval and proper safeguards.
- Avoid logging raw payloads when metadata or hashes suffice.
- Restrict access to the shadow environment and result stores.
- Set retention limits and deletion workflows for replay data.

If the candidate needs authentication to run logic, use a least-privilege shadow identity with dedicated tokens. Never copy production user tokens from original requests to the shadow backend.

### 5.2. Preserving Utility After Masking

Masking should not break the properties under test. For example, if the candidate validates email addresses, replace them with synthetic emails matching format and length; if testing transaction classification, retain structure and value distributions without exposing real PII.

Verify:

- Schemas and data types remain valid.
- Relational constraints hold where required.
- Sensitive values cannot be reconstructed from masked data.
- Tests still cover edge cases and malformed inputs.
- Synthetic data cannot be mistaken for real accounts or transactions.

### 5.3. Storing Recorded Traffic

When requests are recorded for replay, storage must enforce proper access control, encryption, retention, and auditing. Raw HTTP captures can hold large bodies, cookies, or tokens; prefer filtered and sanitized schemas before persistence.

Never store secrets inside test fixtures or replay files. If a stable identifier is needed to correlate multiple requests, use surrogate IDs or controlled tokenization instead of real identifiers.

## 6. Comparing Stable and Shadow Responses

Responses from both versions can differ even when both work properly. Timestamps, random IDs, field ordering, cache state, or data mutated between two reads can create non-functional differences.

### 6.1. Fields to Compare

- HTTP status or outcome class.
- Response schema and data types.
- Key business fields.
- Calculation logic, totals, or statuses.
- Error classes and validation outputs.
- Latency and resource usage.
- Called dependencies and their results.

### 6.2. Normalization Before Comparison

You can exclude or normalize:

- Runtime-generated timestamps.
- Request IDs, trace IDs, and random UUIDs.
- Hop-by-hop headers or proxy-added headers.
- Ordering of unordered collections.
- Cache metadata fields.
- Debug- or telemetry-only fields.

Never strip business fields merely to inflate match rates. Review, version, and store all normalization rules alongside comparison reports.

### 6.3. Classifying Differences

| Outcome | Interpretation | Action |
|---|---|---|
| Equivalent | Equivalent according to business rules | Continue evaluating other gates |
| Expected difference | Intentional, approved difference | Record and verify scope |
| Functional mismatch | Unexpected business logic or schema divergence | Investigate and fix candidate |
| Shadow error | Candidate failed while stable succeeded | Inspect logs/traces and dependencies |
| Timeout/overload | Candidate could not keep up with mirror load | Check capacity, concurrency, and code paths |
| Inconclusive | Insufficient data or runs cannot be compared | Add tests or controlled replay |

Do not rely on a single aggregate response-match percentage as a release gate. Classify mismatches by severity and business impact.

### 6.4. Comparing Time-Varying Data

Stable and shadow process the same request yet may query the database milliseconds apart. A row updated between reads yields differing responses even with identical code.

To reduce noise:

- Use snapshots or read replicas with measured replication lag.
- Attach read timestamps or data versions to results.
- Compare only fields with stable semantics.
- Use recorded replay against a consistent snapshot when exact comparisons are required.
- Separate data-drift mismatches from logic mismatches.

## 7. Sampling Limits and Load Control

Mirroring 100% of traffic doubles application-layer processing and increases dependency load. In most cases, start with a small percentage and raise gradually as the candidate holds steady.

### 7.1. Percentage Sampling

Sampling can target:

- Percentage of requests.
- Specific routes or endpoints.
- Permitted tenants or user groups.
- Request size or content type.
- Region or client type.
- Representative requests for critical business flows.

Avoid purely random sampling if rare yet critical paths must be checked. Combine random sampling with route allowlists or targeted test cases.

### 7.2. Rate Limits and Concurrency Limits

Set explicit limits for:

- Mirrored requests per second.
- Concurrent shadow requests in flight.
- Maximum request size.
- Total mirrored bytes per minute/hour.
- Maximum shadow processing timeout.
- Retry count when mirror transport fails.

If the candidate slows down, never let backlogs grow unbounded. Drop or throttle sampling per policy and alert operators. Mirroring must never exhaust threads, connection pools, or buffers of the primary path.

### 7.3. Start Small and Scale on Evidence

A reference rollout sequence:

1. Run unit, integration, and contract tests.
2. Replay sanitized requests in an isolated environment.
3. Mirror a small traffic percentage to a side-effect-isolated shadow backend.
4. Compare functional outputs, errors, and latency.
5. Raise mirror percentage incrementally if capacity and results pass.
6. Halt mirroring upon severe errors, rising backlogs, or dependency impact.
7. Only after sufficient evidence, consider canary where the candidate serves live traffic.

## 8. Designing and Operating a Shadow Test

### Step 1: Define the Question to Verify

For example: does the new version parse requests cleanly, are responses equivalent, does latency climb, does the candidate handle real payloads, or does a new algorithm alter business outputs?

Never mirror simply because tooling supports it. Define metrics and success criteria upfront.

### Step 2: Select Routes and Data Scope

Pick suitable endpoints, exclude routes with unsandboxable side effects, and define sampling and masking rules. Review request bodies, headers, cookies, and credentials.

### Step 3: Prepare the Shadow Environment

Deploy the candidate using its verified artifact digest. Configure a dedicated shadow identity, read-only data access or isolated snapshot, sandbox dependencies, egress policies, and resource limits. Disable unnecessary consumers, crons, and background jobs.

### Step 4: Verify Side-Effect Guards

Test requests that could write data, send notifications, or call external APIs. Verify mutations are blocked or routed to sandboxes. Check downstream calls, not just direct code paths.

### Step 5: Enable Mirroring at a Low Percentage

Tag release ID, mirror policy revision, and candidate version. Confirm primary responses show no meaningful slowdown and do not depend on shadow outcomes.

### Step 6: Collect and Compare

Monitor mirror success/drop counts, shadow errors, latency, resource consumption, response mismatches, and blocked side effects. Capture representative samples and link traces.

### Step 7: Evaluate and Decide

Classify mismatches, verify data, and weigh risk. Either increase sampling, hold to investigate, stop mirroring, or revise the candidate.

### Step 8: Disable and Clean Up

Disable mirror rules, stop shadow workloads, revoke temporary credentials, purge temp data per retention policy, and confirm no shadow routes or jobs linger. Keep reports needed for release evidence.

~~~mermaid
flowchart TD
    A["Define goals and routes"] --> B["Filter/mask requests"]
    B --> C["Prepare shadow environment"]
    C --> D["Isolate database and dependencies"]
    D --> E["Test side-effect guards"]
    E --> F{"Guards work properly?"}
    F -->|No| G["Do not enable mirror; fix isolation"]
    F -->|Yes| H["Enable low-percentage sampling"]
    H --> I["Collect responses and telemetry"]
    I --> J["Compare stable vs. shadow"]
    J --> K{"Results and capacity pass?"}
    K -->|Yes| L["Increase sampling or finish evaluation"]
    K -->|Unclear| M["Hold ratio / investigate"]
    K -->|Critical fault| N["Stop mirror and fix candidate"]
    L --> O["Save evidence and clean up"]
    M --> J
    N --> O
~~~

## 9. Example: Shadow Traffic for a Shipping Fee API

Suppose **shipping-api** runs version **2.3.0**. Engineering updated the pricing algorithm in **2.4.0** and wants to compare outputs on real requests before canarying.

Test flow:

1. Gateway continues routing original requests to **2.3.0**.
2. 5% of pricing-route requests mirror to **2.4.0**.
3. The shadow service uses masked datasets and a read-only database snapshot.
4. Shipment creation, pickup scheduling, and notification calls are blocked via adapters.
5. Stable and shadow responses are normalized, then compared across delivery zones, billable weights, surcharges, and totals.
6. Mismatches are categorized by service tier, zone, and pricing edge case.
7. Candidate stays within latency bounds and shows zero critical mismatches after edge cases are addressed.
8. The team archives the report, disables mirroring, and advances to controlled canary.

If the shadow service held production credentials and called the live shipment-creation API directly, each mirrored request would book an extra real shipment. Thus, withholding shadow responses from clients does not prevent side effects. Access permissions and dependencies must be isolated before enabling mirroring.

## 10. Common Mistakes When Implementing Shadow Traffic

| Mistake | Consequence | Improvement |
|---|---|---|
| Letting shadow write to production DB | Duplicate or corrupted data | Read-only access, snapshots, or separate DB |
| Sharing production credentials | Candidate can execute live transactions | Dedicated shadow identity and secrets |
| Not blocking email/SMS/payments | Users or partners get duplicate actions | Sandboxes, adapters, and egress deny policies |
| Shadow consumers reading production queues | Messages processed twice | Disable consumers or use copied queues |
| Synchronous, unbounded mirroring | Raises latency or stalls primary requests | Async, bounded queues, and drop policies |
| Mirroring 100% immediately | Candidate or dependencies get overloaded | Incremental sampling and concurrency limits |
| Copying raw tokens/cookies | Expands credential exposure | Strip sensitive headers and use shadow identity |
| Comparing raw responses | False mismatches from timestamps/random IDs | Normalize with reviewed rules |
| Ignoring data changing between reads | Misreads candidate logic accuracy | Snapshots, data versioning, and replay |
| Watching only aggregate match rate | Misses faults on critical business routes | Classify mismatches by severity and route |
| Leaving shadow workloads running | Wastes resources and widens attack surface | Clean up, revoke credentials, and audit routes |

## 11. Checklist Before Enabling Shadow Traffic

### Scope and Objectives

- [ ] Verification questions and success criteria are explicit.
- [ ] Routes, request types, and sampling policy are defined.
- [ ] Candidate uses verified artifact digest and config revision.
- [ ] Shadow traffic is clearly distinguished from canary and recorded replay.

### Side-Effect Protection

- [ ] Shadow service lacks write permissions on the production database.
- [ ] Payments, emails, SMS, webhooks, and mutating APIs use sandboxes or adapters.
- [ ] Production consumers, crons, and background jobs are disabled or isolated.
- [ ] Network egress permits only essential dependencies.
- [ ] Downstream side effects are audited, not just direct mutations.
- [ ] Auditing captures blocked or mocked operations.

### Data and Security

- [ ] Authorization headers, cookies, tokens, and secrets are stripped or replaced.
- [ ] Sensitive payloads are masked/tokenized per policy.
- [ ] Replay stores and result stores enforce permissions, encryption, retention, and audits.
- [ ] Shadow identity uses least privilege and separate credentials.

### Capacity and Observability

- [ ] Mirroring is asynchronous or never delays primary requests.
- [ ] Rate limits, concurrency limits, timeouts, and bounded queues exist.
- [ ] Drop policies protect against shadow overload.
- [ ] Dashboards track mirror volume, errors, latency, mismatches, and side effects.
- [ ] Metrics tag release ID, candidate version, and route.

### Concluding the Test

- [ ] Stop conditions exist for mirroring.
- [ ] Plans exist to disable routes and shut down shadow workloads.
- [ ] Temporary credentials are revoked.
- [ ] Test data is retained/purged per retention policy.
- [ ] Comparison reports and decisions are saved in release evidence.

## 12. Measuring Shadow Test Effectiveness

Useful metrics include:

- **Mirror coverage:** fraction of in-scope requests successfully mirrored.
- **Mirror drop rate:** fraction of copies dropped due to sampling, full queues, or policy.
- **Shadow processing success rate:** fraction of shadow requests processed cleanly.
- **Response mismatch rate:** fraction of responses differing per comparison rules.
- **Critical mismatch count:** differences affecting business logic or data integrity.
- **Shadow latency:** p50/p95/p99 latency of the candidate.
- **Primary latency impact:** change in primary request latency while mirroring is active.
- **Side-effect block count:** count of mutating operations blocked or mocked.
- **Dependency saturation:** utilization of databases, queues, and external APIs during mirroring.
- **Data sanitization coverage:** fraction of requests passing required filtering/masking.

Interpret metrics alongside sample scope and quality. Low mirror coverage yields unrepresentative findings; low mismatch rate means little if critical routes were skipped. A zero side-effect block count also fails to prove safety unless guards were verified with deliberate tests.

## 13. Conclusion

Shadow traffic lets a candidate version process copies of real requests while the stable version keeps serving clients. It helps validate compatibility, latency, and business outputs on realistic data before routing live traffic. Recorded replay complements this with repeatable inputs, while canary tests candidates by actually serving a portion of live requests.

The critical requirement is isolating side effects at every layer: databases, queues, schedulers, payments, notifications, webhooks, and external dependencies. Combining read-only data access, sandboxes, adapters, egress policies, separate credentials, masking, sampling, and bounded queues keeps shadow testing from disrupting the primary path. When responses are compared against business rules and tied to release IDs, teams gain strong evidence to decide whether to advance to canary/release or revise the candidate.
