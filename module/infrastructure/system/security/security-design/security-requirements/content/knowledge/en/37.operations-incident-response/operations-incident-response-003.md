# Incident triage: from operational signals to response requirements

## 1. Which decisions does incident triage inform?

In operations, an alert might just be a failed login, a configuration error, or a sign of unauthorized data access. If every alert is labeled a critical incident, the response team will struggle to focus. If incidents are only recognized once root cause and impact are fully known, containment may come too late.

Incident triage is the process of assessing and updating the incident description to choose an appropriate response level:

- Which category does the issue belong to?
- Which assets, data, users, or tenants have been or could be affected?
- How severe is the impact?
- Are conclusions based on confirmed facts or hypotheses?
- Who is responsible, what work must start, and within what deadline?
- When must it be re-evaluated?

In the security requirements module, the goal is to turn these decisions into rules clear enough to implement, operate, and verify. A statement like "handle incidents promptly" does not tell when the clock starts, who must acknowledge, or what happens if no one responds.

Levels and time milestones in this lesson are illustrative conventions. Organizations need to choose policies suited to their services, assets, risks, and defined obligations.

## 2. Distinguishing events, alerts, and incidents

| Concept | Meaning | Example |
| --- | --- | --- |
| Event | A recorded occurrence in the system | A failed login or role change |
| Alert | A signal needing review per a detection rule | Multiple failed logins over a time period |
| Incident | Situation meeting organizational incident criteria and needing corresponding response flow | Account compromised and performing unauthorized actions |
| Finding or weakness | Issue needing remediation, not necessarily an active incident | Overly broad permission discovered during review |
| Investigative hypothesis | An explanation needing verification | Worker may have used the wrong tenant when generating export |

Not every event creates an alert, and not every alert is confirmed as an incident.

A weakness without exploitation evidence may still require urgent remediation. However, the record must distinguish discovering a weakness from observing unauthorized impact.

Conversely, an organization can trigger incident response on a well-founded suspicion when potential impact is high, even before full confirmation. "Suspected" status does not mean signals may be ignored.

A service disruption can be an operational incident, a security incident, or both depending on criteria and impact. Knowing the attacker's identity is not required before assessing availability impact.

## 3. Do not collapse every decision into one label

An incident record should separate at least the following dimensions:

| Dimension | Question | Illustrative values |
| --- | --- | --- |
| Incident category | What is being harmed or which control failed? | Unauthorized access, data exposure, integrity error, disruption |
| Scope | Who and which components are affected? | One account, one tenant, multiple tenants, undetermined |
| Impact | What are actual and potential consequences? | Sensitive data exposed, permission altered, business halted |
| Certainty | What has been proven? | Suspected, confirmed, hypothesis refuted |
| Severity | How significant is the impact per policy? | SEV-1 through SEV-4 in the example |
| Action priority | What must be done first and why? | Stop ongoing impact, preserve data, investigate further |
| Handling state | Which phase is work in? | Assessing, containing, recovering, monitoring, closed |

An incident can simultaneously be an authorization issue, cause data exposure, and affect privacy. It is not mandatory to pick only one category if doing so loses information.

"Data exposure unconfirmed" is an evidence state. It is not a severity level.

"Contained" is an impact-control state. It does not by itself prove data was never accessed or that past impact has been reversed.

## 4. Usable incident category catalog

A catalog should be stable enough for routing and aggregation while still allowing updates when new evidence arrives.

| Category | Signs or situations | Key triage questions |
| --- | --- | --- |
| Authentication and identity | Unauthorized session use, leaked credentials | Which account, what privilege level, are sessions still valid? |
| Authorization and tenant boundary | User reads or modifies out-of-scope objects | Which objects, which access path, are multiple tenants involved? |
| Data confidentiality | Content or secrets appear where unauthorized | Data class, recipient, accessibility, and time window? |
| Integrity | Data, configuration, or decisions altered without authorization | Can trusted state and business impact be determined? |
| Availability and recoverability | Critical service disrupted, recovery fails | Which functions lost, which dependencies affected, degradation level? |
| Privacy and processing purpose | Data collected, transferred, or retained contrary to policy | Which data groups, purposes, recipients, and processing scope? |
| Integration secrets and dependencies | Integration key exposed, external party reports related incident | Key permissions, dependency scope, and propagation impact? |
| Observability and operational controls | Audit cut off, alerts not running, trails modified | In what scope is detection lost, are there accompanying impacts? |

Do not treat category names as root-cause conclusions. For instance, "data exposure" describes impact; the cause might be authorization, storage configuration, logs, or an integration flow.

"Unknown cause" must not replace all known triage facts. It is possible to know tenant A's data was returned to tenant B even before knowing why the query erred.

### 4.1. Primary category and supplementary labels

The following can be used:

- Primary category to select the coordination group.
- Supplementary labels to track related impacts or controls.
- Links to incidents or alerts in the same chain.
- A separate field for root-cause hypotheses.

For example: primary category is authorization, supplementary labels include data confidentiality and privacy. Do not open three independent incidents merely to reflect three labels if they belong to one situation requiring joint coordination.

Conversely, do not merge independent incidents solely because they involve the same vendor. Merging must preserve scope, evidence, and handling accountability.

## 5. Assessing impact and scope

### 5.1. Factors to gather

Severity should not rely solely on request counts or account counts:

| Factor | Assessment content |
| --- | --- |
| Sensitivity and asset value | Integration secrets, admin privileges, personal data, critical business data |
| Confidentiality impact | Was data returned, made public, or transferred to unauthorized parties? |
| Integrity impact | Were permissions, data, configurations, or critical decisions altered? |
| Availability impact | Which functions stopped, user scope, duration, and workaround availability |
| Privilege breadth | A single object vs. an identity able to affect multiple systems |
| Continuation and spread potential | Access paths still open, keys still valid, background jobs still running |
| Detectability and recoverability | Sufficient trails, where trusted state resides, whether backups are usable |
| Business criticality | What the service and timing mean to actual operations |
| Consequences for stakeholders | Potential for significant harm to users or dependent parties |
| Applicable obligations and commitments | Are there assessment, coordination, or notification requirements needing review by responsible roles? |

One exposed admin key can matter more than thousands of denied requests. One highly sensitive record can have major impact despite low volume.

Do not use encryption-at-rest status to automatically dismiss impact if data was returned through a technically valid API to the wrong person.

### 5.2. Separating confirmed, potentially affected, and unknown

Example:

- **Confirmed:** two tenant A documents returned to a tenant B identity.
- **Potentially affected:** the same processing path serving multiple tenants in the buggy version.
- **Unknown:** how many requests occurred during the log gap and whether recipients retained the data.

Do not record "two documents affected" as the final total scope if that is merely what has been observed so far.

Do not record "no data exposure" solely because download logs were not found. The logging path may lack coverage or sufficient retention.

Unknown does not automatically mean the worst case happened. Use substantiated possibilities and architectural limits to choose response levels while clearly recording unconfirmed items.

## 6. An illustrative severity model

Organizations may choose different names and tier counts. The table below uses SEV-1 as highest.

| Level | Illustrative impact criteria | Corresponding response |
| --- | --- | --- |
| SEV-1 — Critical | Very large ongoing impact or credible likelihood of impacting critical scope: broad control privileges compromised, highly sensitive data broadly accessible, severe integrity loss, or critical recovery capability untrusted | Immediate coordination, mobilize required roles, prioritize stopping impact and continuous assessment |
| SEV-2 — High | Significant impact confirmed or strongly grounded, scope likely bounded; still requires fast response and multi-party coordination | Clear owner, contain impact per plan, and update regularly |
| SEV-3 — Medium | Limited impact, scope reasonably bounded, no signs of significant spread, and protective measures remain effective | Handle within agreed deadlines, investigate, and monitor changes |
| SEV-4 — Low | Minor-impact incident with low scope and consequences per policy, not needing urgent coordination | Track to resolution, retain record, and watch escalation triggers |

Qualitative descriptions must be made concrete for the service: what critical assets are, which data classes are sensitive, what outage duration or scope crosses thresholds.

Do not use the sample table to infer a complete policy for every organization.

### 6.1. How to use the table

- Check known impact and grounded potential impact.
- If multiple criteria apply, select the response level satisfying the more severe criterion.
- Record rationale, evidence, and assumptions.
- Keep a provisional level when needed while setting a re-evaluation time.
- Upgrade immediately when new information changes response requirements.

A benign alert does not default to SEV-4. If it does not meet incident criteria, close the alert after evaluation and retain rationale per process.

A broad threat deduced purely from unsupported speculation should not be turned into fact in the record. Yet when an exposed key genuinely holds system-wide privileges, privilege breadth is concrete grounds to consider major impact even before exact counts exist.

### 6.2. Certainty does not remove the need to respond

Can be recorded as:

```text
Confirmation status: grounded suspicion
Primary category: credential exposure
Provisional severity: SEV-1
Basis: key with broad control privileges appeared in externally accessible location
Known: key value matches an active key
Unknown: whether any unauthorized actions used the key
```

Do not wait to identify every action before beginning to handle the key. At the same time, the record must not assert the attacker took over the system without evidence.

### 6.3. Severity differs from task priority

Severity describes impact per policy. Task priority also depends on:

- Whether impact is ongoing.
- Whether a window exists to prevent harm or preserve data.
- Which dependencies must be handled first.
- Whether temporary measures have taken effect.
- Whether commitments or obligations require separate assessment.

After isolating a faulty path, priority may shift from blocking access to determining scope. Do not lower severity solely to show containment is complete.

Retain initial, current, and highest severity along with change history. Change severity only on policy grounds, not to polish metrics.

## 7. Triage and update workflow

### Step 1: Intake and preserve initial trail

Record source, receipt time, related service, signal description, and receiving person or system.

Distinguish:

- When the behavior may have occurred.
- When the system observed or detected it.
- When the signal reached the incident intake channel.
- When the responsible person acknowledged and triaged it.

Do not use ticket creation time for all milestones if the signal reached the official channel earlier.

Retain only necessary data. Do not copy tokens or sensitive contents into titles and broad communication channels.

### Step 2: Determine whether the incident flow is needed

Check against organizational criteria:

- Has unauthorized impact been observed?
- Is there grounded suspicion with significant impact needing handling?
- Does a condition require immediate response activation?
- Is this a weakness, operational issue, or other signal to monitor?

Record conclusion and rationale. If information is insufficient yet consequences could be major, pick a provisional response level and keep evaluating instead of closing immediately.

### Step 3: Gather minimal information for decisions

Prioritize questions that can change the response:

1. Which assets and privilege levels are involved?
2. Is the access path still active?
3. Has any data or state been affected?
4. What is the confirmed scope and potential spread scope?
5. Have existing measures bounded the impact?
6. Is there loss of audit trails or loss of recoverability?

Do not wait to complete root-cause investigation before initial triage.

### Step 4: Assign category, severity, and owner

Record primary category, related labels, confirmation status, scope, severity, and selection rationale.

Assign an appropriate coordinator or accountable role. If that person fails to acknowledge within the limit, there must be a fallback path per policy.

A severity label without an owner and next action does not produce real response capability.

### Step 5: Trigger scoped actions

Triage must link to playbooks and action authorities.

Examples:

- Exposed key: assess permission scope, revoke or rotate key per related process.
- Cross-tenant access: restrict faulty path and check entry points sharing the control.
- Untrusted integrity: limit further operations that could amplify impact, identify trusted state source.
- Recovery risking restoration of old data or permissions: hold service reopening gate until safety checks pass.

Measures must fit scope. Do not default to shutting down the entire system for every incident.

Evidence preservation must coordinate with impact containment. Do not delay a necessary damage-stopping measure solely to build a perfect record; record changes and their effect on evidence.

### Step 6: Re-evaluate on new information and deadlines

Review triggers include:

- New tenants, accounts, or components emerging.
- Data confirmed more sensitive than expected.
- Discovery of broad-privilege keys or integrity impact.
- Containment measures failing.
- Missing logs or untrusted recovery state.
- Evidence refuting a major hypothesis.
- Scheduled update milestone reached per severity.

Do not wait for a periodic meeting if new information shows immediate escalation is needed.

### Step 7: Finalize triage and requirement lessons

When concluding, preserve:

- Initial and final category and severity, plus changes.
- Confirmed impact alongside remaining bounds.
- Basis for closing or transitioning to monitoring.
- Missing, wrong, or unexecuted requirements.
- Remediation actions and related verification.

Service restoration may not suffice to close an incident if continued access, untrusted state, or mandatory impact assessment remains unresolved.

## 8. Example: suspected cross-tenant data export

### 8.1. Initial information

An alert shows:

```text
actorTenant: B
documentTenant: A
action: EXPORT_DOWNLOAD
outcome: ALLOWED
```

This is a signal needing review. It could be an authorization bug, a tenant-field logging bug, or a specially authorized access mechanism.

Reviewers must confirm field semantics and access policy. Do not treat a caller-supplied tenant field as conclusive proof of identity.

Suppose the endpoint prohibits cross-tenant downloads and identity data from the authoritative source matches the alert. The team has grounds to suspect a security incident.

### 8.2. Triage as events unfold

| Milestone | Information | Illustrative decision |
| --- | --- | --- |
| T0 | One download shows wrong-tenant sign; unknown whether log bug or actual access | Open suspected record, category authorization/data confidentiality; provisional severity per policy, assign owner |
| T1 | Confirmed tenant A content was actually returned to tenant B identity | Confirm incident; given initially narrow scope and significant sensitive data, handle at SEV-2 |
| T2 | Same worker has multi-tenant read permissions, faulty path still open, scope unbounded | Upgrade to SEV-1 per grounded broad-impact criteria; execute containment per playbook |
| T3 | Export path restricted; additional tenant's data found exposed | Record known path blocked, increase confirmed tenant count; keep potential scope separate |
| T4 | Log gap found during buggy version's runtime | Lower scope estimate certainty; do not record observed count as final total |
| T5 | Fix controls and verify related paths; scope assessment meets closure criteria | Update recovery/closure state per policy, keep highest severity and history |

T1 and T2 levels depend on the stated context assumptions. If T1 already involved highly sensitive data or critical assets, policy might require SEV-1 from the start.

Do not downgrade SEV-1 merely because T3 blocked the faulty path. Prior impact and scope determination still require handling.

If investigation later finds the alert came from a tenant mapping bug with no unauthorized access, update the conclusion with evidence without erasing suspicion history and initial response.

### 8.3. Security requirements clarified by the example

Through the incident, the team may discover:

- The API checks permissions on entry, but workers do not enforce tenant boundaries.
- File download paths do not enforce the same policy.
- Audits are insufficient to identify versions and objects.
- No mechanism exists to scope-limit the export function.
- Insufficient data to distinguish confirmed tenants from potentially affected tenants.

These points need to become requirements, designs, and verification criteria, not just a line saying "increase monitoring" in a report.

Example requirement:

> Every export job must bind to a tenant and scope granted from an authenticated source; workers must not use a tenant self-declared by an untrusted message. Testing must include valid users of other tenants and direct download paths.

Incident triage provides input to prioritize and determine impact. It does not by itself prove the changes above have been deployed.

## 9. Specifying operational requirements from triage policy

### 9.1. Illustrative requirement set

| ID | Requirement | Verification criteria |
| --- | --- | --- |
| IR-CLS-01 | Records must have category, confirmation status, known/unknown scope, severity, basis, and owner | Create test record, check mandatory fields and disallow missing decision info |
| IR-CLS-02 | Every signal entering the incident channel must have an owner and initial triage within 15 minutes of channel receipt | Inject synthetic signal, verify intake timestamp, ownership assignment, and triage |
| IR-CLS-03 | Signals meeting defined urgent criteria must be acknowledged by on-call within 5 minutes; if overdue, route to fallback | Simulate acknowledged, unacknowledged, and primary-unavailable cases |
| IR-CLS-04 | New info matching SEV-1 escalation rule must create and route escalation request within at most 2 minutes of receipt | Emit timestamped supplemental info, check request and simulated recipient |
| IR-CLS-05 | Changes to category, severity, or scope must store actor, timestamp, before/after values, and basis | Test updates, inspect history and edit permissions |
| IR-CLS-06 | Triage must link to playbooks, accountable roles, and action scope | Drill each branch, inspect tasks and activation conditions |
| IR-CLS-07 | Records and evidence must restrict permissions, containing no direct secrets in titles or broad channels | Test access rights and synthetic markers across display points |
| IR-CLS-08 | Active high-severity records must have policy-defined re-evaluation milestones; material changes must trigger immediate rule handling | Simulate overdue review and new info, verify reminders/routing |

Thresholds above apply only to the hypothetical policy. A real system needs to consider on-call capacity, risk levels, and its own commitments.

"Intake channel" must be a clearly defined point, such as the incident intake system. Do not shift the start milestone to when an on-call responder opens a ticket to make response times appear shorter.

For IR-CLS-04, creating and routing an escalation request does not mean all containment work finishes in 2 minutes. Activities have separate targets and evidence.

### 9.2. Authority to upgrade, downgrade, and change conclusions

Clearly specify:

- Which roles may set a provisional severity.
- Within what authority an on-call responder can escalate immediately.
- Who may downgrade and what basis is mandatory.
- What must be notified upon change.
- How history is retained and protected.

Do not let urgent escalation be blocked because a routine approver is unavailable if policy has delegated authority to on-call responders.

Downgrading must not erase the highest severity or prior response rationale. Even when a hypothesis is refuted, retain history so later readers understand why the team acted.

### 9.3. Triage does not automatically decide all notification obligations

A SEV level can trigger tasks to assess obligations, contracts, or external coordination. It does not substitute for determining each obligation's applicability conditions.

Do not assume "SEV-1 always requires notifying every customer" or "SEV-3 never needs privacy review."

Operational requirements should specify the assessment owner, required info, coordination channel, and deadlines per confirmed obligations. Do not inject a generic deadline into all incidents.

## 10. Record template preserving clear scope and evidence

The example below uses simulated data and does not describe a real incident:

```yaml
incidentId: INC-SYNTHETIC-001
recordVersion: 3
service: document-export
primaryCategory: AUTHORIZATION_BOUNDARY
relatedCategories:
  - DATA_CONFIDENTIALITY
  - PRIVACY
confirmationStatus: CONFIRMED
scopeConfidence: MEDIUM

scope:
  confirmed:
    tenantCount: 2
    description: "Evidence shows data from two tenants returned out of scope"
  potential:
    description: "Tenants served by the worker path under the faulty version"
  unknown:
    - "Total requests during the log gap"
    - "Whether recipients retained the data"

severity:
  initial: SEV-2
  current: SEV-1
  highest: SEV-1
  basis: "Faulty path still open at escalation and worker holds multi-tenant permissions"

responseState: CONTAINED
ownerRole: INCIDENT_COORDINATOR
playbookRef: "<approved and versioned playbook>"
evidenceRefs:
  - "<confirmed access evidence reference>"
  - "<worker permission configuration reference>"

timestamps:
  firstKnownOccurrence: "<timestamp or time range, if known>"
  receivedAt: "<intake channel receipt milestone>"
  acknowledgedAt: "<on-call acknowledgment milestone>"
  initiallyClassifiedAt: "<initial triage milestone>"
  lastMaterialEvidenceReceivedAt: "<milestone when assessment-changing info received>"
  lastReviewedAt: "<most recent review milestone>"
  nextReviewAt: "<next review milestone>"

openQuestions:
  - "Bound scope during the log gap"
  - "Confirm related download paths are verified"
```

Timestamps must have consistent timezones and semantics. If only a range is known, keep that range rather than fabricating a precise timestamp.

The record above notes the known path is blocked, yet is not closed. That state does not erase scope questions.

Evidence references need to point to appropriately permissioned stores. Do not embed tokens, private keys, or full user data into coordination records.

## 11. Testing triage and routing rules

### 11.1. Using synthetic scenarios with expected outcomes

Tests can include:

| Test | Input | Result to verify |
| --- | --- | --- |
| Event not yet incident | A normally blocked failed login | Not auto-assigned incident merely from event; outcome per agreed criteria |
| Unconfirmed high-impact signal | Test key with broad privileges found out of scope | Provisional response level assigned without waiting for full root cause; evidence status remains accurate |
| Scope grows | Initial single-tenant record receives multi-tenant evidence | Escalation/routing request within limit, history preserved |
| Unknown scope | Log gap for an interval | Unknown not turned into 0 or claimed unaffected |
| Responder does not acknowledge | Urgent signal unacknowledged | Backup route activates; delivery success not treated as human receipt |
| Unauthorized downgrade attempt | Identity lacking severity-change authority | Rejected, history not altered without authorization |
| Hypothesis refuted | Evidence points to log bug instead of unauthorized access | Conclusion updated with basis, history preserved, real impact distinguished |
| Secret marker in input | Test data contains forbidden value | Does not appear in titles or unauthorized display points |

Do not test only a SEV selection function. Verify the intake pipeline, clocks, ownership assignment, backup channels, permissions, and history.

### 11.2. Pseudocode for an escalation scenario

```text
fixture = createSyntheticIncident(
    severity = "SEV-2",
    confirmedScope = "One tenant"
)

assert fixture.hasAssignedOwner()
beforeHistory = readClassificationHistory(fixture.id)

newEvidence = publishSyntheticMaterialEvidence(
    incidentId = fixture.id,
    condition = "Faulty path holds multi-tenant permissions and is not yet restricted"
)

result = waitForEscalationDecisionPoint(fixture.id)

assert escalationRequestExistsFor(newEvidence.id)
assert routedToRequiredRoleOrFallback(fixture.id)
assert routingDelayWithinDefinedLimit(newEvidence.receivedAt)

assert currentClassificationMatchesApprovedRules(fixture.id)
assert historyPreservesPreviousValues(beforeHistory)
assert unknownScopeIsNotRecordedAsZero(fixture.id)
assert noSecretMarkerInBroadlyVisibleFields(fixture.id)
```

This is pseudocode, not a library API. Receiving channels in drills are simulated recipients or designated test environments, not sending real external incident notifications.

If routing or recipient cannot be observed, record a test harness error or insufficient basis for conclusion. Do not treat a non-failing send call as proof someone received it.

### 11.3. Tabletop and technical drills complement each other

Tabletop exercises are scenario-based discussions suitable for checking:

- Whether criteria are consistently understood across roles.
- How decisions and escalations are made.
- Whether conflicts exist between containment, preservation, and recovery goals.
- Whether info is missing to finalize triage.

Technical drills test real mechanisms: intake, permissions, notifications, timestamps, audits, and playbook execution conditions.

A successful tabletop does not by itself prove routing tools work. A passing alert-send test also does not prove everyone understands authorities and rules.

## 12. Measuring time and evaluating quality

### 12.1. Choosing the right measurement milestones

Example metrics:

- Time to acknowledge: on-call acknowledgment milestone minus channel receipt milestone.
- Time to initial triage: initial triage milestone minus channel receipt milestone.
- Escalation info handling time: corresponding decision or routing milestone minus new-info receipt milestone.
- Number of records overdue for re-evaluation.
- Count of missing owner, missing basis, or missing scope fields.

If the actual occurrence time is unknown, do not compute detection time as zero. State the limit or use a range if grounded.

When combining timestamps across sources, synchronize properly and know clock skew. Do not declare a borderline threshold met if measurement error could flip the outcome.

Reassigning owners, merging tickets, or reopening records must not silently reset clocks to hide elapsed time.

### 12.2. Do not optimize metrics by changing labels

Behaviors that distort measurement quality:

- Holding signals outside the incident channel until ready to handle.
- Downgrading SEV to avoid breaching targets.
- Recording no impact when data is merely insufficient.
- Creating multiple small incidents to hide combined impact.
- Merging independent incidents in ways that lose accountability or scope.
- Closing records once the service works before closure criteria are met.

A high number of severity changes does not by itself prove poor triage. New information can legitimately change an assessment. Judge decision quality against information available at that time.

Post-incident analysis results should feed back into requirements: adding log fields, escalation conditions, permission boundaries, recovery criteria, or missing tests.

## 13. Common mistakes and checklist

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating alerts as confirmed incidents | False conclusions and noisy responses | Separate confirmation status and basis |
| Waiting for root cause before triaging | Delays stopping impact | Use provisional severity with minimal info |
| Using one label for category, severity, and state | Hard to route and track progression | Separate dimensions and preserve history |
| Counting only accounts | Ignores privilege level, sensitivity, and impact | Assess multiple factors |
| Concluding no exposure from missing logs | Ignores observability gaps | Record unknowns and limits |
| Downgrading immediately when blocking faulty path | Hides past impact and remaining work | Separate severity from containment state |
| No one accepts ownership | Record has label but no action | Have owner, deadline, and fallback route |
| Deciding notification obligations solely by SEV | Misses or misapplies scope | Have responsible evaluation step |
| Copying secrets into tickets | Creates extra exposure points | Use references and minimal data |
| Closing incident without fixing requirements | Repeats control gaps | Link findings to new requirements and verification |

Before finalizing a triage pass:

- [ ] Distinguish events, alerts, incidents, and hypotheses.
- [ ] Primary category and related labels reflect what is known.
- [ ] Confirmed, potential, and unknown scope are clearly separated.
- [ ] Impact considers data, permissions, integrity, availability, and recovery.
- [ ] Current severity has policy basis, not mere intuition.
- [ ] Confirmation status and certainty are not confused with severity.
- [ ] Owner, next action, and re-evaluation milestone exist.
- [ ] Upgrade/downgrade authority and change history are controlled.
- [ ] Evidence and coordination channels do not leak additional data.
- [ ] Timestamps and observability limits are recorded honestly.
- [ ] Obligations or external coordination are evaluated via corresponding responsibilities.
- [ ] Lessons are converted into requirements and verification criteria when needed.
