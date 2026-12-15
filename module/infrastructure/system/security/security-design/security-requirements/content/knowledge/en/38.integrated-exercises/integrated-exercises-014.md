# Production Security Readiness Checklist

## 1. Objectives of the Practice Exercise

Production security readiness evaluates whether a specific version, configuration, and environment meet security conditions for operating in production.

A checklist is a tool supporting that decision. It must link to requirements, risks, architecture, and evidence. A checkmark saying "authentication enabled" does not show whether every API checks sessions. A "backup succeeded" report does not prove data can be restored and business resumed safely.

The exercise requires producing a dossier enabling authorized decision-makers to evaluate:

- Release scope and actual processing paths.
- Mandatory security requirements and release-blocking conditions.
- Evidence, versions, environments, and verification limits.
- Gaps, exceptions, accountability, and due dates.
- Post-deployment observability, blast-radius containment, and recovery.

The outcome is not a claim that the system is "100% secure". It is a scoped decision grounded in verified facts alongside residual risks handled under proper authority.

Time milestones, roles, and thresholds in this exercise are illustrative assumptions, not universal mandatory standards for every product.

## 2. Problem Statement: Releasing a Multi-Tenant Report Export Feature

### 2.1. Product Context

A platform serves multiple enterprises, each enterprise being a tenant:

1. Users log in via a centralized identity service.
2. The API checks permissions to create reports.
3. Valid requests enqueue jobs in a queue.
4. Workers query data, create, and store private files.
5. The download API checks permissions before serving content.
6. Administrators can revoke permissions and pause export functionality.
7. Audit records critical actions; backups support recovery.

Release RC-EXPORT-07 adds a download path and changes how the worker resolves tenant scope. This change directly impacts data boundaries.

### 2.2. Assessment Scope

The checklist must cover:

- Application artifacts, workers, and related configuration definitions.
- Identity integration, permission sources, and session lifecycles.
- All listed report creation, processing, and download points.
- Primary queues, retry handling, and dead-letter queues.
- File stores, caches, indices, and in-scope backups.
- Technical identities, secrets, and deployment permissions.
- Audit, alerting, impact-containment controls, and recovery.
- Post-deployment operational workflows.

A production-like staging environment does not prove production is configured accurately. Document what was verified pre-release and what must be checked in the target environment.

### 2.3. Architecture and Trust Boundaries

```mermaid
flowchart LR
    U["User"] --> API["API: auth and permissions"]
    ID["Identity service"] --> API
    API --> DB[("Business and permission data")]
    API --> Q["Job queue"]
    Q --> W["Export worker"]
    W --> DB
    W --> OBJ[("Private file store")]
    API --> OBJ
    API --> AUD["Audit emitter"]
    W --> AUD
    AUD --> STORE[("Audit and search store")]
    DB --> BAK[("Backups")]
    OBJ --> BAK
```

Beyond the browser–server boundary, examine:

- Boundary between tenant A and tenant B.
- Boundary between initiator and worker permissions.
- Boundary between received messages and verified data.
- Boundary between allow decisions and serving content.
- Boundary between old recovered data and current permission state.
- Boundary between application and deployment management systems.

Diagrams are inputs for questioning and verification, not proof that boundaries are protected.

## 3. Source Requirements of the Exercise

| ID | Commitment to verify |
| --- | --- |
| SEC-ID-01 | Only valid app sessions from verified identity integration enter protected APIs |
| SEC-AZ-01 | All create and download paths check identity, tenant, object, and action permissions server-side |
| SEC-JOB-01 | Worker processes the exact authorized job's tenant and re-checks current permissions before generating content |
| SEC-VAL-01 | Inputs have clear schemas, types, value domains, resource limits, and rejection behavior |
| SEC-DATA-01 | Files are non-public; responses, logs, and exports contain allowed data only |
| SEC-KEY-01 | Technical identities and secrets follow least scope, are managed, and have verified revocation/rotation paths |
| SEC-AUD-01 | Content-delivery decisions and permission changes have durable trails per finalized policy |
| SEC-OPS-01 | On-call staff, alert recipients, and impact-containment controls exist for in-scope paths |
| SEC-REC-01 | Recovery meets time/data targets, re-applies permissions, and reconciles stale jobs before reopening |
| SEC-REL-01 | Deployed artifact matches the exact verified artifact; config changes are traceable |

Each summary row must link to detailed versioned specs. Never use this summary table itself in place of behavioral criteria.

### 3.1. Finalized Assumed Decisions

- Sessions expire upon hitting 15-minute idle or 8-hour absolute age, per server clocks.
- Accounts disabled at the application source must lose session usability within at most 60 seconds from commit.
- Export requests cap at 10,000 records within permitted scope and a date range of at most 31 days, inclusive of both ends.
- Files download via permission-checked APIs; no public download paths or out-of-catalog capability links exist.
- Workers must re-check permissions before generating export content.
- Content-delivery allow decisions must be durably audited before the first protected content byte.
- In in-scope business-store-loss drills, service recovery target is 60 minutes and max business data loss is 15 minutes.
- Pausing exports must block new requests and jobs that have not begun serving content within at most 5 minutes from control-source confirmation.

Policies must separately specify operations past content-delivery start or active transfer streams. Never promise reclaiming data users already downloaded.

A 15-minute RPO does not allow arbitrarily restoring revoked permissions. Post-recovery, reconciliation sources and reopening conditions must obey SEC-REC-01.

## 4. A Checklist Usable for Decision-Making

### 4.1. Each Row Is an Evaluable Statement

Row template:

| Field | Required content |
| --- | --- |
| Check ID | Stable identifier |
| Requirement/Risk ID | Source requirement and risk |
| Scope | Artifact, configuration, environment, access paths |
| Passing criterion | Specific behavior and thresholds |
| Method | Test, review, config inspection, or drill |
| Evidence | Versioned reference and outcome |
| Accountable owner | Who provides and who reviews |
| Result | PASS, FAIL, INCONCLUSIVE, NOT_RUN, or NOT_APPLICABLE |
| Gap | Unmet items and impact |
| Related decision | Block, remediation action, or valid exception |

"Has authorization" is a topic. "Tenant B accounts cannot download tenant A reports across all listed paths, and receive no prohibited content or metadata" is a criterion.

Do not force every criterion into an arbitrary percentage. A clear binary condition can be sufficiently measurable.

### 4.2. Keep Verification Results Separate from Release Decisions

| Verification result | Meaning |
| --- | --- |
| PASS | Evidence supports the criterion within recorded scope |
| FAIL | Observation contradicts the criterion |
| INCONCLUSIVE | Activity occurred yet lacks reliable basis to conclude |
| NOT_RUN | Not yet executed |
| NOT_APPLICABLE | Does not apply with rationale confirmed by accountable roles |

A FAIL requirement remains FAIL even with a risk-acceptance decision. Exceptions explain authorized decisions within permitted scope; they do not rewrite verification outcomes.

Not applicable requires rationale. "Not done yet" or "out of time" is never NOT_APPLICABLE.

### 4.3. Exercise Blocking Conditions

The following conditions block release under exercise policy and cannot be bypassed via routine exceptions:

- A confirmed cross-tenant read or export path exists.
- An active secret is exposed and unhandled.
- Unable to prove the target artifact matches the verified artifact.
- Lacks basis satisfying mandatory pre-delivery audit conditions.
- Undrilled or unmet mandatory recovery conditions for the scope.
- Lacks alert recipients and verified impact-containment controls.

Changing policy or product scope requires an authorized change process and re-evaluation. Never attach an "accepted risk" label to a condition currently disallowed from waiver.

For external obligations or confirmed mandatory commitments, engineering teams lack authority to waive them via internal decisions alone.

## 5. Scope, Risk, and Artifact Checklist

| Check ID | Criterion | Required evidence |
| --- | --- | --- |
| RD-SCP-01 | Entry-point catalog covers create API, download API, worker, retries, and admin channels; no undecided paths remain | Versioned diagrams and catalogs reconciled against implementation |
| RD-SCP-02 | Changes in RC-EXPORT-07 assessed for impact on tenant boundaries and worker identity | Updated threat model, derived requirements, and decisions |
| RD-ART-01 | Candidate artifact has immutable ID linked to source, build config, and verification reports | Digest, build records, and release-repo protection evidence |
| RD-ART-02 | Deployment plan references exact verified artifact; never uses mutable tags as sole ID | Deployment manifest and digest comparison |
| RD-DEP-01 | In-scope direct/transitive dependencies reviewed; impactful findings handled per risk and policy | Dependency inventory, analysis results, finding decisions |
| RD-CFG-01 | Target config is versioned, change-controlled, and properly permissioned; debug or test accounts closed outside scope | Effective config review and deployment-permission checks |

A signature or digest supports source and content verification per chosen mechanisms. It does not prove the artifact is bug-free or its build pipeline was uncompromised.

A clean scan result does not substitute for business tests like tenant authorization or permission revocation.

If a dependency finding appears unreachable in actual config, the decision requires grounded rationale and scope limits. Never write "not affected" without analysis.

## 6. Authentication and Authorization Checklist

### 6.1. Authentication and Sessions

| Check ID | Criterion | Primary verification |
| --- | --- | --- |
| RD-ID-01 | Wrong identity source, wrong audience, expired, or wrong transaction binding creates no session | Integration tests with valid and invalid synthetic results |
| RD-ID-02 | Identity and auth level not taken from caller-asserted fields | Alter actor, tenant, MFA level fields and inspect server sources |
| RD-SES-01 | Idle, absolute age, and logout follow policy across instances | Before/at/after threshold tests; replay old session post-logout |
| RD-SES-02 | Account disablement revokes sessions within 60 seconds | Multiple sessions, multiple instances, controlled commit timestamp |
| RD-MFA-01 | Operations requiring step-up reject self-asserted flags or wrong-session proof | Missing, stale, wrong-subject, and revoked-session tests |
| RD-ID-FAIL-01 | Identity or session-store failures do not cause fail-open access | Fault drills matching finalized failure behavior |

Successful login does not prove sufficient permissions for every operation. Valid MFA also does not substitute for tenant boundaries.

Never mark PASS for real integration if using only stubs that always return "verified". Stubs help test logic yet must keep evidence scope explicit.

### 6.2. Authorization Across the Export Flow

| Check ID | Criterion | Primary verification |
| --- | --- | --- |
| RD-AZ-01 | Right-tenant authorized user creates report with exact data | Positive control with marked dataset |
| RD-AZ-02 | Tenant B user cannot create or download tenant A reports | Direct APIs, swapped object IDs, related download paths |
| RD-AZ-03 | Same-tenant user lacking export rights is denied | Inspect response, jobs, files, and outbound calls |
| RD-AZ-04 | Worker does not use unverified message tenant to pick data | Synthetic messages with conflicting values; inspect output data |
| RD-AZ-05 | Revoking permissions before worker processes cancels job per contract | Hold worker at sync point, revoke, then resume |
| RD-AZ-06 | Pre-release files do not bypass current download policy | Test old copies, metadata, previews, and caches in scope |

Denied cases must verify both zero content and zero unauthorized side effects. Returning 403 while still creating a file is not PASS.

For race conditions, use test-harness synchronization points. Fixed sleeps do not prove permission changes occurred prior to the decision point under test.

Checklists alone do not prove no unlisted download paths exist. RD-SCP-01 and architecture reconciliation establish coverage.

## 7. Input, Data, and Secrets Checklist

| Check ID | Criterion | Evidence |
| --- | --- | --- |
| RD-VAL-01 | Schemas, types, missing/null, unknown fields, and value domains enforced server-side | Equivalence-partition, boundary, and representation-preserving tests |
| RD-VAL-02 | Body, depth, and count limits checked at appropriate layers | Parser and resource-limit tests per profile |
| RD-VAL-03 | 10,000 records and 31-day range interpreted consistently | Boundary, valid-date, and cross-field tests |
| RD-DATA-01 | File store disallows direct reads by users or out-of-scope identities | Effective configuration and synthetic-identity read tests |
| RD-DATA-02 | Exports contain exact field set and tenant; no out-of-purpose data collected | Compare contents against expected set, markers, and schema |
| RD-DATA-03 | Responses, errors, and logs contain no tokens or prohibited contents | Success, denial, error, dead-letter queue, and export flows |
| RD-KEY-01 | Zero secrets in code, artifacts, or shared configs; workloads fetch secrets via approved mechanisms | Bounded scans, configs, and secret-source permissions |
| RD-KEY-02 | Secret revocation/rotation invalidates old rights within finalized thresholds | Drills with test secrets checking old/new versions |
| RD-PRIV-01 | Retention, deletion, and backups of report data have confirmed policies | Data map, lifecycle tests, and per-store outcomes |

Avoid real data so leaks are easy to spot. Generate synthetic data, test tenants, and distinct per-field markers.

Encryption does not replace authorization. Not finding a marker also does not prove everywhere is clean: know which sources, windows, and transformations were inspected.

Input validation does not replace parameterized queries, output encoding, or sink controls. Where those mechanisms apply, require dedicated requirements and verification.

## 8. Audit, Monitoring, and Incident Response Checklist

### 8.1. Audit Needs Semantics and Durability

| Check ID | Criterion | Verification |
| --- | --- | --- |
| RD-AUD-01 | Job create/cancel/complete, download decisions, and permission changes emit cataloged events | Valid, denied, and failed chains across components |
| RD-AUD-02 | Actor, tenant, resource, outcome, policy version, and correlation ID reflect verified context | Client-forged fields, conflicting messages, and data reconciliation |
| RD-AUD-03 | Committed permission changes lack no matching durable event in finalized fault model | Fault injection around commit, outbox, and restarts |
| RD-AUD-04 | Protected content is not sent prior to mandatory durable audit confirmation | Sever write channel before content delivery; inspect first bytes |
| RD-AUD-05 | Redelivery does not double-count actions; same ID with differing content is not silently overwritten | Retries, lost acks, and conflicting events |
| RD-AUD-06 | Audit read, export, and admin rights stay scoped; lifecycle and recovery tested | Tenants, roles, expiration, holds, and restore |

Define durability against which failure classes. A non-error send call may only buffer in memory, failing conditions.

A "permitted to serve content" event does not prove the recipient finished downloading. Keep decision events and transfer observations distinct with clear limits.

When mandatory audit writes fail, handle per finalized job policy. Never turn an unauthorized action into allowed just to avoid missing logs.

### 8.2. Monitoring and Owned Response Paths

| Check ID | Criterion | Verification |
| --- | --- | --- |
| RD-MON-01 | Alerts cover wrong-tenant access signals, worker permission errors, and lost audit pipelines per policy | Synthetic signals and rule/routing inspection |
| RD-MON-02 | Primary owner and escalation path exist when primary fails to acknowledge | Drills with absent responder, broken channel, and timeout |
| RD-MON-03 | Latency, backlog, lost events, or blind windows are tracked | Controlled stop of producer/collector; verify alerts and dashboards |
| RD-IR-01 | Runbook states who can pause exports, scope, impact, and how to confirm effect | Drills using authorized and unauthorized identities |
| RD-IR-02 | Pause command takes effect on new requests and unstarted-delivery jobs within 5 minutes | Multi-instance, held workers, and related download paths |
| RD-IR-03 | Vulnerability reporting intake channel works and has an owner | Test report to simulated receiver or drill scope |

A runbook guides execution and verification. Having a document does not mean the action actually runs.

Sending a signal does not mean on-call accepted ownership. Criteria must specify the endpoint: system received, relay accepted, or responder acknowledged.

Pausing features must preserve admin actions needed to investigate or recover per policy. Never build a kill switch lacking controlled reopening procedures.

### 8.3. Alert Thresholds Need Grounding

Rule specs must go beyond "alert on many errors":

- Event sources and filter conditions.
- Time windows and thresholds.
- Severity, receiving roles, and escalation paths.
- Deduplication without losing critical details.
- Behavior when event sources stop sending.
- Drill methods and re-evaluation schedules.

Thresholds must match specific contexts. A dashboard silent when the pipeline stops emitting can create a false sense of normalcy.

## 9. Backup, Recovery, and Rollback Checklist

### 9.1. Successful Backups Are Not Yet Readiness

| Check ID | Criterion | Evidence |
| --- | --- | --- |
| RD-REC-01 | Sufficient data, configs, schemas, keys, and rights exist for recovery scenarios | Dependency catalog and restore outcomes |
| RD-REC-02 | In-scope business-store-loss drill meets 60 minutes and max 15-minute data loss | Timestamped timeline, test data, and reconciliation |
| RD-REC-03 | Revoked permissions are not accepted after restoring old data | Old accounts/sessions, reconciliation source, and reopening gate |
| RD-REC-04 | Stale jobs, retries, and created files reconcile before resuming processing | Duplicate jobs, stale messages, file states, and current rights |
| RD-REC-05 | Deletion or expiration decisions re-apply before opening access paths | Backups with old data, current policy, and copy checks |
| RD-RBK-01 | Rollback has triggers, authorized actors, and compatible data plans | Candidate drills, migrations, and related configs |
| RD-RBK-02 | Rollback does not reintroduce fixed vulnerabilities or revoked secrets | Target version, permissions, configs, and protection tests |

Exercise RTO starts when the drill confirms business-store loss and triggers recovery, ending when in-scope functions operate with verified data, permissions, and safety conditions.

That mark is neither arbitrary real-incident detection time nor full infrastructure recovery in all scenarios. Broader targets require explicit specs.

RPO evaluates against confirmed updates prior to the drill incident and the restored state. A backup timestamp is only one input; know the exact point data actually recovered to.

### 9.2. Current Permissions and Revoked State

Preventing old permissions from reopening requires knowing the post-recovery authoritative source.

Example:

1. Take a backup where USER-A still holds export rights.
2. Revoke permissions at the authoritative source.
3. Restore the old backup in a drill environment.
4. Keep API and workers closed to business traffic.
5. Reconcile permissions against the designed current source.
6. Test USER-A's old sessions and jobs.
7. Reopen only once access conditions hold.

If both permission data and the reconciliation source rolled back to the same old state, "re-checking permissions" can still return wrong answers. That is a design problem to solve, not a checkbox to mark planned.

### 9.3. Rollback Differs from Recovery

Rollback usually reverts version or config to a prior state. Recovery restores operational capability after loss or failure within defined scope.

Not every change rolls back safely:

- Old schemas may fail to read new data.
- Old workers may misinterpret messages.
- Old builds may contain newly patched vulnerabilities.
- Old secrets may already be revoked.
- Data already served to users cannot be taken back by rollback.

Plans may choose roll-forward or pausing a feature instead of reverting to a non-compliant build. Choose and verify approaches per scenario rather than assuming a "rollback" button undoes all effects.

## 10. Pre-, Mid-, and Post-Deployment Evaluation Plan

### 10.1. Before Release Decisions

- Lock artifacts, planned configs, and scope.
- Review requirements, threat models, and related obligations.
- Execute required verifications on the candidate.
- Assess limits and environment differences.
- Resolve blockers, findings, and exceptions.
- Confirm decision-makers, rollout plan, monitoring, and blast-radius containment.

This is the moment to surface insufficient work, not to flip unrun tests to PASS because release day arrived.

### 10.2. During Controlled Rollout

Small initial scope may align with product rollout design, provided it has:

- List of in-scope users or traffic.
- Halt criteria blocking further expansion.
- Verification of target artifacts and configs.
- Safe behavior observation using synthetic data.
- Assigned monitors and pause authority.
- Mechanisms preventing real data exposure in smoke tests.

Canary or per-tenant rollout does not create automatic protection boundaries. If a buggy code path shares the whole data store, blast radius can exceed traffic routed to the candidate.

### 10.3. Verification in the Target Environment

Items verifiable only post-deploy need a confirmation plan:

| Check | What to compare |
| --- | --- |
| Actual artifact | Workload digest matches approved artifact |
| Effective configuration | Permission source, tenant routing, debug flags, and file-store policy |
| Technical identities | Right principals, right scope, no broad test rights |
| Audit | Test events traverse right emitters, schemas, and stores |
| Alerts | Synthetic signals reach right drill roles or receivers |
| Data paths | Test accounts receive only their own synthetic data |
| Impact controls | Authorized roles can trigger controls per runbook; others cannot |

Never run service-disrupting tests on live production merely because they are in a drill list. Plans specify right environments, windows, and scopes; prior drill evidence still needs relevance evaluation against the target environment.

### 10.4. Post-Release Monitoring

Document monitoring windows and owners, signals to watch, incident-escalation conditions, and criteria for ending heightened watch.

Closing this window does not make all risks vanish. Operational duties, dependency updates, data lifecycles, and detection monitoring continue.

If a mandatory target-environment check fails, act per finalized criteria. Never expand rollout merely because pre-release tests were green.

## 11. Example Decision with Insufficient Evidence

### 11.1. Initial Assessment Results

| Check ID | Result | Observation |
| --- | --- | --- |
| RD-ID-01 | PASS | Integration verified listed cases accurately |
| RD-AZ-02 | FAIL | Preview path returns tenant A report metadata to tenant B account |
| RD-AUD-04 | INCONCLUSIVE | Logs show send function called; unclear if event persists durably before content |
| RD-REC-03 | NOT_RUN | Revoked accounts not yet tested on restored data |
| RD-MON-02 | FAIL | Alert channel acknowledges receipt yet lacks responder or escalation path |
| RD-CFG-01 | PASS partial scope | Staging config reviewed; target config pending verification before opening traffic |

Never use "partial PASS" as an overall status to hide gaps. For RD-CFG-01, split into a staging row and target-check row, or keep overall status INCONCLUSIVE for full required scope.

**Decision:** not ready for release under exercise policy.

Reasons: confirmed cross-tenant path, missing mandatory audit basis, unverified post-recovery permissions, and non-compliant alert reception path.

Do not average PASS rows to waive blockers. Many good tests elsewhere do not offset one path still returning out-of-scope data.

### 11.2. Remediation Actions

- Fix shared permission rules and test all related preview, download, and worker paths.
- Define durable audit acknowledgment points; supplement design and fault drills.
- Drill restore with revoked permissions and stale jobs.
- Establish owners, escalation paths, and drill receiving channels.
- Separate target-config verification into a pre-traffic gate.
- Collect fresh evidence bound to the new candidate artifact.

After fixes, re-run only needed and change-impacted parts. If artifacts or configs change enough to invalidate prior conclusions, re-review matching scope.

### 11.3. A Manageable Exception

Suppose an internal-convenience UI enhancement for audit search is unfinished, while mandatory current search functions and timing targets pass.

If policy permits an exception for that enhancement, the dossier needs:

- Exact requirement or backlog item and scope.
- Impact, evidence of existing controls, and limits.
- Owner and authorized decision-maker.
- Temporary mitigations, expiration date, and invalidation triggers.
- Re-check schedule and action when overdue.

Never flip an unmet result to PASS. If it is merely a nice-to-have feature rather than a mandatory release-scope requirement, reflect that accurately instead of creating a fake exception.

Valid exceptions for this item never waive blocking conditions listed in Section 4.

## 12. Readiness Dossier and Decision Template

### 12.1. Versioned Manifest

```yaml
readinessId: READY-RC-EXPORT-07
policyVersion: PRODUCTION-GATE-1
candidate:
  applicationDigest: "<verified digest>"
  workerDigest: "<verified digest>"
  configurationVersion: "<planned configuration version>"
scope:
  environments:
    - "<target environment>"
  paths:
    - "Report creation API"
    - "Worker and retries"
    - "Preview and download APIs"
  excluded:
    - "<document only justified and authorized exclusions>"
checks:
  - id: RD-AZ-02
    requirementId: SEC-AZ-01
    result: "<PASS or actual result>"
    evidenceRef: "<versioned evidence>"
    reviewedBy: "<reviewing role>"
openFindings:
  - "<findings and statuses, if any>"
exceptions:
  - "<valid exception decisions, if any>"
targetEnvironmentChecks:
  - "<conditions to confirm before opening traffic>"
decision:
  state: "<NOT_READY, READY, or policy state>"
  authority: "<authorized person/group>"
  decidedAt: "<timestamp with timezone>"
  basis: "<rationale and limits>"
followUp:
  owner: "<tracking role>"
  nextReviewAt: "<policy-based timestamp>"
```

Placeholders in `<...>` are fields to fill, not existing evidence. Never set READY while unwaivable mandatory conditions remain open.

If a decision permits deploying only to limited scope for target checks, state allowed scope, disallowed scope, and further expansion gates. Never interpret that as unlimited production approval.

### 12.2. Evidence Records

Every evidence record needs:

- Check ID, Requirement ID, and test or inspection activity.
- Artifact, test suite, configuration, environment.
- Synthetic data, identities, and preconditions.
- Actions, expected outcomes, and actual outcomes.
- Timestamps, observation sources, and skew where relevant.
- Per-assertion outcomes and limits.
- Executor, reviewer, and finding references.

A green dashboard screenshot or a "latest" link cannot sustain old decisions. Fixed identifiers and accessibility throughout the finalized lifecycle are needed.

If reports are redacted, keep enough context to evaluate; redacted versions carry their own IDs or hashes per project evidence management.

## 13. Testing the Checklist and Gate Mechanism Itself

Checklists can also be misused. Decision rules can be tested with synthetic scenarios:

| Scenario | Expected outcome per policy |
| --- | --- |
| All rows have PASS evidence, zero open mandatory conditions | Ready to route to authorized decision-maker |
| One blocking condition FAILS | Disallow marking ready via average scores |
| Test not run yet overall pipeline is green | Do not mark corresponding requirement verified |
| Evidence belongs to an old artifact | Require impact assessment or fresh evidence |
| Same digest yet permission config changed | Re-review conclusions dependent on configuration |
| Exception expired | Stop treating as an active decision |
| NOT_APPLICABLE lacks basis | Do not accept status as closed |
| One region deployed, another pending | Report status per scope; do not mark complete everywhere |
| Unauthorized user alters gate | Rejected, with appropriate audit trail |
| Evidence store unreachable | Do not infer PASS from old labels if unreconcilable per policy |

Decision pseudocode:

```text
assessment = loadVersionedReadinessRecord()
assert assessment.scopeIsDefined()
assert candidateAndConfigurationMatchAssessment()

for check in requiredChecksFor(assessment.scope):
    assert check.hasTraceableRequirement()
    assert check.hasResponsibleOwner()

    if check.isBlocking and check.result != PASS:
        return NOT_READY

    if check.result != PASS:
        if check.result == NOT_APPLICABLE:
            requireApprovedApplicabilityBasis(check)
        else:
            requirePermittedCurrentException(check)

requireCompletedPreReleaseConditions()
requireDefinedTargetEnvironmentVerificationPlan()
requireAuthorizedDecision()
return READY_FOR_DEFINED_SCOPE
```

This is pseudocode, not an implementation verification tool. A dossier-linting script can catch missing fields or wrong statuses, yet cannot prove evidence truly supports criteria.

If rules permit NOT_APPLICABLE on a blocking row, model scope before deciding whether that row remains mandatory. Never use empty exceptions to skip mandatory clauses.

Gate tooling must distinguish limited-scope rollout decisions from broad operational expansion per product policy.

## 14. Self-Evaluation of the Practice Exercise

Score five groups, 0–4 points each:

| Group | Signs of maximum score |
| --- | --- |
| Scope and traceability | Entry points, boundaries, artifacts, and risks linked clearly |
| Verification criteria | Valid, prohibited, failure, and boundary cases matching architecture |
| Operations and recovery | Alert recipients, impact controls, restore, and current permission data |
| Evidence and decisions | Preserves true outcomes, limits, exceptions, and proper authority |
| Release lifecycle | Separates pre/target/post-deploy with re-review triggers |

Scoring convention:

- 0: missing.
- 1: topic name present without criteria.
- 2: criteria present yet lacking scope or evidence.
- 3: clear and usable, with small documented gaps.
- 4: consistent, traceable, and fully verifiable within exercise scope.

Total points never override blocking conditions. A submission scoring high on presentation yet allowing release with known cross-tenant data leakage still requires fixing.

## 15. Learner Handover Checklist

- [ ] Release scope includes artifacts, configs, environments, and processing paths.
- [ ] Risks and requirements carry IDs, versions, and owners.
- [ ] Every checklist row has concrete criteria, methods, and evidence.
- [ ] Authentication, MFA, and authorization are evaluated as related yet independent conditions.
- [ ] Tenant boundaries are checked from API through worker and content delivery.
- [ ] Data, secrets, logs, and copies have explicit policies.
- [ ] Mandatory audit has durable write points and verified failure behaviors.
- [ ] Alerts have recipients, escalation paths, and acknowledgment marks.
- [ ] Impact-containment controls have permissions, scope, and effect verification.
- [ ] Restore checks data, keys, permissions, stale jobs, and reopening conditions.
- [ ] Rollback does not reintroduce old vulnerabilities or secrets.
- [ ] Blocking conditions, exceptions, and applicable obligations are not collapsed into scores.
- [ ] Target-environment checks and post-release monitoring have owners.
- [ ] Decisions carry authority, scope, basis, and re-review conditions.
- [ ] PASS reflects verified scope only, never substituting for absolute-security promises.
