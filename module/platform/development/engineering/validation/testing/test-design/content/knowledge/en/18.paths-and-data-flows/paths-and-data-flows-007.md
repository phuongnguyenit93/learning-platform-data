# Uninitialized Variables, Stale Values, and Lost Updates

Many hard-to-reproduce defects stem not from a single invalid input, but from the path data takes through the program. A variable may be read before receiving a valid value; an operation may consume stale data; or two concurrent updates may cause one change to be overwritten. These defects often appear only along a specific control branch, event order, or timing window.

In test design, trace data from where it is created or updated to where it is used. This perspective prompts key questions: does the variable have a value yet, is that value still accurate for the current state, and are all updates preserved? This lesson focuses on three defect classes: **uninitialized variables**, **stale values**, and **skipped or overwritten updates (lost updates)**. For each class, identify the data path, triggering conditions, ways to build reproducible scenarios, and oracles to verify outcomes.

Examples use ordering, account, and inventory systems for illustration. When applying these ideas to real products, replace illustrative rules with confirmed requirements, data contracts, and state models.

## 1. Viewing defects through data paths

A variable or data field typically goes through a sequence of operations:

1. Declaration or storage allocation.
2. Receiving an initial value or assignment from a source.
3. Optional updates via assignments, calculations, service responses, or events.
4. Being read to decide a branch, compute a result, or generate a response.
5. Optional persistence, forwarding to another component, or logging.

In *data-flow testing*, these operations are commonly described as:

- **Definition:** where a variable receives a value, such as an assignment, input parameter, return value, or database read result.
- **Use:** where the value is read, such as in a calculation expression, branching condition, function call argument, or written output.
- **Def-use pair:** a pair consisting of a definition and a use where the assigned value can reach the use along a valid control path.
- **Def-clear path:** a path from definition to use with no intervening definition of the same variable.

A data defect can happen when:

- No valid definition exists along a path leading to a use.
- A definition exists yet is skipped on one branch.
- A use receives an older definition instead of the latest required value.
- A new definition unexpectedly overwrites another definition's result.
- Multiple threads read and write shared data without ensuring consistency.

### 1.1. Simple example of definition and use

~~~text
discount = 0                 // definition D1
if customer_is_eligible:
    discount = 10000         // definition D2
payable = subtotal - discount // use U1
~~~

Here, `discount` can receive its value from D1 or D2 before being read at U1. If the ineligible-customer branch passes through D1, the result may be right. If the variable is unassigned on some branch, U1 may read an undefined value or a leftover value from a previous run, depending on the language and state management.

When designing tests, do not ask only about the outcome of a normal case. Inspect every control path that can reach a use and identify which definition supplies the value along that path.

## 2. Distinguishing uninitialized variables from empty or default values

"Uninitialized" is not synonymous with `0`, `false`, empty string, `null`, or a default value. The exact semantics depend on the language, data type, framework, and memory allocation.

| State | Possible meaning | What to verify |
|---|---|---|
| Unassigned | No valid definition within the usage scope | Can it be read before assignment? |
| Default value | Runtime or framework automatically supplies a value per rules | Is the default value allowed by business rules? |
| Null | Explicit value representing absence | Is the null-handling branch accurate? |
| Empty string | String with length 0 | Is it confused with missing data? |
| 0 or false | Concrete values that may be valid | Is it mistaken for unset? |
| Stale value | Previously assigned but no longer reflects current state | Is it refreshed before use? |

For example, quantity `0` may be a valid outcome for an empty cart. If code checks "if quantity is falsy, default to 1", the program can turn an empty cart into an order with one item. Tests must distinguish a valid `0` from an absent value.

### 2.1. Language- and platform-dependent semantics

Some languages or data types require variables to be assigned before reading; some supply default values; some represent unset values with `null`, `undefined`, or a distinct state. Member variables, local variables, array elements, object fields, and deserialized payloads can each follow different rules.

Therefore, test design must not assume all uninitialized variables yield the same value. Check the data-type contract and determine:

- Does the runtime permit reading before assignment?
- If so, what value is observed?
- Is there a warning or exception?
- Are default values written to the database or returned via API?
- Can "no data yet" be distinguished from "data equals 0"?

Business intent must remain clear: the system should reject, apply a specified default, or maintain an incomplete status.

## 3. Detecting paths that can read variables before assignment

To design tests, identify all paths from the start point to where the variable is used.

An analysis workflow:

1. Select variables or fields affecting decisions, calculations, or state.
2. List all assignment sites, including parameters, defaults, query results, and callbacks.
3. List all read sites.
4. Trace control branches between definitions and uses.
5. Find paths reaching a use without traversing a required definition.
6. Identify data and conditions triggering those paths.
7. Write tests verifying the system behaves per contract.

### 3.1. Example: variable assigned on only one branch

~~~text
if request.has_shipping_address:
    shipping_fee = calculate_fee(request.address)

total = subtotal + shipping_fee
~~~

If the request lacks a shipping address, `shipping_fee` is unassigned on that branch yet still used when calculating `total`. Depending on the language, this may cause a compile error, runtime exception, or use of a default/stale value.

Test design questions:

- Is a shipping address mandatory?
- If no address is present, should shipping fee be 0, undefined, or rejected?
- Does the system support alternative fulfillment such as store pickup?
- Is there a path initializing the fee before entering the condition?
- Is `total` saved before validation completes?

If business rules specify store pickup has zero shipping fee, tests must assert fee equals 0 and `total` is accurate. Checking only that the request throws no exception is not enough.

### 3.2. Example: incomplete assignment in switch or match

~~~text
switch payment_method:
    case CARD:
        fee = card_fee
    case BANK_TRANSFER:
        fee = transfer_fee

payable = amount + fee
~~~

If a new method such as `WALLET` is introduced without adding a branch, `fee` may lack a valid value. Tests should cover every supported enum value, the default branch, and out-of-enum values if the API can receive them.

When requirements add a payment method, update:

- List of valid values.
- Fee-assignment branch.
- Expected result for the new method.
- Tests for the default branch or unsupported methods.

### 3.3. Example: temporary variable reused across loop iterations

~~~text
last_error = null
for item in items:
    if invalid(item):
        last_error = describe_error(item)
    process(item)
return last_error
~~~

If a variable is meant to hold each item's error yet is not reset every iteration, an earlier item's error leaks into subsequent items. Conversely, if it is meant to keep the first error yet gets overwritten, an important error can be lost.

Tests should include sequences in varying orders:

- Valid then invalid.
- Invalid then valid.
- Two consecutive invalid items.
- Empty list.
- Single element.

Expected results must match policy: keep the first error, the last error, a list of all errors, or stop at the first error.

## 4. Distinguishing uninitialized variables from stale values

An uninitialized variable has no valid value for the current usage. A stale value was assigned previously, yet the data was not updated when the state or data source changed.

Examples:

- Uninitialized variable: shipping fee has never been computed yet is used.
- Stale value: shipping fee was computed for address A, then the user switches to address B, yet the system still uses A's fee.

Both bugs can manifest as the same symptom—an incorrect total—yet their root causes and test designs differ.

| Criterion | Uninitialized variable | Stale value |
|---|---|---|
| Value history | No valid definition along the current path | Had a prior definition |
| Common causes | Missing assignment branch, missing initialization, error paths | Missing refresh, un-invalidated cache, out-of-sync state |
| Trigger condition | Reach use without an appropriate assignment | Source changed yet use still reads old value |
| Test focus | Traverse unassigned branch before use | Mutate source then verify use receives new value |
| Oracle | No corrupt/undefined outcome; handled per contract | Result reflects current data version |

### 4.1. Example: stale value after user edits data

A customer selects shipping address A. The system computes a 20,000 VND fee and stores it in UI state. The customer changes to address B, where the fee is 35,000 VND. If changing the address fails to trigger fee recalculation, the screen may still show 20,000 VND.

Scenario:

1. Prepare address A with fee 20,000 VND and address B with fee 35,000 VND.
2. Select A and verify fee 20,000 VND.
3. Switch to B.
4. Wait for fee calculation to complete via synchronous or asynchronous mechanism.
5. Verify current fee is 35,000 VND.
6. Place the order and verify the saved amount also uses fee 35,000 VND.

Do not inspect only the UI. If the screen updates accurately while the submitted payload still carries the old fee, the defect persists.

### 4.2. Stale values from caches

Caches store data to improve performance. When the data source changes, the cache must be updated, invalidated, or expired per policy.

For example, a product price rises from 100,000 to 120,000 VND. If the product detail page shows the new price while the cart uses a stale cache, users may check out at an outdated price against policy.

Tests should establish:

- Which parameters form the cache key?
- What is the TTL or invalidation mechanism?
- Which changes must refresh the cache?
- Which version must reads after updates observe?
- Is stale-while-revalidate permitted, and for how long?
- Does price-locking checkout read from cache or the authoritative source?

If the product explicitly permits temporarily stale data, expected results must state the exact time window and final-transaction behavior. Do not call every stale cache hit a bug if the contract allows bounded lag.

## 5. Identifying stale reads in data flows

A stale read happens when a read operation receives an older data version than required by consistency rules.

Sources of stale reads can be:

- In-memory or distributed caches.
- Lagging read replicas.
- UI state out of sync with the API.
- In-memory objects not refreshed after updates.
- Query results held too long.
- Unfinished asynchronous tasks.
- A client reading from a stale session.

### 5.1. Identifying the authoritative source

Before writing expected results, know which data source defines truth:

- Primary database?
- Product catalog service?
- Latest configuration version?
- Confirmed event?
- Snapshot taken at transaction start?

For instance, an order might need to keep the price locked at cart confirmation even if catalog price changes later. In that case, using the older price is right if it is a valid snapshot. Stale-read tests must rely on point-in-time rules and authoritative sources, rather than merely comparing against a current price displayed on another screen.

### 5.2. Using versions or timestamps to detect stale data

If the system exposes `version`, `revision`, `updated_at`, or `ETag`, tests can use them as evidence:

~~~text
Read version 12
Update source -> version 13
Read again
Expected version: 13 (within the consistency contract)
~~~

Timestamps are useful evidence only when clocks and update rules are well-defined. When multiple systems experience clock skew, monotonically increasing versions or sequence IDs are more reliable oracles.

### 5.3. Testing read-after-write

Read-after-write verifies whether written data can be read back. Expected behavior depends on the consistency contract:

- **Strong consistency:** reads after a successful write must observe the new value past the specified linearization point.
- **Eventual consistency:** lag may exist; define convergence deadlines and observation methods.
- **Session consistency:** the same session sees its own writes even if other replicas have not caught up.

Do not impose strong-consistency assumptions on a service designed for eventual consistency. Tests must use timeouts, polling, and stopping conditions aligned with SLAs or contracts instead of waiting an arbitrary duration and guessing.

## 6. Skipped updates and lost updates

A lost update occurs when two or more operations update data based on an older version, and one write overwrites and erases the other's change.

Example with initial balance 100,000 VND:

1. Transaction A reads 100,000.
2. Transaction B also reads 100,000.
3. A subtracts 10,000 and writes 90,000.
4. B subtracts 20,000 from its read value and writes 80,000.

The final result is 80,000, whereas if both debits were applied, the balance must be 70,000. A's update was overwritten.

~~~text
Initial balance = 100000
A reads 100000
B reads 100000
A writes 90000
B writes 80000
Final balance observed = 80000
Expected after both debits = 70000
~~~

A lost update differs from a legitimately rejected request. If the system uses optimistic locking, one transaction may receive a conflict and must retry or report an error. What must be verified is that changes are not silently lost.

### 6.1. Conditions prone to lost updates

- Two users editing the same record.
- Two requests updating the same balance or counter.
- Multiple workers processing the same message or data row.
- An operation reading an object, editing one field, and writing the whole object back, erasing changes to other fields.
- A background job writing an old snapshot after a user updated newer data.
- An API using read-modify-write without locks, version checks, or atomic updates.

### 6.2. Example: two users editing a profile

A customer profile has two fields: phone number and address. Agent A reads profile version 5 and edits the phone number. Agent B also reads version 5 and edits the address. If each submits the full object and the later write overwrites the earlier object, one edit can be lost.

Expected behavior depends on contract:

- If the system supports independent field updates, both changes must be preserved.
- If the system uses optimistic locking, one operation may be rejected with a version conflict requiring reload.
- If the system uses last-write-wins, document the rule clearly and accept policy-governed overwriting risk.

Tests must verify designed behavior, not assume every conflict automatically merges.

## 7. Designing reproducible concurrency tests

Lost-update tests must control read and write ordering. Simply firing two requests close together may let the system serialize them sequentially so the bug never surfaces.

A controlled design approach:

1. Create a record with a known initial value.
2. Start two independent workers or sessions.
3. Have both read the same initial version.
4. Use a barrier or synchronization primitive to confirm both reads completed.
5. Have both workers perform updates in a defined order or concurrently.
6. Read the final state from the authoritative source.
7. Verify final value, version, history, and each request's response.

Pseudocode:

~~~text
initial = create_counter(value = 10)

worker_A.read(initial.id)
worker_B.read(initial.id)

barrier.wait_until_both_reads_complete()

worker_A.increment(3)
worker_B.increment(5)

wait_for_both_results()
final = read_authoritative_value(initial.id)

assert final.value == 18
~~~

If operations are atomic increments, the result must be 18. If the API uses version checks, one worker may need to retry; tests must verify the total change after retry remains 18 and no change was silently dropped.

### 7.1. Do not rely on sleep as the primary synchronization mechanism

Sleeping a fixed duration does not guarantee both workers finished reading before writing. Machine speed, system load, and schedulers can alter timing.

Prefer:

- Barriers, latches, or semaphores in the test harness.
- Hooks or test seams to pause at read/write points.
- Observable correlation IDs and event logs.
- Job-status inspection APIs.
- Polling conditions with clear timeouts when testing asynchronous processing.

Short sleeps may assist polling, but should not be the sole condition deciding when two operations start.

### 7.2. Verify each operation's individual outcome

Do not read only the final value. Record:

- Whether each request succeeded, conflicted, or retried.
- Version read and version written.
- Response or error codes.
- Number of times business logic was applied.
- Corresponding events or audit records.
- Final value in the authoritative source.

If one request is rejected for a version conflict, that may be correct behavior. If both return success while only one change persisted, it may be a lost update.

## 8. Distinguishing lost updates from duplicate processing

Both defects corrupt final data under multiple operations, yet their mechanisms differ.

| Defect | Description | Example |
|---|---|---|
| Lost update | One change is overwritten by another change based on stale data | Two balance updates where the second overwrites the first |
| Duplicate processing | The same event or request is processed multiple times | Repeated payment callback credits money twice |
| Missed event | A valid event is never processed | Message dropped or skipped by consumer |
| Out-of-order processing | Events are processed in the wrong order | `Paid` status overwritten by late `Pending` event |

Tests need distinct oracles:

- Lost update: all valid changes are preserved or conflicts are explicitly reported.
- Duplicate processing: a business operation applies the number of times allowed by the idempotency contract.
- Missed event: every acknowledged event is processed or routed to a recoverable state.
- Out-of-order: final state obeys version, sequence, or event-precedence rules.

## 9. Stale values in UI and application state

Frontend applications often keep state in memory. Values can go stale when:

- The user changes a selection yet a dependent field is not updated.
- A component is reused without resetting state.
- Switching to another record leaves form fields holding the previous record's values.
- An older request finishes after a newer request and overwrites newer results.
- A callback closes over a value captured at creation time (stale closure).

### 9.1. Example: out-of-order responses

A user searches keyword A, then quickly searches B. Request A takes 2 seconds; request B takes 0.5 seconds. B returns first and displays B's results. Then A returns and overwrites the screen with stale results.

Scenario:

1. Submit query A.
2. Before A finishes, submit query B.
3. Let B complete before A.
4. Verify the UI still shows B's results after A completes late.

Proper behavior may be implemented via request sequence numbers, cancellation, or checking the active query. Tests should verify visible output and observable internal state without coupling to a specific implementation.

### 9.2. Example: form retaining a previous record's values

1. Open customer A's profile with phone number X.
2. Switch to customer B's profile with phone number Y.
3. Verify the form displays Y.
4. Edit another field and save.
5. Verify B's record is not overwritten with phone number X.

This test catches stale state surviving record switches. Check the submitted payload as well, not just what initially renders on screen.

## 10. Stale values in caches and asynchronous data

Distributed systems commonly maintain multiple data copies and background tasks. An update may persist in the primary service before reaching caches, search indices, read replicas, or consumers.

Before designing tests, classify sources:

| Component | Role | Stale-data risk |
|---|---|---|
| Primary database | Authoritative write source | Uncommitted or incomplete transaction |
| Read replica | Serves read queries | Replication lag |
| Cache | Reduces query load | Wrong invalidation or TTL |
| Search index | Serves search | Asynchronous indexing lag |
| Message consumer | Updates projections or state | Delayed, duplicate, or out-of-order messages |
| UI state | Displays session data | Old response overwriting new state |

### 10.1. Defining consistency deadlines

If the contract permits lag, clearly state:

- Which event starts the convergence clock?
- What is the maximum allowed duration?
- Which source is read?
- Are stale reads permitted during that window?
- Must sensitive actions always read the primary source?

For example, a search index is allowed up to 5 seconds to update after product edits. Tests can poll the index until the new revision appears or 5 seconds elapse. If stale after the deadline, the test fails. Avoid sleeping 5 seconds blindly when polling pinpoints convergence time more accurately.

### 10.2. Testing cache invalidation

A cache test can follow this sequence:

1. Read record to populate cache.
2. Verify initial value and version.
3. Update record via the authoritative write path.
4. Read again via the read path under test.
5. Verify the new value appears within the contractual window.
6. Read from other paths if requirements demand consistency across API, UI, and search.

If multiple cache keys exist, test meaningful variations like tenant, language, user tier, or permissions. Incorrect key invalidation can leave stale data visible to only one user segment.

## 11. Designing oracles for the three defect classes

An oracle is the criterion or evidence source determining correct outcomes. For data-flow bugs, comparing a single final value is often insufficient.

### 11.1. Oracles for uninitialized variables

- No out-of-contract runtime errors or exceptions.
- Used values were assigned along valid branches.
- If mandatory data is missing, the system rejects with a clear error.
- If defaults apply, they match specifications.
- No invalid data is persisted or emitted.

### 11.2. Oracles for stale values

- Read values reflect the required version or snapshot.
- After updates, caches or state refresh within the defined deadline.
- Stale responses do not overwrite newer results.
- Displayed data and persisted payloads carry matching semantics.
- Transactions read from the authoritative source at commit time.

### 11.3. Oracles for lost updates

- All valid updates are preserved.
- On conflict, the system reports conflict or retries per contract.
- No false success when changes were overwritten.
- Versions or history show exact update order.
- Totals, counters, or final balances obey business invariants.

Invariant examples:

~~~text
final_balance = initial_balance + sum(valid_credits) - sum(valid_debits)
inventory_after = inventory_before - sum(successful_reservations) + sum(releases)
~~~

Formulas hold only when all in-scope transactions are clearly accounted for without external adjustments. Tests must control event sets and data sources before using invariants as oracles.

## 12. Designing tests along definition-use paths

Checking every possible control path is not always necessary. Prioritize critical variables, risky branches, and error-prone definition-use pairs.

A plan can include:

1. **All-definitions:** each definition capable of reaching at least one appropriate use executes in a test.
2. **All-uses:** for each definition, test the uses that can receive its value.
3. **All-du-paths:** test def-clear paths between definitions and uses within feasible scope.

These coverage levels can expand sharply when many branches and loops exist. Choose a level aligned with risk and path controllability. Constraint-infeasible paths must be documented, not counted as tested.

### Example def-use table

~~~text
if customer_is_vip:
    discount = 10
else:
    discount = 0

payable = total - discount
~~~

| Definition | Condition | Use | Test data |
|---|---|---|---|
| D1: `discount = 10` | VIP customer | U1: `payable` | VIP customer, valid total |
| D2: `discount = 0` | Regular customer | U1: `payable` | Regular customer, valid total |

Both tests must verify both the branch and the computed price. If extra branches exist, such as blocked customers or expired VIP status, determine which definition applies before computing `payable`.

### Overwritten definitions

~~~text
fee = default_fee       // D1
if express:
    fee = express_fee   // D2
if coupon_applied:
    fee = discounted_fee // D3
total = subtotal + fee  // U1
~~~

Determine whether D2 or D3 takes precedence when both `express` and `coupon_applied` are true, or if both fees combine via another formula. If specs leave precedence ambiguous, clarify before writing expected results.

## 13. Combining data-flow testing with state and boundary values

Data bugs frequently intersect with states and boundaries:

- A variable is assigned in Draft state yet unassigned when transitioning to Submitted.
- Cache invalidates when updating one field, but not another.
- Two concurrent updates cause a lost update only when values hit a threshold or records carry an old version.
- An error branch omits initializing return values right at a boundary input.

Combine:

- Equivalence partitioning to select states and input classes.
- BVA to choose values near thresholds.
- State transition testing to establish initial states and events.
- Data-flow testing to trace definitions and uses.
- Risk-based testing to prioritize high-impact paths.

Account balance example:

1. Create an account with 100,000 VND balance.
2. Run two concurrent debit transactions.
3. Choose amounts summing exactly to the balance.
4. Verify non-negative balance and policy-compliant outcomes for both transactions.
5. Repeat with amounts summing to one smallest currency unit above the balance.

This test combines concurrency, boundaries, and balance invariants. It catches balance checks relying on stale reads that mistakenly approve both transactions.

## 14. Scenario matrix for the three defect classes

A concise matrix helps map data and oracles before writing detailed tests:

| Defect class | Trigger condition | Data to prepare | Outcomes to verify |
|---|---|---|---|
| Uninitialized variable | Unassigned branch still reaches use | Inputs traversing the missing-definition branch | Reject or apply policy-compliant default; no garbage values |
| Stale value | Source changes yet state/cache is not refreshed | Clearly distinct before and after versions | Use receives the right version per consistency contract |
| Lost update | Two operations read same version then write competitively | Two workers, known initial value and updates | Both changes preserved or conflict clearly reported |

### Example test case: branch missing fee value

| Attribute | Value |
|---|---|
| Test ID | TC-DATAFLOW-INIT-001 |
| Objective | Verify store-pickup flow does not use an unassigned shipping fee |
| Requirement | REQ-CHECKOUT-SHIPPING-01 |
| Preconditions | Cart contains valid items; store pickup is supported |
| Input | `Fulfillment mode = PICKUP`; no shipping address |
| Steps | Create order using `PICKUP` mode |
| Expected | Shipping fee equals 0 per policy; total equals subtotal after valid adjustments; order saves right mode |
| Evidence | Request/response, order record, fee, and payable |

### Example test case: stale value after changing address

| Attribute | Value |
|---|---|
| Test ID | TC-DATAFLOW-STALE-002 |
| Objective | Shipping fee recalculates after address changes |
| Requirement | REQ-CHECKOUT-SHIPPING-02 |
| Preconditions | Address A has fee 20,000; Address B has fee 35,000; valid cart |
| Input | Select A, then switch to B |
| Steps | Wait for fee calculation to finish and submit order |
| Expected | UI, payload, and order record use fee 35,000 per current data |
| Evidence | Address ID, fee-calculation response, payload, and order record |

### Example test case: lost update on a counter

| Attribute | Value |
|---|---|
| Test ID | TC-DATAFLOW-LOST-003 |
| Objective | No lost update when two requests increment a counter concurrently |
| Requirement | REQ-COUNTER-ATOMIC-01 |
| Preconditions | Counter starts at 10; two clients have update permission |
| Input | Client A increments by 3; client B increments by 5 |
| Synchronization | Both read the same version before writing |
| Expected | Final value is 18, or one request conflicts and retries successfully so final sum stays 18 |
| Evidence | Request IDs, versions, responses, audit/history, and final value from write source |

## 15. Testing post-failure data and recoverability

A variable-read error or failed update can leave side effects behind. Tests must verify post-failure state:

- No partial data persisted if the transaction must be atomic.
- No success events emitted when the transaction rolled back.
- No locks or resources held indefinitely.
- No corrupt state left in caches after rollback.
- Safe retryability if supported by contract.
- Audit logs record exact success, failure, or conflict statuses.

For instance, a request updates two fields and fails writing the second. If business rules require atomicity, after rollback both fields must retain initial values. If only one field updated, data enters an inconsistent state.

### Retries can introduce new bugs

Retries can resolve transient conflicts yet apply a change twice if operations are not idempotent.

Verify:

- Does the request carry an idempotency key or duplicate-detection mechanism?
- Does the retry use the latest version?
- Is the business operation applied the exact intended number of times?
- If the first attempt's outcome is unknown due to timeout, does retrying create duplicate records?

Do not check only that the final retry returns HTTP 200. Verify actual state and business effects.

## 16. Using logs, traces, and versions as evidence

To investigate data-flow bugs, tests should collect evidence linking steps together:

- Correlation ID or request ID.
- Entity ID and actor ID.
- Before/after version or revision.
- Read and write timestamps.
- Data source (cache, primary, replica, service).
- Validation results and response codes.
- Event ID, message ID, and retry count.
- Raw input, normalized values, and persisted values.

Never log sensitive data or secrets solely for test debugging. Use synthetic data and approved observability mechanisms. If logs are sampled or unordered, add persisted state or audit records as oracles.

### Using traces to reconstruct ordering

For concurrency defects, timestamps alone in logs may be insufficient if clocks skew across hosts. Correlation IDs, versions, sequence numbers, and barrier events reconstruct happened-before relationships more reliably.

A useful trace should reveal:

1. Which request started.
2. Which version the request read.
3. Which value the request used in calculation.
4. Which version the request wrote or whether it received a conflict.
5. Which source supplied the final observed value.

## 17. Common mistakes in data-flow testing

- **Checking only final results:** cannot tell whether wrong values stemmed from definition, use, or synchronization.
- **Treating null, 0, and uninitialized identically:** misses contractual differences.
- **Running only happy-path branches:** skips branches that omit definitions.
- **Using one representative value across states:** misses stale state or mutated source data.
- **Not mutating the data source:** fails to create conditions for stale reads.
- **Inspecting only the UI:** payloads or persisted records may still use stale values.
- **Launching two requests close together and assuming concurrency:** fails to control whether both read the same version.
- **Using fixed sleeps for synchronization:** execution order still depends on load and scheduler.
- **Verifying only request success:** does not prove all updates were preserved.
- **Skipping conflicts and retries:** misses conflict-recovery paths.
- **Confusing lost updates with duplicate processing:** selects the wrong oracle.
- **Skipping post-rollback checks:** partial data or events may have been written.
- **Logging sensitive data:** creates security exposure during testing.

## 18. Test design checklist

| Category | Review question |
|---|---|
| Variables and fields | Which variables affect outcomes or state? |
| Definitions | Do all branches reaching a use have a valid definition? |
| Uses | Where are values read in conditions, calculations, calls, or writes? |
| Branches | Can any branch, switch, loop, or callback omit an assignment? |
| Initialization | Is uninitialized distinguished from null, empty, 0, and default? |
| Stale values | Can the data source change before a use? |
| Cache/state | Does invalidation or refresh obey the contract? |
| Consistency | Is strong, eventual, or session consistency required? |
| Concurrency | Can two operations read the same version and write competitively? |
| Lost updates | Are all updates preserved or conflicts clearly reported? |
| Idempotency | Can retries or duplicate messages apply logic multiple times? |
| Oracles | Are versions, invariants, audits, or source data available to verify? |
| Recovery | Do rollbacks, retries, and cleanups leave invalid state? |
| Traceability | Are tests linked to requirements, variables, def-use paths, and risk IDs? |

## 19. Practical workflow

When designing tests for uninitialized variables, stale values, and lost updates, follow this sequence:

1. Select variables or fields impacting decisions, calculations, or state.
2. List definitions, uses, and control paths connecting them.
3. Find branches that can reach a use without a valid definition.
4. Distinguish uninitialized, default, null, empty, 0, and stale data.
5. Identify authoritative data sources, versions, and consistency contracts.
6. Build scenarios mutating sources then re-reading to expose stale values.
7. For concurrent updates, synchronize read/write order with deterministic barriers or hooks.
8. Verify individual operation outcomes, versions, and final data invariants.
9. Test conflicts, retries, idempotency, rollbacks, and side effects.
10. Collect linkable logs, traces, request IDs, and storage evidence.
11. Prioritize high-impact, defect-prone, or recently changed paths.
12. Trace tests to requirements, definition-use paths, states, and risks.

Data-flow testing uncovers bugs in how values are created, retained, altered, and consumed. By explicitly testing missing-definition paths, stale-data paths, and competing-update paths, teams can reproduce defects easily hidden in routine functional tests. Outcomes must be verified through state, versions, invariants, and traceable evidence rather than relying solely on a success message.
