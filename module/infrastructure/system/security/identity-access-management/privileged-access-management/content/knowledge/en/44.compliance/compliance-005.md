# Separation of Duties Evidence in PAM

## 1. From "Two People Participated" to Verifiable Evidence

Separation of Duties (**SoD**) is the practice of dividing conflicting tasks so that no single principal can independently control an entire sensitive action chain. In Privileged Access Management (PAM), that chain may encompass requesting administrative privileges, approving, granting, using privileges, and confirming outcomes.

Two different account names on a ticket are insufficient to prove two independent people. One person can own both a regular account and an administrative account; a service account may be controlled by multiple people; an approver could add themselves to the approver group right before clicking approve. SoD evidence must allow an inspector to reconstruct **who could do what, who actually did what, on which object, and at what time**.

For example, engineer An requests administrative privilege on the payment database for 30 minutes to fix a bug. Binh is the service owner and approves the request. PAM grants a scoped privilege, records the session, and revokes the privilege. Chi reviews the session and reconciles the changes. To prove SoD, the organization needs more than an "Approved" screenshot: it needs identity linkage, Binh's authority, approved scope, actual grant, An's activity, and Chi's review outcome.

The objective of this lesson is to build an evidence record for this process, recognize common over-conclusion traps, and handle exception cases. Control IDs, person names, timestamps, and durations in examples are all illustrative data; organizations must define specific requirements per their own scope and policies.

## 2. Defining Exactly What Needs Proof

### 2.1. Five Layers of Evidence

Five layers can be separated to avoid letting one document stand in for all others:

| Layer | Question to Answer | Evidence Examples | What Remains Unproven |
|---|---|---|---|
| Control design | Which duties must be separated, and in what scope? | Policy, conflict matrix, exception process | That the system actually implemented that design |
| Enforcement configuration | How does the system prevent or detect conflicts? | Policy export, workflow config, policy admin permissions | That current config existed throughout the review period |
| Authority and effective privileges | Who held which permissions at event time? | Membership history, delegation, role activation, identity mapping | That the authorized person actually executed the action |
| Operational activity | How did the process run in practice? | Logs of requests, decisions, grants, sessions, revocations | That logs are complete or cannot be altered by operators |
| Monitoring and evidence protection | Who checks, handles discrepancies, and protects records? | Review results, issues, log store permissions, retention change history | That all exceptions have zero residual risk or every action was detected |

A signed role matrix is evidence of design. A log blocking self-approval is evidence that the system blocked one specific case. A complete set of requests across the entire period, along with configuration history and exception handling, is required to evaluate effectiveness over time.

Do not jump from "this sample has sufficient evidence" to "the entire system is compliant" without defining the population, scope, and sampling method.

### 2.2. Assigned-Duty Separation vs. Per-Transaction Separation

**Static separation** restricts a single principal from concurrently holding conflicting privileges. For example, a server operator does not simultaneously hold permission to manage or delete the evidence repository for that exact server.

**Dynamic separation** evaluates conflicts within a specific transaction or session. A person may be eligible for two roles in different contexts, yet cannot approve their own request.

Evidence for the two differs:

- Static separation requires privilege history, group relationships, inherited rights, delegation rights, and self-escalation paths.
- Dynamic separation requires request ID, requester, beneficiary, decision-maker, effective role, and decision timestamp.
- When both are used, records must demonstrate both checks. Passing a dynamic check does not automatically eliminate a static conflict.

"Requesting" also needs explicit definition. If a team lead submits a request on behalf of an engineer, the system must store both the submitter and the recipient of privilege. Comparing only the submitter against the approver can miss the beneficiary approving their own request.

## 3. Translating Policy into Reconcilable Rules

Before collecting logs, express controls concretely enough for others to re-verify. "Sensitive privileges are independently approved" is too broad. Clarify objects, actions, conflicting relationships, enforcement mechanisms, and missing-data handling.

Example SoD matrix in a PAM environment:

| Illustrative ID | Conflicting Task Chain | Scoped Rule | Primary Evidence |
|---|---|---|---|
| SOD-PAM-01 | Receiving privilege and approving that exact request | Approver must differ from beneficiary after resolving to root identity | Request, identity mapping, decision event |
| SOD-PAM-02 | Managing approver group and using newly created authority | Approver group changes require independent approval and application history | Group history, change record, related decisions |
| SOD-PAM-03 | Operating target system and managing its activity evidence | Restrict operators from modifying, deleting, or altering evidence retention policy | PAM permissions, log store permissions, store admin logs |
| SOD-PAM-04 | Performing change and signing off independent review | Designated reviewer must be independent per control criteria | Session, change outcome, review record |
| SOD-PAM-05 | Creating deployment build and authorizing release of that build | Approval must bind to exact artifact and environment; content changes require re-evaluation | Artifact digest, approval, deployment event |
| SOD-PAM-06 | Using break-glass and closing post-event verification oneself | Exceptions must be reviewed by an independent authorized person within defined deadline | Emergency event, alert, review, revocation outcome |

This is an illustrative design, not a mandatory template to adopt verbatim. For example, one control may only require separating approver from beneficiary, while another also separates approver from executor. Records must cite the exact active requirement.

Each rule should carry a version, effective date, owner, exception criteria, and evaluation data sources. When policies change mid-period, events before and after the change milestone must be reconciled against the right version.

## 4. Independence Begins with Point-in-Time Identity and Authority

### 4.1. Reconcile Identities, Not Just Login Names

Within an organization, the same individual may appear under several forms:

- Everyday work account in the IdP.
- Dedicated administrative account in the directory.
- PAM-linked account.
- Cloud account or local administrative account.
- Contractor identifier managed by HR or a vendor system.

Mapping tables should contain a stable principal ID, per-source account IDs, validity windows, and confirmation source. Do not rely solely on email or display name: they can change, be reused, or collide across domains.

An example:

| Account | Source | Root Principal | Validity | Verification Meaning |
|---|---|---|---|---|
| an.work | Internal IdP | PERSON-104 | During review period | Account submitting request |
| an.admin | Admin directory | PERSON-104 | During review period | Account clicking approve |
| binh.owner | Internal IdP | PERSON-208 | During review period | Service owner |
| svc-pam-grant | Workload identity | WORKLOAD-17 | During review period | Automated granting component |

If `an.work` submits a request for `PERSON-104` and `an.admin` approves it, two distinct account IDs still resolve to the same human. Under a rule banning self-approval, this is a conflict.

Automated account `svc-pam-grant` does not automatically constitute an independent approver. Determine who approved the workflow, who can modify it, whether the automated account can bypass decisions, and which logs record config changes.

### 4.2. Proving Authority at Decision Time

Exporting an approver list today does not prove the approver held authority last month. Authority can arise via nested groups, temporary delegation, JIT roles, or direct admin permissions.

For a decision at time T, determine:

1. Which root principal the approver resolves to.
2. Whether that principal belonged to the set authorized to approve the target resource and action at T.
3. Whether delegation or role activation was active at T.
4. Whether that person had a path to unilaterally expand their own approval scope.
5. Whether data suffices to conclude or is merely a snapshot lacking history.

Use change history plus baseline snapshots to reconstruct state, or point-in-time snapshots accompanied by authoritative sources and versions. All history gaps must be logged. "No conflict record found" does not equal "independence proven".

If an account cannot be mapped, the proper status is **insufficient evidence**, not assuming two distinct individuals.

## 5. Building the Evidence Chain Across an Access Event

A privileged access event typically traverses multiple systems. Without a shared correlation ID, inspectors easily mismatch decisions or sessions sharing a name and close timestamps.

Illustrative chain:

```mermaid
flowchart LR
    R[Request and scope version] --> A[Authorized person decision]
    A --> G[Grant or credential lease]
    G --> S[Privileged session or task]
    S --> X[Expiry, revocation, and confirmation]
    X --> V[Review and discrepancy handling]
    I[Point-in-time identity and permissions] -. reconcile .-> A
    I -. reconcile .-> V
```

### 5.1. Request and Decision

Requests need submitter, beneficiary, justification, resource, environment, allowed actions, duration, and content version. Decisions need decision-maker, timestamp, outcome, authority basis, and policy version.

Approvals must bind to the **exact approved scope**. If after approval the submitter alters the resource from a test server to a production database, the old decision does not automatically cover the new content. Freeze request versions or store a fingerprint of meaningful fields and mandate re-evaluation upon changes.

Fingerprints help only if the system verifies them before granting privilege and defines hashed content consistently. A hash field appearing in a report without enforcement during execution is merely descriptive metadata.

### 5.2. Granting and Using Privilege

Grant events must link back to the authorizing decision, recording actual granted permissions and target resource. Actual permissions can exceed ticket labels; therefore, reconcile API calls or target system configs as well.

For JIT/JEA, evidence should capture both the time window and granted operation set. For vaults, clarify access type: user receives credential, PAM brokers the session on their behalf, or workload receives a lease. If a secret was disclosed, closing the PAM session is insufficient to prove the person cannot reuse the secret; provide rotation, invalidation, or other controls matching usage mechanics.

Usage evidence may include session metadata, command logs, target admin logs, or automated job events. Session recordings aid investigation but do not independently prove who can edit workflows or who approved privileges.

### 5.3. Access Termination and Review

Separate these events:

- Privilege scheduled to expire.
- Revocation command sent.
- Target system confirms privilege removed.
- Existing sessions or tokens terminated or handled per system mechanics.
- Reusable credentials rotated or invalidated if needed.

Not all systems terminate active sessions and tokens immediately upon membership removal. Records must reflect actual mechanics, including delays and known limitations.

Review records should contain reviewer identity, independent basis, inspected data scope, conclusion, discrepancies, and remediation links. A "Reviewed" checkbox missing actor or inspected content poorly supports an independent conclusion.

## 6. Modeling an Evidence Record

Below is an illustrative structure for an inspection record. This is not a PAM product schema or directly deployable configuration.

```yaml
evidenceCase:
  id: EVC-0421
  controlId: SOD-PAM-01
  controlVersion: "3"
  scope:
    environment: production
    resourceId: DB-PAY-01
    action: approved-maintenance
  request:
    id: REQ-0842
    version: 2
    submittedBySubject: PERSON-104
    beneficiarySubject: PERSON-104
    scopeFingerprintRef: artifact-request-v2
  approval:
    decisionId: DEC-0187
    approverSubject: PERSON-208
    decision: approved
    decidedAt: "2026-10-14T02:00:00Z"
    approvedRequestVersion: 2
    authorityEvidenceRef: membership-asof-0200
    policyEvidenceRef: policy-version-3
  execution:
    grantId: GRANT-0291
    sessionId: SESSION-0634
    grantedAt: "2026-10-14T02:03:00Z"
    effectiveAccessEndAt: "2026-10-14T02:28:00Z"
    revocationEvidenceRef: target-confirmation-0291
  review:
    reviewerSubject: PERSON-319
    reviewedAt: "2026-10-14T04:10:00Z"
    result: no-deviation-in-reviewed-scope
    reviewedArtifactRefs:
      - session-metadata-0634
      - target-audit-0634
      - target-confirmation-0291
  assessment:
    identityResolution: complete
    authorityAtDecision: confirmed
    requestApprovalBinding: confirmed
    evidenceCompleteness: complete-for-defined-scope
    conclusion: supported
```

Key choices in the model:

- Store IDs of resources and principals rather than display names alone.
- Store request version to verify approved scope matches granted scope.
- Record scoped conclusions, avoiding a blanket "compliant" label across all controls.
- Point to authority evidence at decision time.
- Keep execution outcomes separate from evidence assessment outcomes.
- Use stable reference IDs and controlled retrieval paths; exclude passwords, private keys, or secret values from records.

Detailed session data can reside in a more restricted evidence store. Summary reports only require references and fields needed for inspection. When redacted copies exist, clearly distinguish raw copies, derived copies, and redaction rules.

## 7. Periodic Collection and Evaluation Workflow

### 7.1. Lock Scope and Source Datasets

Before picking tickets to inspect, define the review period, in-scope systems, access types, active policies, and access paths to cover. Consider not just the PAM UI, but also APIs, CLIs, direct target accounts, automated tasks, and break-glass when in scope.

Pulling only successfully approved requests can omit blocked requests, unrequested grants, or sessions created outside PAM. Therefore, reconcile from multiple angles: request lists, PAM grants, and administrative activity on targets.

Document queries and filters. UTC versus local periods and inclusive versus exclusive end boundaries must be consistent. Store both event time and ingestion time when meaningful; late-arriving logs should not be misassigned to another period solely due to ingest time.

### 7.2. Preserve Exports and Provenance

For each export, store source, timestamp, exporting person or workload, query parameters, record counts, pagination method, and any errors or limits encountered. Record normalization logic versions if data is transformed.

Exports require a manifest so others can identify files, checksums, timestamps, and creation methods. Checksums detect post-export changes; they do not by themselves prove data was complete or accurate at source.

If two hours of logs were lost, log that gap in the record. Never insert speculative records to make a sequence look continuous. Independent sources may supplement, provided supplemental sources and their limits are explicit.

### 7.3. Normalize, Link, and Check

A processing flow can be expressed as:

```text
For each grant in scope:
    find request and exact request version
    find decision effective prior to grant
    resolve accounts to principals at corresponding timestamps
    check approver authority at decision time
    check conflicting pairs enforced by policy
    reconcile granted privilege against approved scope and duration
    link usage, revocation, and review activity if required by control
    classify result, preserving links to source records
```

This flow must not treat a missing link as "no violation". Maintain a dedicated state for missing or conflicting data.

Simultaneously check the reverse direction: whether administrative activity on targets lacks a corresponding grant or decision. Checking starting solely from PAM grants misses out-of-PAM access.

### 7.4. Conclusions and Findings Management

Four statuses can be used:

| Status | Illustrative Condition | Presentation |
|---|---|---|
| Supported by evidence | Complete chain, aligned with policy, no conflicts per defined checks | State exact subject, period, and limitations |
| Conflict present | Same principal received privilege and approved when banned by policy | Detail event, impact, and remediation |
| Approved exception | Exception decision with proper authority, scope, and expiration | Report separately alongside residual risk |
| Insufficient evidence | Missing mapping, privilege history, logs, or links | Open work item to supplement or address gap |

A **blocked** self-approval attempt differs from an **allowed** self-approval leading to a grant. Both should be logged, yet only the latter indicates preventive controls failed to block that transaction. A spike in blocked attempts may signal behavioral investigation or process improvement needs, not automatically a control failure.

## 8. Protecting Evidence Requires SoD Too

If an operator performing privileged actions can modify or delete all their own traces, the record's value is undermined. Thus, SoD checks extend to evidence infrastructure: collectors, storage repositories, SIEM, protection keys, retention config, report export accounts, and permissions to alter collection workflows.

Protective layers can include separated write and read rights, storage with suitable tamper-resistance, retention policy change management, admin action monitoring, and controlled emergency access. Do not inspect PAM permissions alone while ignoring top-level admin permissions on cloud infrastructure or log storage.

Ask specific questions:

- Can target system operators delete logs at source before collectors ingest them?
- Who holds permissions to stop collectors or alter filters to drop an event type?
- Who holds permissions to alter retention periods or purge the entire store, if storage permits?
- Can report export accounts edit source data or only read?
- Do key management permissions create the ability to render evidence undecryptable?
- Are permission changes on log stores logged to an appropriate independent source?

A store labeled "immutable" still needs evidence of its configuration, protection scope, and administrative permissions able to affect it. Do not infer tamper resistance solely from a commercial product name or a screenshot of an enabled toggle.

Evidence contains sensitive details too: account names, resources, commands, and session contents. Auditors should receive read access limited to necessary scope. Handoff workflows must log recipient, purpose, file set, timestamp, and version; avoid sharing an entire vault or recordings containing secrets just to prove an approval event.

## 9. Scenarios Prone to Producing Misleading Evidence

### 9.1. Approver Grants Self Authority

Someone might not directly approve their own request, yet hold permission to edit the approver group so another account they control can approve. Checks on the request screen may pass while the administrative permission chain contains a conflict.

Records must join group modification history, who approved that change, and decisions utilizing the new privilege. For nested groups, inspect effective permissions rather than direct memberships alone. If data is insufficient to determine who controls an account, document what remains undetermined.

### 9.2. Proxy Requests and Hidden Beneficiaries

A team lead submits a request on behalf of An, and then An approves it. If policy forbids beneficiaries from self-approving, this remains a conflict despite submitter and approver differing.

Therefore, store `submittedBy`, `beneficiary`, and `approver` as three separate attributes. For group requests or beneficiary lists, checks must inspect every beneficiary, not only the first person.

### 9.3. Service Accounts and Pipelines

Workloads do not possess "independence" in the same sense as two humans. Inspect who can alter code, approval configs, runners, secret retrieval rights, and release conditions.

For example, a pipeline deploying only digest-approved artifacts can support controls. Yet if the same code author can swap the digest post-approval, or edit the workflow to skip approval, a "pipeline succeeded" record does not resolve that conflict.

Appropriate evidence includes workflow versions, artifact digests, release decisions, editor history, and runner permissions at deployment time. An owner tagged on a service account is an accountability contact, not independent proof of who triggered a specific run.

### 9.4. Post-Hoc Review Presented as Prior Approval

A ticket signed after a privileged session began can prove post-event review, not prior approval. Compare decision timestamps against grant or usage timestamps per the exact control definition.

Account for clock skew and event processing order too. If two sources have skewed clocks or low precision, record the limitation and use reliable ordering info when available. Do not alter timestamps to fabricate desired ordering.

### 9.5. Circular Reviews and Collusion

Two people alternating approvals for each other does not automatically violate every SoD policy. Cross-check authority, conflicting relationships, and organizational rules. However, concentrated reciprocal approval patterns or one pair approving all sensitive activity can be a signal warranting review.

SoD reduces the risk of a single actor acting alone; it does not eliminate collusion. Evidence should reflect monitoring mechanisms and review by appropriate levels or functions when risk demands, rather than claiming "two people is secure enough".

## 10. Exceptions, Break-Glass, and Small Operations Teams

During severe incidents, workflows may permit emergency access without waiting for standard approval. This must be a clearly recognized flow with dedicated activation conditions, authority, and evidence.

An exception record may include:

1. Exception ID, related incident or change.
2. Affected SoD rule, resources, and principals.
3. Justification, timeframe, approver, and authority basis.
4. Compensating controls: privilege restriction, session recording, independent alerts, or suitable monitoring.
5. Duration and accountable post-event reviewer.
6. Evidence of privilege closure, credential handling, and remediation closure.

If policy permits using break-glass first with review afterward, the conclusion must be **emergency-flow exception**, not "independent prior approval present". An expired exception still in use must be handled factually, not retroactively extended to make records pass.

For small teams lacking headcount to separate every role, compensating controls can be designed based on organizational risk and authority: independent reviewer outside the team, short privilege windows, action restrictions, heightened monitoring, and periodic exception reviews. These measures do not automatically turn one person into two independent people. Records must still explicitly state the remaining conflict, risk acceptor, and exception closure conditions.

## 11. End-to-End Example: Proving a Maintenance Session

Suppose a control requires beneficiaries not to self-approve production maintenance requests. A separate control requires the performer not to sign off their own session review. Request `REQ-0842` v2 grants maintenance privilege on `DB-PAY-01` to `PERSON-104` for up to 30 minutes.

| UTC Milestone | Event | Points to Verify |
|---|---|---|
| 01:55 | PERSON-104 submits request v2 | Scope, beneficiary, and version frozen |
| 02:00 | PERSON-208 approves v2 | Authority at 02:00; identity distinct from PERSON-104 |
| 02:03 | PAM creates GRANT-0291 | Actual privileges do not exceed v2 scope; decision link accurate |
| 02:05 | PERSON-104 opens SESSION-0634 | Used account resolves to the right beneficiary |
| 02:25 | Session ends | Target activities linked and no out-of-scope operations appear |
| 02:28 | Target confirms privilege end | Distinguish sending revoke command from confirmation; handle related sessions/tokens |
| 04:10 | PERSON-319 completes review | Sufficient authority and independent from performer per policy |

Evaluators follow the chain rather than viewing isolated snapshots. First, they confirm identity histories of `PERSON-104` and `PERSON-208` during the period. Next, they reconcile that `PERSON-208` was authorized to approve `DB-PAY-01` at 02:00, including inherited or delegated authority.

They verify the decision points to v2 and the grant also relies on v2. If a v3 expanding privileges appeared after the decision, verify whether the grant used v3. A decision for v2 is insufficient evidence for added privileges in v3.

Then, they link the session to target activity and check privilege termination. Finally, they verify which evidence `PERSON-319` inspected and whether independence criteria for the review control were met.

Three outcome variants for the same example:

- If `PERSON-208` and `PERSON-104` are actually one person under two account IDs, the no-self-approval control was violated if the decision led to a grant.
- If two distinct people exist yet `PERSON-208`'s authority history at 02:00 is missing, evidence is insufficient to conclude an authorized decision.
- If sufficient independent evidence, scoped grant, and compliant review exist, the record supports the conclusion for this transaction. It does not independently prove every transaction in the period passed.

## 12. Building a Reproducible Audit Handoff Package

A useful evidence package enables authorized personnel to re-verify conclusions without asking the report author to explain every line.

Components can be organized into these groups:

| Component | Contents |
|---|---|
| Scope | Period, systems, transaction types, exclusion criteria, and applicable policies |
| Design | Conflict matrix, control owners, workflows, and exceptions |
| Raw data | Exports from PAM, IdP, target systems, and relevant sources |
| Time-series data | Identity history, memberships, delegations, policies, and admin permissions |
| Reconciliation results | Request–decision–grant–activity–review links and per-transaction classification |
| Manifest | File list, checksums, sources, queries, timestamps, and collection methods |
| Findings | Conflicts, missing data, exceptions, remediation owners, deadlines, and closure evidence |
| Conclusions | Results within defined scope, sampling method, and limitations |

Package links should be stable, avoiding personal links that expire in a few days. If records have long retention terms, ensure authorized individuals can still read formats, decrypt, and retrieve relevant records throughout that term.

Reports may aggregate percentages, provided denominators are explicit. For example:

```text
Complete evidence chain rate =
    grants with all policy-required evidence
    / total in-scope grants requiring evaluation

Independently verified rate =
    decisions confirmed independent and properly authorized
    / total in-scope decisions requiring evaluation
```

If identity mapping is missing, that transaction remains in the initial scope denominator and is reported as insufficient evidence; do not silently exclude it to boost ratios. You may publish an additional rate over resolved data, provided labels and denominators are separate.

Counts should be reported separately: grants without requests, decisions lacking authority history, blocked self-approvals, executed self-approvals, active exceptions, overdue exceptions, and unreviewed records. One high aggregate percentage can conceal a severe conflict on the most sensitive asset.

## 13. Self-Practice: Drawing Conclusions from Incomplete Data

Consider a scenario: a ticket shows An submitted a request and Binh approved. A grant was created, session recording exists, and a revocation notice exists. The report also includes an approver snapshot exported at month-end and a "reviewed" sign-off by An.

Full SoD compliance cannot yet be concluded because the following points remain unresolved:

- No mapping confirms An and Binh are two distinct principals.
- The month-end snapshot does not confirm Binh's authority at approval time.
- It is unknown whether decision and grant shared the same scope version.
- The revocation notice does not show target privileges and related sessions or tokens ceased.
- If policy requires the reviewer to be independent of the performer, An's sign-off fails that condition.
- No data exists to evaluate whether the performer could edit their own evidence.

The approach is to identify affected controls, add the right sources, and record partial statuses. Supported parts, violations, and insufficient-data parts can coexist in one record; do not force everything into an unexplained pass or fail label.

After obtaining identity history, authority history, version linkage, revocation confirmation, and supplemental independent review, the evaluator updates the conclusion with the timestamp of supplemental work. Supplemental reviews must not be backdated to pose as evidence that existed initially.

## 14. Principles to Uphold When Working with SoD Evidence

Good evidence begins with clear conflict rules and reconcilable identities. It must reflect point-in-time state at event occurrence, bind decisions to exact grant scope, and allow tracing from reports back to source records.

Approval, privilege usage, revocation, and review are distinct events. Proving one does not substitute for another. For workloads or break-glass, express accurately how the control operates rather than slapping an "independent" label merely because another account exists.

Evidence completeness and protection are part of the conclusion. Missing records must be identified; hashed exports still need provenance; a passing sample still carries scope limits. Exceptions must be governed and presented separately, alongside residual risk and remaining actions.

### Reference Material

[NIST SP 800-53 Revision 5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf) presents AC-5 on identifying duties to separate and assigning privileges supporting separation; AU-9 addresses protecting audit information from unauthorized access, modification, or deletion. This lesson applies those ideas to illustrative PAM scenarios. Matrices, record models, and classifications here are practical study proposals, not mandatory forms prescribed by NIST.
