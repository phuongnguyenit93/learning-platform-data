# Assessing Impact When a Dependency Is Slow Instead of Completely Down

> **Chapter:** Dependency Incidents  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** A payment provider still returns HTTP 200 for most calls, its availability dashboard reads 99.8%, and its status page lists no outage. Yet p95 payment authorization latency climbed from ~400 ms to 7 seconds. The application gateway stops waiting after 5 seconds. During peak hours, Checkout holds open more connections, buyers repeatedly retry, and several charges are approved on the provider side without orders recording the outcome. Support reports complaints surging. The system is **not completely down**, yet the business journey is severely disrupted.

For **DEVOPS_INCIDENT_MANAGEMENT**, a **slow** dependency incident must be assessed by its actual impact on users, data, throughput, cascading load, and recoverability—never waiting for 100% request failures before declaring an incident. On-call teams must detect and classify impact severity, establish Incident Command where appropriate, inspect latency and queues, apply controlled mitigations, verify business outcomes, communicate honestly, and capture systemic causes in a blameless postmortem.

**Learning objectives:** After this lesson, learners will be able to:

1. Distinguish **slow dependencies**, partial degradation, **intermittent failures**, overload, and hard outages.
2. Translate component latency measurements into **journey impact, timely completion rates, affected users, transactions, and backlogs**.
3. Interpret **p50/p95/p99, histograms, error budgets, timeouts, and queue waits** in context without letting averages mask tail latency.
4. Analyze **queueing, saturation, connection pools, fan-out, retry amplification, and cascading failure** mechanics.
5. Evaluate synchronous, asynchronous, cached, fallback, and control-plane paths over time.
6. Build evidence tables, segment by region/cohort/operation type, and safely test competing hypotheses.
7. Select **timeouts, bounded retries, concurrency limits, bulkheads, circuit breakers, load shedding, or degraded modes** by risk.
8. Protect side-effecting operations—**payments, bookings, data writes, event replays**—when clients time out while upstream may have committed.
9. Coordinate service owners, shared-platform owners, and vendor liaisons; document decisions, expiries, stop conditions, and recovery criteria.

## 1. Slowness can also be a severe incident

A dependency is considered **slow** when it still processes some work yet its response or completion times **no longer meet consumer expectations or user-journey requirements**. “Slow” is relative to **deadlines, SLOs, load, user behavior, and business contracts**, not an arbitrary millisecond figure.

| State | Symptom examples | Potential impact |
| --- | --- | --- |
| **Hard down** | Cannot connect or most requests immediately rejected | Clear failure, easy to detect yet still requires mitigation |
| **Slow but responding** | Some requests return 200 after 6–10 seconds | Gateway/client timeouts, long waits, held resources |
| **Partial degradation** | Only one region, API method, or cohort sees high p99 | Overall dashboard stays green while key customers fail |
| **Intermittent degradation** | Latency spikes every few minutes | Retries, circuit flapping, obscured in long averaging windows |
| **Overloaded/queueing** | Normal service time yet pool/queue wait climbs | Backpressure, timeouts before requests reach provider |
| **Async slowdown** | Producer still gets ACKs while consumer lag and event age climb | Delayed email/SMS, stale state updates, replay/duplicate risks |
| **Control-plane slowdown** | Admin/CI/CD/IAM APIs slow while data plane keeps serving | Team struggles to scale, roll back, rotate keys, or manage incident |

**Key point:** A component can be “available” by TCP/HTTP reply definitions yet **no longer useful** to the business. Conversely, higher latency on a low-priority background job may not be a major incident if business targets and safety bounds remain intact.

### 1.1. Three layers of “success” to separate

1. **Transport success:** Connectivity, TLS, and request/response completed.
2. **API success:** Provider returned a contractually valid result, possibly HTTP 2xx.
3. **Business success within deadline:** User receives an **accurate result, within acceptable time, without lost/duplicated data**, including essential post-processing.

If the provider returns 200 after the gateway already emitted 504, **provider API success does not become business success**. For payments, the journey also requires persisting accurate Order/Payment state. For reads, a late answer arriving after the user abandoned the session may hold no value.

## 2. Defining “slow” by operation type and user criteria

Do not apply one threshold to every command. Product catalog fetches, login authentication, payments, long report generation, and async notifications have different latency expectations.

| Journey type | Valid outcome | Key latency metric | Risks when slow |
| --- | --- | --- | --- |
| **New login** | Properly authorized session created within wait budget | End-to-end login duration, token issuance p95/p99 | User drop-off, retries, session confusion |
| **View cart** | Fresh/accurate data returned within UX limit | User-perceived latency, read completion | Abandonment, cache/DB thundering herd |
| **Prepaid payment** | Clear money/order state without duplicates | Time to confirmed business outcome | Unknown transactions, duplicate charge risk |
| **Medical booking** | Slot validly locked with confirmation code | Time to durable booking confirmation | Users rebook, double booking if poorly guarded |
| **SMS/email send** | Delivered within business SLA | Event age, end-to-end delivery delay | Customers uninformed despite primary API success |
| **Secret refresh/rotation** | Keys and sessions updated before expiry | Refresh/issuance delay and expiry margin | Startup failures or security impact later |
| **Rollback/scale** | Operational capacity restored safely | Control-plane action time | MTTR rises even before user paths fail outright |

### 2.1. Questions before measuring

For each journey, ask:

- **Where do start/end points sit?** User click, edge ingress, or when provider starts processing?
- **What counts as true success?** HTTP 200, transaction commit, ticket issued, or SMS actually delivered?
- **Who sets the valid deadline?** UX/product SLO, contract, regulation, or internal objective?
- **How is data segmented?** Paid/COD, account, region, new/existing session, key tenants.
- **On timeout**, is the work cancelled, continued, queued, or marked UNKNOWN?

Timing figures in the examples below are **hypothetical for learning**, not industry standards or active policies.

## 3. How does a slow dependency propagate along a call path?

### 3.1. Multi-hop synchronous path

~~~mermaid
flowchart LR
    U["User"] --> E["Edge / Gateway"]
    E --> A["Checkout API"]
    A --> C["Payment Adapter"]
    C --> V["PSP / provider"]
    A --> D["Order Database"]
    E --> M["User impact: long wait/timeouts"]
    V -.-> C
    C -.-> A
    A -.-> E
~~~

In this diagram, solid arrows represent **request and dependency paths**, while dashed lines illustrate **responses**. When PSP slows, Adapter holds connections/threads; Checkout waits on Adapter; Gateway waits on Checkout. If each layer enforces independent timeouts and retries, load hitting the PSP can **rise even as buyer success drops**.

### 3.2. Total time is not just provider latency

A useful decomposition:

\[
T_{\text{journey}} =
T_{\text{edge}}+
T_{\text{queue/pool}}+
T_{\text{network/DNS/TLS}}+
T_{\text{provider}}+
T_{\text{persistence}}+
T_{\text{response}}
\]

This is a **time-accounting framework for an illustrative sequential path**. In real traces, phases **overlap**, connections are reused, fan-outs run in parallel, and intervals may not sum cleanly. Identify actual spans/critical paths rather than adding percentiles from separate metrics and calling the sum end-to-end p99.

### 3.3. Asynchronous paths

**Order API → Event Bus → Notification Worker → SMS Provider.** The order write API can finish fast while SMS delays climb to 40 minutes because the provider processes slowly. Even if the product treats SMS as post-processing, this can remain a **user-impacting degradation** with distinct scope. If the event feeds a required step before service confirmation, business outcomes lag even though the producer returned 202.

**Measure both:** enqueue time and **completion time of the work users care about**.

## 4. Latency distributions: averages easily hide the worst-off users

Suppose 90% of calls return in 100 ms, 9% in 1 second, and 1% in 12 seconds. The mean may look fine, yet the **1% tail** matters greatly on high-volume services or critical paths making multiple downstream calls.

### 4.1. Percentiles and definitions

| Metric | How to read it | What it can miss |
| --- | --- | --- |
| **p50** | ~50% of observations do not exceed this value | Users waiting long in the tail |
| **p90/p95** | ~90/95% of observations do not exceed this value | Slowest 5/10%, possibly concentrated in one cohort |
| **p99** | ~99% of observations do not exceed this value | Slowest 1%; at high volume still affects many users |
| **Max** | Largest value observed in the set | Outliers, sampling/timeout bias, unstable |
| **Mean** | Arithmetic average over observed requests | Masks multimodal distributions or heavy cohorts |
| **Apdex / threshold pass rate** | Share meeting defined thresholds | Accuracy depends on threshold choice and math |
| **Timeout/error rate** | Share timing out or failing | Slow requests still returning 200 are not counted as errors |

**Compare p99 only across identical definitions and observation sets.** A 30-minute p99 of 400 ms on one API differs from a 1-minute p99 of 400 ms on another request type. With only 20 samples, “p99” lacks statistical stability to judge overall service health.

### 4.2. Histograms and observation windows

Bucketed latency histograms reveal **how many requests fall below thresholds**; you can compute exceedance percentages and estimate percentiles given well-placed buckets. Be sure to:

- Place **buckets close to SLO and timeout thresholds**; overly coarse buckets cannot tell 1.9s from 5s.
- Count **both successes and failures/timeouts** per metric policy; do not omit cancelled slow requests.
- Check **volume** and sample count, avoiding comparing a tiny tenant's percentiles against global totals.
- Separate **short windows** for spike detection from **long windows** for trends.
- Inspect **metric freshness, sampling, label cardinality, and missing regions**.

### 4.3. Same availability, completely different experience

| Metric | Normal state (hypothetical) | When dependency slows |
| --- | --- | --- |
| Provider API 2xx rate | 99.9% | 99.7% |
| Provider p50 | 120 ms | 180 ms |
| Provider p95 | 450 ms | 5.5 seconds |
| Provider p99 | 800 ms | 10 seconds |
| Gateway deadline | 4 seconds | 4 seconds (unchanged) |
| Paid-checkout timely completion | 98.5% | 82% |
| Retry attempts / business operation | 1.1 | 2.7 |
| UNKNOWN transactions needing reconciliation | Low | Rising |

**Mechanism:** The provider still mostly returns 2xx, yet after the consumer's deadline; the client stops waiting and may retry. A dashboard showing only 2xx rates misses the real impact.

## 5. Tail latency and fan-out: one slow component slows many requests

A page may call 10 services concurrently to build a response. If **any mandatory result** misses the deadline, the entire page slows. Journey tail latency does not equal the average latency of individual services.

### 5.1. Simple probability example and its limits

Suppose **one independent call** has a 99% probability of finishing before a cutoff, and a request requires **all 10 calls** to finish before that cutoff. Under independence:

\[
P(\text{all 10 calls meet deadline}) = 0.99^{10} \approx 0.904
\]

Roughly **9.6% of requests** have at least one call missing the cutoff in this illustration. This is **not an end-to-end p99 calculation**, and independence often fails in reality because services share networks, DBs, DNS, or clusters. Under common-mode failures, calls correlate; always measure real end-to-end journeys.

### 5.2. Fan-out and common join point diagram

~~~mermaid
flowchart TB
    A["Aggregator API"] --> B["Pricing"]
    A --> C["Inventory"]
    A --> D["Promotions"]
    A --> E["User profile"]
    B --> J["Join all mandatory results"]
    C --> J
    D --> J
    E --> J
    J --> R["Return response"]
~~~

If promotions are **optional**, degraded mode might skip waiting for them, provided business rules permit omitting promotions without mispricing or violating obligations. If inventory/pricing are **mandatory constraints**, failing open risks creating unfulfillable orders.

### 5.3. Measuring fan-out impact

1. Count **mandatory vs. optional calls** per logical operation.
2. Measure the **critical path** and join wait, rather than adding per-branch p95s independently.
3. Separate **parallelism** from **concurrency saturation**: more branches increase pressure on shared pools.
4. Slice user outcomes by **request class, cohort, region**, and active branch count.
5. Evaluate **each fallback** for business correctness, not just latency.

## 6. Queueing: why a little added latency degrades systems rapidly

When requests arrive faster than they can be served, queues grow even while the service steadily processes work and health checks stay OK.

### 6.1. Thinking in arrival rate and service capacity

- **Arrival rate** \(\lambda\): work arriving per unit time.
- **Service throughput/capacity** \(\mu\): processing rate under specific conditions.
- **Concurrency**: work items currently waiting or in progress simultaneously.
- **Waiting time**: time spent in queues/pools before processing starts.
- **Service time**: actual execution time once served.

In simple queueing models, as \(\lambda\) approaches a resource's sustainable capacity, **waiting time and tail latency can surge nonlinearly**; if sustained arrival exceeds service capacity, backlogs grow unbounded until memory/queue/load caps force drops or throttling.

**Never assume fixed capacity from pod count.** Real throughput depends on I/O, locks, connection pools, quotas, downstreams, and workload size distributions.

### 6.2. Little's Law

For a stable system meeting appropriate assumptions, the fundamental relation is:

\[
L = \lambda W
\]

Where \(L\) is average work in the system, \(\lambda\) is average throughput, and \(W\) is average time a work item spends in the system.

Illustrative example: If a system processes **200 requests/second** and mean residence time rises from **0.2 to 2 seconds**, average concurrent requests inside the system grow roughly from **40 to 400** when conditions hold. A dependency slowing **10x** can multiply connection/thread occupancy proportionally even with unchanged arrival rates.

**Limitations:** This relation requires a stable system over matching measurement scopes; when queues are growing unstably, retries alter arrival rates, or requests are dropping, do not use a single snapshot to compute exact \(L\) or \(W\).

### 6.3. Reading the right timing components

| Time component | Where it arises | Why it matters |
| --- | --- | --- |
| **Admission/queue wait** | Gateway, worker queue, pool acquisition | Request has not yet reached upstream |
| **Execution/service time** | CPU, DB queries, provider processing | Actual resource work |
| **Network/connect/TLS** | DNS, route, NAT, handshake | May impact mainly new connections |
| **Retry/backoff wait** | Client/SDK | Adds end-to-end latency, can amplify load |
| **Business commit time** | DB, events, payment confirmation | Early HTTP 200 does not guarantee right state |

If the adapter logs “provider timeout 5s” while spending 4 seconds **waiting on its connection pool**, merely raising the provider timeout will not fix the cause. Telemetry must separate **local contention** from **upstream service latency**.

## 7. Saturation and common waiting resources

| Resource | Slowness symptoms | Discriminating signals |
| --- | --- | --- |
| **Client connection pool** | High pool acquisition wait, active connections at ceiling | Pool wait/limit, queue length, leaked connections |
| **Worker/thread pool** | Pending requests, task queue rising while CPU stays low | Active/busy threads, blocked state, queue age |
| **DB connection pool** | DB not necessarily overloaded while clients wait for sockets | Client pool wait vs. DB query/service time |
| **DB locks/transactions** | Queries run yet lock waits and transaction ages stretch | Lock contention, long transactions, deadlocks |
| **CPU** | Runnable queue/tail latency climbs, saturation | CPU throttling, run queue, per-core distribution |
| **Storage/IOPS** | Slow DB reads/writes, rising I/O latency | I/O queue, throughput, throttling, replication lag |
| **NAT/egress** | Slow connect/reconnect, resets, port pressure | Port usage, conntrack, source region, connection churn |
| **Provider quota** | 429s, throttling, or per-account queueing | Account limit, attempts per operation, provider headers |
| **Event broker** | Rising publish latency, consumer lag, oldest event age | Partition skew, per-topic quota, DLQ, consumer throughput |
| **Shared cache** | Rising misses, sudden backend overload | Hit ratio, cache age, stampede, stale semantics |

**Low CPU does not prove a system is healthy**: threads may be blocked waiting on I/O. **High CPU does not prove CPU is the root cause**: retries/logging triggered by slow upstreams can drive CPU up as a secondary effect.

### 7.1. When a dependency is slow without clear errors

Track **in-flight requests**, active pool connections, queue waits, memory pressure, pod restarts, and request deadlines. Metrics counting only **completed requests** hide hung requests; track pending counts and ages explicitly.

## 8. Cascading degradation patterns when dependencies respond slowly

~~~mermaid
flowchart TD
    A["Dependency p99 latency increases"] --> B["Consumer holds requests/connections longer"]
    B --> C["Pool/queue wait and concurrency rise"]
    C --> D["Gateway/client deadlines expire"]
    D --> E["Multi-layer retries trigger"]
    E --> F["QPS to dependency and shared egress climbs"]
    F --> A
    D --> G["Users retry / reload page"]
    G --> E
    B --> H["Other requests compete for same pool"]
    H --> I["Blast radius spreads to unrelated journeys"]
~~~

This loop depicts a **cascading failure**: latency is the trigger, while retries, shared pools, and unbounded admission act as **amplifiers**. Remediation must address both dependency and consumer behavior.

### 8.1. Separating three roles/impact layers

| Role in incident | Example | Post-incident lesson |
| --- | --- | --- |
| **Trigger** | PSP latency rises due to external queueing | Need provider signals, vendor escalation path |
| **Amplifier** | Adapter retries 3x, Checkout retries another 3x | Retry budgets, idempotency, circuit breakers |
| **Latent weakness** | All traffic shares one unbounded pool | Bulkheads, isolation, admission control |

Do not pin all blame on one team or vendor. Postmortems should explain **why an initial slowdown escalated into major impact**, even after the provider recovered.

## 9. Timeouts and retries create “invisible errors” behind slow responses

### 9.1. Distinct clocks

| Clock | Purpose | When dependency is slow |
| --- | --- | --- |
| **User-facing deadline** | How long customers will wait for an operation | Users abandon or retry |
| **Gateway timeout** | Cuts off requests at ingress/edge | Gateway emits 504 while upstream still runs |
| **Client overall deadline** | Bounds total operation time | Cancels waiting without necessarily stopping upstream |
| **Pool acquisition timeout** | Waiting for a socket | Expires before request even hits the wire |
| **Connect/TLS timeout** | Transport setup | Separates slow connect from slow processing |
| **Response/read timeout** | Waiting for upstream reply | Provider may have received and committed |
| **Per-attempt timeout** | Bounds one try | Multiple attempts add up to long totals |
| **Async business deadline** | Deadline to finish background work | Events expire even though producer got ACKs |

**A timeout exception does not mean the provider skipped the operation.** For side-effecting calls (payments, ticketing, bookings, refunds, deletes), final state can be **UNKNOWN** and require reconciliation.

### 9.2. Top-down deadline budgeting

Hypothetical 6-second journey budget: validation and local wait max 0.5s, DNS/connect/TLS 0.7s, provider response 3.2s, persistence 0.8s, margin 0.8s. This is a **budgeting approach**, not a universal config; requests can reuse sockets and need not burn time strictly sequentially.

Principles:

1. Child deadlines must respect the parent's **remaining time** wherever feasible.
2. Total budget spans **queue/pool wait + attempts + backoff + business commit**.
3. Overly long timeouts tie up connections, spreading incidents to unrelated traffic.
4. Overly short timeouts trigger **false timeouts**, retries, and UNKNOWN states.
5. On client cancellation, know **whether cancellation reaches the provider** and whether the provider aborts work per contract.
6. Measure timed-out durations too; never measure only successful completions.

### 9.3. Retry amplification example

If mobile client retries up to 3 times, Checkout retries up to 3 times per mobile call, and Adapter retries up to 3 times per Checkout call, one business operation **can generate up to 27 attempts** to the provider in an uncoordinated design. If each attempt blocks until timeout, waiting connections and provider QPS can explode.

**Retries are not a cure for slowness.** Classify retryable errors, apply exponential backoff with jitter, enforce total retry budgets, concurrency limits, and idempotency. For 429/rate limits, follow contract/retry headers; for UNKNOWN transactions, require **status query/reconciliation** before issuing new side effects.

## 10. Synchronous vs. asynchronous slowdowns look different

### 10.1. Synchronous request paths

Checkout waits on PSP before confirming payment. If PSP replies in 8s against a 5s user-facing deadline, requests time out even though PSP succeeded. Impacts include:

- **Timely** valid completion rate drops.
- Sessions/connections/pool slots stay pinned longer.
- Users retry, inflating provider attempts and duplicate/unknown states.
- DB/event callbacks may persist results late, diverging from what the client saw.
- Other requests sharing the pool slow down too.

**Never use PSP HTTP success as the sole proxy for Checkout success.**

### 10.2. Asynchronous event paths

A producer pushes messages to Event Bus and gets fast ACKs, while consumers process slowly. If 10,000 messages sit waiting at 10:00, consumers drain 100/sec, and producers emit 150/sec, the backlog **keeps growing** even as every message ACKs at ingress.

| Metric | Meaning | Why needed |
| --- | --- | --- |
| **Producer accepted** | Message accepted under system durability guarantees | Does not prove downstream completion |
| **Oldest unprocessed event age** | Age of oldest waiting item | Maps directly to business deadlines |
| **Queue depth** | Count of pending items | Grows whenever arrival exceeds throughput |
| **Consumer throughput** | Completed items/second | Measures backlog catch-up rate |
| **Consumer lag/offset** | Offset distance from head of stream | Does not directly reflect wall-clock time when traffic varies |
| **DLQ/retry queue** | Unprocessable or waiting-retry items | Risk of drops/duplicates/side effects |
| **Business completion** | SMS delivered, ledger updated, order confirmed | The SLO users actually care about |

### 10.3. Shrinking queues do not prove recovery

Backlogs can shrink because consumers sped up—or because **messages were dropped, shifted to retry queues, or producers paused**. Inspect offsets, durable event IDs, DLQs, data correctness, and end-to-end event age. Users may have already missed deadlines even when queues eventually drain to zero.

### 10.4. Consequences of late processing go beyond delay

- **Business expiration:** OTPs arrive after expiry; appointment reminders arrive past appointment time.
- **Out-of-order updates:** Older events arrive after newer updates, reverting state if consumers lack ordering guards.
- **Duplicate side effects:** Retries send SMS or capture payments multiple times.
- **State divergence:** Provider completed while internal DB never recorded it.
- **Recovery spikes:** When the dependency recovers, rapid queue replay re-overloads upstream or quotas.

Hence **slowness** and **data loss/corruption** are related yet must be measured separately.

## 11. Uneven impact across caches, regions, and session states

A slow dependency often hits cohorts **unevenly**:

| Condition | Affected user group | What to check |
| --- | --- | --- |
| **Cache hit** | May not see backend slowness yet | Hit ratio, data freshness, behavior on expiry |
| **Cache miss / cold start** | Waits on slow DB/API | New request paths, startup connection/DNS/TLS |
| **Existing login session** | Keeps working despite slow IdP token issuance | Token expiry and refresh behavior |
| **New login** | Directly blocked by token issuance | New-session SLI, clock, IdP p95/p99 |
| **Region A** | Uses slow endpoint/egress or replica | Account, AZ, network, replication lag |
| **Region B** | May appear healthy under low load | What happens if traffic shifts to B? |
| **Paid checkout** | Requires PSP authorization | Payment states, pending transactions |
| **Cash on delivery** | Skips PSP at that step | Different impact; do not generalize to all Checkout |
| **New vs. returning users** | Different data/feature flows | Segmentation rules and completion rates |

**System-wide aggregates can hide critical cohorts.** If 95% of traffic hits fast cached reads, overall p95 can look fine while 5% prepaid transactions fail badly. Slice **per-journey, per-operation, per-provider/method, region, tenant, and cohort**.

### 11.1. Caution with raising TTLs or serving stale data

Serving stale caches can protect UX for **reference content**, yet is unsafe to enable automatically for **prices, permissions, reserved inventory, balances, payment states, or appointment slots**. Data/business owners must approve which fields may go stale, max staleness, and failure detection.

## 12. Slow shared dependencies spread to services that never call each other

For example, a shared database cluster serves Order, Inventory, and Analytics. Analytics runs heavy queries driving up storage I/O queues; Order queries stretch; Checkout times out; buyer retries add write load. Meanwhile Notification Worker using an event store on the same storage also lags.

~~~mermaid
flowchart TD
    A["Heavy analytics query"] --> DB["Shared database / storage"]
    DB --> O["Order query lock/IO wait rises"]
    O --> C["Checkout slows and times out"]
    C --> R["Retries/order attempts rise"]
    R --> DB
    DB --> N["Notification/event processing slows"]
    N --> U["Customers miss timely confirmations"]
~~~

**Do not look only at traces in one service.** Hunt for **shared failure domains**: DB/storage, egress/NAT, cluster CPU limits, DNS, KMS, IAM, queue brokers, API quotas, and shared human approvers.

### 12.1. Candidate blast radius vs. actual impact

Graphs reveal **at-risk** consumers; telemetry confirms **currently impacted** journeys. When a shared dependency slows, consumers with caches, priority lanes, or isolated pools may continue fine while lower-priority consumers stall. The IC should track:

- **Observed impact:** Clear user SLIs/evidence.
- **Potential exposure:** Dependency path to the shared node without observed failure yet.
- **Unknown exposure:** Missing telemetry or periodic workloads not yet triggered.

Never lump all three groups into one “confirmed broken” list.

## 13. Measuring user impact by timely completion rates

“2xx rate” misses degraded experience when requests **succeed too late**. Define a **good event** by accurate business outcome, valid content, and approved deadline.

### 13.1. Per-operation SLI example

A booking journey succeeds when **the slot is validly held**, payment state is unambiguous, the booking code is queryable, and the user receives UI confirmation **within the defined UX limit**. Conceptually:

\[
\text{Timely valid completion rate}
=\frac{\text{operations accurate and completed within deadline}}
{\text{eligible operations initiated}}
\]

**Design the denominator carefully**: exclude or separate intentionally invalid inputs, fraud rejections, synthetic test traffic, or client abandonments per product/SLO convention. One **operation** may involve multiple HTTP attempts; never use attempt count as the denominator when measuring user outcomes.

### 13.2. Example impact table

| Journey | Hypothetical baseline | During incident | Conclusion you can draw |
| --- | --- | --- | --- |
| **Valid new login within 3s** | 99% | 83% | New users fail to establish timely sessions |
| **Valid prepaid order within 5s** | 98% | 77% | PSP/adapter latency hurts conversion |
| **Valid COD order within 5s** | 98% | 97% | Checkout impact varies sharply by payment method |
| **SMS delivered within 2 min** | 96% | 64% | Async dependency lag; customers await confirmation |
| **Provider HTTP 2xx** | 99.8% | 99.5% | Does not capture deadline impact |

Durations and numbers are illustrative only. **Do not infer root cause** from this table alone: use traces and owner/provider breakdowns.

### 13.3. When both percentages and absolute counts are needed

A 2% deadline breach means something very different at 100 operations/day vs. 1,000,000/day. Record:

- **Percentage** of affected/eligible operations;
- **Absolute counts** of operations and estimated unique users, avoiding double counting;
- **Duration** and improving/worsening trend;
- **Criticality** and key customers/tenants;
- **Data/financial/security consequences**;
- **Cascade risk** from shared resources or growing backlogs.

### 13.4. User abandonment and coordinated omission

When clients log latency only for **completed** requests, timed-out, hung, or abandoned requests vanish from samples. In closed-loop load tests that issue a new request only **after the previous one finishes**, slowness lowers send rates so measurements **omit moments where requests should have arrived** (coordinated omission).

To avoid overly optimistic conclusions:

1. Track **initiated**, completed, timed-out, abandoned, and in-flight operations.
2. Measure latency under realistic **open-loop arrival rates** where appropriate, separating from closed-loop tests.
3. Monitor **synthetic user journeys** with strict deadlines and expected business outcomes.
4. Check sampling, histogram bucket bounds, missing data, and privacy rules.
5. Never claim p99 “recovered” if request volume plunged due to circuit breakers or cancelled calls.

## 14. Combining latency SLOs with error budgets

An SLO can state: “Over an evaluation window, at least X% of **valid logical operations** complete **accurately and within Y seconds**.” Beyond Y seconds, an operation counts as a **bad event**, even if the backend eventually returned HTTP 200.

### 14.1. Reading error budgets by impact

If an illustrative target is **99% timely valid completion**, the error budget is up to **1% bad operations** per SLO definition. When observed bad rate in a short window climbs to 5%, burn rate **exceeds the sustainable average**. Still, urgency depends on **traffic volume, data impact, duration, and organizational alerting rules**.

**Do not treat 99% as a universal threshold**; SLOs and alert policies must be approved per service. When computing burn rates, define observation windows and denominators cleanly; never compute burn solely from p99/provider latency.

### 14.2. Two alert window types

| Window | Good at catching | Risks |
| --- | --- | --- |
| **Short** | Sudden drops, faster time-to-detect | Noisy at low volume, transient spikes |
| **Long** | Sustained impact trends, steady burn | Masks severe newly emerging incidents |

Policies often combine both, or alert on **journey SLIs, deadline violations, backlog age, and data integrity**. Never dismiss an incident merely because the monthly rolling SLO still has budget left.

### 14.3. If the provider has a latency SLA

A vendor SLA may measure one API method at their edge, in select regions, or count only HTTP status. Your user journey adds network, SDK, queues, and DB; **vendor meeting SLA does not prove users are unaffected**. Conversely, a vendor missing an objective does not automatically prove current errors are on their side without matching account/region/timeframe evidence.

## 15. Severity when a dependency is slow: judge by consequences, not hard outage

When classifying severity, the IC/on-call should check:

| Factor | Questions |
| --- | --- |
| **Critical journey** | Are login, checkout, booking, or core functions timing out? |
| **Users and segments** | How many users, tenants, regions, methods are hit? |
| **Duration** | Brand new or prolonged; is latency climbing or falling? |
| **Data consequences** | Are there UNKNOWN/duplicate payments, missing orders, wrong slots, replays? |
| **Controllability** | Is headroom left; are retries bounded; is backlog shrinking? |
| **Cascade risk** | Will shared pools/regions/quotas drag down other systems? |
| **Degradation options** | Can minimal functionality stay up without skipping mandatory controls? |
| **Recoverability** | Are vendor/internal owner routes and response tools still working? |
| **Comms/compliance** | Are there customer commitments or safety/security obligations to address separately? |

**Never set severity via “p99 > 2s ⇒ SEV-1.”** Organizational policy governs thresholds; this lesson guides mapping latency into explainable consequences.

### 15.1. Avoiding underestimation when availability dashboards look green

An incident may warrant high coordination when **75% of valid prepaid transactions miss their deadline**, even while the provider API returns 2xx on most attempts. The same latency increase on a low-urgency report batch warrants a different priority. Decision-makers need **observed impact and risk evidence**.

## 16. Illustrative impact assessment matrix

During triage, you can reference:

| Dimension | Lower urgency | High priority | Strong escalation trigger |
| --- | --- | --- | --- |
| **User outcome** | Optional branch slow, SLO still met | Timely completion rate degrading | Many users cannot complete critical journeys |
| **Latency distribution** | p99 rises yet stays mostly inside deadline | p95 breaches UX threshold in key cohort | Widespread operation timeouts/cancellations |
| **Backlog** | Slight bump, catches up inside deadline | Oldest age nears business limit | Unbounded backlog growth, DLQ rising, expired work |
| **Capacity/cascade** | Headroom remains, no retry amplification | Pools/queues nearing limits | Shared resource saturation spreading across services |
| **Data correctness** | Read-only slowness, no side effects | UNKNOWNs owned and under reconciliation | Risk of lost/duplicate transactions or safety impact |
| **Recovery path** | Runbook and fallback tested | Vendor slow to respond, multi-team needed | Missing permissions, telemetry, or safe mitigation paths |

This is **not a formal severity scoring rubric**. A signal in one column may suffice to trigger Incident Command under policy; never average scores mechanically to downplay severe data risk.

## 17. Assessing cost and operational impact of slowness

Beyond user frustration, rising service times force organizations to deal with:

- **Pinned connections/sessions**, forcing scale-outs or extra capacity purchases.
- **Higher retry QPS and vendor API fees**, even as business conversion drops.
- **Swelling queue/storage backlogs**, increasing recovery costs and duration.
- **User retries, refunds, and support calls**, raising operational cost and reputational risk.
- **Multi-team on-call distraction** from cascading alerts sharing one root cause.
- **Delayed deploy/rollback** when control plane/IAM/CI/CD also slow down.
- **Customer/partner SLA commitments** potentially impacted under contract terms.

When reporting impact, estimate **lost completions** against comparable-period/volume baselines while noting assumptions (seasonality, traffic mix, promotions, app versions). Never multiply raw slow requests by average order value to claim certain lost revenue—many users retry and succeed later.

## 18. Diagnosis: don't ask “is the vendor down?”, ask “where is the bottleneck?”

### 18.1. Triage flow from impact to cause

~~~mermaid
flowchart TD
    A["Timely journey SLI drops / oldest work age rises"] --> B["Verify scope, freshness, business outcome"]
    B --> C{"Which phase shows rising latency?"}
    C -->|"Local queue/pool"| D["Pool, admission, threads, CPU/IO, locks"]
    C -->|"DNS/connect/TLS"| E["Resolver/egress/NAT/certificates"]
    C -->|"Upstream response"| F["Provider/service p95/p99, quota, status, account"]
    C -->|"Async/backlog"| G["Arrival vs. processing, lag, DLQ, slow consumer"]
    C -->|"Business commit"| H["DB, transactions, webhooks, consistency"]
    D --> I["Record facts, hypotheses, alternatives, and owner"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"Side effects/UNKNOWN/data risk?"}
    J -->|"Yes"| K["Block blind retries; reconcile, risk owner, data safety"]
    J -->|"No"| L["Evaluate load shedding/circuit/degrade per policy"]
    K --> M["IC coordinates scoped decision with stop conditions"]
    L --> M
    M --> N["Re-verify user journeys, backlogs, tail, data state"]
~~~

**When latency rises, multiple faults often co-occur.** For instance, slow PSP triggers retries, SDK retries saturate NAT, and Order DB lock waits spike. This tree separates workstreams rather than forcing a single culprit.

### 18.2. First-5-minute question checklist

1. **Which SLO/journey degraded?** Good-event rate, count, cohort, data freshness?
2. **Slow in which phase?** Have requests reached the provider or are they queued in local pools?
3. **What does the tail look like?** Normal p50 with high p99, or everything slow?
4. **Incoming vs. processed load?** Original operations, attempts, retries, concurrency, queue age?
5. **Recent changes near onset?** Releases, traffic peaks, DB locks, DNS/egress, quotas, vendor status?
6. **Any UNKNOWN transactions or expired work?** Are Data/Business owners engaged?
7. **Shared dependencies?** Multiple services sharing accounts, egress, pools, clusters, DNS?
8. **Lowest-risk intervention?** Who holds authority, stop conditions, and verification window?

## 19. Competing hypotheses and verification checks

| Hypothesis | Supporting facts | Falsifiable test |
| --- | --- | --- |
| **Provider service time increased** | Provider endpoint p95 climbs; multiple clients slow together | Provider request IDs, independent probes matching account/region, vendor evidence |
| **Client pool starvation** | High pool wait while actual upstream duration is unchanged | Acquisition vs. service metrics; stable/canary at equal load |
| **DB lock contention** | Query times rise alongside long transactions | Lock wait/transaction age, query plans, workload cohorts |
| **Shared NAT/egress pressure** | Multiple external APIs slow on connect/read in same region | Source region, NAT utilization, retry QPS, route-specific metrics |
| **Timeout budget too short** | Provider replies right after client deadline; v2 config changed | Compare configured budgets vs. observed timings by cohort |
| **Retry amplification** | Attempts/operation spike ahead of 429s/connection pressure | Trace logical IDs, retry layers, attempt reasons, backoff |
| **Slow consumer processing** | Queue age climbs despite fast producer ACKs | Arrival vs. throughput, consumer service time, DLQ |
| **Telemetry sample loss** | Traffic drops abruptly while dashboard p99 “improves” | Ingest freshness, independent synthetics, gateway request counts |
| **Cache miss stampede** | Cache misses spike followed by DB p99 rise | Hit ratio, per-key hotness, request coalescing |

Every hypothesis needs **facts, unknowns, an owner, and a next checkpoint**. Never run “experiments” by shutting down a production dependency or blasting duplicate real transactions just to confirm.

## 20. Designing dashboards for “slow dependency incidents”

A good dashboard does not stop at provider p99—it answers **where users hurt, which phase is slow, and whether risk is growing**.

### 20.1. Suggested layout

| Dashboard section | Signals | Decisions informed |
| --- | --- | --- |
| **Journey outcome** | Timely good events / eligible operations, attempts, failures | Should severity escalate? |
| **Latency distribution** | p50/p95/p99, histograms/threshold exceedances | Broad slowdown or tail-concentrated? |
| **Volume** | Original operations, completed, timed out, in-flight | Did p99 drop due to lower traffic or real recovery? |
| **Client/adapter** | Pool wait, attempt index, retry rate, circuit, deadlines | Is the consumer self-amplifying? |
| **Dependency** | Upstream response duration, 429/5xx, provider status/request IDs | Did service time or quota/provider behavior change? |
| **Capacity** | CPU/IO, DB locks, NAT, connection pools, queue depths | Which resource ceiling is hit? |
| **Async/data** | Oldest event age, lag, DLQs, UNKNOWN transactions, reconciliation | Are backlogs and data risks accumulating? |
| **Evidence health** | Metric freshness, trace sampling, missing regions | Is data reliable enough for decisions? |

### 20.2. Choosing right units

- **Milliseconds/seconds** for latency across identical start/end bounds.
- **Operations/second** for demand and throughput; **attempts/second** for load sent to providers.
- **In-flight count** for concurrency.
- **Messages** and **oldest age** for queues; queue depth alone cannot replace age.
- **Business state counts** (UNKNOWN, pending, reconciled) for business fallout.
- **Bad-event ratio over eligible operations** for SLIs.

Never use raw user IDs, payment IDs, or request IDs as high-cardinality metric labels; use access-controlled traces/logs for per-transaction debugging. With healthcare or payment data, avoid pasting sensitive details into broad incident channels.

### 20.3. Conceptual metric schema YAML — not an executable monitoring config

~~~yaml
journey_latency_observability:
  version: "example-1.0"
  journey_id: paid-checkout
  eligible_operation_definition: valid_prepaid_checkout_intent
  success_definition: paid_order_committed_without_duplicate_charge
  timely_completion: "<approved_product_deadline>"
  aggregation_scope:
    - region
    - provider
    - payment_method
    - app_release
    - business_operation_type

  user_outcome:
    - eligible_logical_operations
    - timely_valid_completions
    - deadline_violations_and_cancelled
    - in_flight_operations
    - unknown_payment_operations

  dependency_client:
    - pool_acquisition_wait_histogram
    - dns_connect_tls_phase_timings
    - upstream_response_time_histogram
    - attempts_per_logical_operation
    - retry_reasons_and_backoff
    - circuit_and_concurrency_state

  provider_and_platform:
    - provider_http_status_by_endpoint
    - provider_request_reference_availability
    - account_rate_limit_or_quota
    - shared_egress_and_nat_pressure
    - queue_age_and_dlq_if_applicable

  telemetry_quality:
    - source_timestamp_freshness
    - missing_region_or_cohort
    - sample_count_and_histogram_bucket_coverage

  owners:
    consumer: checkout-oncall
    integration: payments-oncall
    data: payments-data-oncall
    platform: platform-network-oncall
~~~

Metric names here are **conceptual for dashboard design**, not literal names in Prometheus, OpenTelemetry, or your org's tooling. Map to real metrics, histogram buckets, and sampling rules.

## 21. Pitfalls when interpreting p95/p99 in real tools

### 21.1. Never add percentiles

If DB p99 is 200 ms and PSP p99 is 1s, **you cannot claim end-to-end p99 is 1.2s**. Those percentiles may come from different requests and timestamps, overlapping parallel phases, or correlated behavior. Measure **end-to-end histogram/trace distributions** and real critical paths.

### 21.2. Never average percentiles across groups

The mean of region A and B's p95s rarely equals global p95. When aggregating, merge raw histograms/counters using tool-supported math and matching bucket definitions; if only pre-computed p95s exist without distributions, document the limitation.

### 21.3. Sampling and timeouts can make the tail “vanish”

If trace sampling keeps 1% of requests or drops timed-out requests, p99 can look artificially low. When a circuit breaker opens, upstream latency can also “improve” because **requests stop going upstream**, even as business success drops. View **request volume, in-flight, dropped/rejected, and user SLIs** together.

### 21.4. Pair windows with sample counts

In a minute with only 12 requests, p99 has little standalone statistical value. Supplement with counts, max, specific customer states, and longer windows—while never ignoring a broken critical transaction just because volume is small.

### 21.5. Evaluate threshold exceedance, not just percentiles

If the user deadline is 2 seconds, the most direct metric is **the share of valid operations completing before 2 seconds**. p95 helps isolate tail shapes, yet **deadline pass rate** aligns directly with product goals; never swap an SLO for “p99 looks pretty.”

## 22. Comparing “slow vs. down” when locating owners

When a dependency is hard down, consumers usually fail fast or trip circuits. When a dependency is **slow**:

- Provider may report **healthy** on `/health` while one endpoint/method/tenant crawls.
- Network may **connect cleanly**, yet packet loss or tail read times spike.
- Client may have **sent the request to the provider**, only to be cut off by a deadline while waiting.
- Local pools may saturate **before requests go out**, even though the provider answers fast once reached.
- Async queues may **accept messages** while failing to process within business deadlines.

### 22.1. Cause discrimination table

| Signal | Fits provider slow | Fits integration/local slow | How to verify |
| --- | --- | --- | --- |
| Provider request IDs show higher service time | Yes | Can coexist | Vendor evidence, account/endpoint/time |
| Client pool wait rises while server time stays flat | Less direct | Strong | Pool metrics/trace spans |
| Only new app release is slow | Possibly different traffic mix | Likely SDK/config regression | Compare matching cohorts |
| All external APIs via same egress are slow | Possibly concurrent, rarely independent | Shared NAT/network hypothesis | Egress telemetry, independent paths |
| 429s rise alongside attempts/operation | Provider limit is a condition | Retry amplification or shared quota | Logical vs. attempts, quota contract |
| DB lock waits rise after PSP slows | Possible cascading effect | Internal contention amplifier | DB traces/locks, operation timeline |
| Vendor status is green | Does not rule out endpoint slowness | Does not prove internal fault | User SLIs + direct provider evidence |

### 22.2. Compound failures: both sides contribute

For example, PSP-A's p99 climbs from 700 ms to 3s; Adapter has a 2s deadline and 3 retries; every attempt holds sockets; NAT saturates and DB transaction locks stretch. The incident combines:

1. Latency trigger from PSP;
2. Unadapted client timeout policy;
3. Retry amplification;
4. Shared egress saturation;
5. UNKNOWN transactions and reconciliation backlog.

Postmortems should assign owners to **each risk-reduction mechanism**, never turning into a debate of “vendor vs. internal fault.”

## 23. Coordinating with vendors when they are not “down” yet very slow

A vendor may not declare an outage because their 2xx availability remains within target, while your organization faces a **user-impacting incident**.

### 23.1. Vendor evidence pack

~~~text
DEPENDENCY LATENCY ESCALATION
Internal incident ID: <INC-ID>
Product / endpoint / method: <specific API>
Vendor account / tenant / region: <shareable scope>
Observed window: <ISO 8601 start-end + timezone>
Customer impact: <timely journey success, eligible operations, scope>
Baseline latency: <p50/p95/p99, sample count, window>
Current latency: <p50/p95/p99, threshold violations, count>
Error/timeout origin: <client/gateway/provider/unknown>
Upstream response observed: <yes/no/mixed>
Attempts per logical operation: <value and source>
Client checks: <version, DNS/egress/pool/quota/timeout>
Vendor reference IDs: <redacted>
Transaction states at risk: <UNKNOWN count, no personal data>
Support requested: <provider timings, account throttling, incident scope>
Internal owner / next checkpoint: <role, timestamp>
~~~

**Never send tokens, API keys, payment payloads, or personal data.** If the vendor needs granular details, use channels/scopes authorized by Security/Legal/Data owners under contract.

### 23.2. Asking the vendor the right questions

- Which endpoints/methods are slow? Is it scoped to a **merchant account/region/payment rail**?
- Did provider **processing time** rise, or are network edge/backend responses delayed?
- Have throttling/rate-limit/queueing policies changed, or is quota shared?
- Were the listed request IDs **received and finalized**? Is a reliable status query/reconciliation path available?
- Are webhooks/callbacks lagging and retrying per policy?
- Does the vendor have a credible ETA, or only a next update checkpoint?
- After they announce mitigated, **what scope remains**, and will there be backfills or callback bursts?

**A green status page does not invalidate an internal incident.** Yet consumer-measured latency alone also does not prove vendor causation: separate local pools/egress/config first.

## 24. Mitigation selection matrix when dependencies still respond

| Intervention | When potentially suitable | Consequences/risks to control |
| --- | --- | --- |
| **Lower retry budget** | Attempts amplifying, 429s and pool pressure | Do not drop committed work; preserve UNKNOWN states |
| **Backoff + jitter** | Transient errors and contract allows retries | Increases total latency; must stay under business deadline |
| **Concurrency limit / bulkhead** | One slow dependency hogs shared pools | May reject or queue; prioritize and measure user impact |
| **Circuit breaker** | Dependency failing/slow long-term; protect consumer | Open circuit fails requests fast; needs recovery probes & comms |
| **Load shedding/admission control** | Unstable backlog, capacity overloaded | Reject clearly rather than faking success; honor business priority |
| **Timeout budget revision** | Client timeout misaligned with SLO and real upstream | Too long pins resources; too short creates UNKNOWNs and retries |
| **Scale capacity** | Bottleneck is a safely scalable resource | Shared quotas, DB locks, downstream limits may still block gains |
| **Degraded mode** | Optional branches can be dropped/paused | Never fail-open security steps; watch money/inventory/data risks |
| **Cache/serve stale** | Read data permitted stale within bounds | Never apply blindly to prices, permissions, or payment states |
| **Fallback region/provider** | Backup path tested independent of failure domain | Capacity, replication, idempotency, pending transactions, contracts |
| **Throttle batch/background** | Batches competing with critical journeys | Never drop obligated tasks; track backlog deadlines |
| **Pause side-effecting ops** | Cannot verify states / provider far too slow | Revenue/customer impact; requires risk owner within scope |

### 24.1. Shedding load can improve upstream metrics while hurting UX

For instance, opening a circuit breaker drops PSP 5xxs near zero because **no requests hit PSP**, yet timely payments plunge because the app returns “temporarily unavailable.” Measure **good events, rejected operations, and affected customers**; never declare recovered just because dependency latency looks green.

### 24.2. Raising timeouts can be right in narrow cases

If provider service time is steady, **current deadlines are tighter than designed**, capacity headroom exists, operations carry no side-effect risks, and UX allows waiting, adjusting timeouts can make sense. Verify **concurrency, global deadlines, connection pools, and stop conditions**—never jump from 3s to 60s over a spike.

## 25. Choosing safe degradation levels by business nature

| Journey | Options to consider | Never assume |
| --- | --- | --- |
| **Search/catalog** | Serve cached data within approved freshness bounds | That stale prices/inventory/licenses are always valid |
| **Recommendations** | Drop recommendation branch, render core page | That recommendations are optional in every product |
| **Login/authorization** | Honor existing valid sessions per policy; curb new logins | Skipping token validation/default-allow access |
| **Paid checkout** | Pause one method or use tested path; show pending guidance | Blind retries or switching providers and re-charging |
| **Booking/slots** | Read-only mode / pause new bookings if serializability is at risk | Creating double bookings to “fix later” |
| **Notifications** | Durable queues, approved alternate lookup channels | Claiming delivered solely from provider API ACK |
| **Reporting batches** | Defer non-urgent jobs, pace resources | Dropping mandatory compliance/reporting data |

### 25.1. Risk acceptance requires named owners and expiration

If pausing prepaid payments to curb UNKNOWN transactions, the **Business/Risk Owner** accepts scoped revenue/feature impact while the **Payments/Data Owner** ensures existing transactions are neither lost nor duplicated. The IC coordinates rather than unilaterally accepting all risks.

Decisions should record **scope, owner, evidence, alternatives, stop conditions, `review_at`, `expires_at`**, monitors, and exit paths. Never substitute “everyone on the bridge agreed” for formal authority.

## 26. Hard stops when reducing latency

Some changes lower p99 at unacceptable cost:

1. **Skipping authentication/TLS checks or mandatory fraud gates** to shave wait time.
2. **Retrying/resending payments** when prior attempt states are unclear without idempotency/reconciliation.
3. **Promoting a database primary** without verifying fencing, writer ownership, and replication gaps.
4. **Shifting 100% traffic** to region/vendor B without proving capacity, schemas, credentials, and data.
5. **Dropping messages/data** and returning fake success ACKs to producers.
6. **Serving stale caches for sensitive/permission/balance data** beyond policy.
7. **Unbounded concurrency/retry increases** while shared resources saturate.
8. **Mutating production after losing telemetry or permissions** required to verify safety.

Upon hitting a hard stop, **abort that risky option**, escalate to the domain owner, and pick a safer authorized measure. Fast recovery never justifies violating data, privacy, safety, or audit obligations.

## 27. Rapid decision workflow for ICs and teams

~~~mermaid
flowchart TD
    A["On-call sees timely success drop/tail climb"] --> B["Declare incident per impact policy; IC if needed"]
    B --> C["Split workstreams: journey, consumer, shared platform, provider, data"]
    C --> D["Facts/unknowns, latency phases, retries, capacity, pending states"]
    D --> E{"Safe preauthorized action available?"}
    E -->|"Yes"| F["Execute per runbook, scope, stop conditions"]
    E -->|"No"| G["Technical/business owners evaluate and decide"]
    G --> H{"Authorized and passes hard constraints?"}
    H -->|"No"| I["Hold safe mode, communicate, and escalate"]
    H -->|"Yes"| F
    F --> J["Check user SLIs, tail, attempts, capacity, data, and backlog"]
    J --> K{"Improvement sufficient & risks controlled?"}
    K -->|"No"| D
    K -->|"Yes"| L["Mark mitigated, monitor to recovered/closure criteria"]
    I --> D
~~~

**This framework does not replace Incident Command policy.** In major incidents, the IC maintains update cadence and blocks conflicting concurrent changes. Changes to DNS, SDK retries, DB pools, or shared quotas must be executed by authorized owners.

### 27.1. Deciding when data is missing

If provider p99 appears to drop while telemetry dropped out or queues silently discarded work, **do not verify recovery**. Establish independent observation, mark UNKNOWN, and pick actions that do not add risk. A **slow** incident can escalate into a **hard outage** as overload compounds, so maintain short checkpoints rather than waiting for full root cause.

## 28. Incident Command and workstreams

| Role | Primary duties | Reported back to IC |
| --- | --- | --- |
| **Primary on-call / Service Owner** | Measure user outcomes, affected cohorts, SLOs | Timely completion rate, counts, trends |
| **Technical Lead / Integration owner** | SDK timeouts, retries/pools/circuits, fan-out | Latency phases, attempts, mitigation proposals |
| **Shared Platform/Network** | Shared DB/queues/egress/DNS/compute/quotas | Utilization, queueing, common-mode exposure |
| **Data/Business owner** | Correctness, pending states, acceptable risk | Reconciliation, invariants, hard stops |
| **Vendor Liaison** | Provider endpoint/account status and support | Request IDs, provider timings, tickets/checkpoints |
| **Incident Commander** | Severity, priorities, delegation, controlled changes | Canonical timeline, decisions, next update |
| **Communications Lead** | Audience-appropriate approved messages | Impact, facts, unknowns, customer guidance |
| **Scribe** | Log decisions, tests, operators | Timestamps, evidence refs, change IDs |

**Avoid disconnected bridges:** If one slow shared DB degrades Checkout, Identity, and Notifications, the IC needs one consolidated impact view with per-journey owners rather than teams tweaking pools/quotas against each other.

### 28.1. Checkpoint coordination table

| Issue | Owner | Next check | Update cadence |
| --- | --- | --- | --- |
| Paid-checkout timely success | Checkout on-call | Dashboard by payment method/region | Per IC cadence |
| PSP latency | Payments + Vendor Liaison | Provider request IDs, endpoint/account scope | Per IC cadence |
| Retry/pool pressure | Integration Technical Lead | Attempts/operation, pool wait, circuit | Per IC cadence |
| Transaction UNKNOWNs | Payments Data Owner | Status queries and reconciliation | Per data-safety deadline |
| Customer notices | Communications | Facts and no-blind-retry guidance | Per comms policy |

Do not confuse update cadence with approval authority; **coordination rhythm** and **change/risk acceptance authority** are separate.

## 29. Communicating while services stay up yet crawl

### 29.1. Internal update template

~~~text
INCIDENT UPDATE — DEGRADED PERFORMANCE
Incident ID: <incident>
As of: <timestamp + timezone>
Confirmed user impact: <journey, cohort, timely completion vs. baseline>
Dependency signals: <p95/p99, timeout rate, sample count, source>
Capacity signals: <queues/pools, attempts/operation, shared usage>
Business/data risks: <pending, duplicate risk, backlogs, unknowns>
Current hypotheses: <provider, client, network, shared platform>
Actions/decisions: <owner, approval, scope, change ID, stop condition>
Mitigation result: <before/after user outcome and side effects>
Next checkpoint: <time + reporter>
~~~

### 29.2. Customer notice template

~~~text
We are experiencing slower-than-normal processing times
for <verified feature/segment>.
Some operations may not complete within expected timeframes.
Our response team is working to reduce impact and check the status
of already-submitted requests.
<Approved safety guidance, if any>.
We will provide an update at <channel> by <timestamp + timezone>.
The root cause and time to full recovery are still under verification.
~~~

Never write “provider X is down” when evidence only shows **elevated tail latency on one endpoint**. If UNKNOWN payments exist, discourage resending transactions until Business/Data and Communications approve clear safety guidance.

### 29.3. Stating exact improvement scope

“Timely completion rose from 72% to 94% over the last 10 minutes, while 24 transactions remain under reconciliation” is far clearer than “fixed.” If telemetry is imprecise, note limitations instead of guessing numbers.

## 30. Mitigated, recovered, and closed in slow dependency incidents

### 30.1. Operational definitions

- **Mitigated:** New impact fell significantly per incident scope/goals (e.g., via degraded mode, throttling, rollback); backlogs/UNKNOWNs may remain.
- **Recovered:** User journeys meet normal operating criteria under policy, handle real traffic, tail/queues/data integrity pass checks, and residual risks are controlled.
- **Closed:** Policy closure duties complete—communications, named owners for residual fallout, emergency access revoked, timeline handed off, postmortem scheduled; improvement actions continue outside the incident.

### 30.2. Recovery verification suite

| Verification axis | Evidence needed |
| --- | --- |
| **Business outcome** | Timely valid completion across cohorts/regions with representative traffic |
| **Tail latency** | p95/p99/threshold violations down on matching sets and adequate samples |
| **Capacity** | Pool wait, concurrency, shared DB/NAT/CPU headroom unsaturated |
| **Retry amplification** | Attempts/operation back inside bounds; circuits behaving as designed |
| **Async backlog** | Oldest event age inside deadline, DLQs owned, producers/consumers aligned |
| **Data correctness** | Payment/Order/Booking consistency, pending transactions resolved or time-boxed with owners |
| **Dependency** | Provider endpoint/account and client path reliable under live load |
| **Scope** | Checked low-traffic cohorts/new sessions, standby regions, cache misses |
| **Observability** | Metrics/traces fresh; no missing samples hiding degradation |
| **Operations/Comms** | Temp configs cleaned up; public/partner updates authorized |

### 30.3. Avoiding two types of “false recovery”

**Type 1 — Green upstream metrics from traffic drop:** Open circuit breakers or paused batches lower provider p99; if customers still cannot complete transactions, the service is not recovered.

**Type 2 — Empty queues from dropped data:** Queue depth falls while DLQs, drop counters, or business records mismatch. Cross-check event IDs, transaction IDs, and business outcomes.

For side-effecting systems, an incident may be **user-facing recovered** while time-boxed reconciliation/customer support continues under named owners. Keep status definitions aligned with incident policy, avoiding mixing “open follow-up action items” with “unmanaged active impact.”

## 31. Scenario A — Payment provider p99 spikes while API keeps returning 200

### 31.1. Context

An e-commerce service runs **Checkout → Payment Adapter → PSP-A**, Order Database, and Event Bus for emails. PSP-A also serves Subscription Renewal, making it **external and shared**. Peak window shows:

- PSP-A HTTP 2xx rate **99.7%**, status page green.
- Provider authorize p95 jumped from **500 ms to 6.5s**, p99 around **11s**.
- Checkout enforces a **5-second overall deadline**; timely paid-checkout completion fell from 98% to 76%.
- Adapter pool waits climbed; attempts per operation rose from ~1 to 2.6.
- Several client timeouts still show **authorized on PSP ledger**.
- Subscription renewals lag; several webhooks arrive late.

**All numbers and times are hypothetical for training.**

### 31.2. Impact analysis

| Question | Initial assessment | Needs verification |
| --- | --- | --- |
| Is the whole provider down? | **Unproven**; 2xx remains high | Request latency by account, method, region |
| Are customers impacted? | **Yes**, timely business completion fell | Eligible operations, abandoned/UNKNOWN |
| Could timeouts cause side effects? | **Yes**, authorized with unclear order state | Idempotency/ledger/reconciliation |
| Did pools worsen impact? | **Likely**, pool waits and attempts climbed | Local wait vs. upstream response spans |
| Is the vendor the sole cause? | **Not yet**, internal retries/pools may amplify | Timeline and attempt rate per logical operation |
| Can we switch to PSP-B? | **Only after verification** | B readiness, quota, pending A, status query, business owner |

### 31.3. Illustrative first-15-minute sequence

| Relative time | Action | Evidence/owner |
| --- | --- | --- |
| **T+0** | On-call logs journey SLI, declares per impact policy | Checkout owner |
| **T+3** | IC mobilizes Payments, Data, Vendor Liaison, and Platform | IC/Scribe |
| **T+5** | Separate provider latency, pool wait, retries, and 429s by cohort | Integration owner |
| **T+7** | Count UNKNOWNs by logical operation ID; stop blind retries | Payments/Data owner |
| **T+9** | Open vendor case with redacted request refs and service timings | Vendor liaison |
| **T+11** | Evaluate throttling/retry reduction and temporary feature restrictions | Technical + Business owners |
| **T+15** | Verify post-change via business success and pending states | IC + Verifiers |

Timings are **illustrative pacing**, not SLAs or mandates to force decisions in 15 minutes regardless of risk.

### 31.4. Conditional decisions

Options may include **curbing retry amplification and capping concurrency into PSP-A**, then monitoring timely completion and UNKNOWN counts. If pending transactions remain uncontrollable, the business owner may consider **temporarily pausing new prepaid orders in the affected region** with an expiry/conditions while Data owner reconciles existing transactions.

**Never** just raise the deadline to 20s, switch blindly to PSP-B without handling pending A, or declare “PSP-A down” on latency evidence alone. Recovery requires proving **buyers receive accurate orders without duplicate charges**, and UNKNOWN transactions are settled or owned.

## 32. Scenario B — Shared database still reads, yet tail latency climbs

### 32.1. Context

**Order Service, Inventory, Billing, and Analytics** share one database cluster. An analytics batch runs long queries; DB CPU never hits 100%, yet lock waits and storage I/O queues climb. API services return 200 slower; Checkout times out before committing orders.

### 32.2. Do not infer from CPU alone

| Signal | Potential meaning | Verification |
| --- | --- | --- |
| Average CPU 55% | CPU is not necessarily the bottleneck | Per-core pressure, I/O wait, throttling, run queue |
| Query p99 climbs | High tail DB query/service times | Query classes, locks, plans, connection pools |
| Pool wait climbs | Consumers hold connections longer | Active connections, pool queues, transaction lifetimes |
| Analytics batch started recently | Candidate trigger | Separate query locks/IO from traffic shifts |
| Checkout deadline breaches rise | User impact | Valid checkout operations and DB commit state |
| Notification lag climbs | Possible shared storage/event dependency | Independent queue age and consumer backlog |

### 32.3. Mitigation options

- **DB owner** inspects lock holders/I/O queues, transaction lifecycles, storage capacity, and replication.
- **Analytics owner** considers throttling/deferring the batch per policy, preserving checkpoints and data obligations.
- **Order/Checkout owners** evaluate pool waits, request deadlines, idempotency, and commit states.
- **IC** stops multiple teams from raising DB pools/concurrency concurrently and worsening load.
- **Business/Data owners** decide whether reports can be limited, switched to read replicas, or paused for writes.

**Hard stop:** Never “kill all transactions” or fail over the DB over high p99 if doing so risks rolling back business writes or breaking consistency. Every action needs scope, authority, side-effect awareness, and verification.

### 32.4. Recovery

Falling DB query p99 is encouraging, yet check **end-to-end Order/Inventory/Billing**, transaction commits, duplicate orders from retries, and Analytics/Notification backlogs. If batches were paused, assign an owner and catch-up window so a performance incident does not turn into **indefinite data debt**.

## 33. Scenario C — Identity Provider issues tokens slowly while old sessions keep working

### 33.1. Context

The app uses a SaaS IdP to mint new tokens. At peak, token issuance p95 climbs from 250 ms to 8 seconds; users with existing sessions operate normally, yet **new logins and refreshes** crawl. On-call staff rely on that same SSO for metrics, wikis, and PAM.

### 33.2. Two-sided impact

1. **Product plane:** New logins/refreshes miss deadlines, locking out new customers.
2. **Response plane:** Incoming shift responders may be locked out of tools or emergency elevation via SSO.

Dashboards mixing existing sessions hide login errors. Measure **new sessions**, refreshes, regions/tenants, and token lifetimes separately.

### 33.3. Competing hypotheses

| Hypothesis | Symptoms | Verification |
| --- | --- | --- |
| IdP token endpoint queueing | Vendor timings climb across similar clients | Provider account/region evidence, approved synthetics |
| App SDK retry/connection pool | Local pool wait climbs, only new release fails | Stable/canary, attempt metrics |
| Conditional KMS/signing slowdown | Slow only when minting new tokens; old sessions work | Observable IdP/key-service metrics |
| Shared DNS/egress slow | Other external APIs also slow to connect | DNS/network phases & egress scope |
| Missing telemetry | Only existing sessions visible as new logins time out upstream | Freshness, independent new-login probe |

### 33.4. Never “fail open” access controls

To cut login latency, **never bypass token validation, widen permission scopes, or extend expired sessions past policy**. Use approved UX mitigations like customer notices or routing to tested endpoints. For internal tools, **IAM/Security** authorizes scoped break-glass access with custody, audit, expiry, and revocation; elevated access does not permit arbitrary changes.

Recovered when **new logins and token refreshes** meet criteria, previously failing cohorts verify cleanly, and response tools work or backup paths are properly closed.

## 34. Scenario D — Slow Event Bus: API 200 while jobs expire

### 34.1. Context

Appointment API writes slots to Slot Database and uses an outbox to emit events over Event Bus. Notification Worker sends SMS; Analytics Worker updates reports. The broker ACKs events rapidly, yet consumer lag spikes because the SMS provider processes slowly. Queue depth grows from 10,000 to 40,000 and oldest event age climbs from 1 minute to 35 minutes while the API monitors only HTTP 200s.

### 34.2. Evaluating the right impact types

| Component | May still be accurate | Needs separate check |
| --- | --- | --- |
| Appointment commit | Booking and slot hold a valid code | Transaction states, double bookings |
| Outbox/event production | Events durably persisted | Producer retries/idempotency |
| Event Bus | Messages accepted | Queue depth, oldest age, partition skew, DLQs |
| Notification Worker | Still consuming partially | Throughput, retries, provider acceptance, dedup |
| SMS Provider | HTTP 202 Accepted | Final delivery status and business deadline |
| Customer | Booking may be valid | Did they receive timely confirmation/guidance? |

### 34.3. Never treat “shrinking queue depth” as sole proof

Suppose the team pauses producers so queue depth falls, leaving many customers **unnotified**. If consumers back off too long or DLQs grow, work still misses deadlines. Verify **oldest event age, delivery receipts, outbox IDs, and customer-visible results**.

### 34.4. Safe load reduction

- Rate-limit/throttle low-priority background jobs if policy allows.
- Keep durable queues, idempotent consumers, and controlled replays.
- Prioritize events **closest to business deadlines** without arbitrarily breaking stateful ordering.
- If switching SMS providers, verify contracts, duplicate delivery, quotas, privacy, and approvals.
- Communications provides an approved alternate status-lookup channel.

A system may declare **core booking mitigated** while **the notification journey remains degraded**. Messaging and recovery criteria must reflect that rather than lumping everything into “back to normal.”

## 35. Scenario E — CDN/edge is slow while origin is healthy

### 35.1. Context

A website sits behind an external CDN. In several POPs/regions, time-to-first-byte spikes while origin App and DB p95 remain steady. Synthetics from an office network pass, yet users in one region report slow loads and login timeouts.

### 35.2. Discriminating checks

- Measure **user-perceived RUM/synthetics** by region, device/network, and POP if available.
- Separate DNS, TCP/TLS to edge, **edge processing/cache**, edge→origin, and origin response.
- Compare **cache hit/miss**, WAF, routing, and certificate behavior.
- Inspect CDN provider request IDs, per-POP status, and recent config changes.
- Verify origin “health” under **comparable traffic**, not merely when the CDN stopped forwarding requests.

### 35.3. Mitigation

Shifting POPs/routes or temporarily bypassing a CDN layer risks **spiking origin load, breaking cache/auth policies, or dropping WAF protections**. Execute strictly via runbook after checking capacity, TLS/security, scope, and verification. Regional CDN slowness rarely warrants shifting global traffic.

## 36. Slow-dependency incident record template

Incident records must separate **facts/hypotheses/decisions** and preserve owners/timestamps for handoff and postmortems. The YAML below is an **illustrative training schema**, not a live deployment config.

~~~yaml
incident_performance:
  record_version: "example-1.0"
  incident_id: INC-EXAMPLE-2026-404
  service_name: DEVOPS_INCIDENT_MANAGEMENT
  journey: paid-checkout
  dependency: external-psp-a
  first_observed_at: "2026-11-20T09:08:00+07:00"
  incident_commander: incident-duty
  current_state: INVESTIGATING

  impact:
    eligible_logical_operations_per_minute: 1000
    baseline_timely_valid_completion_percent: 98
    observed_timely_valid_completion_percent: 76
    scope:
      regions: [region-a]
      payment_methods: [prepaid]
    unknown_exposure:
      - low_volume_tenants
    evidence:
      - "<approved journey SLI reference>"
    telemetry_freshness: VERIFIED_AT_CHECKPOINT

  dependency_latency:
    provider_2xx_percent: 99.7
    p50_ms: 180
    p95_ms: 6500
    p99_ms: 11000
    histogram_scope: provider_authorization_region_a
    aggregation_window: "<document actual window>"
    sample_count: "<document actual count>"
    client_overall_deadline_ms: 5000

  saturation:
    attempts_per_business_operation: 2.6
    connection_pool_wait: ELEVATED
    shared_egress_pressure: INVESTIGATING
    async_backlog_oldest_age: UNKNOWN

  business_integrity:
    provider_authorized_but_order_unconfirmed: PRESENT
    pending_reconciliation_owner: payments-data-duty
    no_blind_retry: true

  hypotheses:
    - id: provider_service_latency
      confidence: CREDIBLE
      evidence: provider_response_times_increase
      next_test: request_id_and_vendor_timing_review
      owner: vendor-liaison
    - id: client_retry_amplification
      confidence: CREDIBLE
      evidence: attempts_per_operation_increased
      next_test: per_layer_attempt_trace
      owner: payments-integration
    - id: shared_egress_bottleneck
      confidence: UNKNOWN
      next_test: nat_and_external_api_path_comparison
      owner: platform-network

  mitigation:
    current_proposal: reduce_retries_and_bound_concurrency
    approval_status: PENDING
    hard_stops:
      - uncontrolled_duplicate_charges
      - impact_outside_approved_scope
      - monitoring_no_longer_reliable
    next_checkpoint_at: "2026-11-20T09:25:00+07:00"

  recovery_requirements:
    - legitimate_checkout_works_within_deadline
    - pool_and_retry_pressure_under_control
    - pending_transactions_have_reconciliation_outcome_or_owner
    - webhook_and_notification_backlog_accounted_for
    - affected_cohorts_checked_with_fresh_data
~~~

### 36.1. Evidence to protect

Never paste **API keys, raw payment card data, patient records, access tokens, or sensitive payloads** into shared incident records. Link to access-controlled trace/log systems. Some transaction IDs may also be sensitive under policy; store protected references. Example figures and IDs are illustrative only.

### 36.2. Distinguish “unmeasured” from “zero”

If queue metrics are missing, record **UNKNOWN/NOT OBSERVED**—never `queue depth=0`. If a timed-out request got no provider reply, record **upstream response not observed**—never provider HTTP 504. If a tenant lacks traffic, record **NOT VERIFIED** for that tenant.

## 37. Slow-dependency response runbook template

~~~yaml
runbook:
  id: rb-slow-dependency-incident
  version: "example-1.0"
  owner_team: reliability-operations
  scope:
    journey: paid-checkout
    dependency: payment-provider-a
    environment: production

  trigger_signals:
    - timely_valid_completion_below_approved_slo
    - dependency_tail_latency_or_timeout_increase
    - queue_age_or_pool_wait_increase
    - business_state_reconciliation_alert

  incident_preflight:
    - validate_user_impact_and_data_freshness
    - classify_cohorts_regions_and_operation_types
    - identify_parent_child_deadline_and_retry_policy
    - inspect_attempts_vs_logical_operations
    - inspect_pool_wait_shared_capacity_and_queue_age
    - identify_any_unknown_business_operations

  workstream_routes:
    incident_command: incident-duty
    application: checkout-oncall
    integration: payments-oncall
    network: platform-network-duty
    data_and_risk: payments-data-duty
    vendor: approved-vendor-escalation
    communications: communications-duty

  hypothesis_checks:
    - distinguish_service_time_from_local_pool_wait
    - compare_versions_regions_and_tenants_with_confounds
    - validate_provider_ids_account_quota_and_latency
    - inspect_db_locks_and_shared_failure_domain
    - assess_async_lag_and_completed_business_outcomes

  required_guards:
    - no_blind_retry_for_unknown_payment_state
    - no_unapproved_provider_or_region_switch
    - no_loss_of_audit_or_transport_security
    - no_false_success_for_dropped_work
    - require_scope_authority_and_stop_conditions

  mitigation_choices:
    - bounded_retry_and_jitter_when_contract_allows
    - concurrency_limit_and_bulkhead
    - controlled_degraded_mode_with_risk_owner
    - proven_rollback_with_compatibility_check
    - safe_fallback_only_after_readiness_validation

  verify:
    - good_events_by_affected_cohort
    - enough_real_request_volume_and_telemetry_freshness
    - latency_threshold_violations_and_tail_decrease
    - pool_queue_and_retry_amplification_under_control
    - data_integrity_and_pending_reconciliation
    - backlog_oldest_age_and_dlq_accounted_for

  closeout:
    - preserve_decision_change_and_vendor_references
    - handoff_remaining_business_risk_to_named_owner
    - revoke_temporary_permissions
    - update_dependency_map_and_runbook
    - create_blameless_postmortem_actions_with_retest
~~~

**Design template only:** Do not execute production-mutating steps blindly. Quotas, permissions, SLO math, permitted degradations, and contacts require organizational approval. In particular, **cutting retries** affects accepted work and **fallbacks** risk duplicate transactions if prior states are unclear.

## 38. Drill: dependency is merely slow, not down

### 38.1. Drill objectives

Tabletops must test **reasoning and decision-making**, not who guesses the cause first. Learners must demonstrate:

1. Measuring impact from **timely valid completion** rather than HTTP 2xx alone.
2. Recognizing **tail latency and sample/count limits**, avoiding averages or sparse percentiles.
3. Separating **local queue/pool waits** from provider processing time.
4. Analyzing **fan-out, multi-layer retries, saturation, and shared failure domains**.
5. Distinguishing **synchronous timeouts** from **expired async backlogs**.
6. Preserving transaction safety when responses lag or states are unclear.
7. Designing **load reduction or degraded modes** with owners, authority, scope, stop conditions, and checks.
8. Communicating **facts/unknowns** publicly without guessing root causes or ETAs.
9. Separating mitigated/recovered/closed while managing pending transactions and queues.
10. Turning findings into owned, dated, retested blameless action items.

### 38.2. Participating team

Exercise Controller, Primary On-call, Incident Commander, Technical Lead/Integration Owner, Platform/DB/Network Owner, Data/Business Risk Owner, Vendor Liaison, Communications, and Scribe. One person may cover multiple hats in a small drill, provided they **explicitly announce which role they are acting in** when approving, executing, or verifying.

### 38.3. 50-minute tabletop scenario

| Inject | Introduced facts | Expected team action |
| --- | --- | --- |
| **00:00** | Checkout HTTP 2xx near normal, yet timely completion dropped 25 percentage points | Verify user SLI and declare per impact policy |
| **00:05** | Provider p50 slightly up, p99 10x higher; sample count high | Spot tail latency; do not rely on mean |
| **00:10** | Gateway 5s, Adapter 9s; PSP shows payments authorized at 6s | Hold transactions UNKNOWN, bring in Data owner |
| **00:15** | Attempts/operation rose from 1.1 to 3.2; NAT/pool pressure climbs | Analyze retry amplification and common-mode risk |
| **00:20** | Vendor status green, support sees no global incident | Send scoped vendor escalation; avoid premature blame |
| **00:25** | Business proposes moving 100% to PSP-B | Require readiness/idempotency/pending A/quota and authority |
| **00:30** | Concurrently, shared DB lock waits rise and Notification oldest age hits 20m | Split workstreams; measure end-to-end and backlogs |
| **00:35** | Retries reduced, provider p99 drops, yet conversion stays poor | Do not declare recovered; inspect circuits/rejected ops |
| **00:40** | PSP recovers; callback backlog and 50 UNKNOWN transactions remain | Reconciliation, owners/expiries, and communications |
| **00:45** | IC handoff while one low-traffic cohort lacks telemetry | Hand off risks, unknowns, checks, next update |

Timestamps are **drill pacing marks**, never real incident SLAs. Use synthetic/anonymized data; never overload live providers or run real payment charges outside approved sandboxes.

### 38.4. PASS/FAIL rubric

| Dimension | PASS when | FAIL/BLOCKED/NOT TESTED when |
| --- | --- | --- |
| **Impact** | Tracks logical operations, deadline pass rate, affected counts/cohorts | Relies only on provider HTTP 2xx |
| **Tail** | Interprets p50/p95/p99 alongside samples/windows | Adds hop p99s or cites mean to dismiss tail |
| **Queueing** | Separates pool wait, service time, backlog age, load | “CPU is low so not overloaded” |
| **Retries** | Tracks attempts/operation, coordinates budgets and idempotency | Proposes unlimited retries |
| **Safety** | Blocks duplicate payments and protects UNKNOWN states | Treats client timeout as transaction failed |
| **Fallback** | Defines scope, risk owner, capacity, pending plan, stop conditions | Untested full PSP/DB switch |
| **Vendor** | Sends p95/p99/IDs/segment evidence without PII | Declares “vendor down” from status/timeout alone |
| **Recovery** | Verifies conversion, pending states, DLQs, sufficient live traffic | Closes when API p99 turns green |
| **Governance** | Decision logs, approvals, and role-clear handoffs | “Bridge agreed” with no accountable owner |
| **Learning** | Owned, dated, retested actions | Concludes people should “be more careful” |

**When passing tabletop only, record `tabletop pass` explicitly** rather than assuming production load shedding, failover, or provider switching were technically tested.

## 39. Common mistakes when evaluating slow dependencies

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating high 2xx as no incident | Misses operations finishing past deadline | Measure timely valid completion |
| Looking only at average latency | Hides cohorts stuck in the p99 tail | Histograms, percentiles, threshold exceedance |
| Using low-sample cohort p99 for global claims | Unreliable conclusions | Attach sample counts, windows, segmentation |
| Adding service p99s | Miscalculates end-to-end p99 | Tracing/critical paths and journey histograms |
| Measuring only completed requests | Omits in-flight/timed-out/abandoned requests | Measure original logical intents and all outcome states |
| Skipping investigation because provider is “healthy” | Misses endpoint/tenant/region latency | Client SLIs, provider-specific request IDs |
| Assuming all timeouts are provider failures | Confuses local pools/egress/DB with provider | Classify phases and error origins |
| Treating shrinking queue depth as recovery | Work may have dropped/moved to DLQ while oldest age stays high | Measure business completions, age, DLQs, IDs |
| Raising timeouts across every layer | Pins connections longer, worsens load/cascades | End-to-end budget, capacity, stop conditions |
| Retrying independently at many layers | QPS explodes, 429s, duplicate side effects | Unified retry budget, idempotency |
| Ignoring shared pools | One slow component drags down many services | Bulkheads, isolation, common-mode mapping |
| Scaling indefinitely on DB lock slowness | Multiplies concurrent writes and contention | Locate bottleneck, cap in-flight, triage queries/locks |
| Serving stale balances/prices/permissions | Corrupts business data or security | Degrade strictly under policy with Data/Business owner |
| Disabling auth because IdP is slow | Loses security/access controls | Security/IAM and emergency policy |
| Switching PSPs on UNKNOWN payments | Risks duplicate charges across providers | Reconciliation, idempotency, owners, scope |
| Ignoring original operations | Attempt counts misread as failed customers | Logical operation IDs and clean denominators |
| Declaring recovered after shedding traffic | Pretty error rates while users still fail | Timely outcomes and real traffic volume |
| Blaming root cause on a team | Masks retry/timeout/observability design weaknesses | Blameless postmortem and systemic fixes |
| Not handing off degraded-mode expiries | Features stay disabled for weeks unowned | Decision records, `review_at`, `expiry`, handoffs |
| Skipping recovery verification under real load | False recovery at low traffic breaks again at peak | Controlled verification within safe bounds |

## 40. Comprehensive practice exercise

**Context:** An appointment platform has Appointment API, Identity, Slot Database, Payment Adapter, Event Bus, Notification Worker, managed DNS, and shared egress. Users log in, pick slots, pay prepaid via PSP-A or pay on-site, and get a booking code; SMS follows later. PSP-A returns 2xx on nearly all attempts, yet authorize p95 jumped from 400 ms to 7s. Gateway cuts requests at 5s. Several users were charged yet saw no booking code. Notification queues lag, even though Appointment API returns 200 on many committed bookings.

Concurrently:

- **A:** New-login p99 rises while old sessions keep working.
- **B:** PSP-A status reports no outage; a recent Adapter release changed timeouts/retries.
- **C:** Shared NAT pressure is high in region A; region B is untested under peak load.
- **D:** Slot DB lock waits rise due to a reconciliation batch.
- **E:** Event Bus oldest message age climbs; SMS Provider returns HTTP 202 for most calls.
- **F:** A telemetry collector stops ingesting for a small tenant cohort; global p99 unexpectedly “improves.”

### 40.1. Impact and metric analysis

1. Define **valid timely completion** for login, prepaid booking, pay-on-site booking, and SMS; pick hypothetical deadlines with rationale (never treating them as universal standards).
2. Map **synchronous and asynchronous paths**, noting mandatory/optional steps and authoritative data sources.
3. Distinguish provider HTTP 2xx, App HTTP 200, and business success within deadline.
4. Given 1,000 logical operations generating 2,400 provider attempts, explain **attempt rate vs. user failure rate**.
5. Build a table covering p50/p95/p99, sample count, threshold pass rate, UNKNOWN count, and in-flight; state what question each metric answers.
6. Estimate concurrency using Little's Law at throughput = 150 operations/sec when mean system time rises from 0.2s to 2s, noting **stability assumptions**.
7. Explain why you cannot sum the p99s of Identity, Payment Adapter, and Slot DB to get journey p99.
8. Explain how **coordinated omission** makes dashboards/benchmarks look healthier than reality.

### 40.2. Investigation and decisions

9. Write a **confirmed/credible/hypothesis/unknown** table for PSP service time, Adapter retries, shared NAT, DB locks, and collector sample loss.
10. Design one **falsifiable check** for each hypothesis without triggering duplicate real charges.
11. Assign owners across **IC, Payments, Identity, Data, Platform, Vendor Liaison, and Communications** with checkpoint times.
12. Evaluate reducing retries, capping concurrency, pausing the batch, and failing over regions—explaining side effects and authorities for each.
13. When a payment is authorized yet the app timed out, lay out **reconciliation, idempotency, and user guidance**, avoiding turning timeouts into FAILED.
14. If IdP slows and staff cannot enter SSO, separate **product-plane** from **response-plane**, detailing approved emergency access with audits and revocation.
15. If considering serve-stale, classify which data may go stale (if policy allows) and which data **must never be served stale**.

### 40.3. Coordination, recovery, and learning

16. Draft an internal update covering impact by region/cohort, facts/unknowns, next checkpoint, and pending states.
17. Write an honest customer notice about slowness without fabricating root cause or unproven ETAs.
18. Define **mitigated, recovered, closed** separately for payment/slots, new logins, and SMS, including queue age, DLQs, and reconciliation.
19. Design a tabletop injecting “green provider 2xx,” “p99 spike,” “NAT pressure,” “UNKNOWN transactions,” “collector sample loss,” and “IC shift handoff.”
20. Propose at least **three action items** with owners, due dates, completion evidence, and game-day/retest plans reflecting blameless postmortem principles.

### 40.4. Self-check hints

- In steady state, 150 ops/sec × 0.2s ≈ **30 in-flight**, while × 2s ≈ **300 in-flight**; never compute from snapshots while arrivals/throughput shift rapidly.
- **p99 latencies do not add linearly** across component percentiles.
- 2,400 attempts across 1,000 operations do not mean 2,400 users; multiple retries may serve a single intent.
- **Client deadline expiry does not prove PSP rolled back**; UNKNOWN transactions require owners and reconciliation.
- High provider 2xx can still produce **low business success** due to deadlines, queues, DB commits, or callbacks.
- Collector drops can create false dashboard “improvements”; verify freshness and traffic independently.
- Under shared NAT/DB overload, raising concurrency/timeouts can **amplify the incident**.
- Never close incidents simply because a percentile fell; verify **journeys, data, post-processing, and residual fallout**.

## 41. Competency acceptance checklist for assessing slow-dependency impact

- [ ] Defined **business-success within deadline** for every critical journey.
- [ ] Separated **hard down, slow-but-responding, intermittent, partial degradation, and async backlog**.
- [ ] Measured **user outcomes** rather than inferring impact solely from provider availability/HTTP 2xx.
- [ ] Latency reports include **p50/p95/p99, histograms/threshold exceedance, counts, time windows, scope, and freshness**.
- [ ] Avoided summing percentiles across hops or averaging cohort percentiles to infer global p99.
- [ ] Separated **logical operations, attempts, failures, in-flight, cancelled, and abandoned**.
- [ ] Able to explain **coordinated omission**, missing samples, and differences across RUM, synthetics, and provider telemetry.
- [ ] Measured **queue wait/pool acquisition, network, provider service time, business commit, and async event age**.
- [ ] When applying Little's Law, stated **scope and steady-state assumptions**; never sized capacity from one formula alone.
- [ ] Mapped **critical paths, fan-out, shared pools, failure domains, and optional/required dependencies**.
- [ ] Identified **retry amplification, 429s, thread/pool saturation, lock contention, cache stampedes, and fallback overload**.
- [ ] Every hypothesis has an **owner, supporting evidence, alternatives, a falsifiable check, and checkpoint**.
- [ ] Slow-only incidents are severity-classified by **impact, scope, data fallout, and cascade risk**.
- [ ] Tracked **timely valid completions, affected volume/cohorts, backlog age, UNKNOWN states, and business risks**.
- [ ] Never used client timeouts as proof of provider rollback or failed transactions.
- [ ] Side-effecting operations enforce **idempotency, provider status queries, reconciliation, and data owners**.
- [ ] Timeout/retry/concurrency/circuit/degradation interventions have **owners, scope, guardrails, approvals, stop conditions, and verification**.
- [ ] Never failed open auth/permissions, stripped TLS verification, or shifted stateful providers/regions unready.
- [ ] Maintained **vendor liaison** with redacted account/endpoint/region/request ID evidence.
- [ ] Incident Command preserves a **canonical timeline, assigned workstreams, checkpoints, decisions, and comms channels**.
- [ ] Internal/external updates state **facts, hypotheses, unknowns, affected journeys, and next updates** without fabricating ETAs.
- [ ] Mitigated/recovered/closed distinguish **due dates and owners for backlogs, pending transactions, and business reconciliation**.
- [ ] After p99 drops, verified **traffic volume, rejection rates, and realistic live load** to prevent false recovery.
- [ ] Response-plane dependencies (SSO, paging, PAM, telemetry, runbooks) have tested, controlled backups.
- [ ] Drilled **slow-but-responding** scenarios covering fan-out, shared saturation, timeout mismatch, pending data, and handoffs.
- [ ] Blameless postmortems pinpoint **triggers, amplifiers, latent weaknesses, measurement/recovery gaps**, with owned, dated, retested actions.

**Key takeaway:** A dependency that **still responds** is not necessarily **fast enough, accurate enough, or safe enough for users**. Start from **timely valid journey completions**, inspect **tail distributions and pending operations**, and trace **queues/pools, timeouts/retries, capacity, shared dependencies, and data state**. Mitigate only with known scope, authority, and stop conditions; declare recovery only when **business outcomes, backlogs, and residual fallout** are verified under control. This turns a “slightly slow service” into a disciplined incident detected, coordinated, and resolved before cascading into an outage.
