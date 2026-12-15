# Accepting or Transferring Risk

## 1. Role of Decisions in Security Requirements Design

After identifying assets, threat models, likelihood, and impact, an organization must decide how to treat each risk. Not every risk can be eliminated completely, yet every major decision requires scope, proper authority, and rationale.

Two commonly used options are:

- **Risk acceptance:** an informed decision that the organization will continue operating with the remaining risk under defined conditions.
- **Risk transfer:** allocating part of consequences or handling duties to another party through agreed mechanisms, while clearly identifying the portion of risk the organization retains.

In security requirements design, these decisions must lead to implementable, verifiable requirements. A signed approval or a vendor contract does not by itself prove data is protected, permissions are revoked, or the system can recover.

The needed chain is:

**Risk scenario -> treatment choice -> conditions and accountability -> security requirements -> evidence -> residual risk decision.**

This lesson helps you distinguish the two options, know when to consider them, document decisions, and link them to requirements for authentication, authorization, data, logging, and recovery. Scenarios, deadlines, and targets in this lesson are hypothetical to illustrate the methodology.

## 2. Distinguishing Risk Treatment Options

| Option | Meaning | Example |
|---|---|---|
| Avoid | Stop or change the activity creating the scenario | Hold launching a data export feature lacking a clear business need |
| Reduce | Alter design or operations to lower likelihood or consequences | Object-level authz, data minimization, recovery testing |
| Accept | Continue with risk described, assessed, and decided under proper authority | Temporarily accept remaining risk when using a bounded manual check process |
| Transfer or partially share | Allocate execution duties or part of consequences to another party | Hire a managed backup service with concrete commitments, duties, and evidence |

Options can combine. A system can reduce risk via authorization, transfer part of recovery operations to a vendor, and accept verified residual risk.

### 2.1. Distinguishing Current, Target, and Residual Risk

- **Current risk:** assessed with currently operating controls and available evidence.
- **Target risk:** expected after completing proposed measures.
- **Verified residual risk:** assessed post-implementation and verification, with assumptions and limits.

Do not use target levels as grounds to claim current risk is already accepted at a lower level. If a vendor is not yet integrated or recovery untested, projected effectiveness remains an assumption.

### 2.2. Treatment Decisions Differ from Requirement Compliance Results

Suppose a requirement mandates revoking permissions within 15 minutes while the real system takes 4 hours. An authority might review an exception under policy, yet that decision does not change the technical result into "meets 15 minutes."

Record separately:

1. Active requirement and deviation.
2. Risk resulting from the deviation.
3. Treatment or exception decision.
4. Conditions, duration, and remediation plan.

Internal decisions do not automatically waive mandatory obligations the organization must comply with.

## 3. Conditional Risk Acceptance

### 3.1. Acceptance Is an Active Decision

Risk acceptance must rest on understanding scenarios, consequences, controls, and unknowns. The following situations do not count as accepted:

- Nobody working the task.
- Remediation deadline passed with no decision.
- Engineering saying fixing the bug takes too long.
- No incidents recorded so risk assumed low.
- Someone agreeing in chat without clear scope and authority.

Decisions must precede operating under accepted conditions. Post-incident approval does not retroactively fix the prior period operated without a valid decision.

### 3.2. Required Rationale Elements

| Item | Questions to Answer |
|---|---|
| Scenario | What could happen, on which assets and paths? |
| Consequences | Who is affected, how severely, and can it be remediated? |
| Likelihood | Assessed over what timeframe, backed by what evidence? |
| Existing controls | Which measures are genuinely operating? |
| Uncertainty | What is unknown and how does it affect the decision? |
| Alternatives | Can it be avoided, reduced, or partially transferred? |
| Benefits and costs | Why is proceeding within this scope the proposed choice? |
| Authority | Who holds authority to decide on this consequence and risk level? |
| Conditions | Which limits, monitoring, and measures must be maintained? |
| Validity | When does it start, expire, or review; what events invalidate it? |

Not all uncertainty must vanish before deciding. However, material uncertainties must be disclosed and bounded appropriately rather than masked behind a falsely precise score.

### 3.3. When Can Acceptance Be Considered?

Acceptance can be considered when:

- Risk sits within defined decision authority and acceptance criteria.
- Mandatory requirements and relevant baseline controls are met or handled under valid governance.
- Other options have been weighed.
- Remaining consequences are clearly understood by the decision-maker.
- Resources exist to uphold conditions, monitor, and respond.
- Expiration or review mechanisms match the decision type.

Temporary decisions need an expiration date and closure tasks. Long-term decisions still require review cycles and reassessment triggers.

### 3.4. When Must Operations Pause for Reassessment?

Warning signs requiring review include:

- Unclear data, users, or impact scope.
- Consequences exceeding the proposed approver's authority.
- Compensating controls undeployed or unstaffed.
- Vulnerability being actively exploited while assessments rely on old assumptions.
- Inability to detect breaches of acceptance conditions.
- Unbounded decisions renewed repeatedly without changing plans.
- Someone calling a deviation "accepted" to mark a requirement passed.

Lack of rationale does not lower risk. Narrowing features or pausing risk-creating paths may be necessary while gathering evidence.

### 3.5. Contents of an Acceptance Record

A useful record should state:

- Risk ID and scenario description.
- Assets, version, environment, and user scope.
- Likelihood, impact, confidence, and rationale.
- Related requirements or deviations.
- Existing controls and evidence.
- Alternatives considered and rationale for proposing acceptance.
- Conditions, limits, and indicators to monitor.
- Risk owner, implementers, and approving authority.
- Effective date, expiration, or review schedule.
- Action plan upon expiry or broken conditions.

Do not place passwords, tokens, secret keys, or full customer data into decision records. Records also need access control since they may describe system weaknesses.

## 4. Risk Transfer: Defining Precisely What Moves

### 4.1. Transferring Does Not Mean All Risk Vanishes

An agreement can allocate operational duties, remediation responsibilities, or part of economic loss. Other consequences like business disruption, lost trust, or disclosed data may still fall on the organization.

Distinguish three things:

| Action | Meaning |
|---|---|
| Delegating tasks | Another party performs backups, monitoring, or request handling |
| Responsibility agreement | Parties agree on duties, limits, and handling when unmet |
| Transferring part of consequences | Part of costs or consequences allocated via an active, effective mechanism |

Outsourcing a task does not prove risk was transferred. Determine conditions, scope, limits, and the receiving party's ability to fulfill commitments.

### 4.2. Commonly Considered Mechanisms

- **Managed services:** vendor operates part of infrastructure or workflows under explicit requirements.
- **Contractual responsibility agreements:** define protection, remediation, and consequence-handling duties by context.
- **Appropriate insurance:** can allocate part of economic loss within covered scope, subject to concrete terms and exclusions.
- **Joint-delivery agreements:** split duties across explicit boundaries and deliverables.

Never infer protection levels from service tier names or policy titles. Actual terms, exclusions, caps, claims procedures, and responsiveness must be reviewed by qualified specialists under organizational governance.

### 4.3. Risks That Can Remain or Newly Arise

| Risk Portion | Example |
|---|---|
| Customer configuration duties | Data store left public due to permissions misconfigured by the organization itself |
| Irrevocable consequences | Data already copied externally |
| Vendor dependencies | Shared outages, capacity shortfalls, or inability to support on time |
| Concentration | Primary system and all copies depend on a single failure domain |
| Vendor lock-in | Hard to export data, switch vendors, or restore to alternate targets |
| Detection and coordination | Two sides lack aligned timestamps, logs, or contacts |
| Uncovered scope | Incident types or loss portions outside agreed conditions |

Service-fee credits do not equate to real incident costs. Time commitments also need verification across the full business flow.

### 4.4. Internal Accountability Must Stay Clear

The organization still needs internal asset owners and risk owners to confirm purpose, protection needs, usage conditions, and residual risk.

A vendor may serve as control implementer, yet does not become authorized to accept all consequences on the organization's behalf. Responsibility matrices must separate vendor-executed parts, organization-executed parts, and joint coordination parts.

## 5. Choosing Options and Preparing Decisions

### 5.1. Comparing by Scenario

| Question | When Considering Acceptance | When Considering Transfer |
|---|---|---|
| Purpose | Why proceed with residual risk? | Which duties or consequences should another party take? |
| Key basis | Risk within authority bounds, clear conditions and evidence | Execution capability, agreement scope, and receiving party's evidence |
| Controls still needed | Protection, monitoring, and response conditions | Boundary controls and retained internal duties |
| What to monitor | Acceptance conditions, deadlines, and risk shifts | Service effectiveness, term changes, dependencies, and exit readiness |
| Upon termination | Close, remediate further, or re-approve | Handoff, data export, permission revocation, and copy disposal |

Combined approaches work. For example, a vendor manages backups, the organization tests end-to-end recovery, and proper authority reviews remaining concentration risk.

### 5.2. Execution Sequence

1. Describe scenario, assets, assessment horizon, and consequences.
2. Assess likelihood, impact, and uncertainty under existing controls.
3. Identify non-waivable requirements.
4. Compare avoid, reduce, accept, and partial transfer.
5. Specify conditions, accountability, timing, and evidence.
6. Complete prerequisite preparation and verification.
7. Route record to proper decision authority.
8. Monitor effectiveness and re-assess when conditions change.

Approving a transfer proposal may depend on finishing vendor verification, contract finalization, or recovery testing. Distinguish proposals, signed commitments, active controls, and verified residual risk.

## 6. Scenario A: Temporarily Accepting Part of a Risk

### 6.1. Context

An order processing system generates diagnostic files to aid operations. Scope **DIAG-011** permits only approved technical fields, excluding customer details, tokens, passwords, or secret keys.

Files are retained at most 24 hours in a private store accessible only to the approved support group. Access controls, output schema, and retention limits are verified in this hypothetical scenario.

The team plans to add automated store-permission integrity checks. During a 14-day transition, they propose manual checks every 24 hours.

Scenario **R-ACC-011**:

> A misconfigured permission change on the diagnostic store goes undetected on time due to a missed manual check, allowing internal diagnostic info to be accessed outside the permitted group.

Risk proposed for acceptance is the remaining portion tied to the manual process within this scope. It excludes putting customer data or secrets into files, opening public access, or dropping authentication controls.

### 6.2. Proposed Conditions

- Applies strictly to DIAG-011 in the recorded environment and version.
- Output data obeys the verified field allowlist.
- Read access limited to support group, with identity and audit trails.
- Files auto-expire within at most 24 hours.
- Primary and backup operators perform checks every 24 hours.
- Overdue checks must halt creating new files until conditions restore.
- Detecting out-of-scope data or improper rights must trigger incident response and decision reassessment.
- After 14 days, temporary arrangement expires; verify automated checks or stop generating files.

Numbers are illustrative choices. Suitability must be confirmed by actual impact, operational capacity, and decision authority.

### 6.3. Proposal Record Template

```text
Risk ID: R-ACC-011
Status: Pending decision per authority
Scope: DIAG-011 diagnostic store for stated release
Scenario: Missed manual permission check leads to out-of-group access
Option: Conditional acceptance for 14 days
Mandatory controls:
    Output field allowlist; authentication and authorization;
    24-hour file TTL; 24-hour permission check;
    permission-change logs; halt file generation when overdue.
Evidence:
    Output and permission verification results;
    TTL configuration; on-call assignment;
    overdue and feature-halt test.
Risk owner: Authorized role for relevant business function
Closure:
    Verify automated check mechanism or stop generating files;
    do not auto-renew decision.
```

Records also require likelihood, impact, uncertainty, and real approver assessments. A pre-filled template does not replace those bases.

## 7. Scenario B: Transferring Part of Recovery Responsibility

### 7.1. Context and Objectives

The same system uses a managed backup provider. Scenario **R-TRF-011**:

> When primary infrastructure fails, the organization cannot restore order data and business operations within accepted limits.

The organization proposes:

- Assigning the vendor to perform backups, error monitoring, and recovery support within agreed scope.
- Agreeing on handling when service misses targets, with defined terms and caps.
- Retaining internal accountability for business targets, access permissions, app configs, assigned keys, end-to-end verification, and residual decisions.

Delegating tasks can reduce risk if the provider executes well. Allocated financial consequences must be determined separately from actual terms—never inferred simply from hiring a service.

### 7.2. Measurable Recovery Objectives

Scenario chooses:

- **RPO at most 15 minutes:** maximum acceptable data rollback window.
- **RTO at most 4 hours:** time from an outage making business unresponsive until chosen functions run and pass acceptance checks.

An illustrative sequential time budget:

| Phase | Limit |
|---|---|
| Detect, diagnose, and submit valid request | 15 minutes |
| Vendor executes agreed recovery from receipt of valid request | 3 hours |
| Organization configures remainder, checks data, and reopens business | 45 minutes |
| Total | 4 hours |

This budget must be tested in reality. Missing coordination time, decryption, dependency startup, or verification can blow targets even when the vendor finishes its own step.

A vendor commitment to "restore in 3 hours" does not prove a 4-hour service RTO. Fix start points, outputs, and conditions for every phase.

### 7.3. Responsibility Allocation

| Activity | Organization Responsibility | Vendor Responsibility |
|---|---|---|
| Define RPO, RTO, and in-scope data | Business owner approves | Confirms ability to meet delegated portion |
| Service auth and access permissions | Approves identities, scope, and revocation for managed parts | Enforces and logs vendor-managed service parts |
| Backups and error monitoring | Monitors results, handles internally owned configs | Executes, detects failures, and notifies per commitments |
| Protecting data and keys | Performs assigned key, permission, or config duties | Performs assigned storage, access, and protection duties |
| Infrastructure or data recovery | Submits requests, coordinates, supplies needed conditions | Executes described recovery portion |
| Confirming business operation | Verifies integrity, current permissions, and business flow | Supplies results, logs, and support |
| Service termination | Confirms handoff and revokes permissions | Exports data, handles copies, and supplies evidence per agreement |

Every deliverable needs a contact and timestamp. Rows involving both parties must split subtasks clearly rather than writing "jointly responsible" with nobody leading.

### 7.4. Basis Before Concluding the Option Is Effective

Appropriate evidence is required for:

- Data and copies truly covered in service scope.
- Access permissions, authentication, and revocation mechanisms.
- Failure detection, notification, and coordination capabilities.
- Recovery with test data and clear measurement timestamps.
- Post-restore integrity and current permissions.
- Ability to export data or migrate to alternate targets.
- Unaddressed risk portions, especially dependencies and concentration.

Vendor reports must be reconciled for scope, period, services, and customer duties. Never use one generic document to conclude your organization's specific setup is sound.

## 8. Translating Decisions into Security Requirements

Useful requirements state behaviors, conditions, deadlines, implementers, and verification methods. Saying "risk accepted" and "vendor responsible" falls short.

### 8.1. Requirements for Temporary Acceptance

| ID | Requirement | Verification |
|---|---|---|
| RA-DATA-01 | DIAG-011 may generate only from an approved technical field list. New fields never auto-appear in files; no customer data or operational secrets allowed. | Use synthetic data and marker values in source fields and error branches; inspect actual files and logs. |
| RA-ACCESS-01 | Every file read must verify identity and support-group membership server-side. Store allows no public access or unauthorized direct path. | Test unauthenticated, out-of-group, legacy download paths, and direct store access. |
| RA-REVIEW-01 | Initial permission check must finish before starting temporary mechanism; each result stays valid at most 24 hours. Past due, system denies creating new files until valid check completes. | Simulate overdue deadline and test halt/resume; reconcile reviewer identity and result contents. |
| RA-EXPIRY-01 | Temporary decision expires after 14 days from approved timestamp. System must stop creating files under temporary mechanism past that point without a valid new decision. | Test before and after validity mark; check all creation tasks, including queued jobs. |
| RA-LOG-01 | Permission changes, review results, denied accesses, and feature halts must log events with identity, timestamp, object, action, outcome, and decision ID. Logs exclude raw diagnostic files. | Generate each event type, check field completeness, and verify log protection rights. |

### 8.2. Requirements for Delegated Responsibility

| ID | Requirement | Verification |
|---|---|---|
| RT-IDENTITY-01 | Support staff access via traceable identities with MFA for admin rights per scenario policy. Service identities hold dedicated scope; temporary rights require expiration and revocation mechanisms. | Test missing auth conditions, out-of-scope access, post-expiry, and post-revocation; check existing sessions too. |
| RT-DATA-01 | Data in transit, at rest, and in backups must be protected per approved design profile, clearly defining key usage, admin rights, configs, and each party's duties. | Reconcile configs, test identities lacking read or decrypt rights, and inspect in-scope copies. |
| RT-RECOVERY-01 | Option must meet 15-minute RPO and 4-hour RTO in approved scenarios, verified quarterly and after major recovery-impacting changes. | Measure from outage to business readiness, checking data completeness, current permissions, and dependencies—not merely backup file existence. |
| RT-EVIDENCE-01 | Backup outcomes, failures, support requests, and recoveries must carry correlation IDs, timestamps, statuses, and contacts. Each verification ties to service version, config, and scope. | Reconcile events between both parties, test missing or delayed evidence cases and handling workflows. |
| RT-EXIT-01 | Prior to use, maintain a transition plan specifying export formats, data and configs to hand off, deadlines, access rights, and handling leftover copies. Plan must be verified via controlled export and read-back. | Reconcile data, integrity, usability at test destination, and scoped revocation or disposal evidence. |

These requirements must attach to design docs, operational duties, and appropriate agreements. A criterion sitting in procurement paperwork yet unenforced and unverified still leaves gaps.

## 9. Evidence and Assurance Levels for Decisions

### 9.1. Approval Does Not Replace Evidence

Verify at least three layers:

1. **Decision validity:** are scope, authority, conditions, and duration clear?
2. **Control existence:** are the measures relied upon actually operating?
3. **Scenario effectiveness:** do they address the described risk path and consequences?

For R-ACC-011, a signed document does not prove manual checks happen on time. For R-TRF-011, a contract does not prove data restores within 4 hours.

### 9.2. Selecting Verification Depth by Consequence and Uncertainty

Areas with severe consequences, sensitive data, multiple boundaries, or many assumptions need deeper evidence. Add:

- Threat model and scope completeness reviews.
- Negative tests for denials, errors, expirations, and alternate paths.
- Checks on queued jobs, stale permissions, and caches.
- Joint two-party drills and end-to-end recovery exercises.
- Reviews independent of config authors or implementers.
- Evaluations of test vs. production environment differences.

If using low, medium, or high assurance names, define matching organizational evidence profiles. Never infer assurance level merely from risk scores or vendor names.

### 9.3. Traceability Table for Both Scenarios

| Scenario | Condition or Responsibility | Requirements | Evidence and Limitations to Record |
|---|---|---|---|
| R-ACC-011 | Use only restricted diagnostic data | RA-DATA-01 | Output content, error branches, and source schema; limits of free-text content detection |
| R-ACC-011 | Maintain 24-hour checks | RA-REVIEW-01, RA-LOG-01 | Check results, performer, overdue tests, and logs; scope of manual inspection |
| R-ACC-011 | Stop after 14 days lacking new decision | RA-EXPIRY-01 | Validity timestamps, configs, and queued job tests; clock and decision-source dependencies |
| R-TRF-011 | Vendor holds only granted permissions | RT-IDENTITY-01, RT-DATA-01 | Policies, access tests, and logs; directly unobservable infrastructure layers |
| R-TRF-011 | Meet business recovery targets | RT-RECOVERY-01 | Drills, timestamps, post-restore data and permissions; tested incident scenarios |
| R-TRF-011 | Maintain service portability | RT-EXIT-01 | Export, read-back, and completeness check results; conditions at alternate target |

Evidence needs version, environment, test data, performer, result, and timestamp. One test does not represent all incident types; that limit belongs in the residual assessment.

### 9.4. Assessing Remaining Risk

Post-implementation and verification, update:

- Which scenarios were reduced or avoided.
- Which responsibilities were allocated and on what basis.
- Which consequences the organization still bears.
- Remaining assumptions, limits, and uncertainties.
- Post-treatment likelihood and impact, with reasons for changes.
- Proper authority needed for next decisions.

Never lower both likelihood and impact just because "there is a contract." Better-run services may justify lowering failure likelihood. Loss-allocation mechanisms require assessing the exact allocated consequence portion. These two arguments differ.

Data protection, business availability, and economic loss can also shift differently. Do not let one aggregate number hide unaddressed consequences.

## 10. Tracking, Expiration, and Decision Changes

### 10.1. Decision Statuses Must Be Clear

An illustrative management flow:

**Proposed -> supplement rationale -> decided -> active -> monitored -> closed or reassess.**

Distinguish:

| Status | Meaning |
|---|---|
| Proposed | Not yet permitted to operate based on the decision |
| Active | Approved and activation prerequisites satisfied |
| Needs reassessment | Changes or missing evidence impact rationale |
| Expired | Passed duration or validity conditions no longer hold |
| Closed | Scope ended or alternative executed with evidence |

Organizations may use different status names, yet must know who updates them and how systems react.

### 10.2. Reassessment Trigger Signals

For risk acceptance:

- Data, recipients, or environment exceed scope.
- Compensating controls stop working.
- Overdue reviews or missing operators.
- Incidents, exploitation evidence, or new impacts.
- Remediation plan no longer feasible.
- Authority or accountable owner changes.

For transfer:

- Vendor alters relevant services, configs, sub-processors, or processing locations.
- Commitments, terms, or protection scopes change.
- Service misses targets or fails to supply evidence.
- Recovery, data export, or permission check results show discrepancies.
- Concentration or dependency levels increase.
- Organization changes business goals or data types.

Do not wait for scheduled cycles when critical conditions break.

### 10.3. Actions on Overdue or Breached Conditions

Pre-specify proportionate actions:

1. Log event and notify accountable contact.
2. Halt expanding risk scope or stop related feature per design.
3. Maintain baseline controls and handle remaining data.
4. Assess whether incident response needs activation.
5. Choose remediation, retirement, alternative, or new properly authorized decision.
6. Store rationale and outcomes.

In Scenario A, halting new diagnostic file creation does not mean halting order-processing business operations. Termination actions must stay properly scoped without causing unintended outages.

Renewals require new decisions with updated rationale. Never just change dates to keep "active" status.

### 10.4. Metrics Supporting Monitoring

| Metric | Proper Interpretation |
|---|---|
| Decisions nearing or past expiry | Requires owner and concrete action |
| Unverified acceptance conditions | Distinguish missing evidence from detected breach |
| Service commitment deviations | Record scope, timestamps, and real business impact |
| Vendor permission revocation time | Measured from defined mark until rights truly lose effect |
| Recovery and service-portability results | State tested scenarios, data, and limits |
| Overdue remediation items | Link to active decision and current risk level |

Do not use signed decision count as the sole measure of risk governance effectiveness. Maintaining conditions and resolving deviations are what keep decisions valid.

## 11. Common Mistakes

| Mistake | Consequence | Adjustment |
|---|---|---|
| Unhandled means accepted | No owner or limits exist | Record active decision with rationale and authority |
| Engineering self-accepts business losses | Decisions exceed delegated scope | Route to right owner and authority level |
| Approval equals requirement met | Technical reporting misstates reality | Record compliance, exceptions, and decisions separately |
| Accepting target instead of current risk | Assesses unlaunched controls | Separate current, target, and verified residual |
| Expired yet auto-renewed | Temporary workaround turns unreviewed permanent | Re-decide with updated rationale and exit plan |
| Outsourcing transfers all risk | Misses configs, dependencies, and retained losses | Specify tasks, duties, consequences, and limits |
| Service SLA guarantees recovery | Lacks end-to-end business verification | Measure full RTO, RPO, and check dependencies |
| Fee credits equal full damages | Misestimates allocated loss portion | Evaluate real mechanism and retained losses |
| Insurance replaces security controls | Incidents and consequences still hit | Maintain protection requirements and verify coverage scope |
| Vendor evidence covers all configs | Conclusions exceed scope | Reconcile services, periods, and customer duties |
| No exit plan | Hard to switch vendors or restore independently | Specify export, testing, and handoff before use |
| Jointly responsible with no lead | Slow incident response | Split deliverables, leads, and timelines |
| Tracking stops on signing day | Reality shifts while old decision stays used | Monitor validity and reassess on triggers |

## 12. Practice Exercise

An app stores customer data and uses a managed backup service. Two proposals exist:

1. For 10 days, manually check export access permissions instead of an unfinished automated check.
2. Delegate data recovery upon primary outage to a vendor, citing service targets advertised in a proposal brochure.

Tasks:

1. Write a risk scenario for each proposal, with assets, occurrence path, consequences, and scope.
2. Record likelihood, impact, rationale, and unknowns.
3. Identify mandatory requirements that still must be met.
4. For proposal one, write acceptance conditions, authority, expiry mark, and overdue actions.
5. For proposal two, separate vendor-assumed tasks, allocated consequences, and organization-retained portions.
6. Write measurable requirements for identity, authorization, logs, and recovery.
7. Plan evidence covering valid, unauthorized, error, and expired cases.
8. Propose how to transition the service or retire the temporary mechanism.

Self-check questions:

- Is the decision accepting real risk or merely a projected target?
- Is approval substituting for evidence that requirements passed?
- Which consequences does the vendor actually cover, and where is the basis?
- When the vendor fails to meet targets, what must the organization still do?
- Does the decision remain valid if data, recipients, or architecture change?
- Can the arrangement end while still protecting data and sustaining business within chosen bounds?

Both risk acceptance and transfer require clear boundaries. Only when decisions tie to requirements, accountability, evidence, and exit mechanisms can development teams implement and verify options across the system lifecycle.
