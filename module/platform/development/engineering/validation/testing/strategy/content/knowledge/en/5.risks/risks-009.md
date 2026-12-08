# Tracking Residual Risk After Verification Activities

## 1. Why Does Risk Remain After Verification?

Verification activities—such as testing, design reviews, code analysis, security checks, user trials, or recovery drills—gather evidence about product quality. However, verification results cannot prove that every bug has been found or every operating condition simulated. Risk may still exist due to limited test scope, unrepresentative data, non-production environments, external dependencies, new changes, or unidentified scenarios.

**Residual risk** is the portion of risk that still exists after applying treatments and verification. Tracking residual risk helps the team understand what can still go wrong, what consequences might result, which signals indicate rising risk, and who must act when conditions change.

Within **VALIDATION_TESTING_STRATEGY**, tracking residual risk bridges verification outcomes with release and operational decisions. A test report listing only pass/fail counts is insufficient to answer whether the product is safe to ship. Stakeholders need to know which risks declined, which did not, the limitations of evidence, and which risks are conditionally accepted.

For example, load tests passing thresholds in a production-like environment are solid evidence for the executed scenario. They do not automatically prove the system survives multi-fold traffic spikes, simultaneous multi-region failures, or erratic vendor behavior. Those gaps must be documented and monitored according to impact.

## 2. Distinguishing Inherent Risk, Residual Risk, and Occurred Issues

Three concepts must be used consistently:

| Concept | Meaning | Example |
|---|---|---|
| Inherent risk | Risk level before considering specific control measures | If payment retries are handled wrongly, buyers may be charged twice |
| Residual risk | Risk level after applying controls and evaluating evidence | Idempotency and reconciliation were tested, yet risk of error remains from inconsistent vendor responses |
| Issue/incident | An event that has occurred and requires handling | Duplicate charge transactions occurred in the live environment |

Risks are typically phrased in terms of cause, event that may occur, and consequence: "Due to [cause], [event] may occur, leading to [consequence]." This phrasing helps the team choose appropriate controls and indicators.

Example: "Due to test data not covering legacy records with unusual formats, migration may skip certain fields, leading to corrupted customer profiles post-release."

Once an event has occurred, initiate defect or incident handling while updating the risk profile if the root cause could trigger further events. Do not use a "risk" status as a substitute for managing a known defect.

### 2.1. Residual Risk Is Not Synonymous with Unfixed Bugs

Known bugs are one source of risk, yet residual risk is broader. A system can have zero known severe defects and still carry risks from:

- Untested branches or branches verified only with sparse data.
- Differences between test environments and production environments.
- External systems, vendors, or user devices beyond team control.
- Limitations of tools, observability data, or verification methods.
- Changes in config, load, architecture, or requirements after testing.
- Emergent behaviors when multiple components interact concurrently.

Therefore, a closed bug list cannot replace a risk profile. Conversely, a conditionally accepted bug must still link to its risk, mitigations, and remediation deadline.

## 3. Assessing Risk After Verification

### 3.1. Defining Risk and Impact Scope

Each risk should have a concrete statement specifying cause, event, and consequence. Identify affected components, business flows, user groups, data types, versions, and environments. Avoid generic phrasing like "system may be unstable" or "there is a security risk."

More concrete example: "When the identity service responds slowly and the application retries requests, session state may update inconsistently across the two services, forcing users to log in again or executing an action twice."

### 3.2. Assessing Likelihood and Impact

Risk assessment must consider at least two dimensions: likelihood of occurrence and severity of consequences if it occurs. Detectability, recoverability, blast radius, and uncertainty can be added. Use an organization-wide consistent scale, such as low, medium, high, and critical.

| Level | Likelihood – illustrative interpretation | Impact – illustrative interpretation |
|---|---|---|
| Low | Rare under observed conditions; multiple reliable control layers exist | Minor, local effect; easy recovery and negligible user impact |
| Medium | May occur when certain specific conditions arise | Disrupts part of a journey; requires planned intervention or workaround |
| High | Appeared in testing/operations or triggering conditions are fairly common | Significant impact on many users, data, operations, or service commitments |
| Critical | Clear trigger conditions, weak controls, or signs the event can recur | Can cause data loss, major financial damage, security/compliance breaches, or widespread outage |

This is a reference scale. Organizations must define thresholds and examples per product. When using a probability/impact matrix, retain both component ratings and assessment rationale. Composite scores must not obscure critical consequences or mandatory requirements.

Do not assign exact probabilities without supporting data. Record "insufficient data", state assumptions, and plan to gather further evidence. Missing data does not equal low probability.

### 3.3. Re-Evaluating Control Effectiveness

After running tests or mitigations, determine how much the controls actually reduced risk. Check:

- Were controls deployed properly on the target version and environment?
- Did verification cover the exact scenario and risk triggers?
- Are results reproducible, with enough data to draw conclusions?
- Are there bugs, exceptions, skipped tests, or flaky tests eroding evidence reliability?
- Can controls be disabled by config, access permissions, changes, or external dependencies?
- Are operational signals indicating the risk is still happening or trending upward?

A passing test only supports conclusions within the executed conditions. If tests only simulated one vendor in a sandbox, do not conclude all real vendor failure modes are eliminated. Document this limitation in the residual risk assessment.

### 3.4. Determining the Residual Risk Level

Reassess likelihood and impact after factoring in control effectiveness. Compare against the risk appetite/tolerance agreed by the organization or product owner. Classify outcomes clearly:

- **Controlled within threshold:** current evidence shows residual risk sits within acceptable bounds with suitable monitoring.
- **Conditionally accepted:** risk is accepted within a specific scope, timeframe, and conditions, with added controls and an approver.
- **Needs further mitigation:** current measures are insufficient; additional testing, design changes, release limits, or tighter controls are needed.
- **Unacceptable:** risk exceeds thresholds or breaches mandatory conditions; release must halt, scope shrink, or escalate for decision.

Do not automatically lower risk levels simply because passing test counts rose. Evaluate test quality, risk-based coverage, data representativeness, and real-environment evidence.

## 4. Linking Risks to Controls and Evidence

Risk records need traceability from cause to handling decisions. A useful linkage chain is:

```text
Quality needs / objectives
          |
          v
Risk (cause -> event -> consequence)
          |
          v
Preventive / detective / recovery measures
          |
          v
Verification activities and pass criteria
          |
          v
Evidence, limitations, and outcomes
          |
          v
Residual risk assessment
          |
          v
Accept / mitigate / limit / halt release
          |
          v
Indicators, thresholds, and monitoring actions
```

| Element | Question to answer | Example evidence |
|---|---|---|
| Risk | What could happen and what is the consequence? | Risk record tied to business flow and affected assets |
| Controls | What prevents, detects, or reduces consequences? | Idempotency mechanism, authorization, rate limits, backups |
| Verification | How are controls confirmed? | Integration tests, negative tests, load tests, recovery drills |
| Results | Which conditions passed or failed? | Run reports, logs, reconciliation data, review minutes |
| Limitations | What does the evidence not cover? | Unchecked environments, versions, loads, data, or branches |
| Residual risk | After controls, what is the risk level and why? | Assessment of likelihood, impact, assumptions, and uncertainty |
| Monitoring | What signals show the risk is shifting? | Risk indicators, alert thresholds, on-call owner, and handling workflow |

If a key control remains unconfirmed, the record must reflect that clearly. Never mark a control effective merely because design docs claim it exists; deployment and operational evidence are required.

## 5. Designing Indicators to Track Residual Risk

Residual risk must be monitored through observable signals tied to data sources and corresponding actions. Combine leading indicators—early warnings of conditions that could raise risk—with lagging indicators—reflecting events that have already occurred.

| Risk group | Trackable indicators | Action when signals worsen |
|---|---|---|
| Functional quality | Severe post-release defects, failed transaction rate, recurring defects on core flows | Analyze root cause, add regression tests, throttle or disable affected flow |
| Performance and load | p95/p99 latency, throughput, timeout rate, resource utilization | Adjust capacity, rate-limit, optimize bottlenecks, and re-run representative tests |
| Reliability | Service error rate, downtime, SLO breaches, recovery time | Trigger incident workflow, assess error budget, check redundancy and recovery |
| Security and privacy | New vulnerabilities, anomalous access alerts, authorization bugs, risky dependency updates | Assess severity, patch, revoke permissions, or pause related feature |
| Data integrity | Reconciliation mismatches, invalid records, duplicate events, migration errors | Stop affected batch processing, reconcile, restore, or run controlled data repair |
| External integrations | Error response rate, timeouts, latency, and API contract changes | Trigger controlled retries, fallback queues, reconciliation, and vendor coordination |
| Recoverability | Backup outcomes, actual restore time, drill failures, replica freshness | Fix backup procedures, re-drill, and assess RTO/RPO compliance |
| Test reliability | Flaky test rate, skipped tests, pipeline feedback time | Fix tests, restore check gates, and re-evaluate evidence confidence |

Indicators need exact definitions. For example, "failed transaction rate" must separate technical errors from legitimate bank declines or user-initiated cancellations. If definitions change, record when and how they shifted so trend comparisons do not skew.

### 5.1. Setting Warning and Action Thresholds

Every critical indicator should have at least:

- **Baseline:** normal value or trend under defined conditions.
- **Warning threshold:** signal showing risk is increasing and needs investigation.
- **Action threshold:** condition requiring concrete steps, such as shedding load, disabling a feature, halting release, or triggering incident response.
- **Measurement window:** duration and aggregation method to avoid overreacting to a single sample or missing sustained trends.
- **Owner and response time:** alert recipient, evaluation window, and handling channel.

Thresholds should reflect quality goals, baseline data, risk levels, and response capacity. For instance, a service with an SLO on request success rate can use error budget burn rate as a warning signal. When the error budget burns quickly, the team slows changes or prioritizes reliability per operational policy.

Do not set arbitrary thresholds or create alerts with no responder. Overly sensitive alerts cause fatigue; overly loose alerts delay detection. Review thresholds using real data and after every notable incident.

### 5.2. Tracking Both Leading and Lagging Signals

Leading indicators can include major changes lacking impact testing, dependencies nearing end-of-support, skipped test rates, remaining resource headroom, backup freshness, or open non-expired exceptions. These signals enable action before incidents occur.

Lagging indicators can include production escapes, SLO violations, data loss, erroneous transactions, security incidents, or actual recovery durations. They reflect materialized risks and must feed back into updating assessments, controls, and test plans.

A single indicator rarely suffices. For instance, falling production bug counts may reflect fewer releases rather than better quality. Read indicators alongside change frequency, usage volume, test scope, and user feedback.

## 6. Managing Risk Treatment Actions

When monitoring shows risk crossing thresholds or controls losing effectiveness, define actions. Common treatment strategies include:

| Strategy | Meaning | Example |
|---|---|---|
| Avoid | Change plan or remove the risk-causing condition | Do not ship a feature failing mandatory security requirements |
| Mitigate | Reduce likelihood or consequence severity | Add permission checks, regression tests, rate limiting, or reconciliation |
| Transfer/share | Allocate part of responsibility or impact via contracts/insurance/services | Define vendor liability and service levels; still manage remaining integration risk |
| Accept | Authorized decision to keep risk within agreed bounds | Accept minor display bug for limited users with fix deadline and monitoring |

Transferring risk does not remove the organization's duty toward users or data. Accepting risk is not ignoring it by default; it requires stating rationale, scope, approver, deadline, and re-review conditions.

Each action needs an owner, deadline, completion criteria, and effectiveness evidence. If the action is adding tests, specify scenarios, data, environment, pass criteria, and how risk assessment updates afterward.

### 6.1. Triggers for Reassessment

Do not wait for scheduled review cycles if significant shifts occur. Common triggers include:

- Severe defects, incidents, trending complaints, or SLO breaches appear.
- Indicators cross warning/action thresholds or trend downward continuously.
- Changes in architecture, data, config, permissions, load, or vendors.
- New security vulnerabilities, legal mandates, or contract obligation shifts.
- Controls disabled, failing, monitoring data lost, or key tests skipped.
- Production differs substantially from assumptions used during verification.
- Conditionally accepted risks near expiration or stop meeting approval conditions.

Upon a trigger, the owner determines blast radius, updates risk levels, decides actions, and notifies release/operations leads.

## 7. Roles and Risk Acceptance Governance

Tracking risk requires clear accountability. Roles may vary by organization, yet at minimum define:

| Role | Primary responsibility |
|---|---|
| Risk owner | Maintain risk description, assessment, indicators, actions, and status |
| Testing/validation team | Supply evidence, state test limitations, surface new risks, and verify control effectiveness within test scope |
| Technical/service owner | Implement controls, maintain observability, fix defects, and supply operational data |
| Product/business owner | Assess user and business goal impact, prioritize remediation |
| Security/data/compliance | Advise and decide within specialist domains, define mandatory requirements and non-waivable limits |
| Release authority | Weigh evidence and residual risks to decide release per policy |

Testers are responsible for truthfully reporting results and evidence limitations, yet do not automatically hold authority to accept business or legal risks. Acceptance must come from the role authorized for that risk type under organizational policy.

A risk acceptance decision must record:

- Specific risk and residual risk level at the time of decision.
- Evidence reviewed and remaining limitations.
- Applicable product, user, environment, and version scope.
- Acceptance rationale and existing mitigation measures.
- Approver, decision date, and validity period.
- Indicators, thresholds, breach actions, and revocation conditions.

Never issue perpetual approvals for risks that shift with load, versions, or environments. Reassess whenever acceptance conditions stop holding.

## 8. Examples of Tracking Residual Risk

### Example A: Payment Transactions May Be Recorded Twice

**Risk:** when the payment gateway responds slowly, buyers retry requests and the system may create two transactions.

**Controls and evidence:** the service uses idempotency keys, stores transaction states, and runs reconciliation. Integration tests simulating timeouts, delayed responses, and retries passed on defined scenarios.

**Residual risk:** vendor behavior during widespread outages or out-of-order webhooks is not fully simulated. Passing tests do not eliminate external system risks entirely.

**Monitoring:** rate of transactions in undetermined status, reconciliation mismatches, duplicate request counts, and webhook error alerts. When indicators exceed thresholds, throttle the affected payment flow, route transactions to a reconciliation queue, and trigger vendor coordination workflows.

### Example B: Customer Data Migration

**Risk:** some historical records with null values or legacy formats may convert incorrectly.

**Controls and evidence:** migration tests on a representative dataset, record count checks, checksum verification, and sampling of critical fields. Results showed defined rules were satisfied.

**Residual risk:** rare records absent from the sample set can still fail. Test datasets never cover all historical variants.

**Monitoring:** rejected record count, missing-field rate, reconciliation discrepancies, and per-batch import errors. Roll out in batches, retain backups, pause batches when error thresholds breach, and resume only after finding root causes.

### Example C: Performance Under Traffic Spikes

**Risk:** the service may suffer rising latency or reject requests when traffic exceeds tested levels.

**Controls and evidence:** load tests at normal and projected peaks, testing autoscaling and rate limits. Thresholds in executed scenarios all passed.

**Residual risk:** sustained loads above projections and simultaneous slowdowns across multiple dependencies remain untested.

**Monitoring:** p95/p99 latency, timeout rates, queue depth, CPU/memory, and error budget burn rate. When action thresholds breach, shed load or throttle non-critical features, scale capacity, and reassess before continuing campaigns.

### Example D: Service Recoverability

**Risk:** the service may fail to recover within required timeframes when losing a deployment region.

**Controls and evidence:** backups verified and successfully restored in a dedicated test environment; recovery duration in that scenario met targets.

**Residual risk:** drills did not fully simulate simultaneous failures in the data region and identity system.

**Monitoring:** backup freshness, automated check results, drill recovery durations, dependency errors, and data replication health. Schedule comprehensive drills and define clear escalation criteria if backups fail.

## 9. Residual Risk Record Template

Every risk should have a stable record updatable across the product lifecycle.

| Field | Content to record |
|---|---|
| ID and name | Unique identifier, short risk title |
| Related quality objective | Needs, requirements, or goals potentially affected |
| Risk statement | Cause, event that may occur, and consequence |
| Scope | Components, flows, users, data, version, and environment |
| Inherent risk | Likelihood and impact rating pre-control |
| Control measures | Preventive, detective, mitigating, and recovery measures |
| Verification activities | Scenarios, data, environment, version, and pass criteria |
| Evidence | Results, report links, timestamps, and verifier |
| Evidence limitations | Uncovered areas, assumptions, and uncertainty |
| Residual risk | Post-control likelihood, impact, and rationale |
| Indicators and thresholds | Data source, baseline, warning, and action thresholds |
| Treatment plan | Actions, owner, deadline, and completion criteria |
| Approval | Authorized person, rationale, scope, and decision date |
| Re-review conditions | Trigger events, review timing, or expiration date |
| Status | Open, in progress, conditionally accepted, mitigated, or closed |

Condensed record example:

```yaml
id: RISK-PAY-007
title: "Payment transaction status may remain unknown after timeout"
statement: "Due to provider responses potentially arriving late, transaction statuses may fall out of sync, leading to delayed reconciliation or duplicate processing."
inherent_risk:
  likelihood: medium
  impact: critical
controls:
  - "Idempotency key for transaction creation requests"
  - "Status reconciliation and duplicate webhook handling"
verification:
  - "Test timeouts, retries, and delayed webhooks"
  - "Cross-check transaction logs against provider results"
evidence_limit: "Widespread outages and out-of-order webhooks from the live provider are not fully simulated."
residual_risk:
  likelihood: low
  impact: critical
  decision: conditional_acceptance
indicators:
  - "Rate of transactions in undetermined status"
  - "Count of reconciliation mismatches"
action_threshold: "Exceeds operational threshold approved by service owner"
owner: "Payment service owner"
review_trigger: "Provider API changes or severe payment incidents"
```

The YAML example illustrates structure only. `likelihood` and `impact` levels, action thresholds, owners, and acceptance decisions must be determined from real organizational data and policies. Do not copy example risk ratings into official assessments.

## 10. Periodic Reviews and Status Reporting

Residual risk needs review at meaningful points in the product lifecycle:

- Before release decision gates, when summarizing evidence and exceptions.
- Post-deployment, as live data starts revealing real product behavior.
- During periodic quality, reliability, or safety reviews.
- After incidents, severe bugs, architectural changes, or dependency changes.
- Before a conditional risk acceptance expires.
- When user groups, load scale, data scope, or legal obligations change.

Status reports should focus on changes since the previous review: new risks, rising/falling risks, failing controls, breached indicators, overdue actions, and decisions needing authorized sign-off. Do not merely count open or closed risks; one critical risk can outweigh many low ones.

When closing a risk, document the basis: cause eliminated, control confirmed effective, scope retired, or risk converted into an issue managed under another workflow. Do not close merely because one test activity finished or nobody brings it up anymore.

## 11. Common Mistakes

- **Assuming passing tests mean zero risk:** every verification has limits in scope, data, and environment.
- **Equating residual risk with unfixed bugs:** risk also covers unrealized scenarios and evidence gaps.
- **Lowering risk levels without evidence:** rising pass counts do not automatically prove failure probability dropped.
- **Failing to note verification limits:** readers may mistake evidence from one scenario as a guarantee across all conditions.
- **Using fake-precision scores:** numbers lacking data backing create misleading certainty.
- **Tracking indicators without thresholds or responders:** signals fail to trigger timely action.
- **Tracking only lagging indicators:** teams discover problems after damage occurs while missing early warnings.
- **Accepting risks indefinitely:** operating conditions and exposure can shift after approval.
- **Failing to update after changes or incidents:** stale assessments no longer reflect the live product.
- **Letting testers unilaterally accept all risks:** decisions require proper authority and matching business/technical accountability.

## 12. Residual Risk Tracking Checklist

- [ ] Risk is described by cause, event that may occur, and consequence.
- [ ] Affected scope, users, data, versions, and environments are identified.
- [ ] Inherent risk and residual risk are distinguished.
- [ ] Controls are deployed and backed by effectiveness evidence.
- [ ] Verification results state run conditions, coverage scope, and limitations.
- [ ] Likelihood, impact, and uncertainty are assessed with sound rationale.
- [ ] Residual risk is compared against acceptance thresholds and mandatory requirements.
- [ ] Indicators, data sources, baselines, warning thresholds, and action thresholds are defined.
- [ ] Each indicator has an owner, response time, and corresponding action.
- [ ] Treatment plans have owners, deadlines, and completion criteria.
- [ ] Acceptance decisions have proper authority, scope, and timeframes.
- [ ] Re-review triggers exist following changes or incidents.
- [ ] Records are updated and linked to release/operational decisions.

## Conclusion

Tracking residual risk after verification requires evaluating both the effectiveness and the limitations of executed measures. The team must link risks to controls, validation activities, evidence, and operational indicators; re-evaluate likelihood and impact; define thresholds and accountable owners; and explicitly record acceptance or further treatment decisions. As a result, test outcomes serve as a foundation for release decisions and continuous quality management, rather than a pass/fail report detached from real-world risks.
