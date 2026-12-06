# Setting Recovery Criteria Based on Impact and User Metrics

## Learning Objectives

After this lesson, learners can:

- Distinguish **impact mitigation**, **technical capacity restoration**, **business outcome recovery**, **backlog processing**, and **incident closure**; understand why these milestones may differ.
- Translate an impact description of "what users cannot do" into **measurable recovery conditions**: journey, cohort, user-facing service level indicator (*SLI*), threshold, observation window, data source, and safety conditions.
- Define the numerator/denominator of completion rates, calculate end-to-end latency, distinguish **HTTP success from business success**, and handle asynchronous tasks, pending cases, and unknown states.
- Establish a set of **recovery gates** for user outcomes, stability, backlog/queue age, dependencies, data integrity, and telemetry; avoid declaring recovery just because infrastructure graphs look "green."
- Organize recovery verification in Incident Command, assign approval roles, verify intervention effectiveness, communicate status clearly, and maintain post-recovery monitoring.
- Record findings in runbooks and blameless postmortems, and validate criteria through drills to strengthen **DEVOPS_INCIDENT_MANAGEMENT** capabilities.

## 1. The Core Question: What Can Users Do Again?

A checkout service might return 99.9% HTTP `202 Accepted` after a rollback, while most orders are still waiting in a message broker. API CPU, error rate, and readiness have returned to normal; however, customers **have not received order confirmations or final payment statuses**. If the Incident Commander declares "service recovered" based solely on 5xx errors, the team misses ongoing impact.

Recovery must be defined at the **boundary of user experience and business obligations**. For checkout: a user creates an order, and the system determines and displays the final status on time, without double-charging or losing orders. For search: valid queries return sufficiently fresh results within acceptable latency. For an invoicing service: the PDF must actually be accessible to the user, not merely logged as "job accepted."

In incident management, three distinct questions require three types of evidence:

1. **Has the impact stopped spreading?** Are new user operations still failing or exceeding deadlines?
2. **Has the system fulfilled remaining obligations?** Have backlogs, pending orders, operations with unknown outcomes, and inconsistent data been processed/reconciled?
3. **Is the state sustainable enough to confirm recovery?** Do SLIs meet thresholds over appropriate windows, across all critical cohorts, with reliable telemetry and safety guardrails?

> **Principle:** Recovery is not merely "the fix action has been executed." Recovery is **verified user outcomes** within the affected scope, plus handling remaining risks at a level permitted by incident policy.

## 2. Distinguishing Mitigation, Recovery, and Incident Closure

### 2.1. Milestones Do Not Necessarily Coincide

| State / Milestone | Meaning | Observable Signs | What Cannot Be Assumed Yet |
| --- | --- | --- | --- |
| **Active incident impact** | User journeys degraded beyond acceptable thresholds | Completion SLI drops, timeouts, business errors, rising pending count | A single root cause is not yet clear |
| **Mitigation applied** | A change intended to limit impact has taken effect | Retries drop, rollback is active, traffic is throttled/shifted | That it is fully successful or safe |
| **Recovering** | Indicators trending positively, but violations or backlogs remain | Successful throughput increases, backlog shrinks, new cohorts look healthier | Criteria to declare recovered are not yet met |
| **Technical capacity restored** | System can accept and process new work more reliably | p95/p99, errors, saturation, and pool wait return to suitable levels | Older transactions are complete or final states are consistent |
| **User-facing service recovered** | Agreed recovery conditions are verified | End-to-end SLI, cohorts, data integrity, and stability gates pass | All long-term action items are complete |
| **Incident closed** | Per policy, IC confirms status, communicates, and hands off remaining work | Decision log, owners, residual issues, monitoring | Postmortem is finished or zero risk remains |
| **Root remediation / prevention** | Contributing factors addressed and validated long-term | Design, tests, capacity, runbook, and alert improvements | Required condition to stop every active impact |

In some organizations, "resolved," "recovered," "mitigated," or "closed" have different operational definitions. **Use your approved internal conventions** and state the actual operational meaning of the status in incident notes; do not treat the labels in this table as a universal standard.

### 2.2. One Incident May Require Multiple Recovery Milestones

```mermaid
flowchart LR
    I[Impact begins] --> A[IC takes command]
    A --> M[Mitigation takes effect]
    M --> T[New transaction flow starts recovering]
    T --> B[Backlog and pending processed / reconciled]
    B --> V[Sufficient windows and verification conditions met]
    V --> R[IC confirms recovered]
    R --> C[Hand off monitoring and close incident per policy]
```

New traffic may become healthy before older transactions finish processing. Conversely, backend throughput may recover while customers on an older mobile version still cannot complete their journey. Both cases require **cohort-based and final-state checks**, not just host health checks.

## 3. Starting from Impact: Defining the Right Journey and Scope

### 3.1. Describe Impact Without Attaching Unverified Causes

A useful description:

> "Since approximately 14:06, in region A, a subset of customers using payment method M are creating orders without receiving a final status within 2 minutes; overdue pending orders are increasing. The gateway is still accepting requests, so the 5xx rate does not fully reflect the impact."

This description specifies **who**, **what they cannot do**, **since when**, **which scope**, **which time threshold**, and **the observability gap**. It avoids jumping to "caused by the database" or "caused by the new release."

### 3.2. Identify Affected Cohorts and Segments That Must Not Be Masked

| Grouping Dimension | Why It Matters | Examples |
| --- | --- | --- |
| Region / zone / POP | Infrastructure, routing, or dependency failures by region | Region A vs. region B |
| API route / journey | Another healthy API can make aggregate metrics look good | Checkout vs. catalog browsing |
| Payment method / provider | Different callbacks, webhooks, rate limits, or auth | Method M vs. N |
| Client / version / platform | Different configs, SDKs, retries, or compatibility | Older Android vs. newer web |
| Canary / stable | Checks whether an intervention or change is version-specific | Stable 80%, canary 20% |
| Customer tier / critical function | Detects impact on high-priority segments | Recurring orders, enterprise customers |
| Job type / size | Heavy jobs may get stuck even when light ones succeed | 100-page invoice vs. 1-page |

**Do not let global averages mask failing segments.** For example, if 90% of traffic in region B succeeds at 99.9% and 10% in region A succeeds at 80%, the weighted overall rate is still nearly 97.9%, yet region A is suffering severe impact. A global-only "recovery gate" can hide ongoing failures in smaller cohorts.

Cohorts must be assigned using attributes **independent of outcome**, rather than selecting "requests that succeeded" and computing a success rate. For multi-step user experiences, use a **logical operation ID** so retries are not counted as new transactions.

### 3.3. Explicitly State the Boundary of "Success"

Each journey should have a clear business success condition:

| Journey | True Business Success | Misleading Technical Signal |
| --- | --- | --- |
| Checkout | Order reaches a valid final state on time; monetary state verified and consistent | HTTP 202, `POST /checkout` 2xx, "event published" |
| Payment | Payment intent has a verified outcome without duplicate charges | Client receives 200 from payment adapter before webhook |
| Invoice generation | Valid PDF stored, accessible, and marked `READY` | Worker ACKs message, CPU drops |
| Login | User receives valid session/token and can access required services | Auth service returns 200 but downstream rejects |
| Search | Returns accurate, sufficiently fresh results within target latency | Endpoint returns 200 with empty results due to slow indexing |
| Notification delivery | Delivery milestone meets business contract, if measured | Queue consumer succeeds before provider accepts |

Not every system has complete business SLIs from the start. During an incident, if one is missing, the team should **document confidence levels and use safe verification sources** (ledger, audit, synthetic checks, or sampled reconciliation), then create an action item to add instrumentation.

## 4. Building Criteria with Explicit Formulas

### 4.1. Defining SLIs by Started Cohort and Final Outcome

For an asynchronous flow with a 2-minute confirmation deadline, an example definition:

- **Unit:** one valid **logical checkout**, without recounting HTTP retries.
- **Eligible set:** checkouts started within the time window that **have reached at least 2 minutes of age as of evaluation time**, excluding only categories pre-excluded by SLI policy.
- **On-time success:** operation reaches a verified successful business state at or before `start_time + 2 minutes`.
- **True failure:** operation verified as failing to meet the deadline, including late completions if the SLI specifically measures "on-time."
- **Unknown:** insufficient data to conclude; tracked separately, **never dropped from the denominator** merely to raise the success rate.

```text
On-time completion SLI
  = (Verified on-time successful logical operations)
    / (Total eligible logical operations mature for evaluation)

Example: 1,984 / 2,000 = 99.2%
```

This is an **on-time rate**, not "orders that eventually completed." An order completing after 5 minutes may represent a successfully processed business transaction later on, but it is **not** counted as on-time under a 2-minute SLI.

### 4.2. Which Thresholds Should Be Used?

In a mature organization, recovery thresholds typically reference:

- **Governed SLO/SLI:** e.g., at least 99% on-time checkout completion over the defined evaluation window.
- **Pre-incident baseline:** comparing the same cohort, time of day, load, version, and business conditions.
- **Severity policy and permitted degraded service levels:** distinguishing degraded-acceptable from recovered.
- **Non-negotiable safety boundaries:** no payment discrepancies, no data loss, no duplicate transactions.
- **Observability and maturity requirements:** sufficient data sources to conclude rather than relying on a transient chart.

**No fixed 99%, 5-minute, or 2-window rule applies universally to every service.** Thresholds in this lesson are training assumptions. In production, derive them from user objectives, operational rules, risk analysis, and approved policy.

### 4.3. Set at Least Two Categories of Conditions: Service and Safety

A reliable definition of recovered typically includes these **gates**:

| Gate | Question to Answer | Evidence or Source |
| --- | --- | --- |
| **User outcome** | Is the affected cohort completing journeys on time? | Mature cohort-based business SLI |
| **Coverage / scope** | Is any critical cohort/region/client still degraded? | Segment rates and sample counts |
| **Stability** | Do results hold across windows and representative load? | Trends over multiple appropriate windows |
| **Latency / tail** | Are p95/p99 or end-to-end deadlines acceptable? | Histograms / business states with sufficient samples |
| **Backlog** | Are ready/in-flight/oldest age and DLQ under control? | Broker metrics and ledger |
| **Data correctness** | Are there duplicate/missing payments or orders, wrong states, or unknown outcomes? | Audit, idempotency, and reconciliation |
| **Capacity / headroom** | When normal traffic returns, does the system have operational headroom? | RPS, saturation, pools, queues, autoscaler |
| **Telemetry quality** | Are measurement sources fresh, complete, and semantically accurate? | Heartbeats, scrape health, ingest lag, drop rate |
| **Operational ownership** | Who owns remaining obligations, update cadence, and reopen conditions? | Incident log, handoff, follow-up tickets |

A good technical gate does not necessarily require **every resource metric to return to its exact prior value**. CPU may remain elevated while user SLIs and capacity headroom are well-controlled; conversely, CPU may be low while business workflows remain stuck. Gates must measure what actually protects users.

## 5. Choosing Verification Windows Without Masking Impact

### 5.1. Short Windows, Long Windows, and Outcome Maturity

Different measurements serve different roles:

- **Early signals:** queue growth, successful throughput, errors, circuit-open states, pool wait. These indicate whether mitigation is helping or harming, but do not prove end-to-end recovery.
- **Mature outcome window:** operations started in a window that have passed the 2-minute or longer SLI deadline. Enables measuring on-time completion rate.
- **Stability window:** one or more consecutive windows without gate breaches. Provides evidence that recovery is not just a temporary rebound.
- **Post-recovery monitoring:** observing normal traffic, remaining backlog, and handed-off risks; ready to reopen if metrics degrade.

With a "final state within 2 minutes" SLI, at 14:40 **you cannot yet fully evaluate** orders started at 14:39–14:40. Evaluating the 14:30–14:40 cohort requires waiting until at least 14:42, plus necessary ingestion lag. If the reporting system marks `completed` via a 3-minute batch job, that delay must also be accounted for before declaring results.

### 5.2. Never Treat a Single Dashboard Point as Recovery

A 0% error snapshot at 14:23 could mean:

- Zero errors actually occurring.
- Zero requests in the selected window.
- A 5-minute average smoothing over an error burst.
- Missing numerator series or telemetry drop.
- Synchronous API healthy while the async processing queue remains slow.
- Traffic dropped sharply during the incident and capacity remains unproven.

Inspect **numerator, denominator, sample count, cohort, outcome maturity, data freshness, and trend**.

### 5.3. How Long Is Long Enough to Confirm Stability?

Avoid arbitrary minute counts for every scenario. Minimum duration should consider:

1. End-to-end business deadline, e.g., 2 minutes or 30 minutes.
2. Request frequency; a low-traffic route requires a longer window or justified synthetic checks.
3. Retry/backoff cycles, cache TTLs, queue drain, and reconciliation.
4. Rollout/config propagation, warm-up, and autoscaling times.
5. Telemetry lag, sampling, and dependency stability.
6. Whether the observation window represents **normal operating load**, not just heavily load-shed traffic.

A runbook might choose "two consecutive 10-minute cohort windows, each mature for the 2-minute deadline with complete telemetry" for a high-traffic service. This is a **service-agreed rule**, not a formula for low-traffic services or multi-hour journeys.

## 6. Controlling Pending Transactions, Backlog, and Unknown Outcomes

### 6.1. Two Streams Requiring Parallel Verification

Once mitigation takes effect, two streams run concurrently:

```mermaid
flowchart TD
    M[Mitigation takes effect] --> N[New operations]
    M --> O[Pre-mitigation backlog operations]
    N --> S{Completing on time and safely?}
    S -- Yes --> V[Measure cohort recovery]
    S -- No --> X[Ongoing impact / adjust mitigation]
    O --> P[Classify pending, late, failed, unknown]
    P --> R[Drain/reconcile per bounded runbook]
    R --> C[Verify final states / idempotency / owners]
    V --> G{All applicable recovery gates pass?}
    C --> G
    G -- Yes --> K[IC confirms recovered per policy]
    G -- No --> X
```

**Healthy new flow** is a strong indicator that new impact has stopped. **Legacy backlog** reflects unfulfilled obligations to previously affected users. A service may resume normal operations while still needing to resolve older customer transactions; the runbook must specify when "recovered with residual follow-up" is allowed versus when the incident must stay open.

### 6.2. Distinguishing Types of Remaining Work

| Type | What to Know | Appropriate Action |
| --- | --- | --- |
| **Ready backlog** | Unclaimed messages; oldest age and drain rate | Calculate drain capacity, throttle traffic, track progress |
| **In-flight / processing** | Running vs. stuck, timeouts/cancellations | Check heartbeats, worker progress, concurrency limits |
| **Retry / scheduled** | When retries fire, attempt counts, overload risk | Control retry budget and retry delays |
| **DLQ / poison messages** | Schema errors or unprocessable data | Classify and process per runbook; no blind bulk replay |
| **Late completed** | Eventually succeeded but past SLI deadline | Do not reclassify as on-time; check customer impact |
| **Unknown outcome** | Payment/order may have committed before response was lost | Reconcile via idempotency/ledger/provider contract |
| **Orphaned operations** | No final state or unlinked events | Assign investigation; verify data integrity |

**Queue depth reaching 0** does not prove completion: ready depth can drop because messages moved to DLQ or in-flight. **Broker ACK** does not necessarily equal business commit. To confirm recovery, reconcile against the final states of logical operations, especially where payments or critical data are involved.

### 6.3. Retry and Replay Risks During Recovery

In payment timeout scenarios, the provider may have **completed the transaction** even though the caller never received the response. Do not generate a new idempotency key or bulk-replay payment events just to "clear the backlog." Resolving backlogs requires:

- Clear ownership, authorization, and audit channels.
- Contract-compliant event/operation IDs and idempotency keys.
- Verifying actual status at trusted sources and checking side effects already applied.
- Testing on a small safe cohort, rate-limiting replays, and enforcing guardrails for duplicate charges and downstream capacity.
- Stop, rollback, or reconciliation mechanisms when discrepancies appear.
- A tracked list of unresolved operations with dedicated owners and resolution deadlines.

**A green dashboard must never come at the cost of lost funds or duplicate processing.**

## 7. Handling Missing Data and Evaluating Rates as Intervals

### 7.1. Unknown Outcomes Must Not "Vanish from the Denominator"

Suppose 2,000 eligible logical checkouts have matured:

- 1,984 are verified on-time completions.
- 12 are verified not-on-time (failed or completed late).
- 4 have unknown on-time status due to missing audit/ingestion data.

If the three groups are mutually exclusive and the denominator is reliable:

```text
Minimum on-time rate = 1,984 / 2,000 = 99.2%
Maximum on-time rate = (1,984 + 4) / 2,000 = 99.4%

Logical interval: [99.2%, 99.4%]
```

This is a **logical bound interval**, **not a statistical confidence interval**. If the recovery gate requires at least 99.0%, the lower bound of 99.2% satisfies the **rate gate** assuming an accurate denominator. However, the four unknowns still require reconciliation, and the **data safety gate** may not yet pass. If the target is 99.5%, even the optimistic bound of 99.4% fails, so recovery cannot be declared.

Do not compute **(1,984 / 1,996) ≈ 99.4%** and declare a pass by dropping the four unknowns unless formal SLI rules pre-exclude such operations based on criteria independent of outcome; dropping unknowns during data loss typically introduces bias.

### 7.2. What If the Denominator Is Also Uncertain?

The calculations above assume all 2,000 operations were completely captured by a trusted source. If the gateway, event collector, or database dropped records during overload, the denominator may be incomplete. In that case:

1. Cross-check ingress sources against business records, broker/ledger, and synthetic checks.
2. Distinguish retries, duplicate events, and logical operations.
3. Document uncertainty in **both numerator and denominator** instead of fabricating exact rates.
4. If evidence is insufficient to prove the gate, keep the status **"cannot confirm yet"** and apply controlled alternative verification.

Do not wait for perfect telemetry to protect users; equally, do not call incomplete data recovered just because error rows are missing from a table.

### 7.3. When Samples Are Small or Cohorts Are Rare

A rare payment method having 9/9 successful transactions in one window does not prove it is healthy under all loads. You can:

- Extend the observation window per SLO and business needs.
- Run safe, scoped/cost-bounded synthetic transactions if available.
- Monitor the same cohort across multiple representative load periods.
- Supplement with upstream/downstream signals, explicitly labeling them as **proxies** that do not fully replace user SLIs.

Do not impose a single universal minimum sample count without a risk model. If samples are insufficient, record "evidence insufficient" and define re-escalation conditions.

## 8. Template for a "Recovery Contract" in a Runbook

A good recovery contract **is defined before an incident whenever possible**, reducing subjective debate under stress. The following YAML is illustrative only, not a production configuration file:

```yaml
service: checkout
journey: "Create order -> confirm final status"
status_of_example: "TRAINING_ONLY"
affected_cohort:
  region: "region-A"
  payment_method: "M"
unit: "one valid logical checkout"
clock: "event time UTC; track ingest lag separately"
business_success:
  outcome: "Safely CONFIRMED, on time"
  deadline: "2 minutes from started_at"
  denominator: "started_at cohort mature for evaluation"
  exclude: "only pre-established policy SLI exclusions"
recovery_gates:
  business_sli:
    minimum_on_time_rate: "99.0%"
    windows: "2 consecutive 10-minute cohort windows"
    require_mature_outcomes: true
    data_quality: "verify denominator and track unknown separately"
  affected_segments:
    rule: "every critical segment meets defined thresholds"
  safety:
    duplicate_payments: "none newly detected, trusted audit source"
    unknown_outcomes: "all assigned owners and reconciliation workflow"
  backlog:
    rule: "oldest age and DLQ within approved bounds"
    legacy_pending: "must be resolved or handed off with owner"
  stability:
    rule: "sustained under representative load, no regression"
  telemetry:
    rule: "coverage/freshness sufficient for decision-making"
review:
  approver: "Incident Commander per policy"
  evidence: "business ledger, gateway, broker, metrics, logs"
  if_failed: "continue incident / rollback / re-escalate"
  after_recovered: "monitoring and residual work handoff"
```

Strings like `minimum_on_time_rate: "99.0%"` or "two 10-minute windows" **are training assumptions only**, not official module or company standards. In practice, define thresholds specific to each service and impact type; in particular, data safety gates may enforce **stricter** conditions than the SLI rate.

### 8.1. "Evidence – Source – Approver" Table

| Condition to Verify | Collector / Team | Minimum Source | Decision Maker |
| --- | --- | --- | --- |
| New journey success | Investigator / business SME | Ledger/SLI, denominator, and cohort | IC consolidates |
| Latency and availability | Observability SME | Metrics/traces for same region/route | IC consolidates |
| Backlog and final state | Operations + business data | Broker, DB state, DLQ, audit | IC with business owner |
| No dangerous duplicate/unknown payments | Payment SME | Idempotency/ledger/provider confirmation | IC per safety policy |
| No cross-region/segment spillover | Dependency SME | Region, version, canary/stable, shared dependencies | IC |
| Telemetry reliability | Observability on-call | Scrape/ingest/drop/coverage | IC with data owner |
| Post-incident handoff | Scribe and action owners | Incident log, tickets, runbook | IC / operational lead |

This defines **role separation**, not a replacement for organizational authorization policies. One person may hold multiple roles in a small team, but **who declares recovered** and **who owns unresolved transactions** must be named according to internal procedures.

## 9. Recovery Verification Process in Incident Command

### Step 1. Lock Down Impact and Scope When the Incident Begins

The Incident Commander records the affected journey description, estimated T0, severity per policy, and affected user/region/version/payment method groups. Where data is missing, record the uncertainty rather than inventing an overly precise figure.

### Step 2. Declare Grounded Interim Recovery Gates

Based on existing runbooks/SLOs, select end-to-end, safety, backlog, and data gates. If standard criteria do not exist, the IC and relevant SMEs must **log interim criteria in the incident log** with authorized approval; do not alter gates after viewing metrics just to "pass."

### Step 3. Verify Mitigation Has Truly Taken Effect

Record `T_decide`, `T_apply`, and `T_effective`: actions may include rollout/rollback, traffic shifting, backpressure, or capacity increases. A successful config command does not mean traffic is already using the new policy. Monitor guardrails immediately to detect adverse side effects.

### Step 4. Monitor Early Signals Without Calling Them Recovered

Compare new logical RPS, successful throughput, retries, pool wait, CPU, queue age, and 5xx. These signals show whether the system is **recovering** or **still degrading**, though business outcomes have maturity lag.

### Step 5. Measure Mature Cohorts Across Agreed Windows

For each window: verify numerator/denominator accuracy, representative sample size, missing outcomes, timestamps, and sampling. Compare against SLI thresholds, baselines, and appropriate control cohorts. **The same request must not appear multiple times due to retries.**

### Step 6. Inspect Critical Segments and Spillover Effects

Do not inspect only region-wide totals. Check payment methods, client versions, canary/stable, downstream regions, and low-traffic critical groups. If workload shifted due to load shedding or dropped traffic, watch out for false recovery.

### Step 7. Reconcile Backlog, Data, and Safety

Review pending, retry queue, in-flight, DLQ, unknown payment outcomes, and duplicate side effects. Any cases not immediately resolvable must have an **owner, risk level, scope, deadline, and customer support channel**. Some organizations allow closing an incident with controlled residual work; this is **not equivalent** to claiming all transactions succeeded.

### Step 8. Confirm Stability, Observability Quality, and Decide

After sufficient windows/conditions, the IC and SMEs confirm:

- User outcome gates pass.
- Data safety and backlog gates pass per policy.
- No regression in unchanged segments or shared dependencies.
- Measurement sources are fresh with adequate coverage, or trusted alternate verification is in place.
- Remaining unknowns and their owners are documented.

If any critical gate fails, status remains **recovering** or **degraded**—never lower thresholds just to close. If all pass, record **T_recovered** and supporting evidence.

### Step 9. Communicate, Run Post-Recovery Monitoring, and Hand Off

Notify customers/stakeholders appropriately, maintain monitoring for a reasonable period with reopen triggers if error rates or queue age rise again, and assign long-term follow-ups to named owners. Keep T0, T_mitigate, and T_recovered distinct in the postmortem so impact duration is not misreported.

```mermaid
flowchart TD
    A[User SLI degrades] --> B[IC locks impact and recovery gates]
    B --> C[Controlled mitigation]
    C --> D[Monitor early signals and risks]
    D --> E{Regression or data hazard?}
    E -- Yes --> R[Stop/rollback, adjust mitigation]
    R --> C
    E -- No --> F[Wait for mature cohorts and fresh telemetry]
    F --> G[Check business SLI and segments]
    G --> H[Reconcile pending, DLQ, unknown, data]
    H --> I{Stability, safety, and coverage gates met?}
    I -- No --> D
    I -- Yes --> J[IC confirms recovered and communicates]
    J --> K[Enhanced monitoring, handoff, postmortem]
```

## 10. Hypothetical Case Study: Checkouts Accepted but Not Confirmed on Time

> **All names, timestamps, thresholds, figures, and decisions in this section are hypothetical for training purposes.** Do not treat them as SLOs, severity policies, or recovery criteria for any real service.

### 10.1. Architecture and Impact

A checkout flow operates as follows:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Checkout API
    participant Q as Order Queue
    participant W as Order Worker
    participant P as Payment Provider
    participant D as Order DB
    U->>A: POST /checkout
    A->>D: Save PENDING operation
    A->>Q: Publish order.created
    A-->>U: HTTP 202 + tracking ID
    Q->>W: Deliver message
    W->>P: Verify payment/intent
    P-->>W: Verification result
    W->>D: Write CONFIRMED or other final state
    D-->>U: Status/notification when ready
```

Region A with payment method M is affected because workers slowed down during a hypothetical configuration change, creating a large backlog that kept delaying older orders. The gateway still returned `202` nearly normally. The chosen SLI is **logical checkouts confirmed on time within 2 minutes**, and the **example recovery gate** requires at least 99% across **two consecutive mature 10-minute cohorts**, zero duplicate payment risk, and controlled backlog.

### 10.2. Incident and Recovery Timeline

| Hypothetical Time | What Happened | What Can Be Stated? |
| --- | --- | --- |
| 13:40–13:50 | Baseline checkout completion ~99.5% | Comparison baseline |
| 14:00 | New worker configuration takes effect | Change event, not yet proven root cause |
| 14:06 | Pending count and queue age rise; on-time completion drops | T0 of user impact |
| 14:09 | Business SLI alert fires; IC takes command | T_detect |
| 14:13 | Investigation shows worker throughput below new orders and rising retries | Candidate mechanism under review |
| 14:18 | IC rolls back worker config and caps retries per runbook | Mitigation has two separately logged actions |
| 14:21 | New worker processing rate increases and pool wait drops | Technical recovery in progress |
| 14:20–14:30 | New cohort improves but many orders remain late | Not yet business recovered |
| 14:30–14:40 | First cohort exceeds 99% recovery gate | **One** window passed; stability not yet proven |
| 14:40–14:50 | Second cohort also exceeds recovery gate | Two windows met once outcomes mature |
| 14:53 | Backlog/unknowns reconciled and telemetry verified | Basis to propose recovered if all gates pass |
| 14:55 | IC confirms recovered, hands off controlled remaining tasks | T_recovered, per case's hypothetical policy |
| After 14:55 | Maintain monitoring and post-incident review | Prevent recurrence, handle follow-ups |

**Why not declare at 14:50?** Orders starting near 14:50 have confirmation deadlines up to 14:52, plus potential ingestion delay afterward. The 14:53 timestamp in this example accounts for the full 2 minutes plus verified ingestion lag. In a real incident, calculate based on the actual measurement system.

### 10.3. Data by Logical Checkout

Each row represents **2,000 eligible logical operations** started in the 10-minute window, evaluated **after the entire cohort has aged 2 minutes**. Outcome categories are mutually exclusive, and denominators are reconciled against the business order ledger:

| Cohort | Verified On-Time | Verified Late/Failed | Unknown Outcome | On-Time SLI Interval |
| --- | ---: | ---: | ---: | ---: |
| Baseline 13:40–13:50 | 1,990 | 8 | 2 | **99.5%–99.6%** |
| Incident 14:10–14:20 | 1,470 | 420 | 110 | **73.5%–79.0%** |
| Post-mitigation 14:20–14:30 | 1,810 | 150 | 40 | **90.5%–92.5%** |
| Recovery window 1: 14:30–14:40 | 1,984 | 12 | 4 | **99.2%–99.4%** |
| Recovery window 2: 14:40–14:50 | 1,986 | 12 | 2 | **99.3%–99.4%** |

SLI interval formula:

```text
Lower bound = confirmed_on_time / 2,000
Upper bound = (confirmed_on_time + unknown) / 2,000

Incident:
  Lower = 1,470 / 2,000 = 73.5%
  Upper = (1,470 + 110) / 2,000 = 79.0%

Recovery window 1:
  Lower = 1,984 / 2,000 = 99.2%
  Upper = (1,984 + 4) / 2,000 = 99.4%

Recovery window 2:
  Lower = 1,986 / 2,000 = 99.3%
  Upper = (1,986 + 2) / 2,000 = 99.4%
```

**Observation:** In this training case, the 99.0% rate gate passes in both windows using the **lower bound**, so there is no need to assume unknowns succeeded to clear the threshold. However, **data safety gates** and **backlog status** must still be verified separately. Unknowns are not absolved simply because the overall rate passed.

### 10.4. Recovery Is More Than One Rate

The team also inspects:

| Illustrative Gate | 14:23 | 14:53 | Significance |
| --- | --- | --- | --- |
| Cohort on-time completion >= 99% across two windows | Not met | Met per mature table | New user traffic recovered |
| Queue oldest ready age and throughput | Oldest age rising / unstable | Ready queue age falling, throughput sustainably exceeds arrivals | Queue coming under control |
| DLQ and error messages | Some unclassified messages | No abnormal growth; backlog has owners | Not hiding errors by moving work to DLQ |
| Unknown payment outcomes | Many still unclear | Every remaining transaction has owner, reconciliation, and safe procedure | Avoiding duplicate charges during cleanup |
| Duplicate payments / incorrect states | Insufficiently verified | Audit detects no new anomalies in checked scope | Correctness gate backed by trusted source |
| Other cohorts (e.g., region B, payment N) | Near baseline, still monitored | Stable, no spillover observed | Avoid fixing A by breaking B |
| Business and broker telemetry | Experiencing ingest lag | Freshness/coverage sufficient per rules | Measurements can be trusted |

These are **hypothetical qualitative states**: "falling" or "under control" must be defined with specific internal thresholds if put into a production runbook. Remaining unknowns **are not automatically safe**; in this case, the IC approved handoff only after the payment SME verified no duplicate payment actions occurred and each operation had a recorded owner and resolution deadline.

If organizational policy requires **zero unknowns** or **zero pending** before declaring recovered, the 14:55 milestone must be deferred until that condition is met. Never alter policy mid-incident to legitimize a result.

### 10.5. Common Pitfalls Leading to Premature Conclusions

**Mistake 1 – "HTTP 202 is 99.9%, recovered at 14:21."** HTTP 202 is only the ingestion phase. Cohort 14:20–14:30 reached only 90.5% lower bound—still failing the gate. Concluding at 14:21 is premature.

**Mistake 2 – "Backlog shrank, so old orders are fine."** Ready queue depth can fall because items moved to in-flight/DLQ or drain speed is still insufficient. Reconcile logical operations, late counts, and missing/duplicate events.

**Mistake 3 – "14:30–14:40 window passed, close immediately."** The example contract requires **two windows** and mature outcomes; you must also check unchanged cohorts and unknown transactions.

**Mistake 4 – "Rollback fixed every root cause."** Mitigation may be effective while deeper causes around retry budgets, schemas, autoscaling, alerts, or capacity still require postmortem review.

**Mistake 5 – "All unknowns succeeded since no errors appeared."** Missing data only means inability to conclude. Use the lower bound to evaluate the gate and process each unknown per business semantics.

### 10.6. Communication in the Hypothetical Case

**At 14:22 – Recovering:**

> Some orders in region A using payment method M were accepted but did not receive timely confirmation starting around 14:06. Following processing adjustments, completion rates are increasing and queue depth shows signs of decreasing. However, some transactions remain pending or have unknown outcomes; we have not confirmed full service recovery and are continuing reconciliation.

**At 14:43 – Verifying Recovery:**

> The transaction cohort from 14:30 to 14:40 met on-time completion criteria in verification checks, but the team is still monitoring the next window, pending backlog, and payment consistency. The system is not yet confirmed recovered against all criteria.

**At 14:55 – Confirming Recovery per Case Assumptions:**

> Recent verification windows for the affected checkout journey met service thresholds, and queues and dependencies are stable. Remaining transactions requiring reconciliation have assigned owners and dedicated processing workflows; no new payment discrepancies were detected within the checked scope. The Incident Commander confirms recovery per agreed criteria and continues enhanced monitoring.

Do not expose order IDs, payment references, personal data, or internal telemetry in public updates. Communication must match the **actual verified level of confidence at the time of the update**, without retroactively rewriting status history based on later findings.

## 11. Illustrative Data and Queries for Verification

This section illustrates measurement tooling and **does not create official SLIs on its own**. Metric/label names and database schemas are hypothetical; verify semantic correctness before using them in any real environment.

### 11.1. PromQL: Tracking Early Signals and Side Effects

HTTP 5xx rate by region and payment method—**technical signal only**:

```promql
sum by (region, payment_method) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, payment_method) (
    rate(http_server_requests_total{
      service="checkout-api", route="/checkout"
    }[5m])
  ),
  1e-6
)
```

If the 5xx series is absent, division may return **no series** instead of 0. Numerator and denominator must share the same scope and sampling; gateway 5xx can still miss failures occurring after API 202.

Queue age and backlog in the hypothetical system:

```promql
# Longest wait time of ready messages, in seconds
max by (region) (
  checkout_queue_oldest_ready_age_seconds{queue="order-events"}
)
```

```promql
# Ready jobs not yet picked up by consumers
sum by (region) (
  checkout_queue_ready_jobs{queue="order-events"}
)
```

Metric names are illustrative; "ready" excludes in-flight, scheduled, and DLQ items in many brokers. Check producer/consumer throughput and business state before using queue metrics as a gate.

Completion pace and ingress rate:

```promql
60 * sum by (region) (
  rate(checkout_operations_finalized_total{
    outcome="confirmed"
  }[5m])
)
```

```promql
60 * sum by (region) (
  rate(checkout_operations_started_total{
    kind="new_logical"
  }[5m])
)
```

If `finalized_total` emits multiple times per operation, **throughput may be double-counted**. If `started_total` counts retry requests, the denominator is no longer logical checkouts. Only use these counters to infer business success under a verified measurement contract.

### 11.2. Cohort Query from the Business Ledger

For asynchronous flows, the **official rate** should rely on logical operations grouped by **start time** and reconciled final outcomes. Illustrative SQL using PostgreSQL-style syntax, assuming table `checkout_operations` has one row per logical checkout:

```sql
-- Parameters: :start_utc, :end_utc, :as_of_utc
-- Ensure every operation in the window has aged at least 2 minutes.
SELECT
  COUNT(*) AS eligible_operations,
  COUNT(*) FILTER (
    WHERE final_state = 'CONFIRMED'
      AND confirmed_at IS NOT NULL
      AND confirmed_at <= started_at + INTERVAL '2 minutes'
  ) AS confirmed_on_time,
  COUNT(*) FILTER (
    WHERE outcome_audit_state = 'UNKNOWN'
  ) AS unknown_outcome
FROM checkout_operations
WHERE region = 'region-A'
  AND payment_method = 'M'
  AND started_at >= :start_utc
  AND started_at < :end_utc
  AND started_at <= :as_of_utc - INTERVAL '2 minutes';
```

**Critical constraint for this example:** `outcome_audit_state = 'UNKNOWN'` applies only when on-time status cannot be determined and **must not overlap** with `confirmed_on_time`. An order that is now CONFIRMED but finished late is **known late**, not unknown. For reconcilable counts, define states and data constraints so that **on-time, known not-on-time, and unknown** are mutually exclusive.

In production, queries must use **proper authorization**, parameterized queries, indexes, narrow windows, and trusted audit sources; avoid full scans of large tables while the system is degraded. If the ledger is eventually consistent or final states update later, document explicit cutoff timing and reconciliation rules.

### 11.3. Checking Freshness and Data Loss

```promql
# Example heartbeat emitted periodically by service instrumentation
absent_over_time(
  business_sli_source_heartbeat{
    service="checkout-ledger-exporter",
    region="region-A"
  }[10m]
)
```

A missing heartbeat may mean the measurement system failed or labels/targets changed, so do not automatically infer checkout stopped working. Beyond heartbeats, inspect exporter/collector drops, lag, sampling, and business outcome maturity timestamps. **If data is insufficient, the data quality gate fails**, even if ratio graphs look green.

## 12. Common Mistakes When Declaring Recovery

| Mistake | Why It Is Dangerous | Remedy |
| --- | --- | --- |
| Confirming recovered immediately after rollback/deploy completes | Change may not yet be effective or may not resolve the impact | Record T_effective, verify mechanism and user outcomes |
| Looking only at HTTP 2xx/5xx | Misses async workflows, client timeouts, pending states | Use end-to-end business SLIs |
| Using service-wide averages to mask a failing cohort | Smaller segments continue suffering severe impact | Check affected segments and denominators |
| Not waiting for outcomes to mature | Immature recent orders skew calculations | Use started_at cohorts and explicit cutoffs |
| Dropping unknowns from the denominator | Artificially inflates success rate | Use logical bounds and reconcile unknowns |
| Closing when ready queue = 0 | Work may have moved to in-flight, retry, or DLQ | Reconcile final states and event IDs |
| Treating healthy technical p95 as recovery | Users may still face delays from queues or downstream steps | Measure end-to-end and business tail latency |
| Declaring stability when traffic was reduced | Capacity under normal load remains unproven | Observe representative load, headroom, and served segments |
| Skipping integrity checks | Retries/replays can duplicate payments or orders | Enforce idempotency, payment reconciliation, and audits |
| Interpreting no-data metrics as zero errors | Measurement source dropped during outage | Check coverage, heartbeats, and ingest lag |
| Changing recovery gates after viewing numbers | Manufactures "success" by moving the goalposts | Lock/approve gates upfront and log any changes |
| Leaving backlog without an owner | Older transactions get dropped once the team disbands | Hand off residual work with owners, deadlines, and reopen triggers |

## 13. Communication, Confidence Levels, and Incident Status

### 13.1. Phrasing Status Accurately by Actual State

| Status | Accurate Phrasing |
| --- | --- |
| **Investigating** | "Impact has been confirmed; the team is determining scope and mechanism." |
| **Mitigating** | "An intervention to reduce impact has started; final effectiveness is not yet confirmed." |
| **Recovering** | "Technical indicators and new outcomes are improving; required thresholds/windows are not yet met." |
| **Recovered** | "Agreed recovery criteria are met using verified sources; remaining work has been handed off with owners." |
| **Monitoring** | "Service meets criteria; continuing to monitor for recurrence per plan." |

Some organizations merge or reorder statuses; messages must convey **the actual operational meaning and recovery level**, not merely UI status labels.

### 13.2. What Every Update Should Answer

- **Impact:** Which journeys, which user groups, and what verified level of impact.
- **Actions taken:** Which intervention took effect, when, and under what guardrails.
- **Recovery signs:** SLI, throughput, backlog, latency, and data state.
- **What remains:** Pending, unknown outcomes, unrecovered cohorts, or insufficient telemetry quality.
- **Next steps:** Next verification criteria, owners, and scheduled update time per policy.

Avoid statements like "all data is safe" after checking only HTTP dashboards, or "definitive root cause found" when you only know rollback helped. Public updates should never expose transaction IDs, trace IDs, or sensitive data.

## 14. Blameless Postmortems and Runbook Improvements

Recovery criteria are part of **incident evidence**, not just a chat status update. A postmortem should answer:

1. Why did users continue experiencing impact even though the gateway/API reported healthy?
2. What gaps existed between **T_mitigate**, **T_technical_restored**, **T_business_recovered**, and **T_close**?
3. Were recovery gates predefined and aligned with real user experience?
4. Were any cohorts, pending jobs, or unknowns missed? Why?
5. Did telemetry/SLIs capture the right numerator, denominator, end-to-end latency, and sufficient windows?
6. Which mitigation mechanisms truly worked, and what remained unproven?
7. Which runbooks, alerts, access controls, and drills need improvement?

### 14.1. Recovery Review Template

```text
Incident / severity / user journey:
T0, T_detect, T_mitigate, T_technical_restored:
T_business_recovered, T_close:
Affected cohorts, baseline, accepted SLO/SLI:
Recovery gates and approvers:
Numerator, denominator, maturity window, measurement sources:
Interventions and effective timestamps:
Pending, in-flight, retry, DLQ, and unknown data:
Idempotency, correctness, and backlog verification:
Unmet recovery gates / missing data:
Residual impact, owner, deadline, and re-escalation:
Discrepancy between dashboard perception and user state:
Action items for SLIs, runbooks, alerts, tests, and game days:
```

This is a text template for incident tooling, not a mandatory file format. The goal is to **describe system behavior and decisions in context**, not blame an individual for "closing the incident too early." Ask why processes and tools allowed concluding from 5xx alone, why pending/unknown gates were missing, and how to design stronger safeguards.

### 14.2. From Incident Findings to Verifiable Actions

| Finding | Improvement Action | Verification Method |
| --- | --- | --- |
| API 202 green while orders pending | Cohort-based on-time business completion SLI and alert | Drill stopping worker after publish; verify alert fires |
| Incident closed before backlog drained | Dual-track runbook for new operations and legacy pending | Game day draining backlog and reconciling final outcomes |
| Unclear recovery thresholds | Pre-approved per-journey gate contracts | Runbook review against SLO/error budget and owners |
| Sampling lost data in failing cohort | Coverage/heartbeat/ingest lag alerts + independent business source | Drill dropping collector; verify impact remains measurable |
| Payment unknown after timeout | Idempotency/ledger reconciliation and follow-up ownership | Test timeout-after-commit ensuring no duplicate charge |
| Canaries healthy while legacy group fails | Critical-segment recovery gates and deployment guardrails | Canary test with an isolated failing group hidden in total |
| Mitigation improved p95 but raised 503s | Track success, fail-fast, rejected load, and user outcomes | Controlled overload fault injection |
| Missing stability window | Mature windows and explicit reopen criteria | Game day simulating brief recovery followed by relapse |

### 14.3. Practicing Recovery Criteria in Drills

A safe game day can simulate this workflow:

1. API accepts requests normally, worker is intentionally slowed, broker backlog grows.
2. Team initially views only HTTP metrics, then receives user-facing SLI reports.
3. Incident Commander writes recovery gates covering logical operations, deadlines, and backlog.
4. A fix speeds up the worker; require the team to distinguish **recovering** from **recovered**.
5. Make the first cohort pass the SLI while the second still fails to test "stability across sufficient windows."
6. Introduce several unknown results and one DLQ message to practice reconciliation without arbitrary replays.
7. Confirm recovery only when gates pass per policy, record residual work, and communicate appropriately.
8. Evaluate detection time, metric quality, and decision-making; update runbooks.

Conduct drills in staging/sandbox or **explicitly authorized production scopes with guardrails**. Never generate real payments, corrupt customer data, or use an active production outage as a risky testbed.

## 15. On-Call Recovery Verification Checklist

- [ ] Defined the **user journey** and business success condition, not just HTTP codes.
- [ ] Identified all affected regions/routes/payment methods/client versions/cohorts.
- [ ] Recorded T0, T_detect, T_mitigate, T_effective, T_recovered, and appropriate time sources.
- [ ] Recovery gates agreed/approved upfront, never altered post-hoc just to "pass."
- [ ] Numerator/denominator count **logical operations**, without counting HTTP retries as new users.
- [ ] Cohorts and observation windows have **matured for outcomes** and telemetry has fully ingested.
- [ ] Inspected counts, denominators, latency/tail, missingness, and thresholds for every critical segment.
- [ ] Evaluated **unknown** states using logical bounds and reconciliation workflows.
- [ ] Verified both **new operations** and **legacy pending/backlog** streams.
- [ ] Queue ready/in-flight/retry/DLQ and final states pose no hidden risks.
- [ ] Payment, order, and data operations have idempotency guardrails with no duplicate errors.
- [ ] Evidence confirms capacity/headroom once traffic returns to representative levels.
- [ ] Telemetry coverage/freshness is trustworthy enough to support conclusions.
- [ ] Observed sufficient stability windows and checked for no regressions in other cohorts.
- [ ] Every residual work item has an explicit **owner, deadline, risk level, and reopen trigger**.
- [ ] IC recorded the recovery decision, evidence, approver, and appropriate communications.
- [ ] Handed off post-recovery monitoring and action items for postmortem/runbooks.

## 16. Self-Check Exercises and Suggested Answers

**Exercise 1 – HTTP healthy, business unhealthy.** Checkout API shows 99.9% HTTP 202, yet only 82% of orders receive on-time confirmation. Is it recovered?

**Hint:** No, if the recovery gate requires checkout on-time completion higher than 82%. HTTP 202 only reflects ingestion; measure logical operations, final states, and pending counts.

**Exercise 2 – Immature cohort.** The SLI is completion within 2 minutes. At 15:00, can you fully evaluate the 14:50–15:00 cohort?

**Hint:** No. Operations started near 15:00 have deadlines up to ~15:02; wait for event deadlines and ingestion lag before finalizing rates.

**Exercise 3 – SLI interval.** Out of 2,000 checkouts, 1,984 are verified on-time, 12 are known late, and 4 are unknown. Calculate the logical bounds.

**Hint:** Lower = 1,984 / 2,000 = **99.2%**; upper = 1,988 / 2,000 = **99.4%**. These are logical bounds, not a confidence interval. Unknowns still require separate handling.

**Exercise 4 – One good window.** Runbook requires two consecutive 10-minute windows passing the threshold; the first cohort hit 99.2%, and the second is not yet mature. Can recovery be declared?

**Hint:** No. Status is recovering; two mature windows and all other gates must pass. If conditions worsen, resume mitigation.

**Exercise 5 – Aggregate masking a failing group.** 90% of region B operations succeed at 99.9%, and 10% in region A succeed at 80%. Roughly what is the overall rate, and why is it insufficient to confirm?

**Hint:** `0.9 × 99.9% + 0.1 × 80% = 97.91%`. Even if the aggregate nears an organization's threshold, region A remains heavily degraded; gates must evaluate the affected segment.

**Exercise 6 – Ready queue = 0.** After rollback, `queue_ready` is 0, while `in_flight=200` and `DLQ=60`. Is there enough evidence to conclude all orders finished?

**Hint:** No. Ready is only one slice of broker state; check in-flight, DLQ, retries, logical operation statuses, and reconcile.

**Exercise 7 – Switching to fail-fast.** A circuit breaker drops p95 from 4 seconds to 100 ms while 503 errors jump from 1% to 15%. Is this recovery?

**Hint:** It may be a blast-radius containment measure, not full recovery. User SLIs and successful operation counts may be worse; check outcomes and capacity/guardrails.

**Exercise 8 – Unreliable denominator.** The collector dropped some `checkout_started` events during the incident. Can dashboard `completed / started` be used to confirm recovery?

**Hint:** Not yet. A missing denominator biases the rate. Use audit/ledger sources, cross-check ingress, and verify logical operation definitions; mark the gate "insufficient evidence" if unverifiable.

**Exercise 9 – Payment timeout after commit.** The payment adapter timed out, meaning the provider may have charged. Someone proposes resending payment with a new key to "clear the backlog." What is the right decision?

**Hint:** Do not issue a new operation with side effects while outcome is unknown. Reconcile provider/ledger status, preserve the idempotency contract, and require an owned, bounded runbook if retries are permitted.

**Exercise 10 – Rate passes, unknowns remain.** Two consecutive cohorts pass with lower bounds of 99.2% and 99.3%, but 6 payment outcomes remain unknown. Can it be marked recovered?

**Hint:** The rate gate may pass, while the **safety gate** remains open. The decision depends on policy: some require zero unknowns, while others allow handoff once duplicate charge risk is ruled out and every case has an owner/workflow. Document explicitly—never assume a pass.

**Exercise 11 – Abnormal traffic.** After shedding 90% of load, errors are near 0 and CPU is 10%. Does this prove recovery under normal load?

**Hint:** No. It may simply reflect low offered load. Verify representative workload safely, check headroom, and avoid risky load tests on a degraded production environment.

**Exercise 12 – Choosing T_recovered.** Fix applied at 14:18, throughput rose at 14:21, second window ended at 14:50 before outcomes matured, and the IC signed off at 14:55 after checks. What should T_recovered be in this example?

**Hint:** **14:55**, matching the verified decision and criteria—not 14:18 or 14:21. An earlier technical restoration timestamp may be recorded separately if policy requires.

---

**Key Takeaway:** **Setting recovery criteria based on impact and user metrics** means deciding "recovered" from **on-time, safe completion of business journeys**, not from a fix action, HTTP 2xx codes, or CPU charts. Recovery gates must specify **cohorts, numerators/denominators, thresholds, mature windows, stability, backlog, data integrity, and telemetry reliability**. The Incident Commander verifies evidence and coordinates communication, while remaining backlog must be resolved or handed off under control. Distinguishing mitigation, technical restoration, user recovery, and incident closure is central to effective runbooks, drills, and blameless postmortems.
