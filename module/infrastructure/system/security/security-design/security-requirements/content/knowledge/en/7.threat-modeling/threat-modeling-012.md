# Updating Threat Models on Design Changes

## 1. Why Design Changes Alter Threat Models

A **threat model** describes a system's assets, actors, data flows, trust boundaries, assumptions, harm scenarios, and treatments within a defined scope. Model conclusions are meaningful only for the design and conditions they describe.

When design shifts, harm paths can change even if business goals stay identical. A report-export feature that previously queried data and returned it synchronously via an API might move to a background worker writing files to storage and returning a download link. The feature is still "export report," yet it introduces service identities, job messages, data copies, waiting windows, and new delivery routes.

Therefore, updating a threat model is not merely adding another box to a diagram. Determine:

- Which assets, privileges, and actor capabilities change?
- Which controls are added, relocated, weakened, or removed?
- Which old assumptions and scenarios stay valid, reopen, or retire?
- Which requirements and test criteria must change?
- How much of the new design does past evidence still cover?
- During transitions and rollbacks, which states actually run in production?

The output must help teams turn design changes into concrete, measurable, verifiable security requirements. A new model matching intended architecture yet diverging from running configs still leaves gaps in risk decisions.

## 2. Changes That Must Trigger Review

Do not rely solely on lines of code changed or UI impact. A small tweak to file delivery can bypass a crucial authorization check.

| Change Type | Impact Questions to Ask |
|---|---|
| Adding APIs, webhooks, or integrations | Who can reach them, which data is untrusted, where are origin and permissions verified? |
| Changing authentication or credential re-issuance | How do trust sources, verification strength, sessions, and recovery paths shift? |
| Changing roles, delegation, or tenancy models | Which privileges expand, which boundaries are added or bypassable? |
| Moving sync to async processing | Can permissions change while queued; how do messages and workers preserve scope? |
| Adding stores, caches, indexes, or exports | Are there new copies, read rights, retention windows, or exposure paths? |
| Changing file distribution | Do direct paths or bearer links bypass current policies? |
| Collecting new data or finer granularity | Do sensitivity, linkability, and disclosure impact increase? |
| Changing service identities, privileges, or infra configs | How far does blast radius reach if a component is compromised? |
| Changing providers or processing locations | Do control authority, dependencies, data recipients, and evidence change? |
| Changing logging, monitoring, or recovery | Is detection, traceability, or restoring accurate permission state lost? |
| Increasing scale or volume | Can the same flaw cause wider impact or exhaust resources? |
| Fixing bugs or post-incident changes | Which assumptions failed; do fixes open new routes or merely shift flaws elsewhere? |

Config, permission, and feature-flag changes can also alter security design without touching app code. For instance, flipping a file-store permission from private to broad read changes actual access paths.

## 3. Establishing Design Baselines and Assessment Scope

### 3.1. Distinguishing Current, Target, and Transitional States

Before updating, identify which version, config, and active feature set the old model describes. Then separate three states:

1. **Current:** design and controls actually running today, with existing evidence.
2. **Target:** intended design after changes complete.
3. **Transitional:** temporary states where old and new versions coexist, data migrates, or old jobs finish.

Never use planned controls from the target state to lower current risk. Also never model only the start and end states and assume the transition between them is safe.

### 3.2. Recording Invariants That Must Always Hold

Express security invariants independently of implementation details. Examples:

- Users read resources strictly per verified permissions and tenant scope.
- Caller-controlled messages or references never self-grant worker privileges.
- Privileged actions require matching identity, authorization, and evidence.
- Data never enters logs or copies outside approved purposes.
- Recovery never revives revoked permissions or delegations.

Keeping invariants explicit lets teams judge whether moving a check from an API to another service preserves the same goal.

Wanting to change an invariant—such as shifting from live permission checks to time-limited bearer download links—is a security policy change. Assess consequences and authority rather than labeling it a technical optimization.

### 3.3. Scoping by Dependency Paths

Changing one point often ripples elsewhere. Altering a tenant field in jobs can affect creation APIs, queues, workers, queries, result metadata, downloads, logs, and data deletion.

Scope must cover modified areas plus components reachable via data, privileges, or state. You do not need to rebuild the whole model if unchanged parts provably keep invariants intact; conversely, never inspect only the edited code file while missing integration points.

## 4. Structured Impact Analysis of Changes

### 4.1. Building a Before–After Table

| Assessment Dimension | Before Change | After Change | Impacts to Verify |
|---|---|---|---|
| Assets and data | Which content, which copies? | New fields, copies, or linkability? | Classification, read scope, retention, deletion |
| Principals and identities | Who calls, who executes? | New services, partners, or roles? | Provisioning, privileges, revocation, accountability |
| Flows and interfaces | Where do requests go? | Queues, direct URLs, or side channels? | Origin checks, integrity, confidentiality, limits |
| Trust boundaries | Where does trust basis shift? | Are checkpoints moved or removed? | Do controls still cover harm paths? |
| State and timing | When are permissions checked, expired, canceled? | Waiting windows, retries, or mixed versions? | Replays, races, and changing permissions |
| Operations and recovery | How do logs, alerts, and backups work? | New dependencies or state sources? | Detection, reconciliation, restoring accurate data and rights |

Keep change descriptions specific enough for others to verify. Saying "security unchanged" does not substitute for showing why checkpoints, data scopes, and assumptions hold.

### 4.2. Reviewing Assumptions and Actor Capabilities

A change can break old assumptions. Examples:

- Previously only the API read storage; now browsers hold direct links.
- Previously permission checks and execution happened together; now workers run minutes later.
- Previously export files were not persisted; now data outlives requests.
- Previously one identity read one data domain; now a shared service reads across tenants.

For each assumption, mark still valid, changed, or needing verification. Check whether actors gain new entry points, privileges, or replay opportunities. Unknowns must never count as active controls.

### 4.3. Handling Old and New Scenarios

| Scenario Status | How to Update |
|---|---|
| Still applies, control unchanged | Keep links and note what evidence still covers |
| Still applies, control relocated | Re-evaluate preconditions, privileges, and evidence at new point |
| Previously mitigated, assumption invalidated | Reopen for assessment; never keep passing status solely on old history |
| Arises from new component or flow | Create new scenario and requirements with owner |
| Duplicates an existing harm path | Link or merge with rationale, avoiding double-counting risk |
| No longer applicable | Record retirement conditions and evidence old paths are truly gone |

Do not erase old scenario history just to tidy the model. Knowing why a control existed becomes vital during rollbacks or legacy support.

## 5. Update Workflow from Proposal to Operations

1. **Identify change:** record goal, scope, owner, current baseline, and target design.
2. **Analyze impact:** update assets, flows, privileges, boundaries, states, and assumptions.
3. **Review threats:** walk modified parts and touchpoints, covering transitions, faults, and rollbacks.
4. **Update requirements:** preserve invariants; revise or add mandatory behaviors, thresholds, fault rules, and acceptance criteria.
5. **Select evidence:** define tests, configs, drills, and assessment depth matching risk.
6. **Decide before opening exposure:** confirm mandatory conditions, evidence, and residual risk per authority.
7. **Verify post-deployment:** inspect actual deployed design, feature flags, service rights, and active routes.
8. **Close transition with evidence:** clean up old data and jobs; archive decision history and re-review triggers.

This workflow scales light or deep per impact. Keep traceability from change to scenarios, requirements, and evidence rather than treating doc updates as bureaucracy detached from design.

## 6. Example: Moving Report Exports to Background Processing

### 6.1. Current Design

In a multi-tenant system, users call an export API. The API authenticates, authorizes, queries scoped data, and returns content synchronously. No export file persists independently post-request in this illustrative design.

```mermaid
flowchart LR
    U[User] -->|Export request| A[Auth and authorization API]
    A -->|Scoped query| D[(Report data)]
    D --> A
    A -->|Authorized content| U
    A --> L[(Audit events)]
```

An existing project requirement states: post-revocation, subsequent downloads or exports must stop being accepted within 60 seconds across managed enforcement points. This threshold is an example choice, not a universal value.

### 6.2. Proposed Change

To reduce wait times, the team proposes queuing background jobs, saving outputs in a separate store, and issuing bearer download links valid for 15 minutes.

```mermaid
flowchart LR
    U[User] -->|Create job| A[API]
    A --> Q[(Queue)]
    Q --> W[Report export worker]
    W --> D[(Report data)]
    W --> O[(Result store)]
    A -->|Bearer download link| U
    U -->|Direct download via link| O
    A --> L[(Audit store)]
    W --> L
```

Suppose the link stays valid until expiry without re-checking app permissions or supporting early revocation. A revoked user could keep downloading for the rest of the 15 minutes. The new design breaks the existing 60-second revocation requirement.

This is not merely tuning a timeout parameter. Authority shifted from sessions and API decisions to possessing a link. The model must state what link holders can do, shareability, verification points, and revocation.

Options include keeping downloads routed through existing app permission checkpoints, adopting a delivery mechanism supporting compliant checks and revocation, or requesting formal policy updates via governance. Shortening link lifetimes works only if issuance, caching, expiration, and revocation latency truly fit within bounds—never conclude from config names alone.

### 6.3. Target Design Selected in the Example

Suppose the team keeps the current revocation requirement and returns result references to users. Downloads remain behind application authorization checkpoints; the result store exposes no independent public read route.

```mermaid
flowchart LR
    U[User] -->|Create job or download by ref| A[Live-permission-checking API]
    A -->|Server-set delegation scope| Q[(Queue)]
    Q --> W[Scoped worker]
    W -->|Tenant-exact query| D[(Report data)]
    W -->|Scoped file and metadata| O[(Private result store)]
    A -->|Read after permission and state check| O
    A -->|Authorized content| U
    A --> L[(Audit store)]
    W --> L
```

This diagram still needs evidence of storage permissions, runtime code, caches, and revocation effectiveness. Changing arrows does not prove old direct download paths vanished or all service replicas run new policy.

### 6.4. New Assets and States

The model must add worker identity, message contracts, job–initiator–tenant bindings, output contents, metadata, and retention rules. Also define states such as queued, running, completed, failed, canceled, expired, and unservable.

Initiator permissions can change across these states. Jobs may retry or resume after restarts. Therefore, creation-time permissions cannot stand indefinitely for later steps.

## 7. Updating Threat Lists and Traceability Chains

| Scenario | Status vs. Old Model | Updates Required | Related Requirements |
|---|---|---|---|
| Job tenant or reference tampered | New | Job origin, integrity, worker privileges | CH-01, CH-02 |
| Permissions change while queued | New or expanded | Re-check timing, cancellation, download rights | CH-03, CH-04 |
| Bearer link usable post-revocation | Old assumption broken | Delivery path and revocation latency budget | CH-04, CH-05 |
| Output file or metadata leaks out of scope | New | Ownership binding, storage rights, access and retention bounds | CH-02, CH-05, CH-06 |
| Queue, retries, or outputs exhaust resources | New | Job limits, runtime, storage caps, limit behavior | CH-08 |
| Unable to link request, worker, and download | Old control needs adjustment | Event IDs, correlation IDs, initiator and executor identities | CH-07 |
| Legacy-version messages lack scope fields | Appears only in transition | Compatibility, origin verification, handling under-specified payloads | CH-09 |
| Rollback revives old routes or permission states | Appears only in transition ops | Halt plans, handling jobs, outputs, policy restoration | CH-10, CH-11 |

One scenario may touch spoofing, tampering, disclosure, or privilege escalation. Track harm paths and consequences without double-counting the same event merely because multiple labels apply.

When checkpoints move, keeping old requirement IDs or minting new ones depends on project conventions. Maintain clear history of text, rationale, and evidence; never silently change a requirement's meaning under the same ID.

## 8. Derived Security Requirements for the New Design

Durations and limits below are **illustrative values of a hypothetical project**, needing approval per impact and capacity.

| ID | Requirement | Acceptance Criteria |
|---|---|---|
| CH-01 | Jobs must come from authorized sources with server-established scope from verified context; workers never use self-asserted fields to expand rights. | Test wrong-origin messages, swapped tenants, principals, or refs; zero outputs outside delegated scope. |
| CH-02 | Workers hold only permissions needed to read data and write outputs for approved flows; metadata must bind exact job, tenant, and matching content version. | Audit live rights, attempt out-of-purpose admin ops, tamper with metadata bindings, and replay stale results across versions. |
| CH-03 | Active permissions must be checked at job start and every download; if permissions cannot be determined, deny or hold per error contract. | Revoke while queued, alter scope pre-download, and fault auth dependencies; never default-allow or return unauthorized content. |
| CH-04 | Subsequent downloads and exports under revoked rights must stop being accepted within 60 seconds across all managed enforcement points, including legacy paths and caches. | Test multiple service replicas, old refs, and cache states post-revocation; zero checkpoints accept past the bound. |
| CH-05 | Storage and delivery paths must not let outsiders download outputs using references or bearer links independent of chosen policy; download API verifies principal, object, and state. | Test storage URLs, legacy paths, other accounts, and other tenants; knowing a result ID never suffices to download. |
| CH-06 | Results remain servable for 2 hours after completion; post-expiry, block downloads and remove from active storage within 15 minutes across managed copies. | Create results at boundary timestamps, inspect API, store, indexes, and live copies; separate access block time from deletion time. |
| CH-07 | Events must link job creation, execution, and downloads via trusted references; separate initiator from executor without logging credentials or plaintext reports. | Reconcile valid, denied, retry, and error ops; trace cleanly without secrets in operational outputs. |
| CH-08 | New flow caps active jobs at 2 per tenant and 20 system-wide, max 60 seconds per execution, and max 3 executions per job including initial try. | Test boundaries, repeated errors, worker restarts, and multiple tenants; limits hold without infinite retries or dropped checks. |
| CH-09 | Old or incomplete messages process only when trusted scope can be established per transition contract; never assign a default tenant to proceed. | Inject legacy, incomplete, or conflicting messages in test; tasks convert with checks or reject with reason, never running over-privileged. |
| CH-10 | Recovery must re-apply revocations, job cancellations, and result expirations effective post-backup before serving affected resources. | Restore old backup with once-valid rights and results; neither revoked access nor expired files return to service. |
| CH-11 | Halt or rollback plans must cover new intake, queued/running jobs, generated results, download paths, and data compatibility; toggling feature flags off does not automatically revoke existing access. | Drill rollbacks across each state, inspect remaining routes and data; no route bypasses retained invariants. |

CH-03 sets re-check points, while policy must state whether in-flight jobs cancel, finish yet block download, or follow another rule when privileges change. Decisions must align with CH-04 and related goals rather than leaving workers to improvise.

CH-06 does not promise retracting already-downloaded user files or unmanaged copies. Backup retention and restoration rules require separate specs linked to CH-10.

CH-08 separates single-execution time from full job lifecycle. Specify max queue wait, result retention, or total resource budgets if needed rather than assuming per-attempt caps suffice.

### 8.1. Example Traceability Chain for Revocation Requirements

```text
Change: synchronous payload return → background file generation and new download route.
Asset: report data and live download rights.
Affected assumption: all downloads pass through current permission checks.
Scenario: revoked user still downloads via valid independent route.
Risk: continued data exposure after revocation decision.
Requirements: CH-03, CH-04, CH-05.
Chosen design: download through permission-enforcing API; storage opens no independent read path.
Evidence: changed-permission tests, legacy paths, multiple replicas, caches, and storage config.
Residual remainder: data already downloaded or copied prior to revocation.
```

This chain shows evaluators why altering the download path demands re-verification even if role-check code in the job-creation API stayed untouched.

## 9. Modeling Transitions and Rollbacks

### 9.1. When Old and New Versions Run Side-by-Side

During rolling deployments, users might hit old APIs feeding new workers, or new APIs producing messages consumed by old workers. Include these combinations in the transition model whenever feasible.

| Combination or State | Verification Question |
|---|---|
| Old API with new worker | Is there enough trusted info to establish principal and scope? |
| New API with old worker | Does the worker ignore new control fields or misread the contract? |
| Stale jobs remaining in queue | Are initiator privileges and lifetimes still valid? |
| Results from mixed versions coexisting | Are downloads, expirations, deletions, and metadata handled consistently? |
| Old download routes still routed | Do they bypass new checks or active revocations? |
| Caches behind on updates | Does real propagation lag fit within bounds? |

Actors target the weakest active path. Never evaluate transition designs solely by the strongest control in the new version.

Incomplete messages must never gain broad scope or default tenants for compatibility. Convert via verified server data, segregate queues by contract, or drain and recreate jobs cleanly. Solutions need provenance and permission evidence.

### 9.2. Disabling Feature Flags Does Not Erase Created State

A flag might only hide UI or reject new requests. Queued jobs, workers, issued URLs, files, and copies may persist.

Shutdown plans must define effects at every point: intake, execution, writes, downloads, and cleanup. For each state, specify whether to allow completion, cancel, quarantine, block serving, or delete per approved rules.

Never assume all post-shutdown data deletes immediately. Investigation evidence or states may require retention in restricted stores. Separate halting service, preserving investigations, and deleting data, with clear rights and lifetimes.

### 9.3. Rollback Is Also a Design Change

Rolling back code does not automatically roll back schemas, service permissions, files, sessions, or queue states. Older versions might misread new data or reopen paths closed for security requirements.

Determine beforehand:

- Which state is a valid rollback target still meeting current security invariants?
- How will running or completed jobs be handled?
- Which configs and privileges must change alongside code, and in what order?
- Must new checks stay active while reverting part of the old behavior?
- How will data, logs, and revocations reconcile post-rollback?
- If no safe rollback exists, what is the controlled hold, halt, or roll-forward plan?

Never roll back to a version with confirmed flaws without mitigations meeting mandatory conditions. Model history explains why an old path became unsuitable instead of trusting old code merely because it once ran.

## 10. Updating Evidence and Verification Plans

### 10.1. Determining Which Evidence Remains Valid

Tie evidence to version, configuration, assumptions, and tested scope. On design changes, classify as follows:

| Evidence Status | Handling |
|---|---|
| Still matches scope and conditions | Retain reference, document why unaffected |
| Covers only part | Retain useful portion and add exact new touchpoints or paths |
| Depends on changed assumptions | Require re-verification before using in conclusions |
| Belongs to retired components | Archive historically; never cite for replacement components |
| Missing for new design | Log gap, owner, and criteria needed before opening affected scope |

For instance, API job-creation auth tests may stay valid yet fail to cover message provenance, worker privileges, and result downloads. Old load tests do not prove new storage configs block direct reads.

Do not rerun every test blindly on small edits. Choose based on dependencies, uncertainty, and impact. Where non-impact lacks proof, document explicitly rather than skipping solely because a component's code did not change.

### 10.2. Verification Matrix for the Example Change

| Verification Group | Focus Cases | Evidence to Gather |
|---|---|---|
| Valid functionality | Authorized user creates, runs, and downloads right report | Exact content and scope across each stage |
| Negative authorization | Swap accounts, tenants, jobs, results, and owners | Zero out-of-scope content or side effects |
| Changing permissions | Revoke pre-run, pre-download, and with caching | Actual enforcement timing, not just admin UI state |
| Integrity | Wrong-source messages, tampered refs, stale results | Rejected or scoped properly, zero corrupted bindings |
| Compatibility | Supported API, message, and worker combinations | No default-allow compatibility fallbacks |
| Dependency faults | Auth, store, queue, or event-write errors | Failure behavior follows contract without dropping controls |
| Resources | Job floods, timeouts, retries, full storage | Limits and load shedding at chosen measurement points |
| Data persistence | Access expiry, active-store deletion, backups | Exact timestamps, privileges, and handled copy scope |
| Transition and rollback | Halting while queued, running, finished, and old routes | Remaining routes preserve security invariants |
| Recovery | Restoring backup predating revocation or expiry | Re-applied current decisions prior to serving |

Tests must inspect stored state and payloads, not just error codes. Returning an error after creating a wrong-tenant file remains a violation. Compare actual service identities and live configs, since accurate models do not guarantee accurate deployment permissions.

### 10.3. Setting Gates Before Opening Features

For high-impact areas, define mandatory conditions, evidence, and approvers before opening corresponding exposure. Merging code behind restricted flags does not mean permission to serve real data across all paths.

Independent reviews, adversarial tests, or fault drills may be required by risk. Keep scope explicit: who reviews, which version and config, and which gaps remain.

When evidence is missing, proceed with independent tasks, mock-data tests, or approved narrow scope. Never assume low risk merely because a new design has seen no incidents.

## 11. Recording Change History and Live State

An update record should let others see which model describes the running system, which is proposed, and which scenarios need re-verification.

Example record content (not a live config or approval):

```yaml
change_id: CHANGE-REPORT-ASYNC-01
status: proposed
current_model_revision: model-r4
target_model_revision: model-r5-proposed
scope:
  - report_export_creation
  - job_execution
  - result_storage_and_download
  - retirement_and_rollback_paths
security_conditions_retained:
  - tenant_isolation
  - permission_revocation_within_60_seconds
  - no_uncontrolled_result_download
changed_assumptions:
  - export_result_now_persists_after_request
  - requester_permissions_may_change_before_execution
  - worker_introduces_a_separate_service_identity
required_evidence:
  - scoped_job_authorization_tests
  - permission_change_and_download_tests
  - deployed_storage_and_service_permissions_review
  - mixed_version_and_rollback_exercise
decision_state: evidence_and_authorized_review_required
owners:
  design: reporting_architecture_owner
  implementation: reporting_team
  operations: platform_operations
  risk: product_risk_owner
```

IDs and revisions illustrate documentation only. They do not assert matching records or outcomes exist in any real system.

Upon rollout, link live releases and configs to the right model. If part is open while another remains in transition, reflect mixed status instead of marking everything complete.

Transition completion criteria can include zero old versions serving, old jobs handled per plan, legacy routes closed, remaining outputs and backups governed by clear policies, new evidence gathered, and residual risks decided. Ground each criterion in justified observations or checks.

## 12. Assigning Responsibilities and Keeping Effort Proportionate

Product or business owners define acceptable goals and consequences. Designers and developers clarify flows, privileges, contracts, and options. Testers define negative cases, states, and evidence. Operations supply live configs, privileges, monitoring, transitions, and recovery. Security practitioners aid boundary analysis and assurance sizing.

Residual risk acceptance requires proper authority. Diagram editors or coders do not inherently hold authority to alter revocation requirements or accept cross-tenant exposure.

Review depth should match impact:

- Changes proven not to affect assets, privileges, flows, or security assumptions need only a brief rationale keeping existing links valid.
- Local well-bounded changes update relevant portions and test touchpoints.
- Changes expanding exposure, opening privileges, adding sensitive copies, or shifting trust models require deeper analysis and matching evidence.

Not every tweak demands a brand-new document. Conversely, never waive reviews merely because a change is labeled refactor, optimization, or configuration. Look at real impact on security invariants.

Watch for reopened unowned scenarios, critical unverified assumptions, version-mismatched evidence, and legacy routes surviving past schedule. These highlight gaps to resolve rather than forming a score proving safety.

## 13. Common Mistakes

| Mistake | Consequence | How to Clarify |
|---|---|---|
| Editing only component diagrams | Requirements, threats, and evidence remain stuck on old design | Update full traceability chain and decision states |
| Inspecting only modified code files | Misses privilege, data, and operational touchpoints | Expand scope along potentially affected dependency paths |
| Counting target controls as live | Current risk appears lower than reality | Separate current, target, and transition states |
| Keeping mitigated status when assumptions broke | Old flaws return unnoticed | Reopen per new conditions and evidence |
| Using compatibility to assign default scope | Old messages execute overly privileged | Convert via trusted sources or reject cleanly |
| Equating flag-off with revoking all outputs | Jobs, files, and links stay active | Define enforcement at every point and state |
| Treating rollback as code-only | Data, privileges, and download routes may not revert safely | Drill full state and verify current invariants |
| Reusing old tests for all new parts | Misses stores, workers, downloads, and fault states | Separate still-valid evidence from needed additions |
| Deleting history of retired scenarios | Loses control rationale and weakens rollback evaluation | Archive retirement conditions with evidence |

## 14. Required Outputs After an Update

Teams should deliver:

1. **Baselines and scope:** current design, target, transition states, and impacted parts.
2. **Before–after analysis:** assets, data, identities, privileges, flows, boundaries, and assumptions.
3. **Updated scenarios:** new, retained, reopened, merged, or retired with rationale.
4. **Requirements and architecture:** mandatory behaviors, fault rules, thresholds, and enforcement points fitting new design.
5. **Evidence:** valid remainders, gaps, and tests or drills to add.
6. **Transition plan:** mixed versions, persisted data, shutdown, rollback, and recovery.
7. **Decisions and accountability:** owners, authorized decision makers, residual risks, and review triggers.

Updating threat models preserves alignment between security goals and the system actually built, deployed, and operated. Connecting changes to threats, requirements, and evidence lets teams confirm what stays true, what requires re-verification, and which invariants must hold throughout transitions.
