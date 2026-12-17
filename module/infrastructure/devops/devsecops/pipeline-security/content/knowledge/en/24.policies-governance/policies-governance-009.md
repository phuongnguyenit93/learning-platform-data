# Investigation, Recovery, and On-Call Handoff Documentation

In the `DEVSECOPS_PIPELINE_SECURITY` module, a pipeline incident can span multiple teams and multiple shifts. The first on-call responder may spot an anomalous workflow, while runner verification, credential revocation, artifact quarantine, and deployment recovery fall to different owners. If details live solely in chat threads or one responder's memory, the next shift risks repeating steps, overlooking decisions, or reopening releases before safety criteria are met.

Investigation, recovery, and handoff documentation must produce a unified record of what happened, what evidence supports conclusions, what actions ran, current status, and next steps. Documents must carry enough detail for an authorized incoming responder to resume work without guessing, while excluding unnecessary secrets or sensitive data. Every change to scope, decisions, access rights, and recovery states must record an accountable owner and timestamp.

## 1. Objectives of the Incident Documentation Suite

Incident documentation is a controlled source of truth supporting investigation, containment, recovery, auditing, and handoffs. It never replaces raw logs or technical evidence; rather, it links those sources to team decisions and tasks.

Primary objectives:

- Maintain a unified timeline from detection through containment, eradication, and restoration.
- Record involved repositories, commits, workflow runs, runners, identities, artifact digests, and deployments.
- Distinguish confirmed facts, hypotheses, unknowns, and ruled-out conclusions.
- Preserve pointers to original evidence alongside collection metadata.
- Record decisions, rationales, approvers, and expected impacts.
- Track actions, owners, deadlines, blockers, and verification results.
- Record recovery criteria and proof that controls are operational.
- Enable smooth shift handoffs preserving exact state, privileges, and priorities.
- Retain sufficient history for post-incident review without storing secrets or redundant sensitive copies.

Strong documentation quickly answers: what state is the incident in, what is currently blocked, which artifacts/digests are safe to use, which credentials were revoked, who holds authority to lift freezes, and who owns the next step.

## 2. Separating Document Types and Sources of Truth

Avoid dumping everything into one massive file. Each record type serves a distinct purpose and access level while linking via incident ID and object IDs.

| Document | Primary Content | Authoritative Source |
|---|---|---|
| Incident summary | Situation overview, severity, scope, and current status | Incident commander (IC) |
| Timeline | Chronological events, sources, and confidence | Scribe coordinating with system owners |
| Evidence register | Evidence catalog, origins, checksums, locations, and custody | Evidence custodian |
| Investigation notes | Hypotheses, checks, outcomes, and conclusions | Technical lead/workstream owners |
| Decision log | Decisions, rationales, approvers, and impact | IC/decision owners |
| Action tracker | Tasks, owners, deadlines, and statuses | IC or coordinator |
| Recovery record | Recovery criteria, tests, approvals, and outcomes | Recovery lead/service owner |
| Handoff note | Current state and next steps for incoming shift | Outgoing and incoming responders |
| Post-incident review | Root causes, impacts, remediation, and lessons | Incident review owner |

Chat, email, and calls support real-time coordination, not authoritative decision records. When decisions occur on emergency calls, the scribe must log a decision record immediately afterward and confirm it with the decision owner.

CI logs, cloud audits, registry events, signature bundles, and deployment records remain primary evidence. Incident documents reference them rather than altering or paraphrasing originals without attribution.

## 3. Writing an Actionable Incident Summary

The incident summary must remain concise, current, and explicit about knowns versus unknowns. Incoming responders should grasp the situation immediately without reading the entire timeline first.

Minimum contents:

- Incident ID, title, severity, and current status.
- Detection timestamp, last-updated timestamp, and timezone.
- Incident commander, deputy, technical lead, and key owners.
- Summary of detection signals and confirmed impacts.
- Current scope: repositories, workflows, runners, identities, artifacts, services, and environments.
- Confirmed facts, suspected items, and critical unknowns.
- Active containment: freezes, revocations, quarantines, runner isolations, or deployment pauses.
- Blocked releases/deployments and criteria to reopen.
- Pending decisions and authorized approvers.
- Next actions with owners and deadlines.
- Links to timeline, evidence register, decision log, and recovery record.

Do not paste raw log dumps or sprawling technical hypotheses into the summary. Place details in investigation notes and link to evidence references. Record `last_updated_at` and editor on every summary update.

## 4. Recording a Verifiable Timeline

A timeline tracks observed or confirmed events chronologically. Distinguish event occurrence time at the source from log ingestion/collection time.

Each timeline entry should capture:

- Event ID or stable sequence number.
- Event timestamp and timezone/offset.
- Ingestion/collection timestamp if different from event time.
- Source system and reference to raw logs/audits.
- Related objects: repository, commit SHA, run/job ID, runner ID, principal/session, digest, or deployment ID.
- Neutral factual description without speculating on intent.
- Confidence: confirmed, corroborated, suspected, or unknown.
- Verifier and notes on known clock skew.

Example timeline:

| UTC Time | Event | Source | Confidence |
|---|---|---|---|
| 09:12 | Release workflow triggered from recorded tag | CI run event `RUN-...` | Confirmed |
| 09:14 | Publish job assumed designated principal | IAM audit/session record | Confirmed |
| 09:16 | Registry recorded new digest push | Registry audit | Confirmed |
| 09:20 | Alert flagged signer identity outside normal pattern | Security alert | Suspected |
| 09:25 | Repository release queue frozen | CI admin audit | Confirmed |

Timestamps and IDs above illustrate formatting only. Production timelines must derive from system sources. Never replace source timestamps with the scribe's local clock; if clocks diverge, record both raw timestamps and measured skew.

## 5. Managing Investigation Hypotheses and Conclusions

Investigation notes must document which hypotheses the team is testing, supporting or refuting evidence, and next steps. Never state firm conclusions from a single heuristic alert.

Each hypothesis should capture:

- Hypothesis ID and concrete question.
- Target scope: workflow, runner, identity, artifact, or service.
- Supporting evidence and references.
- Contradicting evidence or data blind spots.
- Checks executed, by whom, and when.
- Result: supported, rejected, inconclusive, or pending.
- Confidence level and rationale.
- Next action, owner, and deadline.

For example, "PR workflow assumed a production role" must be tested against event/ref metadata, OIDC claims, STS/session audits, and active trust policies. Seeing `id-token: write` in a workflow proves only that the job could request a token—not that it exchanged one for a production role.

When ruling out a hypothesis, record the verification method and inspected sources. "No logs found" cannot prove non-occurrence if retention or audit coverage has gaps.

## 6. Evidence Register and Original Source Linking

The evidence register catalogs proof supporting investigations and decisions. It tells responders where evidence resides, who collected it, whether integrity is intact, and what permissions retrieve it.

Recommended fields:

- Evidence ID, data type, and description.
- Incident ID and related hypotheses/decisions.
- Source system, tenant/project/repository, and object ID.
- Event time, collection time, and timezone.
- Collector principal/service and export method.
- File/reference URI inside the evidence vault.
- Export checksum/hash and algorithm.
- Classification, access group, and retention/legal-hold status.
- Chain-of-custody events and any derived/redacted copies.
- Source and integrity verification status.

Never attach plaintext tokens, private keys, passwords, or secrets. If raw logs expose secrets, restrict access to originals per policy, produce separate redacted derivatives, and link back to originals. Export hashes detect post-collection tampering without proving log authenticity on their own; verify sources and collectors separately.

## 7. Decision Logging for Impactful Actions

Decision logs reconstruct why the team chose an action and who bears accountability. Key decisions include release freezes, identity revocations, artifact quarantines, runner isolations, deployment pauses, rollbacks, and lifting freezes.

Each decision record should capture:

- Decision ID and timestamp.
- Proposer, decision maker, and approver.
- Context, evidence references, and assumptions.
- Options considered and selection rationale.
- Impact scope and affected systems.
- Concrete actions, execution owners, and deadlines.
- Residual risks, compensating measures, and reversal criteria.
- Post-execution verification results.

Never overwrite prior decisions when strategy shifts. Add a new decision referencing the earlier one, noting what changed and who approved. When policy permits emergency pre-approval execution, record the emergency basis and post-review deadline.

## 8. Action Tracker with Clear Owners and Statuses

Action trackers convert decisions into trackable work. Every action requires one accountable owner; others may assist, yet ownership must never be diffused.

Required fields:

- Action ID, description, and incident ID.
- Priority/severity and scope.
- Primary owner, helpers, and approver if needed.
- Created time, due time, and next update time.
- Dependencies/blockers.
- Status: pending, in_progress, blocked, completed, or cancelled.
- Completion evidence and verifier.
- Closure criteria.

Example actions:

| Action | Owner | Status | Completion Criteria |
|---|---|---|---|
| Freeze affected release workflow | CI Platform Owner | Completed | Admin audit confirms queue/triggers blocked |
| Revoke risky deploy sessions | IAM Owner | In progress | Provider confirms revocation; audits show zero active sessions |
| Quarantine artifact digest | Registry Owner | Pending | Digest blocked from promotion and consumer inventory updated |
| Build clean runner image | Runner Owner | Blocked | Image digest reviewed and smoke tests passed |

Marking `completed` requires evidence, not merely chat confirmation. If an action becomes obsolete or superseded, mark `cancelled` with rationale rather than deleting history.

## 9. Documenting Pipeline Scope and Dependencies

Scope documentation must link layers from source to deploy. A compromised action can impact many repositories; a shared signer can affect multiple artifacts; a cache may feed multiple workflows.

Record identifiers:

- Repository ID, commit SHA, PR/ref, and workflow revision.
- Workflow run ID, attempt, job ID, and action/reusable workflow SHAs.
- Runner ID/group/image digest and job assignments.
- Principal, OIDC issuer/audience/subject, and role/session/key IDs.
- Cache keys, writer/reader runs, namespaces, and trust levels.
- Package coordinates, registry URIs, artifact IDs, and digests.
- SBOM/provenance/signature/test/scan evidence references.
- Services, environments, clusters/accounts, namespaces, and deployed digests.

Distinguish confirmed from suspected relationships. When artifacts are repackaged, preserve input-to-output digest links. When tags move, record publish-time digests and current digests as separate states.

## 10. Documenting Active Containment

Incoming shifts must know precisely where pipelines are blocked and which actions remain forbidden. Document exact live states rather than writing "frozen."

For each containment control, record:

- Control ID and type: release freeze, queue pause, identity revocation, runner isolation, artifact quarantine, or deployment pause.
- Scope: repositories, workflows, refs, runner pools, principals, digests, services, or environments.
- Requester, approver, and executor.
- Activation timestamp and confirming audit source.
- Expected impact and affected legitimate services/releases.
- How to verify the control remains active.
- Maintaining owner, review timestamp, and lift conditions.

Never mark a control `active` merely because a request was sent. Verify against live control planes. If unverified, mark `pending_verification` or `unknown` and escalate. Never let freezes auto-expire and reopen production releases without a formal recovery decision.

## 11. Recovery Records and Restoration Criteria

Recovery records document why a pipeline or environment subset is cleared to resume. They must reference agreed criteria, test outcomes, and approvers.

Sections to capture:

- Root causes and remediated scopes.
- Rebuilt or verified runners/workflows/toolchains.
- Revoked/rotated credentials/sessions/keys and updated trust policies.
- Approved source commits and workflow revisions.
- New artifact digests, SBOMs, provenance, and signature references.
- Test/scan/policy evidence bound to exact digests/source snapshots.
- Environment approvals, approvers, and release contexts.
- Deployment targets, revisions, runtime digests, and health checks.
- Which freezes were lifted, by whom, when, and across which scope.
- Heightened monitoring, owners, and review windows.

Never mark `recovered=true` based solely on one green workflow run. Verify identities, artifact integrity, security gates, deployment controls, and auditing. If any criterion remains unmet, explicitly document remaining blocked scopes and reasons.

## 12. Recovery Runbooks Require Entry and Exit Criteria

Runbooks provide repeatable operational steps. Every step specifies preconditions, executor, approved commands/actions, expected outcomes, verification queries, and failure rollbacks.

A solid runbook includes:

1. Purpose and applicability scope.
2. Triggering conditions and non-applicable scenarios.
3. Required roles, privileges, and approvals.
4. Pre-checks: incident state, freezes, backups/evidence, and target identities.
5. Ordered execution steps.
6. Expected outcomes and verification commands/queries.
7. Failure modes, stop conditions, and escalation paths.
8. Rollback/compensation steps for reversible actions.
9. Evidence captured after each step.
10. Exit criteria and confirming owner.

Never embed static secrets or credentials inside runbooks. Reference secret managers and JIT access workflows. Destructive commands require narrow scopes, pre-execution target checks, and appropriate approvals.

## 13. Shift-to-Shift Handoffs

Handoffs must immediately orient incoming responders to current state, top priorities, and prohibited actions—never just drop a ticket link.

Minimum handoff contents:

- Incident ID, severity, status, and update timestamp.
- Outgoing IC/technical lead and incoming counterparts.
- Situation overview and confirmed impact.
- Confirmed/suspected/unknown scopes.
- Active containment, control IDs, and verification methods.
- Revoked, pending, or watched credentials/sessions.
- Quarantined artifact digests versus approved digests.
- Isolated or frozen runners/workflows/repositories.
- Recent decisions and active approvals.
- In-progress/blocked actions, owners, and deadlines.
- Immediate watch items and alert risks.
- Next checkpoint, escalation contacts, and IC page triggers.
- Links to timeline, evidence register, decision log, and recovery record.

Outgoing responders must highlight explicit "do not" warnings during risky windows—such as not lifting freezes, not reusing caches, or not deploying unverified digests. Incoming responders acknowledge receipt of state and authority. If incoming responders are unreachable, record temporary backup owners per on-call policy.

## 14. Distinguishing Action, Incident, and Evidence States

Avoid collapsing distinct states under one label. An incident may be `contained` while an action remains `pending`; evidence may be `collected` yet not `verified`.

Example states:

| Object | State | Meaning |
|---|---|---|
| Incident | triage | Validating signals and scope |
| Incident | contained | Dangerous activity constrained |
| Incident | eradication | Removing root causes/persistence |
| Incident | recovery | Testing and controlled reopening |
| Incident | monitoring | Pipelines active under heightened watch |
| Action | blocked | Awaiting dependency or approval |
| Action | completed | Verified completion with evidence |
| Evidence | collected | Captured, not yet fully verified |
| Evidence | verified | Origin/integrity/context confirmed |
| Evidence | redacted | Derivative masking sensitive data |
| Evidence | held | Under preservation/legal hold |
| Evidence | superseded | Replaced operationally while original retained per policy |

Never mark evidence `verified` merely because a file opens. Validate origin, checksum, metadata, and link to claims. Never mark actions `completed` without independent verification where required by policy.

## 15. Protecting Documentation and Evidence from Tampering

Incident records expose vulnerabilities, credential metadata, internal topologies, and responder actions. Enforce access controls and integrity protection.

Safeguards:

- Store in governed systems with authentication, authorization, and auditing.
- Separate roles for IC, investigators, evidence custodians, approvers, and auditors.
- Keep originals read-only or versioned; edits generate new versions.
- Log actor, timestamp, and diff for edits to decisions/actions/scope.
- Restrict exports/downloads and external sharing beyond the incident team.
- Encrypt in transit and at rest per organizational baselines.
- Exclude secrets, private keys, and tokens from documents.
- Share redacted copies while preserving controlled links to originals.
- Apply retention and legal holds by incident/data class.
- Verify backups/restores and access lists during protracted incidents.

Never log decision entries using shared accounts. Bind every entry to an individual principal or accountable service identity. To fix documentation errors, append a correction entry while preserving prior versions per audit policy.

## 16. Managing Sensitive Data in Documentation

Investigation records can accidentally become secondary secret stores. Retain only metadata needed to trace events and reference evidence.

Never record plaintext:

- Access tokens, refresh tokens, PATs, passwords, or session cookies.
- Private keys, signing seeds, or secret values.
- Secret manager dumps or full environment variables.
- Unneeded personal/customer data.
- Proprietary source or sensitive artifacts when digests/references suffice.

Use principal IDs, token/key IDs, secret version IDs, session IDs, digests, evidence references, or vault URIs instead. When raw logs expose secrets, restrict original access, evaluate rotation/revocation, and share redacted derivatives with broader audiences. Never alter originals without preserving provenance for derivatives.

## 17. Incident Handoff Template

Use the template below for shift handoffs. Populate placeholders from incident records; never treat templates as authorization mechanisms.

```markdown
# On-call Handoff — INC-<ID>

- Updated at: <RFC3339_TIMESTAMP>
- Severity / Status: <SEVERITY> / <STATUS>
- Outgoing IC: <NAME_OR_ID>
- Incoming IC: <NAME_OR_ID>
- Technical lead: <NAME_OR_ID>

## Current situation
<FACTUAL_SUMMARY_AND_CONFIRMED_IMPACT>

## Scope
- Confirmed: <REPOSITORIES_RUNNERS_IDENTITIES_DIGESTS_ENVIRONMENTS>
- Suspected: <ITEMS_AND_EVIDENCE>
- Unknown: <GAPS_AND_ASSIGNED_OWNERS>

## Active containment
- <CONTROL_ID>: <SCOPE_AND_VERIFICATION_REFERENCE>
- Do not: <PROHIBITED_ACTIONS_WHILE_HOLD_IS_ACTIVE>

## Key evidence
- Timeline: <REFERENCE>
- Evidence register: <REFERENCE>
- Decision log: <REFERENCE>
- Recovery record: <REFERENCE>

## Open actions
| Action | Owner | Status | Due / Next update |
|---|---|---|---|
| <ACTION> | <OWNER> | <STATUS> | <TIME> |

## Immediate watch items
- <ALERT_OR_RISK>
- <ESCALATION_TRIGGER>

## Next checkpoint
<TIME_AND_EXPECTED_UPDATE>
```

Never place credentials in handoffs. When linking restricted evidence, provide vault references and role-based access instructions. Incoming responders confirm receipt and identify who holds authority to lift freezes or approve next steps.

## 18. Evidence Register Template

The YAML example below illustrates linking evidence to origins and chain of custody.

```yaml
incident_id: INC-<ID>
evidence:
  - evidence_id: EVD-001
    type: ci_workflow_log
    source_system: ci-platform
    object_ref:
      repository_id: <REPOSITORY_ID>
      run_id: <RUN_ID>
      job_id: <JOB_ID>
    event_time: <RFC3339_TIMESTAMP>
    collected_at: <RFC3339_TIMESTAMP>
    collected_by: <PRINCIPAL_ID>
    storage_ref: <CONTROLLED_EVIDENCE_URI>
    sha256: <EXPORT_CHECKSUM>
    classification: restricted
    state: verified
    related_claims:
      - <HYPOTHESIS_OR_DECISION_ID>
```

Angle-bracketed entries are placeholders. `storage_ref` must point to controlled storage; compute checksums over actual exported files. Never record tokens or secret values. For unverified items, use states like `collected` or `pending_verification`.

## 19. Recovery Approval Template

Recovery decisions must state exact scope and evidence. Example:

```yaml
incident_id: INC-<ID>
recovery_request_id: REC-<ID>
scope:
  repository: <REPOSITORY_ID>
  service: <SERVICE_NAME>
  environment: staging
  artifact_digest: sha256:<APPROVED_DIGEST>
validation:
  source_commit: <REVIEWED_COMMIT_SHA>
  workflow_revision: <REVIEWED_WORKFLOW_SHA>
  runner_image_digest: sha256:<RUNNER_IMAGE_DIGEST>
  provenance_ref: <VERIFIED_ATTESTATION>
  sbom_ref: <SBOM_REFERENCE>
  required_gates: passed
  identity_policy: verified
approval:
  requested_by: <RECOVERY_OWNER>
  approved_by: <AUTHORIZED_APPROVER>
  approved_at: <RFC3339_TIMESTAMP>
decision:
  state: staged_restore_allowed
  freeze_scope_to_remove: <EXACT_SCOPE>
  monitoring_owner: <ON_CALL_OWNER>
```

This structure is illustrative. Real approvals must reside in authenticated authority systems rather than job-generated YAML. `required_gates: passed` is merely a summary; reference individual reports carrying subject digests and policy contexts. Never lift freezes wider than the approved scope.

## 20. Common Documentation and Handoff Pitfalls

| Pitfall | Consequence | Remediation |
|---|---|---|
| Keeping details solely in chat | Decisions, timelines, and owners lost across shifts | Sync into incident records and decision logs |
| Blurring facts and hypotheses | Next shift acts on unverified assumptions | Tag confidence levels and evidence links |
| Bloated or overly technical summary | Incoming shift misses state and priorities | Summarize scope, containment, risks, and next actions |
| Lacking an evidence register | Hard to trace origin, integrity, and custody | Assign evidence IDs, sources, hashes, and vault refs |
| Omitting approvers from decision logs | Cannot prove authorization | Record actor, authority, time, and rationale |
| Actions lacking owners/deadlines | Work dropped or duplicated | Single primary owner, status, and closure criteria |
| Marking `freeze active` unverified | Releases may still run at control plane | Record audit references and verification checks |
| Handoffs consisting only of ticket links | Incoming shift hunts for critical context | Use handoff templates covering scope, holds, and checkpoints |
| Placing secrets in incident docs | Creates secondary leak vector | Use IDs/references, restrict access, and rotate as needed |
| Overwriting history | Destroys decision reconstruction | Versioned records/corrections with audits |
| Approving recovery solely on green pipeline | Misses identity, provenance, and deploy checks | Use recovery records with full criteria and evidence |
| Failing to update after scope shifts | Next shift acts on stale scope | Record update timestamp, owner, and change summary |

## 21. Documentation and Handoff Completion Checklist

- [ ] Incident summary includes ID, severity, status, IC, scope, and last-updated timestamp.
- [ ] Timeline captures event times, sources, object IDs, timezones, and confidence.
- [ ] Investigation notes separate confirmed, suspected, unknown, and ruled-out items.
- [ ] Evidence register includes source, collector, timestamp, checksum, storage ref, and custody.
- [ ] Decision log captures rationale, approver, scope, impact, and verification.
- [ ] Action tracker records owners, deadlines, blockers, statuses, and completion evidence.
- [ ] Scope links source commits, workflows/runs/jobs, runners, principals, caches, artifact digests, and deployments.
- [ ] Containment records verify freezes/revocations/quarantines/pauses at live control planes.
- [ ] Recovery records reference clean runners/workflows, credentials, provenance, SBOMs, gates, and approvals.
- [ ] Handoff notes list outgoing/incoming leads, prohibited actions, watch items, and next checkpoints.
- [ ] No plaintext secrets/tokens/private keys appear in docs or shared copies.
- [ ] Access to docs and evidence follows incident roles with audited changes.
- [ ] Retention/legal holds applied to relevant evidence.
- [ ] Corrections or scope changes preserve prior history and actors.
- [ ] Incoming responders acknowledge understanding of state, privileges, and next actions.

## 22. Closing Incidents and Driving Continuous Improvement

Once pipelines recover, records must document final state and remaining open items. Never close an incident simply because a release queue resumed.

Prior to closure:

- Confirm containment was lifted strictly within approved scope.
- Confirm cleared artifacts/digests versus any quarantined artifacts remaining blocked.
- Confirm runners, workflows, identities, registries, and deployment controls meet criteria.
- Record restored services/environments, active digests/revisions, and health-check outcomes.
- Record heightened monitoring windows, open alerts, and accountable owners.
- Move long-term remediation actions into tracked backlogs with owners/deadlines.
- Preserve evidence under retention/legal-hold policies.
- Conduct post-incident reviews capturing root causes, impacts, and contributing factors.
- Update runbooks, policy-as-code, alerting, permissions, and training from lessons learned.
- Record closure approver and timestamp.

If unknowns persist or remediation remains ongoing, name a risk owner and review date. You may close the emergency-response phase while keeping follow-up actions open—never declare an incident fully remediated if critical controls remain unverified.

Investigation, recovery, and handoff documentation is an integral pipeline security control. Incident summaries convey current state, timelines and evidence registers substantiate events, decision/action logs preserve accountability, recovery records prove reopening criteria, and handoffs keep incoming shifts aligned without losing context. When every record links to IDs, owners, timestamps, sources, and verification states, organizations investigate consistently, recover safely, and prove why pipelines were cleared to resume.
