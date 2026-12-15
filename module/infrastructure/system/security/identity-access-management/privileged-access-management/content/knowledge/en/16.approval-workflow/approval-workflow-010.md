# Auditing Approval Decisions in PAM

## Lesson Objectives

Auditing approval decisions in Privileged Access Management (PAM) is the systematic verification of whether special privileges were approved, activated, and used in compliance with policy, based on reconcilable evidence.

A single "APPROVED" line is insufficient to conclude a workflow operated properly. We must know who decided, whether they held authority at decision time, what exact content they approved, whether the decision remained valid at provisioning, and whether effective privileges stayed within that scope.

After this lesson, you can:

- Design an evidence chain for a privileged access approval decision.
- Reconcile requests, authority, decisions, grants, sessions, and revocations.
- Distinguish record completeness from actual workflow compliance.
- Test the full population using data and sample records to assess decision substance.
- Document findings, evidence limitations, and remediation without rewriting history.

Table names, data structures, request IDs, and scenarios in this lesson are illustrative only. No retention periods or sample sizes mentioned here apply universally to every organization.

## 1. What Must an Audit Answer?

Suppose an engineer received administrative privileges on a production server for one hour. The workflow reports the request as "approved", yet inspection might uncover:

- The approver held authority only for test environments.
- The user edited the request after approval from reading logs to admin rights.
- The grant was activated before all mandatory decisions existed.
- Privileges remained active after the approved window ended.
- No evidence shows who actually used the privileged account.

An audit must evaluate both **decisions** and **their linkage to execution**.

| Audit question | Evidence to reconcile |
|---|---|
| Was the need sufficiently described? | Request, purpose, ticket, and work scope |
| Who actually decided? | Approver identity, authentication event, or decision-session reference |
| Did they hold authority at decision time? | Role assignments, ownership, delegations, and historical validity periods |
| What exact content did the decision cover? | Request version, asset snapshot, privileges, times, and conditions |
| Were all control steps satisfied? | Applicable policy, decisions, and separation-of-duties rules |
| Were privileges provisioned accurately? | Grant, target account, actual roles, timestamps, and execution outcome |
| Were privileges used and terminated properly? | PAM sessions, target logs, expiration or revocation events |
| Can evidence be trusted and reconstructed? | Log sources, integrity protections, coverage, and extraction method |

Finding zero violations in a sample does not mean the entire population has zero violations. Likewise, a record with all fields populated does not prove the decision was substantively sound.

## 2. Define Criteria Before Inspecting

Audits require concrete criteria: which policy version applied to the privilege type, asset, timestamp, and subject under review.

An organization's criterion might state:

> Restarting production services requires manager confirmation of need and service owner approval of scope prior to activation. Beneficiaries must not self-approve. Approvals bind to a single request version and apply only within the specified window.

Tests are designed from those criteria. Never gather logs first and reverse-engineer a rule merely because it fits existing data.

### 2.1. Evaluation Dimensions

- **Design:** are rules sufficient to mitigate the targeted risk?
- **Execution:** did systems and users follow the rules in inspected cases?
- **Evidence:** is data sufficient, properly sourced, and trustworthy enough to support conclusions?

If policy demands an independent second person yet the system allows one individual to approve under two roles, that is an execution or configuration design flaw depending on context.

If approver identities are missing, evidence may be insufficient to confirm separation of duties. Never turn missing evidence into a definitive claim that the user self-approved; describe accurately what was observed.

### 2.2. Distinguishing Control Objects

| Object | What is evaluated |
|---|---|
| Request | Beneficiary, need, assets, roles, timeframe |
| Approval decision | Decision maker, authority, outcome, scope, and conditions |
| Grant | Actual provisioned privileges, target, start and end times |
| Usage session | Operator, executing account, actions, and relevant data |
| Revocation | Privilege removal results, session termination, and required credential handling |

Having a valid decision does not prove the grant was provisioned accurately. A time-bound grant likewise does not prove old sessions or related tokens were invalidated when access ended.

## 3. Evidence Chain and Correlation Keys

A reference chain:

```text
Applicable policy + time-bounded authority source
                         |
                         v
Request version N -> Decisions -> Activation
                                      |
                                      v
                              Target-side grant
                                      |
                                      v
                              Session / privilege use
                                      |
                                      v
                              Expiration / revocation
```

Each relationship requires reliable correlation. Matching solely by display name and nearby timestamps easily mis-correlates when concurrent requests exist.

Useful identifiers include:

- Request ID and version number.
- Stable IDs of creator, beneficiary, and approver.
- Decision ID and delegation ID if any.
- Applied policy ID or policy version.
- Activation ID, grant ID, PAM session ID, asset ID, and target account ID.
- Source event ID and emitting system.

One request may spawn multiple grants or sessions if permitted by policy. Conversely, one grant may require multiple decisions. Data designs must model these relationships rather than assuming one-to-one-to-one cardinality everywhere.

### 3.1. Human Identities and Technical Accounts

If multiple people share a target account, target logs recording only that account cannot identify the human operator. Correlation to individual PAM identities and session IDs is required.

If concurrent sessions cannot be distinguished in relevant log sources, audit reports must document this attribution limitation. Never make conclusions exceeding the resolution of available evidence.

### 3.2. Decision Data Example

```yaml
decision:
  decision_id: DEC-514
  request_id: REQ-208
  request_version: 2
  beneficiary_id: user-041
  approver_id: user-008
  approval_role: asset_owner
  authority_reference: AUTH-92
  outcome: APPROVED
  decided_at: "2026-12-04T18:00:00+07:00"
  activation_valid_until: "2026-12-04T20:15:00+07:00"
  approved_scope:
    assets:
      - app-prod-02
    privilege_profile: service-restart-limited
    purpose_ticket: CHG-622
    access_starts_at: "2026-12-04T20:00:00+07:00"
    access_ends_at: "2026-12-04T21:00:00+07:00"
  policy_version: PAM-PROD-EXAMPLE-v3
  authentication_event_reference: AUTHN-310
```

This example depicts a single decision, not confirmation that it satisfies the entire workflow. If policy also mandates direct manager confirmation, separate evidence for that step is needed.

Do not store authentication secrets, passwords, tokens, or private keys inside decision records. Linking to a properly protected authentication event is preferable to copying sensitive data.

## 4. Verifying Authority at the Exact Point in Time

A common mistake is using today's list of managers or owners to evaluate all historical decisions.

For example:

- Day 4: An is service owner with approval authority.
- Day 10: Binh takes over the role.
- Day 20: Audit inspects a decision An made on Day 4.

Today's list showing only Binh does not prove An's decision was invalid. Historical data or evidence showing when An held authority is required.

Conversely, An holding approval rights today does not prove An held them on Day 4.

### 4.1. Authority Questions

1. From which governed source was the approval role derived?
2. Was the assignment or role active at decision time?
3. Did authority cover the asset, unit, privilege type, and risk tier under review?
4. Did the decision maker remain eligible under policy at the relevant timestamp?
5. Was there self-approval, separation-of-duties conflict, or one person filling multiple roles?

If delegated, verify the delegator had delegation rights, delegated scope, validity period, and sub-delegation limits if any.

A generic `"delegate"` label in logs is insufficient. We must know who actually decided and what basis authorized them.

### 4.2. Authority at Decision vs. Conditions at Activation

Someone may validly approve today, yet by activation time the beneficiary may be locked or the request cancelled.

Audits must verify rules at both timestamps. A personnel change does not necessarily invalidate past decisions; however, new provisioning must meet current policy preconditions.

## 5. Checking Scope, Version, and Time Bounds

### 5.1. Comparing Approved Content to Provisioned Access

Reconcile at minimum beneficiary, assets, environment, privileges, purpose, and time. The expected relation is that actual rights do not exceed approved scope and mandatory conditions hold.

Do not compare role names alone. A role keeping its name while gaining backend permissions alters impact. When needed, role version or permission-mapping snapshots are required to interpret what a role meant at grant time.

For asset or action sets, verify effective privileges fall within permitted scope. Note that a smaller permission subset does not automatically pass all rules: it could still breach requirements to use a specific gateway, account, or purpose.

### 5.2. Requests Edited After Approval

Approvals must bind to the revision the reviewer saw. When beneficiary, assets, privileges, or times change, audits must check whether policy required re-approval and whether that mechanism ran.

Content snapshots and version numbers facilitate checks. Hashes can help detect mismatches if computed over canonicalized data and properly protected.

A hash alone does not prove who approved. If someone can modify both data and hash undetected, integrity controls are lacking.

### 5.3. Checking Chronological Ordering

Distinguish:

- Event occurrence time at source.
- Log ingestion time.
- Validity span of a decision or authority.

A decision ingested at 20:05 may have occurred at 19:55. Never use log ingestion time as decision time without assessing source and clock trustworthiness.

Typical checks include:

- Mandatory decisions existed before actual privileges took effect.
- Activation did not occur after decision execution expiry.
- Access did not start before or end after permitted bounds.
- Decisions were not cancelled or revoked when used.
- Single-use, usage-count, and concurrent-session rules held.

Do not conflate activation deadline with grant end time. For instance, a decision allowing start before 20:15 and ending by 21:00 can produce a valid grant from 20:10 to 20:50.

Also clarify inclusive vs. exclusive boundaries, timezones, and clock precision. If clock skew or low resolution obscures ordering, note the evidence limitation and seek additional sources; never state definitive conclusions from unreliable timestamps.

### 5.4. Post-Event Approvals

If a grant took effect before mandatory decisions existed, a later decision does not alter the sequence that happened.

It may be a valid emergency path if policy defined alternate rules and evidence shows compliance. Otherwise, record a deviation against applicable criteria.

Post-incident review supports assessment and remediation. It must never be presented as pre-event approval.

## 6. Ensuring Complete Audit Populations

Pulling only `APPROVED` requests from the workflow misses directly provisioned access or cancelled requests whose grants lingered.

Define populations according to audit goals. For example, to test all production privilege grants in a month, start from actual provisioning events on in-scope systems and trace backward to requests and decisions.

### 6.1. Multi-Directional Reconciliation

| Reconciliation direction | What it can uncover |
|---|---|
| Actual grants → requests and decisions | Undocumented rights, broken links, or missing approvals |
| Decisions → activations and grants | Unused approvals, duplicate uses, or mis-scoped grants |
| PAM sessions / target logs → grants | Usage unmatched to grants or bypass paths |
| Revocation events → target state | Recorded revocation while privileges or sessions persist |
| Cancelled/expired requests → subsequent grants | Async jobs provisioning from stale state |

An approval decision lacking a corresponding grant is not necessarily a violation. The user may not have activated it, or provisioning may have failed. Classify discrepancies rather than assuming every count mismatch is a fault.

### 6.2. Checking Data Sources

Before analyzing, verify:

- Which systems, account types, and privilege types are covered.
- Timeframes, filters, pagination, and timezones used in extraction.
- Any log gaps, delays, or integration changes.
- Whether records were merged, duplicated, or lost one-to-many links.
- Whether emergency paths, manual edits, and standing rights are in scope.
- Whether evidence shows log collection ran continuously.

Reconciling record counts across sources and time helps expose gaps. Matching totals, however, do not prove individual records are accurate; one missing record and one duplicate can cancel out in totals.

Similarly, inspecting current group memberships cannot reconstruct all past ephemeral access. Change logs, grant histories, or equivalent sources are needed.

### 6.3. Sampling After Knowing the Population

Full-population data checks can combine with deep-dive sampling:

- Automated checks on links, time bounds, duplicates, and state rules.
- High-risk sampling: broad rights, production, secret checkouts, delegations, emergencies, or post-approval edits.
- Structured sampling using defined methodology so review is not limited only to already-alerted cases.
- Reading justification content, decision basis, and execution evidence for each sampled item.

Document selection method, sample size, exclusions, and generalization limits. Never extrapolate an organization-wide violation rate from a judgmentally chosen sample without explaining methodology.

## 7. Example Queries for Screening

The queries below are illustrative SQL on authorized audit datasets. Table names do not represent real schemas and must be mapped before use. They generate investigation leads rather than certifying any grant as compliant.

Assume tables:

- `grant_event`: actual effective privilege instances.
- `approval_decision`: decisions, requests, and approved versions.
- `grant_decision_link`: mapping between grants and cited decisions.

### 7.1. Grants Lacking Linked Decisions

```sql
SELECT
    g.grant_id,
    g.request_id,
    g.beneficiary_id,
    g.asset_id,
    g.effective_at
FROM grant_event AS g
WHERE NOT EXISTS (
    SELECT 1
    FROM grant_decision_link AS l
    WHERE l.grant_id = g.grant_id
);
```

Results may indicate missing records, correlation bugs, or an exception path. Reconcile sources and policy before concluding.

Having one linked decision does not mean all mandatory approvals existed; this query only checks whether a link exists.

### 7.2. Version Mismatches or Decisions Recorded After Grant

```sql
SELECT
    g.grant_id,
    g.request_id,
    g.request_version,
    d.decision_id,
    d.request_id AS decision_request_id,
    d.request_version AS decision_request_version,
    d.outcome,
    d.decided_at,
    g.effective_at
FROM grant_event AS g
JOIN grant_decision_link AS l
    ON l.grant_id = g.grant_id
LEFT JOIN approval_decision AS d
    ON d.decision_id = l.decision_id
WHERE
    d.decision_id IS NULL
    OR d.request_id IS NULL
    OR d.request_version IS NULL
    OR g.request_id IS NULL
    OR g.request_version IS NULL
    OR d.request_id <> g.request_id
    OR d.request_version <> g.request_version
    OR d.outcome IS NULL
    OR d.outcome <> 'APPROVED'
    OR d.decided_at IS NULL
    OR g.effective_at IS NULL
    OR d.decided_at > g.effective_at;
```

Missing values are surfaced explicitly rather than silently dropped by SQL `NULL` logic. Further inspect clock trustworthiness, emergency policies, revocation state, and scope contents.

A grant absent from these results can still be non-compliant due to an unauthorized approver, a missing mandatory role, or overly broad target permissions.

### 7.3. Checking Mandatory Approval Logic

After screening, evaluate by request type:

```text
For each grant:
  1. Identify applicable policy and scope.
  2. Fetch all decisions matching the exact request version.
  3. Verify identity, authority, and conditions for each decision.
  4. Verify required roles and independence rules per policy.
  5. Compare deadlines, scope, and status at activation time.
  6. Reconcile effective privileges, usage sessions, and revocation outcomes.
  7. Record conclusion with evidence or unverified limitations.
```

Counting two `APPROVED` rows does not equal two independent humans. Two rows could be retried events, one person holding two roles, or decisions targeting different versions.

## 8. Protecting Evidence Integrity and Usability

### 8.1. Separate Operational Rights from History-Editing Rights

Beneficiaries, approvers, and workflow operators should not be able to arbitrarily edit or delete related evidence without leaving traces.

Depending on environment, controls may include:

- Append-only logs where modifications are recorded as new events.
- Independent storage with segregated administrative access and controlled retention.
- Integrity protection or signatures over evidence sets where appropriate.
- Logging reads, exports, retention-config changes, and deletion requests.
- Backups and tested evidence restoration.

Do not call a log "immutable" merely because the UI lacks an edit button. Inspect privileges of repository admins, service accounts, and underlying deletion mechanisms.

### 8.2. Understand Limits of Hash Chains and Signatures

Hash chains can detect certain modifications within an event sequence, especially when verification anchors are held independently. They do not stop an attacker who controls both data and anchors from deleting or rewriting the entire chain.

Digital signatures verify whether content was signed by the corresponding key and remained unaltered afterward. They do not prove the approver understood the request, held authority, or that source logs are complete.

Manage keys, permissions, and collection sources proportionately to goals. Never substitute cryptographic mechanisms for approval-logic checks.

### 8.3. Audit Evidence Package

An evidence package may include data extracts, source descriptions, time bounds, filters, export timestamp, exporter, file hashes, and an artifact inventory.

File hashes verify copies match. Completeness and provenance still depend on extraction procedures and source controls.

When transferring packages, record recipients and data protections. Include only necessary data; session recordings or justifications may hold sensitive information.

Retention, legal-hold handling, and post-retention deletion must follow organizational requirements. Never adopt a retention number merely because it is a tool default.

## 9. Practice Scenario: Three "Approved" Decisions

### 9.1. Scenario Criteria

For restarting production services, an illustrative policy requires:

- Manager confirms need and service owner approves scope.
- Two approvers independent of the beneficiary and each other.
- Decisions bind to the exact request version.
- Activate only after sufficient decisions, within permitted window.
- Remove privileges when work ends or on deadline per policy.

### 9.2. Selected Records

| Record | Observed data | Investigation direction |
|---|---|---|
| REQ-208 | Two authorized people, exact version 2; granted log-read instead of proposed restart after scope was re-approved; terminated on time | Verify version consistency and role mapping before concluding compliant |
| REQ-209 | Manager approved version 1 log-read; version 2 switched to admin; admin grant cited version 1 decision | Mismatch binding decision to granted scope |
| REQ-210 | Grant effective 20:00; owner decision occurred 20:07; no evidence of applicable emergency path | Privilege took effect before required approvals under scenario criteria |

The final workflow status of all three requests might say `APPROVED`. That status alone fails to distinguish these cases.

### 9.3. Investigating REQ-209

Reconciliation steps:

1. Retrieve snapshots of version 1 and version 2.
2. Confirm manager decided on version 1.
3. Confirm the privilege edit and who made it.
4. Reconcile owner decision, workflow outcome, and actual grant.
5. Verify whether admin rights were actually provisioned and used.
6. Determine when rights ended and whether residual access remains.

If the actual grant was admin while the decision covered only log-read, do not write a vague finding like "messy logs". Document which privileges exceeded scope, duration of exposure, violated criteria, and supporting evidence.

If target logs are missing to confirm actions, state explicitly that evidence is insufficient to confirm actions occurred. Out-of-scope privilege existence and actual usage are distinct findings that may need separate assessment.

### 9.4. Investigating REQ-210

Before concluding, check:

- Are 20:00 and 20:07 event timestamps or ingestion timestamps?
- Are clocks and timezones sufficiently reliable?
- Was another valid decision missing a link?
- Was an emergency path validly activated?
- Did the grant actually take effect at 20:00, or was only a pending job queued?

If confirmed the grant took effect prior to mandatory approval without a valid exception, log the deviation. Owner approval at 20:07 does not erase the prior exposure window.

## 10. Writing Findings and Tracking Remediation

A finding should give readers criteria, observation, evidence, impact, and required action.

Example:

```text
Finding ID: AUD-PAM-014

Criteria:
  Production privileges must be granted from valid decisions
  targeting the exact request version.

Observation:
  Grant G-209 provisioned an admin role for version 2 of REQ-209,
  whereas manager decision DEC-511 covered only version 1 log-read.

Evidence:
  Snapshots of both versions, DEC-511, grant link,
  target provisioning event, and revocation timestamp.

Verified scope:
  One grant in the investigation sample; population rate not yet extrapolated.

Impact:
  Effective privileges exceeded what the manager approved.

Remediation:
  Address residual privileges if any; bind decisions to versions;
  re-verify at activation time; reconcile grants affected by the same bug.

Owner and deadline:
  Assigned by the organization and tracked in the remediation register.
```

Root causes may lie in design, configuration, integration, or human process. Never assume an individual intentionally violated policy when data only shows a broken link.

### 10.1. Handling Active Risky Access

If an audit uncovers unapproved privileged access currently active, escalate immediately to authorized responders per procedure. Do not wait until the final summary report to raise the issue.

Evidence preservation must coordinate with appropriate revocation. Never keep uncontrolled access alive unnecessarily just to collect extra observations.

### 10.2. Remediating Without Rewriting History

Notes or evidence added later must record timestamp, author, and link to the original record. Never edit an approval timestamp to make it appear earlier than the grant.

After fixing the mechanism, test both success paths and blocked paths: version changes, self-approval, expirations, duplicate events, and cancelled requests.

Close findings only with evidence that remediation was deployed and verified in appropriate scope. Opening a bug ticket is insufficient to confirm the control works.

## 11. Common Mistakes

**Exporting only approved decision lists.** Misses out-of-band grants. Always also start from actual grants and usage records.

**Applying current manager lists to the past.** Authority must be verified for what was active at decision time.

**Counting approval clicks instead of distinct people.** Duplicate events or dual-role users create false compliance.

**Comparing role names without permission mappings.** Role contents change over time or differ across systems.

**Treating a hash as complete integrity proof.** Provenance, independent anchors, admin controls, and completeness are still needed.

**Labeling every log gap as confirmed misconduct.** Separate proven deviations from unverifiable conclusions due to missing evidence.

**Calling post-event approval pre-approval.** Preserve exact timelines and evaluate exception criteria if used.

**Closing findings after updating docs.** Verify real system behavior after fixes.

## 12. Self-Check

1. Why is a table of request IDs and `"APPROVED"` statuses insufficient for auditing?
2. When reviewing last month's decisions, should you use current owner lists or historical evidence?
3. Is a grant without a linked decision guaranteed to be unauthorized access?
4. Do two `"APPROVED"` rows suffice to prove two independent humans?
5. A grant was issued before the activation deadline yet ended after the access window. What must be evaluated?
6. What does a record hash prove, and what does it not prove?
7. Why reconcile from targets and grants instead of only from the workflow?
8. Is fixing a missing approval by altering the decision timestamp appropriate?

### Suggested Answers

1. Lacks identity, authority, scope, timestamps, and linkage to effective privileges.
2. Historical effective authority is needed; current state cannot reconstruct the past.
3. Not necessarily. Investigate broken links, missing data, or exceptions; then compare against criteria.
4. No. Must rule out duplicate events, same person, or decisions targeting different scopes/versions.
5. Activation deadline and access-end cap are distinct rules; grants must not exceed permitted duration.
6. Verifies content consistency across copies or against protected anchors; does not prove source completeness, authority, or sound judgment.
7. To detect direct provisioning, bypass paths, late async jobs, and execution states diverging from records.
8. No. Preserve history, append traced annotations, and fix the provisioning control.

## Conclusion

Auditing approval decisions in PAM must connect business need, authority, decision, and actual privileges chronologically. Credible conclusions rely on clear criteria, reconciled populations, protected evidence, and honest separation between proven facts and unverified gaps.

When the evidence chain extends through usage sessions and revocation, organizations can verify the full lifecycle of privileged access: why it was granted, who was accountable, whether it stayed in scope, and when it truly ended.
