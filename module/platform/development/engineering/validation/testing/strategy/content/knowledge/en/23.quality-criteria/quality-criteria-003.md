# Setting Defect Acceptance Thresholds by Impact and Remediability

Not every defect has the same severity, and not every known defect must block a release. A minor layout defect may be annoying without affecting transactions; a rare defect in a refund workflow may cause financial loss or corrupt data; another critical defect may be temporarily mitigated by rolling back a version or switching to a safe operational procedure.

Setting defect acceptance thresholds means defining in advance which types of defects may ship with the product, which must be fixed beforehand, and which may only be accepted with mitigation measures and approval from an authorized person. Decisions must be based on actual impact, scope of influence, detectability, remediability, and residual risk.

A good threshold helps the team make consistent, explainable, and auditable decisions. It does not rely solely on labels like Critical, High, Medium, or Low; it must consider affected users, business consequences, data, security, recovery time, workarounds, and reversibility of the change. Thresholds must also reflect the release context: a defect acceptable in a limited pilot may be unacceptable when rolling out to all customers.

## 1. Distinguishing Severity, Priority, and Acceptability

These three concepts are related yet answer different questions.

- **Severity:** the consequence of a defect if it occurs under defined conditions.
- **Priority:** the urgency and order in which the team needs to resolve the defect relative to other work.
- **Defect acceptability:** whether the residual risk may be allowed to exist in a specific release scope, under what conditions, and with whose approval.

For example, a defect causing an admin page to display the wrong color may have low severity yet high priority if it appears during an important demo tomorrow. A rare defect causing a transaction to be recorded twice may have very high severity even if initial investigation priority requires time to reproduce. A high-severity defect might ship in a limited test scope if controls prevent users from hitting it and an authorized person accepts the risk; that does not reduce the defect's severity.

### Why Should a Single Label Not Be Used?

If the team only has one "defect level" field, decisions easily get muddled. Fixers may prioritize by deadline, while release decision makers need to understand consequences. Reports also struggle to distinguish severe-yet-rare defects from frequent-yet-minor ones.

At minimum, record separately:

- Severity.
- Priority.
- Scope and reproduction conditions.
- Remediability or workaround.
- Residual risk.
- Release decision status.
- Exception approver and review deadline.

## 2. Assessing Defect Impact Across Multiple Dimensions

Impact is not just the number of users seeing the defect. Consider consequences for users, business, data, money, safety, security, compliance, and operations.

### Impact on Users and Core Journeys

Determine:

- Which users are affected: all, a specific role, a customer segment, or a platform.
- How many users or transactions might encounter the defect.
- Whether they can complete their primary goal.
- Whether an understandable and feasible workaround exists.
- Whether the defect causes loss of trust, confusion, or subsequent mistaken actions.
- How long the condition lasts and whether it can recur.

A defect appearing only for one user group can still be critical if that group performs critical business operations or handles sensitive data.

### Impact on Business and Finance

Assess the potential for:

- Lost revenue or erroneous transactions.
- Miscalculated prices, taxes, fees, discounts, or balances.
- Inaccurate payment, refund, or reconciliation records.
- Disrupted work for staff or partners.
- Support costs, manual handling, or chargebacks/reimbursements.
- Delayed service commitments or contractual obligations.

Financial impact is not just the value of a single transaction. A small defect repeated across thousands of transactions can produce major consequences.

### Impact on Data

Data may be:

- Lost or unrecoverable.
- Duplicated or written incorrectly.
- Assigned to the wrong owner.
- Updated inconsistently across systems.
- Exposed beyond permitted authorization boundaries.
- Unable to be reconciled or traced.
- Corrupted in ways only detected long afterward.

Data defects must be assessed carefully because users may not see them immediately. A UI displaying correctly does not prove underlying data is accurate.

### Impact on Security, Privacy, and Compliance

If a defect can expose information, bypass authorization, skip authentication, alter audit trails, or violate legal obligations, it should not be evaluated like a routine functional bug. Apply the corresponding specialist process and examine notification duties, processing restrictions, or disabling the feature.

An operational workaround does not automatically make a security vulnerability acceptable. Assessment by an authorized security and compliance person is required.

### Impact on Safety and Operations

For products affecting devices, health, vehicles, infrastructure, or safety-critical processes, potential consequences must be evaluated under specialized industry standards and procedures. Low likelihood must never be used to downplay severe consequences.

In operational systems, defects can impair monitoring, alerting, or recovery. A defect in a support function can become critical if it prevents the team from detecting another defect.

## 3. Assessing Scope and Probability of Occurrence

Impact is one part of risk. The team also needs to understand occurrence conditions and exposure levels.

Questions to consider:

- Does the defect occur on every execution or only under a specific condition?
- Is that condition common in real-world data?
- Does the defect appear across all platforms or only on a specific browser, device, or version?
- Does it depend on timing, load, event ordering, or concurrent actions?
- How many users, records, or transactions could be affected?
- Can the defect be detected immediately when it happens?
- Can the defect propagate to other services or processes?
- Is there evidence from logs, metrics, past incidents, or tests to estimate this?

Do not assign exact probabilities when data is insufficient. Qualitative levels such as rare, infrequent, likely, and frequent can be used alongside their assessment basis.

### Separating Probability of Occurrence from Detectability

A defect may be rare yet hard to detect. Without logs or reconciliation, the defect can persist for a long time and accumulate consequences. Therefore, detectability should be treated as a separate dimension when assessing risk.

For example, a defect causing an incorrect balance only during partial refunds may not appear in routine testing. Without automated reconciliation, the defect might only be discovered when customers complain.

## 4. Assessing Remediability

Remediability indicates how well the team can prevent, mitigate, reverse, or repair a defect's consequences after it occurs. This is a crucial factor when deciding whether to accept risk within a release scope.

Do not equate "has a workaround" with "remediable". A manual guide may help users continue working without fixing corrupted data. A feature kill switch may stop new errors without recovering already-affected transactions.

### Dimensions to Assess

**Ability to stop further occurrence:** Can a feature flag be turned off, a job stopped, roles restricted, transaction types blocked, or the version rolled back?

**Data recoverability:** Are there backups, logs, event histories, or reconciliation procedures to restore data? Can affected records be identified precisely?

**Reversibility:** Can the change be rolled back safely? Is information lost during conversion? Is the previous version compatible with the current schema?

**Time to remediate:** Can the team recover in minutes, hours, or days? Is that duration within acceptable business thresholds?

**Reliability of workaround:** Can users execute the alternative consistently and accurately? Does the workaround introduce additional risks, costs, or error-prone manual steps?

**Post-remediation verifiability:** Can the team prove data and behavior have returned to normal? Can the entire affected scope be checked or only a sample?

### Distinguishing Measures

| Measure | Purpose | Limitations to Consider |
|---|---|---|
| User workaround | Helps complete tasks by an alternative path | May increase costs and risk of user mistakes |
| Feature flag or kill switch | Prevents users from hitting the defective feature | Does not fix data or transactions already generated |
| Application rollback | Reverts to previous code version | Does not necessarily reverse schema or data changes |
| Roll-forward | Deploys a subsequent fix | Requires testing and monitoring for new impacts |
| Backup and restore | Restores data or state | May lose data generated after the backup point |
| Data reconciliation and repair | Finds and fixes affected records | Requires identifying exact scope and repair rules |
| Re-running jobs or events | Completes interrupted processing | Requires idempotency and avoiding duplicate processing |
| Limiting release scope | Reduces exposed users or transactions | Does not eliminate the defect and requires close monitoring |

A measure only counts as remediability when the executor, trigger conditions, timing, required permissions, and verification method are defined. An unrehearsed plan without evidence should be treated only as an assumption.

## 5. Distinguishing Workaround, Remediation, and Recovery

These three concepts are often used interchangeably but carry different meanings.

- **Workaround:** a temporary way to bypass or reduce impact so users or systems can continue operating.
- **Remediation:** action to fix the root cause or prevent the defect from continuing to occur.
- **Recovery:** restoring the service, data, and operations to an acceptable state after an incident.

For example, if a refund operation creates duplicate transactions:

- Workaround may be pausing automated refunds and routing requests to a manual processing queue.
- Remediation is fixing idempotency logic and checking state update conditions.
- Recovery is reconciling issued transactions, identifying duplicate refunds, and resolving them via financial procedures.

Having a workaround does not mean the defect is fixed. Having a fix does not mean affected data is recovered. Acceptance decisions must consider all three.

## 6. Building a Severity Scale with Clear Criteria

Organizations should define a consistent severity scale. Four or five levels can be used. The example below uses four levels for ease of application; specific names and thresholds must be adapted to the product.

| Level | Impact Description | Example |
|---|---|---|
| S1 – Critical | Causes data loss, widespread transaction errors, sensitive data exposure, critical privilege escalation, or halts core functionality with no safe recovery | Users can view another account's data; payments debited twice |
| S2 – High | Significantly disrupts critical workflows, affects many users, or causes data corruption that is fixable but requires substantial handling | Cannot create orders for a large customer segment; reconciliation wrong though identifiable and fixable |
| S3 – Medium | Limited impact affecting part of a function or user group; feasible workaround exists at acceptable cost | Report filter fails under one condition; users can complete via another path |
| S4 – Low | Minor impact, mainly cosmetic or convenience, no effect on data or core workflows | Inconsistent UI spacing; typo in a secondary message |

### Rules for Escalating Severity

Do not rely solely on the number of affected users. A narrow-scope defect can still be S1 if it exposes data, causes unrecoverable data loss, or affects safety.

Severity can be escalated when:

- Impact involves money, permissions, sensitive data, or legal obligations.
- The full scope of affected records cannot be determined.
- The defect can spread or recur automatically.
- No safe way exists to stop it.
- Detectability is low and consequences can accumulate.
- The workaround risks causing secondary defects.

### Specifying Applicability Conditions

Severity should be tied to occurrence conditions and evidence. For example: "S2 when a user with role X performs action Y on a record already in state Z; no impact observed on other roles." This description avoids overly broad or overly narrow assessments.

## 7. Combining Impact and Remediability into Acceptance Thresholds

Severity shows consequences; remediability shows how well the team can control those consequences. Both dimensions should be viewed together.

A high-impact defect that can be completely stopped via a rehearsed kill switch might have a limited-release option in certain contexts. However, if the defect already corrupts data and affected records cannot be identified, low remediability sharply increases risk.

### Impact and Remediability Matrix

| Impact | Good Remediability | Conditional Remediability | Poor or Unknown Remediability |
|---|---|---|---|
| Critical | Consider only in limited scope after specialist assessment and proven controls; many cases still block | Normally blocks release until risk is reduced | Blocks release |
| High | May consider conditional release if workaround is effective, monitored, and approved | Must fix first or limit scope with explicit approval | Blocks release |
| Medium | May accept with a fix plan and monitoring | Weigh by frequency, user group, and workaround cost | Usually requires fixing or limiting release |
| Low | May place in backlog with appropriate timeline | Record and monitor | Re-evaluate if lack of detectability increases impact |

The matrix is a decision framework, not an automatic license. Security, privacy, safety, data loss, or legal defects may face stricter thresholds regardless of workaround availability.

### Three Decision Outcomes

After assessment, a defect typically falls into one of three groups:

1. **Unacceptable:** must be fixed and verified before release or before expanding the relevant scope.
2. **Conditionally acceptable:** may only release when mitigation measures, monitoring, scope limits, approver, and resolution deadline are clear.
3. **Acceptable within current scope:** low impact, residual risk is within agreed thresholds, and a plan exists to monitor or place in the backlog.

Do not use an "accepted" status to replace defect tracking. The defect still needs an owner and tracking status.

## 8. Setting Thresholds by Risk Type

A single generic threshold may not suffice for defect types with very different consequences. Specific conditions should be defined for key categories.

### Functional Defects

Examine task impact, user count, completion capability, and workarounds. Defects in core functions typically carry stricter thresholds than defects in secondary features.

### Data and Transaction Defects

Incorrect amounts, lost records, duplicate transactions, or inconsistent data must be assessed by scope, reconcilability, and recoverability. If data scope cannot be determined, do not treat it as minor merely because no complaints have arrived yet.

### Security and Privacy Defects

Assess unauthorized access potential, data classification, exposure scope, exploitability, persistence, and handling obligations. Do not allow release based solely on a manual workaround if the vulnerability remains exploitable.

### Performance and Availability Defects

Examine response time, error rate, affected user count, outage duration, scalability, and compliance with service commitments. A performance defect appearing only under high load still matters if that load occurs regularly during peak seasons.

### Compatibility and Platform Defects

Examine which platforms are supported, user share on that platform, ability to provide alternatives, and data impact. Do not drop a platform from scope simply to inflate pass rates.

### Experience and Accessibility Defects

Examine whether users can understand, navigate, and complete tasks. A defect affecting only one user group may completely prevent them from using the product; impact cannot be considered low merely because the user count is small.

## 9. Defining Thresholds by Release Phase and Scope

Acceptable risk levels can vary across phases, yet must not change arbitrarily.

### Internal Builds

More known defects may be accepted to continue testing if data is safe, users are restricted, and the build's purpose is clearly communicated. However, defects that break the environment, lose critical test data, or mask test results still need to be addressed.

### Beta or Limited Releases

Users, features, regions, or traffic percentages can be restricted to reduce exposure. Access revocation mechanisms, metric tracking, and support for affected users are required.

### Broad Releases

Thresholds must be stricter because user, data, and transaction volumes can grow rapidly. Critical defects, unresolved security bugs, irreconcilable data defects, or core workflow bugs without recovery options are typically blocking conditions.

### Feature Flag or Canary Releases

Features can be enabled gradually for a small group if:

- Group selection criteria and exposure limits exist.
- Tracking metrics and alerts are in place.
- A verified kill switch exists.
- Clear rollout stop conditions exist.
- On-call owners and handling procedures are established.
- Affected data or transactions can be recovered.

A feature flag only reduces blast radius if it can actually be turned off quickly without creating inconsistent data states.

## 10. Setting Release Blocking Conditions

Acceptance thresholds must translate into concrete criteria in release decisions. Default blocking conditions can be defined as follows:

- Unresolved S1 defects or lacking controls approved under specialist procedures.
- Security or privacy defects not yet assessed and handled per policy.
- Risk of data loss, corruption, or exposure with undetermined scope.
- Core functionality cannot be completed and lacks a safe workaround.
- No way to detect or prevent the defect from continuing to cause consequences.
- Critical tests remain unrun because environment or dependencies are blocked.
- Required rollback, recovery, or reconciliation procedures remain unverified.
- Residual risk has not been accepted by an authorized person.

These are reference conditions. Organizations must adapt them to product type, obligations, and safety levels. Crucially, blocking conditions must be agreed upon before release pressure builds.

### Conditions for Allowing Conditional Release

May be considered when all of the following are met:

1. Impact and defect scope are understood well enough to decide.
2. A feasible workaround or mitigation exists.
3. The measure has been tested under representative conditions.
4. Metrics, logs, or alerts exist to detect worsening conditions.
5. An appropriate kill switch, rollback, or recovery process is ready.
6. An owner is responsible for monitoring and handling.
7. An authorized person accepts the risk.
8. Deadline, scope, and exception termination conditions are defined.
9. A plan exists for fixing and re-verifying post-release.

If any essential condition is missing, the conditional release decision must be reconsidered.

## 11. Establishing Remediation Levels and Recovery Times

Remediability should be specified with target times and acceptable data loss or repair levels where applicable.

Operational concepts include:

- **MTTR (Mean Time to Repair/Recover):** average time to fix or recover from a defect; organizations must align on the definition used.
- **RTO (Recovery Time Objective):** target time to restore service.
- **RPO (Recovery Point Objective):** maximum acceptable data loss measured by time or recovery point.

Not every product defect has an RTO/RPO, yet these concepts are useful when assessing data and service recoverability.

For example, a defect disrupting a reporting page might have an RTO of several hours if users can complete other workflows. A defect corrupting account balances may require halting transactions immediately and reconciling before reopening, regardless of affected user count.

### Assess with Evidence, Not Just Plans

A document stating "rollback in 5 minutes" does not prove that capability. Drill results, logs, actual timings, and recovered scope are needed. Similarly, backups are only valuable when restore capability and post-recovery consistency have been tested.

## 12. Process for Evaluating and Accepting Defects

A clear process keeps decisions from depending on gut feeling or pressure from an individual.

### Step 1: Log the Defect

Record description, reproduction steps, expected and actual results, version, environment, data, evidence, and occurrence conditions.

### Step 2: Verify and Triage

Determine whether the defect is reproducible, whether it is a product defect, what scope is affected, and whether it depends on environment or data. Classify severity separately from priority.

### Step 3: Assess Impact

Examine users, business, money, data, security, compliance, safety, operations, and propagation scope.

### Step 4: Assess Remediability

Identify workarounds, kill switches, rollbacks, restores, reconciliations, recovery times, and verifiability. Clearly note which parts were tested and which are assumptions.

### Step 5: Determine Residual Risk

Assess likelihood, exposure, detectability, and consequences after mitigation measures are applied.

### Step 6: Make a Decision

Choose unacceptable, conditionally acceptable, or acceptable within current scope. State rationale, scope, deadline, and review conditions.

### Step 7: Obtain Proper Approval

Business owners or release authorities accept business risks. Specialist risks such as security, privacy, safety, or compliance require assessment from the corresponding owner.

### Step 8: Track to Closure

Assign an owner, deadline, monitoring measures, and required evidence. Once fixed, run re-tests, regression, and data verification if impacted.

## 13. Who Has Authority to Accept Risk?

Development or testing teams can propose handling options, yet should not unilaterally accept all risks.

Decision authority must align with the type of consequence:

| Risk Type | Person or Role Required to Participate |
|---|---|
| Business behavior and user experience | Product owner or process owner |
| Data and transactions | Data owner, finance, or relevant operations |
| Security | Security owner per policy |
| Privacy | Privacy or compliance owner |
| Safety | Authorized role per specialized safety procedures |
| Availability and recovery | Service owner and operations |
| Release scope | Release approval authority |

A decision may require joint sign-off from multiple parties. Product owner agreement must not substitute for security or compliance review when risk falls into those specialist domains.

### Recording the Decision

An exception must include:

- Defect ID and risk description.
- Severity and priority.
- Scope and occurrence conditions.
- Current evidence.
- Mitigation measures.
- Residual risk.
- Proposer and approver.
- Permitted release scope.
- Expiration date or re-review date.
- Automatic stop or release revocation conditions.

Do not accept verbally without a trace. If a decision is made in a meeting, record and confirm it in the work management system.

## 14. Managing Time-Bound Exceptions

Exceptions must not become indefinite delays. Every accepted defect needs an expiration date and termination conditions.

Statuses can include:

- Pending assessment.
- Pending approval.
- Conditionally accepted.
- Mitigating.
- Pending fix.
- Pending verification.
- Remediated.
- Exception expired.
- Closed per recorded decision.

When due, the system or owner must trigger a re-evaluation. If unresolved, re-assess impact, evidence, and release conditions. Do not automatically extend simply because the defect remains unfixed.

### Exception Revocation Conditions

A decision may be revoked if:

- The defect appears across a wider scope than expected.
- The workaround stops working.
- Signs of data impact emerge.
- Metrics exceed alert thresholds.
- New vulnerabilities or obligations are discovered.
- Version or configuration changes invalidate mitigation measures.
- The exception period expires.

## 15. Example: Evaluating a Duplicate Refund Defect

Suppose under a rare condition, a refund webhook is delivered twice and the service records two refund transactions. The team must decide whether to release another fix while this defect is not yet fully resolved.

### Impact Assessment

- Consequence: customers may receive double refunds.
- Scope: can affect transactions receiving duplicate webhooks.
- Financial: causes loss and requires reconciliation.
- Data: transaction history may not accurately reflect actual amounts.
- Detection: detectable via reconciliation, though not guaranteed immediately.
- Recurrence: depends on provider retry behavior.

This is a high-impact defect, potentially critical depending on scale and detectability.

### Remediability Assessment

The team examines:

- Can automated refund processing be turned off?
- Can it safely route to a manual processing queue?
- Is there an idempotency key or unique transaction ID?
- Can every duplicate-refunded transaction be identified?
- Can reconciliation with the provider and figure correction be performed?
- Can duplicate webhooks be prevented from creating further transactions?
- Has the recovery procedure been rehearsed?

If a kill switch has been tested, new transactions can be safely blocked, and all affected records can be identified, the team might consider a limited release of unrelated functionality with proper approval. If affected transactions cannot be identified or duplicate refunds cannot be prevented, the related release must be blocked.

### Reopening Criteria

Only re-enable automated processing after:

1. Fixing idempotency logic.
2. Testing duplicate and out-of-order webhooks.
3. Reconciling affected data.
4. Verifying no duplicate transactions are created in a representative environment.
5. Having tracking metrics and alerts in place.
6. Obtaining business owner and operations sign-off.

## 16. Example: UI Defect with Clear Workaround

Suppose a filter button on a reporting screen is unresponsive on an old browser version, yet users can still select the same criteria using the advanced search form.

Impact may be medium or low depending on user share and the report's importance. The workaround is verified, does not alter data, and is easy to guide. The team can conditionally accept it for a limited release, noting the affected browser, providing guidance, monitoring feedback, and setting a fix deadline.

If that report underpins financial or compliance decisions, impact may be higher. The exact same UI defect changes its acceptance threshold depending on business context.

## 17. Example: Critical Defect That Can Be Scope-Limited

Suppose a new feature has an authorization defect, yet is disabled by default behind a feature flag. The feature is not exposed to users and the flag can be verified as off across all environments.

Unrelated product parts may proceed to release if:

- The feature remains disabled across every access path.
- No API or worker bypasses the flag.
- No sensitive data is written or exposed in the background.
- Tests prove the disabled state.
- Monitoring exists to detect unexpected access.
- An authorized security person reviews and approves the release scope.

The authorization defect remains critical and the feature must stay blocked. Releasing other parts does not mean approving enabling the defective feature.

## 18. Tracking Defect Thresholds in Release Decisions

Release reports should show open defects by severity, scope, remediability, and decision—not merely total defect counts.

A summary table may include:

| Level | Open | Fixed, Pending Verification | Conditionally Accepted | Blocking Release |
|---|---:|---:|---:|---:|
| S1 | 1 | 0 | 0 | 1 |
| S2 | 2 | 1 | 1 | 1 |
| S3 | 5 | 2 | 2 | 0 |
| S4 | 8 | 1 | 3 | 0 |

The numbers above are illustrative. Avoid summing overlapping statuses or using tables to obscure critical defects. Each conditionally accepted defect must link to its decision, mitigation measures, and expiration date.

### Residual Risk Report

Alongside counts, summarize:

- Most severe open defects.
- Affected users or flows.
- Active workarounds.
- Evidence of remediability.
- Unverified tests or conditions.
- Risk acceptor.
- Expiration and revocation conditions.

Fixed defect rate is insufficient for release decisions. One unresolved S1 defect can outweigh dozens of closed S4 defects.

## 19. Reviewing Thresholds After Incidents and Product Changes

Acceptance thresholds must be revisited when new evidence arrives. A defect once rated low can become critical after user growth or when a workaround ceases to be viable.

Re-evaluate when:

- The defect appears outside the expected scope.
- Frequency or impact increases.
- A similar real-world incident occurs.
- Data shows lower recoverability than assumed.
- Architecture or providers change.
- Regulations, contracts, or obligations change.
- Markets, platforms, or user groups expand.
- Workarounds incur excessive operational cost.
- Exceptions recur across multiple versions.

After an incident, compare predicted severity against actual consequences. If the team underestimated because metrics were missing or reconciliation methods were unknown, improve observability and recoverability—not just labels.

## 20. Common Mistakes

- **Using priority instead of severity:** a low-priority defect can still have severe consequences.
- **Counting only user numbers:** a small group may process particularly critical data or transactions.
- **Treating workarounds as fixes:** bypassing a defect neither removes its root cause nor recovers data.
- **Assuming rollback is always safe:** schemas and data may not be reversible.
- **Ignoring detectability:** silent defects can accumulate consequences.
- **Accepting indefinite exceptions:** temporary risks become ownerless debt.
- **Using one threshold for all product types:** security, safety, and data require dedicated criteria.
- **Letting the test team unilaterally accept risk:** decisions exceed their authority and responsibility.
- **Not testing mitigation measures:** paper plans get treated as evidence.
- **Reporting only total defect counts:** critical bugs are obscured by high volumes of minor bugs.
- **Failing to review post-release:** conditions and blast radius may have changed.
- **Using pass rate as the sole condition:** critical risks may remain untested.

## 21. Defect Evaluation and Acceptance Decision Template

The following template can be used for each defect reviewed in a release decision:

~~~text
DEFECT ID:
DESCRIPTION:
VERSION / ENVIRONMENT:
REPRODUCTION CONDITIONS:
EVIDENCE:

SEVERITY:
PRIORITY:
SCOPE OF IMPACT:
- Users / roles:
- Feature / flow:
- Data / transactions:
- Security / compliance / safety:
- Frequency and likelihood:

REMEDIABILITY:
- Workaround:
- Kill switch / scope limit:
- Rollback / roll-forward:
- Backup / restore / reconciliation:
- Recovery time:
- Rehearsed evidence:
- Remaining limitations:

POST-MITIGATION RISK:
DECISION:
- Unacceptable
- Conditionally acceptable
- Acceptable within current scope

PERMITTED RELEASE SCOPE:
MONITORING MEASURES:
STOP / REVOCATION CONDITIONS:
PROPOSER:
APPROVER:
EXCEPTION EXPIRATION:
FIX AND RE-VERIFICATION PLAN:
FINAL STATUS:
~~~

The template should be condensed or expanded according to risk level. For critical defects or those involving data, security, and safety, do not omit fields on scope, recoverability, approvals, and stop conditions.

## 22. Release Defect Acceptance Threshold Template

~~~text
RELEASE:
SCOPE:
DECISION DATE:
APPROVER:

BLOCKING CONDITIONS:
- Unresolved critical defects:
- Security / privacy / safety defects:
- Data or transaction defects:
- Core flows without workaround:
- Blocked critical tests:
- Unverified rollback / recovery capability:

CONDITIONAL ACCEPTANCE CONDITIONS:
- Maximum severity considered:
- User scope:
- Verified workaround:
- Monitoring and alerts:
- Kill switch / rollback:
- Owner:
- Resolution deadline:

OPEN DEFECTS:
- Defect ID:
- Severity:
- Impact:
- Remediability:
- Decision:
- Approver:
- Re-review date:

RESIDUAL RISK:
RELEASE CONCLUSION:
ROLLOUT STOP CONDITIONS:
POST-RELEASE PLAN:
~~~

## Conclusion

Defect acceptance thresholds must be defined based on consequences if a defect occurs and the ability to prevent, mitigate, or recover afterward. The team must evaluate severity, priority, and acceptability separately; consider user scope, business, data, security, safety, detectability, and workaround reliability.

A defect should only be accepted when residual risk is understood, mitigation measures have evidence, scope and deadlines are clear, an owner is assigned, and proper authority approves. Critical defects affecting security, data, safety, or core functionality require strict thresholds and explicit blocking conditions. When decisions are recorded, tracked, and revisited against new evidence, the team can balance release velocity with the level of risk the product and users can genuinely accept.
