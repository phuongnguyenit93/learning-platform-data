# Reconciling Observed Results Against Acceptance Criteria

Before bringing a service into production, teams must answer a concrete question: do observed results satisfy the agreed conditions? A passing test run, a green dashboard, or a team saying "looks good" is insufficient for a decision if it is unclear which criteria are being evaluated, where results came from, over what time window, and whether they apply to the exact release candidate.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, the goal is assessing service operational readiness before production—covering ownership, SLIs/SLOs, capacity, alerting, runbooks, and incident response. Reconciling observed results against acceptance criteria turns test and operational data into an explainable, auditable, and traceable go-live decision.

This lesson explains how to identify criterion sources, standardize measurement conditions, gather observed results, compare results against approved thresholds and scope, handle deviations and insufficient data, assess result stability, synthesize evidence, and reach Go/No-go/Conditional Go decisions. The focus stays on preserving agreed criteria, evaluating in proper context, and ensuring decision makers understand remaining risks.

## 1. Purpose of Reconciliation

Reconciliation (acceptance evaluation) compares observed results against pre-defined criteria. Results can come from test reports, telemetry, synthetic transactions, exercises, audit logs, vendor evidence, or operational checks.

Every reconciliation must answer:

- Which criterion is under evaluation?
- Which service, capability, region, tenant, and version does it apply to?
- From which source were observed results collected?
- Do measurement conditions match what the criterion requires?
- Are results Pass, Fail, Partial, or Inconclusive?
- What deviations, assumptions, or limitations affect the conclusion?
- Are residual risks acceptable under policy?
- Who verifies results and who holds decision authority?

### Distinguishing Criteria, Results, and Decisions

| Element | Question | Example |
|---|---|---|
| Acceptance criterion | Which condition must be met? | `create-order` p95 latency stays below approved threshold |
| Observed result | What was actually measured? | p95 latency in test run was 640 ms |
| Evaluation | Does the result meet the criterion? | Pass within declared workload and environment |
| Risk decision | If gaps exist, how does the organization handle them? | Defer rollout or accept conditional risk |
| Go-live decision | Is deployment permitted in a specific scope? | Conditional Go for 5% canary traffic |

Never collapse these elements into a generic "approved" status. A test may Fail while the risk owner accepts residual risk if policy permits; the test result itself must remain recorded as Fail.

### Reconciliation as Part of the Go-Live Lifecycle

Typical workflow:

1. Identify criteria and requirement sources.
2. Lock scope, version, and measurement conditions.
3. Collect results and metadata.
4. Check data quality, representativeness, and freshness.
5. Compare against criteria.
6. Log deviations, defects, or evidence gaps.
7. Review residual risks and decide.
8. Monitor post-deployment conditions.

## 2. Identifying Sources and Precedence of Acceptance Criteria

Acceptance criteria can come from multiple sources. Before comparing, determine which source is authoritative and who can alter it.

### Criterion Sources

- Business requirements and customer journeys.
- Approved SLIs/SLOs and error budgets.
- Service contracts, API contracts, and data contracts.
- Security baselines, privacy rules, and policies.
- Capacity models, performance targets, and quotas.
- RTO/RPO, backup, and recovery objectives.
- Operational readiness checklists and ORR gates.
- Vendor SLAs, support plans, and maintenance terms.
- Change/release policies and rollback requirements.
- Validation plan acceptance criteria.
- Regulatory, contractual, or internal control mandates.

### Resolving Conflicting Criteria

Two documents may specify different thresholds—for example, internal SLOs stricter than vendor SLAs, or an old runbook listing shorter timeouts than the API contract. When conflicts arise:

1. Check versions and effective dates of each source.
2. Verify scope, service, and capability each applies to.
3. Check policy hierarchy and delegated authority.
4. Consult criterion owners for clarification.
5. Record the conflict resolution decision and chosen source.
6. Update authoritative documents via change control.

Never silently pick the easier threshold simply because current results fail the stricter one.

### Criterion Classification

- **Mandatory gate:** hard requirement before production.
- **Service objective:** quality or operational target to achieve.
- **Conditional criterion:** applies only when specific profiles or conditions hold.
- **Advisory/recommended:** improvement suggestion; does not automatically block release.
- **Post-go-live condition:** tracked or completed post-rollout within approved scope.

Clear labeling prevents ORR from mistaking an advisory item for a hard gate, or treating a mandatory obligation as deferrable.

### Never Alter Criteria After Seeing Results

If thresholds genuinely need changing due to wrong requirements, shifted workloads, or new evidence, go through change control:

- State rationale and requester.
- Assess impact on SLOs, business risks, and completed tests.
- Obtain approval from authorized owners.
- Record version and effective timestamp.
- Identify which tests must re-run.

Preserve original criteria and historical evaluations to maintain an audit trail.

## 3. Normalizing Scope Before Comparison

Results are comparable to criteria only when both describe the same subject and conditions. If a criterion covers multi-region production while tests ran on a single-node staging box, the result does not satisfy the full criterion.

### Scope Dimensions to Confirm

- Service and business capability.
- Component, API, worker, or data store.
- Environment: test, staging, pre-production, or production.
- Region, zone, cluster, tenant, and account.
- Application, artifact, and platform versions.
- Configuration, feature flags, and policies.
- Dependency/vendor versions or endpoints.
- Datasets, payloads, and test identities.
- Workload profiles, concurrency, and measurement duration.

### Equivalence Matrix

| Dimension | Criterion Requirement | Observed Result | Assessment |
|---|---|---|---|
| Service | Order Service | Order Service | Match |
| Version | Release candidate 3.4.0 | Build 3.4.0-rc2 | Verify artifact |
| Environment | Production-equivalent pre-prod | Smaller staging | Limited |
| Region | Two regions | One region | Insufficient scope |
| Workload | Peak and burst profile | Steady load | Unrepresentative |
| Dependency | Production payment vendor path | Sandbox | Supplemental evidence needed |

Not every test must run in production. What matters is documenting differences and proving why an alternate environment adequately represents the criterion. If unprovable, the conclusion must state that limitation.

### Locking the Release Baseline

Before evaluating, record:

- Commit or source revision.
- Build number and artifact digest.
- Configuration version.
- Database schema/migration version.
- Runtime and platform versions.
- Feature flag states.
- Dependency endpoints/versions.
- Deployment topology.

If the release candidate changes post-test, determine regression scope and required retests. Never carry over old build results to a new build solely because release names match.

## 4. Writing Unambiguous Acceptance Criteria

A good criterion specifies conditions, measurement methods, and expected outcomes. Words like "fast," "stable," "secure," or "handles load" prevent consistent pass/fail calls.

### Components of a Criterion

- Stable ID.
- Related requirement or risk ID.
- Target subject and applicable scope.
- Start conditions and input data.
- Metric or state to observe.
- Threshold, range, or rule.
- Measurement window and aggregation method.
- Pass/fail rules.
- Evidence source.
- Owner and reviewer.
- Priority/gate level and re-evaluation triggers.

### Examples of Measurable Criteria

| Vague Wording | Reconcilable Criterion |
|---|---|
| API must be fast | `create-order` p95 latency does not exceed 800 ms under approved workload profile |
| Service must be stable | Availability SLI meets SLO in measurement window with zero critical journey failures |
| Queues must not back up | 99% of critical messages complete before deadline and oldest age stays below limit |
| Backups must work | Restore exercise meets RTO/RPO and data integrity checks pass |
| Alerts must work | Simulation pages primary, escalates to secondary, and runbook is accessible |
| Rollback must be safe | Rehearsal restores stable version, data stays consistent, and business transactions pass |

Numbers above are illustrative. Use thresholds approved by service owners, business owners, and risk authorities.

### Hard Thresholds, Tolerance Ranges, and Trends

A criterion can use:

- Threshold: value must sit above/below a limit.
- Range: value falls within valid bounds.
- Boolean/state: true/false, enabled/disabled, or present/absent.
- Rate: success, error, or coverage ratio.
- Percentile: p50, p95, p99, or other percentile.
- Trend: direction over a sufficient window.
- Compound rule: multiple conditions required simultaneously.

For example, p95 latency may pass while error rates climb; an end-to-end criterion may demand both latency and error rate pass together.

### Specifying Boundary Rules

If a threshold reads "no greater than 800 ms," exactly 800 ms passes. If it requires "less than 800 ms," exactly 800 ms fails. Use precise mathematical wording and specify rounding/precision.

## 5. Collecting Observed Results and Metadata

Observed results require metadata so reviewers understand the exact test conditions.

### Minimum Metadata

- Result ID and criterion ID.
- Test/run/incident/change ID.
- Service, component, environment, and region.
- Application/build/config versions.
- Dependency or vendor versions.
- Start/end timestamps and timezone.
- Measurement window.
- Workload, dataset, and test parameters.
- Source system/query/report.
- Human or automation generator.
- Raw results and aggregated results.
- Limitations, collection errors, or anomalies.

### Result Sources

- CI/CD and test management.
- Application metrics, logs, and distributed traces.
- SLI/SLO dashboards and error budget reports.
- Synthetic monitoring and business transaction records.
- Load/performance test reports.
- Security scans, penetration tests, and access audits.
- Backup/restore/failover exercises.
- Paging, incident, and change records.
- Vendor status, SLA reports, and support cases.
- Runbook walkthroughs and on-call drills.

### Retaining Raw Results

Do not record only the final number. Save reports, queries, log references, or execution records so reviewers can verify them. When results aggregate multiple sources, document formulas and inputs.

### Ensuring Time Consistency

Normalize timestamps to one standard, usually UTC in technical records. Display local timezones when reporting to operations. Check clock skew and event ingestion delays whenever timelines or latencies are time-sensitive.

## 6. Assessing Result Quality and Representativeness

An observed result can be arithmetically accurate yet unreliable for decisions. Check data quality before comparing.

### Provenance and Integrity

- Is the source authoritative and traceable?
- Are run IDs, timestamps, and scope present?
- Were records tampered with or stripped of history?
- Can results link back to builds, configs, or changes?
- Can reviewers inspect raw data?

### Completeness

- Was the measurement duration sufficient?
- Were any regions, tenants, or endpoints omitted?
- Were samples dropped or telemetry gaps present?
- Were failed requests, timeouts, or difficult traffic excluded?
- Were terminal steps of business transactions covered?

### Representativeness

- Did workloads approximate expected production traffic?
- Were payloads and data volumes comparable?
- Did dependencies behave accurately or use valid adjustments?
- Did tests cover warm-up, peak, burst, and soak where needed?
- Did tests run under the target system state being proven?

### Freshness

- Were results generated after the latest changes?
- Did schemas, IAM, certificates, quotas, or networks change post-test?
- Did recent incidents expose untested failure modes?
- Does the observation window remain relevant to today's decision?

### Independence

For critical gates, engage an independent reviewer or domain specialist to verify measurement methods and conclusions. Report authors can explain outcomes but should not always act as sole approvers.

### When Data Is Insufficient

If telemetry dropped, tests aborted early, or samples were unrepresentative, record `Inconclusive` or `Blocked` depending on cause. Never interpolate a pass unless interpolation rules were pre-approved.

## 7. Standardizing Calculations and Comparisons

Before comparing observed results to thresholds, align calculation formulas. Two dashboards can display different numbers due to differing aggregations, denominators, or timeframes.

### Rates and Denominators

Example success rate:

\[
\text{Success Rate} = \frac{\text{Successful eligible operations}}{\text{Total eligible operations}} \times 100\%
\]

Define eligible operations explicitly. Never strip failed requests from the denominator if they belong to the measured journey.

### Percentiles and Distributions

p95 latency means 95% of samples fall at or below that latency value under the chosen calculation method. Never average per-minute p95 values to represent a whole-window p95 if the criterion requires the overall percentile.

Also examine:

- Median and p90/p95/p99.
- Histogram buckets and resolution.
- Sample counts.
- Breakdown by endpoint, region, and tenant.
- Outliers and long-tail behavior.

### Measurement Windows

A 30-day rolling SLO cannot be proven by a 10-minute load test. Short tests provide evidence for specific performance criteria, not long-term availability windows.

Specify:

- Required window.
- Actual observed window.
- Handling of missing-data intervals.
- Whether maintenance or planned downtime is excluded.
- Start/end timestamps and timezone.

### Unit Standardization

Ensure all sources use matching units: milliseconds/seconds, bytes/GiB, requests/second, transactions/minute, or percentages. Avoid confusing decimal vs. binary units, or percentage vs. percentage points.

### Multi-Dimensional Comparison

Never compare only a global aggregate. For partitioned services, break down:

- By region/zone.
- By endpoint/business operation.
- By tenant or customer tier.
- By version.
- By dependency.
- By time and workload phase.

A global aggregate can easily mask a failing partition.

## 8. Reconciling Functional and Data Criteria

Functional acceptance verifies correct business behavior and outcomes—not just API success status codes.

### Business Journeys

For each journey:

- Are preconditions and inputs valid?
- Do steps execute in required order?
- Does the final state match business expectations?
- Do side effects occur the exact intended number of times?
- Is data consistent across services?
- Are deadlines or freshness objectives met?
- Are errors/timeouts handled per contract?

### Data Correctness

Reconcile:

- Schemas and constraints.
- Referential integrity.
- Duplicates and idempotency.
- Ordering and eventual consistency.
- Source-to-downstream reconciliation.
- Data retention, deletion, and masking.
- Migration compatibility and rollback.

Never treat HTTP 200 as proof of transaction success without verifying business state.

### Async Processing

For queues/workers, compare:

- Arrival rates vs. completion rates.
- Backlogs and oldest message age.
- Retry counts and retry age.
- DLQ counts and poison messages.
- Duplicate handling and idempotency.
- Processing deadlines and business completion.

A high-throughput worker whose critical messages routinely miss deadlines still fails business criteria.

## 9. Reconciling SLIs/SLOs and Performance

Performance results must tie to journeys, workloads, and test conditions. The goal is confirming the service meets demand under expected conditions with headroom for variance.

### Availability

Define:

- Is success counted per request or per business transaction?
- How are client, server, and dependency errors treated?
- Are partial outages reflected?
- Are measurement windows and samples adequate?
- Is the SLI measured internally or user-facing?

### Latency

Compare percentiles by operation and region. Factor in critical-path dependency latency, queue wait times, and async processing durations if business journeys outlive the HTTP response.

### Error Rates

Classify:

- Legitimate user/business rejections.
- Validation errors.
- Application/server errors.
- Dependency errors.
- Timeouts/cancellations.
- Retry exhaustion.
- Partially completed operations.

Never lump all 4xx/5xx responses together when criteria distinguish them.

### Saturation and Capacity

Reconcile:

- CPU/memory and throttling.
- Connection pools, thread pools, and file descriptors.
- Database connections, locks, and storage latency.
- Queue depth, consumer lag, and worker concurrency.
- Network bandwidth and connection limits.
- Autoscaling reaction times.
- Dependency quotas and rate limits.

### Error Budgets

If SLOs use error budgets, compute budget consumed within the exact measurement window. Separate test-consumed budget from production budget. Never merge them into one figure.

## 10. Reconciling Operational Criteria

A service can pass functional/performance tests yet remain unready for operations. Reconcile detection, investigation, response, and recovery capabilities.

### Ownership and On-Call

- Are owners identified and reachable?
- Are primary/secondary scheduled for the exact hours?
- Do pages reach the right person with acknowledgement?
- Do escalations trigger on non-response?
- Do backups hold access and drill experience?

### Alerts and Observability

- Did alerts fire in test scenarios?
- Are severities and routing accurate?
- Do dashboards isolate service, region, and dependency?
- Do logs/metrics/traces share correlation context?
- Are runbook links accessible?
- Does the telemetry pipeline detect lost monitoring data?

### Runbooks and Incident Response

- Are runbooks at the right version with safe verification steps?
- Can on-call execute without relying on one lone expert?
- Are stop conditions and escalations clear?
- Are incident commanders and comms paths available?
- Do handoffs include complete state and next actions?

### Backups and Recovery

- Do backup jobs succeed with proper retention?
- Have restores run with data integrity verified?
- Do actual RTO/RPO meet targets?
- Have failover/failback been exercised?
- Can post-recovery reconciliation complete?

### Security and Access

- Is least privilege tested with real identities?
- Does break-glass enforce approvals, MFA, expiry, and auditing?
- Are secrets/certificates valid with rotation plans?
- Are audit events generated and retrievable?
- Do security alerts route to the right owners?

### Release and Rollback

- Do artifact/config versions match the plan?
- Is the change approved?
- Are rollback triggers measurable?
- Did rollback rehearsals meet criteria?
- Can migrations roll forward or restore safely?
- Does post-deployment verification have an owner?

## 11. Reconciling Dependencies and Vendors

Dependencies carry their own SLAs, yet go-live criteria must reflect end-to-end service experience.

### Dimensions to Compare

- Availability and partial degradation.
- Latency and timeouts.
- Quotas, concurrency, and burst limits.
- Error mapping and throttling.
- Support response and escalation.
- Maintenance/deprecations.
- Data durability, RTO/RPO, and recovery.
- Regions/failure domains and fourth-party dependencies.

### Vendor SLAs Do Not Replace Internal SLIs

A vendor may report SLA-compliant availability while your service fails due to client timeouts, quotas, networking, or misconfiguration. Use synthetic monitoring and internal telemetry to verify real operations.

### Alternative Evidence

If direct dependency testing is impossible, inspect contracts, status histories, synthetic results, architecture reviews, or sandbox tests. State scope and limits clearly. Never mark a production path passed using only sandbox evidence.

## 12. Assessing Result Stability

A single result may pass through luck, tiny samples, or light workloads. For critical criteria, evaluate variance and repeatability.

### Repeating Tests

- Re-run tests exhibiting variability.
- Hold builds/configs constant or document differences.
- Compare outcomes across runs.
- Document flaky behavior and unexplained causes.
- Never cherry-pick only the best run.

### Sample Size and Confidence

A 100% success rate across 20 requests carries far less confidence than 100% across millions. Record sample counts and durations. Where statistical evaluation is needed, pick methods and confidence levels suited to the risk.

### Variance and Outliers

Examine:

- Standard deviations or distribution spreads where useful.
- Percentiles and tail latencies.
- Warm-up times and caching effects.
- Traffic mixes.
- Autoscaling lag.
- Dependency fluctuations.
- Test harness bottlenecks.

If one run fails, never ignore it simply because the next passes. Explain the variance and confirm whether criteria require every run to pass or a specified pass ratio.

### Comparing Baselines

Compare against:

- Acceptance thresholds.
- Pre-change baselines.
- Current production versions.
- SLOs and error budgets.
- Prior load/failure tests.

A build can sit under threshold yet regress sharply from baseline. That warrants investigation even before absolute thresholds fail.

## 13. Classifying Evaluation Outcomes

Use consistent statuses so missing data or failed checks are never obscured.

| Status | Meaning | Next Action |
|---|---|---|
| Pass | Result meets criterion with valid evidence | Reviewer verifies and archives evidence |
| Fail | Result fails criterion | Log defect/finding, assess risk, and retest |
| Partial | Part of scope passes, part does not | Document passed/failed scope and constrain rollout if viable |
| Inconclusive | Results or evidence insufficient to conclude | Collect more data or pick another method |
| Blocked | Cannot execute due to prerequisite/dependency | Clear blocker or assess residual risk |
| Not Run | Not yet executed | Schedule or decide exception |
| N/A | Criterion inapplicable, with rationale | Reviewer confirms applicability |
| Accepted Risk | Unmet, yet residual risk accepted by authority | Track mitigations and expiries |

### Partial Is Not Pass

If region A passes while region B has not run, overall status must be `Partial` or `Inconclusive` per rules—never `Pass` for the whole service.

### N/A Is Not a Shortcut

`N/A` requires applicability conditions rooted in the service profile plus reviewer sign-off. If applicability itself is uncertain, mark `Inconclusive` or `Blocked`.

### Accepted Risk Does Not Alter Observed Results

Preserve original `Fail`/`Partial`/`Blocked` statuses and record the risk decision separately. Future reviewers must clearly see what was verified versus what was accepted as risk.

## 14. Evaluating Deviations and Tolerances

Not all deviations carry equal impact. Distinguish pre-defined tolerances from thresholds proposed only after seeing failures.

### Deviation Record

Record:

- Criterion ID and version.
- Expected result/threshold.
- Actual result.
- Deviation magnitude.
- Affected scope and duration.
- Data sources and limitations.
- Confirmed cause or hypothesis.
- Risk/impact.
- Mitigation.
- Owner, due date, and decision authority.

### Tolerance Bands

Some criteria pre-define tolerance zones, e.g.:

- Target: p95 latency ≤ 700 ms.
- Warning band: > 700 ms to 750 ms.
- Fail threshold: > 750 ms.

When using warning bands, specify conditions and reviewers upfront. Never invent tolerance bands post-failure without formal approval and impact analysis.

### Separating Deviations from Measurement Errors

When results look anomalous, check:

- Were queries or aggregations accurate?
- Did clocks or telemetry skew?
- Did the test harness bottleneck?
- Did the environment change?
- Were samples dropped or duplicated?

Classify as a measurement error only with proof. Never dismiss adverse results as "noise."

## 15. Handling Failed Results

Failed results must convert into trackable actions.

### Categorizing Causes

- Product defect.
- Configuration error.
- Environment mismatch.
- Dependency/vendor limitation.
- Capacity/performance bottleneck.
- Missing operational control.
- Invalid test/data/harness.
- Requirement/criterion conflict.
- Evidence/telemetry gap.

### Handling Workflow

1. Preserve raw execution records and evidence.
2. Identify impacted criteria, risks, and scope.
3. Classify severity/priority.
4. Establish confirmed causes and hypotheses.
5. Assign owners, mitigations, and due dates.
6. Define required tests/retests.
7. Assess go-live schedule impact.
8. Re-review outcomes and residual risks.

### Retesting

After fixes:

- Record new build/config versions.
- Re-run failed criteria.
- Run related regression checks.
- Compare before/after outcomes.
- Gather fresh evidence.
- Obtain reviewer sign-off.

Never overwrite prior failed results. History must show failures occurred and how they were resolved.

### When Fixes Cannot Land Yet

Consider:

- Scope/capability reduction.
- Feature flags or degraded modes.
- Canary rollouts.
- Extra monitoring and staffing.
- Deferring go-live.
- Accepting residual risk if policy permits.

All options require decision authority and explicit conditions. Never deploy workarounds introducing greater data or security risks.

## 16. Aggregating Results by Gate and Risk Level

A dashboard showing 95% items passed can still be unready if the remaining 5% holds a data or security hard gate. Aggregate by gate and risk tier, not raw completion percentage.

### Aggregation Dimensions

- Applicable criteria counts and statuses.
- Mandatory gates pass/fail/blocked.
- Findings by Critical/High/Medium/Low.
- Residual risks and active risk acceptances.
- Evidence gaps and expired evidence.
- Verified scope.
- Open defects and retest status.
- Owners, due dates, and blockers.
- Readiness of on-call, support, and recovery.

### Reference Decision Matrix

| Results | Mandatory Gates | Residual Risk | Recommended Decision |
|---|---|---|---|
| All met | Pass | Within tolerance | Go |
| Minor advisories unmet | Pass | Has owner and plan | Go with actions |
| Bounded gaps with guardrails | Pass or permitted exception | Accepted by proper authority | Conditional Go |
| Critical gate fails | Fail | Uncontrollable | No-go |
| Key evidence missing | Undetermined | Insufficient basis | Deferred/No-go per policy |
| Partial region/capability unmet | Partial | Scope can be restricted | Go strictly within proven scope if approved |

### Never Average Away Hard Gates

A service can pass dozens of items yet still fail deployment conditions if it cannot restore data or detect security incidents. Evaluate hard gates independently.

## 17. Reconciling Results During Canary and Progressive Rollout

Go-live often unfolds across stages. Each stage requires distinct criteria and conditions to expand or stop.

### Before Canary

- Mandatory gates passed.
- Artifacts/configs verified.
- Current production baselines saved.
- Canary scope and traffic limits defined.
- Dashboards/alerts and on-call ready.
- Rollback triggers and authorities defined.

### During Canary

Compare:

- Error rates and latency vs. baseline.
- Business transaction success.
- Saturation and dependency behavior.
- Queue age/backlogs.
- Data correctness and side effects.
- Alert volume and actionable pages.
- Metrics by region/tenant/version.

### Expansion Criteria

Expand only when:

- Measurement window meets planned duration.
- Metrics sit within limits.
- Zero critical incidents or data integrity issues.
- Zero unexpected alert noise or saturation.
- Owners/reviewers verify evidence.

### Stop/Rollback Criteria

- SLIs cross stop thresholds.
- Business transactions fail or corrupt data.
- Dependency throttling or retry storms.
- Error budget burn breaches policy.
- Alerts/telemetry stop reporting.
- No accountable owner available to handle issues.

Never expand simply because canary "generated no complaints." Check telemetry and business results across the proper window.

## 18. Post-Go-Live Result Reconciliation

Certain criteria can only be fully verified in production. Post-rollout, reconcile actual production behavior against approved criteria and baselines.

### Production Verification

- Synthetic journeys from representative network paths.
- Real-user/business transaction metrics.
- SLIs/SLOs and error budgets.
- Capacity, autoscaling, and quotas.
- Dependency latency/errors/throttling.
- Queue backlogs and processing deadlines.
- Alert routing and on-call acknowledgements.
- Data consistency and reconciliation.

### Observation Windows

Define upfront:

- Monitoring duration.
- Minimum traffic or transaction volumes.
- Required business cycles to cover.
- Accountable owners.
- Criteria to expand, hold, or roll back.
- How to close enhanced monitoring.

One error-free hour is insufficient for services running nightly batches or weekly settlements.

### Baseline Comparison

Retain baselines for both old versions and new candidates. Track shifts in:

- Latency distributions.
- Error rates and business success.
- Resource utilization.
- Dependency behaviors.
- Queue completion and freshness.
- Alert volumes.

If traffic or external conditions differ, note that context before claiming regressions or improvements.

## 19. Writing the Reconciliation Report

The report must enable readers who did not run tests to understand criteria, results, evidence, deviations, and decision impacts.

### Report Structure

- Service/release/environment/scope.
- Evaluation date and participants.
- Artifact/config baselines.
- List of criteria and sources.
- Observed results and measurement windows.
- Evidence references.
- Evaluation statuses.
- Deviations, defects, blockers, and limitations.
- Residual risks and risk acceptances.
- Gate summary.
- Go/no-go recommendation.
- Owners, actions, and due dates.
- Decision authority and sign-off.

### Results Table

| Criterion | Expected | Actual | Status | Evidence | Owner |
|---|---|---|---|---|---|
| AC-01 Availability | Per approved SLO | Measured value and window | Pass/Fail | Dashboard/report | SRE |
| AC-02 p95 latency | Approved threshold | Percentile and samples | Pass/Fail | Load report | Performance owner |
| AC-03 Restore | Target RTO/RPO | Duration and integrity result | Pass/Fail | Restore report | Data owner |
| AC-04 Alert routing | Primary/secondary receive properly | Paging event | Pass/Fail | Paging record | Operations |

Never populate production reports with illustrative numbers. Actuals must pull from verified sources.

### Executive Summary

Summarize:

- Verified scope.
- Gates passed/failed.
- Open Critical/High risks.
- Key evidence gaps.
- Recommendations and conditions.
- Decision authority.

Never present a raw overall pass percentage while hiding gate failures and risks.

## 20. Example: Reconciling Go-Live Results for Order Service

Assume Order Service handles order creation, payments, database persistence, and inventory worker events. The acceptance plan sets criteria for business journeys, latency, queues, restores, alerts, and rollbacks.

### Collected Results

| Criterion | Expected | Actual | Assessment |
|---|---|---|---|
| Create-order journey | Order/payment state consistent | E2E tests and reconciliation pass | Pass |
| p95 create-order latency | ≤ 800 ms under peak profile | 760 ms, sufficient samples per plan | Pass |
| Payment dependency | Errors/timeouts within limits | Some timeouts rise during bursts | Fail or Partial per rule |
| Queue oldest age | Within critical deadline | p99 age breaches threshold in burst | Fail |
| Database restore | Meets RTO/RPO | Restore not yet run on candidate version | Blocked/Inconclusive |
| Alert routing | Pages primary, escalates secondary | Simulation passes | Pass |
| Rollback | Restores stable version and verifies txns | Rehearsal passes | Pass |

### Analysis

- Functional journeys pass under normal load, yet dependency timeouts rise under bursts.
- Queue backlogs show workers do not drain fast enough during bursts.
- Restores have not executed on the candidate version, leaving recovery evidence incomplete.
- Alert routing and rollback rehearsals are verified.

Pass counts alone cannot justify launch readiness when restore is a mandatory gate and queue deadlines affect business-critical transactions.

### Options

1. Defer production to tune retries/concurrency, re-run burst tests, and run restore drills.
2. Restrict rollout to non-critical write paths if architecture and business allow.
3. Conditional Go only if policy allows, queue guardrails function, restore gap violates no hard gate, and authorized risk owners accept.

### Illustrative Decision

Since restore is a hard gate by criticality, the decision is No-go for the production write path until restore evidence passes. The team tunes retries/concurrency, verifies queue draining, and runs restore on the candidate version. Once reviewers confirm fresh evidence, ORR reopens.

This illustrates reading results alongside criteria, scope, risks, and gates; strong results elsewhere cannot offset an unmet mandatory condition.

## 21. Sample Acceptance Evaluation Record

This YAML template shows storing expected criteria, observed results, evidence, and evaluations distinctly:

~~~yaml
acceptance_evaluation:
  id: "EVAL-ORDER-GOLIVE-008"
  service: "order-service"
  release: "3.4.0"
  environment: "pre-production"
  evaluated_at: "2026-12-01T09:00:00Z"
  evaluator: "reliability-validation-owner"
criteria:
  - criterion_id: "AC-PERF-01"
    source: "order-service-slo"
    scope:
      operation: "create-order"
      region: "primary"
      workload: "peak-profile-v2"
    expected:
      metric: "p95_latency_ms"
      operator: "<="
      threshold: 800
      window: "15m"
    observed:
      value: 760
      sample_count: 120000
      window_start: "2026-12-01T08:00:00Z"
      window_end: "2026-12-01T08:15:00Z"
    status: "pass"
    evidence_ref: "LOAD-REPORT-ORDER-882"
    reviewer: "performance-reviewer"
  - criterion_id: "AC-REC-01"
    source: "approved-recovery-objective"
    expected:
      rto_minutes: 30
      rpo_minutes: 5
    observed: null
    status: "blocked"
    blocker: "Restore exercise not run on candidate version"
    owner: "database-service-owner"
decision:
  recommendation: "no-go"
  authority: "release-go-no-go-authority"
  rationale: "Mandatory recovery criterion remains unverified"
  next_review_condition: "Restore exercise and data validation pass"
~~~

IDs, thresholds, times, and role names are illustrative. In real systems, pull expected thresholds from approved sources and point observed values to original reports.

## 22. Evidence Required in Operational Readiness Review

ORR must confirm actual results were compared against criteria at the right version and scope with decision-grade evidence.

| Evidence | What to Verify |
|---|---|
| Acceptance criteria register | Sources, versions, scope, thresholds, and gates |
| Release baseline | Commits, artifacts, configs, schemas, and dependency versions |
| Execution records | Run IDs, environments, workloads, timestamps, and executors |
| Observed result reports | Raw results, aggregations, samples, and measurement windows |
| Evidence register | Sources, provenance, timestamps, access, and reviewers |
| Scope/equivalence assessment | Gaps between test environments and target production |
| Evaluation matrix | Expected, actual, status, deviations, and owners |
| Defect/deviation register | Findings, severities, mitigations, retests, and due dates |
| Risk acceptance | Residual risks, approvers, guardrails, and expiries |
| Go-live report | Gate summary, recommendations, and decision authorities |
| Canary/production observation plan | Metrics, windows, owners, and stop/rollback triggers |
| Sign-off/decision record | Decisions, scope, conditions, and referenced evidence |

### ORR Questions

- Do criteria come from valid, current sources and versions?
- Do expected and observed share scope, units, timeframes, and measurement methods?
- Do results match the exact release candidate and configuration?
- Are samples, workloads, and environments sufficiently representative?
- Does evidence have valid provenance, integrity, and freshness?
- Do Fail, Partial, Blocked, and Inconclusive statuses stay intact?
- Do deviations carry risks, owners, mitigations, and retest plans?
- Do mandatory gates pass or hold valid approved exceptions?
- Are residual risks accepted by authorized owners?
- Does canary/production observation define metrics, windows, and stop triggers?
- Can decision makers trace conclusions directly back to evidence?

If expected criteria or observed results are untraceable, ORR has no basis to record that criterion as Pass.

## 23. Pre-Closure Go-Live Reconciliation Checklist

Before submitting the decision:

- [ ] Sources and versions of acceptance criteria verified.
- [ ] Mandatory gates, objectives, conditional, and advisory items classified.
- [ ] Criterion and observed result scopes normalized.
- [ ] Release baseline captures artifact, config, schema, and dependency versions.
- [ ] Measurement windows, timezones, units, and aggregations specified.
- [ ] Actual results carry sources, run IDs, samples, and metadata.
- [ ] Evidence verified for provenance, integrity, completeness, and freshness.
- [ ] Workload/environment differences evaluated for representativeness.
- [ ] Functional/data correctness verified at business level.
- [ ] SLIs/SLOs, latency, errors, saturation, and capacity reconciled.
- [ ] Alerts, on-call, runbooks, recovery, and rollbacks hold exercise results.
- [ ] Dependency/vendor quotas, support, and failure behaviors reviewed.
- [ ] Pass/Fail/Partial/Blocked/Inconclusive/N/A/Accepted Risk distinguished cleanly.
- [ ] Deviations and defects carry owners, severities, mitigations, and retests.
- [ ] Critical gates never offset by aggregate pass percentages.
- [ ] Risk acceptances carry authority, scope, expiries, and guardrails.
- [ ] Canary/production observations define windows, owners, and stop triggers.
- [ ] Reports and decision records link directly to evidence.

## Conclusion

Reconciling observed results against acceptance criteria requires shared definitions of scope, versions, workloads, time, and measurement methods. Evidence must be sourced, fresh, representative of the proven condition, and independently verifiable. Outcomes must retain true Pass, Fail, Partial, Blocked, or Inconclusive states; risk acceptance decisions are recorded separately by authorized owners.

When expected criteria, observed results, deviations, residual risks, and go-live decisions link cleanly, ORR can establish whether the service meets deployment conditions or needs remediation. Post-go-live, those same criteria and baselines continue guiding canary tracking, production verification, and safe expansion or rollback decisions.
