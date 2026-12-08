# Re-Reading Structure and Verifying Behavior After Each Migrated Slice

When taking over a Java system that has run for many years, the first step is not renaming classes or rewriting methods that look complex. You must understand **the existing structure, actual call paths, where data is owned, and which behaviors users or other systems rely on**. If you migrate one slice without re-checking those relationships, a seemingly small change can break a scheduled job, an old client, a data rule, or an error-recovery step.

In the **Existing Code** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, the goal is improving source code so it is **reliable, understandable, and easy to change** while preserving required behaviors. This lesson explains how to read structure before editing, split transitions into verifiable slices, and **re-read structure and verify behavior after each slice**, rather than checking only once at the end of a project.

> Every migrated slice must leave behind two kinds of evidence: the post-change structure remains intentional, and behavior to preserve still matches the contract.

## 1. Why Understand Existing Code Before Migrating?

Existing code (*legacy code*) is not necessarily old or bad code. It is code already living inside a system with users, data, integrations, release history, and assumptions that may never have been documented.

A class may look like it merely calculates an order total, yet callers rely on subtle behaviors:

- Does the returned total already include shipping fees?
- When a customer is missing, does the method return null, return `Optional.empty`, or throw an exception?
- Does the method write logs, update a cache, or create secondary records?
- Does a nightly job invoke this method on historical data?
- Do external clients depend on old JSON field names or error codes?
- Can an operation be retried after a timeout?
- Is order status updated before or after publishing a message?

Looking at only one file, reviewers may miss those constraints. **Existing code must be read as part of a running system**, not as an isolated example.

### 1.1. Distinguish Three Change Objectives

Before editing, identify what kind of work this is:

| Change Type | Goal | What Must Be Proven |
| --- | --- | --- |
| **Refactor** | Improve internal structure | Observable behavior under the contract stays unchanged |
| **Bug fix** | Fix current behavior failing requirements | New behavior matches confirmed oracle and impact is controlled |
| **Feature/change request** | Add or alter product capability | New contract is defined, compatible, and tested |

A single PR may combine multiple change types, yet boundaries must stay explicit. If you extract a fee policy and change a business threshold simultaneously, a failing test obscures whether the fault came from refactoring or the new rule.

**Refactoring does not mean preserving every observed behavior once that behavior is confirmed to be a bug.** When discovering a defect in current state, document the gap between old and target behavior and handle it as an intentional change.

### 1.2. Do Not Judge Quality Solely by Age or Appearance

A ten-year-old module with stable contracts, reliable tests, and rare edits may not need an overhaul. A newly written module frequently producing defects due to circular dependencies, shared mutable state, or missing input validation still needs improvement.

Prioritize based on:

- Impact when the code area malfunctions.
- How often the code area is edited or extended.
- Number of callers and dependent systems.
- Extent of missing test evidence.
- Ability to split the change into safe slices.
- Observed maintenance cost and operational risk.

The goal is reducing real friction, not rewriting everything just to adopt a newer style.

## 2. Read Structure Before Making Changes

Reading structure is reconstructing a sufficient picture of **components, responsibilities, dependencies, data flows, and side-effect boundaries**. You do not have to understand every line in the repository before starting; understand deeply enough around the target area and the boundaries connected to it.

### 2.1. Identify Entry Points and Request Paths

A Java application can receive work from multiple entry points:

- HTTP controllers or REST endpoints.
- Consumers reading messages from queues.
- Scheduled jobs or batch imports.
- Command-line tools.
- Framework listeners or callbacks.
- Public APIs called by other modules.

Conceptual diagram:

~~~text
HTTP request --------+
                     |
Queue message -------+--> Application service
                     |          |
Scheduled job -------+          +--> Domain policy
                                |
                                +--> Repository / database
                                |
                                +--> External gateway
                                |
                                +--> Event / notification
~~~

If a policy is called from both HTTP and batch, reading only the controller is insufficient. Identify **all relevant entry points** and callers that may sit outside the currently open module.

### 2.2. Map Components and Responsibilities

For the area to migrate, you can make a table:

| Component | Current Responsibility | Depends On | Who Uses It? |
| --- | --- | --- | --- |
| Controller | Receives request, maps response | CheckoutService | HTTP clients |
| CheckoutService | Coordinates order creation | PricingPolicy, repository, gateway | Controller, batch |
| PricingPolicy | Calculates fees and discounts | Input data | CheckoutService, preview API |
| OrderRepository | Reads/writes orders | Database | Service, job |
| PaymentGateway | Sends payment requests | External service | CheckoutService |

This is an illustrative example, not a mandatory architecture. A single component may hold multiple responsibilities; the table shows where to dig deeper.

### 2.3. Follow Both Call Direction and Data Direction

Do not only ask "which method calls this method?" Trace:

- **Who creates the data?** Do amounts come from clients, DB, cache, or external services?
- **Who validates the data?** Are permissions and validity checked before use?
- **Who transforms the data?** Are units converted, rounded, or normalized?
- **Who owns the state?** Service, entity, transaction, or external system?
- **Who reads the outcome?** Do consumers rely on formatting or default values?
- **Who handles failures?** Caller retries, service recovery, or operator reconciliation?

A method may accept `amountVnd`, yet callers actually pass an amount excluding tax. Parameter names do not prove semantics; verify data sources and contracts.

### 2.4. Find Relationships Invisible in Signatures

Signals worth investigating:

- A method must be called after a state-initialization method.
- A helper reads a mutable field assigned elsewhere.
- A repository both writes DB and publishes events.
- An exception is caught at multiple layers and converted into different error codes.
- One module directly accesses another module's internal tables or classes.
- A static registry, cache, or singleton holds mutable state.
- A script or job outside the app also updates the same data.

These relationships often create **temporal coupling**, **hidden dependencies**, or **shared state**. During migration, decide whether to keep, clarify, or remove each one.

### 2.5. Read Configuration and Execution Context

Runtime behavior can depend on:

- Spring profiles and environment-specific config files.
- Environment variables, command-line arguments, or secret managers.
- Feature flags and routing configs.
- JDK, dependency, and build plugin versions.
- Transaction managers, isolation levels, and connection pools.
- Schedulers, concurrency settings, and timeouts.

A unit test may instantiate a service with default settings while production enables another branch. Never conclude structure or behavior is understood without knowing **which real execution paths use the component**.

## 3. Record Behavior Before Migrating

Once call paths are understood, record what the system currently does and what contracts require. This forms the basis for catching unintended changes.

### 3.1. Tabulate Current Behavior vs Target Behavior

Example shipping-fee policy:

| Case | Observed Current Behavior | Target Behavior per Requirements |
| --- | --- | --- |
| Standard customer, 499,999 VND | Fee 30,000 | Fee 30,000 |
| Standard customer, 500,000 VND | Fee 30,000 | Fee 0 |
| Standard customer, 500,001 VND | Fee 0 | Fee 0 |
| VIP, 299,999 VND | Fee 30,000 | Fee 30,000 |
| VIP, 300,000 VND | Fee 0 | Fee 0 |

In this example, the legacy system is wrong at exactly **500,000 VND**. A current-state test confirms that defect exists, whereas tests for the target contract must require a fee of 0.

Separating the two tables or test types prevents accidentally turning old bugs into new standards. During migration, state explicitly **whether you are preserving behavior or intentionally fixing a discrepancy**.

### 3.2. Characterization Tests and Contract Tests

**Characterization tests** describe observed behavior of the current system. They help when documentation is sparse and you need a comparison anchor before refactoring.

**Contract tests** verify promises that callers or other systems rely on, such as:

- Valid requests produce outputs matching the schema.
- Invalid inputs are rejected with the published error type.
- Old callers still receive expected responses during compatibility windows.
- An idempotency key does not produce duplicate side effects.

Both types can coexist. If a characterization test uncovers a confirmed wrong behavior, flag it clearly and add a test for the target contract to guide the bug fix.

### 3.3. Establish a Baseline for Data and Side Effects

For non-pure flows, record:

- Number of records created/updated.
- State before and after the operation.
- Number of gateway calls or published messages.
- Error codes and exception types.
- Ordering of critical steps.
- Resources that must be closed or returned.

You do not need real payloads containing sensitive data. Use synthetic fixtures or anonymized data.

### 3.4. Do Not Treat Production Logs as the Sole Oracle

Logs show what happened in certain runs, not necessarily what **ought to have happened**. Logs can miss fields, be sampled, log at wrong times, or reflect an active bug.

To determine right behavior, prioritize confirmed contracts, business requirements, and independent test oracles. Logs, metrics, and traces are supporting evidence for understanding how the system currently behaves.

## 4. Choose an Understandable, Verifiable Migration Slice

A good slice is a change with clear boundaries that can be verified without assuming the whole project has already been rewritten.

### 4.1. Split by Responsibility or Usage Path

Suppose a checkout service does many things:

~~~text
CheckoutService
  - validate request
  - calculate discount
  - calculate shipping
  - save order
  - capture payment
  - publish event
~~~

You can migrate in steps:

1. Extract pure calculations and add policy tests.
2. Migrate one group of callers to the new policy.
3. Keep the orchestrating service and verify side effects stay identical.
4. Clarify order-save/payment boundaries and test failure paths.
5. Migrate remaining consumers incrementally.
6. Delete old logic once zero callers remain and compatibility evidence exists.

Not every system needs this exact sequence. If the highest risk lies in access control or data, secure that boundary first.

### 4.2. Avoid Half-Structural Slices Without Contracts

For example, creating `NewPricingService` without migrating any callers while leaving old formulas in three places does not reduce duplicate sources of truth; it only adds another concept.

Each slice should answer:

- Which responsibility moved?
- Which callers actually use the new part?
- Which behaviors stayed unchanged?
- Which behaviors changed intentionally?
- Which evidence proves this step is safe?
- What remains and who owns the next step?

### 4.3. Preserve Atomicity Where Required

Splitting small does not mean breaking a business invariant into invalid intermediate states. For instance, if updating two columns in one DB transaction is required for consistency, never split into two independent commits just to make PRs smaller.

When a change requires multiple coordinating components, use adapters, compatible schemas, transactions, or controlled migration workflows to build safe deployment steps.

### 4.4. Define Completion Criteria Before Editing

A concrete goal:

> "Extract shipping fee calculation out of CheckoutService, keep API and order-save ordering unchanged, add tests for both thresholds, and verify controller and batch both use the same policy."

A hard-to-evaluate goal:

> "Clean up checkout."

Completion criteria must tie to **behavior, structure, and scope**. Saying only "cleaner code" leaves reviewers unsure what to verify.

## 5. Re-Read Structure After Each Slice

After migrating one slice, do not merely see green tests and rush to the next slice. Re-read the changed structure to confirm boundaries and responsibilities still make sense.

### 5.1. Compare Structure Before and After

~~~text
BEFORE
Controller ----> CheckoutService
                    |  |  |
                    |  |  +--> PaymentGateway
                    |  +-----> OrderRepository
                    +--------> Inline pricing logic

AFTER ONE SLICE
Controller ----> CheckoutService ----> PricingPolicy
                    |                       |
                    +--> OrderRepository    +--> pure calculations
                    |
                    +--> PaymentGateway
~~~

This is an illustrative diagram. After extracting, ask:

- Does **PricingPolicy** truly own a cohesive business rule?
- Does `CheckoutService` still retain a copy of the old formula?
- Do any callers continue using the old logic?
- Were circular dependencies introduced or did the new module depend on the wrong layer?
- Are data and units passed explicitly via parameters?
- Was per-request state accidentally placed in a field of a shared service?
- Can the new part be tested independently?

### 5.2. Re-Read Actual Call Paths

Revisit the entry points identified during investigation. Confirm each caller:

1. Invokes the intended new implementation or adapter.
2. Passes identical data semantics and units.
3. Preserves authorization checks, validation, and transaction boundaries.
4. Handles errors per contract.
5. No longer calls a forgotten legacy helper.

A refactor can leave the new policy's unit tests green while the controller still invokes the old formula. Hence, **testing the new class does not replace checking that callers migrated**.

### 5.3. Check Dependencies and Ownership

After each slice, inspect:

- Which class owns data and state?
- Is a mutable object passed elsewhere without clarity on who may mutate it?
- Does the new interface sit at the right boundary?
- Were unnecessary framework or infrastructure dependencies introduced?
- Was an abstraction added merely to wrap one call without clarifying responsibility?
- Are there lingering direct accesses into old structures?

The goal is not an idealized architecture diagram. Ensure the new structure **exposes important dependencies and reduces those that hinder change**.

### 5.4. Re-Read State and Lifecycles

If converting a temporary field into a local variable or extracting a service, check:

- Does any state live longer than necessary?
- Are there manual resets or hidden call-order dependencies?
- Does an exception mid-way leave invalid state behind?
- Could two requests share a mutable object?
- Where are resources created and who closes them?
- Where do transactions begin and end?

A shorter method is not automatically a safer structure. Re-reading must examine **data lifecycles and side effects**, not merely method length.

## 6. Verify Behavior After Each Migrated Slice

This step must repeat after **every slice**, not once in a big integration test right before release day. The goal is catching discrepancies while change scope is small and traceable.

### 6.1. Iterative Verification Cycle

~~~text
Choose a slice
      |
      v
Specify contract and behaviors to preserve
      |
      v
Make a small change
      |
      v
Re-read structure and call paths
      |
      v
Run appropriate tests + check side effects
      |
      v
Compare with baseline / oracle
      |
      +---- Unexplained discrepancy ---> Stop, investigate, fix
      |
      v
Record evidence and status
      |
      v
Choose next slice
~~~

Every cycle needs a **stop condition**. When an unexplained discrepancy appears, do not stack more migrations on top of it, or investigation scope grows rapidly.

### 6.2. Verify Across Layers

| Verification Layer | What to Confirm | Example |
| --- | --- | --- |
| Unit | Local rules remain accurate | Shipping fee just below, at, and above threshold |
| Contract | Callers receive expected protocol | JSON, error types, API signatures |
| Integration | Components interact properly | Repository persists right total |
| Side-effect | Correct side-effect count and order | Gateway called only after validation |
| State | Valid state after success/failure | Never leave orders half-completed |
| Compatibility | Legacy users keep working during transition | Legacy API adapter calls new policy |
| Operational | Observable and recoverable | Metrics, safe logs, rollback/fix-forward |

Not every slice needs all layers. A pure function may only need unit tests and structural review. A transaction or payment change needs integration tests, failure checks, and an operational plan.

### 6.3. Compare Before/After Using an Independent Oracle

With a baseline, you can run the same inputs through old and new implementations to detect differences. Yet classify them:

- **Allowed difference:** confirmed bug fix or requirement change.
- **Unintended difference:** wrong result, different exception, altered side-effect ordering.
- **Unknown difference:** missing contract or unrepresentative baseline data.

Never treat the old implementation as an infallible oracle. It is merely an **observation anchor**; the target contract decides which outcomes must stay.

### 6.4. Differential Testing Fits Only Safely Comparable Behavior

For pure calculations, you can compare outputs:

~~~java
long oldResult = legacyPolicy.feeVnd(subtotalVnd, vip);
long newResult = newPolicy.feeVnd(subtotalVnd, vip);
assertEquals(oldResult, newResult);
~~~

This checks equivalence for **inputs where old behavior must be preserved**. Where the old implementation is known wrong at a boundary, write a separate test against the new oracle rather than requiring both versions to match everywhere.

Never run two side-effecting implementations simultaneously on real data just to compare. Two payment captures, two emails, or two DB writes cause real harm. For side effects, use fakes, sandboxes, read-only mode, or isolated fixtures.

### 6.5. Verify What Must Not Happen

Besides asserting positive results, verify:

- When validation fails, the repository is not written.
- Unauthorized users never trigger gateway calls.
- Timeouts do not automatically mark a transaction definitively failed when outcome is unknown.
- Retries with the same key do not create duplicate side effects per contract.
- Exceptions do not leave resources unclosed.
- Subsequent calls never read temporary state left by previous calls.

These negative assertions often catch orchestration bugs missed by tests checking only "returns the right value."

## 7. Java Example: Extracting a Policy Out of Existing Code

Suppose both controller and batch have shipping-fee formulas. We want to centralize the rule without changing the order-creation API in the same slice.

### 7.1. Before Migration

~~~java
public final class LegacyCheckoutService {
    private final OrderWriter writer;

    public LegacyCheckoutService(OrderWriter writer) {
        this.writer = writer;
    }

    public long createOrder(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        long feeVnd;
        if ((vip && subtotalVnd >= 300_000L)
                || subtotalVnd >= 500_000L) {
            feeVnd = 0L;
        } else {
            feeVnd = 30_000L;
        }

        long payableVnd = Math.addExact(subtotalVnd, feeVnd);
        writer.save(payableVnd);
        return payableVnd;
    }

    public interface OrderWriter {
        void save(long payableVnd);
    }
}
~~~

This is a simplified example. Assume **OrderWriter.save** is a write boundary with an existing clear contract; it omits transaction details and order IDs.

### 7.2. First Slice: Add Pure Policy

File **ShippingPolicy.java**:

~~~java
public final class ShippingPolicy {
    private static final long VIP_FREE_FROM_VND = 300_000L;
    private static final long FREE_FROM_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    private ShippingPolicy() {}

    public static long feeVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        boolean free =
                (vip && subtotalVnd >= VIP_FREE_FROM_VND)
                || subtotalVnd >= FREE_FROM_VND;
        return free ? 0L : STANDARD_FEE_VND;
    }
}
~~~

After adding the class, **do not delete the old formula yet**. Re-read the structure:

- The policy holds only fee rules, depending on no repositories or frameworks.
- Thresholds have names and VND units.
- The method holds no state across calls.
- Validation and exceptions are explicit.

Verify behavior:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    @Test
    void chargesRegularFeeBelowThreshold() {
        assertEquals(30_000L,
                ShippingPolicy.feeVnd(499_999L, false));
    }

    @Test
    void waivesRegularFeeAtThreshold() {
        assertEquals(0L,
                ShippingPolicy.feeVnd(500_000L, false));
    }

    @Test
    void waivesVipFeeAtVipThreshold() {
        assertEquals(0L,
                ShippingPolicy.feeVnd(300_000L, true));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingPolicy.feeVnd(-1L, false));
    }
}
~~~

JUnit Jupiter is a test dependency declared in the build; it is not bundled in the JDK. Test cases use independently written expected values derived from the contract rather than calling the implementation itself to compute expectations.

### 7.3. Second Slice: Migrate One Caller While Keeping Service Contract

Replace the fee logic inside **createOrder**:

~~~java
public long createOrder(long subtotalVnd, boolean vip) {
    long feeVnd = ShippingPolicy.feeVnd(subtotalVnd, vip);
    long payableVnd = Math.addExact(subtotalVnd, feeVnd);
    writer.save(payableVnd);
    return payableVnd;
}
~~~

Re-read structure:

- The service still owns orchestrating order persistence.
- The fee policy has one single owner.
- Data passes explicitly via parameters.
- No new mutable fields exist.
- Calculation order before invoking the writer stays unchanged.

Verify service behavior with a fake:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class CheckoutServiceMigrationTest {
    @Test
    void savesTheExpectedAmountOnce() {
        AtomicInteger calls = new AtomicInteger();
        long[] saved = {-1L};

        LegacyCheckoutService.OrderWriter writer = amount -> {
            saved[0] = amount;
            calls.incrementAndGet();
        };
        var service = new LegacyCheckoutService(writer);

        long result = service.createOrder(500_000L, false);

        assertEquals(500_000L, result);
        assertEquals(500_000L, saved[0]);
        assertEquals(1, calls.get());
    }

    @Test
    void invalidSubtotalDoesNotWrite() {
        AtomicInteger calls = new AtomicInteger();
        var service = new LegacyCheckoutService(
                amount -> calls.incrementAndGet());

        assertThrows(IllegalArgumentException.class,
                () -> service.createOrder(-1L, false));
        assertEquals(0, calls.get());
    }
}
~~~

These tests verify service interaction with a fake writer. They **do not prove** the real DB commits atomically or that the writer cannot time out after writing. Those guarantees require integration tests at the storage boundary.

### 7.4. Third Slice: Migrate Batch After Confirming Policy

Before replacing the batch formula, verify it truly uses **the same policy**. If the batch processes historical orders using the fee rate at creation time, it may need to read a stored **policyVersion** rather than applying the current policy.

Only when contracts confirm the same rule should you switch:

~~~java
long feeVnd = ShippingPolicy.feeVnd(subtotalVnd, vip);
~~~

After migrating the batch:

- Run batch tests on representative and boundary inputs.
- Confirm exported file formats or messages did not change.
- Check record counts and monetary totals in fixtures.
- Confirm no old formula remains in callers within scope.
- Check whether batch retries or re-runs avoid duplicate side effects.

### 7.5. Final Slice: Remove Old Logic When No Users Remain

Delete the old implementation only when:

- Callers have migrated or old adapters have separate plans.
- Contract tests confirm interfaces are preserved.
- New tests cover required branches.
- No jobs, modules, or scripts still depend on it.
- You can clearly trace the new policy as the source of truth.

Do not delete a method merely because searching the current module finds no callers; it may be a public API used by external modules or clients.

## 8. Compatible Migration of APIs, Schemas, and Data

Re-reading structure after each slice is especially vital when modifying public boundaries or persistent data.

### 8.1. APIs: Keep Old Callers Working During Transition

When renaming a public method, add the new API and retain an adapter:

~~~java
public final class ShippingFacade {
    public long shippingFeeVnd(long subtotalVnd, boolean vip) {
        return ShippingPolicy.feeVnd(subtotalVnd, vip);
    }

    @Deprecated(since = "2.0", forRemoval = false)
    public long getShipFee(long subtotalVnd, boolean vip) {
        return shippingFeeVnd(subtotalVnd, vip);
    }
}
~~~

This example assumes both methods share identical semantics. If the old API behaved differently, never forward blindly. Test old callers, document migration, and define support timelines.

After each migration step:

- Confirm new callers use the new API.
- Confirm old callers still receive results per contract.
- Monitor unmigrated consumers if observability exists.
- Never remove adapters while supported clients remain.

### 8.2. Database: Expand, Migrate, Contract

Renaming columns or normalizing data must account for coexisting running application versions:

1. **Expand:** add new columns/structures while retaining old ones.
2. **Migrate:** backfill data and keep writers compatible.
3. **Verify:** reconcile old/new data, record counts, and constraints.
4. **Switch:** point readers to the new structure per plan.
5. **Contract:** drop old structures only once zero consumers remain.

After each phase, confirm:

- Schema matches executed migrations.
- Unbackfilled records stay within allowed thresholds.
- Active writers keep data consistent.
- New readers handle both old and new data accurately.
- Rollback or fix-forward options have been evaluated.

Dual-write is not automatically safe. When writing across two different systems, one can succeed while the other fails. Use transactions, outboxes, idempotency, or reconciliation per actual architecture.

### 8.3. Units, Nulls, and Default Values

Changing **total** to **totalVnd** is not merely a rename if historical data could contain multiple currencies or units. Confirm:

- Were legacy values genuinely VND or already normalized?
- Are there null, negative, or out-of-domain rows?
- Did rounding rules match prior behavior?
- Do default values cause legacy records to be misinterpreted?
- Do reports, exports, and consumers read the old column?

Never backfill with a guessed formula without evidence of data semantics.

## 9. Observe the System After Each Partial Deployment

Pre-merge tests verify modeled scenarios. Once a change runs in staging or production, confirm actual behavior matches initial assumptions.

### 9.1. Choose Signals Matching Migration Goals

| Goal | Signals to Monitor | What to Avoid |
| --- | --- | --- |
| Extract pricing policy | Fee distribution, confirmed discrepancies, calculation errors | Logging full customer data |
| Migrate callers | Request share across new/old paths, errors by version | Not knowing which callers still use the adapter |
| Change schema | Backfilled rows, mismatch counts, read/write errors | Watching only whether the migration job exited success |
| Change payment flow | `PENDING/UNKNOWN` states, timeouts, retries, duplicates | Marking timeouts as definitive failures |
| Reduce dependencies | Callers still hitting old API, modules importing legacy code | Deleting API before verifying consumers |

Metrics need clear names, units, and labels distinguishing versions/paths while avoiding high cardinality or sensitive identifiers. Logs and traces must aid investigation without leaking tokens, payment data, or personal details.

### 9.2. Compare Before/After Using the Same Definition

If pre-migration measured **order creation error rate** under one definition, post-migration must use the identical definition and scope. Changing metric formulas at the same time can make numbers look better merely because counting changed.

Record:

- Compared time windows and traffic levels.
- Code and configuration versions.
- Migrated modules/callers.
- Rollout percentage and active feature flags.
- Differences in data or environmental conditions.

Never claim "30% fewer errors" without a baseline, representative sample, or controlling for traffic and environment shifts.

### 9.3. Canary or Cohort Rollout

If supported, shift a small group of callers or percentage of traffic first. Monitor:

- Error rates and error types.
- p50/p95/p99 latency where relevant.
- Retry and timeout counts.
- Business outcome discrepancies.
- Created/updated record counts and final statuses.
- Resources like connection pools, CPU, and memory.

Expand rollout when predefined criteria are met. If thresholds are breached, halt migration, investigate, and roll back or fix-forward per plan.

Canaries do not guarantee all data cohorts are represented. Sample cohorts must be diverse enough for the risks under test; for financial or tenant data, ensure selection never introduces bias or data leakage.

## 10. Plan Rollback and Fix-Forward

A migrated slice is safe only when you know how to handle unsatisfactory outcomes. However, code rollback does not always revert data or side effects.

### 10.1. Questions Before Shipping a Slice

- Can we revert to the previous code version?
- Is the new schema still compatible with old code?
- Can old code read newly written data properly?
- Were external messages, emails, or payments already sent?
- If irreversible side effects occurred, what is the reconciliation/compensation procedure?
- Who holds authority to halt rollout and trigger recovery?
- Are logs and data sufficient to determine real state?

### 10.2. Code Rollback Differs from Business Rollback

For example, new code successfully captured payment and saved status **PAID**. If a subsequent deployment rolls back to old code, the payment capture does not vanish. Similarly, a migration that dropped an old column can prevent old code from running.

Therefore:

- Keep schemas compatible during rolling deploys.
- For external side effects, use idempotency and reconciliation procedures.
- For migrated data, prepare verified restore or reverse-migration plans where feasible.
- When reversing safely is impossible, define a **fix-forward** path and decision-maker.

### 10.3. Define Stop Conditions Before Rollout

An example plan might state:

~~~text
Slice: Route 10% of requests to new PricingPolicy

Continue when:
  - Zero unexplained output discrepancies.
  - Error rate stays within agreed operational threshold.
  - Latency does not exceed limit.
  - Zero order records in invalid status.

Halt and investigate when:
  - Confirmed fee-calculation discrepancy occurs.
  - Duplicate side effects occur.
  - Data mismatch exceeds threshold.
  - Metrics can no longer identify execution paths.

Recovery:
  - Disable new route if data remains compatible.
  - If written data cannot be reversed,
    execute prepared fix-forward/reconciliation procedure.
~~~

Thresholds must be grounded in product SLOs and risk levels rather than copying these illustrative numbers as defaults.

## 11. Migration Habits That Easily Lose Track of Behavior

### 11.1. Migrate All at Once and Run Tests Only at the End

When slices pile up together, a single failing test may tie to multiple edits. Investigation scope widens and can mask the earliest discrepancy.

**Better way:** after each slice, re-read structure, run targeted tests, document discrepancies, and proceed only once results are explained.

### 11.2. Treat the Old Implementation as an Absolute Oracle

Old code may hold known bugs, corrupt data, or accidental behaviors nobody wants to keep. If all new tests merely assert equality with old code, defects get preserved.

**Better way:** separate characterization tests from target-contract tests. Document accepted discrepancies and their reasons.

### 11.3. Test Only the New Class and Forget Callers

A new `PricingPolicy` may be right while controller and batch still call old formulas. Green tests on the new class do not prove the system migrated.

**Better way:** after migrating, inspect every entry point, run contract tests, check real call paths, and search for callers still tied to legacy implementations.

### 11.4. Delete Old Code Before Verifying Consumers

Seeing zero callers in the current module does not mean the API is unused elsewhere. Jobs, scripts, external clients, or plugins may still rely on it.

**Better way:** check public scope, supported versions, logs/telemetry if available, and migration plans. Keep adapters for the required compatibility window.

### 11.5. Run Two Side-Effecting Branches in Production to Compare

Running both old and new code works for pure math, yet is dangerous if both write DBs, charge money, or send notifications.

**Better way:** use fixtures, sandboxes, read-only shadow runs, or pure-result comparisons; never duplicate side effects on live data.

### 11.6. Change Schema and Code Without a Compatibility Phase

Rolling deployments run old and new versions side by side. Dropping an old column immediately breaks old nodes; old nodes writing old columns after backfill skew new data.

**Better way:** expand–migrate–verify–switch–contract; check readers and writers at every phase.

### 11.7. Test Only the Happy Path

One successful run does not verify timeouts, retries, missing data, mid-way failures, cleanup, or concurrency.

**Better way:** identify failure points and verify post-error states, including side effects that **must not occur**.

### 11.8. Refactor Too Many Concepts Simultaneously

Changing domain names, frameworks, package layout, database, and protocols together leaves reviewers unable to see which boundary caused a behavior shift.

**Better way:** favor one structural goal per slice, keep diffs readable, and separate bug fixes or feature changes when possible.

## 12. Migration Log to Preserve Context Across Slices

When work spans multiple PRs or contributors, keep a short record so no one has to re-infer context from scratch.

A template:

~~~text
Code area:
  CheckoutService / ShippingPolicy

Problem:
  Fee formula duplicated in controller and batch.

Confirmed contracts:
  - VIP free from 300,000 VND.
  - Standard free from 500,000 VND.
  - Negative subtotals rejected.

Completed slices:
  - Added ShippingPolicy.
  - Controller migrated.

Evidence:
  - Unit tests for both thresholds and negative cases.
  - Controller response contract tests.
  - Order write count unchanged.

Not yet migrated:
  - OrderBatch still uses old formula.

Remaining risks:
  - Batch processes historical orders; policy version needs confirmation.

Next slice:
  - Verify batch contract, migrate caller if same policy applies.

Cleanup conditions:
  - Zero remaining valid consumers of old formula.
~~~

This is an illustrative log example. Never put secrets, tokens, or personal data into migration logs.

### 12.1. What to Update After Each Step

- Which slice completed and which commit/version holds it?
- Which callers have migrated?
- Which behaviors stayed unchanged and which discrepancies were approved?
- Which tests or checks ran, and across what scope?
- Which structural aspects changed after re-reading?
- Which risks remain and who owns them?
- What is the next step and criteria to remove old adapters/flags/schemas?

This log aligns reviewers, maintainers, and on-call operators, especially when the person executing changes is not the original system author.

## 13. Checklist After Each Migrated Slice

Before marking a slice complete, use the checklist below.

### 13.1. Re-Read Structure

- [ ] Are class/method responsibilities clearer after the change?
- [ ] Have all callers in scope been identified and checked?
- [ ] Were unnecessary new or circular dependencies avoided?
- [ ] Is data passed explicitly via parameters/results instead of hidden state?
- [ ] Is ownership of mutable objects, transactions, and resources clear?
- [ ] Are there temporary states, manual resets, or secret call orders?
- [ ] Is there leftover legacy logic or an unused new abstraction?
- [ ] Are APIs, schemas, configs, and related docs consistent?

### 13.2. Verify Behavior

- [ ] Is there an independent oracle for target behavior?
- [ ] Have happy paths and key boundary values been tested?
- [ ] Have invalid inputs and contracted error types been tested?
- [ ] Do side effects happen the right number of times and in the right order?
- [ ] Is state valid after errors?
- [ ] Have retries, timeouts, idempotency, and concurrency been checked where relevant?
- [ ] Are resources closed and transaction boundaries clear?
- [ ] Are legacy caller contracts/APIs preserved during compatibility?
- [ ] Did tests run against the right modules, profiles, and artifacts?

### 13.3. Prepare the Next Step

- [ ] Are discrepancies from the baseline explained?
- [ ] Are legacy bugs distinguished from intentional behavior changes?
- [ ] Do appropriate metrics/logs/traces exist for post-deploy observation?
- [ ] Have rollback or fix-forward paths been evaluated?
- [ ] Are residual risks and owners documented?
- [ ] Are clear criteria defined to advance to the next slice or delete old adapters?

If an item does not apply, briefly record why. Checklists aid thinking; never check every box purely as a formality.

## 14. Practice Scenario

A Java order-management system has run for years. The repository contains:

~~~text
orders-api
  - OrderController
  - OrderService

orders-batch
  - RecalculateOrderJob

orders-domain
  - Order
  - PricingPolicy (not yet used by all callers)

database
  - orders.total
  - orders.shipping_fee
~~~

Observed current state:

- **OrderService** calculates shipping fees itself.
- **RecalculateOrderJob** has its own formula with a different threshold.
- Some legacy orders do not store a policy version.
- The controller returns JSON field **total**.
- The job runs nightly and may be re-run after timeouts.
- Unit tests cover only one VIP customer case with subtotal above the threshold.

The team wants to consolidate all logic into **PricingPolicy**, rename the JSON field to **payableVnd**, normalize the DB schema, and rewrite the job.

### 14.1. Questions

1. Before editing, which entry points, callers, readers, and writers must be identified?
2. Why cannot different fee thresholds in service and batch automatically be assumed to be the same code-duplication bug?
3. Which behaviors need characterization tests and which need business oracles?
4. Break the work into at least four slices; for each slice, state what structure to re-read and which tests to run.
5. If legacy orders lack policy versions, what must be verified before recalculating totals?
6. Can JSON **total** immediately be renamed to **payableVnd**? What adapters or versioning are needed?
7. If the job times out and re-runs, what side effects can happen? What idempotency or checkpoints are needed?
8. How do you know all callers have migrated and the old formula can be deleted?
9. After deploying to a small cohort, which metrics should be compared?

### 14.2. Reference Hints

- Map the controller, batch, service, domain policy, repository, API consumers, reports, and all other writers of the two DB columns.
- Two different thresholds could be a bug or two policies separated by effective time/order type. Confirm historical contracts before merging.
- Characterization tests record current behavior; business oracles define policies that must govern new and old orders.
- Possible slice order: investigate and add tests; confirm/extract policy for new orders; migrate controller and verify JSON; migrate batch with idempotency; run compatible schema migration; finally delete old structures.
- For historical orders, know the policy active at creation time, data sources, and how missing info is handled. Do not apply current thresholds to historical data unless contracts allow it.
- JSON is an external contract; keep the old field, versioning, or compatibility mechanisms while clients migrate.
- The job needs checkpoints/idempotency so re-runs do not create duplicate records or side effects; timeouts do not prove a prior run did not write.
- Delete old formulas only after confirming callers, jobs, scripts, and external clients have migrated, supported by tests/telemetry.
- Monitor total-amount discrepancies, recalculated order counts, job errors, duplicates, latency, DB mismatches, and consumers still calling the old API.

## 15. Common Misconceptions

**"Legacy code without tests must be rewritten first."** You can start by mapping and adding characterization tests for one critical slice. You do not need a full rewrite to get initial evidence.

**"Green old tests mean behavior is right."** Tests may record bugs too. Distinguish current state from target contracts.

**"Testing only the new class suffices."** Old callers may still take old paths or pass data with different semantics. Check real call paths.

**"Running full tests at the end is enough."** When multiple changes stack up, finding where a discrepancy began is hard. Verify after each slice.

**"Extracting methods automatically improves structure."** Helpers can introduce temporal coupling if they read hidden state or require secret call orders.

**"Comparing old and new code always proves equivalence."** Old code can be buggy. Comparison is meaningful only when you know which behaviors to preserve and which to fix.

**"Two versions can run in production to compare."** Only suitable for pure math or safe reads. Never duplicate payments, DB writes, or notifications.

**"Changing schema and code in one shot is simpler."** Rolling deployments, old jobs, and historical data often require compatibility phases.

**"Seeing no callers in the module means an API can be deleted."** External consumers, scripts, or jobs may sit outside the search scope.

**"Code rollback restores the old state."** Side effects and written data do not vanish automatically. Reconciliation, compensation, or fix-forward may be needed.

**"A completed checklist means zero risk."** Checklists prevent oversights; conclusions still rest on evidence and verified scope.

## 16. Key Takeaways

- Before migrating, **read actual structure and usage paths**: entry points, callers, dependencies, data flow, state, and side effects.
- Record **current behavior** and distinguish it from **target contracts**; characterization tests must never inadvertently turn old bugs into standards.
- Break work into slices with clear boundaries and completion criteria; preserve atomicity where data or business invariants require it.
- After **each slice**, re-read structure, verify callers, and run appropriate tests for outputs, boundaries, errors, and side effects.
- Compare old and new implementations only on safe paths; never duplicate side effects to gather evidence.
- For APIs, schemas, and jobs, ensure compatibility, migrations, idempotency, and recoverability before deleting old structures.
- Record discrepancies, evidence, residual risks, and advancement criteria. Migration quality lies in **step-by-step understandability and verifiability**, not how many lines of code you replace quickly.
