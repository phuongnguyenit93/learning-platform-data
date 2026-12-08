# Amount conservation property

## 1. What is an amount conservation property?

In business logic security, an **amount conservation property** verifies that operations only move money according to permitted rules, without creating or losing funds due to calculation bugs, missing ledger entries, retries, or invalid state transitions.

For example, if one wallet is debited 10,000 VND while the recipient wallet is credited only 9,000 VND, and there is no valid fee, tax, or recipient for the remaining 1,000 VND, the operation violates amount conservation. Conversely, crediting a recipient wallet without debiting the source can create unintended value.

Property-based testing expresses the general rule and then generates diverse data and operation sequences to search for counterexamples. Instead of testing only a single 10,000 VND transfer, we test small amounts, near-limit balances, fee rounding, duplicate requests, and concurrent execution schedules.

In the **Property Testing** chapter of the business logic security module, this lesson focuses on:

- Defining the exact scope, units, and conservation equation.
- Generating data to uncover arithmetic and state transition bugs.
- Checking committed effects rather than just return values.
- Combining conservation with object-level authorization, limits, transactions, and idempotency.
- Shrinking a counterexample into a reproducible scenario.

Conservation is an important condition, but it does not prove that every money movement is valid. An unauthorized transfer can still debit a source and credit a destination in perfect balance.

## 2. Defining boundaries before writing the equation

### 2.1. Closed scope

Suppose an internal wallet system manages two wallets and a fee account. All three share the same currency, with no external deposits or withdrawals during the operation under test.

Let:

- `A_i`: available balance of wallet i.
- `H_i`: reserved balance of wallet i.
- `F`: balance in the fee account within the model's scope.
- `T`: total value within that scope.

If available and reserved are separate buckets, we have:

```text
T = sum(A_i + H_i) + F

For a valid internal movement:
T_after = T_before
```

You must sum **non-overlapping** money buckets. If a `balance` field already includes reserved funds, do not compute `balance + reserved`, or funds will be counted twice.

This model is a simplified wallet model for the lesson. It does not require arbitrarily summing every accounting ledger in a real system.

### 2.2. Scope with external inflows or outflows

If the scope includes only customer wallets, a fee transferred to an out-of-scope platform account will validly reduce the wallet total. In that case, flows across the boundary must be accounted for:

```text
T_after - T_before
    = authorizedExternalIn - authorizedExternalOut
```

Examples:

| Event | Impact on in-scope total |
| --- | --- |
| Transfer between two in-scope wallets | Unchanged |
| Confirmed external deposit | Increases by the recognized deposited amount |
| Successful external withdrawal | Decreases by the contracted withdrawal amount |
| Fee collected into an out-of-scope fee account | Decreases by that fee amount |
| Move from available to reserved within the same wallet | Unchanged if both buckets are counted |

The source determining external flows must be independent of the bug being sought. If you read the system's own erroneously written entries to infer "valid inflows", the equation may balance itself even when the system created unauthorized money.

### 2.3. Separating by currency and ownership scope

Do not add 100 units of one currency to 100 units of another and treat a total of 200 as a meaningful invariant.

Check per `currency` and per defined ledger scope. If the system requires tenant isolation, you must also verify there is no unauthorized cross-tenant movement. An erroneous transfer from tenant A to tenant B might preserve the platform-wide total yet still be a severe security vulnerability.

If a fee account is shared across tenants, or authorized cross-tenant settlements exist, explicitly model cross-boundary flows rather than forcing every tenant total to always remain constant.

## 3. Running example: transfer with fee and reservation

Illustrative contract:

1. Alice and Bob belong to the same tenant; Alice is authorized to transfer from her wallet.
2. The requested amount `gross` must be greater than 0.
3. The fee is deducted from `gross`, not charged on top of `gross`.
4. Bob receives `net = gross - fee`.
5. The server decides the fee policy; the client cannot supply `fee` or `net`.
6. A command can be settled or released from reservation only once.
7. Available, reserved, or recipient balances must never become negative.
8. Approval-affecting data, if the workflow includes approval, must match the authorized content.

Suppose Alice has 100,000 VND, Bob has 50,000 VND, and the fee is 2% of the transfer amount. Alice requests a transfer of `gross = 10,000`.

| Moment | Alice available | Alice reserved | Bob available | Fee account | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Initial | 100,000 | 0 | 50,000 | 0 | 150,000 |
| Reserved | 90,000 | 10,000 | 50,000 | 0 | 150,000 |
| Settled | 90,000 | 0 | 59,800 | 200 | 150,000 |

If cancelled before settlement, 10,000 VND moves from Alice's reserved bucket back to available. Nothing is credited to Bob or the fee account.

If the settlement request is resent after already succeeding, all four buckets must remain unchanged. However, checking the total alone is insufficient: duplicate settlement could simultaneously debit Alice and credit Bob, keeping the total at 150,000 while charging Alice twice.

## 4. From total conservation to a sufficiently strong invariant suite

A property suite should combine the following conditions:

| Code | Property | Detectable bugs |
| --- | --- | --- |
| P1 | In-scope total changes by exact boundary flows | Money creation or loss |
| P2 | Each operation records exact deltas per account | Correct total debited, wrong recipient or wrong fee |
| P3 | Non-negative buckets remain non-negative | Spending beyond balance while total still balances |
| P4 | Retry of the same operation produces no extra monetary effect | Repeated debit and credit that still conserves total |
| P5 | Business-rejected operation changes no balances or entries | Rejecting after already debiting source |
| P6 | State and ledger entries match | Reported completed while reserved funds remain |
| P7 | Each valid settlement or refund has a single business identity | Using a new key to reprocess the same payment obligation |
| P8 | Actor, target object, and payload are all authorized | Unauthorized transfer that is arithmetically balanced |
| P9 | Ledger and balance projection reconcile | Ledger is right, but wallet displays or allows overspending |

For double-entry accounting, a core principle is that total debits equal total credits within each posted entry group, per currency. Whether debits and credits increase or decrease a balance depends on the account type; one should not assume summing all displayed balances always equals 0. See [TigerBeetle — Financial Accounting](https://docs.tigerbeetle.com/coding/financial-accounting/).

In this lesson's wallet model, signed deltas can be used:

```text
deltaAlice = -gross
deltaBob   = gross - fee
deltaFee   = fee

deltaAlice + deltaBob + deltaFee = 0
```

Beyond checking individual operations, re-check totals and reconcile projections after a sequence of operations. Two observation layers help distinguish entry mistakes from balance-update mistakes.

## 5. Choosing money representations so arithmetic does not fool properties

### 5.1. Integers in smallest currency units

One option is storing `Money(currency, minorUnits)`, where `minorUnits` is an integer in the smallest unit supported by the system for that currency.

In the transfer examples of this lesson, all amounts are integer VND and use the same currency. When applied to other products, the number of decimal places must follow server-managed currency configuration.

Do not use `float` or `double` as an oracle for money requiring minor-unit precision. Nor should you use unchecked `long` addition to test a system that also uses `long`: the same overflow bug could appear on both sides.

You can use:

- `Math.addExact`, `subtractExact`, `multiplyExact` to catch overflow in appropriate calculations.
- `BigInteger` in the reference model and test aggregations.
- Explicit business caps so values stay within storage representation limits.

Detecting overflow is not enough. If a calculation fails, no partial updates may remain committed.

### 5.2. When inputs are decimal strings

If an API accepts decimal strings, convert them according to a specific policy. The example below chooses to **reject fractional parts that cannot be represented exactly**, rather than rounding automatically:

```java
static long toMinorUnits(String text, int currencyScale) {
    BigDecimal amount = new BigDecimal(text);
    if (amount.signum() < 0) {
        throw new IllegalArgumentException("Negative amount");
    }

    return amount
        .setScale(currencyScale, RoundingMode.UNNECESSARY)
        .movePointRight(currencyScale)
        .longValueExact();
}
```

`currencyScale` in the example must come from a trusted configuration. Accepting zero, string length, numeric notation, and amount limits are additional product input rules.

`BigDecimal` allows controlling scale and rounding mode; `longValueExact()` catches values that cannot convert accurately to `long`. When comparing numeric values, understand that `BigDecimal.equals` also considers scale, whereas `compareTo` compares numeric value. See [Java — BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html).

Do not construct a `BigDecimal` from an imprecise `double` and expect to recover the original decimal value.

### 5.3. Fees and rounding remainders require a policy

Suppose the illustrative fee policy is:

```text
fee = floor(gross * feeBps / 10_000)
net = gross - fee
```

This formula applies only to non-negative values in the example contract. A basis point is one ten-thousandth; 200 corresponds to 2%.

The oracle should multiply using `BigInteger` and divide per policy. Do not call the production fee calculation function directly to compute expected results.

If splitting 100 minor units across three recipients, rounding individually to 33, 33, 33 leaves one unit short. You can allocate 34, 33, 33 according to a published deterministic priority order. Properties must verify that the sum of shares equals 100 and follows the remainder allocation rule.

A "rounding discrepancy" account or field is valid only when there is an explicit policy governing how it arises and its bounds. Never use it as a dumping ground to absorb arbitrary mismatches and force an equation to balance.

For amounts normalized to integer minor units, assert exact equality. Tolerances like `abs(after - before) <= 1` per transaction can ignore a one-unit leak repeated thousands of times.

## 6. Structure of a fault-catching property

A good property has four clear parts:

```text
For all: generated initial states and inputs
Given: defined contract, permissions, and policies
When: invoke the system under test
Then: compare committed state against the independent model
      and verify all relevant invariants
```

For valid operations, do not require only "total unchanged". You must prove the operation is accepted and produces the exact deltas. An implementation that always rejects every request also leaves the total unchanged, yet fails business requirements.

For forbidden operations, require a specific rejection outcome and no monetary changes. Do not treat a timeout or connection error as a guaranteed rejection: the operation might have committed before the response was lost.

The oracle should have at least two perspectives:

- **Expected model:** computes deltas from initial state, authorized data, and reference policy.
- **System observation:** reads actual balances, ledger entries, status, and external effects.

Do not read initial balances at one point in time and individual accounts afterward at inconsistent points while other transactions are running. In integration tests, use a consistent snapshot or isolate the entire test case's data scope. A total assembled from snapshots at different instants can falsely report lost money.

## 7. Designing generators around business risks

### 7.1. Generating valid data relationally

Under a contract where fees are deducted from `gross`, the source wallet only needs `gross`, not `gross + fee`. Generators must accurately reflect this contract.

One strategy:

1. Generate `gross > 0`.
2. Generate spare available balance `extra >= 0`.
3. Set Alice's initial balance to `gross + extra`.
4. Generate Bob's balance and fee rate within server-permitted bounds.
5. Create two wallets in the same tenant, same currency, with the actor owning the source wallet.

Building relationships between values upfront reduces sample discarding. Do not independently generate balances and amounts and then discard most samples due to insufficient funds.

### 7.2. Generating invalid data groups separately

| Group | Samples to include | Expectation |
| --- | --- | --- |
| Invalid amount | Negative, 0 if forbidden, exceeding product limits | Reject and leave monetary data unchanged |
| Insufficient funds | `gross = available + 1` | Do not debit source or create reservation |
| Overflow risk | Crediting recipient exceeds storage domain | Reject safely, no partial update |
| Currency mismatch | Incompatible source and destination | Never treat two currencies as one |
| Unauthorized | Change source wallet ID or tenant | No unauthorized ledger entries |
| Tamper server-owned parameters | Inject `fee`, `net`, `approvedAmount` | Forged values are not applied |
| Invalid state | Settle after reservation was already released | Do not create a second monetary effect |
| Idempotency conflict | Same key with semantically different payload | Do not misexecute or return wrong result |

Storage limits may be narrower than `long`, such as a fixed-precision numeric column. Properties must test the actual limits of both the contract and the database.

### 7.3. Proactively feeding boundary values into the generator

Useful values include:

- One minor unit.
- Amount equal to exact available balance.
- Amount one unit greater than available balance.
- Values immediately before, at, and after fee tiers or limits.
- Fee divisions with and without remainders.
- Very small amounts causing fee to equal 0.
- Values near the maximum of amounts, balances, and intermediate calculations.
- Repeated reserve-then-release sequences.

Monitor distribution to ensure insufficient-funds cases, retries, rounding remainders, and limit hits actually occur. Running many samples in an easy region cannot compensate for missing a risk category.

## 8. Java example with jqwik and a BigInteger oracle

The snippet below illustrates generators and a property. The `WalletFixture`, snapshot, and client APIs are project test adapters, **not built-in jqwik APIs**. You must implement them to call the real system and read committed state.

The example assumes the fixture creates an isolated scope with two wallets and a fee account, all in VND, with reserved funds and the fee account initially at 0. Fee policy is configured server-side by the fixture. Initial balances are created via a valid fixture mechanism, excluding setup funding from the flows of the operation under test.

```java
import net.jqwik.api.*;
import java.math.BigInteger;
import java.time.Duration;
import static org.junit.jupiter.api.Assertions.*;

record TransferCase(
    long aliceMinor,
    long bobMinor,
    long grossMinor,
    int feeBps
) {}

@Provide
Arbitrary<TransferCase> validTransfers() {
    var gross = Arbitraries.longs().between(1, 1_000_000_000L);
    var extra = Arbitraries.longs().between(0, 1_000_000_000L);
    var bob = Arbitraries.longs().between(0, 1_000_000_000L);
    var bps = Arbitraries.integers().between(0, 2_000);

    return Combinators.combine(gross, extra, bob, bps)
        .as((g, e, b, r) -> new TransferCase(
            Math.addExact(g, e), b, g, r
        ));
}

@Property(tries = 300)
void settledTransferConservesAmount(
    @ForAll("validTransfers") TransferCase c
) {
    try (var fx = WalletFixture.create(
        c.aliceMinor(), c.bobMinor(), c.feeBps()
    )) {
        var before = fx.readConsistentSnapshot();

        var transfer = fx.api().createTransfer(
            fx.alice(),
            fx.aliceWalletId(),
            fx.bobWalletId(),
            c.grossMinor(),
            "VND"
        );
        var reply = fx.api().executeTransfer(
            fx.alice(), transfer.id(), "execute-1"
        );

        assertTrue(reply.accepted());
        fx.awaitSettledAndDrained(
            transfer.id(), Duration.ofSeconds(5)
        );

        var after = fx.readConsistentSnapshot();
        BigInteger gross = BigInteger.valueOf(c.grossMinor());
        BigInteger fee = gross
            .multiply(BigInteger.valueOf(c.feeBps()))
            .divide(BigInteger.valueOf(10_000));
        BigInteger net = gross.subtract(fee);

        assertEquals(
            BigInteger.valueOf(c.aliceMinor()).subtract(gross),
            after.aliceAvailable()
        );
        assertEquals(BigInteger.ZERO, after.aliceReserved());
        assertEquals(
            BigInteger.valueOf(c.bobMinor()).add(net),
            after.bobAvailable()
        );
        assertEquals(BigInteger.ZERO, after.bobReserved());
        assertEquals(fee, after.feeAvailable());

        assertEquals(before.totalMinor(), after.totalMinor());
        fx.assertAllWalletBucketsNonNegative();
        fx.assertPostedGroupBalanced(transfer.id(), "VND");
        assertEquals(1, fx.settlementGroupCount(transfer.id()));
    }
}
```

In the example, snapshot amount accessors return `BigInteger`; `totalMinor()` sums each bucket exactly once. Ledger reading helpers must inspect real persisted data, rather than returning an expected object built from the request.

The generator bounds values to focus on valid transfers without hitting `long` overflow. Add separate properties for near-limit values and safe rejection when results cannot be represented.

With integration adapters, each try must isolate data, keys, workers, and simulated provider state. You do not necessarily have to restart the database for every sample; you can share infrastructure while partitioning data scopes and cleaning up properly after each try.

jqwik supports sample generation, seed reporting, and counterexample shrinking. Generator syntax and shrinking mechanics are described in the [jqwik User Guide](https://jqwik.net/docs/current/user-guide).

## 9. Testing state sequences instead of isolated transfers

Many conservation bugs occur in `reserve → settle` or `reserve → release` sequences. Each transfer can be modeled as follows:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RESERVED: Reserve gross
    RESERVED --> SETTLED: Transfer net and fee
    RESERVED --> RELEASED: Return gross to available
```

Delta rules:

| Accepted command | Alice available | Alice reserved | Bob available | Fee |
| --- | ---: | ---: | ---: | ---: |
| Reserve | `-gross` | `+gross` | 0 | 0 |
| Settle | 0 | `-gross` | `+(gross-fee)` | `+fee` |
| Release | `+gross` | `-gross` | 0 | 0 |
| Retry of an already completed step | 0 | 0 | 0 | 0 |
| Command rejected due to invalid state | 0 | 0 | 0 | 0 |

From `SETTLED`, `RELEASE` must not run as if funds were still reserved. If a refund is needed after settlement, that is a separate reversal or refund operation with its own identity and budget.

A reference model can maintain:

```text
wallets: available, reserved, currency, tenant, owner
transfers: gross, feePolicy, source, target, state
acceptedOperations: transferId, step, result
```

Sequence generators create both potentially valid commands and intentionally invalid ones: settle before reserve, release twice, retry after settle, or swap recipient wallet between steps.

After each step at a valid observation point:

1. The model determines acceptance or rejection per contract.
2. The system executes the command across the boundary under test.
3. The test compares the business outcome, status, and per-account deltas.
4. The test verifies totals, non-negativity, and consistency between ledger and projection.

Do not check totals only at the end of a sequence. A money-creation bug followed by a money-loss bug can cancel out in the total, hiding both defects if intermediate committed steps are skipped.

## 10. Idempotency: same amount does not necessarily mean same operation

In this wallet model, `transferId` represents an explicitly created transfer intent. `Idempotency-Key` supports retrying a request within a published scope. These are two related but distinct identity layers.

Two intentional transfers of 10,000 VND from Alice to Bob can be two valid transactions if they have two distinct transfers. They must not be deduplicated merely because the recipient and amount match.

Conversely, an already settled transfer must not be settled again simply because a new request uses a different key.

Required properties:

| Scenario | Expected property |
| --- | --- |
| Same transfer, same key, same content | No additional monetary delta |
| Same transfer, different key, attempt to settle again | Does not create a second settlement |
| Same key, different transfer or payload | Handle conflict per contract; do not run wrong command |
| Two valid transfers with same amount and recipient | Both are processed if funds and permissions suffice |
| Retry after timeout when operation already committed | Return or retrieve old result; no extra debit or credit |
| Different actor reuses a known key | Cannot bypass authorization or read sensitive results |

A retry property can capture a snapshot after the first settlement, resend the command, wait for related work to complete, and require that the monetary snapshot remains unchanged and the transfer's settlement group count stays equal to one.

Do not require every technical field to be immutable: the system may record additional audit rows, attempt counts, or last-accessed timestamps. Compare accurately the fields reflecting monetary effects.

Total conservation alone does not catch all replay bugs. If every replay debits 10,000 from source and credits 10,000 to destination, the total still balances. Effect counts on the same transfer and expected per-account deltas expose the bug.

## 11. Concurrency: conserved totals can still overspend balances

Suppose Alice has 100,000 VND and two different transfers both attempt to send 60,000 VND. If both transactions read the old balance and each writes a balanced debit-and-credit pair, the scope-wide total may remain unchanged while Alice's wallet goes negative.

A concurrency test case needs to coordinate:

1. Create two authorized transfers on the same source wallet.
2. Execute both requests over independent transactions and connections.
3. Control or observe the race window between balance check and reservation write.
4. Let the spawned tasks finish under a scenario without cancellations or top-ups.
5. Verify non-negative balances, conserved total, and at most one transfer settled successfully.

Both HTTP responses might be `202` if the application accepts asynchronously and processes later. Therefore, "one succeeds, one is rejected" here refers to the final business outcome, not necessarily the immediate HTTP status pair at intake.

A client-side start gate does not guarantee that two transactions hit the buggy condition simultaneously. If server-side test hooks are needed, place them in accordance with actual concurrency mechanics. Do not place a barrier requiring both threads to pass a section while the first thread holds an exclusive lock.

For an already reserved transfer, racing `SETTLE` and `RELEASE` is also very useful:

```text
Valid outcome A:
    SETTLED
    reserved becomes 0
    Bob receives net
    fee account receives fee

Valid outcome B:
    RELEASED
    reserved becomes 0
    Alice receives gross back
    Bob and fee account remain unchanged
```

Never accept a hybrid state: Alice receives gross back while Bob still receives net and the fee account still receives fee. That creates money without a valid funding source.

The oracle for concurrent operations should verify that the outcome corresponds to a valid serialization order of the commands, along with invariants at commit points. Reading a total while updates have not formed a consistent snapshot is no substitute for this check.

## 12. Transactions, mid-flight failures, and external money flows

### 12.1. Atomicity of internal updates

Inject intentional failures at boundaries:

| Failure point | Property to check |
| --- | --- |
| After preparing source debit, before writing destination | No partial monetary update is committed on its own |
| After writing ledger entries, before updating status | Ledger, projection, and status commit or roll back together per design |
| After reserving funds, before persisting next-step intent | Funds are not left reserved without a traceable or recoverable operation |
| After commit, before HTTP response | Retry performs no additional debit or credit |
| Worker finishes and crashes before ACK | Redelivering work creates no second settlement |

If the system uses the ledger as the source of truth and updates projections asynchronously, do not force projections to always update in the same transaction as the ledger. Instead, verify ledger atomicity and accurate projection convergence, while proving spending decisions never rely on stale projections in a way that permits overspending.

When rejecting due to overflow, unauthorized access, or insufficient funds, re-read via a fresh connection. In-memory objects or ORM caches may not reflect committed data.

### 12.2. When payment gateways or banks are involved

A database transaction cannot automatically roll back funds already processed by an external provider. If the provider executed the operation but the response was lost, the system needs an indeterminate state, a stable operation identifier, and a lookup/recovery mechanism.

Properties must observe both sides:

- Operation log and amounts actually accepted by the simulated provider.
- Ledger entries, balances, pending states, and reconciliation data inside the application.

Do not simultaneously count a reserved amount and that same amount as externalized funds if the model treats them as the same value in transit. Define non-overlapping buckets and the exact moment value transitions from one bucket to another.

With asynchronous processing, assert final outcomes only after the operation and related jobs have converged within test bounds. "No second charge exists right this instant" is insufficient if a retry is already queued but not yet executed.

A stateful simulator should support "executed but response lost", duplicate callbacks, and delayed responses. Counting HTTP calls is not equivalent to counting successful monetary effects.

## 13. Refunds, fees, and refund budgets

Refunds require both conservation and capping by the original capture. If an original capture is 100,000 VND, two refund requests of 60,000 VND can together exceed the budget even though each request individually is less than the captured amount.

A refund-policy invariant is:

```text
successfulRefundAmount + reservedPendingRefundAmount
    <= refundableBudget
```

When a refund transitions from pending to succeeded, move the amount between the two groups; do not count the same amount in both. On an indeterminate timeout, do not release budget as if the refund had definitely failed.

Fees determine where funds flow. Suppose the original capture had `gross = 100,000`, the recipient received 98,000, and the fee account received 2,000. Different policies lead to:

| Refund policy | Customer credited | Recipient debited | Fee account debited |
| --- | ---: | ---: | ---: |
| Refund both principal and fee | 100,000 | 98,000 | 2,000 |
| Refund principal excluding fee | 98,000 | 98,000 | 0 |
| Full refund to customer, recipient absorbs fee | 100,000 | 100,000 | 0 |

All three rows are arithmetically balanced, yet only the policy permitted by the product is valid. In the last row, the recipient must have sufficient funds for the fee absorbed, or an explicitly recorded funding mechanism; money cannot be conjured to cover the gap.

For partial refunds, define how refunded fees and rounding remainders are allocated. Properties must verify:

- Sum of refunded and pending-reserved amounts does not exceed budget.
- Total refunded fees do not exceed refundable fees under the contract.
- Each partial refund has balanced entries and the correct recipient.
- Retries do not increase the refunded amount.
- Final failed refunds release reserved budget exactly once.
- Multiple partial refunds up to the limit neither overshoot nor undershoot by one minor unit.

Do not assume "transfer then refund" always restores every balance to its initial state. That holds only when the refund contract reverses all monetary effects, including associated fees.

## 14. Foreign exchange and conditional transformation relations

### 14.1. Currency conversion

In a simulated exchange of 100 USD for 90 EUR, there is no integer conservation equation of the form `100 = 90`. Each currency and its counterparty funding source must be tracked individually.

A model with an FX liquidity/inventory account might record:

```text
USD:
    customer -100
    FX pool  +100

EUR:
    FX pool  -90
    customer +90
```

Each currency balances separately within the scope that includes the FX pool. The numbers above are illustrative data, not production exchange rates.

The oracle must also verify authorized quotes, expiry, rate direction, scale, fees, and remainder allocation. A command using a wrong rate can still produce balanced entries per currency.

If counterparty accounts are excluded from the observation scope, represent the corresponding flows across the boundary. Do not convert all balances using an arbitrary rate and treat that as conservation proof.

### 14.2. Metamorphic properties

Metamorphic testing checks relationships across runs with transformed inputs. Useful relationships include:

| Relationship | Conditions that must be defined |
| --- | --- |
| Reserve then release restores initial money distribution | Not yet settled, no reservation fee or cancellation fee |
| Retrying the same operation does not alter monetary outcome | Same business identity and valid retry permissions |
| Transferring `x + y` yields the same distribution as transferring `x` then `y` | No fixed fees, no rounding differences, no count-based limits or tier changes |
| Swapping the order of two operations produces the same result | Truly independent, no contention over shared balances or limits |

Do not apply payment-splitting equivalence unconditionally. Fixed fees, tiered fee rates, or per-transaction rounding can make two transfers differ from one combined transfer.

Even with purely proportional fees, rounding can cause:

```text
fee(x) + fee(y) != fee(x + y)
```

This may be contracted behavior, or an abuse vector if policy needs to prevent splitting to evade fees. Properties must derive from business requirements, not merely from an equation that looks plausible.

## 15. Shrinking and reproducing counterexamples

When a property fails, initial data may be very large or span many steps. Shrinking aims to find a simpler case that still violates the property.

For instance, a long sequence might reduce to:

```text
Alice = 1 unit
Bob = 0
fee = 0

reserve(transferA, 1)
settle(transferA)
release(transferA)

Expected: release is rejected
Actual bug: Alice is credited 1 back, Bob still keeps 1
Final total: 2 instead of 1
```

This counterexample pinpoints that the same reservation was both consumed and released.

Design data so shrinking does not break the relationship under test:

- Generate `gross` and `extra` to derive source balance, rather than holding unrelated numbers.
- Use symbolic transfer or wallet labels in sequences; map to real IDs only at execution time.
- When dropping a command from a sequence, recompute expected outcomes from the model rather than reusing expected state from the old sequence.
- If a remaining command becomes invalid in state, verify it is rejected per contract rather than silently skipping it without checks.
- Preserve the ability to shrink both data values and command sequences.

Save the seed, shrunk sample, fee policy, currency unit, code version, and relevant environment configuration. For concurrency or asynchronous bugs, data seeds are not enough: you also need the coordination schedule, fault-injection points, and delivered messages.

After fixing the bug, retain the minimal case as an understandable regression test. Continue running properties over an appropriate generation domain to uncover other variants.

## 16. Avoiding false-green properties

| Misleading design | Why it is insufficient | Necessary addition |
| --- | --- | --- |
| Comparing only before and after totals | Wrong recipient or duplicate processing can still balance | Compare per-account deltas, permissions, and operation identities |
| Using production functions to compute answers | The same bug can exist in both SUT and oracle | Small, independent model with sufficiently wide arithmetic |
| Always filtering out invalid inputs | Fails to test anti-abuse defenses | Generate forbidden groups and verify money is unchanged |
| Checking postconditions only on success | A system rejecting everything stays green | On valid data, require operations to actually succeed |
| Reading only the response | Responses do not reflect all committed effects | Read ledger, balances, and external effects |
| Summing snapshots from different times | Can produce false discrepancies | Use consistent reads or isolated scopes |
| Checking only at sequence end | Two bugs can cancel out in the total | Check after each commit point or convergence |
| Accepting arbitrary small tolerances | Repeated small leaks accumulate | Check exact minor-unit equality and remainder policies |
| Taking platform-wide totals | Can hide unauthorized cross-tenant transfers | Verify scope, owners, and permitted paths |
| Using only an in-memory model | Does not prove database transactions or constraints | Run critical properties through real integration layers |

The test suite can be organized into two layers. The arithmetic and pure domain model layer runs across many samples at low cost. The integration layer uses a moderate sample budget to verify transactions, databases, authorization, workers, and simulated services. There is no need to spin up expensive infrastructure for every pure calculation.

A finite sample count does not prove a property holds for all inputs. The value of property testing lies in purposeful generation domains, accurate oracles, shrinking capability, and testing real system boundaries.

## 17. Checklist for amount conservation properties

Before considering a property design to cover requirements, ensure you can answer:

- Which accounts or money buckets are in scope, and is double counting prevented?
- Does the formula apply to a closed scope or include external flows?
- How are each currency and each tenant boundary handled?
- Where do fees, taxes if any, reserved funds, and rounding remainders go?
- Which independent oracle computes expected per-account deltas?
- Do generators produce boundary values, insufficient funds, overflows, and unauthorized inputs?
- Is a request retry distinguished from a new transfer intent?
- Are concurrent settle and release, double-spend from one balance, and concurrent refunds tested?
- Is committed state read, ledger reconciled with projections, and related async work awaited to convergence?
- Can counterexamples be replayed using the shrunk sample and saved execution schedule?

A design meets its goal when it both explains where every unit of money went and proves that the movement was authorized, recorded once per operation, and upheld across all workflow constraints.
