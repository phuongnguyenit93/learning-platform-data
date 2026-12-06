# Distinguishing Internal SLOs from Service Level Agreements (SLAs)

When preparing to launch a service into production, teams need to define both the quality level the service must maintain and the commitments made to customers or consumers. Two concepts frequently come up: **SLO (Service Level Objective)** and **SLA (Service Level Agreement)**. They are related, yet serve different purposes.

In this lesson, an **internal SLO** is the quality objective a service team sets to operate, monitor, and improve reliability. An **SLA** is a binding service level agreement between a provider and a consumer that specifies indicators, measurement methods, scope, responsibilities, and consequences if commitments are not met. SLOs help teams proactively keep quality within desired bounds; SLAs define what the parties have agreed upon and what can be invoked when evaluating compliance with commitments.

SLOs are often set stricter than SLAs to provide a buffer for teams to detect and resolve degradation before breaching external commitments. This is a common design practice rather than a mandatory rule: targets must be grounded in user needs, technical capabilities, costs, and actual contract terms.

## 1. How SLI, SLO, and SLA Relate

The three terms commonly appear together:

- **SLI (Service Level Indicator):** a metric measuring an aspect of service quality users care about, such as request success rate, latency, availability, or data freshness.
- **SLO (Service Level Objective):** a target an SLI must meet within a defined time window or measurement scope, such as 99.9% of valid requests completing successfully over 30 days.
- **SLA (Service Level Agreement):** an agreement between parties specifying service levels, measurement methods, applicability scope, responsibilities, exclusions, and remedies if commitments are unmet.

The SLI answers "what is being measured and how?". The SLO answers "what level is the target?". The SLA answers "what have the parties committed to, and what happens if it is missed?".

For example, an API may measure an SLI as the ratio of valid requests returning successful results within a defined latency limit. The team sets an internal SLO of 99.9% over a 30-day window. Customer contracts specify a 99.5% SLA using the measurement methodology and exclusions stated in the contract. The same SLI may support both the SLO and SLA, but definitions, measurement windows, or event exclusions can differ; never assume the two numbers share the same denominator.

## 2. Internal SLOs Are Operational Governance Targets

An internal SLO is the target used by service owners and operations teams to track how well a service meets quality expectations. SLOs can apply to an entire service, a critical business flow, an API, or a user segment. They help teams make decisions on releases, reliability prioritization, capacity, and technical investments.

A useful SLO requires the following components:

1. **Clearly defined SLI:** which events are included, which are excluded, which data source is used, and how it is calculated.
2. **Quantitative target:** a concrete threshold, such as a success rate of at least 99.9%.
3. **Evaluation window:** daily, 7-day, 28-day, or 30-day; the window must suit operational practices and user needs.
4. **Scope:** which services, endpoints, regions, tenants, or transactions are covered.
5. **Owner:** the person accountable for monitoring, explaining fluctuations, and proposing actions.
6. **Actions on target deviation:** alerting, investigation, slowing release velocity, or prioritizing reliability work.

An SLO is more than a number placed on a dashboard. If the team does not agree on calculation rules or lacks reliable data, that number cannot guide decisions. If the SLO is set too low, teams may overlook poor user experience; if set too high relative to user needs and cost, teams may over-invest in reliability users do not require.

### Examples of SLIs and SLOs

| Dimension | Measurable SLI | Example Internal SLO |
|---|---|---|
| Availability | Ratio of valid requests completing successfully | At least 99.9% over 30 days |
| Latency | Ratio of requests completing under a time threshold | At least 95% of requests under 300 ms over 30 days |
| Freshness | Ratio of records or events arriving before data-age limit | At least 99% of events arriving within 2 minutes |
| Durability | Ratio of confirmed writes preserved durably per definition | Target aligned with data requirements and verification evidence |
| Correctness | Ratio of results satisfying defined business rules | Target aligned with business flow and sampling/reconciliation method |

Values in this table are examples only. Teams must choose thresholds based on user behavior, load distributions, criticality, and measurability. A latency SLI should specify a percentile or ratio below a threshold; stating only "latency under 300 ms" is insufficient because it is unclear whether it refers to average, p95, or every request.

## 3. SLAs Are Service Level Agreements

An SLA describes a commitment between a provider and a consumer. It may appear in a customer contract, terms of service, partner agreement, or a binding inter-unit agreement inside an enterprise. In enterprise environments, read the actual governing document rather than assuming every SLA follows the same structure.

An SLA typically specifies:

- **Parties and scope:** services, environments, regions, customer tiers, and covered capabilities.
- **Metrics and thresholds:** availability, latency, support response times, recovery times, or other indicators.
- **Measurement methodology:** data sources, formulas, denominators, reporting cycles, time zones, and error handling.
- **Windows and applicable schedules:** continuous, monthly, or periodic measurement; how maintenance windows are treated.
- **Exclusions:** conditions not counted toward breaches if agreed by the parties, such as announced maintenance or failures caused outside the provider's scope of responsibility.
- **Party responsibilities:** obligations to provide, notify, coordinate, support, and furnish information.
- **Remedies on breach:** service credits, refunds, termination rights, remediation plans, or other contractual mechanisms.
- **Claim and reporting procedures:** notification deadlines, required supporting data, and points of contact.

Not every SLA includes service credits or identical compensation mechanisms. Consequences depend on agreement terms, applicable law, and specific conditions. Technical teams must coordinate with contracts/legal teams when interpreting obligations; do not infer legal liability directly from a number on a dashboard.

Nor does an SLA necessarily cover every quality dimension users care about. A contract might commit only to availability, while internal teams still need to monitor latency, freshness, correctness, per-endpoint error rates, and other signals to operate well.

## 4. Comparing Internal SLOs and SLAs

| Aspect | Internal SLO | SLA |
|---|---|---|
| Purpose | Governing quality and prioritizing reliability | Defining commitments between parties |
| Primary audience | Service owner, SRE, Operations, development team | Provider and customers/partners or parties to the agreement |
| How it is formed | Based on user needs, operational data, and technical capability | Based on negotiation, contracts, policies, and service scope |
| Contents | SLI, target, window, scope, owner, and actions | Metrics, formulas, windows, scope, exclusions, responsibilities, and consequences |
| Target level | Usually includes a buffer stricter than SLA commitments | Official agreed commitment level |
| When unmet | Consumes error budget, triggers investigation and technical reprioritization | Handled per terms, potentially including service credits or other remedies |
| Changes | Teams can propose and govern via internal processes | Often requires formal approval or mutual agreement between parties |
| Evidence | Telemetry, SLI reports, alerts, error budgets, and operational reviews | Data measured per SLA-specified methodology, reports, and related records |

An internal SLO can be stricter than an SLA to create a safety buffer. If an SLA specifies 99.5% availability, the team might set an SLO of 99.9%. When the SLO begins to degrade, the team gets an opportunity to act before hitting the commitment threshold. However, internal targets must still have sound foundations; never promise an SLO that cannot be measured or sustained.

## 5. Numerical Example: 99.9% SLO vs. 99.5% SLA

Suppose a service has a continuous 30-day evaluation window, giving a total duration of:

\[
30 \times 24 \times 60 = 43.200\text{ minutes}
\]

If availability is measured by time with no excluded intervals, the maximum allowed downtime corresponds to:

| Target | Allowed Unavailability Rate | Max Downtime in 30 Days |
|---|---:|---:|
| 99.9% SLO | 0.1% | 43.2 minutes |
| 99.5% SLA | 0.5% | 216 minutes (3 hours 36 minutes) |

Illustrative proportion bar (each block is approximately 10 minutes):

```text
SLO 99.9% | ████                                      | 43.2 minutes
SLA 99.5% | ██████████████████████                    | 216 minutes
```

The difference forms a buffer for the team to resolve incidents before breaching the SLA. However, the calculation above holds only when availability is measured continuously over time within the same 30-day window. If the SLI is request-based, the denominator is total valid requests; in that case, an error rate cannot be directly converted into minutes of outage.

Example with a request-based SLI:

\[
SLI = \frac{\text{successful valid requests}}{\text{total valid requests}} \times 100\%
\]

If there are 10,000,000 valid requests in a period and 99.9% succeed, the target allows 10,000 failed requests. A brief outage during low traffic may affect few requests; a brief outage during peak hours can affect very many requests. Therefore, choose a measurement approach that reflects user experience and explicitly state which requests belong in the denominator.

## 6. Error Budgets: The Operational Tool Tied to SLOs

An **error budget** is the amount of error or target non-compliance permitted by an SLO within an evaluation window. It is derived from the SLO target and SLI definition. Error budgets tell teams how much headroom remains before the objective is breached.

With a 99.9% request-based availability SLO, the error budget is 0.1% of valid requests in the window. With a 99.9% time-based SLO, the corresponding budget is 0.1% of time in the window. The two calculations cannot substitute for one another when denominators differ.

Teams can use error budgets as follows:

- When ample budget remains, continue releasing within normal process and risk limits.
- When budget burn rate accelerates, investigate root causes, reduce rollout scope, or increase monitoring.
- When budget is nearly or fully exhausted, prioritize reliability remediation and consider postponing high-risk changes per internal policy.
- When failures stem from a dependency or platform, coordinate with relevant owners and record impact against the appropriate SLI.

An error budget is not permission to deliberately cause errors until it runs out. Its purpose is to provide a quantitative basis for balancing feature delivery and reliability. Teams must define what happens when budget runs out, who has authority to grant exceptions, and conditions for resuming normal release cadence.

### Tracking Budget Burn Rate

Looking only at the current SLO percentage can miss an ongoing degradation. Burn rate describes how fast the error budget is being consumed relative to the pace that would exhaust it evenly over the SLO window. For example, a burn rate of 1 means budget is consumed at exactly the pace to run out at the end of the window; a burn rate of 5 means five times faster.

Teams can configure multi-window alerts to detect severe incidents quickly as well as slower degradation trends. Specific thresholds depend on the SLO, traffic volume, and impact; do not copy thresholds from another service without validation.

## 7. Designing Internal SLOs from User Needs

SLOs should start from the journeys and outcomes users need, then choose SLIs that reflect that quality.

### Step 1: Identify Critical Services and Journeys

List primary transactions, such as login, search, order creation, payment, or report retrieval. Determine which functions directly affect users and which can temporarily degrade.

### Step 2: Select Suitable SLIs

For each journey, define good events and bad events. For instance, a request counts as good only if it returns the right business outcome and finishes within the permitted time. An HTTP 200 is not necessarily a success if the payload reports a failed transaction or invalid data.

### Step 3: Lock In the Denominator and Measurement Conditions

Specify which requests count, whether health checks or internal traffic are excluded, and how canceled requests, retries, timeouts, and client errors are handled. Definitions must remain consistent so teams cannot inadvertently improve SLIs merely by filtering out failing requests.

### Step 4: Choose Targets and Windows

Use historical data, user needs, criticality, and costs to select thresholds. Pick windows long enough to reflect reliability while sensitive enough to catch issues. A 28-day or 30-day rolling window can serve overall targets, paired with shorter windows for burn-rate alerting.

### Step 5: Assign Owners and Actions

Every SLO needs an owner, dashboards, alerts, a review process, and actions on deviation. Define who has authority to adjust targets, who accepts risk, and how changes affecting SLAs are communicated.

### Step 6: Review Periodically

Re-evaluate SLOs when user behavior, architecture, load, dependencies, business models, or SLA terms change. An SLO set using pilot-stage data may no longer fit once a service scales.

## 8. Aligning Internal SLOs with SLAs

Technical teams need to understand SLAs to know external commitments, yet should operate the service using SLOs and sufficiently granular SLIs. An alignment workflow can include:

1. Reading the current SLA and identifying the party responsible for interpreting its clauses.
2. Extracting metrics, scopes, windows, denominators, exclusions, reporting rules, and breach consequences.
3. Identifying corresponding internal SLIs; if measurement methods differ, documenting the differences explicitly.
4. Selecting internal SLOs with an appropriate buffer to catch degradation early.
5. Setting up dashboards and alerts for both internal targets and SLA breach risks.
6. Defining escalation paths when error budgets burn quickly or SLAs face risk of breach.
7. Periodically reconciling technical reports with official SLA reports.

Do not use an SLO dashboard as the sole proof of SLA compliance if the contract specifies different data sources, windows, or exclusions. Maintain measurements and reporting strictly per the agreed commitment terms.

### SLAs, OLAs, and Cross-Team Accountability

In larger organizations, customer-facing SLAs may be supported by **OLAs (Operational Level Agreements)** between internal teams. For example, a product team commits to an availability SLA with customers, while the Platform team has an OLA on infrastructure incident response times or support capacity. OLAs clarify internal operational accountability; they do not automatically alter the organization's obligations to customers.

If an SLA depends on multiple teams, map each commitment to the relevant SLOs and OLAs. Aggregating internal targets must account for the time and reliability consumed by each dependency. You cannot mechanically add or multiply component SLOs without examining architecture, failure independence, and end-to-end measurement.

## 9. Using SLOs and SLAs in Operational Readiness Reviews

In an ORR, the team must demonstrate that internal targets are measurable and external commitments can be met with real operational capability.

Questions to verify:

- Do SLIs have clear definitions, denominators, data sources, and owners?
- Do SLOs reflect critical journeys and derive from user needs?
- Have applicable SLAs been confirmed for scope, windows, exclusions, and measurement methods?
- Do internal SLOs have a reasonable buffer relative to SLAs and other commitments?
- Have dashboards, alerts, and burn-rate alerts been tested in an appropriate environment?
- Do teams know what to do when SLOs degrade, error budgets run low, or SLAs face breach risk?
- Do dependencies have targets and limits that support the end-to-end SLO?
- Are owners, on-call schedules, escalations, customer notifications, and breach-handling procedures clear?
- Is measurement evidence traceable, current, and aligned with the planned production version?

Evidence may include SLI definitions, SLO documents, current SLAs, dashboards, measurement queries, alert test results, error budget reports, load tests, on-call schedules, and notification procedures. If SLAs are managed by another department, the service owner must confirm which commitment document applies and understand the technical obligations involved.

A service must not be deemed ready simply because SLO numbers appear in documentation. If metrics are not collected, alerts are not routed, owners are unconfirmed, or capacity cannot sustain the target, operational evidence is incomplete. Similarly, not breaching an SLA during testing does not prove the service can handle production load.

## 10. Example: Ordering API with Internal SLO and Customer SLA

An enterprise provides an ordering API to partners. Contracts mandate at least 99.5% monthly availability, with specific formulas and exclusions. The service team selects an internal SLO of 99.9% valid-request success over a 30-day rolling window. Additionally, the team tracks p95 latency under 300 ms and the rate of order events delivered to downstream systems within 2 minutes.

The team builds dashboards for each SLI, configures alerts when burn rate spikes, and assigns the service owner to review the error budget. When availability dips below the SLO while remaining above the SLA threshold, the team still investigates and prioritizes remediation because the internal objective was breached. Not hitting the SLA is no reason to ignore quality degradation.

During one month, an incident causes a sharp drop in request success rate; the team determines the timeframe, affected request count, tenant scope, and root cause in a shared dependency. SRE resolves the incident and updates the SLO report; the contract team determines the SLA calculation per agreement clauses, including specified exclusions. If the SLA is breached, the organization executes the agreed notification process and remedies. The team updates runbooks, alerts, and dependency-reduction plans to limit recurrence.

This example illustrates that SLOs are daily operational signals, while SLAs are commitments defined and reported per formal agreement. Both measurement systems must align enough to be reconcilable while respecting differences in scope and rules.

## 11. Common Misconceptions

- **SLOs and SLAs are the same number:** they may use the same SLI, yet serve different purposes, scopes, windows, or measurement rules.
- **SLAs are always 99.9%:** there is no universal threshold; commitment levels depend on the service, contract, and customer needs.
- **Higher SLOs are always better:** targets must align with needs, costs, and technical capabilities; excessive reliability can slow development without delivering proportional value.
- **No SLA breach means the service is healthy:** the team may already have violated internal SLOs or be burning through the error budget rapidly.
- **Having an SLO creates an SLA:** internal SLOs do not automatically create contractual obligations.
- **Every SLA carries service credits:** consequences must be read from actual agreement clauses.
- **Time-based availability equals request-based availability:** the two methods use different denominators and can reflect different user experiences.
- **Setting an SLO once is enough:** objectives must be reviewed as load, journeys, architecture, or commitments evolve.
- **Error budgets are errors safe to ignore:** budgets are a governance tool; teams still investigate incidents and protect users.

## 12. Pre-Go-Live SLO and SLA Verification Checklist

Before presenting at an ORR, verify:

1. Critical user journeys and functions have been identified.
2. Each SLI has a formula, denominator, scope, data source, and owner.
3. SLOs have targets, evaluation windows, and actions on deviation.
4. Error budgets are computed per the right SLI type with procedures for rapid burn.
5. Current SLAs are confirmed, including metrics, windows, exclusions, responsibilities, and consequences.
6. Internal SLOs have a sufficient buffer to detect SLA breach risks early.
7. Dashboards, alerts, and burn-rate alerts are tested and properly routed.
8. Dependencies and internal OLAs support end-to-end objectives.
9. Owners, on-call rotations, escalations, and reporting procedures for SLA breach risk are clear.
10. Measurement evidence and risk-acceptance decisions are traceable.

When SLOs are clearly defined and SLAs are properly understood, teams can manage quality with data before commitments are breached. This provides a solid basis for assessing whether a service has the capacity to sustain promised experiences and operate in production under control.
