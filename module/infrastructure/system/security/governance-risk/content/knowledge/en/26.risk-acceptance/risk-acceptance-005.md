# Reassessment conditions

Risk acceptance decisions are made based on the context, data, and controls at the time of approval. Over time, systems may change, vendors may experience incidents, threats may become more severe, or compensating measures may stop working. A decision that was once appropriate may therefore no longer match the current exposure level.

**Reassessment conditions for a risk acceptance decision** are pre-defined milestones, indicators, or changes whose occurrence requires the organization to re-evaluate the basis, scope, conditions, and validity of the acceptance decision. Reassessment determines whether the organization can maintain the risk under the prior decision, must modify conditions, must submit for re-approval, or must transition to another treatment option.

Within `SECURITY_GOVERNANCE_RISK`, reassessment conditions help ensure accepted risks remain aligned with organizational appetite, limits, obligations, and risk capacity. They also provide a mechanism for risk owners to detect early when the approval basis has shifted, enabling reporting, handling, and auditable evidence retention.

## 1. Why must acceptance decisions be reassessed?

Acceptance is not a static state. It is a conditional decision grounded in a specific scenario and a set of assumptions. If assumptions no longer hold, the decision must be re-evaluated.

For example, an organization temporarily accepts the risk of a legacy server because it is network-isolated, stores no new data, and has heightened monitoring. Later, an architectural change connects that server to a new system. Exposure scope has changed, so the prior decision no longer accurately reflects current risk.

Reassessment helps:

- Detect outdated or invalidated assumptions.
- Determine whether risk has increased, decreased, or changed in nature.
- Verify compensating measures still operate and remain effective.
- Ensure the decision stays within approved appetite and limits.
- Detect acceptance conditions that are violated or nearing expiration.
- Review new legal, regulatory, and contractual obligations.
- Determine whether owner, authority, or resource changes are needed.
- Prevent temporary decisions from persisting indefinitely.
- Provide evidence for leadership, audit, and stakeholders.

Not every trigger automatically invalidates an acceptance decision. A trigger is a mandatory signal to assess; the assessment outcome determines whether to maintain, modify, revoke, or replace the decision.

## 2. Two review mechanisms: periodic and event-driven

Organizations should combine scheduled reviews with reviews triggered by material changes.

### Periodic review

Periodic reviews occur on the schedule defined in the decision, policy, or risk governance procedure. The goal is to verify the decision remains suitable even when no obvious anomalous event has occurred.

The cadence may depend on:

- Residual risk level and asset sensitivity.
- Acceptance duration and treatment plan progress.
- Pace of change in technology and the threat environment.
- Testing frequency and ability to collect evidence.
- Legal, regulatory, contractual, and internal policy requirements.
- Degree of dependency on vendors or external systems.

Organizations may review monthly, quarterly, semi-annually, or on another approved cadence. No single cadence fits every decision. High risks, short durations, or volatile controls usually require more frequent review.

### Event-driven review

Event-driven reviews are triggered when signals indicate the assessment basis or acceptance conditions have changed. This may require immediate execution rather than waiting for the next scheduled cycle.

Common events include:

- Incidents or new signs of exploitation.
- System, architecture, configuration, or data flow changes.
- Failure or degradation of compensating controls.
- Vendor, contract, or dependency changes.
- Changes in laws, regulations, or obligations.
- Risk increase or KRI threshold breach.
- Changes in risk appetite, limits, or risk capacity.
- Approaching decision expiration or delayed treatment plans.

### Comparing the two mechanisms

| Criterion | Periodic review | Event-driven review |
|---|---|---|
| Timing | On a pre-defined schedule | When a trigger occurs |
| Objective | Confirm decision remains suitable | Assess impact of a specific change |
| Inputs | KRIs, control evidence, progress, and current context | Event, change, alert, or new intelligence |
| Urgency | Per cycle and risk level | Depends on trigger impact and deadlines |
| Outcome | Maintain, modify, renew, revoke, or switch option | May require immediate action and re-approval |

Periodic review does not replace event-driven review. A decision reviewed last month still needs reassessment today if a severe incident is discovered.

## 3. Categories of reassessment triggers

Organizations should define triggers by category so risk owners know what to monitor and report.

### 3.1. Changes in threats and vulnerabilities

Signals indicating the risk scenario may have become more likely:

- Critical vulnerability emerges in an in-scope component.
- Exploit code or an active campaign targets technology the organization uses.
- Scanning, unauthorized access attempts, or intrusion indicators are detected.
- Accounts, keys, certificates, or credentials are exposed.
- A theoretical threat shifts to active real-world exploitation.
- A new weakness is discovered in the dependency chain.
- Attack patterns evolve, invalidating initial assumptions.

Example: acceptance was approved assuming an administrative interface was unreachable from the Internet. A new review finds network configuration exposed that interface. This trigger requires immediate reassessment.

### 3.2. Incidents, near misses, and audit findings

Events showing risk may have materialized or controls are ineffective:

- An information security incident occurs on an in-scope asset or similar system.
- A near miss occurs—a situation that nearly caused an incident before being blocked.
- Penetration testing uncovers exploitability omitted from the prior assessment.
- Audit finds controls are unoperated or evidence is unreliable.
- Customer complaints or partner reports reveal unassessed impacts.
- Internal findings show impact scope exceeds assumptions.

Incidents on other systems can also serve as triggers if those systems share technology, vendors, configurations, or operating models. Similarity must be evaluated before concluding.

### 3.3. Changes in assets, systems, and architecture

Changes that may alter scope or exposure:

- System connects to new networks, applications, or environments.
- Cloud migration, storage region shift, or deployment architecture change.
- API integrations, added features, or altered data flows.
- Expansion of user count, customer base, or privileged accounts.
- Increased data types, sensitivity, or processing volume.
- Changes in security configurations, network segmentation, or authentication mechanisms.
- Assets reach end-of-support, end-of-life, or change ownership.
- Usage expands beyond approved purpose.

A minor technical change can have major impact if it invalidates a key assumption in the acceptance decision.

### 3.4. Changes in controls and compensating measures

Acceptance often relies on controls to keep risk within limits. Reassess when:

- Compensating controls are disabled, faulty, or inoperable.
- Coverage of EDR, MFA, DLP, SIEM, or monitoring tools drops.
- Access reviews or patching processes are missed.
- Testing shows a control fails to detect or block expected behavior.
- Operating staff or alert responders are no longer assigned.
- Logs are not collected, retained, or protected as committed.
- Emergency access privileges are not revoked on time.
- A control depends on a vendor or system currently experiencing an outage.

If approval conditions mandate continuous operation of a control, losing that control may require emergency action prior to completing reassessment.

### 3.5. Vendor and supply chain changes

Triggers include:

- Change of vendor or subcontractor.
- Vendor changes data processing, storage, or access locations.
- Changes in contract terms, SLAs, or audit rights.
- Vendor notifies of an incident, vulnerability, or security breach.
- Vendor loses certification or fails control commitments.
- Dependency increases or fallback options become unviable.
- Monitoring evidence or notifications fail to arrive on time.

Organizational acceptance cannot rely on assuming a vendor maintains controls if contracts, evidence, or actual capabilities have changed.

### 3.6. Legal, regulatory, and contractual changes

Reassess when:

- New or amended regulations affect operations.
- Regulators issue guidance or enforcement requirements.
- New contracts impose different security requirements, notification timelines, or inspection rights.
- Data processing roles or data transfer scopes change.
- Licensing conditions or industry standards change.
- Formal complaints, disputes, or regulatory inquiries arise.
- Internal policies or customer commitments are updated.

Legal and compliance must clarify actual obligations, effective dates, and compliance deadlines. Do not wait for the review cycle if compliance deadlines are shorter than that cycle.

### 3.7. Changes in risk appetite, limits, and capacity

Acceptance may become inappropriate when:

- Leadership changes risk appetite or tolerance levels.
- Operating limits are adjusted.
- The organization loses resources or recovery capability.
- Aggregate impact of other risks increases.
- A service becomes designated as critical.
- The organization expands into new markets or alters strategy.
- Concentration in a vendor, technology, or region increases.

An individual risk may not change, yet the organization’s aggregate exposure may have grown enough to require reassessment.

### 3.8. Triggers from the decision’s own conditions

Triggers recorded directly in the acceptance file:

- Expiration date or review date arrives.
- Planned treatment milestones are missed.
- KRIs breach warning thresholds or limits.
- Compensating measures are no longer maintained.
- Usage exceeds accepted scope.
- Risk owner or approver changes.
- Prerequisite conditions cease to hold.
- Termination events or revocation conditions trigger.

These triggers must be linked to alert recipients and specific actions from the moment of approval.

## 4. Classifying trigger urgency levels

Not every change requires the same response speed. Organizations can classify triggers by impact level, likelihood of risk escalation, and required action deadline.

| Level | Illustrative situation | Initial action |
|---|---|---|
| Urgent | Signs of active exploitation, ongoing incident, critical control failure, or material acceptance condition breach | Notify immediately, apply containment/restrictions, activate response, and escalate |
| High | Critical vulnerability, major scope change, imminent new obligation deadline, or KRI limit breach | Prioritize assessment, define interim measures, and submit decision on short timeline |
| Medium | Vendor change, partial control degradation, or rising KRI trend | Assess within priority cycle, assign owner and deadline |
| Scheduled | Periodic review date or plan milestone arrives | Execute review per process and update record |

Specific classification tiers and response SLAs must be approved by the organization. If immediate harm threatens or short legal notification windows apply, act appropriately first even if the trigger was not pre-classified.

### Distinguishing triggers from conclusions

A vulnerability alert does not automatically prove a system was compromised. A contract change does not automatically invalidate acceptance. A trigger requires verification and impact assessment. During verification, interim measures may be needed to keep risk within limits.

## 5. Defining reassessment conditions upon approval

To avoid relying on memory or personal interpretation, acceptance records must define triggers upfront.

### Components of an operational trigger

Each trigger should describe:

- **Event:** what must happen or change?
- **Scope:** which assets, services, data, or controls are involved?
- **Detection source:** which system, report, audit, vendor, or owner supplies the signal?
- **Threshold:** what level activates the trigger?
- **Owner:** who monitors and verifies?
- **Response deadline:** how quickly must notification or assessment occur?
- **Initial action:** must access be restricted, monitoring heightened, or changes halted?
- **Escalation path:** who must receive notice and who holds decision authority?
- **Evidence:** what data or records must be retained?

### Examples of trigger definitions

| Trigger | Detection source | Initial action | Owner |
|---|---|---|---|
| Critical vulnerability discovered on accepted server | Vulnerability management and vendor advisories | Verify applicability, apply compensating controls, and escalate | System owner |
| Privileged account lacks MFA | IAM/PAM and control reports | Restrict or revoke privilege per process; assess risk | InfoSec and operations |
| KRI breaches threshold for two consecutive cycles | Risk governance dashboard | Open reassessment and submit to risk owner | Risk owner |
| Vendor reports incident affecting data | Vendor notification channel | Activate incident workflow and review obligations | Vendor management |
| Acceptance expiration date reached | Decision tracking system | Reassess and submit renewal or closure ahead of deadline | Risk owner |

Thresholds in examples must be tailored to context and internal rules. Do not apply a single number of days, counts, or severity uniformly across all risk types.

## 6. Reassessment process for acceptance decisions

When a trigger occurs, the organization needs a process to identify what changed and decide next steps.

### Step 1: Log the trigger

Create a record of the event, timestamp, detection source, reporter, original scope, and linked acceptance decisions. If multiple decisions depend on the same asset or vendor, link those files.

### Step 2: Classify urgency

Determine whether the event is ongoing, poses immediate impact, removes critical controls, or triggers time-bound obligations. Escalate and apply emergency measures per process if needed.

### Step 3: Verify information

Check evidence, rule out false positives, and distinguish knowns from unknowns. Document assumptions, data limitations, and confidence levels. Do not delay necessary protective actions merely because final investigation results are pending.

### Step 4: Compare against original approval basis

Review the scenario, scope, assumptions, risk level, compensating controls, appetite, conditions, and duration in the old decision. Pinpoint exactly what has changed.

### Step 5: Reassess risk

Re-evaluate likelihood, impact, control effectiveness, and residual risk under current methodology. If the trigger alters scope, update assets, data, vendors, and stakeholders.

### Step 6: Review obligations and appetite

Determine whether the change affects laws, regulations, contracts, policies, appetite, limits, or risk capacity. Consult legal, compliance, privacy, or specialized functions as needed.

### Step 7: Propose outcome

The risk owner may propose:

- Maintain acceptance under current basis and conditions.
- Maintain while modifying compensating measures, scope, or monitoring frequency.
- Shorten duration or add treatment milestones.
- Submit for re-approval due to changed risk level or authority.
- Revoke acceptance and shift to mitigation, avoidance, or sharing/transfer.
- Pause operations during treatment if risk is no longer suitable.

### Step 8: Approve per authority

Submit to the authorized decision-maker with updated file, rationale, options, conditions, and consultation inputs. If the old decision expired or the trigger invalidated acceptance conditions, do not continue citing the old decision as active approval.

### Step 9: Update records and communicate

Record the outcome, approver, effective date, scope, conditions, duration, and actions. Notify operations, control owners, vendors, or stakeholders as necessary.

### Step 10: Track execution

Verify interim actions and new conditions are implemented. Monitor KRIs, deadlines, and subsequent triggers. If actions miss deadlines, escalate and reassess per process.

### Reassessment flow

~~~text
Trigger occurs
       |
       v
Log and classify urgency
       |
       v
Verify evidence and scope
       |
       v
Compare with approval basis
       |
       v
Reassess risk and obligations
       |
       v
Propose handling outcome
       |
       v
Approve at proper authority
       |
       v
Update decision and communicate
       |
       v
Monitor new conditions
~~~

## 7. Possible outcomes after reassessment

Review does not inevitably lead to revoking acceptance. Outcomes must reflect the risk level and context after trigger verification.

| Outcome | When appropriate | Required action |
|---|---|---|
| Maintain decision | Trigger does not materially change approval basis; conditions remain met | Record basis for maintaining and next review date |
| Maintain with new conditions | Risk increased slightly or needs supplemental controls | Update conditions, KRIs, owners, and duration |
| Modify scope/duration | Assets, services, or treatment plan changed | Reassess scope and approve modification |
| Renew | Treatment targets unfinished yet risk remains acceptable per policy | State rationale, fresh assessment, and obtain approval before expiration |
| Re-approve | Risk level, appetite, authority, or major conditions changed | Submit to authorized level per current matrix |
| Revoke acceptance | Risk exceeds limits, material condition breached, or acceptance no longer suitable | Stop relying on old decision and execute treatment plan |
| Switch treatment option | Mitigation, avoidance, or sharing is more appropriate | Establish plan, owner, deadline, and evidence |
| Close decision | Activity ended or risk eliminated per criteria | Retain closure evidence and update risk register |

### Maintain decision

If the trigger is verified yet does not alter risk level or conditions, the organization may keep the acceptance. Records must still log the trigger, evidence, rationale, and confirming party.

### Modify conditions

If risk rises yet remains manageable, the organization may add monitoring, restrict scope, require controls, or shorten duration. Modifications must be approved by proper authority and communicated to implementers.

### Revoke decision

If risk exceeds appetite or capacity, obligations prohibit continuation, or critical compensating controls fail, the organization must revoke acceptance per process. Revocation must accompany treatment actions such as restricting access, pausing, replacing, or mitigating.

## 8. Mandatory reassessment conditions in acceptance records

A record may use the following structure to define triggers.

| Field | Content |
|---|---|
| Acceptance decision ID | Link to original decision |
| Risk owner | Person accountable for monitoring |
| Approval date | Timestamp decision took effect |
| Periodic review date | Scheduled assessment checkpoint |
| Expiration date | Point decision expires unless renewed |
| Event-driven triggers | Changes and signals requiring reassessment |
| Activation thresholds | Qualitative or quantitative criteria |
| Monitoring source | System, report, or information provider |
| Notification deadline | Timeframe to report the trigger |
| Urgency level | Classification and response prioritization |
| Interim action | Protective measures during verification |
| Escalation recipients | Roles or management levels to notify |
| Termination conditions | Events forcing immediate stop or reassessment |
| Evidence | Logs, reports, minutes, and review results |

### Fillable trigger template

~~~text
Decision ID:
Accepted risk:
Risk owner:
Approval date / expiration date:
Periodic review date:

Trigger:
Event description:
Asset/service scope:
Detection source:
Activation threshold:
Urgency level:
Notification deadline:
Verification owner:
Interim action:
Escalation recipients:
Evidence to retain:

Review outcome:
Decision to maintain/modify/renew/revoke:
Approver:
Effective date:
Next review date:
~~~

## 9. Roles and responsibilities in reassessment

Reassessment requires clear accountability from trigger detection to outcome approval.

| Role | Typical responsibility |
|---|---|
| Risk owner | Monitors triggers, initiates reviews, updates assessments, and proposes outcomes |
| Asset / service owner | Reports changes in scope, data, configurations, and operations |
| Control owner | Reports control degradation, supplies evidence, and restores effectiveness |
| Information security / SOC | Detects incidents, vulnerabilities, threat shifts, and provides technical evidence |
| Risk governance | Tracks review schedules, verifies appetite, limits, methodology, and escalations |
| Legal / compliance | Assesses changes in obligations, deadlines, and legal/contractual constraints |
| Vendor management | Tracks third-party notices, service changes, and vendor evidence |
| Approver | Decides to maintain, modify, renew, or revoke per authority |
| Internal audit | Independently evaluates trigger mechanisms, records, and condition execution |

### Illustrative RACI

RACI comprises Responsible (executes), Accountable (ultimately accountable), Consulted (advises), and Informed (notified).

| Activity | Risk owner | InfoSec/SOC | Control owner | Risk governance | Legal/compliance | Approver |
|---|---|---|---|---|---|---|
| Monitor triggers | A | R | R | C | C | I |
| Log event | A | R | R | C | C | I |
| Reassess risk | R | C | C | A/C per policy | C | I |
| Review obligations | C | C | I | C | R/A | I |
| Propose outcome | R | C | C | C | C | I |
| Approve changes | I | C | C | C | C | A |
| Update and track | R | R | R | A/C | C | I |

RACI must be adapted to organizational structure. Whoever detects a trigger is responsible for reporting it per process, even if they are not the risk owner.

## 10. Linking reassessment conditions to KRIs and monitoring

KRIs turn triggers into trackable signals. However, not every trigger can be measured by a single number. Organizations can combine quantitative metrics, qualitative conditions, and confirming events.

### Quantitative KRIs

Examples:

- Number of open critical vulnerabilities past due.
- Percentage of privileged accounts failing authentication requirements.
- Service outage duration.
- Count of alerts breaching thresholds.
- Percentage of critical log sources stopped sending.
- Days delayed against treatment plan milestones.
- Percentage of critical vendors with incomplete assessments.

### Qualitative triggers

Examples:

- Regulators issue new requirements.
- Vendor notifies of an incident affecting data.
- Executive management alters risk appetite.
- A service is designated as critical.
- A new attack method emerges altering assumptions.

### Threshold design

Each KRI requires:

- Definition and calculation formula.
- Data source and accountable owner.
- Collection frequency.
- Warning threshold and escalation threshold.
- Action when approaching or breaching threshold.
- Rules for handling missing or unreliable data.

Thresholds should not be set merely to create an illusion of control. Thresholds must tie to risk level, needed response time, and actual organizational capability.

## 11. Response deadlines and overdue management

Triggers work only if information is acted upon promptly. Organizations must set deadlines for each activity:

- Time to log trigger after detection.
- Time to notify the risk owner.
- Time for initial fact verification.
- Time to apply interim protective measures.
- Time to complete risk reassessment.
- Time to submit and approve the new decision.
- Time to complete conditions or remediation actions.

Deadlines must reflect urgency, event type, obligations, and impact level. Do not use an internal SLA to override mandatory legal or contractual deadlines.

### When overdue

If a review cannot finish on time:

1. The owner must report the reason and remaining tasks.
2. Identify interim risk and temporary measures.
3. Escalate if the old decision nears expiration or conditions were breached.
4. Request renewal or a treatment option under proper authority.
5. Record the approver, new deadline, and supplemental conditions.

Never assume acceptance remains valid past expiration simply because a renewal file is under review. Follow approved conditions and active policies.

## 12. Practical example: reassessing acceptance upon architectural change

An organization accepted risk on a legacy records management system for 90 days pending migration. The decision required network isolation, no new data ingestion, restricted admin access, and heightened log monitoring.

### Trigger occurs

The project team proposes connecting the legacy system to a new reporting platform to sync data during migration. This change introduces a new connection path and potentially expands data access scope.

### Verification and classification

The system owner logs the change and identifies data flows, service accounts, and access privileges. Risk governance links the change to the active acceptance decision. InfoSec evaluates connection paths, authentication, encryption, segmentation, and monitoring capability. Legal/compliance is consulted if data or processing vendors change.

### Reassessment

The assumption “server is isolated” no longer holds. Likelihood of unauthorized access may increase due to an expanded attack surface; impact may increase if the reporting platform accesses additional data categories. Original compensating controls were not designed for the new connection.

### Options

| Option | Evaluation |
|---|---|
| Keep prior acceptance and connect immediately | Unsuitable because the change invalidates assumptions and lacks verified controls |
| Reject the connection | Preserves old acceptance scope; may affect project schedule |
| Design controlled connection and submit for re-approval | Viable after evaluating data flows, accounts, monitoring, and testing |
| Revoke acceptance and shift to another treatment option | Necessary if risk cannot be maintained within limits |

### Decision and tracking

The organization pauses the connection until evaluation and testing complete. The risk owner submits an updated record detailing the new scope, supplemental controls, KRIs, duration, and approval level. If approved, the new decision supersedes old conditions and is tracked separately.

This example shows triggers can arise from seemingly routine project changes. Timely review prevents applying an acceptance decision to a shifted context.

## 13. Practical example: compensating control loses effectiveness

An acceptance decision allows maintaining a legacy application provided EDR operates on all servers and logs forward to SIEM. The monitoring dashboard detects one server stopped sending telemetry for several hours.

This is a major trigger because the detection compensating condition may have been breached. The SOC verifies agent status, operations checks recent changes, the risk owner is notified, and interim measures such as access restriction or server isolation are applied per procedure if needed.

Next, the organization assesses whether the server was compromised, why telemetry stopped, duration of the blind spot, and risk level during the gap. If the control cannot be restored rapidly or signs of compromise appear, acceptance may need suspension or revocation. If the technical fault is resolved, testing confirms monitoring resumed, and risk remains materially unchanged, the organization may maintain the decision with updated review records.

## 14. Managing multiple acceptance decisions sharing a trigger

One trigger can affect multiple decisions. For instance, a cloud vendor outage can impact multiple services, or a vulnerability in a shared library can affect numerous applications.

Organizations must:

- Maintain links among acceptances, assets, services, and vendors.
- Identify all decisions relying on the affected component.
- Assess aggregate impact and concentration levels.
- Notify all relevant owners simultaneously.
- Avoid handling records purely in isolation when the trigger is systemic.
- Consolidate findings upward to governance to review shared appetite and limits.

If multiple decisions rely on one control or data source, failure of that control can undermine multiple acceptances simultaneously.

## 15. Evidence to retain for every reassessment

Review records must allow an examiner to reconstruct the trigger, assessment, and decision.

Typical evidence includes:

1. Trigger record with timestamp and detection source.
2. Links to related acceptance decisions and risks.
3. Verification evidence of the event or change.
4. Scope and urgency assessment.
5. Comparison against original assumptions, conditions, and controls.
6. Updated risk assessment results.
7. Inputs from InfoSec, business, legal, compliance, or vendors when needed.
8. Options analysis and recommendation.
9. Decision to maintain, modify, renew, revoke, or switch option.
10. Approver, authority basis, and effective date.
11. New conditions, KRIs, duration, and owners.
12. Evidence of communication and action completion.

Records must maintain versioning, access controls, retention periods, and links to evidence sources. Where sensitive details exist, share strictly on a need-to-know basis under security policy.

## 16. Metrics for tracking reassessment effectiveness

Organizations may track:

| Metric | Meaning |
|---|---|
| On-time acceptance review rate | Measures adherence to review cycles |
| Open unaddressed triggers | Shows backlog of unresolved issues |
| Time from trigger to logging | Evaluates detection and reporting capability |
| Time from trigger to reassessment | Measures governance response speed |
| Rate of triggers properly urgency-classified | Evaluates coordination quality |
| Expired acceptances without new decisions | Identifies governance exposure |
| On-time completion rate of post-review actions | Measures execution effectiveness |
| Decisions modified or revoked | Indicates context volatility and assumption quality |
| Rate of records with sufficient evidence | Evaluates traceability and audit readiness |
| Repeat triggers from identical root causes | Identifies unresolved underlying problems |

Metrics must not be interpreted in isolation. A high acceptance revocation rate may reflect strong monitoring and timely decisions rather than initial process failure. Conversely, zero modified decisions does not prove triggers are reliably detected.

## 17. Common mistakes

- **Reviewing only on schedule:** missing incidents, changes, and alerts arising between cycles.
- **Not defining triggers at approval:** monitors do not know which events require escalation.
- **Treating every trigger as grounds for revocation:** overreacting without assessing actual impact.
- **Treating triggers as informational only:** failing to open a review or assign an owner.
- **Not classifying urgency:** handling a critical vulnerability like a routine change.
- **Not linking triggers to decisions:** unable to identify which acceptances or assets are affected.
- **Not checking initial assumptions:** merely updating scores without identifying what changed.
- **Not tracking expiration dates:** acceptances continue being used after expiry.
- **Automatic renewal:** failing to reassess risk or conditions.
- **Not retaining evidence:** unable to prove triggers were verified and resolved.
- **Examining risks only individually:** overlooking multiple acceptances sharing a vendor or control.
- **Not updating owners:** alerts sent to individuals who changed roles or lack remediation rights.
- **Not tracking post-approval actions:** new decisions issued while conditions go unimplemented.

## 18. Reassessment conditions checklist

When creating or reviewing an acceptance decision, check:

- Clear periodic review date and expiration date exist.
- Event-driven triggers match the risk scenario.
- Triggers have thresholds, detection sources, and accountable owners.
- Urgency classifications and response deadlines exist.
- Interim actions exist for severe triggers.
- Escalation paths and approval authorities exist.
- Review mechanisms exist for changes in threats, assets, controls, vendors, or obligations.
- Handling rules exist when KRIs breach thresholds or conditions are violated.
- Processes exist for renewal, modification, revocation, and closure.
- Links exist to other co-dependent acceptances.
- Evidence records and decision history exist.
- Metrics exist to track review effectiveness and overdue handling.

## 19. Conclusion

Reassessment conditions ensure risk acceptance decisions remain appropriate as context evolves. Organizations must combine periodic reviews with event-driven reviews, defining triggers from threats, incidents, assets, controls, vendors, obligations, appetite, and the decision’s own conditions.

Each trigger requires a detection source, threshold, owner, deadline, and action. When a trigger occurs, the organization must verify, compare against the approval basis, reassess risk, and route outcomes to proper authority. Outcomes may include maintaining, modifying, renewing, revoking, or switching to another treatment option. Retaining evidence and tracking actions keeps acceptance decisions accountable, auditable, and aligned with actual risk levels.
