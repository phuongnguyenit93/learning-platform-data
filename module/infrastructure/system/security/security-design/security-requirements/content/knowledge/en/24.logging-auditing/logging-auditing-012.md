# Security configuration change

## 1. Why do security configuration changes require dedicated audits?

A **security configuration change** is a configuration edit that can impact how the system authenticates, authorizes, protects data, controls connectivity, detects issues, or responds to incidents. Changes may originate from administrators, deployment pipelines, automated policies, or emergency operations.

In the Logging and Auditing chapter, this lesson focuses on change evidence: who requested it, who was authorized, which content and scope were approved, which state was stored, which components actually applied it, and what verification results showed.

For example, the organization enables an MFA requirement for privileged actions. The config store saved the new version, yet some instances still use stale caches. A single `configuration updated successfully` line does not prove every execution path enforces the new policy.

[NIST SP 800-128](https://csrc.nist.gov/pubs/sp/800/128/upd1/final) situates security-focused configuration management within system risk management and monitoring. For logging requirements, that means linking change decisions to actual runtime state rather than merely counting successful admin requests.

This lesson turns that chain into concrete, measurable, and verifiable requirements. Field names, generations, timing targets, and configurations below belong to a hypothetical system, not universal mandatory values.

## 2. Identifying configurations within security scope

### 2.1. More than files named "security"

| Group | Example changes | What can be impacted |
|---|---|---|
| Authentication | MFA requirements, session policies, identity provider trust | Identity verification and session maintenance conditions |
| Authorization | Policies, rules, scopes, admin access conditions | Who can do what on which resources |
| Connectivity | TLS verification, trust stores, allowed networks, integration endpoints | Trusted partners and data paths |
| Data | Encryption, export, retention, storage/backup location policies | Data protection and disclosure scope |
| API layer | Rate limits, upload limits, returned fields, debug modes | Abuse surface and information leakage |
| Logging/detection | Mandatory events, audit sinks, retention, alert rules | Ability to produce and use evidence |
| Operations | Feature flags, deployment configs, support-tool permissions | Opening bypasses or altering enforcement controls |

A feature flag with a business name can still skip an authorization check. Therefore, classify by impact rather than solely by filename or key prefix.

Not every value may appear raw in audits. Internal endpoints, trust policies, or resource lists can be sensitive architectural information even if they are not passwords.

### 2.2. Covering every change path

Scope must include admin UIs, APIs, CLIs, Git/deployment pipelines, cloud consoles, direct infrastructure edits, environment variables, runtime configs, and automation. If a path can alter control effectiveness, it needs an owner and evidence generation/reconciliation mechanisms.

A repository commit expresses intended content, not that the content was deployed or is active. Artifact signatures aid source/integrity verification under suitable models, yet do not prove a change was authorized for specific risks and business scopes.

## 3. Threat model and investigative questions

| Code | Situation | Consequence to limit |
|---|---|---|
| R1 | Human or workload alters configs outside duty/scope | Weakening or expanding controls without authorization |
| R2 | Approving one content set while applying another | Bypassing workflow by modifying payloads post-approval |
| R3 | Treating saved desired state as applied across all instances | False conclusions about active protection levels |
| R4 | Diffs, snapshots, or request logs hold secrets/excessive data | Audits become leakage sources |
| R5 | Direct edits, overrides, stale configs, or undetected rollbacks | Drift and restoring insecure conditions |
| R6 | Modifying logging configs to conceal the change itself | Loss of evidence and creation of blind spots |
| R7 | Retries, races, or out-of-order events cause wrong overwrites/convergence | Unintended configs or mismatched history |
| R8 | Emergency exceptions never expire or automation mistaken for human actors | Long-lived privileges and difficult accountability |

An investigation must answer:

1. Who initiated, who approved, which workload executed, and which permissions were used?
2. Which environment, tenant, service, and component set did the change target?
3. What were the before/after versions, what safe content changed, and where is verification documentation?
4. Is this a proposal, source commit, rollout start, or confirmed effectiveness?
5. Which components have not applied it, failed, went unreachable, or were overridden?
6. Are there rollbacks, exceptions, drift, or downstream impacts to examine?

Audits must disclose evidence limits. An actor ID bound to an authenticated session does not prove a specific human was free from session hijacking or credential sharing.

## 4. Distinguishing desired, stored, and effective state

### 4.1. Three states that cannot be merged

| State | Meaning | Illustrative evidence |
|---|---|---|
| Proposed/approved state | Intended and authorized content | Change request, policy, approval bound to artifact/scope |
| Committed desired state | Authoritative source saved the new generation | Revision/transaction at the config store |
| Effective state | Executing components enforce the corresponding config | Runtime observations, applier confirmations, and behavioral probes |

Control-plane HTTP success events typically confirm only milestones per that API contract. Never assume caches, replicas, jobs, gateways, or instances all switched simultaneously.

Also distinguish targets receiving artifacts, loading them successfully, and enforcing controls accurately. A "downloaded" acknowledgment is not a behavioral check.

### 4.2. Lifecycle event catalog

| Illustrative event | Condition and meaning |
|---|---|
| `SECURITY_CONFIG_CHANGE_REQUESTED` | Proposal and recognized scope received |
| `SECURITY_CONFIG_CHANGE_REJECTED` | Denied due to permissions, preconditions, or validation |
| `SECURITY_CONFIG_CHANGE_APPROVED` | Specific content and scope approved |
| `SECURITY_CONFIG_SOURCE_COMMITTED` | New generation stored at authoritative source |
| `SECURITY_CONFIG_ROLLOUT_STARTED` | Application to target set initiated |
| `SECURITY_CONFIG_TARGET_STATUS_CHANGED` | A target reached a new state, including failure/indeterminate |
| `SECURITY_CONFIG_EFFECT_VERIFIED` | Effectiveness evidence exists within declared scope |
| `SECURITY_CONFIG_DRIFT_DETECTED` | Observation diverges from permitted/desired state |
| `SECURITY_CONFIG_ROLLBACK_REQUESTED` | Decision made to revert content to chosen baseline |
| `SECURITY_CONFIG_EXCEPTION_STATUS_CHANGED` | Exception granted, expired, revoked, or extended |

Event names are illustrative choices. Real catalogs may consolidate via one state machine and multiple events, provided individual milestone meanings stay intact.

### 4.3. Defining completion by scope

A rollout needs a target set, success criteria, and handling for indeterminate components. Never log "system-wide complete" after verifying only one canary instance.

If the target set shifts due to autoscaling or node recovery, establish rules for new components before they take traffic. Never let a closed rollout justify skipping generation checks on nodes added later.

## 5. Audit schema and safe diffs

### 5.1. Metadata to include

| Group | Illustrative fields | Trusted source |
|---|---|---|
| Identification | Event ID, change ID, schema version | Controlled ID issuance and replay mechanisms |
| Subject | Initiator, executor, approver, delegation reference | Actual auth/authz context and approvals |
| Scope | Service, environment, tenant, target set reference | Inventory sources and approved scope |
| Version | Previous generation, new generation, artifact reference | Source state and real artifacts used |
| Change | Safe path, change type, permitted values | Allowlisted projection; never dump raw config |
| Outcome | Lifecycle stage, outcome, reason code | Evidence at corresponding milestone |
| Policy | Rule/version, approval/exception reference | Policy actually in effect |
| Time | Occurred, observed, exception expiry if any | Declared clock/collector sources and rules |
| Correlation | Request, workflow, deployment, verification reference | Created or verified context |

Missing prior state must not be filled in from a stale cache and treated as known. Events must express unreliable/missing before-states or point to suitable reconciliation sources.

### 5.2. Source commit example

```json
{
  "eventId": "event-demo-412",
  "eventType": "SECURITY_CONFIG_SOURCE_COMMITTED",
  "schemaVersion": 1,
  "changeId": "security-change-demo-83",
  "occurredAt": "2026-01-12T09:15:00.123Z",
  "observedAt": "2026-01-12T09:15:00.470Z",
  "serviceRef": "identity-service-demo",
  "environment": "production-demo",
  "targetSetRef": "admin-action-verifiers-demo",
  "initiatorRef": "operator-demo-4",
  "executorRef": "config-workload-demo",
  "approverRef": "reviewer-demo-8",
  "previousGeneration": 17,
  "newGeneration": 18,
  "safeChanges": [
    {
      "path": "privilegedActions.requireMfa",
      "before": false,
      "after": true
    }
  ],
  "artifactRef": "config-artifact-demo-18",
  "approvalRef": "approval-demo-41",
  "policyVersion": 12,
  "stage": "SOURCE_COMMITTED",
  "outcome": "SUCCESS",
  "requestId": "request-demo-901"
}
```

This is synthetic data. `SUCCESS` asserts only that source commit succeeded, not that every verifier requires MFA yet. `safeChanges` contains only fields permitted for disclosure in an appropriately protected audit store.

Effectiveness events may keep generation, target scope, verified target count, indeterminate count, and verification reference. Copying every instance's entire configuration into events is unnecessary.

### 5.3. Do not log secrets via diffs or digests

Never log passwords, API secrets, private keys, raw tokens, secret-bearing connection strings, or configuration request/response blobs. Secret changes can be represented via appropriate references/versions while secret material travels through dedicated secret-management mechanisms.

A public hash of a config containing guessable secret values can assist candidate guessing; never assume hashing a whole secret-bearing blob yields a harmless audit trace. Use version/opaque references or digests of secret-free artifacts per approved design.

For example, [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) distinguishes Metadata levels from Request/Response body levels and illustrates metadata-only logging for secret/configmap changes. This exemplifies choosing data levels, not a complete policy for every cluster or system.

Full configurations, if stored for review or recovery, belong in stores with matching permissions, encryption, retention, and export controls. Never treat routine audit sinks as secret stores.

## 6. Approvals must bind to exact content and authority

### 6.1. Verifying humans and workloads by role

Initiator is the requesting human or system; executor may be a pipeline; approver is the subject authorizing per profile. Never log everything under a generic `admin` actor or record only a service account losing the initiator.

Authorize by config group, environment, tenant, and risk level. Permission to deploy a service does not mean permission to disable auditing or alter org-wide trust.

Policy may require step-up authentication, independent approvers, or time/scope bounds for sensitive changes. These conditions must be enforced and evidenced by the system, not merely reside in a self-declared checkbox.

### 6.2. Preventing content alteration post-approval

Approvals should bind to content/artifacts, target scope, expected generation, expiration, and relevant preconditions. If payloads, scope, or key preconditions change, re-evaluate per policy.

A ticket approved for staging must not be reused to modify production. An approval to enable MFA must not be used to disable it by editing the request afterward.

Never log raw bearer approval tokens or reusable execution artifacts. Audits keep approval references and sufficient investigative metadata while sensitive proofs stay in protected areas.

### 6.3. Validation does not replace authorization

Schema-valid configs can still be unauthorized—such as a type-valid value weakening controls outside policy. Check content, impact, and actor permissions.

When using automated policies, log policy/rule versions and context sources. A client-sent verdict is not proof that the change was checked.

## 7. Binding source commits to durable evidence

Logging events before commit can create false success history. Logging after commit via separate operations risks losing events on process crashes. When config state and outboxes share supported transaction scopes, patterns like this work:

```text
verify change authorization and approval binding
validate the non-secret configuration artifact and target scope

begin transaction
    load authoritative desired state with concurrency protection
    require expected generation and required conditions still hold
    persist the new desired generation and approved artifact reference
    append a non-secret SOURCE_COMMITTED event to the protected outbox
commit

publish the committed event with stable Event ID
start or continue rollout using the committed generation
record target outcomes and effect verification separately
```

This pseudocode describes consistency at the source, not a transaction spanning all nodes and providers. If the source is an external service, use change journals, operation references, control-plane events, or reconciliation per that source's contract.

When commit confirmation is lost, retain an indeterminate state and inspect the authoritative source. Never retry blindly, creating extra generations or overwriting someone else's new change.

Retrying the same event keeps its Event ID and source timestamp. New changes or rollbacks carrying new intent need matching change IDs/generations rather than replaying old events to claim new effects completed.

## 8. Verifying effectiveness across distributed systems

### 8.1. Tracking individual targets and effective config sources

A generation may be saved yet remain ineffective due to caches, reload errors, restart needs, environment-variable overrides, or code using different defaults. Audits must link to resolved config state at enforcement points, not merely dispatched files.

Each target may hold statuses such as:

```text
PENDING
RECEIVED
LOADED
VERIFIED
FAILED
UNKNOWN
```

Statuses require system-specific definitions. `LOADED` does not automatically mean `VERIFIED`. If targets go unreachable, preserve `UNKNOWN`; never treat them as successful or drop them from denominators to report 100% rollout.

Know expected target sets and inventory sources. Recording "3 targets succeeded" is insufficient if you do not know how many targets or entry points serve that function.

### 8.2. Using checks tailored to the change

For enabling MFA on privileged actions, evidence may combine safe projections of effective configs with controlled checks: the targeted action is denied without MFA proof and handled accurately when conditions are met.

Checks need scopes, test accounts, and non-disruptive test actions. Never toggle production controls arbitrarily just to turn a dashboard green.

A target reporting it read the new generation may still run older code ignoring that field. Thus, depending on risk, link artifacts, deployment versions, runtime states, and control behavior.

### 8.3. Convergence budgets and timeout behavior

Example engineering requirement:

> After source commit at T0, every entry point in the target set must enforce the new MFA requirement within at most 2 minutes. Non-compliant targets must be handled per policy—such as pausing service for the relevant privileged actions—and the rollout must not be marked complete.

Two minutes is a hypothetical target. It is feasible only with distribution, status-checking, and restriction mechanisms for unconverged paths. A `ROLLOUT_STARTED` event does not satisfy this requirement.

Specify handling for in-flight requests and related sessions/caches. Enabling configs for new requests does not automatically abort already-started operations.

When new or recovered nodes join, verify permitted generations/policies before serving scoped traffic. Never limit guarantees only to nodes existing during initial rollout.

## 9. Drift, rollbacks, and automation are also auditable changes

### 9.1. Drift is divergence from which state?

Drift requires a clearly defined baseline/desired state and an actual observation with timestamp, source, and confidence. Distinguish "differs from latest file" from "differs from permitted effective configuration."

Divergence sources include direct console edits, runtime overrides, post-upgrade defaults, stale post-restore content, or unconverged rollouts. Never assume every drift is an attack; it is a signal for evaluation.

Drift events should hold target, expected generation, observed reference or safe projection, observation time, and reason if known. Never copy entire environments or secrets just to prove divergence.

If direct editors cannot be identified, record unknown actor and observed evidence. Never assign the on-call engineer automatically just to populate fields.

### 9.2. Rollback is a new change

Rollbacks need change IDs or `rollbackOf` links, decision-makers, chosen baselines, reasons, and new outcomes. Old content may be reused, yet operational generations should reflect the new application per system contracts.

For example: generation 18 hits issues; deciding to revert to baseline 17's content executes as generation 19, linked to the original change. This separates an authorized rollback from an old message being replayed.

Never assume prior baselines remain safe under current policies. If they hold now-banned settings or patched vulnerabilities, re-evaluate recovery options. "Restoring availability" does not automatically permit weakening controls.

Post-rollback still requires verifying effectiveness, handling unconverged targets, and recording outcomes. Never log rollback command dispatch and close the incident.

### 9.3. Automation must leave its own trail

A controller may auto-remediate drift under approved policies. Audits should log executing workload, rule/version, target, and outcome. Never assign a human as actor solely because they once authored the controller's policy.

When automation and manual operations race, use versions/preconditions to avoid unintended overwrites. Out-of-order events must never revert targets to stale states violating desired generation.

Successful self-healing does not erase earlier drift evidence. Otherwise, history cannot explain intervals where systems diverged from baselines.

## 10. When changes target logging and detection themselves

### 10.1. Preventing control edits to conceal traces

Disabling mandatory events, altering audit sinks, lowering retention, adding drop filters, or disabling detection rules all impact security. They require catalogs, permissions, and suitable evidence sources.

The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#customizable-logging) discusses managing logging level/scope changes and inspecting configs. Concrete designs must preserve evidence of those changes via paths not arbitrarily erasable by those very operations.

An "audit disabled" event sent solely to the newly disabled sink may vanish before investigation. Consider control-plane journals, independent observation sources, or suitable protections alongside per-source trust limits.

### 10.2. Do not assume config diffs prove audits still work

After log-policy changes, test a synthetic event or traceable control action across relevant stages: creation, receipt, storage, query, and required rules. Valid policy files do not prove pipelines actually receive events.

Monitor source health, backlogs, schema rejections, and silent sources. Alert paths for audit loss must not depend solely on the disabled component itself.

Keep audit-policy edit, history deletion, and store management rights appropriately scoped. Merely renaming roles creates no separation if one subject can grant themselves all those rights.

### 10.3. Integrity does not equal completeness

Hashes/signatures aid detecting record tampering under suitable models, not proving every action generated events. If sources, keys, or entire collection paths are compromised, state evidence limits and use appropriate reconciliation sources.

Never label logs "non-repudiable" simply because they hold timestamps, usernames, and a hash. Trust depends on how thoroughly identities, keys, admin privileges, and event semantics are protected.

## 11. Emergency exceptions and dependency failure behavior

### 11.1. Break-glass needs scope and expiration

Exceptions may require initiator, authorizer, editable config subset, target, reason, start/end times, and reversion conditions. Tickets are work references, not execution authority.

Never let operators expand fields, environments, or durations beyond granted profiles. Extensions are new decisions requiring evidence; never edit timestamps in old records to hide expired exceptions.

Expiring break-glass rights does not necessarily revert applied configs. Policy must clarify whether reversion occurs, who executes it, which baseline applies, and verification. Track "edit privileges expired" and "controls returned to required state" separately.

### 11.2. Do not apply one failure rule to all change types

| Situation | Behavior to specify |
|---|---|
| Control-weakening change lacking permissions/approvals or mandatory source record | Never execute/confirm completion outside policy |
| Central collector fails while source journal remains durable | May continue within approved bounds, holding backlogs and alerting |
| Emergency tightening to block active dangerous access | Authorized path with suitable fallback evidence; never skip audits arbitrarily |
| Partial rollout or lost target responses | Retain incomplete state; apply scope protections and reconciliation |
| Policy/rules fail to load or untrusted context | Never treat missing info as change approval |

Avoid accidentally blocking all emergency defensive actions simply because a central log store is down. Prepare recording/reconciliation paths and authority before incidents rather than creating ad-hoc bypasses on every error.

If required protective changes fail, surface true status and escalate to owners. False success events harm incident response far more than explicitly declared indeterminate states.

### 11.3. Do not use debug dumps as audit-failure workarounds

Never dump entire configs, environments, or admin requests into responses/logs to speed up troubleshooting. Audit fallbacks must also preserve allowlists and avoid leaking secondary sink errors.

Free-text fields like reasons or comments need bounds, encoding, and sensitive-data handling. When secondary fields are invalid, preserve core events rather than dropping all evidence.

## 12. Detecting, investigating, and protecting change history

### 12.1. Which data do use cases need?

| Use case | Evidence to correlate |
|---|---|
| Unusual policy weakening | Actor, change flow, safe delta, approval, and effective scope |
| Config changed outside approved admin paths | Drift, source identity, out-of-band journals, and runtime observations |
| Disabling logging then exporting data | Change ID sequence, affected events, data reads, and timestamps |
| Exceptions persisting past expiry | Exception records, active permissions, and observed effective state |
| Non-converging rollouts or rollbacks | Desired generation, inventory, target status, and verification |

Rules must evaluate risk, privileges, purpose, and context. Off-hours config edits may be legitimate maintenance; control-tightening edits can also cause disruptions needing tracking. Do not treat every config change as an attack.

### 12.2. Measuring stages separately

Separate time from request to decision, commit to effectiveness, event to storage/queryability, and detection condition to alert and response. One milestone does not substitute for others.

Measurements must account for source clocks, collectors, and late events. Timestamps need clear meanings; request/trace IDs assist correlation without granting log-read rights.

Key metrics include unverified rollouts, unresolved drift, overdue exceptions, and commits lacking corresponding events. Never put raw diffs or admin comments into unbounded metric labels.

### 12.3. Permissions and retention of config audits

Audits may hold sensitive topologies, policies, admin identities, and control paths. Scope read rights by duty/case, protecting exports, archives, and copies. Never mask solely in UI while direct APIs return raw data.

Producers cannot modify/delete history by default. Store admin tasks, retention edits, evidence reads, and history exports need appropriate controls. Full artifacts, approval evidence, and safe events may carry distinct data levels and lifetimes.

Retention must match purpose, risk, and applicable obligations. Never keep all secret-bearing snapshots forever for audits; nor delete source events before usability, archival, or case-hold conditions are met.

## 13. Sample acceptable security requirements set

| ID | Requirement | Risks and evidence |
|---|---|---|
| SCONFIG-01 | Inventories and catalogs cover security-impacting configs and all supported change paths | R1, R5, R8; source/override maps, UI/API/CLI/pipelines, and control planes |
| SCONFIG-02 | Audits separate initiator, executor, approver, and scope from trusted sources | R1, R8; metadata spoofing, delegation, and cross-env/tenant tests |
| SCONFIG-03 | Approvals bind to content, target, expected generation, and duration; changed key conditions trigger re-evaluation | R2; post-approval payload/scope edits and expired approvals |
| SCONFIG-04 | Source commits have consistent durable records; requests/decisions never confused with commits | R3, R7; crash/transaction and operation reconciliation |
| SCONFIG-05 | Diffs and events follow allowlists; secrets, raw requests/blobs, and reusable evidence excluded from routine audits | R4; canaries across all telemetry and export paths |
| SCONFIG-06 | Rollouts track target sets, per-target statuses, convergence budgets, and suitable effectiveness evidence | R3; partial rollouts, cache/reloads, new nodes, and behavior probes |
| SCONFIG-07 | Drift between effective state and baselines detected; actors or before-states never fabricated | R3, R5; overrides, default shifts, lost sources, and runtime observations |
| SCONFIG-08 | Rollbacks are changes with lineage and versions; baselines evaluated against current policies then verified effective | R5, R7; safe rollbacks, stale generation replays, and unconverged targets |
| SCONFIG-09 | Logging/detection edits retain evidence unerasable by those edits; pipelines tested end-to-end | R6; sink/filter/rule changes and synthetic events via independent sources |
| SCONFIG-10 | Break-glass has scope, authority, duration, and reversion/closure outcomes; dependency failures follow risk behavior | R1, R8; expired exceptions, journal errors, and emergency blocks |
| SCONFIG-11 | Read/modify/delete/export rights and retention protect history, artifacts, and evidence per data level | R4, R6; IAM, archives, direct APIs, and store admin actions |
| SCONFIG-12 | Detection/investigation use cases have owners, rules/versions, and timing targets; schema/policy edits have regressions | R3, R5, R8; end-to-end drills, version rollouts, and rollbacks |

Detailed specification example for effectiveness:

```yaml
id: SCONFIG-06
asset: privileged-action-authentication-policy
trigger: A new required-MFA generation is committed
requiredBehavior:
  - Track the approved target set and the effective generation per target
  - Distinguish RECEIVED, LOADED and VERIFIED
  - Keep UNKNOWN targets visible in rollout status
  - Verify the required behavior at the appropriate enforcement boundary
maximumConvergenceSeconds: 120
failureBehavior:
  - Do not claim full completion while required targets are unverified
  - Apply the approved protection for non-converged targets
measurement:
  fullCompletionClaimsWithUnverifiedRequiredTargets: 0
evidence:
  - Runtime projection and controlled behavior test
  - Partial-rollout, restart and new-instance test
owner: identity-platform
```

120 seconds is an example parameter. Templates do not prove feasibility; distribution, verification, and timeout-handling mechanisms must be designed accordingly. An `effectiveGeneration` field lacking trusted provenance also creates no evidence.

## 14. Property-based test matrix

These are test design criteria, not QA results of a specific implementation. Use controlled configs, accounts, and operations in an authorized environment.

| Scenario | Expected outcome |
|---|---|
| Valid change through standard path | Lineage from approval to source commit and effect verification |
| Client spoofs actor, approver, tenant, or environment | Creates no permissions or trusted evidence from self-declared metadata |
| Payload/target modified post-approval | Does not execute outside approval binding |
| ID-valid approval yet expired or mismatched expected generation | Handled per policy without expanding default permissions |
| Schema-valid config weakening controls against policy | Blocked with appropriate event |
| Secret/canary in request, diff, artifact, or exception | Absent from audits/responses/telemetry outside policy |
| Reason/comment contains CR/LF, markup, or excessive length | Forges no events and drops no core events outside contract |
| Commit fails or process crashes around commit | No fake success, no lost mandatory records for committed changes |
| Lost acknowledgment then retry of same operation/event | Creates no extra changes or duplicate counts of same event |
| Two changes compete on same expected generation | No silent overwrites violating version rules |
| Target merely receives/loads artifact without enforcing properly | Never marked VERIFIED solely from download acknowledgment |
| Some targets fail, hold stale cache, or go unreachable | Surfaces partial/unknown, enforces timeout protection, never falsely closes rollout |
| New node or restored-backup node joins post-rollout | Checks generation/policy before serving scoped traffic |
| Environment variable/default/deployment causes override | Divergence detected at appropriate effective config layer |
| Direct edit via console/script outside pipeline | Matching evidence or drift detected; actor never fabricated |
| Rollback to baseline no longer permitted | Never applied mechanically merely because it was previous |
| Permitted rollback where new generation applies old content | Carries rollback lineage, new version, and effectiveness verification |
| Disabling/editing audit sinks, filters, or detection rules | Retains evidence per design; pipeline testable post-change |
| Collector fails while source journal survives or also fails | Behavior follows risk profile; no fail-open or debug leaks |
| Exception expires/extends or closes before config reverts | States distinguished with assigned owners |
| Out-of-scope reader tries reading/exporting artifacts/evidence | Blocked across UI, APIs, and archives |
| Rollout/rollback of audit schema or logging configs | Never silently drops mandatory events/fields or opens raw payloads |

Gather evidence from state sources, journals, collectors, targets, and relevant enforcement points. An HTTP 200 or "updated" line does not prove controls work across the entire scope.

Absence of a canary proves only that test case. Combine schemas, field provenance, instrumentation, and export paths. For effectiveness, tests must observe meaningful behavior or state at boundaries rather than merely asserting an event name.

## 15. Catalog governance and common specification mistakes

Catalogs, key classifications, baselines, approval profiles, rollout policies, and detection rules need owners and versions. Adding feature flags or integrations requires evaluating security impacts and audit paths.

Renaming fields can break investigative queries or detection rules even while events continue ingesting. Rollouts/rollbacks must account for parser, schema, and legacy-data compatibility.

During investigations, preserve history and separate knowns from inferences. Never mutate an old event from `UNKNOWN` to `SUCCESS` without proper history/update-evidence storage; emit a new reconciliation event linked to the prior milestone instead.

Common pitfalls:

- **"Git history is enough audit."** Fails to prove approval authority, deployment, and effective configs.
- **"Control plane returned success means all nodes applied it."** Confuses source commit with enforcement.
- **"Log full before/after for completeness."** Exposes secrets, topologies, or sensitive evidence.
- **"Ticket ID approval is enough."** Fails to bind content, scope, and execution preconditions.
- **"Rollback always returns to a safe state."** Ignores current policies and patched vulnerabilities.
- **"When disabling audits, log one event to that very sink."** Lacks reliable evidence once that write path is disabled.
- **"Break-glass privilege expiration means config reverted."** Confuses edit-privilege expiry with persisting configuration state.
- **"Automation needs no actor."** Loses provenance, rules, and explainability of automated changes.

Strong audit requirements for security configuration changes link authority, approved content, persisted state, and actively running controls. Every completion claim requires matching scope and evidence; every exception, rollback, and logging change must preserve traceability without exposing sensitive configurations.
