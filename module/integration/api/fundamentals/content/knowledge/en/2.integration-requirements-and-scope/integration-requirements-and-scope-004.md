# Gathering Latency, Traffic, Availability, and Data Freshness Requirements

## 1. Why Gather These Requirements Before Designing an API?

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**. A contract does not just describe paths, HTTP methods, request bodies, and response bodies—it must also clarify the operational conditions both provider and consumer rely upon.

Consider an e-commerce platform integrating with a **Warehouse Management System (WMS)**:

- The website needs to display stock quantities when customers view products.
- The order service needs to reserve stock to prevent overselling.
- The WMS updates stock after every inbound receipt, outbound shipment, or cycle count.
- Shipping partners need to receive order status changes.

Stakeholders may state requirements like: "the API must be fast," "handle lots of orders," "always be up," or "inventory data must be real-time." These statements are **starting points for inquiry**, not clear enough criteria for design or acceptance testing.

A contract-ready requirement must answer: **what metric is measured, where, on which flow, under what load, over what time window, by what method, and what happens if it is not met?**

This lesson focuses on four requirement groups:

| Requirement Group | Core Question | Example Measurable Statement |
| --- | --- | --- |
| **Latency** | How long from start until a result arrives? | 95% of stock GET calls complete within 300 ms at nominal load |
| **Traffic/throughput** | How many requests/events traverse the system, especially at peak? | Average 80 req/s; expected peak 400 req/s for 5 minutes |
| **Availability** | When can the service perform its committed function? | Rate of valid responses to eligible requests reaches at least 99.9% per month |
| **Data freshness** | How far behind the source is the data seen by the consumer? | 99% of stock changes are reflected in the read API within 20 seconds |

**Critical distinction:** Request-response latency does not equal the freshness of the data inside the response. An API can respond in **50 ms** while returning stock counts that are **10 minutes stale**.

## 2. Start with Business Flows and Integration Boundaries

Do not gather performance metrics for "the whole system" and apply them uniformly. First, know **who calls whom, for what purpose, where data originates, and where results are used**.

Example inventory read flow:

~~~mermaid
flowchart LR
    W["WMS: inventory source"] -->|"Emits changes"| E["Event sync / CDC"]
    E --> P["Inventory service"]
    P -->|"GET /inventory/{sku}"| A["API Gateway"]
    A --> B["E-commerce website"]
~~~

In this flow, at least **two durations must be measured separately**:

1. **HTTP latency**: from when the website sends GET to the API Gateway until the full response is received.
2. **Data freshness**: from when WMS commits an inventory change until the website can read the new value via the API.

The **stock reservation** flow has different needs:

~~~mermaid
flowchart LR
    O["Order service"] -->|"POST /reservations"| R["Reservation API"]
    R --> L["Concurrency-controlled stock source"]
    L --> R
    R -->|"Reservation result"| O
~~~

Here, reservation correctness and preventing **overselling** may outweigh ultra-fast response times. Stock displayed on product pages can be approximate; the final reservation decision must rely on controlled checking and updating.

### Facts to Lock Down Before Asking About Metrics

| What to Identify | Guiding Question | Why It Affects Requirements |
| --- | --- | --- |
| **Business purpose** | Does the API serve display, quoting, payment, or background sync? | Each flow tolerates different latency and staleness |
| **Consumer** | Who calls the API: browser, internal service, partner, batch job? | Network location, access rights, and call cadence differ |
| **Primary data source** | Which system holds authority to decide accurate values? | Determines freshness start point and conflict handling |
| **Exchange style** | Synchronous request–response, webhook, polling, or queue? | Governs latency, load capacity, and result tracking |
| **Measurement boundary** | API server only, or full path across network and downstream systems? | Prevents two teams from measuring the same API and getting different numbers |
| **Criticality** | What are the consequences of slowness, missing data, or downtime? | Guides budget prioritization and commitment levels |

## 3. Gathering Latency Requirements

**Latency** is how long an operation takes to respond or complete. When saying "the API responds under 300 ms," specify **start point**, **end point**, and **unit**.

### 3.1. Distinguishing Latency Types

| Type | Start → End | When to Use |
| --- | --- | --- |
| **Client-perceived latency** | Client starts sending request → receives full response | Actual consumer experience; includes network |
| **Gateway/server latency** | Gateway/server receives request → finishes sending response | API platform SLO when consistently measurable at gateway |
| **Upstream latency** | API service calls dependency → receives dependency result | Pinpointing bottlenecks inside the dependency chain |
| **Queue waiting time** | Task enqueued → processing begins | Asynchronous flows |
| **Job completion time** | Task accepted → reaches final status | Background business processing, not initial HTTP response time |

For synchronous requests, think of it as:

~~~text
Total client wait time
≈ request transmission + gateway/API processing + upstream calls
  + response transmission + wait time in any involved queues
~~~

This is an analytical breakdown, not a simple additive formula in every architecture: parallel operations can overlap in time.

### 3.2. Ask About Percentiles, Not Just Averages

Latency is unevenly distributed: most requests may be fast while a small fraction is very slow. Therefore ask about:

- **p50 (median)**: roughly 50% of requests have latency at or below this value.
- **p95**: roughly 95% of requests have latency at or below this value.
- **p99**: roughly 99% of requests have latency at or below this value.

For example, "**p95 ≤ 300 ms**" means within a defined sample set, at least ~95% of measurements take at most 300 ms; the remaining ~5% may be slower. A requirement stating only "average time < 300 ms" can hide a long tail that degrades user experience.

**Interview questions to ask:**

1. How long can the user or calling system wait before the operation becomes useless?
2. Does the threshold apply to **p95, p99, or all requests**? Is the unit milliseconds or seconds?
3. Is it measured at client, gateway, or service? Does it include cross-region network latency?
4. Under what load, payload size, and error filters are measurements calculated?
5. Are separate thresholds needed for reads, writes, complex queries, and background jobs?
6. What are the current timeouts at client, gateway, and upstream? Do they align with target thresholds?

**Example of turning a vague requirement into a clear criterion:**

> Wish: "Stock lookup must be fast."

> Proposed requirement: "For **GET /v1/inventory/{sku}**, at 120 req/s and max 5 KiB response payload, **p95 latency at API Gateway ≤ 300 ms** and **p99 ≤ 700 ms** during a 30-minute steady-state test, with environment, dataset, and client location documented."

These are **illustrative values** to be confirmed with real metrics, not default thresholds for every API. In real systems, agree on sampling method, eligible requests, minimum sample counts, and percentile computation.

### 3.3. Allocating a Time Budget

A useful exercise is asking stakeholders to list flow components: network, gateway, auth, business service, database, downstream services, and serialization. If the end-to-end target is 800 ms yet one downstream service routinely takes 1.2 seconds, the current requirement is infeasible without changing architecture or workflow.

**Do not substitute timeouts for SLOs**: a 3-second timeout is simply when the client stops waiting—it does not prove the API meets a 300 ms p95 target. If a task genuinely takes minutes, switch to **202 Accepted + task status**, with a separate **job completion time SLO**.

## 4. Gathering Traffic Requirements

**Traffic** describes call demand and data volume; **throughput** describes processing rate achieved over a period. Never ask solely "how many users," because one user can generate one or many requests, while sync jobs can emit thousands of requests without direct user interaction.

### 4.1. Numbers to Collect

| Metric | Example Units | Questions to Clarify |
| --- | --- | --- |
| **Request rate** | RPS, requests/minute | What are average and maximum rates per endpoint? |
| **Event rate** | Events/second, messages/minute | How many changes do WMS, partners, or webhooks emit? |
| **Peak and burst** | 400 RPS for 5 min; 1,000 RPS for 10 s | How long do peaks last? Do they happen during flash sales or scheduled syncs? |
| **Concurrency** | In-flight requests being processed | How many connections/tasks run simultaneously? |
| **Payload** | KiB/request, MiB/file | Average, p95, and max sizes; any files or large lists? |
| **Read/write mix** | 90% GET, 10% POST/PATCH | What is the read/write split? Are specific resources hot? |
| **Consumer count** | 30 partners, 5 internal systems | Does each consumer have its own quota or schedule? |
| **Growth** | 2x seasonal spike; 25% YoY | How much capacity is needed until the next design horizon? |

**Example:** A sync batch emitting **60,000 events in 10 minutes** averages **100 events/second over 10 minutes**. However, if WMS pushes them all within 30 seconds, the instantaneous peak is far higher. Designing purely around averages leads to overload, rising latency, and peak-hour errors.

### 4.2. Load Peaks, Concurrency, and Amplification Effects

Questions to verify:

- Do requests arrive evenly over time, or cluster at top-of-hour, end-of-day, or promotions?
- How many HTTP requests, downstream calls, and partner notifications does one user action trigger?
- Are there **polling** or **retry** mechanisms that inflate traffic when the system slows down?
- Do multiple partners share a 00:00 sync schedule?
- What are pagination limits, batch sizes, and maximum payload sizes?
- Should quotas be enforced per **API key, tenant, partner, or endpoint**?

If 100 consumers poll job progress every second, polling alone generates ~100 RPS even without new job creations. If requests fail and each client retries several times simultaneously, server load can surge precisely while the system is degraded.

### 4.3. Turning Traffic into API Policies

Decisions that commonly follow traffic collection:

- **Pagination and filtering** to avoid returning oversized datasets in one request.
- **Batch APIs** when per-request overhead is high and business rules permit group processing.
- **Caching** for read-heavy, slowly changing data, respecting freshness constraints.
- **Queues/buffers** to absorb event bursts when downstream cannot process immediately.
- **Rate limiting/quotas** for fair multi-tenant allocation; **429 Too Many Requests** responses, potentially with **Retry-After**.
- **Load shedding and backpressure** when exceeding capacity; clarify responses and client impact.

**Never promise 1,000 RPS without stating conditions**: endpoint mix, read/write ratio, payload size, peak duration, consumer count, and response quality under load.

## 5. Gathering Availability Requirements

**Availability** indicates how reliably a service **delivers its committed functionality** during an observation window. "Server is up" or "TCP port is open" does not guarantee clients can execute business requests.

### 5.1. Clarifying What Is Measured, From Where, and Over What Window

One way to define an **availability SLI** is the ratio of eligible requests receiving **contract-compliant outcomes** within the specified time limit:

~~~text
Availability SLI (%)
 = 100 × eligible requests served properly
       / total eligible requests
~~~

"**Eligible requests**" and "**served properly**" must be defined precisely. For instance, a **404** when querying a genuinely nonexistent resource may be a **contract-compliant** response, whereas a **500** from backend failure is a miss. **401** errors from expired tokens might be excluded from the denominator because those requests failed auth preconditions. Measuring only **2xx** responses while ignoring endpoint semantics can skew the metric.

Questions to ask:

1. Measure availability for the **entire service**, **individual endpoints**, or **critical business flows**?
2. Measure via live requests, **synthetic probes**, or both? Where are probes located?
3. Is the evaluation window **7 days, 30 days, calendar month**, or business hours?
4. Does planned maintenance count as downtime? Which clauses govern it?
5. When dependencies go down, can the API operate in a **degraded** mode?
6. Whose commitment covers dependencies like cross-region networking, DNS, gateway, auth, and WMS?

### 5.2. SLI, SLO, and SLA Are Three Different Concepts

| Concept | Role | Example |
| --- | --- | --- |
| **SLI (Service Level Indicator)** | Observed, measured metric | 99.93% of eligible requests served properly over 30 days |
| **SLO (Service Level Objective)** | Internal or mutually agreed target | Availability SLI must be ≥ 99.9% over a 30-day window |
| **SLA (Service Level Agreement)** | Binding agreement with consequences if breached, when applicable | Terms defining scope, measurement, support tiers/credits |

Not every internal API needs a legal SLA, yet teams still benefit from **measurable SLOs** and clear incident runbooks.

To visualize scale: over a continuous **30-day** window, a **99.9% time-based** target corresponds to roughly **43.2 minutes** maximum unavailability, if measured by time without exclusions. **99.95%** corresponds to roughly **21.6 minutes**. If the SLI is **request-based**, it cannot convert directly into exact downtime minutes because traffic varies over time.

### 5.3. Defining Behavior During Failures

"99.9% available" does not specify what the system does during the remaining 0.1%. Discuss further:

- **Timeouts and retries:** may clients retry? Are backoff, jitter, and retry caps defined?
- **Circuit breakers:** avoid hammering failing dependencies?
- **Fallbacks:** which informational views can serve stale cache? Which actions must fail closed?
- **Recovery:** who is on call, how fast are incidents detected, and which channel notifies consumers?
- **Single points of failure:** do gateways, databases, signing keys, or networks introduce SPOFs?
- **Data recovery:** gather **RTO** (Recovery Time Objective) and **RPO** (Recovery Point Objective) separately if required; these **differ from availability**.

For example, reading product descriptions may serve stale cache during backend trouble if clearly flagged. Conversely, a **stock reservation** API must not return false success from stale inventory without correctness guarantees.

## 6. Gathering Data Freshness Requirements

**Data freshness** describes the lag between when data changes at the **authoritative source** and when the updated data can be read or received by consumers under the contract.

### 6.1. Selecting Clear Measurement Milestones

For an inventory update:

~~~text
t0: WMS commits quantity change (source commit)
t1: event is emitted or change is captured by CDC
t2: integration service receives and processes change
t3: read API begins returning new value
t4: consumer calls API again and receives new value
~~~

There are at least three distinct measures:

- **Propagation delay:** **t0 to t3**; delay for changes to reach the read system.
- **Observed data age:** at read time, how old the returned version is compared to when the source committed that version; trackable via update timestamps and watermarks.
- **Consumer observation delay:** **t0 to t4**; also depends on when the client polls, cache policies, and polling intervals.

If a contract states "fresh inventory within 20 seconds," ask **20 seconds from which milestone to which milestone**. Both parties can only sign off if they share one definition.

**Example testable definition:**

> "For inventory updates **successfully committed** by WMS, under normal system and sync-pipeline operation, **p99 propagation delay from WMS commit to readability of the new value via GET /v1/inventory/{sku} is ≤ 20 seconds**; measured over valid events in a 24-hour window."

This target is an **example for negotiation**. Align on sync mechanisms, clock skew across hosts, and measurement when the same SKU changes rapidly. Clocks across machines can drift; use time sync or correlation IDs with a unified time source to avoid measurement errors.

### 6.2. Distinguishing Freshness, Consistency, and Correctness

| Concept | Question | Example |
| --- | --- | --- |
| **Freshness** | How recent is the reflected change? | Inventory GET returns a version updated 8 seconds ago |
| **Consistency** | What ordering/visibility guarantees govern replicas and operations? | After a write, is a subsequent read guaranteed to see the write? |
| **Correctness** | Does the value or decision obey business rules? | Never reserving beyond actually available stock |
| **Completeness** | Have all required records/events arrived? | Synced all 20,000 SKUs from an inbound batch |

"Fresh" data is not automatically **correct** if the source wrote bad data; a record **correct at an older timestamp** may still fail current business needs. Do not lump all four concerns under a single "real-time" label.

### 6.3. Questions on Freshness

1. Which system is the **source of truth** for each field?
2. How fresh is "fresh": **milliseconds, seconds, minutes, or days**? Is the guarantee p95, p99, or 100% of events?
3. At the consumer, is data **queried via API**, pushed via **webhook/event**, or pulled in **batches**?
4. If data exceeds the staleness threshold, should the client **reject**, **show a warning**, **wait for refresh**, or proceed?
5. When events arrive **late, duplicated, or out of order**, how does the receiver determine the latest version?
6. Are reconciliation jobs, event replays, watermarks, or periodic audits needed?
7. Are there **TTLs/caches** at gateway, CDN, client, and service? How long does each layer retain data?

**TTL affects freshness, yet it is not an end-to-end guarantee.** A 60-second gateway TTL excludes WMS event emission lag, queue time, client-side caches, and dropped events. To commit to end-to-end freshness, account for the entire path.

### 6.4. Grouping by Staleness Tolerance

| Data | Consequence if Stale | Likely Modeling Choice |
| --- | --- | --- |
| Product description | Displays outdated copy, usually low impact | TTL caching with periodic refresh |
| Promotional price | Wrong quote or customer disputes | Fast refresh; re-verify price at order placement |
| Displayed stock | Customer sees in-stock when sold out | Near-real-time sync; expose freshness and confirm at checkout |
| Reservation / payment | Overselling, wrong financial records | Transact against authoritative data; concurrency control and idempotency |
| Periodic financial reports | Minutes of lag acceptable depending on cutoff | Batching, watermarks, and publishing data cutoff timestamps |

These options are **examples to probe criticality**, not rigid templates. Every business owner must confirm thresholds and accepted risk.

## 7. Gathering via Interviews, Metrics, and Peak Scenarios

A requirements-gathering workshop can proceed in sequence:

1. **Pick a priority integration flow.** Start with the business action and consumer; trace requests/events across components.
2. **Determine outcomes and impacts.** What happens if results arrive late, the system is down for X minutes, or data is 5 minutes old?
3. **Capture existing baselines.** Collect logs, traces, requests/minute, percentiles, errors, batch histories, and sync durations if systems exist.
4. **Probe peak load and failure scenarios.** Major campaigns, month-end close, partner network drops, WMS maintenance, simultaneous consumer retries.
5. **Propose thresholds and measurement scopes.** Record units, percentiles, load, windows, measurement points, exclusions, and operating conditions.
6. **Check feasibility and priorities.** Weigh against architecture, cost, and capacity; resolve conflicts via trade-offs with business owners.
7. **Confirm in writing.** Each requirement gets an owner, acceptance method, review cadence, and link to API contract operations.

### Suggested Interview Questions

| Interviewee | Key Questions | Evidence to Request |
| --- | --- | --- |
| **Product/business owner** | How slow or stale before business breaks? | Priorities, financial impact, customer commitments |
| **Consumer/integration partner** | What are your timeouts, call rates, batch schedules, retries, and caches? | Client metrics, job schedules, network constraints |
| **API/backend engineer** | What are the execution paths, background jobs, bottlenecks, and dependencies? | Traces, p95/p99, dependency map |
| **SRE/operations** | What are uptime targets, maintenance windows, and detection/recovery targets? | Current SLIs/SLOs, incident logs, dashboards |
| **Data owner** | What are sources, versions, update schedules, and tolerable lag? | CDC/event timestamps, watermarks, reconciliation logs |
| **Security/architecture** | Are there partner access restrictions or data residency mandates? | Auth policies, authorization rules, data flows |

When answers conflict, document the **unresolved discrepancy** instead of picking a number unilaterally. For example, if retail wants sub-second inventory updates while WMS exports every 10 minutes, discuss changing the source mechanism, adjusting goals, or adapting the order workflow.

## 8. Turning Verbal Statements into Acceptance-Ready Requirements

A solid requirement includes **subject + condition + threshold + measurement method + scope + owner**.

| Initial Statement | Rewritten Requirement (Example) | Items to Verify |
| --- | --- | --- |
| "Lookup API is fast" | Stock GET has **p95 ≤ 300 ms** at **120 RPS** in a **30-minute** test, measured at gateway | Measurement point, payload, test dataset, real-time SLI |
| "Survives flash sales" | Read API sustains **400 RPS peak for 5 minutes** with **valid response rate ≥ 99.5%** and p95 within agreed threshold | Endpoint mix, shorter bursts, retry counts |
| "Always running" | Stock GET availability SLO **≥ 99.9% eligible requests succeed** per **30-day** window per agreed SLI definition | Measurement point, exclusions, third-party dependencies |
| "Near-real-time stock" | **99% of valid WMS updates** are readable via API within **≤ 20 seconds of source commit** | Clock sync, caching, dropped/duplicate events |

These figures are **hypothetical thresholds** to illustrate requirement formatting. Do not adopt them as default SLAs without stakeholder sign-off and empirical measurements.

### Non-Functional Requirement Sheet Template for One Flow

~~~yaml
requirementId: NFR-INV-READ-01
businessFlow: "Website displays stock for a SKU"
consumer: "E-commerce website"
producer: "Inventory API"
operation: "GET /v1/inventory/{sku}"
owner: "Integration Platform Team"

latency:
  indicator: "p95 gateway request latency"
  target: "<= 300 ms"
  condition: "120 RPS; payload <= 5 KiB; 30-minute test"

traffic:
  average: "80 RPS"
  expectedPeak: "400 RPS for 5 minutes"
  source: "Access logs + flash sale forecast"

availability:
  indicator: "Ratio of eligible requests receiving contract-compliant outcomes"
  target: ">= 99.9% over a 30-day window"
  exclusions: "Must agree on how client-side errors are counted"

freshness:
  indicator: "p99 duration from WMS commit until read API returns new version"
  target: "<= 20 seconds"
  sourceOfTruth: "WMS"

verification:
  method: "Load testing, synthetic checks, correlation IDs, and event-lag measurement"
  environment: "Must align on configuration, deployment region, and test data"

status: "Proposed, awaiting confirmation"
~~~

This template is an **illustrative requirements artifact**, not OpenAPI or automated config. In a real project, unconfirmed targets must be marked **TBD** with assigned owners; never assume they are accepted.

### Linking to the API Contract

Once finalized, map requirements into the appropriate artifacts:

- **OpenAPI / operation specs:** methods, endpoints, schemas, success/error codes, payload limits, pagination, headers, and documented timeout/retry behavior.
- **Operations / SLO docs:** latency/availability metrics, evaluation windows, exclusions, and incident response tiers.
- **Data integration contracts:** source-of-truth definitions, versioning, freshness, event ordering, re-sync mechanisms, and how clients detect stale data.
- **Test plans:** peak load, payload distributions, percentile tracking, disconnect tests, and final data verification.

OpenAPI captures many parts of an HTTP interface, yet operational targets typically require **supplementary documentation or conventions** to measure and govern.

## 9. Interconnected Requirements: Making Trade-Off Decisions

These four requirement groups influence one another; pushing one target to extremes alters architecture, cost, and risks in the others.

### 9.1. Higher Traffic Can Drive Up Latency and Errors

When traffic exceeds processing capacity, requests queue, latency climbs, timeouts trigger, and errors appear. Uncontrolled retries amplify load further. Therefore, **latency thresholds must bind to load and payload**, while availability targets must be evaluated against agreed peak loads.

### 9.2. Caching Speeds Up APIs at the Expense of Freshness

A long cache TTL cuts backend calls, improving latency and resilience when sources slow down. Yet that cache may breach freshness targets. Consider options:

- Short TTLs for time-sensitive data.
- Active cache invalidation upon receiving source updates.
- Returning **last-updated timestamps** or **versions** so clients know data recency.
- Accepting clearly labeled stale data for informational views; validating with the authoritative source during critical transactions.

### 9.3. Availability and Correctness Are Not Always Simultaneously Achievable

If the inventory source goes down, a read API can continue serving cached data with a staleness label if the contract allows it. However, **stock reservation** may need to reject requests temporarily to avoid false confirmations. Availability goals should never force an API to **return fake successes** when correctness cannot be guaranteed.

### 9.4. Asynchronous Processing Changes Which Durations You Commit To

A large request can be accepted quickly with **202 Accepted**; that **does not** prove the job is done. Define:

1. **Request acceptance SLO** (POST latency).
2. **Task completion SLO** (from accepted to succeeded/failed).
3. **Result freshness SLO** if the job generates consumer-readable data.
4. Status-tracking policies, safe retries, and duplicate-job prevention.

## 10. Designing Verification and Observability from the Start

Without a measurement plan, requirements remain unprovable promises.

| Requirement | Suggested Measurement | Pitfalls to Avoid |
| --- | --- | --- |
| **Latency** | HTTP gateway metrics, distributed tracing, percentile load tests | Measuring only function execution time or using averages |
| **Traffic** | RPS per endpoint/consumer, payloads, bursts, connections, queue depth | Relying on total user counts or daily averages |
| **Availability** | Synthetic probes from representative regions, valid-request metrics, dependency checks | Pinging servers only or treating all 4xx as server failures |
| **Freshness** | Correlation IDs, source commit times, readable timestamps, event lag/watermarks | Equating API latency with freshness or trusting unsynchronized clocks |

### Steps to Sign Off an Integration Flow

1. **Build representative datasets and traffic profiles.** Include hot SKUs, large payloads, peak windows, and realistic read/write mixes.
2. **Measure latency under predefined conditions.** Capture p50/p95/p99, timeouts, errors, and throughput within the same measurement boundary.
3. **Test bursts and retries.** Inject short spikes, simulate client retries on failure, and verify rate limiting/backpressure.
4. **Simulate dependency failures.** Cut or slow down WMS, queues, and gateways; observe degraded behavior, errors, and recovery.
5. **Inject tagged data changes.** Record source commits and when new values become readable; measure freshness percentiles, ordering, and drop rates.
6. **Verify against signed-off criteria.** Record PASS/FAIL with raw metrics, config, versions, test dates, and remediation owners.

**Never rely solely on load tests in an environment vastly different from production** as proof of production readiness. Document config, data, network topology, and gaps between test and production environments.

## 11. Case Study: E-Commerce and Warehouse Integration

The project team receives these statements:

> "Inventory data must be near real-time. API must be fast during flash sales. Zero downtime. When a partner sends one million records, respond immediately."

### Tasks for Learners

1. List at least **two clarifying questions per group**: latency, traffic, availability, freshness.
2. Separate **GET inventory**, **POST reserve stock**, and **POST bulk import** into distinct operations. Indicate which flows can use stale caches and which cannot.
3. Write a measurable requirement for GET inventory, including latency percentiles, load, evaluation window, freshness definition, and source of truth.
4. Explain why **returning 202 in 100 ms** does not mean one million records have finished importing.
5. Propose a way to measure inventory propagation lag if WMS and the integration system may have clock skew.

### Suggested Approach

- For **latency**, clarify measurement points, percentiles, payloads, timeouts, and background job completion times.
- For **traffic**, clarify batch schedules, average RPS, peak bursts, record sizes, and retry impact.
- For **availability**, identify critical operations, eligible-request SLIs, SLO windows, exclusions, and failure behavior.
- For **freshness**, pinpoint source commits, consumer read visibility, staleness limits, versioning, and caching.
- **GET inventory** can use bounded caching; **POST reserve stock** requires checking and controlling actual quantities; **POST bulk import** fits asynchronous execution when processing cannot finish within an HTTP request.
- When clocks are unsynchronized, use change IDs/versions, source timestamps adjusted for calibrated skew, or controlled measurements using a reference clock and correlated traces; never subtract arbitrary timestamps from different hosts and treat the difference as exact latency.

## 12. Requirements Sign-Off Checklist Before API Design

- [ ] Clearly identified **consumer**, **producer**, **business flow**, **operation**, and **source of truth**.
- [ ] Latency includes measurement points, percentiles, load conditions, payload sizes, and observation windows.
- [ ] Traffic includes averages, peaks, burst durations, request mix, batch sizes, and projected growth.
- [ ] Availability defines SLI, SLO, scope, measurement point, eligible-request rules, and evaluation window.
- [ ] Freshness defines source milestone, consumer milestone, lag bounds, caching, and duplicate/lost/late event handling.
- [ ] Behavior is specified for slowness, timeouts, quota breaches, dependency outages, and overly stale data.
- [ ] Conflicting or incomplete requirements are flagged for authorized owners to decide.
- [ ] Owners, evidence sources, acceptance methods, and post-launch monitoring plans are established.

---

**Takeaway:** When gathering integration requirements, never stop at words like "fast," "high-volume," "stable," or "real-time." Tie every target for **latency, traffic, availability, and data freshness** to a specific business flow, a concrete measurement method, and clear breach consequences. That is the foundation for designing an API contract suited to real needs—balancing security, reliability, performance, and data correctness.