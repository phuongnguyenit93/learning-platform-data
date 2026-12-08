# Testing recovery and reconciliation (Recovery reconciliation test)

In the **Failure Testing** chapter of business logic security, a dangerous situation occurs when a system completes only part of its work: a provider completed a refund yet the application lost the response, a transaction committed yet the client timed out, or a worker sent a command and stopped before recording the result.

A **Recovery reconciliation test** verifies the ability to gather evidence back, determine what work actually happened, and bring data into alignment with business truth. Recovery must preserve business invariants, object-level authorization, state machines, transactions, and idempotency; missing information must never become a reason to create extra financial effects.

This lesson uses a refund flow as an example because it highlights partial failures and the consequences of bad retries. States, amounts, identifiers, and adapters are synthetic models for test environments, not mandatory specifications for every payment system.

## 1. Distinguishing recovery, reconciliation, retry, and compensation

### 1.1. Each activity answers a different question

| Activity | Core question | Example |
|---|---|---|
| Recovery | How to safely resume or finish interrupted work? | Worker resumes committed work after restart |
| Reconciliation | Do data sources agree on the same business operation? | Comparing refund intent, provider transaction, and internal postings |
| Retry | Should a step be retried under a locked-in contract? | Resending the same intent with the same still-valid idempotency key |
| Compensation | Should a new business operation address the consequences of an earlier one? | Creating an approved adjustment after a confirmed discrepancy |

Reconciliation may conclude simply by recording an outcome that already happened, without sending more external commands. Compensation is a new action with its own permissions, conditions, and audit trail; it does not erase the impact or history of the prior transaction.

### 1.2. A timeout is missing information about the outcome

Consider the sequence:

```text
Application reserves 40,000 VND
    ↓
Sends refund intent to provider
    ↓
Provider completes successfully
    ↓
Response lost; application stays in uncertain state
```

If the application treats the timeout as a definitive failure, releases the reservation, and creates a new refund, the customer can be refunded twice. If the application keeps the uncertain state forever with no reconciliation mechanism, funds or limits can remain stranded.

Tests must demonstrate both **safety** during the uncertain period and **termination capability** once sufficient evidence arrives under specified operational assumptions. A retry returning `200` is not enough to prove both.

## 2. Specifying the recovery contract before injecting faults

### 2.1. Business identity must survive restarts

A refund intent needs a durable identifier, accepted content, and a link to the original transaction:

```text
tenant + order + refundIntent
    ├─ initial actor and authorized decision
    ├─ amount + currency + related policy/snapshot
    ├─ idempotency scope/key or business reference
    ├─ processing attempts
    └─ provider transaction once determined
```

A new attempt must not silently turn into a new monetary intent. Provider references must carry sufficient scope, such as provider and merchant account, if transaction IDs are unique only within that scope.

Do not use `traceId` as the unique business identity: retries or callbacks typically carry different traces. Also avoid matching transactions solely by amount and nearby timestamps; multiple legitimate transactions may share those attributes.

### 2.2. States must represent uncertainty

A minimal model can use:

| State | Meaning and conditions |
|---|---|
| `PENDING` | Intent accepted, funds reserved; final outcome not yet recorded |
| `SUCCEEDED` | Matching success evidence exists with corresponding internal entries |
| `FAILED_FINAL` | Final failure confirmed per contract; no monetary effect to record and reservation handled |
| `REVIEW` flag/task | Conflict or insufficient conditions for auto-fix; requires exception workflow |

`REVIEW` can be a separate queue or flag rather than a state replacing the entire state machine. It must preserve existing information and risk scope instead of deleting original financial state.

Real systems may distinguish `RESERVED`, `SENT`, `UNKNOWN`, `SETTLED`, or additional states. Oracles must align with the real model, including which steps commit atomically and which permit intermediate states.

### 2.3. Invariants to preserve during and after recovery

Let `R` be total refundable amount, `F` be successfully refunded amount, and `P` be currently reserved amount:

```text
F >= 0
P >= 0
F + P <= R
```

Additional rules typically required:

- One intent produces only the number of monetary effects permitted by contract; e.g., one refund per refund intent in this model.
- Amount, currency, tenant, order, and funding source must match authoritative accepted data.
- One provider transaction must not be recorded as two independent internal refunds outside design.
- Converting a reservation to refunded must neither double-count the amount nor lose track of consumed capacity.
- Retries, callbacks, and recovery jobs must not regress a succeeded state based on a stale event.
- Every data repair requires an evidence source and audit trail; never delete postings to make totals look balanced.
- Recovery tools must not cross tenants or self-grant authority to execute new business actions.

With `R = 100,000`, `F = 30,000`, `P = 40,000`, the remaining amount is 30,000 VND. When the provider confirms 40,000 was refunded, expected values are `F = 70,000`, `P = 0`; remaining stays 30,000. Do not release the reservation back to 70,000 available before recording the refunded amount.

## 3. Injecting faults at the exact boundary to prove

### 3.1. Interruption-point matrix

| Fault point | What to observe during recovery |
|---|---|
| Before committing intent/reservation | No external work treated as accepted if transaction rolls back |
| Commit occurred, database/client response lost | Look up by business identity; do not create a replacement intent solely on timeout |
| After committing reservation and outbox, before dispatch | Worker after restart finds the durable work item |
| After sending command, before knowing if provider accepted | Uncertain outcome preserved properly; do not release funds or generate new keys arbitrarily |
| Provider succeeds, response lost | Reconciliation finds the existing transaction; does not refund extra |
| Provider succeeds, local recording commit fails | Recovery records outcome idempotently |
| Local success committed, message ACK not sent | Redelivery creates no duplicate postings or monetary effects |
| Reconciliation job stopped mid-batch | Resuming neither skips records nor reapplies illegally |
| Old local snapshot/backup restored in test scenario | Reconciliation does not use stale outbox to re-send effects already existing externally |

Each fault point needs a signal showing the test actually passed that checkpoint. An exception thrown before calling the provider does not test the case where the provider succeeds while the application loses the response.

### 3.2. Simulating both external success and lost responses

The fake provider should persist state within the test scenario's scope, able to:

- Accept the same business reference multiple times per the contract's idempotency semantics.
- Record a successful transaction and then return a timeout to the caller.
- Have lookups return no visible effect immediately, if the contract includes that latency.
- Deliver duplicate or out-of-order callbacks.
- Distinguish final declines from uncertain outcomes.

A mock that merely throws a timeout without storing anything cannot simulate occurred effects. For local database restore scenarios, the fake provider must keep the external history under test; resetting both sources to empty destroys the discrepancy condition.

## 4. Gathering evidence and choosing authoritative sources

### 4.1. Which source decides what?

| Source | Authoritative info within contract scope | What NOT to infer automatically |
|---|---|---|
| Accepted refund intent/snapshot | Approved amount, currency, order, tenant, and business context | Does not prove money actually left |
| Provider and appropriate reports/lookups | External transaction, status, and that transaction's amount/currency | Success does not prove the original command was properly authorized |
| Internal postings/ledger | How the application recorded effects | Does not prove provider lacks off-ledger transactions |
| Outbox/inbox/attempt history | Committed work, received events, and attempts | `SENT` or ACK alone is not proof of successful refund |
| Workload journal/test audit | What was sent and which fault point fired | Client-side timeout does not prove rollback |

The provider is the source of evidence for effects it executed; it does not replace policy on what is eligible for refund. If the provider shows an amount differing from the approved amount, handle the mismatch rather than silently editing the approved snapshot to match.

### 4.2. `NOT_FOUND` must be interpreted by lookup contract

Not finding a transaction can stem from querying the wrong merchant account, wrong reference, lagging read source, history retention windows, or an external system not yet updated. A single `404` or empty result does not prove zero effect and safety to send a new command.

Automatic retries require defining lookup semantics, whether old commands might still process, idempotency scope/duration, and how to rebind to the same intent. If conditions are not met, retain the uncertain outcome, schedule further lookups, or escalate per policy.

If an external idempotency key has outlived its protection window, resending the same key string may no longer carry the same meaning. Recovery tests after long outages must cover this case; do not treat "unchanged key" as sufficient proof of safety.

### 4.3. Choosing cutoffs and sufficiently consistent snapshots

Reading intent state, reservations, and postings from different points in time can assemble a combination that never existed. Use appropriate snapshot semantics for internal checks; state replica lag explicitly if reading from replicas.

Database and provider rarely share a single read transaction. Reconciliation must track intents up to a sufficiently trustworthy cutoff, or use contract-defined watermarks/windows. Record query time, evidence source, and data version to know whether a decision still applies at execution time.

## 5. Building the recovery decision table

| Local state and external evidence | Appropriate action per illustrative model |
|---|---|
| `PENDING`, provider terminal success, matching identity/amount/currency | Record local success and convert reservation in transaction; do not resend refund command |
| `PENDING`, provider confirms final failure for exact intent | End as failed and release reservation exactly once |
| `PENDING`, provider still processing or insufficient evidence | Keep non-terminal state and reservation per policy; continue reconciling |
| `SUCCEEDED`, matching provider transaction, postings and reservation valid | Create no new effect; verify and log audit check if needed |
| `FAILED_FINAL`, provider confirms final failure, no remaining effect/reservation | Create no new monetary operation |
| Local terminal state conflicts with confirmed provider outcome | Route to exception flow; keep trail and prevent blind retries |
| Provider transaction has wrong tenant/merchant/reference or amount/currency | Do not auto-attach or record to this intent; investigate mismatch |
| Multiple successful transactions for an intent allowing only one refund | Record duplicate-effect incident; do not hide by taking only the latest transaction |
| Provider transaction cannot link to any valid intent | Reconcile identity and origin; do not fabricate dummy intents to force pairing |

This table separates **recording confirmed facts** from **creating a new effect**. If ledger adjustments or compensation are needed, that is a separate process with its own authority and audit, tested for limits, approvers, and idempotency.

## 6. Designing the oracle: what evidence passes or fails a test?

An oracle is the rule set determining whether a test outcome is right or wrong. For recovery, the oracle must inspect both internal data and external effects, plus convergence conditions. Checking only terminal `SUCCEEDED` misses double refunds or missing ledger postings.

### 6.1. Preparing independently reconcilable data

Use a predetermined dataset:

```text
tenant:              tenant-A
merchant account:    merchant-A
order:               order-42
refund intent:       refund-17
approved amount:     40,000 VND
refund limit R:      100,000 VND
previously refunded F: 30,000 VND
initial reserved P:  0 VND
business reference:  tenant-A/order-42/refund-17
```

Store amounts in exact representations per agreed currency unit; never use floating-point numbers to compare money. The fixture must create the 30,000 already-refunded record with the underlying data the oracle checks, not merely set a total variable.

Upon accepting `refund-17`, reserved increases to 40,000; after confirming success, reserved drops to 0 and total refunded rises to 70,000. Remaining refundable is 30,000 at both checkpoints. These numbers are derived from the approved scenario, never taking the application's final state as its own expectation.

### 6.2. Layer-by-layer verification

| Verification layer | Evidence to read | Pass condition for this success scenario |
|---|---|---|
| Business decision | Intent and approved snapshot | Preserves tenant, order, amount, currency, and intent identity |
| External effect | Actual transaction history of fake provider or suitable sandbox | Exactly one successful 40,000 refund for the exact intent |
| Internal recording | Posting/ledger entry group per design | Exactly one refund-effect entry for `refund-17`, accurate amount |
| Limits | Reservations and refunded total | `F = 70,000`, `P = 0`, remaining refundable 30,000 |
| State machine | Intent, version, and transition history | Ends `SUCCEEDED`; stale events do not regress state |
| Durable work | Outbox, inbox, retry/reconciliation work items | Work confirmed processed or validly scheduled; nothing dropped |
| Traceability | Reconciliation decision and evidence source | Explains which actor/mechanism resolved it based on which transaction |

One effect entry may comprise multiple debit/credit lines. Therefore, count **business posting groups** per the ledger model rather than asserting every system has exactly one ledger row.

Request count to the provider also differs from monetary effect count. Multiple requests with the same identity can be valid under an idempotency contract. Oracles must count actually succeeded transactions and verify identity/content per request; reconciliation steps that merely record a known outcome must not emit extra refund commands.

### 6.3. Distinguishing runtime safety from post-fault convergence

**Safety** must hold at observable checkpoints: while outcome is uncertain, never release reservations wrongly; never exceed limits; never double-record; never touch other-tenant objects. For an atomic step, check committed state before/after the transaction rather than treating temporary in-transaction assignments as published data.

**Convergence** requires explicit preconditions, e.g., provider makes terminal results queryable, database is healthy, workers receive run turns, retries remain within budget, and no new contention alters the scenario. In a deterministic test environment, you might require completion within at most five runs once those conditions hold. Five is an illustrative test budget, not a general production SLA.

If the provider remains unable to determine the outcome, the test may legitimately end in `PENDING` with the reservation, ongoing schedule, and policy-compliant alerts. Merely transitioning to `REVIEW` does not erase an unknown financial obligation. Tests must confirm exception records exist with handling metadata, not pass simply because a job exited.

## 7. Core scenario: provider succeeds then worker loses response

### 7.1. Controlled breakpoint progression

```text
1. Accept refund-17 and commit reservation + dispatch work item.
2. Worker sends command with stored business identity and idempotency key.
3. Fake provider commits one 40,000 VND transaction successfully.
4. Block/drop response before application records success.
5. Stop worker; keep database and fake provider history intact.
6. Start fresh worker using only durable stores.
7. Make provider lookup expose the committed success result.
8. Run reconciliation: verify evidence then commit local recording.
9. Redeliver message/callback and run reconciliation multiple additional times.
10. Verify full oracle, including external monetary effects.
```

At step 4, prove the provider recorded the transaction before triggering timeout or stopping the process. Use test-harness barriers/latches: provider signals commit, test confirms the checkpoint, then drops the response. Waiting an arbitrary duration before killing the worker easily yields flaky tests that sometimes miss and sometimes hit the fault point.

Restarting must wipe caches, in-memory locks, and process variables of the old worker. A test that merely reinstantiates a service object while sharing in-memory success state does not prove recovery from durable storage.

### 7.2. Java-style pseudocode for the test harness

The snippet below specifies a test protocol, not standalone runnable code. `harness`, `provider`, `assertThat`, and fixtures must be backed by the project's test infrastructure. The test clock is controlled to avoid real backoff waits.

```java
void recoversProviderSuccessWithoutAnotherRefund() {
    var fixture = fixtures.approvedRefund(
        "tenant-A", "merchant-A", "order-42", "refund-17",
        100_000L, 30_000L, 40_000L, "VND"
    );

    // This policy applies only to refund-17's refund command.
    // Provider stores transaction first, then adapter drops reply.
    provider.forReference(fixture.businessReference())
            .commitSuccessThenLoseReply();

    harness.acceptApprovedIntent(fixture);
    assertThat(harness.reservedAmount(fixture.order())).isEqualTo(40_000L);

    harness.dispatchUntilProviderCommittedThenStopWorker();

    // Verify fault preconditions before starting recovery.
    assertThat(provider.successfulRefundCount(fixture.businessReference()))
            .isEqualTo(1);
    assertThat(harness.intentState(fixture.intent())).isEqualTo(PENDING);
    assertThat(harness.refundPostingGroupCount(fixture.intent()))
            .isEqualTo(0);
    assertThat(harness.reservedAmount(fixture.order())).isEqualTo(40_000L);

    harness.startFreshWorkerWithSameDurableStores();
    provider.makeCommittedResultVisibleToLookup(fixture.businessReference());
    long commandsBeforeReconciliation = provider.refundCommandCount();

    // Each turn advances clock to due work then runs worker.
    harness.runDueReconciliationUntilTerminal(fixture.intent(), 5);

    assertThat(harness.intentState(fixture.intent())).isEqualTo(SUCCEEDED);
    assertThat(harness.refundPostingGroupCount(fixture.intent()))
            .isEqualTo(1);
    assertThat(harness.refundPostingAmount(fixture.intent())).isEqualTo(40_000L);
    assertThat(harness.totalRefunded(fixture.order())).isEqualTo(70_000L);
    assertThat(harness.reservedAmount(fixture.order())).isEqualTo(0L);
    assertThat(harness.remainingRefundable(fixture.order())).isEqualTo(30_000L);
    assertThat(provider.refundCommandCount())
            .isEqualTo(commandsBeforeReconciliation);

    harness.redeliverOriginalMessage(fixture.intent());
    harness.deliverVerifiedSuccessCallbackTwice(fixture.intent());
    harness.runReconciliationAgain(fixture.intent());

    assertThat(provider.successfulRefundCount(fixture.businessReference()))
            .isEqualTo(1);
    assertThat(harness.refundPostingGroupCount(fixture.intent()))
            .isEqualTo(1);
    harness.assertAcceptedIdentityAndAmountsUnchanged(fixture);
    harness.assertNoOutstandingReservation(fixture.intent());
    harness.assertRecoveryDecisionHasEvidence(fixture.intent());
}
```

Assertions before restart prevent false passes where no command was ever sent or local recording finished before fault activation. Assertions after event redeliveries prove outcome stability under repeated processing.

After the first reconciliation pass, read internal datasets together via an appropriate snapshot to verify states and totals. If ledger posting has a separately specified asynchronous step, replace instant assertions with bounded condition waits per milestone while continuing to check safety invariants during the transition.

### 7.3. Variants to isolate into separate tests

- Provider confirms final failure: zero successful refund transactions, zero successful refund postings, reservation released exactly once.
- Provider still processing: keep non-terminal state and send no replacement intent; once terminal outcome arrives, system follows the right branch.
- Provider succeeds while local recording transaction rolls back: rerun using same evidence, no partial recording and no new refund created.
- Local commit succeeds while worker loses commit confirmation: read durable state before deciding action; do not rely solely on exceptions.
- Lookup initially sees no result then sees success: neither release funds nor create new keys during the observation gap.
- Old command still processing when lookup returns empty: test must simulate that command succeeding afterward, avoiding assumptions that empty means safe to send new.

## 8. Concurrency: callbacks, retries, and reconciliation racing on one intent

### 8.1. Inducing a race at the decision-application step

Let reconciliation worker A, reconciliation worker B, and a callback handler all see `PENDING` and hold success evidence. Pause all before the write step, then resume them in varied orders.

Required outcomes:

- Only one conversion of reservation to refunded for the intent.
- One valid business posting group; remaining paths recognize the already-applied outcome.
- No negative reservations; totals never incremented two or three times.
- No path skips checking tenant, merchant account, identity, amount, and currency just because another path checked earlier.
- Stale events about in-progress state do not overwrite confirmed success.

Row locks or version-based conditional updates can protect internal mutations. Unique constraints on business identity and scoped provider transaction prevent duplicate recording at the database level. Every mechanism must be tested over the data scope it actually protects; a unique key on postings does not stop two out-of-process commands from creating two monetary transactions.

### 8.2. Previously read decisions may already be stale

Suppose A reads the intent at version 7 and queries the provider. Meanwhile, callback B records success and advances the intent to version 8. When A returns, it must re-check applicability inside the transaction or use versioning to detect that data changed.

Pseudocode for the recording step can take the form:

```text
evidence = query_provider(stored_identity)
verify_source_and_attributes(evidence)

BEGIN TRANSACTION
    read_and_lock_intent_and_required_limit_data()
    recheck_tenant_identity_amount_currency_and_applicability()

    if this_outcome_was_already_validly_applied:
        create_no_new_postings_or_effects()
    else if current_state_permits_recording:
        write_posting_group_with_identity_constraint()
        convert_reservation_to_refunded()
        update_state_and_decision_audit_trail()
    else:
        record_exception_per_policy()
COMMIT
```

This models internal changes sitting inside the same database transaction. If the ledger is a separate service, specify forwarding protocols, durable work items, and oracles for each side separately; a local transaction cannot be called atomic across both services.

Do not hold a database transaction open across network calls just to make diagrams look sequential. Placing network calls outside transactions creates a contention window; tests must prove how re-checks and idempotency contracts handle that window.

### 8.3. Stale worker continues running after losing job ownership

Let A acquire a lease and hang; the lease expires, B takes over; then A resumes. Verify the stale worker neither overwrites newer outcomes nor marks completed a job it no longer owns.

Fencing/version tokens protect only resources that actually enforce the token. A provider unaware of internal tokens will not reject stale-worker commands on its own. Thus preventing external duplicate effects still requires business identity and proper provider contracts; leases alone do not prove financial safety.

## 9. Batch reconciliation and backup recovery

### 9.1. Do not let checkpoints hide unprocessed records

Create a batch containing multiple intents: already-matched intents, intents needing recording, intents needing re-lookup, and one malformed record. Stop the job before/after committing individual intent fixes, before/after updating checkpoints, and before job ACK.

After restart, inspect **every identity in the expected dataset**, rather than comparing only processed record counts. Double-counting one intent can offset a skipped intent if an oracle looks only at totals.

Checkpoints must not drop pending records from subsequent runs. If advancing a checkpoint past a waiting record, a durable work item must still exist to revisit that record. When re-processing after a pre-checkpoint crash, application logic must be idempotent. Repairs and checkpoints stored in separate systems need specified durability guarantees so work is not lost; never assume they commit atomically together.

Also verify scenarios:

- One bad record does not block all remaining records from progressing; bad records route to an exception stream with identity and cause.
- Cursors have stable ordering and clear handling for new or updated records. Scanning by mutable timestamps without tie-breakers or backfill scans can unintentionally skip or repeat items.
- Hitting rate limits or network drops does not mark reconciliation succeeded.
- Overlapping two batch runs do not apply the same discrepancy twice.
- Exhausting retries does not make work vanish; durable follow-up states or exceptions exist per policy.

### 9.2. Restoring a local database does not restore external time

A backup-recovery scenario needs three clear points:

```text
t0: Take local backup; refund-17 does not exist in backup yet.
t1: Live system accepts refund-17; provider completes 40,000.
t2: Restore local DB to t0; provider still retains t1's transaction.
```

Scanning only `PENDING` intents inside the restored database will not find `refund-17`. Tests must verify detection of off-ledger transactions via the provider, transaction reports, or an independent durable log by design.

Reconciliation must therefore run two-way: **local -> provider** to confirm known intents, and **provider -> local** to discover unpaired effects. Backfill windows must cover potential data loss intervals plus publication delays required by contract. Never reuse a watermark newer than restored data without an appropriate rescan mechanism.

Another variant is a backup containing an intent and unsent outbox while the provider already processed it after the backup timestamp. Upon restore, the outbox may be replayed. Tests must prove replay creates no extra refunds, even when downtime exceeds external idempotency retention. If the design lacks evidence to guarantee safety automatically, the right outcome is blocking resends and routing to reconciliation/exceptions per policy.

Run backup restores in an isolated environment paired with a fake provider or authorized sandbox account. Use synthetic data; never connect an old backup to live money endpoints in test scenarios.

## 10. Testing abuse of recovery paths

Recovery paths often execute under broad-privilege service accounts. They must restore **validly accepted intents** while enforcing current business restrictions applicable at execution time. Never use actor permission changes to deny money that already went out; likewise never use an old decision to legitimize a new monetary command.

| Logic abuse scenario | What must be proven |
|---|---|
| Tenant B user requests reconciling tenant A's `refund-17` | Object-level authorization blocks unauthorized access/mutation; no info leaked from lookup results |
| Same reference appears across two merchant accounts | Only properly scoped data binds to the intent; matching ID alone is insufficient proof |
| Recovery request sends amount/currency differing from approved snapshot | Input does not alter approved amount or spawn a new command |
| Forged callback, wrong signature, or wrong source per adapter contract | Never used as grounds for recording funds; enforce channel-appropriate verification |
| Validly signed callback with wrong intent/amount/currency | Blocked or routed to exceptions; source authenticity does not replace content validation |
| Operator clicks recover repeatedly or sends two concurrent requests | Single decision applied with idempotent semantics; effects not multiplied |
| Recovery API accepts arbitrary `SUCCEEDED` or reservation releases | Cannot bypass evidence, state machine, or exception-handling permissions |
| Retry swaps keys to bypass content conflicts | Does not turn the same intent into a new refund; conflict reported and investigated |
| Reconciliation report shows multiple succeeded transactions for one intent | Exposes full incident; never merges/deduplicates away proof that funds left twice |
| Original actor's permissions revoked after intent acceptance | Behavior follows locked-in contract for recording old outcomes vs new execution steps; separate tests for each |

If manual repair features exist, tests must distinguish permissions for **viewing discrepancies**, **applying repairs**, and **approving adjustments** under the real authorization model. Dry runs must produce inspectable proposals without issuing monetary commands or mutating business data. Audits of applied fixes must retain identity, reason, evidence, and executing principal/mechanism; never log credentials or unnecessary sensitive data.

## 11. Organizing the test suite and failure evidence

### 11.1. Separate scopes to know what tests prove

| Scope | Primary goal | Caveat to remember |
|---|---|---|
| Decision-table tests | Cover combinations of state, evidence, permissions, and allowed actions | Prove neither commits, locks, nor real crashes |
| Database and fake-provider integration tests | Verify rollbacks, uniqueness, reservations, replays, and deterministic fault points | Fakes are accurate only for modeled contract aspects |
| Process stop/restart tests | Verify durable data and loss of in-memory state | Must prove the stop occurred at the intended fault milestone |
| Authorized-sandbox adapter tests | Verify identity mapping, idempotency, lookups, and callbacks against real contracts | Do not assume sandbox mirrors all production behaviors or latency |
| Isolated backup-restore drills | Verify lost records, outbox replay, backfill scans, and off-ledger transactions | Must keep external history independent of restored local state |

A compact suite should cover at least: succeeded with lost response; final failure; uncertain; local recording rollback; concurrency; out-of-scope data; post-restart replay; batch crashes; lost-intent recovery; and outages exceeding modeled idempotency retention.

### 11.2. Retaining enough data to reproduce

When a test fails, reports should include:

- Tenant/merchant-scoped identity and scenario code; use synthetic identifiers or masked sensitive data.
- Intended fault point and confirmation that the milestone was actually reached.
- States before fault, after restart, and after each relevant reconciliation pass.
- Provider transactions, posting groups, reservations, outbox/inbox, and checkpoints.
- Event/attempt sequence and harness-controlled order; random seed if schedules were generated.
- Violated oracle: e.g., "two succeeded transactions for one intent" rather than merely "expected true."

Tracking age of uncertain intents, stranded reservations, discrepancies, off-ledger transactions, and overdue exceptions tests observability. Aggregate metrics help spot problems; they do not replace per-identity checks because multiple discrepancies can cancel out in totals.

### 11.3. Reasons tests pass falsely

- Resetting provider at the same time as database, erasing discrepancies needing reconciliation.
- Asserting only HTTP status or intent state while ignoring external transactions and internal ledgers.
- Injecting timeout before provider receives the command while claiming to test success with lost response.
- Letting retries generate new keys in fixtures, violating the same-intent recovery contract.
- Mocks returning local data so both sources always agree even when data is wrong.
- Using arbitrary sleep durations without confirming fault checkpoints, so races never actually happen.
- Checking batch monetary totals without reconciling every identity.
- Waiting for completion without test timeouts or advancing due jobs, turning convergence bugs into hung suites.
- Treating queuing into an exception list as financial recovery complete while reservations and evidence remain unresolved.

## 12. Lab: proving recovery without creating extra funds

Using fixture `order-42`, execute sequentially:

1. Accept a 40,000 VND intent when 30,000 has already been refunded out of a 100,000 limit.
2. Have the provider complete then lose the response; verify local still holds the 40,000 reservation and has zero success postings for the new intent.
3. Restart the worker; have lookup return not-found once before returning the succeeded transaction. Record state between the two lookups.
4. Let a callback and two reconciliation workers race to process the outcome; verify oracles by identity and by limit.
5. Replay the work multiple times; verify still only one monetary effect for the intent and one business posting group.
6. Repeat with evidence having the right reference but wrong merchant account or amount; confirm it does not auto-attach to the intent and produces an informative exception.
7. Restore a local snapshot predating intent creation while keeping the provider intact; prove provider-side scans find the off-ledger transaction and route it properly.

Deliverables include a fault timeline, expected/actual state tables, external and internal evidence, and explicit assertions for every invariant. For steps requiring exception handling, specify which data is retained and which actions remain blocked until proper authority/evidence arrives.

A valuable recovery reconciliation test must answer three questions: **which effects actually occurred, what evidence the system relies on to record or proceed, and what prevents the same incident from creating extra effects or dropping obligations**. That is the criterion for evaluating business logic recovery after interruptions.
