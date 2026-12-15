# Administrative action

## 1. Administrative actions must be accountable through to outcome

An administrative action is an activity using administrative capabilities to affect system accounts, privileges, policies, configurations, data, keys, or operability.

In logging and auditing, the goal is not merely recording "admin did X." The system must explain:

- Who initiated and which identity actually executed?
- Which administrative permission was used, within which tenant or resource scope?
- Was the request authenticated, authorized, or approved per policy?
- What did the system intend to change, and what actually changed?
- Is the outcome received, committed, effective, failed, or unknown?
- Is evidence still trustworthy if an administrative account is compromised?

For example, a permission-revocation API returns success after updating the source store. Several enforcement points still hold old permissions in cache. Proper auditing must distinguish "revocation recorded at source" from "everywhere in scope stopped accepting the permission."

OWASP includes user management, privilege changes, use of administrative privileges, and emergency accounts among events to consider logging. A trusted account is no reason to exclude its activity from audits. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#which-events-to-log).

This lesson focuses on turning this traceability need into concrete security requirements with scope, measurement milestones, and verification criteria.

## 2. Identifying administrative actions by actual impact

### 2.1. More than buttons in an admin portal

An operation may be invoked from a UI, CLI, API, worker, operations tool, deployment pipeline, or directly at the platform control plane.

Role names or URLs are insufficient for classification. An endpoint without the word `admin` can still grant permissions, run broad exports, or disable a security control.

Conversely, not every routine action by someone holding an admin role carries the same impact. Classify by actual action and permission context used.

### 2.2. Building a catalog by impact group

| Group | Examples | What must be observed |
| --- | --- | --- |
| Identity and accounts | Create, lock, unlock, change owner | Actor, target, and actual state |
| Authorization | Grant, revoke, change role or scope | Receiving subject, before/after permissions, and effectiveness |
| Security policy | Modify access rules, MFA, or sessions | Version, scope, and authoritative decision |
| Credentials and keys | Create, rotate, retire, or destroy | Reference IDs, state, and affected scope |
| Data | Export, bulk delete, restore | Dataset, progress, and irreversible impact |
| Operations | Change config, deploy, switch regions | Version, environment, and initiating source |
| Logging and auditing | Change collector, retention, log level | Observability changes and independent evidence |
| Emergency access | Activate or use break-glass | Identity, scope, duration, and usage outcomes |

NIST SP 800-53 Rev. 5, control AC-6(9), specifies logging the execution of privileged functions. This is a reference for defining observation goals; applicable scope and parameters still require selection for each concrete system. [NIST SP 800-53 Rev. 5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf).

### 2.3. Four layers that must not be equated

| Layer | Question |
| --- | --- |
| Authentication | Which identity or credential was verified? |
| Authorization | Is the actor permitted to perform this action in this scope? |
| Approval | Is an appropriate approval decision required and present? |
| Audit | Does evidence exist of the steps, execution, and outcome? |

Having a ticket does not create permission. Having permission does not prove approval if policy requires it. Having an audit does not make an unauthorized operation valid.

Not every change needs manual approval. When an operation group is automated per policy, audits must record the corresponding automated basis.

## 3. From threat model to audit requirements

| Threat or flaw | Impact | Requirement target |
| --- | --- | --- |
| Compromised admin credential | Changes privileges or extracts data under valid identity | Log privilege usage and sufficient investigative context |
| Shared accounts | Cannot identify initiating human | Link personal identity to admin sessions or tools |
| Service account hides requester | Shows only a bot altering the system | Preserve initiator, workload, and effective principal chain |
| Caller self-declares `approved=true` | Bypasses workflow | Verify approval from authoritative source |
| Request altered after approval | Executes change differing from approved intent | Bind approval to content, scope, and version |
| Logging success before commit | Audit describes something that never happened | Status per actual milestones and verified data |
| Crash between change and logging | Loses trace of occurred impact | Durable mechanisms and gap reconciliation |
| Remote operation timeout then retry | Duplicate execution or false failure reports | Idempotency, correlation IDs, and unknown status |
| Admin disables logs then acts | Conceals action sequence | Protect audit config and observe from separate trust domain |
| Logging raw secrets or full before/after profiles | Logs become sensitive data stores | Selective changes, references, and read permissions |
| Direct edits to store or control plane | Bypasses application API audits | Inventory all admin paths and evidence sources |
| Rollback deletes operation history | Loss of accountability | Linked compensating or reversal records; never rewrite past |

Good requirements clarify which events emit, who is accountable, what evidence is observable, and what remains outside guarantee scope.

Never use a blanket line "all admin actions are logged" if only the admin UI was inventoried.

## 4. Inventory and trust boundaries

### 4.1. Action catalogs require owners

Each action must describe:

- Normalized business name and impact level.
- Invocation source: UI, API, CLI, job, pipeline, or other paths.
- Actor types and permissions used.
- Affected tenant, resource, or environment.
- Authentication, authorization, and approval conditions if applicable.
- Steps and outcome states requiring audits.
- Sources confirming changes and effectiveness.
- Owners of the action, audits, and reconciliation process.

Update inventories when adding endpoints, tools, or operational procedures. Emergency paths must also appear in the catalog.

### 4.2. Distinguishing evidence sources

Application logs can prove the app issued a command. Target system logs can confirm the command was applied. The two sources require linking relationships and cannot substitute for each other.

Operations in databases or cloud consoles may require platform audits, privileged access gateways, or suitable mechanisms. Never assume application audits see every underlying change.

Root privileges on log-emitting hosts can undermine local log trustworthiness. When higher assurance is needed, define receiving sources, protections, and corresponding trust limits.

### 4.3. "Who executed" may be a chain

In pipelines, code author, launcher, approver, deployment workload, and target privileged principal may all differ.

Do not treat a commit author's name as sole proof that person executed the production operation. Execution-verified metadata linked to actual commands, versions, or artifacts is required.

Identity chains should suffice for accountability without collecting excessive personal data. References still require appropriate authorization and retention.

## 5. Event lifecycle must match operation lifecycle

### 5.1. Defining milestones by action category

| Milestone or outcome | Meaning to prove |
| --- | --- |
| REQUESTED | System received request within defined scope |
| AUTHORIZED | Valid permission decision at checkpoint |
| APPROVED | Valid approval obtained if policy requires |
| STARTED | Side-effect-capable step began |
| COMMITTED_AT_SOURCE | Authoritative source durably persisted change |
| EFFECTIVE_IN_SCOPE | Effectiveness confirmed within declared scope |
| REJECTED | Not executed because preconditions failed |
| FAILED_NO_EFFECT | Sufficient basis confirming zero side effect |
| OUTCOME_UNKNOWN | Cannot yet determine whether side effect occurred |
| PARTIAL | Subset of targets or steps executed |
| COMPENSATED | Compensating or reversing action taken under separate decision |

Not every operation has all milestones. Data exports may need file-creation and delivery milestones rather than looking like a transactional config update.

Select milestones per category rather than forcing every action into one `success` flag.

### 5.2. Privilege change example

~~~mermaid
flowchart LR
    A["Receive request"] --> B["Verify required permission and approval"]
    B --> C["Persist change at source"]
    C --> D["Distribute to enforcement points"]
    D --> E["Confirm effectiveness in scope"]
    B --> F["Deny with reason"]
    C --> G["Error or unknown outcome"]
    D --> H["Pending or partial effectiveness"]
~~~

If only step C completed, events may log `COMMITTED_AT_SOURCE`. Never mark `EFFECTIVE_IN_SCOPE` without evidence for step E.

Permission revocations especially require inspecting places holding stale caches or active sessions.

### 5.3. Timeouts do not prove failure with zero effect

Remote commands may have executed while responses dropped. HTTP timeouts or connection losses are insufficient to record `FAILED_NO_EFFECT`.

Correlation IDs, status-query mechanisms, or reconciliation are needed. While unknown, events must preserve `OUTCOME_UNKNOWN` with an assigned owner.

Blind retries can cause extra side effects. Never re-run a non-idempotent operation merely because the calling system has not yet seen a success log.

### 5.4. Current summary state does not replace history

A current-operation status table may exist to assist support. Updating that table must not erase past events.

Business rollbacks are new operations with actors, bases, and links to original operations. Never edit past success events into failures to make history look simpler.

For bulk actions, record requested, succeeded, failed, and unknown counts per chosen semantics. Summary events should not carry unbounded lists; reference protected manifests instead.

## 6. Identity, permission basis, and approvals

### 6.1. Separating initiator and executor

Useful fields may include:

- Initiator: human or system starting the request.
- Executor: workload or tool executing it.
- Effective principal: identity holding privileges at the impact point.
- Delegation or elevation reference: basis for acting on behalf or elevated privileges.
- Target subject: person or account impacted.

Do not record the privilege recipient as the actor simply because both fields are user IDs.

When using delegated identities, audits must take relationships from verified mechanisms. Caller-supplied headers do not constitute delegation proof.

### 6.2. Record privilege usage, not secrets

Store reference IDs for admin sessions or temporary grants, verified scope, and duration.

Never log session tokens, MFA codes, emergency passwords, private keys, or raw API keys.

A record of strong authentication can reference the auth context without storing auth materials.

### 6.3. Approvals must bind to exact requests

When policy requires approval, define:

- Who holds authority to approve that action type.
- Whether approvers must be independent of requesters per policy.
- Which tenants, resources, fields, and values the approval covers.
- Which request revision was approved.
- When approval expires or requires re-approval.
- Which changes invalidate the approval.

A `ticket_id` string or `approved=true` field does not prove these conditions.

For example, approval to grant read access on 10 objects does not allow granting admin rights on 100 objects. Reusing the same ticket ID does not make two requests equivalent.

### 6.4. Emergency access still leaves traces

Break-glass flows may differ from standard flows, yet require defined scope, permissions, duration, and review processes.

Record both activation and subsequent privilege usage. One line saying "emergency session opened" does not describe every change made during the session.

If skipping prior approval under emergency policy, record exception type and basis. Never mark it as normal prior approval when only post-hoc review occurred.

## 7. Administrative event schema

### 7.1. Information groups to include

| Group | Content |
| --- | --- |
| Identification | Event ID, operation ID, attempt ID, and schema version |
| Time | Event, recording, and ingestion milestones by source |
| Source | Service, instance, channel, and environment |
| Actor | Initiator, executor, and effective principal where present |
| Scope | Tenant, environment, resource, and affected subject |
| Action | Normalized business name and impact category |
| Authorization | Decision, policy, and privilege context |
| Approval | Whether required, reference, and approved version |
| Changes | Summary of permitted fields and values, or references |
| Outcome | Actual milestone, outcome, reason, and impact state |
| Correlation | Related ticket, workflow, deployment, or operation |
| Evidence | Confirmation source and verified scope |

Missing fields need clear states. Never invent a dummy approver just to make every event look uniform.

Action names should describe work like `iam.role_binding.update` or `audit.retention.update`, not merely `POST /admin`.

### 7.2. Example role-binding update

The example below uses synthetic data. It describes source commit; downstream effectiveness still awaits verification.

~~~json
{
  "schema_version": "1",
  "event_type": "admin.action.committed",
  "event_id": "event-demo-01",
  "operation_id": "operation-demo-07",
  "attempt_id": "attempt-demo-02",
  "occurred_at": "2026-11-27T03:00:00.100Z",
  "producer": {
    "service": "iam-admin-service-demo",
    "channel": "ADMIN_API",
    "environment": "TEST"
  },
  "actor": {
    "initiator_ref": "operator-demo-01",
    "executor_ref": "admin-worker-demo-01",
    "effective_principal_ref": "service-principal-demo-03"
  },
  "scope": {
    "tenant_ref": "tenant-demo-a",
    "resource_type": "role_binding",
    "resource_ref": "binding-demo-07",
    "target_subject_ref": "user-demo-24"
  },
  "action": "iam.role_binding.update",
  "authorization": {
    "decision_ref": "decision-demo-09",
    "policy_version": "admin-policy-demo-v5"
  },
  "approval": {
    "required": true,
    "approval_ref": "approval-demo-01",
    "approved_request_version": 4
  },
  "change_summary": {
    "fields": ["role_ref"],
    "before": {"role_ref": "SUPPORT_READER"},
    "after": {"role_ref": "SUPPORT_MANAGER"}
  },
  "result": {
    "phase": "COMMITTED_AT_SOURCE",
    "source_version_before": 12,
    "source_version_after": 13,
    "downstream_effect": "PENDING_VERIFICATION"
  }
}
~~~

Illustrative IDs do not prescribe production algorithms. Real schemas need types, bounds, trusted sources, and uniqueness rules.

Timestamps must follow source contracts. Calling `now()` before a transaction and storing it in an object does not prove the actual commit time.

## 8. Recording sufficient changes without exposing data

### 8.1. Separating requested values from actual values

A caller may request one value while the system rejects, normalizes, or partially applies it.

If recording request summaries, separate them from observed changes. Never use caller payloads as proof of post-change state.

Before-values must bind to the exact version the transaction updated. If a stale-version request is rejected, never record a diff as if it committed.

### 8.2. Before/after is not a snapshot of all data

For secret-free roles or configs, before/after values may belong in authorized audits.

For passwords, credentials, or sensitive personal data, typically record field names, reference IDs, versions, and operation types instead of raw values.

For instance, key-rotation events record key references and versions, not key material. Password-change events need neither raw passwords nor new hashes in routine logs.

Encrypting logs is no reason to copy every secret into them.

### 8.3. Free-form content and admin tools

Reasons, resource names, ticket texts, CLI arguments, or terminal outputs can contain untrusted data and secrets.

Allowlist, bound, serialize safely, and display as data. Strings containing newlines must not forge admin events.

If using session recordings, evaluate what can be captured visually or via output, viewing rights, and retention. Recordings supplement context rather than replacing business events with clear outcomes.

## 9. Consistency between changes and evidence

### 9.1. Two error-prone recording patterns

**Logging success first, then changing:** if the transaction fails, audits assert something that never happened.

**Changing first, then calling a separate logger:** if the process stops in between, the change exists without its event.

Requirements must define commit points, failure models, and assurance mechanisms. "Functions called back-to-back" does not prove atomicity.

### 9.2. Local transactional changes

For updating a role binding in a store with suitable transactional capabilities, the change and an audit work record can be written in the same transaction.

~~~text
Verify permissions, approvals, and applicable versions

Within the same suitable transaction:
    update role binding
    write permitted audit data and forwarding task

Commit:
    both change and audit record are durable per chosen model

Post-commit:
    forward event to audit store
    reconcile using stable IDs
~~~

This is an architectural pattern, not a requirement that every system use a specific technology.

An outbox guarantees only what is written in the same transaction scope. It does not automatically ensure failure or denial audits, since records inside rolled-back transactions may roll back as well.

`REQUESTED`, `REJECTED`, or pre-commit failures need separate write paths and durability rules.

### 9.3. Remote system side effects

Never assume one atomic transaction spans an app database, external API, and audit store.

Needed steps may include:

1. Durably write verified intent alongside operation ID.
2. Send command with idempotency or correlation supported by target.
3. Receive and record outcome from authoritative source.
4. On lost response, preserve `OUTCOME_UNKNOWN`.
5. Query or reconcile by operation ID and target evidence.
6. Append verification results without erasing earlier unknown history.

Seeing the current state match the desired value does not prove this specific operation caused it. Another operation may have intervened. Proving causality requires IDs, versions, or history at the target.

### 9.4. Retries and idempotency

Operation IDs represent logical work. Attempt IDs separate execution tries per contract. Event IDs identify events; transport copies of the same event keep matching IDs.

Callers must not reuse idempotency keys to retrieve another tenant's outcomes or attach new content to old approvals.

Retrying unexecuted side effects must verify permissions, expirations, and approvals remain valid at execution time. Commands sitting long in queues do not keep authority indefinitely.

Querying outcomes of completed operations also requires proper read authorization. Never return sensitive results to anyone merely holding an operation ID.

### 9.5. Multi-step actions and distributed effectiveness

A change may commit at the source store yet remain unapplied across consumers. A bulk operation may succeed on some items and halt.

Use per-item outcomes or verified manifests rather than one overall `success` flag.

If compensating, issue new actions linked to affected items. Never assume operations like exports or key destruction are reversible.

For permission revocation, completion criteria must rely on behavior where permissions are accepted—not just a `revoked` column in a database.

## 10. Pipeline, durability, and audit failures

### 10.1. Defining logging success milestones

Distinct levels include:

- Event created in memory.
- Durably written at source per chosen model.
- Accepted by collector.
- Written to audit store.
- Queryable.
- Processed by detectors or monitors.

A successful send call does not prove later levels succeeded. Contracts, timeouts, retries, and per-milestone evidence are needed.

Measure latency from the right milestone. Late-arriving events cause late alerts even when detectors run fast.

### 10.2. High-risk actions need policies when evidence is missing

In this lesson's illustrative scenario, security privilege changes must not commit if mandatory source evidence cannot be durably written.

Central audit store outages need not halt every change if sources maintain sufficiently durable, bounded journals or outboxes per commitment.

Conversely, if even source evidence recording is unavailable, never continue blindly hoping to reconstruct audits later.

Emergency flows, if governed by different rules, need dedicated designs and bases. Never treat a `break-glass` label as a flag disabling all observation.

### 10.3. Do not promise durability beyond the model

Records in the same database survive app restarts, not total database data loss.

Outboxes also cannot defend against actors authorized to edit both data and outbox. Crossing trust domains lowers risk, yet leaves windows and assumptions requiring disclosure.

Select failure models, loads, outage durations, and recovery levels. Finite buffers cannot absorb infinite backlogs.

When limits are exceeded, block or throttle work per policy and report missing portions accurately. Never quietly degrade mandatory audits via sampling.

### 10.4. Deduplication, reconciliation, and time

A retransmitted event is not a new admin operation. An operation with multiple lifecycle events also must not count as multiple permission changes when reports measure logical changes.

Timestamps need clear origins, versions, and causal relationships. Sorting purely by receipt time cannot reconstruct the order of privilege grants, usage, and revocations.

Reconciliation should detect operations missing next milestones, events mismatching sources, and collector gaps. Unknown states need owners rather than being ignored because dashboards show no red errors.

## 11. Protecting audits from admin privileges and using them for monitoring

### 11.1. Separating permissions by domain and duty

Application admin privileges do not inherently include deleting audit history.

Writers may append without editing old events. Investigators may read without altering retention or collectors. Log-store operations also require separate controls and audits.

Role separation must reflect actual infrastructure capabilities. If a root account still controls all domains, explicitly document that limit rather than claiming admins can never alter logs.

### 11.2. Changing logging is a sensitive administrative action

Altering collectors, retention, log levels, read rights, or routing can blind subsequent operations.

Record config changes and maintain observation not solely dependent on the very path just disabled. Control-plane journals, cross-domain receipt confirmations, or missing-heartbeat monitors may be needed.

Never let a "reduce debug logs" permission toggle off mandatory audit events.

If auditing reads or edits of audits, prevent infinite loops. Design must clearly separate event groups and monitored admin paths.

### 11.3. Integrity, identity, and truth are separate goals

Append-restricted mechanisms, signatures, or verification chains help detect some tampering and verify origins.

They do not prove every event was created, nor that the human behind a credential was not compromised.

Audits can confirm an operation under a system-recognized identity. Concluding physical human presence or intent requires additional appropriate evidence.

Never treat plain checksums as defending against actors authorized to alter both content and checksum.

### 11.4. Useful monitoring patterns

Risk-based patterns to consider include:

- Creating or granting additional admin privileges.
- Actor modifying own privileges or expanding scope unexpectedly.
- Activating and using emergency privileges.
- Altering logging followed by privileged operations.
- Large exports shortly after receiving new permissions.
- Multiple operations across tenants outside routine duties.
- Operations stuck in UNKNOWN or PARTIAL past task-type thresholds.
- Actual outcomes diverging from approved content.

Not every pattern proves an attack. Automated pipelines or valid operational waves can generate bursts of changes.

Rules require inputs, thresholds, scopes, owners, and false-positive handling. Alerts do not authorize automatically reverting all changes or locking the entire system.

### 11.5. Privacy and retention

Operator IDs, job histories, source addresses, and data references can be sensitive. Purpose, read rights, and retention limits are needed.

Audit exports, buffers, backups, and investigative evidence are also managed copies.

Retaining history per policy does not mean keeping every payload or secret forever. End-of-lifecycle edits or destruction require separate preconditions rather than disguising as unauthorized log cleanups.

## 12. Measurable requirements set for the illustrative scenario

### 12.1. Scope and assumptions

Assume a multi-tenant platform with three action groups: updating role bindings, locking accounts, and permitted audit config edits. Inventoried paths include APIs, CLIs calling admin services, and executing workers.

For local updates, changes and commit evidence require durability within suitable transactions. For remote effects, durable intent, operation IDs, and reconciliation procedures are required.

Illustrative choices:

- Never commit security changes when mandatory source evidence cannot be durably written per chosen model.
- When pipelines are healthy, events queryable in the audit store within 30 seconds of defined event milestone.
- Producer scope tolerates up to 100 events/second across a 15-minute central store outage, with events up to 4 KiB.
- Short operations in the example stuck in UNKNOWN or missing next milestones past 120 seconds must be detected and alerted within 60 seconds once monitor preconditions are met.
- Break-glass activation and collector routing changes require alerts per sample policy.

Thresholds are educational assumptions, not universal limits. Capacity must account for actual distribution, metadata, journals, retries, and tolerated failures.

Do not apply the 120-second threshold to long jobs like large restores without separate specifications.

### 12.2. Requirements and acceptance criteria matrix

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| AA-01 | Every inventoried admin action has audit emission paths and owners | In-scope APIs, CLIs, workers, and emergency paths have verification cases; not just UI clicks |
| AA-02 | Audits accurately link initiator, executor, effective principal, and affected subject | Workloads never mask known initiators; callers cannot spoof actor or tenant via payloads |
| AA-03 | Required permissions and approvals verified and bound to exact content and versions | Requests altered post-approval or using wrong-scope approvals rejected with accurate reason events |
| AA-04 | Outcomes reflect actual milestones, separating commit, effectiveness, partial, and unknown | HTTP acceptance creates no effectiveness event; remote timeouts never auto-become `FAILED_NO_EFFECT` |
| AA-05 | Security changes never commit if mandatory evidence cannot be durably written | Simulated outbox or journal write errors leave no non-compliant changes; no pre-commit success reports |
| AA-06 | Retries and duplicate deliveries never double side effects or logical action counts | Identical events deduped per contract; distinct operations, attempts, and phases never wrongly merged |
| AA-07 | Changes recorded from actual state with bounded data | Before/after bound to exact versions; secrets, raw credentials, and sensitive contents kept out of routine logs |
| AA-08 | When pipeline is healthy, events queryable within 30 seconds | Measured from valid source milestone to store queryability, accounting for clock bounds; not just collector ACK |
| AA-09 | Within defined load and outage, mandatory evidence retained and forwarded post-recovery | In-model restarts lose zero events; backlogs, copies, and outcomes reconciled |
| AA-10 | Application admin actors cannot delete audits or disable mandatory audits via routine configs | Test history edits, retention shifts, and event toggles; sensitive actions leave trails in appropriate domain |
| AA-11 | UNKNOWN or PARTIAL operations have owners, reconciliation rules, and action-type alerts | Lost-response cases preserve indeterminate state; exceeding sample limits alerts without blind non-idempotent retries |
| AA-12 | Audit data, copies, and access paths have permissions, purposes, and retention | Read/export permissions scoped; lifecycles and holds tested without creating unbounded payload stores |

AA-05 does not mean every API must block on the central audit store. It requires sufficiently durable evidence per chosen architecture prior to or atomically with protected side effects.

AA-09 must not claim compliance beyond tested failure scopes. Losing both data source and evidence in the same domain must be reported as a boundary limit rather than extrapolated from app-restart survival.

## 13. Traceable specification example and completeness measurement

### 13.1. AA-05 specification

~~~yaml
requirement_id: AA-05
risk_id: TH-ADMIN-AUDIT-04
risk: Privilege changes occurred without leaving required administrative evidence
scope:
  - Updating role bindings at authoritative source
  - Inventoried API, CLI, and worker paths
required_behavior:
  - Verify actor, tenant, permissions, and active approvals
  - Persist change and commit evidence via chosen consistency mechanism
  - Never report COMMITTED before commit basis exists
  - Preserve relationships across operation, attempt, and event
local_transaction_case:
  - Change and audit work share durability in suitable transaction
  - Rollbacks leave no changes reported as successful
remote_case:
  - Durably record intent before side effect
  - Use correlation IDs or idempotency per target capabilities
  - Lost response leads to OUTCOME_UNKNOWN and reconciliation
failure_behavior:
  - Do not proceed with changes over paths lacking mandatory evidence
  - Do not promote indeterminate status to success or no-effect
verification:
  - Terminate processes at pre- and post-commit points
  - Inject mandatory-evidence write failures
  - Drop target responses after target executed
  - Retries and reconciliation cause no out-of-policy duplicate effects
evidence:
  - Source state and versions
  - Lifecycle events with correlation IDs
  - Reconciliation results and failure-model limits
owner: IAM team, admin app team, and audit platform team
~~~

This is illustrative requirement content, not deployment config. Bind each path to concrete components, durability models, and evidence sources.

### 13.2. Completeness across required milestones

In test suites, define set E of `(operation_id, required_phase)` pairs expected per scenario.

~~~text
E = required (operation_id, required_phase) pairs
V = pairs in E with valid, properly contextualized events

coverage = |V| / |E|
~~~

Not every operation needs `EFFECTIVE_IN_SCOPE`. Denied operations need denial events; committed operations need commit milestones and subsequent milestones per contract.

A thousand copies of `REQUESTED` cannot compensate for a missing commit event. Nor should `FAILED_NO_EFFECT` be demanded when true evidence requires `OUTCOME_UNKNOWN`.

Valid events must match actor, target, versions, approvals, and actual states. Sufficient counts with wrong content still fail accountability requirements.

### 13.3. Separating completeness from business truth

Having enough events does not prove an operation was authorized or produced the right outcome. Reconcile decisions, data sources, and enforcement points.

Conversely, a correct final state does not prove complete auditing. A change may have been reverted, yet history of both change and reversal is still required.

In production, counters and sequences aid reconciliation with trust limits. Never declare 100% completeness merely because two counters from the same compromised process still match.

## 14. Risk-based verification design

### 14.1. Identity and approval binding

Use synthetic operators, workloads, tenants, and resources in verification scope.

Test:

- Authorized actors, unauthorized actors, and wrong-tenant actors.
- Initiator differing from executor.
- Caller spoofing actor, approver, or `approval_ref`.
- Valid matching approvals and expired approvals.
- Changing target, permission type, or item count post-approval.
- Long-queued jobs whose permission or approval conditions changed.
- Valid automated flows requiring no human approver per policy.

Reconcile both enforcement and audits. Denial events are insufficient if changes still executed.

When requiring human independence, two distinct account IDs alone do not prove two distinct individuals. Identification and verification rules must fit chosen policies.

### 14.2. Outcomes, commits, and effectiveness

Test pre-commit errors, rollbacks, successful commits, and post-commit response losses.

Cases where the source changed yet consumers have not updated must reflect pending states rather than claiming scope-wide effectiveness.

For revocations, test checkpoints with credentials or sessions otherwise valid. Denials caused by self-expired credentials do not prove revocation propagated.

For remote operations, simulate target execution followed by lost responses. Systems must retain unknown status until suitable evidence arrives, without uncontrolled command retries.

### 14.3. Crashes, retries, and bulk actions

Kill or fault at defined design points: pre-effect, post-data-write, pre-event-emit, post-event-receipt, and pre-ack.

Reconcile events, source data, and actual post-recovery outcomes. Verify exact limits of transaction or journal mechanisms.

Resend identical events to test deduplication, while also creating valid new attempts or phases to prove they are not wrongly merged.

For bulk actions, create partial-success, partial-failure, and partial-unknown cases. Manifests, counts, and overall statuses must align without a single `success` flag masking differences.

### 14.4. Sensitive data and log injection

Inject synthetic secrets into high-risk fields like arguments, reasons, queries, or tool outputs.

Inspect application logs, outboxes, collectors, error quarantines, and exports. Final-store filters do not protect copies leaked earlier.

Test newlines, delimiters, and JSON- or HTML-like strings. Never forge events or execute content when viewed.

Never use real credentials or personal data as test samples.

### 14.5. Audit modification permissions and bypass paths

Use application admin identities to attempt editing old events, deleting history, shifting retention, or disabling mandatory events.

Check CLIs, workers, platform operations, and direct tools per inventory. If a path is unobserved, document limits and remediate rather than treating missing events as zero activity.

For collector or audit config changes, verify evidence and suitable detection signals fire even when that very pipeline stops delivering.

Verification must stay within authorized scope without impacting production systems or other tenants to prove bypasses.

### 14.6. Alerting and unknown handling

Generate synthetic events for emergency activations, logging config edits, and operations staying `UNKNOWN` past task-type thresholds.

Measure both store arrival time and detector alert time. Never conflate alert receipt time with operation occurrence time.

Test duplicates and late events to prevent duplicate alerts. Add benign workflows to evaluate noise and review procedures.

Alerts need operation IDs, scope, and evidence references—not full secrets or payloads.

## 15. Operations and specification patterns needing correction

### 15.1. Metrics to monitor

Observe:

- Action, admin channel, and environment coverage.
- Operations missing milestones, UNKNOWN/PARTIAL outcomes, and maximum age.
- Latency from source to audit store.
- Backlogs, durable-write failures, schema-error events, and gaps.
- Divergence between source changes and downstream effectiveness.
- Emergency privileges, logging edits, and out-of-scope config changes.
- Read/export permission posture and audit copy lifecycles.

When committing to maximum bounds, averages or p95 do not prove all cases comply.

Never use HTTP 200 counts, log line counts, or sent message counts as the sole proxy for fully evidenced operations.

A seemingly valid change still warrants investigation in unusual contexts. A high-severity event also does not prove malicious operator intent.

### 15.2. Requirement statements prone to misunderstanding

| Insufficient phrasing | Problem | Clarification needed |
| --- | --- | --- |
| All admin actions are logged | Unclear which actions and paths | Inventory by impact, channel, and owner |
| Admin logged in, no further logging needed | Misses privilege usage | Events per action and outcome |
| Having a ticket means authorized | Tickets prove neither permission nor approval | Verify basis and bind content |
| Caller sending `approved=true` suffices | Spoofable or reusable | Authoritative approval source and version |
| API success means change effective | May only mean command accepted or source committed | Separate receipt, commit, and effectiveness |
| Timeout means zero side effect | Command may have run at target | UNKNOWN, correlation IDs, and reconciliation |
| Log full before/after for debugging | Exposes data and secrets | Selective diffs and suitable references |
| Calling logger after update suffices | Crash gaps | Consistency mechanisms and failure models |
| Event ID equals operation ID | Loses multiple phases or attempts | Distinguish identifier types |
| On rollback, delete old logs | Rewrites history | Linked compensating/reversal events |
| App admins also manage all audits | Can conceal actions | Separate duties and appropriate trust domains |
| Signature proves real human did it | Credentials or producers may be compromised | Clarify provenance, integrity, and attribution limits |

An administrative action audit specification must connect identity chains, execution bases, actual changes, and confirmed effectiveness levels. When milestones and evidence are clearly defined, organizations can account for administrative operations rather than merely storing a history of success notices.
