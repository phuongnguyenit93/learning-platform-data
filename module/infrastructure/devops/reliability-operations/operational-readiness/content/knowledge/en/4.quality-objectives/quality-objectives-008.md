# Defining Measurement Sources, Measurement Boundaries, and Objective Owners

A quality objective such as "the service must be 99.9% available" is meaningful only when everyone knows which data produces that ratio, which requests enter the denominator, what timeframe is measured, and who is accountable when results drift off target. If the engineering dashboard reports passing while the API gateway report shows failing, the organization needs to know whether the two sources measure different scopes or one source is wrong.

In the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, quality objectives form the basis for assessing whether a service meets user expectations and can be operated safely. Defining measurement sources, measurement boundaries, and objective owners makes SLIs/SLOs verifiable, alerts actionable, and Operational Readiness Review (ORR) decisions grounded in consistent evidence.

An objective is manageable only when three pieces align:

1. **Measurement source:** where data comes from, how it is generated and processed, and whether it accurately reflects user behavior.
2. **Measurement boundaries:** which subjects, events, conditions, time windows, and calculation rules lie inside the measurement.
3. **Owner:** who is accountable for the objective's meaning, data quality, monitoring results, and taking action when the objective is missed.

## 1. From Quality Expectations to Measurable Indicators

Before picking tools or writing dashboard queries, identify what users need from the service. A system with low CPU utilization where users cannot finish checkout is still a poor-quality service. Conversely, a component with higher-than-expected latency may not affect users if it sits off the critical path and absorbs load adequately.

Start with these questions:

- What job are users trying to complete?
- When do they consider an operation successful?
- Failure or slowness at which step causes significant impact?
- What quality level fits user needs, criticality, and operational cost?
- Which data lets us observe outcomes without distorting experience or violating privacy?

For example, with a checkout service, "the API returns HTTP 200" does not necessarily mean a valid order was created and paid. The right indicator may need to verify transaction completion at the business level while also measuring how long buyers wait. For a queue worker, the duration from message receipt until the outcome is ready can matter far more than HTTP response times.

### Distinguishing Quality, SLI, SLO, and SLA

- **Quality attribute** describes what must be achieved, such as availability, latency, accuracy, throughput, or data durability.
- **SLI (Service Level Indicator)** is a quantitative indicator of one aspect of service quality, calculated per a specific definition and scope.
- **SLO (Service Level Objective)** is an internal target set for an SLI over an evaluation window, such as a minimum success rate over 30 days.
- **SLA (Service Level Agreement)** is a service commitment with customers or stakeholders, potentially with contractual clauses and remedies. SLAs may rely on SLIs/SLOs, yet should not be assumed identical to internal targets.

A strong SLI clearly defines its numerator, denominator or aggregation method, data source, missing-data rules, scope, and units. A strong SLO adds a target, time window, owner, and actions taken when results diverge from target.

## 2. Selecting Measurement Sources Suited to What You Need to Know

No single data source fits every SLI. A measurement source must sit close enough to the observed behavior to answer the right question accurately, while providing the required quality, coverage, and reliability.

### 2.1. Common Categories of Measurement Sources

| Measurement Source | What It Reflects Well | Key Considerations |
|---|---|---|
| Application instrumentation | Business outcomes, typed errors, internal processing durations, dependency states | Code may miss branches, drift alongside app changes, or prematurely record success before business completion |
| API gateway, load balancer, or ingress | Request rate arriving at service, response codes, edge latency | May not see final business outcome; must handle retries, health checks, and non-user traffic |
| Client or browser telemetry | Real user experience, page load times, UI errors, device/network differences | Affected by sampling, telemetry blockers, client versions, and personal data; requires privacy-aware design |
| Synthetic monitoring | Reachability and completion of test journeys from designated vantage points | Represents only configured scripts, accounts, locations, and intervals; does not replace real traffic |
| Business systems or ledgers | Final states like created orders, confirmed payments, or recorded transactions | Can be delayed, asynchronous, or hard to correlate to original requests; must handle pending transactions and reconciliation |
| Queues and workers | Backlogs, message age, processing rates, wait times, processing errors | Point-in-time queue depth fails to capture message age or completion speed |
| Infrastructure and platform | CPU, memory, connections, storage, quotas, node and region health | Helps explain root causes and forecast capacity, but usually insufficient to measure user experience |
| Support systems and customer feedback | Complaints, user-reported bugs, impact scope, and experience trends | Incomplete data, dependent on categorization, and delayed; supplement telemetry rather than using alone |

### 2.2. Choosing Sources by Question and Service Boundary

Locate the point that users or dependent systems treat as the final outcome. For synchronous requests, gateway or application boundaries may suffice if responses reflect what users actually receive. For asynchronous workflows, a "request accepted" response proves only receipt; processing duration and final completion must also be measured.

Examples:

- Measuring search request success rate: gateway sources can work if response codes and errors are categorized accurately.
- Measuring order completion rate: requires a business source confirming order status, potentially paired with traces or correlation IDs for investigation.
- Measuring checkout page latency: client-side data can reflect user experience better than internal API processing time.
- Measuring message processing time: requires receipt and completion timestamps at workers or event stores, plus retry-handling rules.

A single measurement setup may span multiple layers. For example, a transaction success SLI takes final outcomes from the ordering ledger while application traces and metrics diagnose root causes. Clearly distinguish the authoritative source determining SLI values from diagnostic sources; otherwise dashboards can inadvertently turn into competing definitions.

### 2.3. Criteria for Evaluating Data Sources

Before adopting a source as the basis for an SLO, check:

- **Relevance:** does the data directly measure what users or service owners care about?
- **Coverage:** does the source capture every request, transaction, or user group in scope? If sampled, are sampling rates and error margins well understood?
- **Accuracy:** are success, failure, timeout, cancellation, and retry events categorized consistently?
- **Consistency:** do all application versions, deployment regions, and components emit identical formats and semantics?
- **Data latency:** how quickly does data appear, and is it fast enough for alerting and decision-making?
- **Traceability:** can anomalies be linked to requests, versions, regions, or dependencies without exposing sensitive data?
- **Durability and accessibility:** do pipelines, storage, and permissions support evaluation across the full time window?
- **Cost and overhead:** are collection, storage, and query volumes reasonable; does instrumentation add undue load or cost?

Measurement sources are themselves production systems. If the telemetry pipeline fails, the organization loses the ability to prove SLO compliance even while the service keeps running. Monitor pipeline lag, drop rates, exporters, collectors, and storage backends. When a measurement source becomes unreliable, surface data status explicitly rather than assuming the service meets targets.

## 3. Defining Measurement Boundaries Before Calculating SLIs

Measurement boundaries determine what counts and what stays out of scope. Two teams can query the same metric yet report different numbers because one includes all requests while the other excludes health checks or internal traffic. Without explicit boundaries, SLO figures cannot be compared or audited.

An SLI definition should clarify at least the following parts.

### 3.1. Subject and Service Scope

State explicitly which service, endpoint, business journey, tenant, region, environment, and version is measured. If an SLO applies only to the order-creation API, do not give it a generic name like "checkout availability" without specifying the exact API or flow.

Scope must answer:

- Does it measure production only, or include staging and test environments?
- Does it cover all regions or a single region? If one region goes down, how is the service-wide result computed?
- Does it cover all tenants or a subset of customers? Are service tiers distinguished?
- Are older versions included during active rollouts?
- Are internal traffic, bots, health checks, synthetic probes, and administrative requests included?

If an SLO is committed at the service level, excluding a failing region or customer tier can mask poor experience. Any scope exclusion must have a clear rationale, mutual agreement, and accurate communication to SLO consumers.

### 3.2. Defining Eligible Events and Good Outcomes

For ratio-based SLIs, define the denominator and numerator clearly. The denominator is the set of eligible events to measure; the numerator is the subset meeting good conditions.

Example for request-based availability:

\[
SLI_{availability}=\frac{\text{successful valid requests}}{\text{total valid requests}}
\]

"Successful request" must be defined per business semantics and API contracts. It may require a valid response, completion within time limits, and absence of business errors. Do not assume every HTTP 2xx is a success if responses can carry rejection outcomes or incomplete states.

For ratio-based latency SLIs:

\[
SLI_{latency}=\frac{\text{valid requests completed within threshold } T}{\text{total valid requests}}
\]

Definitions must state measurement start and end points—for instance, from gateway receipt until response transmission, or from user action until business results render. These two measurements capture different parts of the journey.

### 3.3. Rules for Errors, Timeouts, Retries, and Cancellations

These cases frequently alter the denominator:

- **Timeouts:** if users do not receive results within the defined limit, the event generally counts as bad for the corresponding experience SLI, even if the backend finishes later.
- **Retries:** decide whether to measure each attempt or a single logical user operation. If an operation succeeds only on its third attempt, counting only the final attempt hides slow experience and extra load.
- **Duplicate requests:** distinguish technical retries from independent operations to avoid double-counting or omissions.
- **User cancellations:** specify when cancellation is a valid outcome versus a symptom of timeouts or errors. Never automatically drop all cancellations from the denominator.
- **Client or network failures:** if the SLO measures user experience, decide whether failures before requests reach servers are included. Gateway-only sources may miss them.
- **Dependency errors:** if a dependency prevents the service from completing a business flow, that failure still affects overall service experience even if root cause lies outside the application team.
- **Test traffic and health checks:** exclude only when explicitly stated in the SLI definition and when exclusions do not mask real traffic.

Rules must remain consistent across versions. When altering event classification logic, record the timestamp, impact on data series, and effect on before/after SLO comparisons.

### 3.4. Time Windows and Aggregation Methods

SLOs must state their evaluation window: e.g., trailing 7 days, 28 days, or 30 days. Short windows surface changes fast yet fluctuate more; long windows smooth volatility yet can dilute brief degradations. Windows must suit governance goals and organizational response speed.

Beyond window length, define:

- Time zones or timestamp conventions, typically normalizing stored timestamps to UTC.
- Handling of window boundaries, late-arriving data, and post-processing events.
- Aggregation dimensions: by request, transaction, user, tenant, or region.
- Rolling vs. calendar windows, and when reports are finalized.
- Minimum denominator size required to publish ratios; how to display ultra-low traffic intervals.
- Rules for no-data intervals: missing data must never automatically count as 100% success.

Never average per-minute percentages when request volume varies each minute. A minute with 10 requests and a minute with 10,000 requests should not carry equal weight across a window. Aggregate numerators and denominators properly before dividing, or use the aggregation method defined for that SLI type.

### 3.5. Thresholds, Units, and Statistics

Every measurement must specify units and precision: milliseconds vs. seconds, bytes vs. MiB, transaction counts vs. percentages. For latency, specify average, percentiles, or ratio of requests below a threshold. Averages hide distribution tails; p95 or p99 reveal slower experiences yet fluctuate on small samples.

Histograms generally suit aggregating latency across multiple instances because they preserve bucket distributions. Averaging per-instance p99 values yields inaccurate service-wide results. For an SLO like "99% of requests finish under 300 ms," count requests in qualifying buckets divided by total eligible requests, provided histogram resolution and bucket boundaries fit.

Thresholds should derive from user needs, business behavior, technical capability, and cost to achieve—not merely because monitoring tools ship a default threshold. State whether boundary equality is inclusive or exclusive, and how invalid values (negative, null, skewed timestamps) are handled.

## 4. Setting Meaningful Targets and Error Budgets

Once SLIs and measurement boundaries are clear, the team chooses SLO levels. Targets must balance user expectations, service criticality, current capability, redundancy cost, and support capacity. Overly low SLOs fail to protect user experience; overly high SLOs drive heavy costs or leave teams no room to ship changes.

One practical starting point is inspecting representative production data, determining baseline quality, and reviewing past user-impacting incidents. Compare those findings against business needs to establish verifiable targets. Current baselines do not automatically become committed targets; they are simply an input.

### Example Error Budget

Suppose a service has a 99.9% availability SLO over a 30-day window, using valid requests as the denominator. The allowed miss rate is 0.1%, giving an error budget equal to 0.001 times eligible requests in that window.

If 10,000,000 valid requests occur over 30 days, the request-based error budget is:

\[
10.000.000 \times (1-0,999)=10.000\text{ requests}
\]

This is an arithmetic illustration of the concept. Practical application depends on the SLI definition, window, failure severity, and organizational error budget policy. A total outage affecting all customers for several minutes can be far worse than scattered minor errors totaling the same failed request count.

Error budgets bring quality into release decisions. When budgets burn rapidly, teams can hold off on high-risk changes, focus on root causes, expand testing, or add capacity. Define upfront who monitors the budget, which thresholds trigger actions, and who holds authority to grant exceptions.

## 5. Identifying Objective Owners and Data Accountability

A quality objective should never belong vaguely to "the whole team." Distinguish who holds ultimate accountability for the objective, who maintains measurement pipelines, and who executes technical interventions.

### 5.1. Ownership Layers

| Ownership Role | Primary Responsibilities | Example Deliverables |
|---|---|---|
| **Service Owner / SLO Owner** | Ultimately accountable for the meaning, scope, target level, and review of the service's SLOs | Agreed SLI/SLO definitions, decisions when objectives are missed |
| **Product Owner or Business Representative** | Confirms critical journeys, user impact, and required quality levels | Experience requirements, business priorities, business impact decisions |
| **Application Owner / Development** | Maintains instrumentation and business logic required to measure application outcomes | Business metrics, outcome classifications, traces, and instrumentation tests |
| **Observability / Platform Owner** | Maintains telemetry pipelines, backends, platform dashboards, and collection quality | Pipeline latency, drop rates, query availability, and storage retention |
| **Operations / SRE** | Monitors SLOs, alerts, error budgets, and coordinates incident response | Operational dashboards, alerts, trend reports, and remediation actions |
| **Data Owner or Security** | Defines access rules, protection, retention, and usage policies for measurement data | Data policies, access controls, retention periods, and sensitive-data safeguards |

In smaller teams, one person may wear multiple hats. Even then, records must specify which responsibilities that person holds and who backs them up when away. Owning an SLO does not require building the entire telemetry pipeline personally, but it requires ensuring someone owns each piece and final numbers are reliable.

### 5.2. Separating Target Accountability from Source Accountability

The Service Owner is accountable for answering "does this objective reflect what the service must deliver?". The Application Owner is accountable for ensuring the app emits events with accurate semantics. The Platform Owner is accountable for telemetry ingestion and storage. Operations is accountable for monitoring and triggering agreed responses. Product helps define necessary quality from the user's perspective.

For example, if the transaction success SLI drops because the application emits `success` prematurely, the Application Owner fixes instrumentation or business logic. If events never reach the backend because collectors drop data, the Platform Owner fixes the pipeline. If data is accurate yet alerts fail to reach on-call responders, Operations fixes alert routing or on-call procedures. The Service Owner coordinates across parties and determines how objectives or readiness status update once gaps close.

### 5.3. Reference Responsibility Matrix

| Activity | Product | Service Owner | Development | Platform | Operations | Security/Data |
|---|---:|---:|---:|---:|---:|---:|
| Identify journeys and user impact | A/R | C | C | I | C | C |
| Approve service SLI/SLO definitions | C | A | R | C | R | C |
| Instrument business outcomes | I | C | A/R | C | C | C |
| Maintain shared telemetry pipelines | I | C | C | A/R | C | C |
| SLO dashboards and alerts | I | C | R | R | A | I |
| Review error budgets and operational actions | C | A | R | C | R | I |
| Telemetry data access and retention policies | I | C | R | R | C | A |
| Review SLOs after major changes | C | A | R | R | R | C |

This matrix is a reference starting point and should be adapted to the organization. Every activity needs a clear Accountable (`A`) party. If roles or authorities differ in practice, update the matrix before using it for handover.

## 6. Documenting SLI/SLO Definitions as Verifiable Records

An SLO must contain enough detail for someone else to recompute results without guessing the author's intent. Capture at least these fields:

| Field | Required Details |
|---|---|
| Name and purpose | Which user experience or capability the objective protects |
| Service and scope | Service, environment, region, endpoint, flow, or tenant measured |
| SLI | Formula, numerator, denominator, or aggregation method |
| Measurement source | Data-producing system, metric/event, pipeline, and dashboard link |
| Event rules | Definitions of success, failure, timeouts, retries, cancellations, and exclusions |
| Window | Length, rolling/calendar mode, time zone, and late-data handling |
| Target and threshold | Value, unit, comparison operator, and minimum sample size |
| Owners | Service Owner, data source owner, pipeline owner, and on-call monitors |
| Actions | Alerts, escalations, procedures when error budget degrades or runs out |
| Version and history | Effective date, definition changes, approver, and rationale |

The example below illustrates how to record an objective; values and metric names are not universal standards:

```yaml
service: checkout
environment: production
objective:
  name: checkout_transaction_success
  purpose: "Measure ability for users to complete purchase transactions"
  sli:
    type: ratio
    numerator: "Valid transactions reaching confirmed state"
    denominator: "All valid transactions initiated within measurement scope"
    source: "Order service business events"
    metric_pipeline: "production-telemetry"
    exclusions:
      - "Explicitly labeled sandbox transactions"
    failure_rules:
      - "Timeout prior to confirmed outcome"
      - "Transaction rejected due to system error"
      - "Transaction processed twice or placed in invalid state"
  slo:
    target: 0.999
    comparison: greater_than_or_equal
    window: 30d
  measurement:
    timestamp: "UTC event completion time"
    minimum_sample: "Defined in service SLO policy"
    missing_data: "Display unknown and alert on pipeline quality"
  ownership:
    service_owner: checkout-service-owner
    business_owner: checkout-product-owner
    instrumentation_owner: checkout-development
    pipeline_owner: observability-platform
    operational_owner: checkout-operations
  review:
    effective_from: "2026-12-01"
    reassess_on:
      - "Changes to confirmed transaction definition"
      - "Changes to event schema or telemetry pipeline"
      - "Changes to regional scope or user segments"
```

In this example, `target: 0.999` expresses a 99.9% objective when computed per documented rules. Real configurations must use syntax and data types supported by your SLO tooling. Do not copy this template verbatim if your business events, scopes, or policies differ.

## 7. Verifying Measurement Quality Before Trusting Dashboards

A dashboard displaying a number does not guarantee that number is accurate. Before relying on it for ORR or release decisions, trace and validate the path from raw events to the final SLI.

### 7.1. Reconciling Against Independent Data

Pick a time range and verifiable set of transactions. Compare event counts across the application, gateway, business system, and dashboard output. Discrepancies can stem from recording timestamps, retries, traffic filters, dropped telemetry, or definition drift. Explain any discrepancies before locking in SLOs.

### 7.2. Testing Edge Cases

Verify measurements when:

- Both successful and failed requests occur.
- Requests time out at the gateway while the backend finishes later.
- An operation undergoes multiple retries.
- Users cancel mid-flow.
- Health checks or synthetic probes run.
- One region or tenant fails while others stay healthy.
- Zero traffic arrives during an interval.
- Telemetry collectors or backends pause ingestion temporarily.
- Events arrive late or with skewed timestamps.

Test outcomes must demonstrate how each event is counted or excluded. If any case lacks a rule, the SLI definition is not clear enough.

### 7.3. Monitoring Measurement Source Health

Beyond service SLIs, maintain signals for the measurement pipeline itself:

- Event drop or rejection rates.
- Latency from event emission to dashboard visibility.
- Count of instances or versions failing to emit expected telemetry.
- Unusual spikes in metric cardinality or label sets.
- Health of scrapers, collectors, exporters, queues, and storage backends.
- Access permissions, retention status, and historical query availability.

Never treat an empty pipeline as evidence of zero errors. When data is insufficient, mark measurement status as unknown or data unavailable, and alert the measurement source owner.

### 7.4. Controlling Definition Changes

Changing metric names, labels, event schemas, error classifications, or data sources can break SLI continuity or shift meaning. Each change requires:

- Rationale and scope of change.
- Owner and approver of the new definition.
- Effective timestamp and handling of historical data.
- Before-and-after reconciliation checks.
- Updates to related dashboards, alerts, runbooks, and ORR records.

Do not stitch two data series with differing definitions into one continuous trend without annotation. Where direct comparison breaks, mark the change point and explain it in reports.

## 8. From SLIs/SLOs to Alerts and Actions

Quality objectives are useful when measurement results drive decisions. Alerts should target user-impacting risk or rapid error budget burn, routed to an accountable owner with clear next steps.

For long-window SLOs, alerting whenever a single minute breaches a percentage threshold generates excessive noise. Some teams use burn-rate alerts combining short and long windows to separate serious regressions from minor noise. Calculations must match the SLI and SLO window; avoid blindly reusing identical thresholds across unrelated services.

Every alert must specify:

- Related SLI/SLO and affected scope.
- Trigger condition, window, and severity.
- Receiving person or team, notification channel, and escalation path.
- Dashboards, runbooks, and initial triage steps.
- Recovery verification criteria and who holds authority to resolve the incident.

Objective owners should inspect both numbers and actions: do missed SLOs lead to investigations and remediation prioritization? Do shrinking error budgets influence release decisions? If alerts are routinely ignored, revisit thresholds, measurement quality, ownership, and actionability.

## 9. Maintaining Objectives as Services Evolve

SLI/SLO definitions can become outdated as user journeys, architectures, traffic, dependencies, or data collection evolve. Re-evaluate when:

- Adding endpoints, business flows, or user segments.
- Changing success definitions, transaction states, or retry behavior.
- Splitting/merging services, changing gateways, migrating regions, or altering topology.
- Introducing critical providers, queues, databases, or dependencies.
- Modifying metrics, event schemas, sampling, pipelines, or retention.
- SLOs repeatedly fail or consistently pass by wide margins rendering targets unhelpful.
- Incidents expose user impact missed by current indicators.
- Changing owners, on-call rotations, or support models.

A review cycle should cover:

1. Identifying which journeys, data sources, or measurement boundaries the change affects.
2. Checking whether current definitions still represent experience and service scope.
3. Reconciling or testing instrumentation if measurement sources changed.
4. Updating linked SLIs/SLOs, owners, dashboards, alerts, and runbooks.
5. Recording effective dates, rationale, and historical comparison impacts.
6. Confirming updates in ORR or a change-management process aligned with risk.

```mermaid
flowchart TD
    A[User and business expectations] --> B[Select quality attributes]
    B --> C[Define SLIs and measurement boundaries]
    C --> D[Select data sources and verify quality]
    D --> E[Assign SLO Owner and data owners]
    E --> F[Reconcile and test edge cases]
    F --> G{Is measurement trustworthy?}
    G -->|No| H[Fix instrumentation or pipeline]
    H --> D
    G -->|Yes| I[Set SLOs and configure alerts]
    I --> J[Monitor production and error budget]
    J --> K{Changes or anomalous signals?}
    K -->|No| J
    K -->|Yes| L[Review sources, scope, owners, and targets]
    L --> C
```

## 10. Real-World Example: Measuring Checkout Flow Quality

An online store wants to guarantee buyers can finish purchases. The team begins with two questions: are transactions confirmed accurately, and how long must buyers wait for results?

**Measurement sources:** the Order service emits events when transactions transition to `confirmed`; gateway and application metrics and traces aid request diagnosis; client telemetry adds UI wait durations. The ordering system serves as the authoritative source for final business state. The gateway alone must not be used to conclude transactions succeeded.

**Measurement boundaries:** count only production buyer-initiated transactions on supported checkout paths; explicitly define valid transactions, sandbox transactions, intentional cancellations, timeouts, and system failures. The success SLI counts logical transactions rather than counting each retry as a new transaction. The latency SLI measures from when the buyer confirms payment until the UI receives the final outcome; pending transactions are tracked separately so they do not vanish from the denominator.

**Targets:** Product and Service Owners agree on targets based on business impact; an illustrative target might require at least 99.9% of valid transactions confirmed successfully over 30 days alongside a separate target for completion under a chosen latency threshold. Final numbers must reflect actual data, user expectations, and operational capabilities.

**Owners:** the Service Owner holds ultimate accountability for checkout objectives; Product validates business meaning; Development maintains `confirmed` events and instrumentation; Platform maintains telemetry pipelines; Operations monitors SLOs, alerts, and error budgets; Security/Data governs data access and retention.

When a dashboard suddenly jumps to 100% success immediately after a code change, the team should not immediately celebrate improved quality. New instrumentation may be emitting `success` upon request receipt rather than order confirmation. Reconciling against the order ledger catches the mismatch. Development fixes the event emission, Platform verifies the pipeline, the Service Owner approves the corrected definition, and Operations updates dashboards/alerts. If the change breaks historical continuity, reports must note when the definition changed.

This example shows how measurement sources, boundaries, and owners form an operational contract. Remove any piece, and SLO figures may look mathematically valid while carrying the wrong meaning.

## 11. Common Pitfalls

- **Picking metrics because tools expose them easily:** CPU or HTTP 200 counts are easy to grab yet may miss what users need. Start from journeys and business outcomes.
- **Not defining the denominator:** success rates shift whenever teams filter requests differently. Explicitly document eligible events and exclusion reasons.
- **Measuring at the wrong boundary:** gateways may miss async completion; clients may miss final durable writes. Match measurement points to the question.
- **Counting retries as independent transactions:** inflates denominators or hides the experience of a single logical operation. Specify counting units clearly.
- **Treating missing data as success:** dropped telemetry does not prove the service is healthy. Surface unknown status and alert on pipeline issues.
- **Using averages to hide latency tails:** inspect percentiles or threshold ratios when slow outliers affect user experience.
- **Setting targets without evidence:** targets must reflect user expectations, data, and sustainable investment.
- **Leaving objectives ownerless:** dashboards exist without anyone accountable for reviewing them, fixing sources, or responding to SLO breaches.
- **Not managing definition changes:** updated metrics may no longer compare cleanly with historical data. Track history and effective dates.
- **Presenting untested SLOs at ORR:** verify sources, boundaries, alerts, and responders before offering SLOs as readiness evidence.

Before finalizing a quality objective, ensure readers can answer: what is measured, where it is measured, which events count, over what window, how missing data is handled, who owns the objective, and who acts when targets are missed. When these answers are documented clearly and verified in production, SLIs/SLOs become reliable operational tools for assessing readiness, prioritizing improvements, and handing over services safely.
