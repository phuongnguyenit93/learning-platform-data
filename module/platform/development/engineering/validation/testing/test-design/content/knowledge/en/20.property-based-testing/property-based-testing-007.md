# Testing operation sequences on stateful objects

Many software objects do not handle each request as an independent calculation. The outcome of the current operation depends on what happened previously. A shopping cart can have items added, quantities changed, promotions applied, items removed, and then checkout executed. A session can be initialized, authenticated, renewed, and terminated. An approval workflow can move through multiple states and allow only certain actions at each point.

Testing a single operation in isolation is not enough to prove an object works properly across multiple steps. Defects may appear only after long operation sequences: stale data left behind after a reset, a rejected operation still mutating state, a repeated command creating duplicate records, or a faulty transition causing subsequent operations to misbehave.

**Stateful property-based testing** generates and executes command sequences on an object while comparing actual behavior against properties or a reference model. Instead of writing only fixed examples, the team defines rules that must always hold, available commands, and applicability preconditions for each command. The tool then generates diverse operation sequences and inputs to find violations.

After this lesson, learners can:

- Distinguish pure-function property testing from stateful operation-sequence testing.
- Build a simple reference model for an object and its lifecycle.
- Define commands, preconditions, postconditions, and invariants.
- Generate valid command sequences based on current state and test invalid commands separately.
- Compare actual state against the model after each operation.
- Use shrinking to shorten failing sequences and reproduce failures via seeds and deterministic data.
- Design coverage for states, transitions, transition sequences, and risks.
- Recognize model limitations, non-determinism, shared data, and concurrency testing needs.

## 1. Why test operation sequences?

A stateful object retains data or context across calls. Therefore, behavior depends not only on current arguments but also on the state built up by prior operations.

Shopping cart example:

1. Create a new cart.
2. Add product A with quantity 2.
3. Change A's quantity to 4.
4. Remove product A.
5. Add product B.
6. Checkout.

The checkout outcome depends on the entire sequence, not just the `checkout` command. If removal fails to purge line-item data or the total is not recalculated, the defect surfaces only after a particular sequence of steps.

### 1.1. Single-operation testing vs. sequence testing

| Testing Approach | Scope | Example | Risks Easily Missed |
|---|---|---|---|
| Single isolated operation | One call from a fixed setup state | Add A to empty cart | Bugs appearing only after consecutive adds, edits, and deletes |
| Fixed operation sequence | One predetermined sequence | Add A → change quantity → remove A | Other sequences or orderings |
| Stateful property-based | Many automatically generated sequences and parameters | Generate add/remove/change/clear/checkout by state | Depends on model, generator, and property quality |

Fixed sequence testing remains necessary for known critical scenarios. Stateful property-based testing adds exploration across many sequence and data combinations that test authors cannot easily enumerate.

### 1.2. Common history-dependent bugs

- An update operation fails to refresh totals or derived state.
- A rejected command still partially mutates data.
- A repeated command creates duplicate records or transactions.
- Reset fails to clear data from the previous cycle.
- A finalized object still accepts new commands.
- A failed attempt leaves locks or status flags stuck.
- An out-of-date callback overwrites newer data.
- A combination of individually valid commands creates an unrecoverable state.

## 2. Distinguishing stateless and stateful property testing

Property-based testing (PBT) generates many inputs and verifies a general property. For pure functions, each call is usually independent:

```text
input -> function -> output -> check property
```

For instance, for a sort function, properties might require the output to be sorted ascending and contain the exact input elements.

For stateful objects, the input is not a single value but **a sequence of commands**. Each command mutates state, and the next command is chosen based on current state:

```text
initial state
  -> command 1 -> state 1
  -> command 2 -> state 2
  -> command 3 -> state 3
  -> ...
  -> check invariants and properties
```

### 2.1. Required components

| Component | Meaning | Shopping Cart Example |
|---|---|---|
| System Under Test (SUT) | Actual object or service under test | `ShoppingCart` |
| Model (reference model) | Simple representation predicting state/outcomes | Map of product → quantity and price |
| Command | An operation executable on the SUT | `AddItem`, `RemoveItem`, `Checkout` |
| Precondition | Condition under which a command may be generated or executed | Cart not checked out and product active |
| Postcondition | Condition that must hold after a command | Item quantity increases accurately |
| Invariant | Rule always holding in every valid state | Quantities in cart are always positive |
| Generator | Strategy producing commands and arguments | Generate product codes, quantities, prices |
| Shrinking | Simplifying failing data/sequences | Drop unneeded commands |

The model should not copy the implementation code verbatim. It needs to be simple and independent enough to serve as an oracle; if the model shares the same buggy algorithm as the SUT, both can produce the same wrong result.

## 3. Building a state model for an object

Before generating commands, determine which states the object has and what data is held in each state.

### 3.1. Shopping cart example

Suppose a shopping cart has two states:

- `OPEN`: items can be added, edited, removed, or checked out.
- `CHECKED_OUT`: already paid; no cart modifications allowed.

Model state includes:

```text
CartModel = {
  status: OPEN | CHECKED_OUT,
  items: Map<productId, { quantity, unitPrice }>,
  orderId: optional identifier,
  finalTotal: optional amount
}
```

Example business assumptions:

1. A new cart starts in `OPEN` with no items.
2. Each product has an ID, price, and stock level defined by fixtures.
3. Quantity in the cart must be an integer from 1 to available stock.
4. Adding an existing product increases quantity if the new total does not exceed stock.
5. Removing a product is valid only when the product is in the cart.
6. An empty cart cannot check out.
7. Successful checkout creates exactly one order and transitions the cart to `CHECKED_OUT`.
8. After checkout, all cart modification commands are rejected and leave the order unchanged.

This is an illustrative model. Real products may allow out-of-stock items in carts, snapshot prices at add time, change inventory, apply promotions, or reopen carts. Those rules must be confirmed and modeled before using tests as acceptance criteria.

### 3.2. State diagram

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> OPEN: add / remove / change quantity / clear
    OPEN --> CHECKED_OUT: checkout when cart non-empty
    OPEN --> OPEN: checkout on empty cart rejected
    CHECKED_OUT --> CHECKED_OUT: modification commands rejected
    CHECKED_OUT --> [*]
```

This diagram describes the business states of the cart. Each command also carries data-level conditions; for example, `add` succeeds only if the product exists, is active, and has enough stock.

### 3.3. Defining model data and SUT data

The model may store a simple Map to compute quantities and totals. The SUT may use a database, cache, events, or multiple service layers. The model does not need implementation-level complexity; what matters is that both sides can be compared via observable interfaces.

| Attribute | Model | SUT |
|---|---|---|
| Status | In-memory enum | Object or record status |
| Items | Simple Map | Line-item table or aggregate |
| Total amount | Computed from prices and quantities | Application-computed/stored value |
| Order | Flag and simulated ID | Real order record in test environment |
| Command history | Optional small list | Logs or event history if needed |

## 4. Describing commands with preconditions and postconditions

Each command must clearly specify when it can execute, what effects occur, and how to verify the result.

### 4.1. Sample command table

| Command | Preconditions | Expected Behavior | Key Postconditions |
|---|---|---|---|
| `AddItem(product, qty)` | Cart `OPEN`; product exists; `qty > 0`; total quantity within stock | Add or increase quantity | New quantity equals old plus `qty`; total recalculated |
| `RemoveItem(product)` | Cart `OPEN`; product in cart | Remove line item | Product absent from cart; total recalculated |
| `SetQuantity(product, qty)` | Cart `OPEN`; product in cart; `1 <= qty <= stock` | Set new quantity | Quantity equals `qty`; total recalculated |
| `Clear()` | Cart `OPEN` | Remove all items | Cart empty; total equals 0 |
| `Checkout()` | Cart `OPEN`; at least one item; sufficient stock | Create order | Exactly one order created; cart moves to `CHECKED_OUT`; order total accurate |

### 4.2. Preconditions guide command generation

When testing valid sequences, the generator selects a command only when its preconditions hold in the model. Examples:

- `RemoveItem` is generated only if the model contains at least one product.
- `SetQuantity` is generated only for products already in the model.
- `Checkout` is generated only when the cart is `OPEN` and non-empty.
- After `CHECKED_OUT`, the generator stops producing valid cart-modification commands.

Preconditions yield meaningful sequences and prevent most runs from halting immediately on inapplicable commands. However, they do not replace testing invalid commands. Actions like removing a non-existent product or adding quantity beyond stock must be tested separately to verify safe rejection.

### 4.3. Postconditions must be checked on the SUT

After executing a command, do not merely update the model. Read the SUT's state and compare:

- Cart status.
- Product list and quantities.
- Prices or price snapshots per contract.
- Total amount.
- Order and transaction IDs if checked out.
- Side effects such as records, events, or inventory changes.

Comparing only at the end of the sequence lets a later command mask an earlier bug. Check invariants and key properties after every command.

## 5. Defining invariants and properties

An invariant is a rule that must hold in every valid state. Command properties describe what must hold after a specific operation. Both act as oracles for sequence verification.

### 5.1. Shopping cart invariants

For the illustrative model:

1. All item quantities in the cart are positive integers.
2. Quantity per product does not exceed fixture-permitted stock.
3. Total amount equals the sum of `quantity × unitPrice` across lines.
4. An `OPEN` cart has no paid order.
5. A `CHECKED_OUT` cart has exactly one linked order.
6. A `CHECKED_OUT` cart never changes its items or total afterward.
7. No duplicate product line rows if the model specifies one line per product.
8. Rejected operations do not alter business state or data.

### 5.2. Command properties

| Command | Properties to Verify |
|---|---|
| `AddItem` | Total quantity increases properly; stock not exceeded; total updates accurately |
| `RemoveItem` | Line item removed; remaining lines unchanged; total decreases accurately |
| `SetQuantity` | Only target product quantity changes; total recalculated |
| `Clear` | No line items remain; total is 0; status stays `OPEN` |
| `Checkout` | Order contains exact line snapshot; total accurate; only one order created |

### 5.3. Immutability property on rejection

For invalid commands, an important property is **rejection without mutation**:

```text
state_before = observe(SUT)
result = execute(invalid_command)
state_after = observe(SUT)

assert result is rejected
assert state_after == state_before
```

In systems with audit logs or security counters, certain audit data may be permitted to change. Explicitly specify which business state must remain intact and which observability records are allowed to update.

## 6. Generating stateful command sequences

A stateful PBT generator does not just generate standalone parameters. It coordinates model state, preconditions, and available commands to produce executable sequences.

### 6.1. Generation and execution flow

```mermaid
flowchart TD
    A[Initialize SUT and model] --> B[Generate a command with arguments]
    B --> C{Preconditions met?}
    C -->|No| B
    C -->|Yes| D[Execute command on SUT]
    D --> E[Update model via independent rules]
    E --> F[Compare postconditions and invariants]
    F --> G{More steps in sequence?}
    G -->|Yes| B
    G -->|No| H[Finish run]
```

Some frameworks generate directly from preconditioned commands; others generate a command list and filter or execute against the model. Regardless of tooling, ensure commands are evaluated against current state and the model updates in the right order.

### 6.2. Sequence length

Overly short sequences test only basic operations; overly long sequences increase runtime and obscure bugs. Multiple levels can be used:

- Short sequences: 1–5 commands to catch basic transition defects.
- Medium sequences: 6–20 commands to explore updates, removals, re-additions, and checkout.
- Long sequences: many commands to catch cumulative bugs, state leaks, or drift after repetition.

These are starting suggestions, not mandatory thresholds. Pick lengths based on state count, complexity, reset cost, and risk.

### 6.3. Command distribution

If the generator picks commands uniformly, rare states or commands may seldom appear. Consider:

- Increasing weights for `Clear`, `Checkout`, or terminal actions to test state transitions.
- Generating repeated adds/removes of the same product.
- Prioritizing quantities near stock limits or maximum bounds.
- Generating sequences with repeated edits to the same field.
- Ensuring some sequences reach terminal states and some do not.

Do not rely purely on uniform randomness; measure which states and transitions the generator actually hits.

## 7. Example operation sequence and expected states

Suppose the test catalog contains:

| Product | Unit Price | Stock |
|---|---:|---:|
| A | 100,000 | 5 |
| B | 50,000 | 3 |

An illustrative generated or scripted sequence:

| Step | Command | Model State After Command | Total |
|---:|---|---|---:|
| 0 | Initialize | `OPEN`, empty | 0 |
| 1 | `AddItem(A, 2)` | A: 2 | 200,000 |
| 2 | `AddItem(B, 1)` | A: 2, B: 1 | 250,000 |
| 3 | `SetQuantity(A, 3)` | A: 3, B: 1 | 350,000 |
| 4 | `RemoveItem(B)` | A: 3 | 300,000 |
| 5 | `Checkout()` | `CHECKED_OUT`, order with A: 3 | 300,000 |

After each step, verify SUT state against the model. After step 5, attempt a modifying command such as `AddItem(B, 1)` in the negative test suite: the system must reject it and leave the created order intact.

### 7.1. Key short sequences

| Sequence | Objective |
|---|---|
| Add A → Remove A | Verify add followed by remove returns cart to empty |
| Add A → Set A quantity → Remove A | Verify quantity definition/use and removal |
| Add A → Clear | Verify clear removes all lines and resets total |
| Clear → Add A | Verify cart remains usable after full clear |
| Add A → Checkout → Add B | Verify post-checkout commands are rejected |
| Add A → Checkout → Checkout | Verify duplicate checkout creates no duplicate order |
| Add A exceeding stock | Verify rejection and preserved state |

These fixed sequences should be kept as regression tests if they ever exposed a bug. Stateful PBT can continue finding longer sequences or varied argument combinations.

## 8. Reference models and avoiding shared bugs

The model is an oracle predicting behavior. If the model resembles the SUT too closely, both can harbor the same defect and tests will miss it.

### 8.1. Keep the model simple and independent

For example, the SUT might persist the cart in a database and update totals across services. The model needs only:

```text
model.items[productId].quantity
model.items[productId].unitPrice
model.status
model.order
```

Total amount is computed directly by summing line items in the model, without calling the SUT's calculation helper to build the expected result.

### 8.2. Base on confirmed contracts

The model must reflect confirmed requirements and rules. Do not treat current SUT behavior as the definition of expected results. If a rule is unclear, record an assumption and request confirmation before using the model as an acceptance oracle.

### 8.3. Compare via observable interfaces

You do not need direct access to every internal variable of the SUT. Verify through APIs, public methods, returned states, readable test data, and published events. If DB inspection is needed, use authorized observability channels in the test environment.

### 8.4. Verify the model with fixed examples

Before running large generators, write a few deterministic tests for the model itself against understood rules. A buggy model produces consistently wrong conclusions.

## 9. Testing invalid commands separately from valid sequences

Valid-sequence generators typically pick commands only when preconditions hold. This probes deep into normal state paths, yet may miss how the system handles bad requests.

Design additional negative tests:

- Removing a product not in the cart.
- Setting quantity to 0 or negative.
- Adding quantity exceeding stock.
- Checking out an empty cart.
- Checking out a second time.
- Modifying the cart after checkout.
- Invoking commands on a closed or invalidated object.

For each invalid command, verify:

1. The outcome is rejected per contract.
2. Business state and data remain unchanged.
3. No side effects occur such as order creation, billing, or stock changes.
4. Rejection reasons are clear and do not leak internal details.

If a command is designed to be idempotent—such as resending the same checkout request with the same idempotency key—the expected result may be returning the prior outcome without creating a new order. Model that rule separately; do not confuse it with allowing a second checkout via a new request.

## 10. Shrinking: minimizing failing sequences

A major advantage of PBT is that tools can shrink failing inputs. In stateful testing, the failing input is a command sequence with parameters, so shrinking tries to find a shorter sequence that still reproduces the bug.

For example, the generator finds a bug after the sequence:

```text
AddItem(A, 1)
SetQuantity(A, 4)
AddItem(B, 2)
RemoveItem(B)
SetQuantity(A, 5)
Clear()
AddItem(A, 3)
Checkout()
Checkout()
```

After shrinking, the failure might reduce to:

```text
AddItem(A, 1)
Checkout()
Checkout()
```

The short sequence indicates the problem likely lies in repeated checkout. This is an illustrative example; tools may not find the absolute minimum sequence, and shrinking must preserve conditions keeping commands valid.

### 10.1. What can shrinking reduce?

- Number of commands in the sequence.
- Argument values such as quantity, price, ID, or string.
- Number of elements in initial data.
- Text string lengths or payload sizes.
- Unnecessary configuration options.

### 10.2. Why shrunk sequences help

- Easier to read and diagnose root cause.
- Easier to reproduce manually.
- Easier to turn into a fixed regression test.
- Clarifies minimal preconditions triggering the defect.
- Strips noise from unrelated commands.

### 10.3. Do not mistake a shrunk sequence for a root-cause explanation

Shrinking only finds a smaller input that still fails the test. It does not prove the final command is the sole cause. Inspect state after each step and try variants to confirm root cause.

## 11. Reproducing defects via seeds, data, and environment

A randomly discovered failure is useful only if the team can rerun it.

When a test fails, save:

- Seed or replay token provided by the framework.
- Framework version and generator settings.
- Shrunk command sequence, including each command's parameters.
- Initial data state and fixtures.
- SUT version, build/commit, and environment.
- Time, timezone, or simulated clock if relevant.
- Required data, request, transaction, or correlation IDs.
- Expected results, actual results, and the first diverging step.

Do not save only the seed if the generator depends on data ordering, library versions, or external random sources. A clear replay package should contain the concrete command sequence so it reproduces even if generation algorithms change.

### 11.1. Distinguishing flaky bugs from non-reproducible bugs

If the same seed produces different outcomes, inspect sources of non-determinism:

- Wall-clock time or timeouts.
- Asynchronous execution ordering.
- Shared data across tests.
- Changing external services.
- IDs or data dependent on environment state.
- Parallel tests contending for resources.

Never conclude a bug disappeared just because one replay did not reproduce it. Document execution conditions and repeatability rates.

## 12. Code example for stateful property-based testing

The example below uses Python and Hypothesis `RuleBasedStateMachine` to illustrate structure. Exact APIs may vary by library version; check your project's library version documentation when applying.

```python
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    rule,
    precondition,
    invariant,
)


class CartMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.sut = ShoppingCart()  # actual object in test environment
        self.model_items = {}      # product_id -> (quantity, unit_price)
        self.status = "OPEN"

    @precondition(lambda self: self.status == "OPEN")
    @rule(product_id=st.sampled_from(["A", "B"]),
          quantity=st.integers(min_value=1, max_value=3))
    def add_item(self, product_id, quantity):
        old_quantity = self.model_items.get(product_id, (0, PRICE[product_id]))[0]
        self.sut.add_item(product_id, quantity)
        self.model_items[product_id] = (
            old_quantity + quantity,
            PRICE[product_id],
        )

    @precondition(lambda self: self.status == "OPEN" and bool(self.model_items))
    @rule()
    def clear(self):
        self.sut.clear()
        self.model_items.clear()

    @precondition(lambda self: self.status == "OPEN" and bool(self.model_items))
    @rule()
    def checkout(self):
        expected_total = sum(
            quantity * unit_price
            for quantity, unit_price in self.model_items.values()
        )
        result = self.sut.checkout()
        assert result.total == expected_total
        self.status = "CHECKED_OUT"

    @invariant()
    def sut_matches_model(self):
        actual = self.sut.snapshot()
        assert actual.status == self.status
        assert actual.items == self.model_items
        assert actual.total == sum(
            quantity * unit_price
            for quantity, unit_price in self.model_items.values()
        )


TestCart = CartMachine.TestCase
```

This structural example must be adapted to your real SUT API and fixtures. `@precondition` sits above `@rule` to enable commands only when current state permits. In a complete implementation, add `remove_item` and `set_quantity`, enforce stock limits in the model, verify the order post-checkout, and verify rejected commands leave state intact. If the model updates only upon SUT success, explicitly handle error outcomes so model and SUT do not drift out of sync. This example assumes `add_item` accepts any positive quantity; if stock limits apply, add corresponding preconditions and negative tests.

### 12.1. Reading the example structure

- `CartMachine` is the state machine driven by the framework.
- `self.sut` is the real object under test.
- `self.model_items` and `self.status` form the independent reference state.
- `@rule` declares an operation and parameter generation strategies.
- `@precondition` restricts the states in which a command may execute.
- `@invariant` checks rules after steps in the sequence.
- The framework creates many sequences, detects failures, and tries shrinking failing sequences.

In real code, `PRICE`, `STOCK`, and `ShoppingCart` are project-supplied fixtures/objects. Ensure SUT and model fixtures use the same input data while computing expected results via independent logic.

## 13. Controlling initial state and cleanup

Stateful tests are prone to state contamination from earlier runs. Unless each sequence starts from a deterministic state, failures become order-dependent and hard to reproduce.

### 13.1. Independent initialization per sequence

Typically, each sequence run should:

1. Create a fresh object or session.
2. Prepare fixtures and reference data.
3. Reset the model to the matching initial state.
4. Execute the command sequence.
5. Collect evidence and clean up data.

If the goal is testing reset behavior or object reuse, do not create a new object across cycles within a sequence. Model reset itself as a state machine command.

### 13.2. Cleanup after a failing sequence

A test may abort mid-sequence from an assertion or exception. Teardown should:

- Close open connections and resources.
- Delete fixtures or mark test data for later cleanup.
- Cancel running tasks if contract permits.
- Preserve required evidence before deleting data.
- Avoid affecting accounts or data of other tests.

Do not delete evidence immediately upon failure; save replay details and relevant state prior to cleanup.

### 13.3. Avoiding shared state across workers/tests

Never share the same cart, account, or fixed ID across parallel sequence runs where they might overwrite one another. Use unique IDs per run or serialize suites touching global resources.

## 14. Testing asynchrony and concurrency

Sequential command strings test operation history, yet do not automatically cover all ways concurrent tasks can interleave.

For example, two commands updating the same cart or two simultaneous checkout requests can create a race condition. A sequential generator running A then B will not necessarily detect a bug when A and B execute concurrently.

For asynchronous systems:

- Use simulated clocks or control schedulers where possible.
- Wait on observable completion conditions, avoiding arbitrary fixed delays.
- Log send, receive, commit, and callback ordering.
- Verify idempotency and retry handling.
- Ensure a resource cannot be overwritten by a stale callback.

For concurrency, add dedicated interleaving or concurrency tests. Generate interleaved operation schedules and assert invariants such as "never create two successful orders for the same payment request". Explicitly identify the consistency model promised by the system.

## 15. Coverage for operation sequences

Coverage is not merely the number of executed sequences. Inspect which states, commands, and interactions the generator traversed.

| Criterion | Question | Example |
|---|---|---|
| State coverage | Were all important states reached? | `OPEN`, `CHECKED_OUT` |
| Command coverage | Were all applicable commands executed? | Add, remove, set quantity, clear, checkout |
| Transition coverage | Were all important transitions tried? | `OPEN → CHECKED_OUT` |
| Transition-pair coverage | Were consecutive transition pairs tried? | Add → Remove; Clear → Add |
| Risk-based sequence coverage | Were critical sequences retained? | Add → Checkout → Checkout |
| Data coverage | Did boundary values and data classes appear? | Quantity 1, max stock, empty cart |
| Invalid-command coverage | Were wrong-state or invalid-arg commands properly rejected? | Checkout empty cart; Add after checkout |

Exhaustively enumerating sequences of unbounded length is impossible. Choose lengths, command distributions, and coverage criteria by risk, while keeping fixed regression sequences for known bugs.

### 15.1. Measuring generator quality

Track:

- Percentage of sequences reaching each state.
- Execution count per command.
- True/false counts for each precondition.
- Trial counts for data boundaries.
- Average and maximum sequence lengths.
- Rate of sequences discarded due to unmet preconditions.
- Unreached states or transitions.

If a command almost never executes, adjust generation weights or preconditions. Do not assume a generator covers a command merely because that command is declared.

## 16. Combining sequence testing with other techniques

Stateful PBT focuses on sequencing and state. Other techniques help verify data, conditions, and per-step behavior.

| Technique | How to Combine |
|---|---|
| Equivalence partitioning | Generate products, roles, or states representing each class |
| Boundary value analysis | Generate quantity 1, max stock, and out-of-bounds values |
| Decision tables | Select commands across multi-condition combinations like role, state, and permissions |
| State transition testing | Define valid/invalid transitions for command preconditions |
| Data-flow testing | Track values created, updated, and consumed across a sequence |
| Pairwise/t-wise | Combine configurations or parameters influencing commands |
| Risk-based testing | Prioritize sequences capable of data loss, duplicate transactions, or privilege errors |

For instance, `SetQuantity` can be generated around stock boundaries; `Checkout` checked via decision tables for empty/non-empty cart and OPEN/CHECKED_OUT state; post-reset sequences checked to confirm stale data has no residual effect.

## 17. Project implementation workflow

1. **Choose the stateful object:** identify the aggregate, session, or workflow to test.
2. **Read rules and states:** list states, transitions, actions, conditions, and invariants.
3. **Build the reference model:** use simple structures independent of SUT algorithms.
4. **Define commands:** parameters, preconditions, postconditions, and observation methods.
5. **Create generators:** produce sequences and arguments with suitable distributions; cap sequence lengths.
6. **Execute and compare after every step:** verify command outcomes, state, and invariants.
7. **Add negative tests:** invalid commands, wrong states, and out-of-domain arguments.
8. **Measure coverage:** states, commands, transitions, data, and risks.
9. **Triage failures:** replay seeds, inspect shrunk sequences, locate the first failing step, and write regression tests.
10. **Maintain:** update models and generators whenever product rules or states change.

## 18. Common mistakes

**Model copies SUT logic verbatim.** If both use the same calculation or bug, comparisons fail to catch issues. Keep models simple and independent.

**Generating only valid sequences.** Preconditions help probe normal flows deeply but miss handling of invalid commands. Add dedicated negative tests.

**Checking only final state.** An intermediate faulty command can be masked by a later operation. Verify postconditions and invariants after every step.

**Generator never reaches rare states.** Command distributions or overly tight preconditions can miss checkout, reset, or cancellation. Track command and transition coverage.

**Not recording seeds or command sequences.** Random bugs become hard to reproduce. Save seeds, data, framework versions, and shrunk sequences.

**Shrinking alters failure conditions.** Shrunk sequences must be replayed and analyzed; never assume they reveal the sole cause by default.

**Sharing data across tests.** Leftover state causes order-dependent or parallel-run failures. Isolate fixtures and IDs.

**Ignoring asynchrony and concurrency.** Sequential runs do not prove safety against race conditions. Add interleaving and idempotency tests.

**Overly generic properties.** "Does not crash" is insufficient when rules require exact totals, no duplicate orders, and unchanged data upon rejection.

## 19. Stateful test design checklist

Before running stateful PBT, verify:

- Are the object and lifecycle scope defined?
- Do states and transitions originate from confirmed rules?
- Is the model independent and simple enough to serve as an oracle?
- Does each command have clear parameters, preconditions, and postconditions?
- Are invariants checked after every command?
- Can the generator reach every critical state and command?
- Are sequence lengths and command distributions aligned with risk?
- Are invalid commands tested separately?
- Is data verified after each step rather than only at sequence end?
- Are seeds, fixtures, versions, and shrunk sequences saved?
- Do tests isolate data and clean up resources on failure?
- Are stale callbacks, retries, idempotency, and concurrency tested where applicable?
- Are discovered defects converted into stable regression tests?

## 20. Self-check questions

1. Why is testing individual commands separately insufficient for a stateful object?
2. How do the roles of the model and the SUT differ?
3. What are command preconditions used for? Why are separate invalid-command tests still required?
4. Name two invariants applicable to the shopping cart example.
5. Why should postconditions be verified after each command rather than comparing only the final state?
6. How does shrinking help when a long sequence triggers a defect?
7. When a test fails randomly, what information should be saved for replay?
8. Does sequential stateful PBT prove the system is safe when two requests run concurrently?

**Suggested answers:**

1. Because behavior depends on history; defects may emerge only after a sequence of adds, edits, deletes, resets, or completions.
2. The SUT is the actual implementation; the model is an independent reference model used to predict outcomes and verify state.
3. Preconditions determine when a command applies in the current state and guide the generator toward meaningful sequences. Negative tests are still needed to ensure the system rejects bad commands safely.
4. Every quantity in the cart is a positive integer; total amount equals the sum of quantities times unit prices; or a `CHECKED_OUT` cart links to exactly one order.
5. Because intermediate bugs can be masked by later commands; checking after every command pinpoints the exact first step where the model and SUT diverge.
6. Shrinking drops commands or simplifies parameters to produce a shorter sequence that still triggers the bug, aiding investigation and regression test creation.
7. Seed/replay data, shrunk command sequence, fixtures, framework and SUT versions, environment, clock/time settings, and related evidence.
8. No. Separate concurrency or interleaving tests are needed to explore race conditions and verify invariants across execution orders.

## 21. Key takeaways for testing operation sequences

- Stateful objects respond according to command history, not just current arguments.
- Stateful PBT generates command sequences and data, then checks behavior against a model and properties.
- Each command requires preconditions, postconditions, and a way to observe outcomes.
- Invariants must be checked after every critical step.
- Models must be simple and independent; never use SUT logic itself to compute expected results.
- Generating valid sequences enables deep exploration; negative tests verify invalid commands and safe rejection.
- Shrinking shortens failing sequences; seeds, fixtures, and environments enable replay.
- Measure state, command, transition, data, and risk coverage to know what the generator truly explores.
- Sequential runs do not replace concurrency, asynchronous, or integration testing.
- Turn discovered bugs into regression tests with clear data, expected results, and traceability.
