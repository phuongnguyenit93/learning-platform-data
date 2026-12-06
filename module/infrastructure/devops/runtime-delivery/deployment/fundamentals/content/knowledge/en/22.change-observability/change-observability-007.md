# Service Level Objectives and Risk Acceptance Criteria

A deployment can finish completely while leaving the service slower, more error-prone, or unable to meet user needs. A status of "deploy succeeded" is therefore insufficient to decide whether a change is safe. Operations teams must measure service quality using metrics tied to user experience, establish explicit service level objectives, and use those objectives as criteria to continue, pause, or accept the risk of a release.

A Service Level Indicator (SLI) measures an aspect of service quality. A Service Level Objective (SLO) is the internal target set for an SLI over a time period. A Service Level Agreement (SLA) is a formal commitment to customers or partners, usually carrying contractual terms and consequences if missed. An error budget represents the allowable failure margin within an SLO. Together, these concepts move release decisions from subjective intuition to quantitative evidence.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, SLOs and risk acceptance criteria connect post-deployment observation to rollout decisions. A change should expand only when critical signals stay within defined thresholds, or when an exception is formally approved by an authorized owner with explicit scope, mitigations, and expiration.

## 1. Distinguishing SLI, SLO, and SLA

These three concepts are related yet serve distinct purposes:

- **SLI (Service Level Indicator):** a metric reflecting a user-facing aspect of service quality, calculated from concrete observational data.
- **SLO (Service Level Objective):** the target to achieve for an SLI over a measurement window, such as 99.9% of valid requests succeeding over 30 days.
- **SLA (Service Level Agreement):** a formal commitment to customers or partners that may stipulate service credits, notification duties, or remedies upon breach.

For example, an API may define an SLI as the share of valid requests returning successful responses within 500 ms. The team sets an internal SLO of 99.9% over a rolling 30-day window. Customer contracts might specify a 99.5% monthly availability SLA. Internal SLOs are typically stricter than SLAs so teams catch and resolve issues before breaching external commitments.

Do not pick an SLO simply because a number is popular online. It must reflect user expectations, service criticality, architecture, cost, and measurability. Targets set too low fail to protect user experience; targets set too high drive up operational cost without proportional value.

## 2. Selecting SLIs Tied to User Experience

An SLI should answer a concrete question about the quality users experience. Common SLI categories include:

| SLI category | Illustrative measurement | User question |
| --- | --- | --- |
| Availability | Successful valid requests / total valid requests | Can I use the service? |
| Latency | Proportion of requests completing under a time threshold | Does the service respond fast enough? |
| Correctness | Contract-compliant results / total inspected results | Are the data and results accurate? |
| Freshness | Data updated within an age limit | Is the information up to date? |
| Durability | Confirmed writes remaining intact and readable | Is my data kept safely? |
| Throughput/capacity | Share of demand processed within required time | Can the service handle the workload? |

Do not create SLOs for every technical metric. CPU, memory, Pod count, or restarts are diagnostic signals; they should become SLIs only when clearly tied to user-perceived quality.

### Request-based availability SLI

A common formula:

\[
\text{Availability SLI} =
\frac{\text{Successful valid requests}}
{\text{Total valid requests}}
\times 100\%
\]

Teams must define "valid request" and "successful". For example, malformed requests or permission denials might be excluded, whereas 5xx responses, timeouts, or internal failures must never be excluded just to make percentages look better. Classification rules must be consistent and shared with stakeholders.

### Threshold-based latency SLI

Rather than averaging latency, measure the proportion of requests completing below a threshold:

\[
\text{Good latency ratio} =
\frac{\text{Requests completing below threshold}}
{\text{Total valid requests}}
\times 100\%
\]

For example: 99% of order-read requests finish within 400 ms. This captures what fraction of users receive adequately fast responses. p50, p95, and p99 remain helpful for diagnosing distributions, while SLOs specify the exact calculation and evaluation threshold.

### User-journey SLI

One successful API call does not guarantee a user completed their goal. For multi-step flows, measure journey completion rates:

- Signing in successfully.
- Loading required pages and data.
- Finding an item or record.
- Calculating a quote.
- Completing the final step under business rules.

If the objective is checkout success rate, do not monitor only an API health endpoint. The SLI must represent the end outcome users rely on.

## 3. Writing Repeatable SLI Definitions

An SLI needs concrete operational specifications:

- **Target scope:** service, endpoint, tenant, region, or user journey.
- **Eligible events:** which requests or transactions enter the denominator.
- **Good events:** criteria for counting an event as successful.
- **Data source:** metrics, logs, traces, events, or synthetic monitors.
- **Measurement window:** calculation period, such as rolling 28 days.
- **Missing-data handling:** whether telemetry gaps count as unknown, bad, or excluded under specific rules.
- **Partitioning:** breakdowns by region, client, endpoint, or user type.

If teams use conflicting calculations, the same service ends up with contradictory "availability" numbers. Store SLI definitions in versioned documentation and update them through review.

### Avoiding flawed denominators

An overly broad denominator exposes the SLO to unrelated traffic. An overly narrow denominator misses failures experienced by real users. Clarify:

- Whether traffic includes only user calls or also internal health checks.
- Whether retries count as separate requests.
- Whether client-cancelled requests are counted.
- Which service owns dependency failures.
- Whether synthetic traffic is reported separately or included in the SLI.
- Whether regions or tenants require distinct SLOs.

Never drop failed requests solely because they lower the SLO. Every exclusion must have technical justification and consistent enforcement.

## 4. Setting SLOs and Measurement Windows

An SLO requires a clear target, time window, and scope. Example:

> 99.9% of valid order-read requests must return a successful response within 500 ms over a rolling 30-day window in production.

Another example:

> 99.5% of checkout journeys initiated on production web must complete within 3 seconds with zero business errors over a rolling 28-day window.

Rolling windows reflect recent behavior better than calendar months, though choice depends on governance and SLA structure. Avoid switching windows arbitrarily to make metrics look favorable.

### Do not arbitrarily set a 100% SLO

A 100% target is unrealistic for distributed systems with changing dependencies, networks, clients, and infrastructure. An SLO with zero error budget turns every single failure into a violation, leaving no intentional room for change or learning. Specific legal or safety mandates may exist, in which case document the rationale and build matching controls.

### Choosing targets by value and cost

When setting an SLO, weigh:

- How much disruption users can tolerate.
- Impact of failures on revenue, data, or operations.
- Reliability limits of dependencies.
- Cost of extra redundancy, capacity, and on-call staffing.
- Current baseline performance and telemetry quality.
- SLA commitments or regulatory requirements.
- Recoverability and mean time to repair.

An SLO should be ambitious enough to drive reliability improvements without blocking valuable changes unless user value justifies the cost.

## 5. What Is an Error Budget?

An error budget is the allowable amount of unreliability within an SLO window. For proportion-based SLIs:

\[
\text{Error budget} = 1 - \text{SLO target}
\]

If availability SLO is 99.9%, the error budget is 0.1% of valid events in the window. Across 10 million valid requests, the error budget equals 10,000 bad events under the agreed SLI definition.

For time-based availability SLOs, the interpretation differs. In a 30-day window of 43,200 minutes, 0.1% equals 43.2 minutes. Never apply time-based math to request-based SLOs if the SLI actually counts requests.

### Error budgets are not quotas to spend

An error budget is an acceptable risk ceiling, not a quota to exhaust. When a service runs stably, teams should not inject failures just to "use up the budget." When budget burns rapidly, teams need to review change quality, error causes, and risk-reduction plans.

### Tracking budget consumption

Monitor:

- Remaining error budget.
- Percentage of budget consumed.
- Burn rate: consumption rate relative to the sustainable SLO rate.
- Share of errors attributable to the new release vs. baseline.
- Error distribution by endpoint, region, tenant, or dependency.

A burn rate of 1 means budget is consumed at exactly the average rate allowed across the SLO window. A burn rate above 1 means the budget will run out before the window ends if that rate persists.

## 6. Using Burn Rate for Early Degradation Detection

Burn rate is the ratio of observed error rate to the SLO-allowed error rate:

\[
\text{Burn rate} =
\frac{\text{Observed error rate}}
{\text{Allowed error rate}}
\]

For example, if the SLO allows 0.1% failed requests and a short window shows 1% failed requests, the burn rate is 10x the sustainable budget rate.

Long windows catch sustained trends; short windows catch sudden incidents. Multi-window alerting combines short and long windows to suppress false alarms from brief spikes or tiny traffic samples while still flagging rapid depletion.

No single burn-rate threshold fits every service. Choose thresholds based on SLO, traffic, criticality, and on-call response times. Alerts are useful only when paired with clear owners and defined actions.

### Alerts must trigger action

A high burn-rate alert might require:

- Halting canary expansion.
- Holding traffic at the current weight.
- Stopping new rollouts.
- Disabling feature flags or shifting traffic back to the stable version.
- Opening an incident and assigning responders.
- Inspecting affected dependencies, regions, or cohorts.

An alert should never simply state "SLO is degrading" without specifying the service, SLI, measurement window, release ID, and runbook.

## 7. Using SLOs as Rollout Criteria

Before deploying, capture baselines and guardrails. During rollout, compare the new version's signals against SLO targets and corresponding baselines.

Common criteria include:

- Error rate stays below the absolute limit.
- p95/p99 latency stays within acceptable bounds.
- User journey success rate does not drop.
- Zero correctness bugs or data discrepancies.
- Dependencies and queues show no overload.
- Burn rate does not spike abnormally.
- Canary cohort error rate does not exceed control past thresholds.

Never rely on a single metric. A release can preserve availability while spiking latency, or return HTTP 200 with wrong business outputs. Guardrails must span all critical service properties.

### Criteria to continue, hold, or stop

| Observed state | Recommended rollout decision |
| --- | --- |
| SLIs within bounds, no new adverse signals | Continue per plan |
| Insufficient data, sparse traffic, or missing telemetry | Hold at current level and gather more evidence |
| Metric approaching warning threshold | Slow expansion, inspect cohorts and dependencies |
| Guardrails breached or burn rate climbing fast | Halt expansion, investigate, consider rollback/flag disable |
| Correctness failure, data loss, or severe security risk | Stop rollout and trigger corresponding incident response |

This is a decision template; exact thresholds belong in each service's release plan and runbook.

## 8. Measuring Canary Against Baseline

Canaries are valuable only when teams know which traffic hits the new version and have an appropriate comparison baseline.

Track:

- Release ID or version per request.
- Actual traffic share reaching the canary.
- Error rate and latency by version.
- Business outcomes by cohort.
- Affected regions, tenants, or clients.
- Observation duration and sufficient event counts.

If the canary gets too few requests, samples are insufficient for firm conclusions. Extend observation time, expand the cohort carefully, or add synthetic checks. Never equate "no errors seen yet" in a tiny sample with proof of zero risk.

### Relative vs. absolute comparison

A new version may perform worse than baseline while still meeting the SLO, or both versions may sit near critical error thresholds. Therefore, combine both:

- **Absolute guardrails:** SLIs must remain within committed service thresholds.
- **Relative comparison:** the new version must not degrade excessively compared to baseline or control.

When traffic, request types, or timing differ between groups, stratify or normalize comparisons to avoid false conclusions.

## 9. Separating Service SLOs from Infrastructure Metrics

Infrastructure metrics explain root causes, whereas SLOs measure what users receive.

Examples:

- High CPU may not hurt users if spare capacity remains.
- Normal CPU alongside dependency timeouts still causes request failures.
- Ready Pods can still serve wrong API data.
- Good network throughput means little if DNS resolution fails in one region.

Pair user-facing SLIs with technical metrics for diagnostics. Do not replace availability or latency objectives with an SLO like "CPU below 70%" when users care about request outcomes.

## 10. Partitioning SLOs to Avoid Masking Failures

An aggregate SLO can hide localized outages. For instance, 99.99% of system-wide requests may succeed while one region or customer tier suffers severe errors.

Consider partitioning by:

- Region or availability zone.
- Endpoint or API group.
- Tenant or customer tier with distinct service commitments.
- Client type: web, mobile, partner, or internal.
- Transaction type: reads, writes, payments, or reporting.
- Application version or release cohort.

Do not create so many micro-SLOs that governance becomes unmanageable. Split only when expectations, commitments, or impacts genuinely differ. Use dashboards and alerts to catch affected cohorts even while overall SLOs remain green.

## 11. Risk Acceptance Criteria for a Change

Risk acceptance is a deliberate decision allowing a change to proceed despite known risks or an unmet guardrail. It is not a euphemism for ignoring alerts.

A risk acceptance proposal should document:

- **Change:** release ID, artifact digest, config revision, and environment.
- **Risk:** what could go wrong, root cause, and estimated likelihood.
- **Impact:** affected users, data, security, revenue, compliance, and dependencies.
- **Related SLOs:** which SLIs could degrade and how much error budget might be consumed.
- **Scope:** regions, tenants, cohorts, or traffic share.
- **Evidence:** tests, scans, canary results, baselines, and remaining uncertainties.
- **Mitigations:** rate limits, feature flags, traffic caps, backups, monitoring, or on-call staffing.
- **Stop conditions:** metric thresholds, events, or deadlines requiring an immediate halt.
- **Recovery plan:** rollback, roll-forward, flag disablement, or data recovery steps.
- **Owner and approver:** risk owner and authorized approver.
- **Expiration:** expiration timestamp and review schedule.

Risk acceptances must be bounded in scope and duration. An exception must never become a permanent policy bypass.

## 12. When Is Risk Acceptance Appropriate?

Controlled risk acceptance may be warranted when:

- Deploying an urgent security patch before full long-running test suites finish.
- Rolling out a fix to restore a service currently breaching its SLO.
- Shipping a mandatory regulatory or contractual deadline change.
- Running a bounded experiment to collect missing observational data.
- Proceeding despite a non-critical missing metric when reliable proxy signals exist and scope is capped.

Before accepting, weigh the cost of *not* deploying. Keeping an older version can carry greater risk than the fix—for instance, when an active vulnerability is being exploited.

Never accept risk when blast radius is unknown, no accountable owner exists, failures cannot be detected, or recovery plans do not match potential impact.

### Accepted risk does not alter the SLO

An approver can authorize proceeding under an exception, but that approval does not alter the SLO or convert failed measurements into passes. SLIs and SLOs must still be reported honestly. Changing long-term SLOs is a separate governance decision requiring review of user needs, historical data, and SLA commitments.

## 13. Exception Approval Workflow

A risk acceptance workflow can include:

1. Proposer records the release, risk, affected SLOs, and justification for proceeding.
2. Service owner verifies data and assesses blast radius.
3. Security, data owners, or compliance review if the change touches their domains.
4. Authorized approver accepts, rejects, or requires narrower scope.
5. Release operator records the approval ID and conditions in the release record.
6. Pipeline executes strictly within approved scope.
7. On-call monitors guardrails during the defined window.
8. Exception expires automatically or closes once conditions are resolved.
9. Team reviews outcomes and updates policies if needed.

Never reuse a single approval across different artifacts or environments. Significant changes to digest, config revision, targets, or traffic scope require re-evaluation.

~~~mermaid
flowchart TD
    A["Evaluate baseline, SLIs, and error budget"] --> B["Deploy bounded canary"]
    B --> C["Measure SLIs, burn rate, and business outcomes"]
    C --> D{"Guardrails met and sufficient data?"}
    D -- "Yes" --> E["Continue expanding rollout"]
    D -- "Insufficient data" --> F["Hold current share and observe longer"]
    D -- "Failed" --> G{"Valid risk acceptance proposal?"}
    G -- "No" --> H["Stop rollout / recover"]
    G -- "Yes" --> I["Review risk, scope, and mitigations"]
    I --> J{"Approved by authorized approver?"}
    J -- "No" --> H
    J -- "Yes" --> K["Deploy within bounded scope, expiry, and stop conditions"]
    K --> C
~~~

## 14. Example Risk Acceptance Record

~~~yaml
riskAcceptance:
  id: RA-2026-041
  releaseId: orders-api-prod-2026-12-02-021
  artifactDigest: sha256:4d3f...full-digest
  environment: production
  change:
    summary: "Hotfix for order submission timeout"
    configRevision: 8f31a2c
  risk:
    description: "Load test coverage for peak partner traffic is incomplete"
    affectedSli:
      - orders-api-availability
      - order-submit-latency
    impact: "Partner submissions may experience elevated latency"
  scope:
    trafficCap: "5%"
    regions:
      - ap-southeast-1
  mitigations:
    - "Canary with dedicated partner cohort"
    - "On-call engineer present during rollout"
    - "Automatic stop on error-rate threshold"
  stopConditions:
    errorRateAbove: "1% for 5 minutes"
    p95LatencyAbove: "800ms for 10 minutes"
  rollbackPlan: "Revert deployment to previous digest"
  owner: "orders-service-owner"
  approver: "production-change-approver"
  approvalId: "CHG-9032"
  expiresAt: "2026-12-02T18:00:00Z"
~~~

This is an illustrative example, not a set of default thresholds. Actual fields and units belong in the real change management system. Approvals must bind to identities and store auditable evidence.

## 15. Release Decisions When Error Budget Is Low or Exhausted

Many organizations adopt policies restricting high-risk changes when error budgets run low or reach exhaustion, dedicating engineering effort to restoring reliability rather than introducing more risk.

Illustrative policy:

| Budget status | Applicable handling |
| --- | --- |
| Healthy with normal burn rate | Standard rollout process |
| Burning rapidly | Slow rollout pace, increase monitoring and change review |
| Nearly exhausted | Prioritize low-risk or reliability-improving changes only |
| Exhausted | Freeze high-risk changes; prioritize reliability work |
| Urgent security or recovery hotfix | Allowed via approved exception, bounded scope, and close monitoring |

This is an example policy; organizations must define what "nearly exhausted" means, which changes qualify for exemption, and who holds approval authority. Never blindly freeze all changes upon budget exhaustion: a bugfix might be the only way to restore the SLO or close a severe vulnerability.

## 16. Pre-, During-, and Post-Deployment Observation

To use SLOs as gates, measure identical SLIs before and after the change.

**Before deployment**

- Capture baselines over representative periods.
- Confirm telemetry is complete with no missing data.
- Record release ID, digest, config revision, and planned cohorts.
- Check SLOs, remaining error budget, and guardrails.
- Confirm rollback/stop conditions and on-call coverage.

**During rollout**

- Tie metrics, logs, and traces to the release ID.
- Track canary and control under identical SLI definitions.
- Monitor error rate, latency, correctness, and dependencies.
- Track burn rate over appropriate windows.
- Hold, expand, or halt per published criteria.

**After deployment**

- Verify live workloads and real request paths.
- Continue observing long enough to catch slow or periodic failures.
- Reconcile SLOs and error budgets.
- Record outcomes in the release record.
- Close risk acceptances or schedule follow-ups for residual risks.

Never declare a release safe just because the first few minutes look error-free. Some defects surface only under peak load, batch jobs, or accumulated state.

## 17. Example: Deciding to Expand an Orders API Canary

Orders API has a 99.9% valid-request availability SLO over rolling 30 days and a latency SLO of 99% of order-read requests under 500 ms. The team rolls out a new version to 5% canary traffic.

After the observation window:

- Canary availability stays above the absolute guardrail.
- p95 latency ticked up slightly but remains within bounds.
- Canary error rate sits slightly above control without breaching stop thresholds.
- Zero data discrepancies or duplicate transactions appear.
- Overall burn rate is steady; canary sample size is sufficient for evaluation.

The team can advance to the next planned stage, preserve observation durations at upcoming checkpoints, and keep comparing canary against control.

If latency breached limits or burn rate spiked, the team would halt expansion. If errors hit only one partner cohort, the team could cap or exclude that cohort from the canary while investigating. If proceeding is mandatory for an urgent security hotfix, the team creates a bounded risk acceptance with traffic limits, approver sign-off, on-call coverage, and explicit expiration.

This example illustrates that SLOs are not merely monthly reports—they actively inform step-by-step rollout decisions.

## 18. Common Mistakes

**Picking SLOs from generic benchmarks:** targets fail to match real user needs or operational cost. Derive SLIs from user journeys and service data.

**Using CPU or Pod counts as SLOs:** those are infrastructure metrics, not direct user outcomes. Use them for root-cause diagnostics.

**Failing to define valid requests:** teams accidentally drop real failures from denominators. Specify good events, bad events, and exclusions explicitly.

**Using average latency:** averages mask tail latency. Measure threshold ratios or appropriate percentiles.

**Treating error budgets as downtime minutes for every SLI:** request-based and time-based SLOs have different units. Calculate budgets matching the SLI type.

**Looking only at aggregate SLOs:** localized outages in a region, tenant, or endpoint stay hidden. Partition when operationally justified.

**Expanding canaries on tiny samples:** zero observed errors does not mean zero bugs. Enforce minimum sample sizes and observation durations.

**Freezing all changes blindly on budget exhaustion:** security hotfixes or recovery patches may reduce overall risk. Provide controlled exception paths.

**Granting open-ended risk acceptances:** exceptions become silent permanent policy. Bind owners, expirations, stop conditions, and reviews.

**Treating approved risk acceptance as a passing SLO:** exceptions permit bounded action; they never rewrite metrics or external commitments.

**Omitting release IDs from telemetry:** makes it hard to pinpoint which version caused degradation. Tag metrics, traces, and deployment events with release identity.

## 19. SLO and Release Risk Acceptance Checklist

- [ ] SLIs reflect user-perceived experience or business outcomes.
- [ ] Good events, bad events, denominators, and exclusions are defined.
- [ ] Data sources and measurement windows are documented.
- [ ] SLOs specify targets, scopes, and selection rationale.
- [ ] SLOs are clearly separated from SLAs and infrastructure metrics.
- [ ] Error budgets are calculated using the correct SLI unit.
- [ ] Burn rate alerts have thresholds, owners, and runbooks.
- [ ] Pre-release baselines are representative.
- [ ] Canaries compare against controls using both absolute and relative guardrails.
- [ ] Minimum sample sizes and observation windows are enforced.
- [ ] Release ID, artifact digest, and config revision link to telemetry.
- [ ] Continue, hold, stop, and recovery conditions are predefined.
- [ ] Risk acceptances specify risks, scope, SLOs, budget impact, and evidence.
- [ ] Mitigations, stop conditions, rollback plans, owners, approvers, and expirations are recorded.
- [ ] Exceptions are audited and reviewed upon expiration.
- [ ] SLOs continue to be reported honestly regardless of risk acceptances.

## Conclusion

SLIs measure the quality users receive, SLOs set targets for those indicators, and SLAs record commitments to customers or partners. Error budgets and burn rates clarify remaining risk margin and degradation speed. When SLOs serve as guardrails for canaries and rollouts, release decisions rely on baselines, sample sizes, release-attributed signals, and clear stop conditions. When risk acceptance is necessary, it must carry an owner, approver, bounded scope, mitigations, rollback plan, expiration, and audit trail—without distorting measured SLO results.
