# What Is Risk

## Lesson Objectives

In the **Risks and Assurance Levels** chapter, understanding risk properly is the bridge between information security objectives, threat models, and security requirements. Simply writing "there is a risk of attack" does not tell the development team what needs to be protected, how to prioritize, or how to verify it.

This lesson focuses on information security risk in system design. After this lesson, learners can:

- Explain risk in terms of objectives, scenarios, likelihood, and consequences.
- Distinguish risk from assets, threats, vulnerabilities, events, and incidents.
- Write a risk scenario specific enough to drive requirements design.
- Distinguish pre-control risk, residual risk, and target risk.
- Link risks to requirements, architectural decisions, and verification evidence.

## 1. What Is Risk?

**Risk is uncertainty that can affect the achievement of objectives.** Within the information security scope of this lesson, we focus on scenarios that can cause adverse consequences to data, services, people, or organizational operations.

A risk statement should help answer at least four questions:

1. Which objective or asset could be affected?
2. What could happen and under what conditions?
3. How is likelihood assessed within the chosen time horizon?
4. If it occurs, what are the consequences?

Example:

> Over the next 12 months of operation, a logged-in user could read another customer's records if the API only checks login status without checking authorization on the record. This could expose personal data, incur incident response costs, and erode customer trust.

This statement includes the protection objective, actor, action, condition, and consequences. It is more specific than "risk of data exposure," although it still needs the record scope, evidence of the vulnerability, and criteria for assessing likelihood.

Risk does not require that consequences have already occurred. Once an impactful event has been confirmed, the organization must also handle the incident and assess the risk of continuation or recurrence.

### 1.1. Why Are Objectives Needed?

An event only has risk significance when it can be linked to what needs to be protected.

- An introduction page being unreadable for a few minutes may have minor impact.
- An emergency medical record being unreadable for the same duration may have a different impact.
- A public document being read is not a confidentiality breach, whereas modifying that document's content may be an integrity issue.
- An intact backup still does not meet the recovery objective if the decryption key is no longer available.

Therefore, risk cannot be assessed solely from technology names, server counts, or the mere fact that a system "holds data."

### 1.2. Uncertainty Does Not Mean Knowing Nothing

The design team rarely knows the exact probability that an attack will succeed. Even so, evidence can still be used to evaluate:

- Is the system exposed to the Internet?
- Is an account or privilege required before performing the action?
- Has the vulnerability been reproduced, or is it still a hypothesis?
- Which controls are active and have been tested?
- Which data could be affected?
- How long does it take the organization to detect and contain the consequences?

A good assessment records the conclusion along with confidence level, assumptions, and missing information. A highly granular number without a solid basis does not make uncertainty disappear.

## 2. Distinguishing Related Concepts

| Concept | Core Question | Example |
| --- | --- | --- |
| Objective | What needs to be ensured? | Only authorized users read customer records |
| Asset | What of value needs to be protected? | Records, access permissions, decryption keys, recovery service |
| Threat source | Who or what could cause an impact? | Malicious user, employee making an operational mistake, hardware failure |
| Threat | What potential action or cause could do harm? | Unauthorized access, accidental deletion, infrastructure outage |
| Vulnerability | What condition makes the event more likely or its consequences greater? | Missing object-level authorization check, overly broad delete permissions |
| Event | What happened that is relevant to information security? | A request to read an out-of-scope record is sent to the API |
| Incident | An event or series of events determined to require handling under incident criteria | Confirmation that records were served to an unauthorized user |
| Control | What measure changes likelihood or consequences? | Authorization checks, scope limits, monitoring, recovery |
| Risk | What uncertain scenario could affect objectives, and at what level of impact? | A user exploits a missing authorization check to read another's records |

### 2.1. Having a Threat Is Not Enough to Describe Risk

"There are attackers on the Internet" is an observation about the threat environment. It does not tell you which system is affected, which attack path is feasible, or what consequences could occur.

Threats must be tied to a specific scope. For example, if a public API has access to sensitive data, you need to examine how caller identity is authenticated and bound to the data the API returns.

### 2.2. Having a Vulnerability Is Not Enough to Conclude Risk Level

"A library has a bug" is information about a technical condition. To assess risk, you need to know:

- Is the affected component actually deployed?
- Can the relevant code path be invoked in the current configuration?
- Who can reach that path?
- What conditions or permissions are needed before exploitation?
- If exploited, which assets are affected?
- Do existing controls limit the attack path or the consequences?

Do not ignore a vulnerability just because no incident has been seen. Nor should you assume every vulnerability carries the same risk level across every system.

### 2.3. Incidents and Risks Are Related but Distinct

For example, a copy of data being shared by mistake is an event that has already occurred. The response team must revoke access, determine the scope of impact, and take appropriate actions.

At the same time, risk questions remain:

- Can the recipients continue using the downloaded copy?
- Could the current sharing mechanism cause a similar incident again?
- Do other datasets share the same vulnerability?
- Are the remediation measures sufficient to reduce the risk of continuation?

You must not conclude "there is no longer any risk" simply because an incident ticket has been closed.

## 3. Structure of a Risk Scenario

You can use this template:

> Within a defined scope and time period, a threat source could trigger an event through a condition or vulnerability, affecting an asset or objective and leading to consequences.

This template is an expression aid, not a calculation formula. A complete scenario typically contains the following components:

| Component | Content to Record |
| --- | --- |
| Scope | Services, environments, data, users, and boundaries involved |
| Time horizon | For example, launch phase or the next 12 months of operation |
| Objective | Confidentiality, integrity, availability, or a specific business objective |
| Threat source | Malicious actor, user making a mistake, infrastructure failure, or other cause |
| Event | Action or occurrence that could compromise the objective |
| Conditions | Vulnerabilities, access rights, dependencies, and required assumptions |
| Consequences | Exposed data, erroneous transactions, loss of recoverability, or downstream impacts |
| Existing controls | Measures actually deployed and active |
| Assessment | Likelihood, consequence severity, confidence level, and rationale |
| Owner | Party responsible for deciding treatment and tracking the risk |

### 3.1. Poor Example vs. Clearer Example

**Poor:**

> Risk: hackers steal data.

Missing system, asset, impact path, conditions, and scope.

**Clearer:**

> In the production customer records service, an authenticated user could change the record ID in a read request to access records belonging to another organization if the service only checks login status. This could expose identity details and record contents. The assessment scope covers record-reading APIs over the next 12 months; cross-organization access feasibility needs to be verified through authorization testing.

The revised statement distinguishes what is known from what needs verification. It does not claim the vulnerability definitely exists before evidence is gathered.

### 3.2. Scenarios Do Not Always Involve an Attacker

Example:

> During a recovery operation, an engineer could accidentally delete a key version still needed for backups if the interface does not display dependencies and delete permissions are uncontrolled. The consequence is that data within the retention period cannot be recovered when the primary system is lost.

The threat source here is human error, not a malicious actor. Threat modeling and security requirements must consider mistakes, failures, and operational dependencies as well.

### 3.3. Choosing an Actionable Level of Detail

"Exposure of all data" is usually too broad to assign ownership or write tests. "A JSON field is missing an attribute" may be too narrow if it does not indicate consequences.

The appropriate level is a scenario with:

- A sufficiently cohesive impact path and set of consequences.
- One owner or group of owners who can address it.
- Identifiable controls and verification criteria.

If a single statement bundles unauthorized access, malware, power outage, and accidental deletion, split it into separate scenarios with distinct conditions and treatments.

## 4. What Is Likelihood?

**Likelihood** expresses how likely an event or scenario is to occur within the assessment scope. It must be tied to conditions and a time horizon; "high" without context is very hard to use.

Do not ask only "can it be attacked?" You must examine the entire chain of conditions:

1. Can the threat source reach the system?
2. Does it have the capability or opportunity to perform the action?
3. Can the vulnerability be exploited in the current configuration?
4. Do controls prevent or limit success?
5. Can the event lead to the consequences being assessed?

### 4.1. Commonly Used Basis Factors

| Basis Category | Question |
| --- | --- |
| Exposure | Public interface, internal only, or administrative path only? |
| Prerequisites | Account, special privileges, network access, or physical action required? |
| Difficulty | Requires coordinating multiple conditions or executable via a simple action? |
| Threat source capability | Does the source have matching motivation, time, access, or capability? |
| Repeatability | Can the action be retried many times at low cost? |
| Existing controls | Deployed on the right processing path and supported by evidence of effectiveness? |
| Operational data | Are there related events, drill results, or tests supporting the assessment? |

Absence of attack logs does not prove absence of attacks, especially if the system does not log sufficient events. Similarly, a successful test shows the attack path is feasible under test conditions; it does not by itself provide an exact annual probability.

### 4.2. Illustrative Qualitative Scale

A team may use the following three levels for an agreed assessment scope:

| Level | Illustrative Interpretation |
| --- | --- |
| Low | Requires multiple restrictive conditions; primary paths have verified controls; limited opportunity for access |
| Medium | Access opportunity and feasible conditions exist, but barriers remain or evidence is missing for some steps |
| High | Attack path is easily reachable, conditions are simple or already reproduced; critical controls are missing or ineffective |

This is an illustrative scale, not a universal standard. The organization must define how to handle conflicting cases and clearly document the rationale for each conclusion.

"Unknown" should not automatically be converted to "low." A provisional level can be kept with low confidence and a time-bound action to gather evidence.

## 5. Consequences and Impact Level

**Consequences** are the outcomes that could happen to objectives when the scenario materializes. **Impact level** is how the organization rates the severity of those consequences.

Multiple dimensions must be examined:

- **Confidentiality:** what type of data is exposed, whose data, how much, and can the information be revoked?
- **Integrity:** what data or permissions are modified, and could it cause wrong transactions or wrong decisions?
- **Availability:** which functions stop, for how long, and at what business moment?
- **People:** does it affect rights, safety, or access to essential services?
- **Operations and finance:** what are the outage, response, recovery, and customer impact costs?
- **Obligations and trust:** are there contractual obligations or applicable requirements to consider?

Do not assume a single type of obligation or loss level applies to every organization. It must be determined according to the actual scope.

### 5.1. Separating Direct and Downstream Consequences

For cross-record access:

```text
Missing authorization check on record
              |
              v
User reads out-of-scope records
              |
              +-> Exposure of customer information
              +-> Incident investigation and containment required
              +-> Possible feature suspension to remediate
              +-> Possible contractual and trust impacts
```

Do not double-count overlapping consequences to artificially inflate the risk rating. Nor should you only record the technical consequence "API returns data" while ignoring what that data means.

### 5.2. Illustrative Impact Scale

| Level | Illustrative Description |
| --- | --- |
| Low | Narrow impact, easily remediated, no significant impact on sensitive data or core operations |
| Medium | Affects a group of users or functions, requires coordinated handling but recoverable within expected capacity |
| High | Exposure of sensitive data, corruption of critical transactions, or significant disruption to core operations |
| Very high | Widespread impact, hard to reverse, loss of critical data, or severe consequences for people and the organization |

For practical use, the scale needs more specific criteria per dimension: data type, scale, duration, service scope, and recoverability. Do not use this illustrative table as a substitute for business decisions.

If an organization takes the highest severity across dimensions as the overall impact level, that rule must be documented explicitly. If another method is used, it must also be explained; do not arbitrarily add qualitative labels.

## 6. Combining Likelihood and Impact

Many teams use a matrix to prioritize. A matrix is a decision-support tool, not a natural measurement with absolute precision.

Illustrative internal matrix example:

| Likelihood / Impact | Low | Medium | High | Very high |
| --- | --- | --- | --- | --- |
| Low | Low | Low | Medium | High |
| Medium | Low | Medium | High | Very high |
| High | Medium | High | Very high | Very high |

Keep in mind:

- Two organizations may set different thresholds due to different objectives and risk tolerance.
- A rare scenario with very large consequences may still require treatment or escalation.
- Two scenarios in the same cell do not necessarily require the same treatment action.
- Cost, feasibility, mandatory obligations, and uncertainty also influence the decision.
- Original scenario details must be preserved; a "high" label does not replace the risk record.

### 6.1. Why Not Treat Every Multiplication as Probability?

A team might assign numbers to levels and compute likelihood score multiplied by impact score. If the numbers are merely ordinal codes, their product is a **conventional ranking score**, not a probability, expected loss value, or safety percentage.

For example, a score of 12 does not automatically mean a scenario is twice as dangerous as a score of 6. Quantitative relationships should not be inferred when the scale does not support them.

Quantitative assessment requires appropriate models, data, units, and uncertainty representation. Simply adding decimal places to a scoring sheet does not turn a qualitative assessment into an exact measurement.

### 6.2. Avoiding Flawed Oversimplified Formulas

No universal arithmetic formula like "threat times vulnerability times asset" can replace describing the scenario. Those factors help analyze causes and conditions, but they can only be entered into a calculation model when each variable is clearly defined and the model fits the purpose.

A good assessment can be entirely qualitative, provided it is consistent, evidence-based, and leads to verifiable decisions.

## 7. Pre-Control, Residual, and Target Risk

### 7.1. Pre-Control Risk

**Pre-control risk**, often called inherent risk, is the assessment before accounting for a specified set of controls.

It must be stated clearly which set of controls is being excluded from the assessment. In a real system, assuming "no controls at all" may not be useful because the system always has foundational constraints.

Example:

> Assess the cross-record access scenario before accounting for object-level authorization checks and organization constraints; retain the assumption that the caller must be logged in.

Defining the scope this way helps readers understand why likelihood was rated at the chosen level.

### 7.2. Residual Risk

**Residual risk** is the risk remaining after accounting for the controls actually active within the assessment scope.

Do not lower the risk rating just because a control:

- Has been documented.
- Has an implementation task created but not yet completed.
- Works on one API path but is missing on the export path.
- Has code written, though it is unknown whether production configuration enables it.
- Is advertised by a vendor without a verified scope of applicability.

Any reduction must have a rationale: which step the control prevents, which consequences it limits, and what evidence supports the conclusion.

### 7.3. Target Risk

**Target risk** is the expected level after executing a treatment plan. It is a forecast for decision-making, not an achieved state.

| State | Example | Proper Recording |
| --- | --- | --- |
| Before selected controls | Object-level record authorization checks not yet counted | State assumptions and initial rating |
| Current | Some APIs check authorization, but export API is still missing it | Assess residual risk based on existing scope |
| Target | Plan to apply uniform checks and negative tests | Record expected level and criteria to meet |
| Post-verification | Controls deployed with sufficient evidence in scope | Update residual risk while preserving evidence boundaries |

### 7.4. Where Do Controls Act?

- **Preventive:** reduces the likelihood of performing the action or prevents escalation to consequences, such as checking authorization before returning data.
- **Detective:** helps recognize abnormal actions or indicators, such as detecting bulk access outside normal patterns.
- **Responsive and corrective:** limits duration or scope of impact, such as revoking access and restoring data.
- **Scope-reducing:** limits the amount of data or systems affected, such as separating permission and data domains.

A single measure may support multiple purposes. However, logs alone do not prevent the first unauthorized read. Alerts only reduce consequences if someone or a mechanism acts promptly.

Similarly, backups can reduce data loss consequences if they are restorable. They do not prevent data theft and may create additional copies that must be protected.

## 8. Risk Treatment Decisions

Common treatment options include:

| Treatment | Meaning | Example | Limitations |
| --- | --- | --- | --- |
| Avoid | Change or stop the activity creating the scenario | Stop collecting unnecessary sensitive fields | Must verify whether business objectives are still met |
| Reduce | Change likelihood or consequences | Authorization checks, scope limits, recovery drills | Risk may still remain |
| Share or partially transfer | Allocate responsibilities, services, or consequences by agreement | Use a specialized service with clear responsibilities | Does not automatically eliminate technical risk or retained responsibility |
| Accept | Decide to bear the residual risk under defined conditions | Accept a time-bound limitation with monitoring | Requires authorized approver, rationale, and review conditions |

A risk may require combining multiple options. For example, an organization avoids storing certain fields, uses an external service for one processing step, implements authorization, and accepts the remaining uncertainty under governance.

### 8.1. Acceptance Does Not Mean Forgetting

An acceptance decision should record:

- The scenario and residual risk level being accepted.
- Rationale, alternatives considered, and limitations reviewed.
- The authority making the decision.
- Operating conditions and controls that must be maintained.
- Expiration date or review schedule.
- Events that invalidate the decision.

Technical implementers do not implicitly hold authority to accept all business consequences. The risk owner must have appropriate authority; the technical team provides analysis and evidence.

### 8.2. Risk Appetite and Tolerance Limits

**Risk appetite** expresses the types and levels of risk an organization is willing to pursue or retain to achieve objectives. **Risk tolerance** specifies acceptable limits for a given scope or objective.

For example, a service may have limits on outage duration or scope of affected data. These limits must be defined and agreed upon by owners; development teams should not infer them from the color of a matrix cell.

A risk exceeding tolerance may require escalation, changing release scope, or adding controls. Do not lower scores just to make the plan look compliant.

## 9. From Risk to Security Requirements

### 9.1. Traceability Chain

```text
Business objectives and assets
             |
             v
Risk scenario + rationale + uncertainty
             |
             v
Treatment decision
             |
             v
Security requirements with acceptance criteria
             |
             v
Architecture components and implementation
             |
             v
Testing, operational, and drill evidence
             |
             v
Residual risk assessment and next decision
```

There is no mandatory one-to-one mapping. One risk may require multiple requirements; one requirement may support multiple risks. What matters is preserving rationale and scope so that when the system changes, the team knows what needs re-evaluation.

### 9.2. Cross-Organization Access Risk Example

Suppose a customer record portal has APIs for reading details, searching, and exporting files. The risk is identified as **R-01**:

> Users of organization A could receive records belonging to B if an access path fails to check record-level authorization and organization scope, leading to exposure of data outside granted scope.

Derived requirements might include:

| ID | Requirement | Enforcing Component | Acceptance Criteria |
| --- | --- | --- | --- |
| SEC-REQ-01 | Every record-reading path must authenticate identity and determine organization scope from a trusted source | Authentication mechanism and business service | Unauthenticated requests are rejected; caller-modified parameters cannot expand scope |
| SEC-REQ-02 | Detail read, search, and export must check data authorization before returning results | Record service, queries, and export jobs | User A does not receive B's data when changing IDs, filters, pagination parameters, or output formats |
| SEC-REQ-03 | Exported files must be bound to the subject and scope granted at access time per policy | File storage and download path | Other users or subjects whose permissions were revoked cannot download per defined revocation rules |
| SEC-REQ-04 | In-scope denied access attempts must generate audit events without sensitive record contents | Application and log store | Denials include subject, referenced object, timestamp, and outcome; record payload is not logged |
| SEC-REQ-05 | Permission revocation must have an effective time limit covering active sessions, caches, and related background jobs | Identity, record service, and background jobs | Time from valid revocation event until in-scope paths stop serving data is measurable |

SEC-REQ-05 is not a complete specification if it stops at "has a time limit." It must specify the owner-approved threshold, measurement start and end points, and behavior of in-flight jobs.

Illustrative example:

> After the system receives a valid permission revocation event, in-scope record-reading and file-download paths must stop serving data under that permission within at most 10 minutes, including existing sessions and cached permissions.

The 10-minute mark is a learning assumption, not a default threshold for every service.

### 9.3. Do Not Confuse Product Names with Requirements

"Use identity management product X" is a solution choice. It does not guarantee that every API checks the correct organization, every export file has appropriate permissions, or permissions are revoked on time.

Requirements should state the desired behavior. Architectural decisions specify the enforcing components. Evidence shows whether those components achieve the behavior in the real scope.

Similarly, "enable encryption" does not directly fix missing authorization if the application still decrypts and returns the record to the wrong user.

## 10. A Complete Design-Level Risk Record

The following example illustrates how to record **R-02: loss of record recoverability**, complementing the data exposure risk above. Levels and targets are illustrative.

```yaml
riskId: R-02
title: cannot-restore-customer-records
scope:
  service: customer-record-service
  environment: production
  assessmentHorizon: next-12-months
objective: restore-required-records-after-primary-region-loss
scenario: >
  After losing the primary region, operations may be unable to restore
  records because backups have not been tested together with the required
  decryption keys, identities, and access policies.
consequences:
  - prolonged-service-interruption
  - inability-to-access-retained-records
currentControls:
  - scheduled-data-backups
evidenceGaps:
  - no-end-to-end-restore-drill
  - key-access-in-recovery-region-not-verified
assessment:
  likelihood: medium
  impact: high
  priority: high
  confidence: low
treatment: reduce
riskOwner: customer-record-service-owner
actionOwners:
  - storage-operations-team
  - identity-and-key-platform-team
requiredEvidence:
  - isolated-restore-drill
  - data-integrity-checks
  - key-and-identity-recovery-test
reviewTrigger: completed-drill-or-recovery-architecture-change
```

This record is a content model, not an executable configuration. In real work, add assessment date, due date, decision-maker, and requirement references.

### 10.1. Explaining Assessment Rationale

- Impact is rated high because inability to access records affects core operations.
- Likelihood is provisionally medium due to lack of full drills, not because a specific probability was measured.
- Low confidence reflects missing evidence; gathering recovery evidence should be prioritized.
- Having scheduled backups is an existing control, but it does not prove the entire recovery path works.

Another option is to keep likelihood as "undetermined" if the organization's methodology allows it. What matters is not presenting assumptions as verified facts.

### 10.2. Required Requirements and Evidence

Recovery requirements can be specified with:

- Scenario: primary region loss where the primary system cannot be used to read data.
- Scope: priority record sets and dependent components.
- Recovery time objective and allowable data loss level.
- Availability of keys, identities, policies, and configurations at the recovery location.
- Method to verify data completeness and integrity.
- Conditions for reopening the service to users.

**RTO** is the recovery time objective. **RPO** is the acceptable data loss objective, usually expressed as a time interval. Both require specific measurement points and scope.

If a drill succeeds in one scenario, that evidence supports the assessment for that corresponding scenario. It does not prove recoverability against every type of data loss or every provider outage.

## 11. How Do Risk and Assurance Levels Relate?

**Assurance level** in this lesson's context is the substantiated level of confidence that requirements and controls meet objectives within a defined scope.

Two questions must be distinguished:

- **Risk:** what could go wrong, how likely is it, and what are the consequences?
- **Assurance:** what evidence supports believing that controls prevent or limit it?

Examples:

| Claim | Available Evidence | Appropriate Conclusion |
| --- | --- | --- |
| "API enforces authorization" | Only a paragraph in the design document | Control intent exists, insufficient basis for implementation effectiveness |
| "API denies cross-organization reads" | Tests cover in-scope identities and access paths | Evidence exists for tested conditions; keep scope boundaries clear |
| "Service is recoverable" | Only observed that backups exist | End-to-end recovery path not yet proven |
| "Region loss scenario meets target" | Drill includes data, keys, identities, and measurements | Increases confidence for the drilled scenario |

Higher risk is usually a reason for stronger evidence, better coverage, or appropriate independent review. However, do not invent fixed mappings like "high risk always equals assurance level 3" without a defined framework.

A thorough test cycle may also uncover gaps and raise the assessed risk rating. That represents improved understanding, not that testing itself created new risk.

Do not say "tested so risk is zero." Evidence always has scope, conditions, and a point in time; both the system and threat environment can change.

## 12. When Should Risk Be Re-Evaluated?

Risk is a contextual judgment, not a label attached once and kept forever. Re-evaluate when there are:

- New sensitive data or a significant increase in affected people.
- New interfaces, Internet exposure, or partner integrations.
- Changes to identity models, authorization, or trust boundaries.
- Changes to providers, deployment regions, keys, or recovery paths.
- New vulnerabilities, incidents, failed tests, or signs of abuse.
- Disabled controls, configuration drift, or stale evidence.
- Changes to business objectives, risk tolerance, or applicable obligations.
- Expiration of a review period for an acceptance decision.

Reviews should preserve history: which assumptions the old assessment relied on, what changed, and why the new decision differs from before.

Metrics such as denied access counts, permission revocation latency, or drill results help monitor control conditions. Do not treat them automatically as complete risk measures; fewer alerts may mean fewer events, or it may mean insufficient monitoring.

## 13. Common Mistakes

| Mistake | Why It Is Problematic | How to Improve |
| --- | --- | --- |
| Recording risk as "SQL injection" or a bug name | Only states a technique or vulnerability without scope and consequences | Write a scenario impacting specific assets and objectives |
| Rating everything high | Does not help prioritize or allocate evidence | Use consistent criteria and explain rationale |
| No incidents seen so rating it low | May lack visibility or conditions have not occurred yet | Examine exposure, vulnerabilities, controls, and evidence gaps |
| Multiplying scores and treating as probability | Ordinal scales do not support quantitative inference | Clearly note it is a conventional ranking score |
| Lowering risk because a fix is planned | Plans have not changed current effectiveness | Separate current risk from target risk |
| Having logs means attacks are prevented | Detection differs from prevention | Specify impact-controlling steps and response processes |
| Outsourcing means risk is gone | Dependencies, configuration, and responsibilities remain | Record shared parts and parts the organization retains |
| Passing one test means absolute safety | Evidence has scope and conditions | Record limitations and maintain verification across changes |
| Engineers self-accepting all risks | May exceed authority over business consequences | Identify appropriate owners and decision-makers |
| Storing only risk color | Loses scenario, assumptions, and rationale | Maintain traceability record from objectives to evidence |

## 14. Self-Check Exercises

### Exercise 1: Distinguishing Risk and Vulnerability

An API can read records by caller-supplied ID. Currently it is known that the API requires login; it is unclear whether organization checks exist.

Distinguish:

1. Known facts.
2. Assumed vulnerability.
3. Risk scenario.
4. Evidence to collect.
5. Requirements that may need to be added if the assumption is confirmed.

**Hint:** Do not declare definite data exposure yet. The scenario should state the possibility of out-of-scope reads if authorization checks are missing. Evidence includes reviewing the processing path and testing out-of-scope identities. Requirements must cover detail, search, and export if they all serve records.

### Exercise 2: Evaluating Controls

A team claims data loss risk is low because "there are daily backups." No test restore has ever been performed, and it is unclear whether decryption keys exist at the backup site.

Identify:

- What the existing control actually proves.
- Evidence gaps.
- Recovery requirements to specify.
- Why target risk cannot be treated as residual risk yet.

**Hint:** A backup schedule does not prove successful restoration. Data, keys, identities, policies, and timing must be verified in a specific scenario. Target risk reduction only becomes current assessment once evidence of control effectiveness exists.

### Exercise 3: Interpreting Risk Scores

An internal table scores scenario A as 12 and scenario B as 6. Can we say A has twice the probability of causing loss as B?

**Hint:** That conclusion cannot be drawn if scores are just products of ordinal levels. You must read the scenarios, scales, and decision rules. Priority scores do not become probabilities or expected losses on their own.

### Exercise 4: Writing a Traceability Chain

Choose the objective "users whose permissions were revoked cannot continue downloading sensitive records." Write:

- A scoped risk scenario.
- Conditions such as active sessions, caches, or download links.
- A requirement with a clearly defined effective time limit.
- Negative test cases and evidence to retain.
- Residual risk, such as previously downloaded copies.

**Hint:** Blocking new downloads does not revoke information already copied. Distinguish what the system controls from consequences that already occurred outside management boundaries.

## 15. Short Recording Template for Practice

```text
RISK-ID:
  Stable identifier.

OBJECTIVE AND SCOPE:
  Assets, services, environments, user groups, and time horizon.

SCENARIO:
  Which threat source could cause which event,
  through which conditions, leading to which consequences.

RATIONALE:
  Known facts, assumptions, evidence, and missing information.

ASSESSMENT:
  Likelihood, impact, prioritization rule, and confidence level.

EXISTING CONTROLS:
  Active controls, scope, and evidence of effectiveness.

TREATMENT:
  Avoid, reduce, share, or accept; decision-maker and deadline.

REQUIREMENTS AND ARCHITECTURE:
  Requirement IDs, required behavior, enforcing components, and owners.

VERIFICATION:
  Test cases, measurements, drills, and acceptance evidence.

RESIDUAL RISK:
  What has not been eliminated and conditions for continued operation.

REVIEW:
  Schedule, trigger events, and responsible owner.
```

A useful risk statement helps the design team explain why a security requirement is needed, how the control changes the scenario, and what evidence must exist before concluding that residual risk is acceptable.
