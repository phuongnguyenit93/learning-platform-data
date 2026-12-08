# Load Test Integrity Checks

In the **Load Testing** chapter of the business logic security module, load testing must answer two questions simultaneously: how much work can the system process, and does that work still obey business rules under contention, retries, and partial failures?

**Load test integrity checks** verify against data loss, duplicate writes, limit overruns, forbidden state transitions, scope/authorization breaches, or divergence between internal data and external effects during a load run. A run with great latency that refunds twice still fails business safety.

This lesson focuses on business invariants, state machines, object-level authorization, transactions, and idempotency under load. Models, monetary values, and workloads below are synthetic test-environment examples; payment adapters and effect targets must be scoped strictly to test environments.

## 1. Define the Right Units of Observation

### 1.1. One HTTP Request Does Not Equal One Business Operation

A refund intent may pass through multiple attempts:

```text
businessIntent = refund 40,000 VND for a specified transaction
    attempt-1 → application sends command, client times out
    attempt-2 → client retries same intent
    callback-1 → provider reports success
    callback-2 → redelivery of same event
```

This sequence involves several requests, yet under the assumed contract at most one refund may be created. Counting only `2xx`, request counts, or callback counts leaves you blind to how many real financial effects occurred.

Distinguish:

| Unit | Meaning |
|---|---|
| Business intent | A business intention with stable identity and content |
| Attempt | One transmission or execution attempt for an intent |
| Event | A business or integration event with its own identity |
| Delivery | One transmission of an event; the same event can be delivered repeatedly |
| Committed record | Persisted committed row, not uncommitted in-flight transaction data |
| Financial effect | Actual capture/refund per integration contract, distinct from HTTP call counts |
| Ledger posting | Internal accounting entry; row counts depend on ledger design and need not match transaction count |

A valid transaction may allow multiple captures, steps, or ledger entries if the model supports them. Therefore, tie any "one effect per intent" rule to the specific intent type rather than imposing it blindly across every order or ledger row.

### 1.2. Three Outcome Layers to Separate

- **Performance:** latency, throughput, resource usage, and backlog.
- **Business outcome:** successes, or rejections due to exhausted limits, insufficient permissions, invalid state, or handled conflicts per design.
- **Integrity:** whether data and external effects obey invariants, including for error or timed-out requests.

A rejection because a coupon ran out can be business-valid. A `500` response can happen after money was already captured. Observe durable state and external systems to classify outcomes instead of inferring monetary results from status codes.

## 2. Turning Business Rules into Integrity Checks

### 2.1. Typical Invariants

| Category | Invariant to Specify | Anomalies That Emerge Under Load |
|---|---|---|
| Monetary limits | Total refunded plus held never exceeds allowed limit | Two transactions spend the same balance |
| Idempotency | Retrying the same intent creates no extra effect violating contract | Timeout triggers a second refund command |
| State | Only valid state transitions commit | Stale callback rolls a succeeded state backward |
| Authorization | Actors act only on permitted objects, actions, and tenants | Caches or workers use wrong authorization context |
| Quantities | Total held and consumed stay within quota/available stock | Concurrent requests grab the last coupon slot |
| Relationships | Payment, refund, order, and tenant link accurately | Wrong object updated after payload tampering or batching |
| Price & currency | Amount/currency match accepted data | Race between updated quote and payment using old price |
| Integration | Internal state reconciles with external effects | Provider succeeds while local persistence fails |
| Continuation | Accepted intents converge to an outcome or durable work to proceed | State commits while outbound job dispatch is lost |

Every invariant needs an oracle and scope. For instance, "non-negative" applies only to non-overdraft balances; "total refunded equals total captured" applies only when entire captures are refundable and fully refunded.

### 2.2. Illustrative Refund Model

Let:

```text
R = total refundable amount per original transaction and policy
F = total refunds recorded as succeeded
P = total amount currently held/reserved for processing
available = R − F − P

F >= 0
P >= 0
F + P <= R
```

With `R = 100,000`, `F = 30,000`, `P = 20,000`, remaining balance is `50,000 VND`. Two distinct intents each requesting a `40,000` refund must not push new reservations to `80,000`.

When the `20,000` hold transitions to a successful refund, `F` rises by `20,000` and `P` drops by `20,000`. The sum `F + P` stays unchanged. Keeping both counts double-counts funds; dropping both lets the system over-refund illicitly.

An undetermined timeout must not automatically transition to terminal failure and release the hold. The state model must represent undetermined states and reconciliation workflows.

### 2.3. Internal Consistency Alone Does Not Prove Policy Compliance

If approved amount, hold, and provider command are all altered from `40,000` to `60,000` by the same bug, they may match each other internally while still violating policy. Cross-check against authoritative records: quotes, limits, actor permissions, policies, and accepted intent details.

Conversely, pulling expected values from production helpers can copy production bugs into tests. Use hand-calculated cases, independent reference models, or standalone workload plans for critical cases.

## 3. Designing Workloads That Expose Fault Conditions

### 3.1. Include Both Spread Load and Resource-Contention Load

If every virtual user hits a separate order, tests can send many parallel requests without ever testing limit contention. Intentionally cover both:

| Workload Group | Characteristics | Objective |
|---|---|---|
| Spread | Many independent actors and resources | Test broad execution and cross-user data isolation |
| Hot resource | Many intents targeting one order, wallet, coupon, or quota | Test holds, locking, and conditional updates |
| Retries | Multiple attempts using the same business intent and key per contract | Test deduplication and in-progress states |
| Distinct intents | Different keys consuming the same limit | Test aggregate invariants, not just idempotency |
| Controlled unauthorized | Wrong owner/tenant or missing role | Verify authorization holds under load and warm caches |
| Async events | Duplicate, delayed, or out-of-order deliveries | Test state machine and reconciliation |

A request that is both cross-tenant and over-amount may fail for the wrong reason to test your target check. Build focused data groups so you know which boundary is actually exercised.

### 3.2. Keep Eligible Control Data Available

A coupon test might succeed once, exhaust the coupon in the next minute, and reject everything afterward. Measured response throughput then no longer reflects the initial business path.

Decide upfront which workloads intentionally exhaust resources and which replenish data to sustain a target mix. Replenishment must follow controlled test mechanisms—never secretly reset limits mid-measurement on the same resource whose invariant is being verified.

Valid control traffic needs enough successful executions. Blocking every valid request avoids monetary breaches yet fails to prove target work capacity.

### 3.3. Offered Load, Sent Load, and Completed Load

Distinguish scheduled intents, actually started intents, sent attempts, and intents reaching terminal outcomes. Generators can fall short when resource-starved or throttled by synchronous wait loops.

In wait-for-response loops, slow backends naturally slow down request generation. In independent arrival schedules, track tasks that missed schedule or went unsent. Each model answers different questions; report actual achieved load rather than only target config.

Retries are real load too. Report both unique intents and total attempts so timeout-driven load amplification is never hidden.

## 4. Designing Identifiers and Observability

### 4.1. End-to-End Traceable Identifier Chain

A run should link:

```text
runId
  └─ scenarioId
      └─ businessIntentId
          ├─ attemptId
          ├─ idempotency scope + key
          ├─ resourceId + tenantId + actorId
          ├─ outbox/message identifiers
          └─ provider reference + financial transaction identifier
```

Do not change business intent or key on every retry when testing the same intent. Likewise, never share one key across independent intents except when deliberately testing key collisions.

Uniqueness scopes must follow contract rules. A provider transaction ID may be unique only within one provider and merchant account; reconcile with full required namespaces rather than assuming globally unique strings.

### 4.2. Independent Observability Sources

| Source | What It Can Prove | Limitations |
|---|---|---|
| Load generator logs | Scheduled intents, attempts, client responses, client timeouts | Does not prove transaction rollback |
| Business DB/snapshots | Committed state and persisted records | May lag behind unreconciled external effects |
| Outbox/inbox | Durable work and received events | Presence of row does not prove monetary effect |
| Fake/sandbox provider or authoritative reconciliation source | External transactions and their statuses | Must link accurately to intents and cutoffs |
| Authorization audit | Actor, action, tenant, and access decisions | Does not replace inspecting mutated target data |

Trace IDs aid debugging but are not business identities. Retried requests typically get new trace IDs; the underlying intent must remain identifiable across them.

### 4.3. Avoid Letting Observation Skew Measurements

Querying the entire database after every request adds artificial load and contention. Separate lightweight online checks from full reconciliation after each phase or at data cutoff.

Store per-intent details in reconciliation-friendly stores; keep metric labels low-cardinality. Putting every order ID or user ID into metric labels blows up observability costs. Never let trace sampling become sampling of an invariant that must catch every single duplicate payment.

## 5. Choosing Read Points to Avoid False Conclusions

### 5.1. In-Flight Checks vs. Post-Load Checks

**During load**, check invariants that must hold across every committed state, such as non-negative holds or `F + P` staying within limits in a consistent snapshot.

**After load**, verify completeness, pending non-terminal states, and alignment between application and provider once work converges past cutoff. An intent still processing when traffic stops is not automatically corrupt data.

Stopping the load generator does not mean the system is quiescent: queues, workers, retry schedulers, callbacks, and in-flight requests can keep mutating data.

### 5.2. Use Consistent Snapshots and Clear Cutoff Scopes

Never read `F` before a commit transitioning a hold to success, then read `P` after that commit and combine them arbitrarily. Separate queries can fabricate a state combination that never existed in any valid snapshot.

For internal checks, use database snapshots with proper isolation semantics or atomically updated projections by design. Never assume two separate `SELECT` statements, a lagging read replica, or arbitrary isolation levels provide identical evidence.

Across multiple systems, a single global transaction rarely spans all sources. Define watermarks/cutoffs or track a scoped intent set to reconcilable states, along with wait deadlines and classification rules for unresolved items.

Account for warm-up accurately too: warm-up work may finish during the measurement phase. Namespace runs or tag intent origins while retaining baseline records affecting shared limits/balances. Filtering solely by `runId` and omitting opening holds can make oracles miscompute available balances.

## 6. Java Example: Checking Internal Financial Snapshots

### 6.1. Model Scope

This Java 17+ snippet illustrates a pure checker without database or provider access. Inputs must come from a consistent, schema-validated snapshot containing full history for the selected orders, including pre-run opening balances.

Local contract of the example:

- Each refund intent has one fixed amount/currency.
- `RESERVED` has exactly one active hold and no completed posting.
- `SUCCEEDED` has exactly one **business refund posting** and no active hold.
- `FAILED` is terminal, with zero postings and zero active holds.
- State transitions, holds, and postings commit atomically within this data domain.
- Each posting links to one provider transaction via a fully namespaced key.

`Posting` here denotes one refund effect in a simplified model, not individual debit/credit legs of double-entry bookkeeping. If the application uses different states or accounting models, adapt the reference model rather than forcing these conditions verbatim.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

public final class LoadIntegrityChecks {
    public enum State { RESERVED, SUCCEEDED, FAILED }

    public record RefundBudget(
            String orderId, String tenantId, String currency, long limitMinor) {}

    public record Refund(
            String id, String orderId, String tenantId, String currency,
            long amountMinor, State state) {}

    // Contains only active holds at the evaluated snapshot.
    public record Reservation(
            String id, String refundId, String currency, long amountMinor) {}

    public record ProviderKey(
            String provider, String merchantAccount, String transactionId) {}

    public record Posting(
            String id, String refundId, ProviderKey providerKey,
            String currency, long amountMinor) {}

    public static void verify(
            List<RefundBudget> budgets,
            List<Refund> refunds,
            List<Reservation> reservations,
            List<Posting> postings) {

        Map<String, RefundBudget> budgetByOrder =
                indexUnique(budgets, RefundBudget::orderId);
        Map<String, Refund> refundById = indexUnique(refunds, Refund::id);
        indexUnique(reservations, Reservation::id);
        indexUnique(postings, Posting::id);

        for (RefundBudget budget : budgets) {
            check(budget.limitMinor() >= 0, "negative refund budget");
        }
        for (Refund refund : refunds) {
            RefundBudget budget = budgetByOrder.get(refund.orderId());
            check(budget != null, "refund has no known order");
            check(budget.tenantId().equals(refund.tenantId()), "tenant mismatch");
            check(budget.currency().equals(refund.currency()), "currency mismatch");
            check(refund.amountMinor() > 0 && refund.state() != null,
                    "invalid refund intent");
        }

        var heldRefunds = new HashSet<String>();
        var postedRefunds = new HashSet<String>();
        var providerKeys = new HashSet<ProviderKey>();
        var heldByOrder = new HashMap<String, Long>();
        var postedByOrder = new HashMap<String, Long>();

        for (Reservation hold : reservations) {
            Refund refund = refundById.get(hold.refundId());
            check(refund != null, "orphan reservation");
            check(heldRefunds.add(refund.id()), "multiple active reservations");
            check(refund.state() == State.RESERVED, "hold/state mismatch");
            check(hold.currency().equals(refund.currency())
                    && hold.amountMinor() == refund.amountMinor(),
                    "hold/intent amount mismatch");
            heldByOrder.merge(refund.orderId(), hold.amountMinor(),
                    (left, right) -> Math.addExact(left, right));
        }

        for (Posting posting : postings) {
            Refund refund = refundById.get(posting.refundId());
            check(refund != null, "orphan posting");
            check(postedRefunds.add(refund.id()), "multiple postings for one intent");
            check(posting.providerKey() != null
                    && providerKeys.add(posting.providerKey()),
                    "missing or reused provider transaction");
            check(refund.state() == State.SUCCEEDED, "posting/state mismatch");
            check(posting.currency().equals(refund.currency())
                    && posting.amountMinor() == refund.amountMinor(),
                    "posting/intent amount mismatch");
            postedByOrder.merge(refund.orderId(), posting.amountMinor(),
                    (left, right) -> Math.addExact(left, right));
        }

        for (Refund refund : refunds) {
            boolean held = heldRefunds.contains(refund.id());
            boolean posted = postedRefunds.contains(refund.id());
            switch (refund.state()) {
                case RESERVED -> check(held && !posted, "invalid reserved intent");
                case SUCCEEDED -> check(posted && !held, "invalid succeeded intent");
                case FAILED -> check(!held && !posted, "invalid failed intent");
            }
        }

        for (RefundBudget budget : budgets) {
            long held = heldByOrder.getOrDefault(budget.orderId(), 0L);
            long posted = postedByOrder.getOrDefault(budget.orderId(), 0L);
            long used = Math.addExact(held, posted);
            check(used <= budget.limitMinor(),
                    "refund budget exceeded for " + budget.orderId());
        }
    }

    private static <T> Map<String, T> indexUnique(
            List<T> rows, Function<T, String> key) {
        var result = new HashMap<String, T>();
        for (T row : rows) {
            String id = key.apply(row);
            check(id != null && !id.isBlank(), "missing identity");
            check(result.putIfAbsent(id, row) == null, "duplicate identity: " + id);
        }
        return result;
    }

    private static void check(boolean valid, String message) {
        if (!valid) {
            throw new IllegalStateException(message);
        }
    }
}
```

Amounts are integers in minor units defined per currency; for example, VND in this lesson uses scale 0. API/provider conversions must obey system currency rules. Sums are computed per order and matching currency without adding distinct currencies together.

`Math.addExact` turns integer overflow into an observable failure rather than silent sum corruption. Production reconciliation tools may collect multiple violations before failing and choose wider numeric types for large aggregates. This example stops on the first failure for clarity.

### 6.2. Cases the Checker Must Distinguish

| Snapshot Under Local Contract | Expected Result |
|---|---|
| Budget 100,000, posting 30,000, hold 20,000, valid links | Passes corresponding internal checks |
| Budget 100,000, posting 30,000, hold 80,000 | Limit violation |
| One intent with two active holds | Cardinality violation even if total is under cap |
| `SUCCEEDED` with zero postings | State/posting atomic contract violation |
| `FAILED` still holding an active reservation | Hold-release violation under the model |
| Two postings reusing the same provider key in one namespace | Duplicate transaction record |
| Hold or posting pointing to a nonexistent intent | Relational violation or incomplete snapshot |

This is an educational code sample, not a claim it ran inside a specific project. Snapshot loaders must verify schemas, provider namespaces, and data-scope completeness before drawing conclusions from results.

### 6.3. What This Checker Does Not Yet Prove

Internal checks cannot tell whether the provider created an off-book transaction. Nor do they prove actors were authorized to issue refunds, budgets came from the right policy, or all record amounts were not uniformly wrong.

Pair this with external reconciliation and independent authorization/pricing oracles. A delayed callback can leave the provider succeeded while local state still holds a reservation; classify that as reconciling rather than immediately assuming the local snapshot is broken. If internal design also spans multiple non-atomic steps for those records, the verification model must include those valid intermediate states.

## 7. Reconciling from Workload Plan to External Effects

### 7.1. Tracing Intent Completeness

Within the locked run scope, trace the chain:

```text
intents and oracles from workload
        ↓
authoritative accept / reject decision
        ↓
business records + durable work if needed
        ↓
provider transactions linked by identity
        ↓
internal state and financial records post-reconciliation
```

A response confirming contractual acceptance must produce a durable resource or intent, not merely transient in-memory state. An intent with no returned response can still have committed; search by business identity before classifying it as lost.

Effects not matching the workload must be separated from valid background traffic or other phases. Use clear namespaces and links to spot unexpected effects without erasing relevant background history.

### 7.2. Discrepancy Matrix and Classification

| Observation | How to Handle During Verification |
|---|---|
| Client timeout, local and provider both succeeded once | Intent may have succeeded; timeout was an attempt-level failure |
| Local in progress, provider succeeded, callback pending | Reconciliation incomplete; track until cutoff |
| Local succeeded, provider lacks reliable result | Insufficient external matching evidence; inspect contract and reconciliation source |
| One intent has two out-of-contract successful refunds | Duplicate-effect violation, even if local shows one posting |
| Provider shows refund unlinked to any valid intent after full cutoff | Orphan effect needing investigation and likely a violation |
| Local terminally failed while provider actually succeeded | Serious discrepancy once cutoff confirmed; check hold release and reconciliation |
| Provider amount/currency differs from approved details | Financial contract violation |
| Forbidden actor produced work or effects | Authorization violation even if monetary totals balance |

Conclude violations only with sufficient contractual evidence. States still unknown at the deadline must be reported as unresolved; never turn missing evidence into a pass just because no duplicate transaction was spotted.

### 7.3. Do Not Erase Duplicate Clues When Aggregating

Logs can contain repeated deliveries of the same event or multiple observations of the same transaction. Normalize by real transaction identity while also checking whether multiple distinct real transactions exist for one intent.

Do not use `DISTINCT amount` or keep only the latest transaction: two illicit refunds can share the same amount and currency. Likewise, counting unique business intents in the database alone misses a second refund executed at the provider yet unrecorded locally.

If the ledger writes multiple lines per effect by design, reconcile against its entry model and business keys. Never assume identical-looking pairs are duplicates, nor collapse all lines before checking uniqueness and relationships.

## 8. Combining Load with Partial Failures and State Changes

Profiles should target specific conditions instead of merely raising virtual users:

| Profile | Condition Created | Priority Invariant |
|---|---|---|
| Gradual ramp | Many active tasks, rising pool/queue usage | No lost accepted work, permissions stay accurate |
| Burst on hot resource | Multiple intents contending for last remaining limit | Atomic holds, never exceed ceiling |
| Timeout retries | Client unsure of prior attempt's outcome | One intent generates no extra out-of-contract effects |
| Controlled slow provider | Holds persist longer | Never release funds merely because client wait timed out |
| Worker restart or redelivery | Work may execute multiple times | State and effects stay accurate by business identity |
| Duplicate/out-of-order callbacks | Multiple update paths hitting same intent | No duplicate writes and no invalid backward transitions |
| Permission or owner change | Requests/workers encounter new permission state per contract | Never use stale caches or scopes beyond permitted lifetime |

Inject faults at known points: before commit, after commit before dispatch, or after external success before local persistence. Each point proves a different property. Random untagged faults are hard to debug and may miss the exact gap under test.

Keep durations, task counts, and observability bounded in test fakes/adapters. If external systems in test overload differently from production, note that limitation in results; never generalize from a mock path that misrepresents the real contract.

## 9. Lock Conclusion Criteria Before Running

### 9.1. Separate Performance Thresholds from Integrity Gates

| Criterion Group | Example Specification | Meaning |
|---|---|---|
| Actual achieved load | Actually dispatched intents/attempts and workload mix match chosen target | Did the run test the intended condition? |
| Latency and resources | Thresholds set by system requirements, naming endpoint/phase | Performance under realistic workload |
| Business outcomes | Acceptance/rejection rates or counts matching scenario | Was enough valid work and contention exercised? |
| Financial violations | Zero budget overruns, amount/currency errors, or out-of-contract duplicate effects | Financial safety within reconciled scope |
| Authorization violations | Zero data or effects outside specified permissions | Authorization holds under load |
| Completeness | Accepted intents have valid outcomes or permitted states/work by cutoff deadline | No silently dropped work or stuck states |
| Evidence quality | Snapshots, provider data, and intent links suffice for verification | Are conclusions backed by trustworthy data? |

A duplicate refund must never be blended into an average error rate and accepted because it stays under a percentage cap. Specified safety invariants require dedicated zero-tolerance gates; load pressure never turns authorization bypasses or extra money creation into valid results.

Conversely, you cannot declare a system meets serving goals simply because it rejected every request and made zero monetary mistakes. Both safety and work-completion capability must be reported.

### 9.2. Undetermined Outcomes Must Be a Separate Report Status

Use three integrity conclusions:

- **PASS:** sufficient evidence for the locked scope, all checked invariants hold, and completion conditions are met.
- **FAIL:** at least one contractual violation confirmed.
- **INCONCLUSIVE:** insufficient evidence to conclude—for example, unreconciled intents remain, snapshots are inconsistent, or provider sources lack cutoff completeness.

Some workflows may classify unresolved work past deadline as a completion or operational failure. Whatever label is used, never fold it into an overall `PASS`. State clearly which invariants have supporting evidence and which remain unknown.

If the generator lacked capacity or fixtures rendered most tasks ineligible, that is a run limitation or design flaw. Fix test conditions and re-run before inferring application load capacity.

### 9.3. Example Report That Does Not Mask Unfinished Intents

The numbers below illustrate reporting format only, not live test measurements:

```text
legitimate_intents_scheduled = 100
legitimate_intents_started = 96
legitimate_intents_not_started = 4

reconciled_success = 90
definite_business_rejection = 4
unresolved_at_cutoff = 2

total_attempts_for_started_intents = 128
confirmed_integrity_violations = 0
integrity_conclusion = INCONCLUSIVE
```

At the intent level, `90 + 4 + 2 = 96` and `96 + 4 = 100`. Outcome buckets must be mutually exclusive by report definition. Never take the last attempt's status as the intent's outcome: a rejected retry after the intent already succeeded does not turn that intent into a business failure.

128 attempts are not 128 financial transactions. Two unknown intents may remain unprocessed or already have effects awaiting reconciliation; `0` confirmed violations does not permit declaring all data clean. Four unstarted intents also affect whether the run hit its target load.

Track unauthorized probes separately with an authorization oracle, actual dispatched count, and observed effects. Never infer from aggregate error response counts that every negative boundary was properly enforced.

## 10. Workflow for an Integrity-Checked Load Run

### 10.1. Before Generating Load

1. Lock invariants, state model, data scope, and conclusion criteria.
2. Record application, schema, policy, config, and generator versions.
3. Provision fixtures with valid owner/tenant links, monetary history, and states; verify baseline via independent oracle.
4. Assign run namespace and standardize IDs for intent, attempt, event, delivery, and provider transaction.
5. Confirm adapters, queues, and effect targets belong strictly to the test environment.
6. Run a small load control check to verify permitted paths, forbidden paths, and reconcilability without using it as a substitute for the main run.

If the baseline already fails before running, resolve or explicitly isolate intentional seed anomalies. Never mix pre-existing bugs into load results or silently ignore them.

### 10.2. During Load Phases

Monitor actual sent load, intent counts, retries, backlog, business outcomes, and online checks. Record phase start/end timestamps to correlate violations with load conditions.

If confirmed authorization bypasses or monetary errors appear, preserve evidence before resetting or cleaning data. You may halt further effect-producing dispatches per run policy while continuing to collect and reconcile already-accepted work; stop decisions must preserve cause and impact scope.

If load must be lowered or altered for investigation, document the change. A phase whose workload changed must not be reported as sustaining original measurement conditions.

### 10.3. Stopping Generation and Draining Remaining Work

After halting new intent creation:

- Wait for in-flight requests to reach the defined observation point.
- Monitor active workers, queues, scheduled retries, and expected callbacks.
- Check intents accepted without an outcome or durable continuation work.
- Enforce a completion deadline and record unresolved states upon expiry.

Empty queues do not prove quiescence: workers may still be calling providers, retries may be waiting on timers, and callbacks may still be in flight. Stop conditions must cover every real work source in the architecture.

### 10.4. Capturing Evidence and Reconciling

Take snapshots per chosen semantics, collect provider results through a reliable cutoff, and correlate with workload data. Check at minimum:

1. Completeness and uniqueness of identifiers within each namespace.
2. Relationships across order, tenant, actor, intent, hold, posting, and provider.
3. Amount, currency, pricing/policy version, and required permissions.
4. Terminal states or valid intermediate states at deadline.
5. Monetary/quota totals and specified cardinalities.
6. Missing intents, unbacked effects, lost work, or unauthorized repeats.

Then separately report performance, business outcomes, integrity violations, and inconclusive items. Clean up data only after preserving investigative artifacts per test-environment rules.

## 11. Weak Test Designs That Create False Confidence

| Weak Design | What Can Slip Through | How to Improve |
|---|---|---|
| Relying only on latency and `2xx` rate | Monetary bugs, lost work, or auth bypasses still return clean responses | Add data and effect oracles |
| Each virtual user targets a separate resource | Never triggers shared-limit races | Include hot-resource groups with multiple independent intents |
| Every retry mints a new key | Tests new intents instead of retrying the same intent | Preserve business identity/key per contract |
| Every request shares one key | Deduplication collapses actual business volume | Separate fresh intents from repeated attempts |
| Timeouts immediately counted as effectless failures | Misses committed operations or executed transactions | Reconcile intents before terminal classification |
| Checking only final aggregate totals | Offsetting bugs or duplicate transactions stay hidden | Check per-intent links, relations, and cardinalities |
| Combining reads from disparate timestamps | Reports false violations from impossible composite states | Use consistent read points and isolation semantics |
| Filtering only by `runId` | Omits baseline history affecting balances/limits | Retain required relational scope and opening balances |
| Stopping generator and asserting immediately | In-flight jobs and callbacks still running | Add drain phase, watermarks, and deadline |
| Using `DISTINCT amount` to deduplicate data | Two duplicate transactions of the same amount collapse into one | Reconcile by namespaced transaction identity |
| Ignoring unknown states on timeout | Turns missing evidence into a pass | Report unresolved and classify appropriately |
| Testing only on always-succeed mocks | Zero retries, partial failures, or real contention | Stateful fakes and integration tests at key boundaries |

### 11.1. Use Hypothetical Bugs to Stress-Test Your Oracle

Ask whether your check suite would catch the system if it:

- Read balance first, then reserved later with an unprotected update.
- Recorded two provider refunds for one intent while persisting only one locally.
- Lost an outbox row after returning an acceptance acknowledgement.
- Released a hold on client timeout while the provider had not reached a terminal outcome.
- Counted both hold and posting after transitioning to succeeded.
- Used another tenant's membership or cached authorization decision.
- Recomputed an old transaction under a new policy while keeping all internal fields self-consistent.

Each bug demands a different type of evidence. Internal sum checks cannot replace provider observation; provider reconciliation cannot replace authorization and price-version oracles.

### 11.2. Distilling Load Bugs into Reproducible Regressions

When discrepancies emerge, retain run ID, workload seed, versions, clocks, involved intents, fault-injection timestamps, and event logs for investigation. Data seeds cannot reproduce every thread schedule or message ordering; record meaningful coordination points.

Once root cause is clear, build a small integration test reproducing the exact race or failure boundary. Keep load runs as supplemental operational evidence while using small tests for fast regression checks. You need not re-run massive workloads for every local fix when targeted checks suffice and no new doubts remain.

## 12. Applied Exercise and Completion Criteria

Design a load run for a refund system following this lesson's model:

1. Create a baseline with `R = 100,000`, `F = 30,000`, `P = 20,000` and store expected remaining `50,000 VND`.
2. Build a workload mixing independent intents, two intents contending for the remaining balance, retries of the same intent, and an unauthorized actor.
3. Define namespaces and linkage across intent, attempt, event, outbox, posting, and provider transaction.
4. Write internal checks for relationships, state, amount/currency, cardinality, and `F + P <= R`.
5. Add independent authorization and approved-amount oracles to catch internally consistent yet policy-wrong data.
6. Inject at least one timeout after external success before client response or local persistence; verify no duplicate effect occurs.
7. Redeliver one callback and send a stale event after a newer event; verify postings and state transitions.
8. Define snapshot capture, drain phase, and deadline; describe handling of unreconciled intents.
9. Report scheduled load, actual sent load, attempt counts, and intent outcomes using mutually exclusive buckets.
10. Seed one hypothetical bug causing wrong amounts or lost work; confirm your oracle captures evidence catching that exact discrepancy.
11. Draft a report separating performance, business outcomes, integrity violations, and inconclusive items.
12. Distill one failure scenario into a small coordinated regression test using synthetic data.

Complete when evidence covers **actual executed workload**, **invariants holding in committed data**, and **external effects matching authorized intents**. A run showing zero violations yet lacking reconciliation capability must state that limitation explicitly.

Integrity checks turn load testing into an evaluation of rule-compliant execution under pressure. Combining business identity, consistent snapshots, transactions, idempotency, and independent reconciliation uncovers failures that latency and success-response rates alone can never reveal.
