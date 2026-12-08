# Production rule checklist — Checklist for operating business rules in production

This lesson belongs to the **Deployment Operations** chapter of the Business Logic Security module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). It guides building a checklist for before, during, and after deploying a business rule to production, with sufficient evidence to decide whether to expand, halt, or recover processing flows.

A release may have zero HTTP 500 errors yet still allow the wrong approver, execute a refund twice, or apply an old price after data changed. Green endpoint health checks reflect only part of application availability; they do not prove business invariants remain intact.

A **production rule checklist** is a verifiable list of conditions ensuring a rule change operates within the right scope, on the right data, and remains controllable during incidents. Each item must state requirement, evidence, accountable owner, and action when unmet. A checklist does not replace policies, transactions, tests, or runbooks; it connects them into an evidence-backed deployment decision.

After this lesson, you should be able to:

- Turn business invariants into pre-activation verification gates.
- Audit all entry paths, object-level permissions, versions, and relevant states.
- Evaluate compatibility across code, policies, schemas, workers, and in-flight data.
- Prepare deduplication, observability, canarying, and stop criteria tied to business impact.
- Distinguish software rollback from handling externally occurred effects.
- Complete an evidence-backed checklist rather than merely ticking "checked".

The tables and configurations below are learning templates to adapt to your system. They do not certify that any specific production environment has been verified or deployed.

## 1. Start from the business change and invariants

### 1.1. Running scenario

Suppose the system is preparing to change refund execution policy from `refund.execute.r8` to `refund.execute.r9`. The new rule requires VND requests with an amount **greater than** an illustrative threshold to have two independent checkers before queuing an execution command. Requests not exceeding the threshold require one checker under the example model. Every checker must still hold authority, differ from the maker, and approve the exact revision.

The threshold is a system-owned business parameter, not a client-selectable value. Numbers in the example are not recommendations for any real product. Other currencies require separate policies; never compare values across different units or treat them as exempt from approval.

An illustrative release description, not configuration for any specific framework:

~~~yaml
change_id: refund-two-checkers-example
protected_action: refund.execute
previous_policy: refund.execute.r8
candidate_policy: refund.execute.r9
example_currency: VND
high_value_threshold_minor: 10000000
threshold_operator: greater_than
high_value_required_checkers: 2
other_in_scope_required_checkers: 1
approval_identity: trusted_person_identity
approval_binding: tenant_request_content_revision
activation_scope: explicitly_selected_cohort
in_flight_requests: explicit_migration_contract_required
~~~

The `minor` unit must be defined per the application's currency contract. Never assume every currency has two decimal places. Adding an approval is a different action from executing: creating the first approval must be allowed without already requiring the request to have two approvals.

### 1.2. Express invariants in verifiable form

~~~text
No actor may act on a request outside their permitted scope.
A maker may not self-approve using a different account belonging to the same person identity.
Execution may only be created when valid approvals suffice for the exact revision.
Editing amount, currency, or recipient invalidates the existing approval binding.
One business operation must not create duplicate provider effects violating contract.
Aggregate limits must not be exceeded by two concurrent transactions.
Missing policy, undetermined mandatory facts, or incompatible versions
must never silently become permission.
~~~

OWASP emphasizes retrieving security-relevant values server-side, enforcing workflows, and treating data concurrency as an essential concern. Checklists must pinpoint where those requirements are enforced rather than relying on UI checks or coarse roles. [OWASP: Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

For each invariant, document where it is enforced and how violations are detected. For instance, "two checkers required" needs a guard at execution creation, concurrency protection on approval records, and reconcilable evidence; a UI counter is insufficient.

### 1.3. Define impact scope

| Scope dimension | Pre-release questions |
|---|---|
| Action | Does the rule change at submit, approve, execute, or result read? |
| Objects | Which tenants, products, currencies, and request types are covered? |
| Entry paths | Which HTTP endpoints, legacy APIs, batches, consumers, callbacks, and admin tools can create effects? |
| Timing | Does the new rule apply to new requests, pending requests, or already-accepted executions? |
| In-flight data | Are there old approvals, queued commands, retries, DLQs, or late callbacks? |
| External effects | Are there providers, emails, quotas, inventory, or ledgers that do not roll back with the database? |

Until handling of in-flight requests is decided, there are no grounds to activate the rule. Never assume all old approvals equal new approvals, nor synthesize approvals to "finish migration".

## 2. Designing a checklist with evidence and owners

### 2.1. What makes a checklist item valid?

~~~text
ID: RULE-EXEC-02
Requirement: Workers not understanding policy r9 must not execute r9 commands.
Required evidence: Mixed-version test results and rejection/quarantine contract.
Scope: All consumers creating provider effects within the activated cohort.
Owner: Role responsible for workers/queues in this release.
Result: Not evaluated.
If unmet: Halt cohort activation; fix compatibility or block old writers.
~~~

A bare link to a test suite is insufficient without knowing which suite, build, configuration, and scenarios ran. Evidence must tie to the exact artifact/policy/schema being deployed and have an appropriate observation timestamp.

An application's release record can use statuses such as:

| Result | Meaning |
|---|---|
| Not evaluated | Insufficient evidence to conclude |
| Pass | Evidence meets specific criteria within the stated scope |
| Block | Failed or missing evidence for a mandatory condition |
| Not applicable | Documented rationale and scope proving the item is irrelevant |

"Not applicable" is not a way to skip an unimplemented control. These statuses are operational record templates, not instructions to alter educational document metadata.

### 2.2. Separate decision gates

~~~text
Define change and invariants
  → Pre-release evidence sufficient
  → Code/schema/config/workers ready
  → Shadow observation if applicable
  → Limited cohort activation
  → Expand by evaluation gates
  → Monitor delayed effects and close transition phase
~~~

Evidence at an earlier gate does not substitute for a later gate. Passing unit tests does not prove every running worker received the right policy. A few error-free minutes in canary do not prove nightly jobs or old-queue replays are compatible.

Authority to proceed, halt, and reopen flows must map to system operational/business roles. A checklist clarifies accountability; it does not turn a code change into blanket authority over every financial impact.

## 3. Checklist for call paths, actors, and sources of truth

### 3.1. Audit every effect-creating path

| Item to verify | Appropriate evidence | If unmet |
|---|---|---|
| HTTP and legacy APIs enforce the right guard | Real test calls per route and mutation verification | Block unguarded path or withhold new rule |
| Batches/consumers do not bypass use cases | Call graph and data verification after rejection | Fix boundaries or restrict execution privileges |
| Services/proxies actually enforce designed mechanisms | Integration tests through live application references | Do not rely solely on annotations seen in code |
| Admin and repair tools are controlled | Least privilege, scoping, audit, concrete procedures | Ban generic scripts bypassing workflows |
| Database permissions leave no arbitrary write paths | Credential-to-role and writer-scope mapping | Restrict permissions per infrastructure design |

An endpoint removed from the UI remains an entry path if it still accepts requests. A consumer running under a service account still needs command-type/tenant authorization and state/version guards; never fall back to a privileged actor when SecurityContext or delegation info is missing.

### 3.2. Actors and object-level permissions

The checklist must clarify:

- Actor/person identity resolves from trusted principals and mappings, never `actorId` in the body.
- Tenant specified via URL/header is checked against membership; headers alone never prove permission.
- Queries and mutations use the same validated request ID, tenant, and revision.
- Broad authority never replaces object-level access, assignment, limits, or maker/checker separation.
- Revoking memberships, grants, or assignments has clear effective timing; caches enforce bounded staleness and proper controls.
- Missing rules, unrecognized config, and unavailable required permission facts never default to allow.

If supervisor or emergency exceptions exist, document which exact conditions may be overridden. An arbitrary `bypassRules=true` flag sent by clients or ops tools is not a safe exception contract.

### 3.3. Critical values must be determined server-side

Amounts, currencies, recipients, prices/discounts, and owners are loaded or recomputed from authoritative data. Client-sent expected versions serve only for concurrency checks, never permission proof.

In the r9 example, required checker count must come from server-side amount/currency/revision per chosen policy. If the request changes after approval, increment revision or invalidate prior bindings per domain rules. Never let an admin flow edit a recipient while keeping the same revision.

Explicitly decide whether approval expiration is evaluated at approval creation, execution acceptance, or provider dispatch. Clock synchronization and time sources are part of the contract; never use client timestamps to extend approval windows.

## 4. Checklist for transactions, data concurrency, and migrations

### 4.1. Transactions do not automatically prove invariants

| Scenario | What to check |
|---|---|
| Two checkers approve simultaneously | Locks/versions/constraints prevent exceeding allowed approvals or invalid transitions |
| One actor sends two duplicate requests | Person identity and operation records remain consistent on write |
| Two requests draw from the same aggregate limit | Protect aggregate resource via proper concurrency control, not only per-request locks |
| Request content changes during approval | Writes bind strictly to the evaluated version/revision |
| Writing evidence/outbox fails | Mutations and intents/evidence requiring atomicity never commit partially |
| Transaction fails after calling provider | Reconcile and handle external outcomes; never assume rollback reverses provider calls |

For instance, PostgreSQL distinguishes isolation levels and requires applications to retry on serialization failures where relevant. Choose isolation based on real invariants; a transaction annotation alone does not establish correct locking or retry behavior. [PostgreSQL 18: Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

Transaction retries must rerun necessary decision logic against fresh appropriate data. Never merely replay the final SQL statement based on a stale allow result, and never place repeatable external side effects inside retried callbacks.

### 4.2. Schema and legacy data

Before adding policy/revision columns, new states, or constraints, establish:

1. How old code reads new data; how new code handles rows missing fields.
2. Whether old writers can continue inserting records lacking bindings.
3. Which source backfill uses, post-write checks, and resumability after interruption.
4. How existing duplicate/invalid records are resolved before enabling constraints.
5. Whether migrations have acceptable lock durations, resource usage, and stop plans.
6. During binary rollback, whether migrated schema and data still read/write meaningfully.

You can expand schema first, roll out compatible readers/writers, migrate data under control, and only then drop old representations. Exact ordering depends on the system, though never delete old states/columns while running queues or builds still depend on them.

Never fix migration errors by disabling unique constraints, dropping tenant filters, or bulk-marking approvals valid. If historical data lacks sufficient evidence for r9, keep it in a handled state per chosen contract.

### 4.3. Mixed-version coexistence is a mandatory scenario

A new API writing `policy_version = r9` is insufficient if old workers read only `APPROVED` and call the provider. Prove that non-r9-capable workers properly reject/quarantine—or are prevented from picking up/creating effects on—r9 operations.

An epoch/version field protects only when all relevant write/execution paths actually verify it at required boundaries. Sticky routing helps keep workflows within a cohort, but does not replace blocking old writers from misprocessing them.

Compatibility spans queued messages, unsent outbox items, DLQs, snapshot caches, delayed jobs, and late callbacks. Updated API replica counts alone do not reflect all those components.

### 4.4. Handling matrix for in-flight requests during policy transition

A rule-transition checklist must classify in-flight data by real state and evidence. Counting requests labeled `APPROVED` does not tell whether an operation exists or whether the provider already received a command.

Suppose the business owner selects this illustrative contract: **requests without accepted execution in the cohort must satisfy r9 at next acceptance**. Already-accepted operations require a separate transition contract; new rules do not retroactively rewrite historical decisions. Before activating a cohort, complete this table:

| Group at transition time | Handling per illustrative contract | Evidence required to proceed |
|---|---|---|
| Request with no execution, insufficient r9 approvals | Continue approval flow; block execution creation | Current amount/currency/revision, valid checker count, and block reason |
| Request with no execution, has r8 approvals | Evaluate reuse of each approval under r9; if unprovable, require re-approval | Identity, permissions, revision, expiration, and r9 criteria old approvals must satisfy |
| Has r8 operation, proven unsent to provider | Hold command until explicit transition decision: continue r8 if allowed, or migrate binding via controlled flow | Proof unsent, authorized decision, target execution policy, and transition history |
| Already sent or uncertain whether provider received | Preserve operation identity to collect outcome/reconcile; create no replacement execution | Saved provider reference or key, send attempt history, and lookup results |
| Completed | Preserve outcome and historical evidence; reconcile or adjust only via separately authorized operations | Provider/ledger results linked to decision at acceptance time |

This is a sample transition choice, not a default for every product. If r9 patches a confirmed abuse path, letting r8 operations continue must also be evaluated against that risk; never cite "already queued" to skip stopping criteria.

"Proof unsent" must rely on controllable execution mechanisms. Missing a provider reference in the local DB is insufficient: a worker may have sent the request and crashed before persisting the reference. Whenever sending cannot be ruled out, classify as needing reconciliation. Holding commands must also block workers/replay paths, not merely swap UI labels.

If migrating bindings on unsent operations is allowed, protect against worker concurrency, preserve history and operation IDs, and re-evaluate contract-required conditions. Never alter amount/recipient on a fingerprint-bound operation and pretend it is the same content. Changing business content requires a dedicated edit/cancel/recreate flow checking for already-occurred effects.

Inventory tables are point-in-time snapshots. During rollout, old writers or retries may continue producing old-group records. Checklists must specify how sources are blocked or re-inventoried, transition end milestones, and owners for remaining groups. Never remove compatibility logic simply because the first inventory query returned zero.

## 5. Checklist for deduplication and external system effects

### 5.1. Distinguishing retried requests from business operations

An HTTP request, a queue message, and a provider call can be three transports of one operation. Conversely, two requests with identical payloads can sometimes be two distinct valid operations. Never infer business identity solely from payload hashes or endpoint call counts.

In the refund example, identify `refund_operation_id` tied to an accepted refund intent. If the contract permits only one execution operation per refund request, enforce that relationship in the database. If partial refunds are permitted, identify each part and guard total refunded/reserved amounts under the original payment's invariant.

| Item to verify | Required evidence |
|---|---|
| Clear idempotency key scope | Tenant, caller, action, and namespace contract; test two tenants reusing the same key |
| One key cannot change content | Fingerprint from normalized data; same key with different amount/currency/recipient is rejected |
| Two keys cannot bypass same-operation rules | Constraint or concurrency check protecting business identity, not only key uniqueness |
| Two concurrent submissions cannot both create commands | Concurrency test results across real entry paths and actual operation/outbox counts |
| Deduplication data lives long enough | Retention policy aligned with retries, replays, reconciliation, and provider windows |
| Replaying responses leaks no data | Re-check permission to read result; never treat the key as a bearer token |

Idempotency never replaces authorization. Someone authorized to create an operation may lose permissions before retrying. Define how retries return outcomes while protecting data and preventing extra effects. Likewise, swapping idempotency keys must never allow exceeding limits, skipping approval, or re-executing a completed request.

Fingerprints must cover every value whose change alters operation meaning. If keys and payloads are stored before server-side normalization or pricing finishes, design the exact binding point to avoid comparing one intent across two different monetary formats.

### 5.2. Separating command acceptance from refund completion

An illustrative flow:

~~~text
Inside execution acceptance transaction:
  1. Load request within right tenant under designed concurrency protection.
  2. Resolve idempotency/operation mapping under matching concurrency control.
  3. If operation already exists, create no new effect;
     return only state/results caller is currently authorized to view.
  4. If operation is new, evaluate permissions, state, revision, policy,
     approvals, and limits from authoritative data.
  5. Reserve limit capacity if required by contract.
  6. Persist operation, transition state, and write outbox in the same transaction.
  7. Commit; response states command accepted, never presuming success.

After commit:
  Worker verifies execution contract, calls provider with stable identifier,
  then records outcome per state machine and deduplication rules.
~~~

This is a logical ordering for checklist design, not a locking algorithm for every database. When approvals, grants, or limits live outside the transaction, document the consistency model and change-detection mechanism. Never assume a local transaction locks an external permissions service or provider.

At the provider dispatch boundary, decide which conditions were locked at command acceptance and which must still hold at dispatch time. Expired approvals or revoked permissions post-acceptance may behave differently per product contract. Workers must obey that contract; skipping checks or re-evaluating against random policies breaks business rules.

### 5.3. Timeout is an unknown state, not proof of failure

~~~mermaid
stateDiagram-v2
    [*] --> APPROVED
    APPROVED --> EXECUTION_PENDING: Eligibility verified and outbox written
    EXECUTION_PENDING --> SUCCEEDED: Completion evidence received
    EXECUTION_PENDING --> FAILED_FINAL: Terminal failure evidence received
    EXECUTION_PENDING --> RECONCILING: Timeout or outcome undetermined
    RECONCILING --> SUCCEEDED: Reconciliation confirms completion
    RECONCILING --> FAILED_FINAL: Reconciliation confirms terminal failure
~~~

This diagram illustrates only execution; actual state names and allowed transitions follow your system model. While `RECONCILING`, never return a request to a state permitting another execution merely because HTTP timed out. `FAILED_FINAL` also does not allow spawning a replacement operation without re-checking relevant invariants.

Provider checklists must answer:

- What scope and duration does the provider's idempotency cover, and does it bind payload to key?
- When retrying the same operation, does the system reuse the stable identifier persisted before the first send?
- If a worker crashes after the provider accepts the call but before local outcome storage, what identifier does a new process use to query/reconcile?
- If the provider's deduplication window expired, are blind retries blocked in favor of reconciliation?
- How are callbacks authenticated and matched to the exact provider account, tenant, operation, amount, and currency?
- Are duplicate or out-of-order callbacks blocked from double-crediting, double-releasing limits, or regressing completed states?

Outbox protects atomicity between local writes and send intent; it does not guarantee single execution at the provider. Message deduplication likewise does not prove unique external effects. When a provider lacks reliable deduplication or lookup contracts, hold unknown cases for procedural handling rather than claiming exactly-once guarantees.

## 6. Checklist for observability and operational evidence

### 6.1. Observing decisions, states, and real outcomes

HTTP success rates monitor serving availability, not whether refunds reached the right recipient with proper approval. Link three evidence layers:

| Layer | Data to observe | Question answered |
|---|---|---|
| Rule decision | Action, policy version, reason code, revision, cohort, and correlation ID | Why was the request accepted or denied? |
| Mutation/transition | Operation ID, before/after state, revision, and commit time | What changes did the decision produce? |
| Business effect | Provider reference, ledger entry, amount, and reconciliation outcome | Do real effects match the accepted intent? |

Identity details, tenants, amounts, and detailed audit records belong in systems with proper access controls, retention limits, and protection policies. Never log tokens, auth secrets, full payment payloads, or unnecessary recipient info. Separate audit-view privileges from data-modification privileges per operational need.

Metric labels should use bounded sets like action, supported policy versions, managed cohorts, and normalized reason codes. Request IDs, person IDs, idempotency keys, or free-form error strings belong in access-controlled traces/audits; putting them in metric labels hurts operability and risks leaking data.

### 6.2. Signals required before activation

These names are suggestions for applications, not built-in metrics:

~~~text
rule_decision_total{action, policy, cohort, outcome, reason}
execution_accepted_total{policy, cohort}
execution_reconciling_age_seconds
outbox_oldest_pending_age_seconds
unsupported_policy_total{component, policy}
invariant_violation_total{invariant, action}
~~~

Decision counters can increment on retries; never treat them as unique operation counts. When computing ratios, define denominators explicitly: attempts, business requests, accepted operations, or provider effects. When comparing canary and control groups, adjust for transaction mix, timing, and amount distributions.

Some invariants must be verified via data reconciliation, not inferred from counters emitted by the same decision code. For example:

- r9 executions above threshold must have sufficient valid approvals matching the accepted revision per contract.
- Total provider and ledger effects for one operation must match permitted limits; document how unknown outcomes are handled.
- Total refunded plus reserved funds never exceed refundable amounts per domain rules.
- Zero executions originated from out-of-scope paths or incompatible workers.

Reconciliation queries must distinguish final data from eventually converging data. An unsent outbox row within the allowed processing window is not a violation; a second contract-violating provider reference for the same operation is a critical signal. Checks may lag behind effects, so specify detection latency and owners.

### 6.3. Define stop criteria before opening a cohort

Never wait until dashboards show anomalies to agree on what warrants stopping. Release records must distinguish:

| Signal type | Prepared action |
|---|---|
| Confirmed violation of critical invariant | Halt expansion; close effect-creating paths in affected scope and open incident response |
| Unable to observe required decisions/outcomes | Hold or shrink cohort; restore evidence before continuing |
| Rising valid rejections or backlog above budget | Hold cohort, analyze reasons and capacity; never disable guards |
| Rising unknown provider outcomes | Curb new dispatches per runbook; prioritize reconciliation and retry inspection |

Count, ratio, backlog age, and observation window thresholds must be set by each system according to impact and traffic. For confirmed unauthorized refunds, do not wait for statistical significance before isolating the faulty path. Conversely, an un-reconciled counter spike alone does not prove unauthorized disbursements occurred.

## 7. Checklist for shadow, canary, and scope expansion

### 7.1. Shadowing must have a non-mutating boundary

In shadow mode, the active policy still drives actions; the candidate policy only computes comparison outcomes on authorized data. Shadow branches must never record approvals, reserve limits, write outbox items, call providers, or alter real results via shared caches.

If the candidate policy requires facts absent from the old policy, the result must reflect missing facts rather than defaulting to allow. Record discrepancies by reason and scope to explain them: r9 rejecting a single-checker request is expected above threshold, whereas rejecting every VND request from misreading currency units is a config bug.

Shadowing evaluates decision differences. It does not prove new transitions, DB constraints, retry paths, or provider interactions work, because those were not executed in the candidate branch.

### 7.2. Cohorts must remain stable per workflow

Random per-request percentage canarying can cause approval to use r8 and execution to use r9 without a transition contract. Choose an appropriate cohort unit like tenant or workflow, assign groups server-side, and persist bindings needed to process retries and consumers consistently.

Feature flags protect only when every relevant effect-creating path checks or receives bindings from an authoritative boundary. Never trust client-sent `useNewRule` headers. Flag caches also need stale-version detection and unavailable-config handling, especially for kill switches requiring fast effect.

A deployment sequence to include in checklists:

1. Expand schema and deploy code/workers understanding the new contract, without activating r9 yet.
2. Verify all relevant writers/consumers are compatible or blocked from r9 scope.
3. Run shadow if applicable and explain significant discrepancies.
4. Activate a limited cohort; verify real policy enforcement at both APIs and workers.
5. Observe all processing paths including completion, timeouts, retries, reconciliation, and delayed jobs.
6. Expand after evaluation gates have evidence and accountable sign-off.
7. Close transition phase once legacy data, queues, and replay paths are handled per contract.

Observation intervals are more than waiting a few minutes. With low traffic or rare high-value refunds, a few error-free minutes may never exercise critical branches. Combine pre-release testing with representative operational evidence, and document what remains unobserved.

## 8. Checklist for stopping flows, rollback, and recovery

### 8.1. Kill switches must stop the right effects

Runbooks must pinpoint where blocking occurs: accepting new executions, publishing outbox items, workers calling providers, or a tenant/action scope. Specify how commands already past that boundary proceed. A flag hiding only a UI button does not stop APIs, queues, or jobs from sending.

When pausing new effects, keep valid result-intake and reconciliation paths running if design permits. Disabling callbacks too can prevent recording refunds the provider already executed. Never purge outbox or DLQ entries merely to clear dashboard backlogs; preserve operation IDs and recovery evidence.

Stopping also faces races: workers may have read flags before the stop command. Checklists must describe propagation latency, in-flight dispatches, and how they are identified. If using epoch/fencing to revoke send rights, verify components at the dispatch boundary genuinely enforce it; merely logging epochs does not stop old workers.

### 8.2. Code rollback does not erase business effects

| Component | Decisions required during rollback |
|---|---|
| Binary | Does the previous version understand created states, fields, and messages? |
| Policy | Does reverting to the old rule reopen an abuse path r9 just closed? |
| Schema | Keep expansions or run separate migration; are old writers still safe? |
| Pending executions | Continue under old binding, hold for handling, or migrate with evidence? |
| Provider/ledger | Reconcile occurred effects and book adjustments per which business rule? |
| Evidence | Are decision history, versions, and operation links preserved? |

In the r9 example, reverting binaries to a single-checker version may restore availability while dropping the new approval requirement. Without an equivalent guard, the operational choice may be holding executions in that scope and rolling forward rather than reopening r8.

Never restore the entire database from pre-release and assume the provider rolled back to that point too. Local data would lose links to real occurred effects, risking duplicate sends. When compensation is needed, use identifiable, authorized, audited adjustment operations—never rewrite history as though the incident never happened.

### 8.3. Recovery sequence for a logic defect

1. Isolate the effect-causing path and record affected time window, policy, cohort, and workers.
2. Preserve evidence and operation lists, including cases with undetermined outcomes.
3. Reconcile local data with provider/ledger; separate completed, terminally failed, and still-reconciling items.
4. Prepare a fix or safe guard hold; repair corrupted data via authorized, logged repair flows.
5. Verify reopen criteria against the fix, data, and backlogged commands—not only freshly started processes.
6. Reopen in controlled scope, monitor delayed effects, and finish resolving held operations.

Replay is a business action capable of causing effects, not a harmless ops command. Specify whether replay resumes an old operation or creates a new one, which key it keeps, and which policy it uses. Never swap operation IDs to dodge deduplication errors or force a request through.

## 9. Logic-attack test matrix requiring evidence

The table below is an application test plan, not results run against any specific environment. Each case must inspect responses, mutations, outbox items, and simulated/reconciled effects; a rejected response does not prove a transaction left no corrupted data behind.

| Scenario | Business expectation | Evidence to retain |
|---|---|---|
| Call execute directly without sufficient approvals | Reject execution and emit zero send intents | State, operation/outbox, and reason code |
| Amount at threshold and one contract unit above | Apply `greater_than` operator, exact currency, and unit | Server data, policy, required checker count |
| Edit amount or recipient after approval | Old approval cannot execute new content | Before/after revision/binding, guard outcome |
| Maker uses another account with same person identity to approve | Not counted as independent checker | Trusted identity mapping and approval record |
| Tamper with tenant/request ID in URL or body | Cannot read/modify out-of-scope object | Authorization result and two-tenant data check |
| Revoke grant while execution is pending | Obey defined effective timing | Revocation timestamp, permission binding, execution decision |
| Two checkers or two executions race | Cannot exceed allowed transitions, operations, or limits | Transaction timeline and final committed state |
| Two distinct requests race for remaining aggregate limit | Total protected under concurrency | Balance/reservation and outcomes of both transactions |
| Same key different payload; different key same operation | Cannot alter key content or spawn duplicate execution | Key/fingerprint mapping and business constraint |
| Provider accepts call then worker times out/crashes | Preserves reconciliation; never sends new operation blindly | Provider reference/key, local state, recovery path |
| Duplicate, forged, or out-of-order callbacks | Accept only valid sources; never double-credit or regress state | Callback auth, dedup, and transition history |
| Old worker receives r9 message | Creates no effect under partial policy understanding | Quarantine/rejection or proof command was not accepted |
| Legacy API, batch, repair tool tries to skip guard | Guard holds or path is blocked within scope | Test per entry path and post-run mutation check |
| Config/policy or auth dependency outage | Failure behavior matches contract, never falls back to allow | Reason, response/state, and alerts |
| Cohort stopped then late retry/DLQ arrives | Cannot bypass stop; old operations use exact identity | Cohort/policy binding and replay trail |

Race tests must use synchronization points creating real contention; running two requests sequentially proves nothing about concurrency safety. For external effects, provide a provider simulator capable of reproducing timeouts after acceptance and late callbacks. Never create real production refunds merely to check off a checklist item.

## 10. Checklist template for release records

This template gathers decision gates; earlier sections explain how to evaluate each item. All initial results are **not evaluated** until release-specific evidence exists. Roles in the table must map to concrete people/teams in your organization.

| ID | Mandatory condition before corresponding gate | Release-bound evidence | Accountable role |
|---|---|---|---|
| P01 | Action, scope, invariants, and threshold operator defined | Rule contract and boundary examples | Business owner and service team |
| P02 | Actors, tenants, objects, identity, and exceptions have trusted sources | Permission mappings and scope test cases | Service team and auth owners |
| P03 | All effect-creating entry paths controlled | Inventory of routes/consumers/tools and test results | Service team |
| P04 | State, revision, and approval bindings enforced | Step-skip, content-edit, and race tests | Service team and QA |
| P05 | Transactions protect needed aggregate resources | Concurrency design and race results | Service and data teams |
| P06 | Operations/keys/fingerprints/retention have deduplication contracts | Retry, conflicting-key, duplicate-execution cases | Service team |
| P07 | Provider timeouts, callbacks, and reconciliation handled | Failure scenarios and recovery evidence | Integration team |
| P08 | Code, schema, policy, config, and workers compatible | Version manifest, migrations, mixed-version checks | Release and data teams |
| P09 | In-flight requests, outbox, queues, and DLQs handled | Scope inventory and transition contract | Service and ops teams |
| P10 | Audits, metrics, reconciliation, and alerts observable | Dashboards/queries, access controls, alert owners | Ops team |
| P11 | Cohort, shadow, expansion, and stop criteria defined | Activation plan and impact-based criteria | Release team and business owner |
| P12 | Kill switches, rollback/roll-forward, and repair viable | Runbooks, drill results, authorized personnel | Ops and service teams |
| R01 | Pre-cohort: runtime actually uses right artifact/policy | Version observations across APIs, workers, and data bindings | Release team |
| R02 | Pre-expansion: zero unresolved critical violations | Reconciliation, reasons, backlog, and representative canary outcomes | Release gate owner |
| R03 | Pre-transition-close: delayed effects and legacy commands handled | Remaining operations/queues list with assigned owners | Service and ops teams |

For every row, add result, timestamp, evidence link, and action when unmet. Never mark P01–P12 passed based on one green build. Never forget R03 merely because traffic hit 100%.

A minimal decision record can look like:

~~~yaml
# Illustrative template; does not assert any environment has passed.
change_id: refund-two-checkers-example
candidate_policy: refund.execute.r9
artifact_identity: TO_BE_RECORDED
schema_compatibility_evidence: TO_BE_LINKED
cohort_definition: TO_BE_RECORDED
in_flight_contract: TO_BE_LINKED
gate: before_first_cohort
result: NOT_EVALUATED
required_evidence:
  - invariant_and_scope_contract
  - attack_and_concurrency_scenarios
  - mixed_version_and_migration_checks
  - idempotency_and_provider_reconciliation
  - observation_stop_and_recovery_readiness
open_blockers: TO_BE_ASSESSED
decision_owner: TO_BE_ASSIGNED
observation_window: TO_BE_DEFINED
stop_action: TO_BE_LINKED
recovery_runbook: TO_BE_LINKED
~~~

### 10.1. Example decision when one condition is missing

Suppose pre-release verification shows the r9 API requires two checkers, but an r8 consumer can still pull commands from the same queue and call the provider checking only `APPROVED` state.

Rows P08/P09 fail even though HTTP cases are all green. The decision is not to activate r9 anywhere the old consumer can process. Required work is upgrading the consumer or establishing an enforcement barrier preventing it from receiving/executing r9 operations, then adding queue-path evidence. Adding an alert on the old consumer does not substitute for blocking effects.

If during canary an execution enters an unknown state after a provider timeout, do not immediately conclude r9 failed or the operation failed. Preserve the operation ID, reconcile per runbook, and evaluate defined stop criteria. If duplicate contract-violating refunds are confirmed, isolate the faulty path, halt expansion, and handle occurred effects—never "fix" by deleting a local row.

## 11. Blind spots checklists often hide

- **Testing only UI flows:** missing legacy APIs, consumers, callbacks, and repair tools.
- **Checking only roles:** failing to bind actors to tenants, objects, maker/checker separation, and revisions.
- **Assuming transactions equal safety:** missing aggregate resources, races, or provider calls outside transactions.
- **Assuming idempotency keys allow arbitrary retries:** failing to check scopes, fingerprints, retention, or operation identity.
- **Zero shadow diffs leading to full rollout:** lacking proof of transitions, retries, and recovery execution.
- **Low canary errors treated as pass:** unaware whether high-value branches, delayed jobs, or timeouts ever ran.
- **Equating rollback with reverting binaries:** forgetting old policies, new data, and provider-executed disbursements.
- **Using admin privileges to bypass rules during backlogs:** turning an ops issue into business logic abuse.
- **Marking pass without evidence:** leaving future on-call staff unable to verify which versions and scopes were tested.

A useful production rule checklist traces from invariants to enforcement points, concrete evidence, and operational actions. In business logic security, criteria to continue releasing are preserving permissions, states, values, effect counts, and unknown-outcome handling; green health checks supply only part of the evidence.
