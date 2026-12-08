# Reconciliation process

## 1. What is reconciliation in distributed systems?

Reconciliation is the process of collecting and comparing evidence from relevant components to detect discrepancies, determine actual business state, and bring the system to an appropriate state under a controlled policy.

For example, a service records a refund as pending while the payment provider has already completed the refund. The discrepancy may stem from a lost callback, an unprocessed consumer, a failed status-update transaction, or reading from a lagged source. Reconciliation must establish what happened before deciding to update data or issue additional commands.

In business logic security, the goal is not merely making two screens display the same value. The process must continue upholding invariants:

- Do not refund an already-executed intent a second time.
- Do not accept an amount, currency, or beneficiary different from the approved intent.
- Do not turn data-repair paths into a way to bypass approvals or object-level authorization.
- Do not erase history to hide a transaction or discrepancy.
- Do not treat a missing response as proof that an effect did not occur.

Reconciliation is part of normal operational design for distributed systems. It is also a sensitive privileged execution path that must be protected like any business API.

## 2. Distinguishing reconciliation from retries, sync, and compensation commands

| Mechanism | Primary question | Risk if used in place of reconciliation |
|---|---|---|
| Retry | Can an action be retried per contract? | Sends an extra command when the previous attempt may have succeeded |
| Projection sync | How do read models reflect source changes? | Makes read views look right while financial or permission data stays wrong |
| Reconciliation | Which evidence matches, mismatches, or is insufficient, and how may it be handled? | Must run as a distinct process, not just assigning a status |
| Data repair | Which specific change restores a defined rule? | Repairs the wrong source or overwrites valid data |
| Compensation command | Which new business action adjusts an effect that occurred? | Accidentally reverses funds or revokes rights without approval |

A reconciliation conclusion may lead to doing nothing, waiting for more evidence, repairing internal data, replaying an existing message, creating a new business command, or escalating to manual handling. Not every discrepancy warrants an immediate write.

"Re-run the entire flow" is not a reconciliation strategy. Some steps may already have committed or caused external side effects, while others still lack outcomes.

## 3. Start from invariants and authoritative-source models

### 3.1. Identify what must match

For a refund operation, checks may include:

```text
tenant and provider account
operation_id and intent identity
original order/transaction
amount and currency
approved intent version
recipient-side refund identifier
execution state and internal ledger entries
```

Each field answers a different question. Two transactions with the same amount are not automatically the same transaction. A provider reference may be unique only within one provider account, not across all tenants and accounts.

For money, compare using smallest currency units or exact decimal representations per currency. Never use binary floating point or auto-convert currencies to mask an amount/currency mismatch.

### 3.2. No single source of truth exists for every data category

| Information category | Possible authoritative source by design |
|---|---|
| Who is permitted to request a refund | Internal authorization data and policies |
| Approved intent, amount, and version | Versioned intent/approval records |
| Which command the provider executed | Authoritative provider lookup API or report within the right account |
| Internal ledger entries recorded | Internal ledger |
| Messages accepted at consumer | Inbox or corresponding processing evidence |
| Funds settled per period | Settlement source appropriate for that business stage |

Provider confirmation of a refund does not prove the initiator was authorized to refund. Internal data saying "sent" also does not prove the receiver executed it.

Reconciliation policy must define which source governs each attribute and how to proceed when authoritative sources return conflicting evidence. Never apply a blanket "latest timestamp always wins" rule to all data.

## 4. Preserving identities across systems

An identity chain may look like:

```text
client idempotency key
  → internal operation_id
  → refund_intent_id
  → outbox message_id
  → provider request key
  → provider refund reference
  → ledger entry reference
```

You do not have to use the exact same string everywhere, yet stable linkage must exist and be persisted before or at the time needed. Never keep a provider reference solely in worker memory.

Each transport retry may get a new `attempt_id`, whereas the operation and receiver-side deduplication key must retain their original meaning. Generating a new key on every HTTP timeout complicates reconciliation and can produce duplicate effects.

Lookup scopes must include tenant, provider account, operation type, and meaningful identifier components. Do not match solely by amount, nearby timestamps, or customer name.

If no reliable linkage is found, classify it as unmatched evidence or orphan data. Never assign a transaction to a tenant or order merely because a few attributes look similar.

## 5. End-to-end flow: from detection to verification

```mermaid
flowchart TD
    A[Select scope and data watermark] --> B[Collect evidence]
    B --> C[Normalize and correlate identities]
    C --> D[Detect and classify discrepancy]
    D --> E{Sufficient evidence and permitted to handle?}
    E -->|Insufficient| F[Wait, query more, or escalate manually]
    F --> B
    E -->|Sufficient| G[Build remediation plan]
    G --> H[Re-check and execute with deduplication]
    H --> I[Re-read and verify invariants]
    I --> J{Matches per policy?}
    J -->|Yes| K[Close case, retain evidence]
    J -->|No| F
```

A concrete workflow should separate detection, decision, and execution. That lets you inspect what a repair plan will affect before running it, enforce appropriate approval permissions, and re-verify data at application time.

Reconciliation can run event-driven for unresolved operations, scheduled for recent datasets, or periodically for full audits. These modes complement each other: real-time flows can miss a data-repair path that periodic checks catch.

## 6. Selecting data scope and handling lag

### 6.1. Comparing datasets with clear watermarks

Two systems may be read at different times. If an operation transitions state mid-scan, comparisons can produce false discrepancies.

Each run must record tenant/account scope, scan time, each source's cursor or watermark, and selection predicates. When sources support snapshots or watermarked reports, use them to improve reproducibility.

Watermarks from two systems are not necessarily directly comparable. An event offset in service A does not equate to a report timestamp from provider B. Understand what coverage each watermark actually proves.

For immutable event sets, a stable cursor in a defined order works. For mutable operation tables, paging by `updated_at` can skip or double-read rows updated during the scan. Use snapshots, overlapping scan windows, processed markers, or other source-appropriate mechanisms.

### 6.2. Distinguishing propagation lag from true discrepancies

An operation recently accepted by a provider might not yet appear in reports or replicas. The workflow can allow a wait window based on latency contracts and risk levels, then re-collect evidence.

A wait window is not mathematical proof that all stale messages have disappeared. Timing out on a wait also does not prove an effect never happened. Before sending a new financial command, safety preconditions must be stronger than "waited long enough."

Distinguish when an event occurred, when the source recorded it, and when the reconciliation system observed it. Confusing those three timestamps can cause a late-arriving outcome to be mistaken for a new transaction.

## 7. Collecting and normalizing evidence

A reconciliation observation may include:

| Group | Illustrative data |
|---|---|
| Source | System, account, adapter, and API/report type |
| Identity | Tenant, operation, intent, provider reference |
| Content | Status, amount, currency, related objects |
| Version | Operation version, event sequence, or source version if available |
| Time | Source-recorded timestamp and observation timestamp |
| Evidence quality | Lookup outcome, completeness, errors, or data limits |
| Verification link | Record/report reference and digest when integrity checks are needed |

Never turn a connection error into an observation of "no transaction." Never turn parse errors, missing-field responses, or wrong-account lookups into valid negative results.

Provider data must be fetched using adapters and credentials bound to the right scope. Callbacks must be protocol-verified and linked to the real operation. A user-submitted `provider_reference` is not enough for the system to trust that the transaction belongs to them.

Normalize solely for accurate semantic comparison, without erasing discrepancy signals. For instance, `SUCCEEDED` on an intake API may only mean the command was accepted, whereas financial settlement is a distinct state. Status mappings must be defined per source.

Retain enough evidence to re-verify decisions while avoiding unnecessary copies of sensitive data. Hashing an observation helps check whether content changed per design; it does not prove the original source was trustworthy.

## 8. Classifying discrepancies before repairing

| Discrepancy type | Example | Initial investigation direction |
|---|---|---|
| Missing internal update | Provider succeeded, internal operation still pending | Check callbacks, inbox, ledger, and update transactions |
| Missing external evidence | Internal says sent, provider not found | Check right account/key, lag, and in-flight old requests |
| Meaningful data mismatch | Mismatch in amount, currency, order, or recipient | Preserve evidence, restrict auto-handling, and investigate |
| Duplicate side effects | Multiple receiver transactions for one intent | Distinguish transport retries from multiple real transactions |
| Orphan data | Provider has transaction unmatched to any operation | Verify source, scope, and recovery/import history |
| Status difference due to lag | Event still in outbox or consumer lagging | Monitor backlog and re-collect per policy |
| Conflicting outcomes | Both success and failure evidence exist for same step | Check versions, event types, and subsequent adjustments |

A refunded transaction later receiving a financial adjustment does not necessarily mean "the old status was wrong." It may be a new business event needing its own ledger entries and events. Never retroactively rewrite history as failed just to make final states match.

In particular, `NOT_FOUND` must be interpreted per source contract. It can mean unsynced, wrong identifier, wrong account, or genuinely absent; never default it to permission to issue a new command.

## 9. Reconciliation cases and remediation plans

Discrepancies should be managed as lifecycle-tracked cases rather than a log line triggering immediate mutation. A case may contain:

```text
case_id
tenant_id, operation_id, discrepancy_type
state, case_version
first_detected_at, last_observed_at
evidence_references and observation versions
decision_policy_version
proposed_action, risk_level
owner or assignment
repair_id and verification outcome
```

Case state must stay separate from refund state. A `CLOSED` case means the discrepancy was handled per the saved conclusion, not that the refund operation necessarily succeeded.

A lifecycle might include `DETECTED`, `WAITING_EVIDENCE`, `MANUAL_REVIEW`, `REPAIR_READY`, `REPAIRING`, `VERIFIED`, and `CLOSED`. State-transition rules must stop workers from treating "ran the repair command" as "verified."

### 9.1. Preventing competing duplicate cases

A suitable deduplication identity is needed, such as binding tenant, operation, and discrepancy type. Using one case per discrepancy type across an operation's lifetime lets you keep a unique constraint on that tuple and append occurrences, conclusions, and reopen history.

If multiple cases per phase are needed, a mechanism must prevent two cases from concurrently authorizing an active repair action. Simply rotating `case_id` must not defeat effect-layer deduplication.

### 9.2. Plans must be specific and conditional

An internal repair plan example should state:

- Which operation, tenant, and expected current version.
- Which provider evidence was verified, with what amount/currency.
- Which fields or ledger entries will be updated.
- Which invariants will be re-verified.
- Whether the action creates external effects or only records existing ones.
- Which permissions, approvals, and deduplication identifiers apply.
- Verification criteria and stop/manual-escalation conditions.

Do not write a generic plan to "set status to succeeded" lacking ledger links, evidence sources, or state preconditions. Even a reviewed plan must re-check data at execution time because the operation may have changed.

## 10. Decision policy: when is automated handling permitted?

| Available evidence | Potentially appropriate action | What must NOT be inferred |
|---|---|---|
| Provider confirmed success matching ID/amount/currency; internal still pending | Record outcome and missing ledger entries per deduplication rules | No need to send another refund command |
| Operation and ledger are accurate; read projection lags | Rebuild or update projection from trusted source | Do not alter ledger just to match projection |
| Outbox still has unsent event, no receiver outcome yet | Resume publishing per contract with same deduplication ID | Do not arbitrarily generate a new intent or provider key |
| Provider processing | Monitor and schedule re-check | Do not conclude failure because client deadline passed |
| Provider returns not found; old request may still be running | Gather more evidence; keep state undetermined | Do not immediately authorize creating a new effect |
| Amount/currency/target mismatch | Escalate to investigation; restrict damage-increasing actions | Do not overwrite approved intent with differing data |
| Two real refund transactions detected | Record incident and evaluate authorized adjustment/compensation | Do not delete one transaction to make history look valid |
| Source unmatched to operation | Keep data in verification queue | Do not create an operation under a tenant guessed from payload |

Automated repair policies must be bounded by discrepancy type and risk level. Labeling an edit "technical" does not eliminate its impact on money, permissions, or business state.

If an external side effect occurred without valid approval, do not create a retroactive approval to legitimize it. You may still need to record financial truth in the ledger while opening an authorization/approval incident; that is a separate policy decision, not an auto-confirmation branch for a valid intent.

Issuing a new payment/refund or compensation command must pass permissions, approvals, budgets, and deduplication for that exact action. Concluding "a record is missing" is insufficient grounds to issue a command.

## 11. Executing atomic, deduplicated internal repairs

Suppose the provider confirmed a refund matching the approved intent, while internal records lack the result. A repair operation may need to commit together:

- The ledger entry recording the occurred refund, if absent.
- Operation status and provider reference linkage.
- Audit log of the reconciliation decision.
- Repair execution outcome and related notification intents.

Java pseudocode:

```java
RepairResult importConfirmedRefund(RepairPlan plan, RecoveryContext recovery) {
    VerifiedEvidence evidence = evidenceService.loadVerified(plan.evidenceId());

    return transactions.runAndCommit(() -> {
        RepairClaim claim = repairs.claimOrReadResult(plan.repairId());
        if (claim.alreadyCompleted()) {
            recoveryAuthorization.requireCanRead(recovery, claim);
            return claim.result();
        }

        RefundOperation operation = operations.findForUpdate(
            plan.tenantId(), plan.operationId()
        );

        recoveryAuthorization.requireAllowedRepair(recovery, plan, operation);
        policy.requireCurrentAndApplicable(plan, operation, evidence);
        evidence.requireMatchesTenantAccountAndIntent(operation);
        evidence.requireConfirmedSuccess();

        LedgerEntry entry = ledger.recordOnceAndVerifySame(
            operation, evidence.providerEffectIdentity(), evidence.amount()
        );
        operations.confirmProviderResultIfAllowed(operation, evidence, entry);
        audit.appendReconciliationApplied(plan, operation, evidence, entry);
        outbox.appendResultNotification(operation.id());

        return repairs.complete(claim, entry.id());
    });
}
```

This is boundary pseudocode. `claimOrReadResult` must handle in-progress states, ownership, and plan contents—not merely look up a repair ID and proceed. `requireCurrentAndApplicable` must re-verify the operation version and policy preconditions at application time.

`recordOnceAndVerifySame` must not treat every unique-constraint error as success. If an entry already exists, verify it matches the same effect, amount, currency, and meaningful links. A data conflict must stop and trigger investigation.

An example uniqueness key preventing duplicate recording of an effect:

```text
UNIQUE(
  tenant_id,
  provider_account_id,
  provider_refund_reference,
  ledger_entry_kind
)
```

This constraint must fit the real ledger model: one effect may legitimately require multiple accounting lines in a journal group. Apply deduplication at the group identity or matching structure, rather than arbitrarily banning multiple lines referencing the same reference.

Internal data repair does not send an outbound refund command in this example. If a plan requires external effects, durably record the command and use dedicated execution/deduplication mechanisms; database transactions do not cover HTTP requests.

## 12. Concurrency, ownership, and stale plans

Two reconciliation workers may spot the same discrepancy, or a worker may run concurrently with an official callback updating the operation. Therefore, a detection-time conclusion does not automatically grant future repair authority.

Coordinate repair claims, lock or version-check operations, enforce ledger constraints, and apply conditional updates. If a callback already completed with matching data, the worker can verify the goal was met and avoid creating duplicate effects.

Example version check on update:

```sql
UPDATE refund_operations
SET execution_state = 'SUCCEEDED',
    provider_refund_reference = :provider_reference,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND operation_id = :operation_id
  AND version = :expected_version
  AND execution_state IN ('SUBMITTED', 'RECONCILING');
```

Always check the updated row count. Zero updated rows means the plan must be re-evaluated, never a reason to drop the version condition and overwrite.

The SQL snippet illustrates concurrency control on state only. Identity, evidence, ledger, and permission checks must still run in the corresponding flow.

### 12.1. Leases do not stop all effects from stale workers

A worker whose lease expired can resume after another worker takes over. Tokens/generations must be checked when updating cases and repair outcomes; effect-creating points need equivalent protection.

A fencing token has no effect on components that do not verify it. Stopping an old worker from writing case status is insufficient to stop it from calling the provider again.

When external evidence changes, a cross-system transaction locking both sources rarely exists. When sources expose clear versions or terminal states, rely on them per contract. When related changes remain possible, plans should anticipate continued observation or subsequent adjustments rather than claiming all races are eliminated.

## 13. Timeouts, not-found responses, and repair failures

### 13.1. Not knowing whether an old request caused an effect

Before allowing a new command, consider whether the old request is still in transit, queued, inside a paused worker, or being processed by the provider.

If the provider has suitable deduplication still within its protection window, resending the same identifier can resume the operation. Without that guarantee, strong evidence that the old effect can never materialize is needed, or escalate manually per policy.

A `NOT_FOUND`, expired lease, or dropped connection does not supply that evidence. Never turn lookup attempt counts into proof of absence of effect.

### 13.2. Lost commit confirmation for a repair

An internal repair may also commit while the worker misses the confirmation. Use `repair_id`, operation, and stable ledger identifiers to look up again; never create a new repair with equivalent effect just because the previous call reported an error.

If the transaction confirmed rollback with no external effects outside its scope, retrying per policy is possible. If the outcome is unknown, keep an undetermined state rather than marking failed and authorizing a fresh run.

### 13.3. Exceeding automatic retry duration or count

Cap retries, apply backoff, and dedicate separate budgets for lookups/reconciliation. Never hold database transactions open while sleeping or calling multiple slow APIs.

Reaching automatic thresholds may move the case to `MANUAL_REVIEW` or await source changes; it does not mean the business operation failed. Undetermined tasks must remain visible in the backlog with an accountable owner.

## 14. Permissions and approvals on the reconciliation path

Reconciliation services typically hold broader privileges than regular users. Left unconstrained, they can become a privilege-escalation path to alter amounts, force success states, or mint new transactions.

Distinguish:

- **Recording an occurred fact:** importing verified external outcomes into the proper data model.
- **Resuming an authorized operation:** completing missing steps within durable delegation and current policy.
- **Creating new effects or adjustments:** a business action requiring distinct permissions and approvals per risk level.

Never treat an old user token as indefinitely valid permission. Nor should you assume the user's current permissions always govern every recovery step. Define explicit policies for durable authorization, revocation, and when to halt or request re-approval.

For high-risk plans, maker-checker separation, amount/operation caps, or extra evidence may be required. Limits must be enforced server-side, not merely written in case notes.

All queries, evidence exports, and repairs must preserve tenant/account boundaries. Viewing a case does not imply permission to execute repairs on that case.

Never accept an arbitrary action from case contents and run it as an admin command. Plans must come from a defined action set with validated parameters and explicit preconditions.

## 15. Post-repair verification and case-closure criteria

"Repair command returned no error" is insufficient to close a case. Re-read in an appropriate context after the transaction finishes and verify targets plus related invariants.

For importing a refund result, verify:

1. Operation links to the right intent, tenant, and provider account.
2. Recorded outcome has amount/currency matching verified evidence.
3. Corresponding journal group recorded once per the ledger model.
4. Total refunded amount and business limits remain valid.
5. Audit and repair result committed atomically with required changes.
6. Next event written to outbox or tracked clearly.

If case scope covers only source data repair, external projections may update later. Clearly distinguish what has been verified versus what is pending. If case goals include projections or final notifications, do not close early merely because the source transaction committed.

Upon closure, preserve the conclusion, executed action, evidence, policy version, actor/process, and verification timestamp. "Closed because evidence showed no discrepancy" differs from "closed because repair completed."

If new evidence emerges later, reopen or create a linked case per rules while keeping old conclusion history. Never silently overwrite prior conclusions to erase signs of an incorrect or under-evidenced decision.

## 16. Testing reconciliation workflows

### 16.1. Distributed scenario matrix

| Scenario | Expected outcome |
|---|---|
| Provider succeeded, callback lost | Outcome recorded accurately; no extra refund command sent |
| Callback and reconciliation worker update concurrently | Only one valid internal effect; final data consistent |
| Provider temporarily returns `NOT_FOUND` | Does not automatically create a new intent/command |
| Amount or currency mismatch | Does not overwrite intent to hide mismatch; investigation case opened |
| Two workers apply the same repair | Ledger entries and business updates are not duplicated |
| Plan approved, yet operation version changed | Stops, re-reads, and re-evaluates; never drops concurrency guards |
| Repair commits then response lost | Looks up same repair; creates no new effect |
| Provider data cannot match tenant/operation | Held for verification; never guesses an owner |

### 16.2. Testing effects at real sources

Count provider transactions, journal groups, total refunded amounts, and intent statuses. Do not count only closed cases or repairs returning success.

Test sending two different keys for the same intent, duplicate events, late callbacks, and a stale worker returning after losing its lease. These scenarios test both business constraints and coordination mechanisms.

### 16.3. Testing data and scan watermarks

Mutate operations during pagination, delay events, lag one source, and re-run the same scan scope. Verify nothing is permanently skipped and duplicate observations never turn into new effects.

Test differing status mappings across intake APIs, lookup APIs, and settlement reports. Verify exact amounts, currencies, and provider-reference uniqueness scopes.

### 16.4. Testing permissions and recovery

Test cross-tenant reads/writes, forged evidence, out-of-allowlist repair plans, wrong-version approvals, and unauthorized service identities.

Restore a database to an older point while external evidence stays newer. Verify the system reconciles via stable identities and does not replay all commands after the restore point.

If compensation or new financial commands exist, separately test permissions, idempotency, timeouts, and effects of those actions. Never assume discrepancy detection automatically makes compensation steps safe.

## 17. Operations, audit, and measuring effectiveness

Useful metrics include:

- Covered operations count and unscanned data scope.
- Discrepancies by type, risk level, and case age.
- Time from detectability to actual detection.
- Wait time for evidence, approval, and verification.
- Auto-repair success rate, no-longer-applicable repairs, and reopened cases.
- Count of unknown-outcome tasks, lookup errors, and source latency.

Never evaluate quality solely by case-closure rate. Wrongly closing an under-evidenced case makes metrics look better while raising business risk.

Process audits should link case, observation, repair, operation, policy, and principal. Clearly record what is source evidence versus system inference or decision, and which preconditions were checked during repair execution.

Restrict sensitive data, evidence-read access, and retention windows. Do not log provider secrets, tokens, confidential payment details, or full responses by default. Do not use operation/case IDs as unbounded-cardinality metric labels.

When backlogs grow, prioritize by risk, age, and effect type while respecting provider rate limits. A widespread adapter bug should not trigger mass repairs based on the same flawed status interpretation.

Support pausing a specific automated repair type when a policy or adapter flaw is discovered, while preserving evidence and the pending operations queue. Pausing repairs must never make undetermined states vanish from tracking.

## 18. Self-check questions

1. Where does each business attribute get its authoritative source, within which tenant/account scope?
2. Is there a stable identity linking request, operation, provider, and ledger entries?
3. Does a not-found result actually prove no effect occurred, or merely lack of evidence?
4. What prevents workers, callbacks, and manual actions from repairing the same discrepancy twice?
5. Which versions and preconditions detect stale plans?
6. Which reconciliation actions merely record facts versus resuming or creating business operations needing separate permissions?
7. After repair, which sources and invariants must be verified before closing the case?
8. If new evidence arrives or a database is restored from backup, do conclusion histories and deduplication still hold?

The reconciliation process must turn distributed data into verifiable evidence, then apply authorized, conditional, and deduplicated decisions. Safe reconciliation preserves the distinction between occurred, did not occur, and insufficient evidence, while protecting business invariants across detection, repair, and verification.
