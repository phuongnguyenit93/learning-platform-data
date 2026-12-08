# Rule rollout sequencing

## 1. Rule rollout is also a security problem

**Rule rollout sequencing** is designing the order in which a business rule change is brought into operation: preparing data and compatibility, deploying code, observing, activating under control, and only then removing old components. This sequence must preserve invariants throughout the entire mixed-version period, not only in the final state.

A new rule can pass unit tests yet still create an abuse path if:

- The first request hits a new instance, and the next request hits an old instance that skips the newly added step.
- An old consumer continues disbursing payment after the API has begun requiring additional approval.
- A feature flag is read inconsistently across steps of the same workflow.
- Rollback loses metadata or misinterprets states written by the new version.
- A retry under the new policy re-executes an effect already committed under the old policy.

Principles such as enforcing the state machine server-side, validating values and permissions from trusted sources, and controlling race conditions must continue holding throughout the rollout. [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

The goal of this lesson is to learn how to build a rollout plan with phase-transition criteria, spot gaps across versions, and choose stop/recovery measures without reopening dangerous behavior.

## 2. Running example: from one approver to two approvers

Suppose a purchase-order system has two policy versions:

| Attribute | `approval-v1` | `approval-v2` |
|---|---|---|
| Orders under 100,000,000 VND | One approver | One approver |
| Orders from 100,000,000 VND upward | One approver | Two distinct approvers |
| Creator self-approval | Forbidden | Forbidden |
| Cross-tenant approval or missing order permission | Forbidden | Forbidden |
| Payment before sufficient approvals | Forbidden per applied policy | Forbidden per applied policy |

This is a planned policy change example. Assume `v1` is an accepted baseline policy, not a confirmed vulnerability requiring immediate closure. Emergency vulnerability patching has a different sequence covered later.

The system already has an `approval_workflow` table and an `approval_vote` ledger. A workflow starts when the server accepts a submit-for-approval command for an order content revision. Approval votes bind to `tenant_id`, `order_id`, and `content_revision`; editing decision-relevant content must create a new revision and re-process approval per contract.

In the illustrative plan:

- In-flight workflows are explicitly bound to `approval-v1` after verifying provenance.
- New workflows are assigned `v1` or `v2` at submission time, and that choice is persisted.
- Each subsequent command reads the bound policy; it does not re-select based on the current request's rollout percentage.
- Tenant permissions, account status, and active security blocks are evaluated under current policy. Preserving a workflow version does not freeze all user permissions.

Allowing legacy workflows to continue under `v1` is a business decision that must be agreed upon and documented. If the new rule must apply immediately to every unpaid order, the plan must add migrations or block the corresponding old workflows rather than assuming exemption by default.

## 3. Distinguishing versions before planning

Never use a single version number to represent everything:

| Version type | Meaning | Example |
|---|---|---|
| Application build | Code running on an instance | `B0`, `B1` |
| Schema | Storage structure code must understand | Expanded schema with policy metadata |
| Policy | Immutable identifier for a rule set | `approval-v1`, `approval-v2` |
| Parameter revision | Thresholds and configuration belonging to a policy | `v2-r1`: 100M VND threshold |
| Rollout revision | Configuration selecting cohorts and activation mode | `R41`, `R42` |
| Content revision | Version of order content being approved | `order-123/content-7` |
| State revision | Used to detect concurrent updates | Aggregate version |

Changing a canary percentage does not alter the definition of `approval-v2`. Changing a threshold from 100 million to 50 million requires a new parameter identifier/revision and clear application rules, rather than silently altering the meaning of historical data.

Useful metadata on a workflow:

```json
{
  "workflowId": "wf-123",
  "tenantId": "tenant-a",
  "orderId": "order-123",
  "contentRevision": 7,
  "policyId": "approval-v2",
  "policyRevision": "v2-r1",
  "requiredApprovals": 2,
  "assignmentRevision": 42,
  "stateVersion": 11
}
```

These values are determined and persisted by the server; clients must never send `requiredApprovals = 1` to weaken requirements. The policy registry must preserve the corresponding definitions, not just a reused name covering multiple meanings.

## 4. Preparing compatibility before activation

A deployment model fitting the example:

| Build | Read/execution capability | Policy selected for new workflows |
|---|---|---|
| Old `B0` | Fully understands only `v1` | `v1` |
| Compatible `B1` | Understands and executes `v1`, `v2`, new metadata, and new states | Initially still `v1`; has mechanism to activate `v2` |
| Later cleanup build | May drop old branches once criteria are met | Per active operating policy |

`B1` must enforce `v2` properly whenever encountering a workflow bound to `v2`, even if current configuration stops assigning `v2` to new workflows. Disabling issuance of the new policy must not turn an order awaiting a second approver into an eligible order.

Splitting into "prepare first, activate later" resembles two-phase deployment for compatible changes: roll out capability to understand new data across all components before writing that data. Rollback safety after activation also depends on whether the target version understands already-created data. [AWS Builders' Library on rollback safety](https://builder.aws.com/content/3F04j2yRAAMBuPSPs50xwXZqg01/ensuring-rollback-safety-during-deployments).

Overall sequence of the example:

```mermaid
flowchart TD
    A[Lock invariants and application contract] --> B[Expand schema]
    B --> C[Deploy B1 across all relevant paths]
    C --> D[Backfill and verify data]
    D --> E[Shadow-evaluate v2]
    E --> F[Canary new workflows by stable cohort]
    F --> G[Expand v2 adoption]
    G --> H[Monitor old workflows and recovery readiness]
    H --> I[Clean up old schema and branches when eligible]
```

Some observation or preparation steps can run in parallel, but dependency gates must not be skipped: never create `v2` workflows while any component remains able to write or process them using `v1`-only logic.

## 5. Preparation phase: finding every impact path

Inventory all components that can modify orders, record approval votes, transition states, or trigger payments:

- Public APIs, internal APIs, and admin APIs.
- Consumers, schedulers, batch jobs, imports, and retry tasks.
- Regional workers, standby environments, and versions that autoscaling might re-instantiate.
- Operational scripts with direct update access.
- Consumers of new events, and jobs reading from replicas or snapshots.

For each component, document read, write, and handling capabilities per policy/state. A reporting-only reader may have different requirements than a payout consumer; a broken reader still needs assessment because it can cause reconciliation or monitoring data loss.

Lock down contracts before rollout:

1. Which milestone sets a workflow's policy: order creation, approval submission, or each command?
2. Are old workflows continued, migrated, or paused?
3. Do legacy approval votes contain sufficient actor, tenant, and revision data to be recognized?
4. How are price/content changes after approval handled?
5. When configuration cannot load, which operations must stop?
6. Once `v2` data exists, what is the lowest build safe for rollback?

Do not settle for "once deployed, turn on the flag". Define evidence proving impact paths are ready, accountable owners for verification, and actions when any criterion is unmet.

## 6. Expanding schema, backfilling, and tightening constraints

Apply expand-before-contract. The examples below use PostgreSQL 17 syntax purely to illustrate ordering, not as a verbatim migration runnable on every system.

### 6.1. Adding metadata storage before forcing old code to write it

```sql
ALTER TABLE approval_workflow
    ADD COLUMN policy_id varchar(32),
    ADD COLUMN policy_revision varchar(64),
    ADD COLUMN required_approvals smallint,
    ADD COLUMN assignment_revision bigint;
```

In this phase, columns are nullable so `B0` can continue operating during replacement. Do not enable creating `v2` workflows yet. `B1` recognizes legacy data per the transition contract, writes full metadata for new workflows, and does not erase new fields on updates.

A default of `v1` must never become a permanent policy downgrade path. After activating `v2`, a workflow missing metadata must be treated as an error case or routed through a verified legacy procedure—never guessed as `v1`.

### 6.2. Backfilling after controlling writers

Once all relevant writers are `B1` and still creating only `v1` workflows, classify legacy data and update in batches. Example:

```sql
-- Apply only to legacy rows verified as belonging to v1.
-- :from_id and :to_id are batch bounds managed by the migration tool.
UPDATE approval_workflow
SET policy_id = 'approval-v1',
    policy_revision = 'v1-r1',
    required_approvals = 1,
    assignment_revision = 0
WHERE workflow_id >= :from_id
  AND workflow_id < :to_id
  AND policy_id IS NULL;
```

Do not use this query to legitimize arbitrary anomalous rows. Inspect partially missing records, unknown-provenance states, votes lacking actors, or wrong tenants. Metadata backfills must never synthesize an approval vote or replay a payment.

Migration jobs must be rerunnable, checkpointed, log updated counts, rate-limited, and detect concurrent updates. Never overwrite a workflow that another path already bound to a valid policy.

### 6.3. Adding constraints once writers comply

After data is reconciled and writers no longer emit null metadata, partial constraints can be added:

```sql
ALTER TABLE approval_workflow
ADD CONSTRAINT approval_policy_metadata_present
CHECK (
    policy_id IS NOT NULL
    AND policy_revision IS NOT NULL
    AND required_approvals IS NOT NULL
    AND assignment_revision IS NOT NULL
    AND required_approvals BETWEEN 1 AND 2
) NOT VALID;

ALTER TABLE approval_workflow
VALIDATE CONSTRAINT approval_policy_metadata_present;
```

In PostgreSQL 17, `NOT VALID` on `CHECK`/foreign keys skips scanning existing rows when added, while still enforcing on subsequent inserts/updates; `VALIDATE CONSTRAINT` checks existing data. Therefore, do not use `NOT VALID` expecting old writers to bypass the constraint. Both commands still acquire locks and require operational planning. [PostgreSQL 17 Documentation: ALTER TABLE](https://www.postgresql.org/docs/17/sql-altertable.html).

This constraint only checks metadata presence and minimal value ranges. It does not prove two approvers signed off, that actors differ from the creator, or that amount thresholds were calculated accurately. Those invariants require proper domain models, transactions, and vote records. Uniqueness constraints against duplicate votes should consider keys such as `(tenant_id, order_id, content_revision, approver_id)` per system contract.

## 7. Deploying compatible builds across the entire scope

During rolling updates, old and new versions can serve traffic simultaneously. Kubernetes Deployments replace Pods gradually; parameters like `maxSurge` and `maxUnavailable` control Pod replacement, not business rule compatibility. [Kubernetes Deployment Documentation](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Pre-activation conditions for `v2` should include:

- All APIs, consumers, and jobs able to touch relevant workflows are running builds that understand `v2`.
- No in-flight commands on old writers can commit a `v1` state transition after activation.
- Consumers understand new events and states before producers start emitting them.
- Autoscaling templates, recovery configs, and standby images cannot reintroduce `B0`.
- Script/import paths are updated, blocked, or stripped of write privileges during cutover.

"Healthy replicas ready" or a dashboard showing 100% new API instances overlooks forgotten consumers. Cross-check inventories by role and capability, and observe reported versions directly from running worker processes.

If all components cannot upgrade simultaneously, isolate a subset of resources/cohorts so only compatible components process them. Isolation must cover APIs, queue routing, jobs, and data write paths. Load-balancer sticky sessions alone do not provide this guarantee.

A `minimumWriterCapability = approval-v2` setting only works if write paths actually enforce it. `B0`, which does not read that setting, cannot be blocked merely by adding a field. Remove or fence old writers, or enforce a reliable barrier at the write point that old writers cannot pass.

## 8. Shadow: observing new decisions without side effects

In shadow mode, the active policy still dictates real behavior; the candidate policy only evaluates on appropriate facts and logs observation results. This is a preparation tool for planned changes, not a way to leave a known vulnerability open.

In the example, after the first approval vote on a 150M VND order:

```text
Enforcing policy v1: APPROVED
Shadow policy v2:    AWAITING_SECOND_APPROVAL
Discrepancy class:   expected due to increased approval requirement
Real effect:         strictly per policy bound to workflow
```

Do not compare only `allowed=true/false`. The new policy may allow recording an approval vote while not yet permitting workflow completion. Compare outcomes, next states, reason codes, and intended business effects.

Safe shadowing requires:

- Evaluating against an immutable snapshot or proper copy; the candidate evaluator must not mutate the live aggregate.
- Never sending payments, recording real votes, consuming limits, or emitting business events.
- Logging enforcing policy, candidate policy, fact revisions, and observation timestamp.
- Distinguishing "unable to evaluate" from "candidate allowed".
- Controlling CPU/I/O overhead and sensitive data exposure in comparison logs.

Analysis matrix:

| Current rule | Candidate rule | How to investigate |
|---|---|---|
| Allows completion | Requires extra step | Likely expected tightening |
| Denies | Allows completion | Scrutinize for unintended privilege expansion or lost invariant |
| Both allow, different amount/target | Different effect | Possible pricing, scope, or fact-mapping bug |
| Evaluates cleanly | Errors/missing facts | Not yet ready for activation |

A snapshot with only one approver does not fully predict users' ability to perform the second step. Combine shadowing with end-to-end flow testing and canarying to evaluate real workflow impact.

## 9. Canary by stable cohort and binding policy to workflow

Canarying should choose a unit aligned with invariants. For multi-user workflows within an organization, tenant is usually better than random per-request selection. If chosen independently per request, the same order could require two approvers on one call and only one on the next.

An illustrative configuration, not belonging to any specific feature flag tool schema:

```json
{
  "rolloutRevision": 42,
  "requiredWriterCapability": "approval-v2",
  "newWorkflowAssignment": {
    "mode": "CANARY",
    "unit": "TENANT",
    "candidatePolicy": "approval-v2",
    "candidatePolicyRevision": "v2-r1",
    "tenantCohort": ["tenant-pilot-a", "tenant-pilot-b"]
  },
  "onAssignmentFailure": "SUSPEND_NEW_WORKFLOW",
  "suspendSensitiveWrites": false
}
```

Evaluation context in OpenFeature can supply targeting keys and attributes for cohort selection. However, bucketing algorithms, stability, and configuration distribution depend on the actual provider/design and must be verified. [OpenFeature Evaluation Context Specification](https://openfeature.dev/specification/sections/evaluation-context/).

In the example system:

1. Server resolves tenant from verified identity and valid membership.
2. When starting a workflow, server selects policy per managed cohort.
3. Policy, parameter revision, and rollout revision are persisted with the workflow.
4. Subsequent commands use only the stored choice plus relevant active security blocks.

Never trust `X-Canary: false`, `policyVersion: v1`, or arbitrary client-sent tenants. Targeting inputs are also a trust boundary. Modifying rollout must not be a permission held by users governed by that rule.

When expanding the cohort, only new workflows started after selection take effect receive the new policy per contract. Workflows already bound to `v1` do not automatically flip to `v2` merely because their tenant entered the cohort. Moving in-flight workflows requires a separate business migration.

Canary percentages can ramp from small tiers upward, but no fixed percentage sequence proves safety. Pick cohorts containing diverse order types, monetary thresholds, approver groups, and integration channels; a cohort with no high-value orders produces zero evidence for the second-approver step.

## 10. Executing commands with a single consistent decision

Never read a flag multiple times in one command and combine potentially differing results. Policy assignment for new workflows and recording approval votes need clear data boundaries.

Pseudocode for approving an existing workflow:

```text
BEGIN TRANSACTION
  establish trusted actor and tenant
  check object-level access
  load/lock workflow matching tenant and content revision
  read persisted policyId and policyRevision
  verify writer is capable of executing that policy
  check current security blocks applicable to the action
  resolve idempotency within proper scope
  load required authority facts and existing votes
  verify state, no self-approval, and no duplicate approver
  record vote bound to content revision
  compute next state per bound policy
  if eligible: record state transition and corresponding outbox
  persist command result/idempotency within consistency boundary
COMMIT
```

This states requirements without dictating a single locking order for every implementation. When locking idempotency records, workflows, and votes, pick a consistent lock order across callers to minimize deadlocks.

Critical guarantees:

- Concurrent requests must be coordinated via versions, locks, or appropriate conditional updates.
- Two approvers must be two genuinely distinct authorized actors, not merely two requests or two sessions.
- If one person holds multiple accounts, approver uniqueness should key on appropriate business identity; two usernames are not necessarily two independent people.
- An approval vote for an older content revision must never carry over to modified content.
- Completion state and outbox must never commit separately when atomicity is required by contract.
- Payment consumers must verify the exact workflow/revision and mandatory conditions; never trust a contextless `approved=true` flag.

### 10.1. Retries across the rollout boundary

If a command committed under `v1` but the response was lost, the client may retry after `v2` activates. The idempotency record must resolve the prior result for the same command rather than creating a new task merely because config changed.

Do not change idempotency namespaces from `approve:v1:key` to `approve:v2:key` at rollout if doing so breaks recognition of the same task. Fingerprints must include resource, action, and meaningful payload; scoping must prevent cross-tenant/cross-actor result leaks per contract. Permission to read the prior result must still be checked.

If a business change requires a user to take a new action—such as a second person confirming a new revision—model it as a distinct command with its own identity rather than reinterpreting an old retry.

### 10.2. Old messages arriving after activation

Queues can hold messages emitted prior to rollout. Events must carry workflow ID, content revision, contract version, and policy reference so consumers process accurately. Not every event needs the full policy embedded, but the processor must be able to resolve its semantics.

Consumers that do not understand a version must halt/quarantine under monitored handling—never silently treat it as `v1` and disburse payment. Reprocessed messages also require deduplication; changing builds or policies does not reset history of already-executed side effects.

## 11. Configuration distribution and effective cutover boundaries

Feature flags typically involve caches and propagation latency. One node seeing `R42` while another still uses `R41` is an expected state to design for, not an ignorable edge case.

Distinguish two contracts:

| Contract | What must be guaranteed |
|---|---|
| Gradual rollout for new workflows | Selection may differ over time, but is explicitly recorded and stable per workflow |
| From an effective cutoff, all new workflows must use the new rule | Requires an authoritative decision point and a mechanism preventing writers from creating workflows with old revisions past that cutoff |

An SDK with a TTL does not create a hard cutoff boundary. When a strict cutoff is required, you can use a control record at the authoritative write point, embed the revision in the transaction, and serialize activation changes with policy-binding transactions. For instance, in one database, writers and activation both participate in a locking protocol on the control record; activation commit time becomes the boundary under that design.

This protocol must be implemented and tested with proper isolation, lock ordering, and coverage across all write paths. A lagging read replica, an unparticipating writer, or independent multi-database/multi-region setups can break the guarantee. Multi-region systems need explicit coordination points or matching isolation mechanisms.

When the config provider or policy registry fails:

- Workflows with bound policies use known definitions still permitted by contract; if unresolvable, stop sensitive operations.
- New workflows must never fall back to `v1` merely because a default flag evaluates `false` when `v1` is no longer allowed to be issued.
- Last-known-good config may be used within a defined window, or issuing new workflows may pause; choose based on sensitivity.
- Unrecognized revisions must raise alerts and follow an explicit handling path.

Preserving a workflow version is not preserving a vulnerability. If a new mandatory baseline safeguard applies, old workflows must be checked against it. If they fail, block or migrate them under control; never relabel a policy to pretend compliance.

Kill switches also require precise semantics. `suspendSensitiveWrites` can pause approvals/payments while still permitting reads and investigations. A switch meaning "disable new validator" can reopen forbidden behavior and must never be assumed a safe recovery control.

## 12. Policy-aware observability and meaningful gates

Monitor both technical stability and business correctness:

| Metric group | Examples | What it reveals |
|---|---|---|
| Version coverage | Build/capability across APIs, consumers, jobs, regions | Unprepared components or old builds returning |
| Policy binding | New workflows by policy and rollout revision | Wrong cohort targeting or stale config still issuing old policies |
| State transitions | Workflows awaiting second approver, completed, expired | Stuck flows or skipped steps |
| Invariants | Self-approval, cross-tenant, insufficient approvers, duplicate financial effects | Actual business logic security incidents |
| Shadow | Outcome diffs by decision type | Expected changes vs. unexplained discrepancies |
| Stability | Errors, latency, lock timeouts, version conflicts | Load capacity of new mechanism |
| Queue/outbox | Backlog, unsupported versions, retries, duplicates | Producer/consumer capability mismatch |
| Data quality | Missing metadata, votes mismatched on revision | Migration bugs or missed write paths |

Do not merely compare `403` rates before and after. Rising rejections may be the intended effect of stricter policy, or a bug in tenant binding or second-approver permissions. Break down by reason codes and cross-check valid business samples.

Example gates before expanding a cohort:

- Zero confirmed invariant violations in the observation set.
- Sufficient workflows actually traversed the new steps, not just submission requests.
- All significant shadow discrepancies explained or resolved.
- Latency, error rates, and backlogs within service operational budgets.
- No writer below minimum required capability active in scope.
- Reconciliation shows zero `APPROVED` workflows lacking conditions of their corresponding policy/revision.

A single confirmed cross-tenant event or duplicate payout can be an immediate stop trigger regardless of low overall rate. Conversely, "no errors seen" without representative traffic is not proof of safety.

Decision records should contain correlation ID, object/revision IDs, actor reference, policy/parameter revision, rollout revision, build, outcome, and reason code. Do not log tokens, cookies, sensitive payloads, or raw idempotency keys unnecessarily. Avoid placing individual `orderId`/`tenantId` values into high-cardinality metric labels; use access-controlled logs/traces for detailed investigation.

Reconciliation should query persistent data and understand each workflow's policy. A query assuming "every order must have two votes" will false-alarm if valid plans still include `v1` workflows or `v2` orders below the threshold requiring only one vote.

## 13. Rollback must consider both data and protection levels

Prepare at least three distinct actions:

1. **Halt expansion:** hold the current cohort and investigate.
2. **Stop issuing new workflows or stop sensitive writes:** limit blast radius while unsafe to proceed.
3. **Switch builds/config to a verified option:** one that still understands existing data and enforces mandatory conditions.

Do not collapse all three into "just turn off the flag". Existing `v2` workflows still require a `v2`-capable executor unless an explicitly designed business migration runs.

| System state | Options to evaluate | What must not be assumed |
|---|---|---|
| Schema expanded only; no constraints blocking old code and no new data yet | Can revert to `B0` if compatibility was tested | Adding nullable columns is always harmless to every ORM/serializer |
| New metadata now mandatory | Keep a build capable of writing metadata, typically `B1` or compatible build | `B0` can still write simply because `v2` wasn't switched on |
| `v2` workflows/states already exist | Restore to a build that understands and preserves `v2`; optionally stop issuing new ones | Old code can ignore unknown fields and process safely |
| `v2` is already a mandatory requirement | Pause or deploy a compatible fix satisfying the requirement | Re-issuing `v1` is allowed just to reduce errors |
| Payments or external effects already emitted | Reconcile and run business repair/compensation workflow | Code or DB rollback automatically claws back sent funds |
| Old schema/branches already removed | Roll-forward or separately tested rollback build | Old image remains a valid recovery target |

A 150M order with one vote under `v2` must keep waiting even if the canary stops. Changing `policy_id` to `v1`, setting `required_approvals = 1`, or mapping `AWAITING_SECOND_APPROVAL` to `APPROVED` merely to drain a backlog is a business change that can break invariants.

Recovery plans must specify target build, retained schema, policies that must remain supported, handling of in-flight transactions, emitted messages, and committed data. Reconcile afterward rather than only checking Pod health.

Avoid restoring the entire database to an old snapshot as a default application rollback step: it can drop valid transactions and diverge from external systems. Data repairs need scope, evidence, and procedures matching real impact.

## 14. Different sequence when patching a known logic vulnerability

Prolonged canary/shadow phases are only justified when the unconverted portion is allowed to keep running under the old rules. If attackers are confirmed able to self-approve or pay past authorization, leaving most traffic on the old path leaves the vulnerability open.

An emergency remediation sequence may be:

1. Block or pause the affected sensitive operation at an effective boundary across all relevant paths.
2. Identify requests, workflows, queues, and external effects that may already be affected.
3. Deploy mandatory checks to all needed writers/consumers; prevent old versions from returning.
4. Handle in-flight workflows under the new conditions: block, require extra steps, or transition under control.
5. Test both attack paths and valid business flows before reopening within an appropriate scope.
6. Reconcile after reopening and continue investigating prior impact.

If the system lacks a reliable kill switch, other containment may be required, such as stopping consumers or restricting write permissions of affected components per operations plan. Adding a flag that old writers do not read provides no containment.

Mandatory protections from the patch must persist if a deployment later needs partial rollback. An earlier build containing an authorization bypass does not become a safe rollback target merely because it has fewer technical errors.

## 15. Testing transitions, not just the two end states

Test environments must reproduce multiple code versions or configuration revisions coexisting. Testing "all `B0`" and "all `B1`" misses bugs in between.

| Scenario | Evidence needed |
|---|---|
| `B0` and `B1` coexisting before activation | `B1` writes per transition contract; no fields lost |
| Attempt activation while a writer not understanding `v2` remains | Gate rejects or scope is genuinely isolated |
| New node receives stale config | Does not downgrade policy on an already-bound `v2` workflow |
| Flag changes between two steps | Workflow retains its persisted policy/revision |
| Request sends fake tenant or policy | Server still uses trusted scope and decision source |
| Creator attempts approval in any cohort | Always blocked per shared invariant |
| Two votes from different sessions of same actor | Not counted as two independent approvers |
| Two approvers act concurrently | One transition to completion; vote/outbox counts accurate |
| Retry across rollout revision change | Resolves same command, emits no duplicate effect |
| Price or content revision edited | Old votes are not carried over to new content |
| Stale message arrives late or redelivery occurs | Processed per right policy/contract with deduplication |
| Config provider or policy registry disconnects | Stop/fallback behavior matches contract, never downgrades rules |
| Backfill reruns or fails mid-batch | Never overwrites valid metadata or generates fake votes/effects |
| Outbox fails after state update | Completion state does not commit on its own |
| Rollback while workflows await second approver | Does not auto-complete; target build continues understanding workflow |
| Autoscaling/recovery brings old image back | Denied write privileges outside permitted capability |
| Old writer holds transaction before cutover | Handled per effective-boundary contract and chosen drain/gate mechanism |

A valuable test walks the entire upgrade and recovery chain with real fixture data at each phase: create `v1` workflow, deploy `B1`, create `v2` workflow, stop new issuance, restore target build, and continue processing both types. Inspect persisted data, approval votes, states, outbox, and external effects—not only HTTP status.

Shadow evaluators must also be tested for absence of side effects: no object mutation, no real vote writes, and no payment calls. If cloning objects, ensure nested collections/entities no longer share mutable references.

## 16. Sample runbook and rollout completion criteria

A runbook for the example may follow these milestones. Milestones are gating criteria, not fixed durations:

| Milestone | Action | Criteria to advance |
|---|---|---|
| M0 | Lock rules, scope, legacy handling, and stop plan | Invariants, policy contract, and impact-path inventory ready |
| M1 | Expand schema, deploy `B1` still issuing `v1` | Mixed-version compatibility verified |
| M2 | Remove old writers, drain relevant commands, complete backfill | Full capability coverage, reconciliation passes criteria |
| M3 | Tighten required metadata and run shadow | No unexplained significant discrepancies |
| M4 | Canary new workflows in selected cohort | Real traffic traversed new flow; invariants and operational budgets met |
| M5 | Expand cohort, enforce hard cutoff if applicable | Revision applied in exact scope with no uncontracted `v1` issuance paths |
| M6 | Monitor old workflows, queues, retries, and recovery readiness | Clear understanding of data still needing legacy support before tightening |
| M7 | Clean up old branches/schema/flags under separate plan | No data or recovery paths depend on them, or historical reading mechanism exists |

Before each phase transition, record configuration revision, gate evidence, accountable owner, stop plan, and verified recovery target. Rollout changes require access control and history; never let flag-edit permission become a silent approval bypass.

Do not delete `v1` merely because no new `v1` workflows are being created. In-flight workflows, long-lived queue messages, retries, historical reads, and reconciliation flows may still remain. Conversely, retaining `v1` historical read support does not mean allowing all `v1` write commands forever.

Practice exercises:

1. Draw a compatibility matrix across APIs, payment consumers, and schema when adding an awaiting-second-approver state.
2. Design a strict effective cutoff for the new policy; show how in-flight transactions and nodes with stale caches are handled.
3. Describe rollback after 20 `v2` workflows have each received one vote, including one workflow with a retrying request.
4. Adapt the example from a planned change to a patch forbidding self-approval; identify which steps must block upfront instead of canarying.
5. Design a reconciliation query accurately distinguishing `v1` orders, `v2` orders below threshold, and `v2` orders at or above threshold.

Completing a rollout requires proving which rule applies to every workflow, confirming all write paths understand and enforce it, and verifying that stop/recovery plans preserve committed invariants.
