# Defining, Using, and Updating Values in Data Flows

In a program, a value is often created in one step, checked or computed in another step, and then updated and reused in subsequent steps. Defects can appear when an uninitialized value is read, overwritten before being used, updated on the wrong branch, or when a stale value continues to be used after the underlying data has changed.

Data-flow testing examines the relationship between where a variable or data item is **defined** (definition), where it is **used** (use), and the points that invalidate or replace that value. Rather than asking only which lines of code executed, this technique asks: which value was created, which uses did that value reach, and was it altered along the way?

This approach is helpful when testing calculations, state updates, transaction data, multi-step processing flows, caches, APIs, and multi-branch features. It complements path testing and structural coverage by focusing on the lifecycle of individual values.

After this lesson, learners can:

- Identify where a value is defined, used, and invalidated.
- Distinguish computation uses from branch-decision predicate uses.
- Identify definition-use (DU) pairs and definition-clear DU paths.
- Distinguish all-definitions, all-uses, and all-DU-paths coverage criteria.
- Design tests to detect uninitialized values, stale values, unnecessary overwrites, and wrong updates.
- Track data across functions, branches, loops, databases, and integrated components.
- Combine data-flow evidence with expected results, assertions, and requirement traceability.

## 1. Data definition, use, and invalidation

### 1.1. Definition

A **definition** is an operation that creates or assigns a new value to a variable or data element. A defined value can come from:

- Declaring and initializing a variable.
- Assigning a value via an expression.
- Receiving user input or function parameters.
- Reading data from an API, file, or database.
- Receiving a return value from a function.
- Incrementing/decrementing or updating a variable.
- Assigning an object field or array element.

Example:

```javascript
let balance = 1000000;          // definition: balance = 1,000,000
balance = balance - 200000;     // new definition: balance = 800,000
```

The second statement both uses the old value of `balance` for calculation and defines a new value for the same variable. When analyzing data flows, recognize both roles.

### 1.2. Use

A **use** is where the program reads or depends on the current value of a variable. There are two common groups of uses:

- **Computational use (c-use):** the value is used in a calculation, expression, or passed as an argument to an operation.
- **Predicate use (p-use):** the value is used in a condition deciding control flow, such as `if`, `while`, `for`, or conditional expressions.

Example:

```javascript
const remaining = balance - amount; // c-use: balance and amount

if (remaining >= 0) {               // p-use: remaining
  save(remaining);                  // c-use: remaining
}
```

Here `balance` and `amount` are used to compute `remaining`; then `remaining` is used in the condition and the `save` call.

### 1.3. Invalidation or overwrite (kill/redefinition)

A prior definition ceases to supply the current value once the variable is redefined. In data-flow analysis, a new assignment is commonly treated as **killing** the old definition for that variable.

Example:

```javascript
let status = "PENDING"; // D1
status = "APPROVED";    // D2 replaces D1
sendNotification(status); // use receives value from D2
```

The `sendNotification` call uses `APPROVED`, not `PENDING`. If a test checks only that the function was called without checking its argument, passing a stale value can slip through.

In some contexts, a kill can also happen when a variable goes out of scope, an object is freed, data is deleted, or state becomes invalid. Modeling details depend on the language and analysis goal. For business-data testing, also check whether an old value is still used after a record or state has changed.

### 1.4. Example table

| Operation | Type | Meaning |
|---|---|---|
| `let total = 0` | Definition | Creates initial value for `total` |
| `total = subtotal - discount` | Definition + c-use | Reads `subtotal`, `discount`; creates new value for `total` |
| `if (total > limit)` | p-use | Uses `total` to pick a branch |
| `save(total)` | c-use | Uses `total` as data to persist |
| `total = 0` | Definition/kill | Overwrites previous value |
| `delete order` | Data deletion effect | May make subsequent uses of the object invalid per contract |

## 2. Why data-flow testing matters

Many defects occur not because a statement never executed, but because a value passed through the wrong sequence of definitions and uses.

Examples:

- A variable is read before initialization.
- A valid value is overwritten by a default on an inappropriate branch.
- A calculation uses stale data instead of newly updated data.
- An accumulator variable is not reset between runs.
- One branch updates a value while another branch forgets to update it.
- The wrong parameter is passed onward to the next function.
- An old callback overwrites data from a newer operation.
- A result is computed accurately but saved into the wrong field or wrong record.

Statement coverage tells whether statements executed; branch coverage tells whether branches were traversed. Data-flow testing adds the question of **which definition reached which use**. Thus, it is especially valuable when bugs involve data persisting across multiple steps.

## 3. Definition-use pairs and DU paths

### 3.1. What is a DU pair?

A **definition-use pair (DU pair)** is a link between a variable definition and a use that can receive the value from that definition without another definition of the same variable intervening along the path.

Example:

```javascript
let fee = 30000;              // D1
if (eligibleTotal >= 500000) {
  fee = 0;                    // D2
}
return fee;                   // U1
```

There are two DU pairs reaching `U1`:

- `D1 -> U1` on the path where the condition is false.
- `D2 -> U1` on the path where the condition is true.

Each test follows a specific path and makes one definition reach the corresponding use. Testing only values above the threshold verifies `D2 -> U1` while leaving `D1 -> U1` untested.

### 3.2. Definition-clear DU paths

A DU path starts at a definition and ends at a use of the same variable without any other definition of that variable along the path. This condition is commonly called a **definition-clear path**.

Example:

```javascript
let discount = 0;                // D1
if (couponValid) {
  discount = couponAmount;        // D2
}
const payable = subtotal - discount; // U1 of discount
```

If `couponValid` is false, the value from D1 reaches U1. If `couponValid` is true, D2 replaces D1 and the value from D2 reaches U1. The path from D1 through the true branch is not a DU path to U1 because D2 redefined `discount`.

### 3.3. Control-flow model

To analyze DU pairs, first understand the control-flow graph (CFG):

- **Node:** statement block or processing point.
- **Edge:** possible transfer from one node to another.
- **Path:** sequence of nodes/edges that can execute.
- **Definition/use:** value-creation or value-reading events at nodes or on edges.

A p-use is typically associated with outgoing edges from a decision because the condition's value decides which edge is taken. A c-use is typically associated with the node performing the calculation or operation.

### 3.4. Simple CFG example

```mermaid
flowchart TD
    A[Entry: balance, amount received] --> B[D1: currentBalance = balance]
    B --> C{P-use: amount <= currentBalance?}
    C -->|True| D[D2: currentBalance = currentBalance - amount]
    D --> E[U: save currentBalance]
    E --> F[Return success result]
    C -->|False| G[U: return current balance and insufficient-funds error]
```

Definition D1 can reach the p-use at C and the use at G on the false branch. On the true branch, D1 is used on the right-hand side of the subtraction at D, after which D2 defines the new balance and reaches `save` and the success result.

## 4. End-to-end example: updating balance on withdrawal

Suppose a withdrawal feature has rules:

1. Read the current balance from the account.
2. If requested amount is less than or equal to balance, subtract amount from balance.
3. Save the new balance and return success.
4. If requested amount exceeds balance, reject and keep balance unchanged.

Illustrative code:

```javascript
function withdraw(balance, amount) {
  let currentBalance = balance;            // D1

  if (amount <= currentBalance) {          // P-use: amount, currentBalance
    currentBalance = currentBalance - amount; // D2; c-use D1 value and amount
    save(currentBalance);                  // c-use D2 value
    return { ok: true, balance: currentBalance }; // c-use D2
  }

  return { ok: false, balance: currentBalance };  // c-use D1
}
```

### 4.1. Definitions and uses

| ID | Variable | Location | Type | Role |
|---|---|---|---|---|
| D1 | `currentBalance` | Assigned from `balance` | Definition | Initializes balance inside the function |
| U1 | `currentBalance` | Condition `amount <= currentBalance` | p-use | Selects sufficient or insufficient branch |
| U2 | `currentBalance` | Right side of subtraction | c-use | Reads old balance to calculate new balance |
| D2 | `currentBalance` | Assigned subtraction result | Definition | Updates balance |
| U3 | `currentBalance` | `save(currentBalance)` | c-use | Persists new balance |
| U4 | `currentBalance` | Success result | c-use | Returns post-withdrawal balance |
| U5 | `currentBalance` | Rejection result | c-use | Returns unchanged balance |

Parameters `balance` and `amount` are also defined upon function entry. `amount` is used in the condition and subtraction; `balance` is used in assignment D1.

### 4.2. Paths and DU pairs

| Path | Condition | Definition to use | Outcome |
|---|---|---|---|
| P1 | `amount <= balance` | D1 → U1 → U2; D2 → U3, U4 | New balance saved and returned |
| P2 | `amount > balance` | D1 → U1 → U5 | Rejected; balance unchanged |

Both paths are needed to verify updating and preserving data. Running only P1 does not prove the rejection branch leaves the balance untouched. Running only P2 does not prove the new balance is computed and saved accurately.

### 4.3. Sample test cases

| ID | Initial balance | Withdrawal amount | Path | Expected result |
|---|---:|---:|---|---|
| DF-ATM-01 | 1,000,000 | 200,000 | P1 | Success; new balance 800,000; saved once |
| DF-ATM-02 | 1,000,000 | 1,000,000 | P1 | Success; new balance 0 if full withdrawal is allowed |
| DF-ATM-03 | 1,000,000 | 1,000,001 | P2 | Rejected; balance stays 1,000,000; save not called |
| DF-ATM-04 | 0 | 1 | P2 | Rejected; balance stays 0; save not called |

Test DF-ATM-02 verifies the balance-equality boundary; DF-ATM-03 verifies one unit above balance. Adjust values if the product imposes fees, minimum balances, or disallows zeroing out.

### 4.4. A bug statement coverage might miss

Suppose the success branch is miscoded:

```javascript
currentBalance = currentBalance - amount;
save(balance); // bug: saves initial balance instead of new balance
```

All statements still run; statement coverage can hit 100%. If tests assert only `ok: true`, saving the old balance slips through. Data-flow testing points out that the use inside `save` must receive definition D2, and assertions must verify the persisted value equals the new balance.

## 5. Types of data-flow defects

### 5.1. Use before definition

A variable is read before receiving a valid value on the current path.

```javascript
function calculateTotal(subtotal, couponValid, couponAmount) {
  let discount;

  if (couponValid) {
    discount = couponAmount;
  }

  return subtotal - discount;
}
```

When `couponValid` is false, `discount` is unassigned yet still used. In JavaScript, its value is `undefined`, causing the result to not be the expected number. In other languages, behavior may be a compile error, indeterminate value, or runtime error.

The fix is defining a clear default value if required by rules:

```javascript
let discount = 0;
if (couponValid) {
  discount = couponAmount;
}
```

Tests must run both valid and invalid coupon branches and verify `payable`.

### 5.2. Definition without use (dead store)

A value is assigned and overwritten before any use:

```javascript
let status = "PENDING";
status = "APPROVED";
status = "ARCHIVED";
save(status);
```

Definitions `PENDING` and `APPROVED` never reach the `save` use. This may be redundant code, or it may be a bug if the system was supposed to emit events or persist intermediate states. Tests must rely on requirements to judge whether this is a defect.

### 5.3. Using stale values after updates

A value is updated yet a subsequent operation still uses the old copy:

```javascript
const originalTotal = order.total;
const discountedTotal = originalTotal - discount;
saveInvoice(originalTotal); // likely wrong if invoice must use discounted price
```

If the contract requires saving the post-discount amount, the use must receive `discountedTotal`. Tests must check both returned and persisted data.

### 5.4. Branch-specific update omissions

A variable may be updated properly in one branch yet omitted or mis-updated in another.

```javascript
let fee = 30000;
if (isPremium) {
  fee = 0;
} else if (hasCoupon) {
  fee = 10000;
}
return fee;
```

Tests need to check Premium, regular customer with coupon, and regular customer without coupon. If conditions can hold simultaneously, identify precedence and test that combination.

### 5.5. Value overwritten by an ill-timed reset

An accumulator variable can be reset inside a loop or at the wrong step:

```javascript
let total = 0;
for (const item of items) {
  total = 0; // bug if intent is summing all items
  total += item.price;
}
```

With more than one element, the result retains only the last item's price. A single-element test still passes; test two or more elements to verify the definition-use chain across the loop.

### 5.6. Stale data from caches or callbacks

In asynchronous systems, a value can be defined from an older data version; afterward the source changes, yet a callback or cache still uses the older copy.

For instance, two requests update the same record. Request A reads version 4; request B updates to version 5; then A writes based on version 4 and accidentally overwrites B's change. Tests need to check versioning, optimistic locking, or synchronization mechanisms per contract.

### 5.7. Using data after deletion or release

For resources like file handles, connections, iterators, or lifecycle-managed objects, closing or freeing can invalidate subsequent uses. Tests must verify usage and cleanup order, especially under exceptions or cancellations.

## 6. Data-flow coverage criteria

Data-flow coverage is built on reachable definitions and uses on the CFG. Common criteria progress in granularity.

### 6.1. All-definitions (All-defs)

For each definition with at least one reachable use, execute at least one path from that definition to a use without another definition of the same variable intervening.

For example, D1 of `currentBalance` must reach at least one use; D2 must also reach at least one use. All-defs does not require testing every use of each definition.

### 6.2. All-uses

For each definition, execute a definition-clear path to every use that can be supplied by that definition. Include both c-uses and p-uses per the model and tooling.

All-uses is stronger than all-defs because it proves not just that each definition reaches *some* use, but covers every feasible use of that definition.

### 6.3. All-DU-paths

Execute every feasible definition-clear path from each definition to every reachable use.

This criterion is finer-grained than all-uses because one definition and use may be connected by multiple distinct paths. With loops, path counts can be infinite unless bounded; in practice, teams define simple-path scope, non-repeating-node paths, or loop bounds per method/tool rules.

### 6.4. Comparison table

| Criterion | Goal | Granularity | Limitation |
|---|---|---|---|
| All-defs | Each definition reaches at least one use | Basic | May miss other uses of the same definition |
| All-uses | Every feasible DU pair is executed | Higher | Does not necessarily cover every path between the same DU pair |
| All-DU-paths | Every feasible DU path in scope | Most detailed in this group | Can grow dramatically, especially with loops |

Under standard definitions, all-DU-paths subsumes all-uses, and all-uses subsumes all-defs within the same model and feasible DU-pair scope. When using specific tools or standards, verify their exact definitions and infeasible-path handling.

### 6.5. C-use and p-use in coverage criteria

Some variants separate c-uses and p-uses:

- **All-c-uses:** covers c-uses of each definition.
- **All-p-uses:** covers p-uses of each definition.
- **All-c-uses/some-p-uses:** covers all c-uses and at least one p-use where applicable.
- **All-p-uses/some-c-uses:** covers all p-uses and at least one c-use where applicable.

These criteria help when teams prioritize calculations or branching conditions. Do not pick criterion names solely from general documentation; verify the exact definitions adopted by the project.

## 7. Step-by-step data-flow test design

### Step 1: Identify data to track

Select variables or fields that affect behavior: balances, totals, statuses, permissions, limits, IDs, validation flags, data versions, or computed results.

Prioritize data that:

- Is created in one step and consumed across multiple steps.
- Is updated across multiple branches.
- Could be overwritten or saved into the wrong location.
- Passes across multiple functions or services.
- Has high financial, security, or critical state impact.

### Step 2: List definitions and uses

For each variable, record where it is assigned, updated, read in expressions, read in conditions, and passed to other components. Look beyond variable names; trace actual data and aliases if present.

### Step 3: Identify kill/redefinition points

Locate where variables are reassigned, objects replaced, data deleted, or values invalidated. These points split DU paths and can prevent earlier definitions from reaching later uses.

### Step 4: Build CFG or data-flow diagrams

Draw relevant branches, loops, returns, exceptions, and call sites. Annotate definitions and uses on appropriate nodes or edges.

### Step 5: Identify DU pairs and feasible paths

List which definitions can reach which uses without being overwritten. Exclude impossible paths per confirmed constraints, recording the rationale clearly.

### Step 6: Select coverage criteria by risk

All-defs can serve for initial review. All-uses fits when verifying every use of critical values. All-DU-paths suits small, sensitive logic with bounded paths. Do not force the strongest criterion system-wide if cost is disproportionate.

### Step 7: Create test data and paths

Select inputs that drive execution along target paths. For p-uses, steer condition outcomes; for c-uses, verify values passed into calculations or operations.

### Step 8: Write expected results and assertions

Verify final values, persisted data, state, dependency calls, and forbidden side effects. Expected results should rely on rules independent of the code under test.

### Step 9: Execute, trace, and document gaps

Record test IDs, DU pairs or paths, data, outcomes, evidence, and linked requirements. Unexecutable DU pairs must be logged as infeasible or out of scope with rationale rather than silently counted as covered.

## 8. Testing data flows across branches and loops

### 8.1. Conditional branches

One definition may reach different uses depending on branches. For instance, `discount` takes a default value or a coupon value. Tests must exercise both coupon and non-coupon branches to verify the proper definition is used.

When multiple conditions govern variable updates, combine decision tables or pairwise testing to pick combinations. Data-flow testing shows which data propagates; decision tables help determine which conditions shift branches.

### 8.2. Zero-iteration loops

When a loop can execute 0 times, verify the output variable retains the proper value when the loop body does not run.

```javascript
function sumPrices(items) {
  let total = 0;
  for (const item of items) {
    total += item.price;
  }
  return total;
}
```

An empty-array test verifies D1 (`total=0`) reaches the `return` use without any inside-loop definition.

### 8.3. Single- and multi-iteration loops

A single-element test verifies definitions inside the loop body can reach uses after the loop. A multi-element test verifies each update uses the accumulated value from the previous iteration without being wrongly reset.

| Test | Data | Expected result |
|---|---|---:|
| DF-SUM-01 | `[]` | 0 |
| DF-SUM-02 | `[100]` | 100 |
| DF-SUM-03 | `[100, 200]` | 300 |
| DF-SUM-04 | `[100, 200, 300]` | 600 |

### 8.4. Loops and DU paths

A loop can generate many DU paths depending on iteration counts. If proving every iteration count is unnecessary, select 0, 1, 2, and a risk-based large value, alongside element-count boundaries. If formal all-DU-paths is needed, specify loop bounds so the path set stays finite.

## 9. Tracking data across functions and components

In layered systems, definitions and uses can live in separate functions or services.

Example order-processing flow:

```text
API receives items
  -> OrderService computes subtotal
  -> PromotionService defines discount
  -> PricingService updates payable
  -> PaymentService uses payable to create transaction
  -> OrderRepository persists status and amounts
```

A value may be renamed, converted across types, or wrapped in objects between steps. Trace by business data meaning, not solely by local variable names.

### 9.1. Parameters and return values

When a function receives parameters, parameters act as definitions at function entry. When a function returns, the returned value becomes data consumed by the caller. Tests must verify:

- Caller passes the right value.
- Callee reads the right parameter.
- Return value is accurate.
- Caller uses the returned result rather than an old variable.

### 9.2. Aliases and object references

Two variables can reference the same object. Updating through one alias alters what the other reads. This causes bugs when teams assume two variables are independent.

Example:

```javascript
const original = { status: "PENDING" };
const alias = original;
alias.status = "APPROVED";
console.log(original.status); // "APPROVED"
```

Tests must determine whether shared reference semantics are intentional. If an independent snapshot is required, verify shallow/deep copying per contract.

### 9.3. Stored data and caches

A definition may occur upon reading the DB; another update may write to the DB while a cache still holds an old value. Subsequent reads from cache return stale results.

Tests should verify:

- After an update, subsequent reads see the new version per consistency policy.
- Caches are invalidated or refreshed accurately.
- Late callbacks do not overwrite newer versions.
- Version conflicts are detected and handled.

### 9.4. Global variables and shared state

Global variables, singletons, or shared caches can carry values across tests. One test can inadvertently rely on a definition left by an earlier test. Initialize deterministic fixtures, verify resets, and run tests independently or in parallel to detect state leakage.

## 10. Analyzing suspicious definition-use sequences

Certain event sequences signal areas to investigate:

| Sequence | Meaning | Potential risk |
|---|---|---|
| Define → Use (D-U) | Value created then used | Normal sequence; still verify correctness |
| Define → Define (D-D) | Reassigned before previous value is used | Dead store or unintended overwrite |
| Define → Kill (D-K) | Value invalidated before use | Wasted resource/data; may be valid cleanup |
| Use → Define (U-D) | Read before assigning new value | Valid if prior definition exists; dangerous if none |
| Use with no reaching definition | No valid value source along path | Uninitialized variable or unexpected state dependency |

These sequences are analytical signals, not automatic defects. Reassigning a variable can be an intended update; killing a file handle after use is proper behavior. Always cross-check against rules and variable scope.

## 11. Defect examples and tests to detect them

### 11.1. Uninitialized value on a branch

**Defect:** `discount` is assigned only when a coupon is valid, yet always used afterward.

**Required tests:**

- Valid coupon: `discount` equals coupon value.
- Invalid coupon: `discount` equals 0 per rule.

**Assertion:** `payable` equals subtotal minus discount; never returns `NaN`, `undefined`, or out-of-contract defaults.

### 11.2. Stale value persisted after update

**Defect:** `newBalance` is computed accurately, yet repository is called with `oldBalance`.

**Required tests:** initial balance differs clearly from new balance, e.g., 1,000,000 withdrawing 200,000.

**Assertion:** repository receives 800,000; persisted data equals 800,000; response also reflects the new balance.

### 11.3. Overwritten before use

**Defect:** `totalAfterDiscount` is calculated then reassigned to `subtotal` before saving.

**Required tests:** input with non-zero discount to distinguish the two values.

**Assertion:** invoice stores the discounted total per rules, not the initial subtotal.

### 11.4. Failing to update a variable on every branch

**Defect:** one branch computes a new fee, while another leaves the previous run's value inside a shared object.

**Required tests:** execute a fee-free case followed by a fee-bearing case on the same object if design permits reuse.

**Assertion:** the second run does not inherit the first run's fee; each order's data is isolated.

### 11.5. Out-of-order updates in async flows

**Defect:** request A starts first yet completes after request B, overwriting newer results.

**Required tests:** control A/B completion order using fake clocks, promises, or test doubles; do not rely on random delays.

**Assertion:** final result obeys confirmed versioning or precedence policy; stale callbacks do not overwrite newer data.

## 12. Combining data-flow testing with other design techniques

Data-flow testing focuses on value lifecycles. Other techniques help select inputs and combinations to traverse meaningful DU paths.

| Technique | How to combine |
|---|---|
| Equivalence partitioning | Pick representative values entering definitions and used across branches |
| Boundary value analysis | Test DU paths at thresholds, e.g., exact balance or one unit over |
| Decision tables | Choose condition combinations altering which definition is used |
| State transition | Track data as an object moves from Pending to Approved/Cancelled |
| Pairwise/t-way | Pick configuration combinations affecting data sources and uses |
| Risk-based testing | Prioritize monetary values, permissions, identifiers, states, and overwritable data |
| Mutation testing | Mutate assignments or used variables to test whether assertions catch deviations |

For example, with `discount`, decision tables identify coupon and membership combinations; data-flow analysis traces which definition reaches `payable`; boundary testing selects coupon values of 0, equal to subtotal, and exceeding subtotal if within test scope.

## 13. Expected results and DU traceability

A strong data-flow test records not only input and output data, but also the targeted DU pair or definition-use sequence.

| Attribute | Example content |
|---|---|
| Test ID | DF-ATM-01 |
| Requirement | When balance suffices, withdrawal updates and persists new balance |
| Tracked variable | `currentBalance` |
| Definitions | D1: receives initial balance; D2: assigns post-withdrawal balance |
| Uses | U1: sufficient-funds check; U2: persist balance; U3: return result |
| DU path | D1 → U1 → U2 (subtraction) → D2 → U3 (save/response) |
| Input | Balance 1,000,000; withdrawal 200,000 |
| Expected result | Transaction succeeds; post-withdrawal balance is 800,000 |
| Assertion | Value passed to repository and persisted record both equal 800,000 |
| Evidence | Request ID, transaction ID, persisted record, and relevant logs |

If one test covers multiple DU pairs, list them in that test. If a DU pair requires distinct setup conditions, separate the tests so results remain clear and traceable.

## 14. Limitations and practical notes

- **Infeasible paths:** a DU path may exist in the CFG while logical constraints prevent it from running. Prove infeasibility instead of fabricating invalid data.
- **Loops:** all-DU-paths can be infinite if arbitrary repetitions are permitted. Define path bounds or select suitable criteria.
- **Aliases and pointers:** multiple names can reference the same memory/data; simple static analysis may miss indirect definitions/uses.
- **Out-of-process data:** DBs, caches, message brokers, or external services have independent lifecycles and update orders; integration tests and version observation are needed.
- **Concurrency:** two threads can interleave definitions/uses; specify ordering or concurrency invariants.
- **Distributed computation:** not all reads immediately observe new writes under eventual consistency. Expected results must match consistency contracts.
- **Generated code or reflection:** coverage tools may not accurately trace dynamic data flows. Combine code inspection, logs, and black-box tests.

Data-flow testing does not replace business or integration testing. It adds a structural perspective to uncover error-prone value paths and deepen test rigor.

## 15. Data-flow test design checklist

Before finalizing the test suite, verify:

- Have critical variables or data fields been identified?
- Have definitions, c-uses, and p-uses been listed?
- Have overwrites, kills, or invalidation points been identified?
- Are there any uses without a valid reaching definition on a path?
- Are there any definitions overwritten before use?
- Does every critical DU pair have a test path?
- Have all-defs, all-uses, or all-DU-paths been selected by risk?
- Have true/false branches and 0, 1, many loop iterations been checked where appropriate?
- Has data been checked across parameters, return values, DBs, caches, and callbacks?
- Do assertions verify actual values used/persisted, not merely status codes?
- Have stale data, concurrent updates, and late events been checked?
- Are infeasible or out-of-scope DU paths documented with reasons?
- Are test IDs, requirements, DU pairs, expected results, and evidence linked?

## 16. Self-check questions

1. How do definition and use differ? Can an assignment like `x = x + 1` be both a use and a definition?
2. How do c-use and p-use differ?
3. Why is a path from definition D1 to use U1 no longer a DU path if definition D2 of the same variable lies in between?
4. How does all-defs differ from all-uses?
5. Why can a single-element test fail to catch an accumulator-reset bug inside a loop?
6. A test achieves 100% statement coverage yet persists the old balance. What evidence must be added to catch the defect?
7. When should stale callbacks or concurrent updates be tested?

**Suggested answers:**

1. Definition creates or updates a value; use reads a value. `x = x + 1` reads the old value of `x` on the right-hand side and defines a new value on the left-hand side.
2. C-use uses the value in calculations/operations; p-use uses the value in conditions deciding execution paths.
3. Because D2 replaces the value created by D1; uses after D2 receive the new value, no longer receiving definition D1 along that path.
4. All-defs requires each definition to reach at least one use; all-uses requires executing every feasible DU pair.
5. With one element, resetting inside each iteration still yields the right total. With two or more elements, each reset wipes out previously accumulated results.
6. Test the DU pair from the new-balance definition to the repository use, assert the passed argument, and verify the actual persisted record after saving.
7. Whenever asynchronous processing, retries, caches, or concurrent requests update the same data; verify stale values do not overwrite newer data.

## 17. Key takeaways on data definitions and uses

- Definitions create or update values; uses read values; redefinitions can prevent earlier definitions from reaching later uses.
- C-uses occur in calculations/operations; p-uses occur in branching conditions.
- A DU pair links a definition to a use along a path with no intervening definition of the same variable.
- All-defs, all-uses, and all-DU-paths offer progressively finer coverage within the same model.
- Testing must catch use-before-definition, stale values, erroneous overwrites, and missing updates on a branch.
- Track values through loops, functions, references, DBs, caches, and callbacks when part of the data flow.
- Coverage is meaningful only when paired with expected results, assertions, risk analysis, and requirement traceability.
