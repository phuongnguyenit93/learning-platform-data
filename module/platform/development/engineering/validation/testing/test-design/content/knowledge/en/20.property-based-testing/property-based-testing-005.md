# Shrinking to find small counterexamples

## Learning objectives

After this lesson, you can explain the role of shrinking in Property-Based Testing (PBT); distinguish initial failing input from a minimized counterexample; read a shrink process to understand a defect; select shrinking strategies suited to numbers, strings, lists, nested structures, and operation sequences; preserve business constraints while shrinking data; and record enough information to reproduce failures after testing finishes.

## 1. What is shrinking?

Property-based testing generates many inputs from a data domain and verifies whether a property always holds. Rather than writing only a few fixed examples, the tester describes the rule that must hold, such as:

- Sorting a list does not change the number of elements.
- Reversing a list twice must return the original list.
- Encoding then decoding data must restore the original data.
- The sum of elements of two concatenated lists must equal the sum of each list added together.
- A rejected transaction must not change the account balance.

PBT may find an input that causes a property to fail. That input is called a **counterexample**. However, initially generated data can be long, have many fields, or contain hard-to-read values. A list of dozens of elements, a deeply nested tree, or a long operation sequence typically makes root-cause analysis harder.

**Shrinking** is the process of attempting to simplify an input that fails a property while checking that the simplified input still causes the same property to fail. The goal is to find a smaller, easier-to-understand counterexample so developers can quickly see the failing condition.

For example, a test generates the list `[17, -4, 8, 2]` and discovers that a list-reversal function drops an element. The shrinker can successively remove elements, reduce number magnitudes, and re-test. If `[0]` still makes the property fail, it is an easier counterexample to analyze than the original list.

Shrinking is an important part of the PBT loop:

1. Generate an input.
2. Execute the property.
3. If the property passes, proceed to the next input.
4. If the property fails, keep the input as the initial counterexample.
5. Try simpler variants.
6. Accept a variant only when it still reproduces the failure condition under investigation.
7. Continue until no valid reductions remain or limits are reached.
8. Report the final counterexample along with reproduction information.

Shrinking does not replace defining expected results. It simply reduces the data exposing a deviation from the defined property.

## 2. Why are small counterexamples needed?

A small counterexample typically saves investigation time because it reduces the number of factors to examine. Developers can focus on the minimal rule or operation causing the system to fail.

Small counterexamples offer the following benefits:

- **Readable:** fewer elements, fewer fields, or fewer operations.
- **Reproducible:** shorter data with fewer dependencies.
- **Easy to diagnose:** the minimal condition triggering the bug becomes visible.
- **Easy to convert into a regression test:** the counterexample can become a fixed example in the test suite.
- **Easy to discuss:** QA, developers, and business owners can discuss a concrete case.
- **Separates core bug from noise:** irrelevant portions are stripped away.

For example, a failing transaction discovered after 18 operations may be confusing. If shrinking shows that creating an order, sending a payment callback twice, and checking the capture count suffices to reproduce, the team can focus on callback idempotency.

The shortest counterexample is not always the most useful one. A short sequence of operations that cannot happen in real production does not help investigation. Some cases require preserving business context, such as account status or relationships across records. The goal is the smallest counterexample within valid data bounds and meaningful reductions.

## 3. Distinguishing generation, failure, and shrinking

These three steps serve different roles:

| Activity | Question Answered | Output |
|---|---|---|
| Generation | Which inputs should be tried? | An input created from a generation strategy. |
| Property evaluation | Does the input falsify the property? | Pass or an observable failure mode. |
| Shrinking | Is there a simpler input that still falsifies the property? | A smaller counterexample with reproduction info. |

For instance, a generator produces a 20-number list. A double-reversal property fails. The shrinker then tries shorter lists and simpler numbers. The generator determines which data domain is explored; the shrinker determines how a counterexample is minimized once a bug appears.

Do not confuse shrinking with merely taking a slice of data after a test fails. Arbitrarily slicing a list can make the bug vanish or trigger a different bug. A shrinker must re-evaluate the property on every candidate and keep only candidates that still reproduce the failure per chosen criteria.

### 3.1. What counts as a failure to preserve?

In PBT, a failure may be:

- A property assertion evaluating false.
- A function throwing an out-of-contract exception.
- An output violating an invariant.
- The system failing to complete within a specified deadline.
- An operation causing a disallowed side effect.
- Post-sequence state being invalid.

Before shrinking, define the **failure predicate** (the condition determining whether a candidate still fails). If the goal is investigating a calculation bug, do not accept a candidate merely because it fails from an environment timeout or unrelated fixture error.

When multiple error types exist, consider preserving the same error type or signature. For instance, if the initial input fails a balance assertion, a candidate that merely times out is not necessarily an equivalent counterexample for that balance bug.

## 4. How does shrinking work?

A shrinker takes a failing input and proposes simpler inputs. The system re-executes the property on each candidate. If a candidate still fails under the monitored criteria, the shrinker can continue shrinking from that candidate. If a candidate passes, it is discarded and another reduction path is tried.

General process:

~~~text
Initial counterexample
       |
       v
Generate simpler candidates
       |
       v
Re-run property
       |
       +---- Property still fails? ---- Yes ----> Keep candidate
       |                                         |
       |                                         v
       |                                  Continue shrinking
       |
       +---- No --------------------------------> Discard candidate
                                                  |
                                                  v
                                           Try another candidate
       |
       v
No suitable reductions left / limit reached
       |
       v
Report final counterexample
~~~

A shrinker can attempt multiple simplification forms in priority order. For a list, it may try removing a large chunk first, then smaller chunks, then simplifying individual elements. For a nested object, it may drop a subtree, drop optional fields, or replace values with simpler forms.

### 4.1. Shrink structure first or values first?

No single order fits every data type. For lists or strings, reducing size usually yields readable counterexamples. For numbers, reducing magnitude quickly reveals small values. For interdependent structures, coupled fields must shrink together to preserve validity.

A common strategy is:

1. Try reducing overall size.
2. Try removing unnecessary components or fields.
3. Try simplifying remaining values.
4. Try replacing values with simpler representatives in the same class.
5. Re-verify constraints and properties after each change.

Some tools interleave reduction types rather than strictly following the order above. Check the behavior of the specific tool in use, especially when explaining shrink traces.

### 4.2. Shrink tree and candidates

Shrinking can be visualized as a tree of candidates. The root node is the initial counterexample; each child node is a simpler version. Only branches that still make the property fail continue expanding.

List example:

~~~text
[17, -4, 8, 2]
       |
       +--> [-4, 8, 2]
       |        |
       |        +--> [8, 2]
       |        |       |
       |        |       +--> [2]
       |        |
       |        +--> [-4]
       |
       +--> [17, 8, 2]
       |
       +--> [17, -4]
       |
       +--> [0, -4, 8, 2]
~~~

This diagram illustrates candidates that might be tried, not the exact order or tree of any specific library. Which candidates are kept depends on whether the property still fails. A passing candidate is never used as the base for further shrinking along that branch.

## 5. Practical example: finding a bug in a list reversal function

Suppose the contract for a list reversal function states that reversing a list twice must return the exact original list. The property to verify is:

\[
reverse(reverse(xs)) = xs
\]

A buggy implementation drops the last element before reversing:

~~~python
def buggy_reverse(values):
    return list(reversed(values[:-1]))
~~~

This property-based test can be written in Hypothesis as follows:

~~~python
from hypothesis import given, strategies as st

@given(st.lists(st.integers()))
def test_reverse_is_involution(values):
    assert buggy_reverse(buggy_reverse(values)) == values
~~~

The generator can create long lists with varied values. Given any non-empty input, the buggy function drops the last element on the first call. The second call cannot restore the lost element, so the property fails.

Suppose an initial counterexample is:

~~~text
[17, -4, 8, 2]
~~~

The shrinker tries dropping chunks, shortening the list, and simplifying numbers. A small counterexample might be:

~~~text
[0]
~~~

Verification:

- Input: `[0]`.
- First reversal: `buggy_reverse([0])` returns `[]`.
- Second reversal: `buggy_reverse([])` returns `[]`.
- Actual result: `[]`.
- Expected result: `[0]`.
- Property: fails.

An empty list does not fail the property because reversing twice still returns an empty list. A single-element list is the smallest case capable of reproducing the bug; the element value does not matter for this bug, so the shrinker can reduce it to `0`.

The example shows how a small counterexample exposes the cause: the function drops the last element even when the list has only one element. Developers can fix the slicing operation and retain `[0]` as a regression test.

Note: exact shrink output depends on the library, generation strategy, trial order, and tool version. Do not promise every tool will report exact `[0]`; it is a valid small counterexample for the illustrative property and bug.

## 6. Common shrinking patterns by data type

Effective shrinking requires understanding data structures. A reduction suited to integers may not fit Unicode strings or objects with many interdependent fields.

### 6.1. Integers and floating-point numbers

Common reduction directions:

- Reduce magnitude toward `0`.
- Simplify negative/positive sign.
- Try special values such as `0`, `1`, or `-1`.
- Shrink toward a value near a business threshold.
- Reduce precision or number of decimal places.
- Try data-type boundary values when bugs involve overflow or limits.

For example, a bug triggers at quantity 8,734. The shrinker may try 4,367, 2,183, 1, or 0 depending on strategy. Yet if the bug triggers only when quantity exceeds 1,000, a useful counterexample may sit right near that threshold rather than being the smallest number.

"Smaller in absolute value" does not always mean simpler. For dates, versions, currencies, or identifiers, values carry business semantics. Preserve constraints such as non-negative amounts, end date not before start date, or versions within supported sets.

### 6.2. Strings

String reductions can include:

- Deleting one or more characters.
- Reducing length.
- Replacing complex characters with simpler characters.
- Stripping unnecessary prefixes or suffixes.
- Reducing the variety of character types.
- Simplifying whitespace, punctuation, or Unicode characters.

For instance, a parser failing on a long string might shrink down to a single special character or a pair of delimiters. A short counterexample reveals whether the parser failed on escaping, encoding, normalization, or empty-string handling.

Do not arbitrarily normalize strings inside the shrinker if normalization is part of the input under test. Spaces, tabs, newlines, combining Unicode characters, and visually similar characters can trigger different behaviors.

### 6.3. Lists and arrays

Common reductions:

- Dropping the entire list or a large slice.
- Dropping individual elements.
- Dropping smaller slices if the bug persists.
- Reducing individual element values.
- Preserving necessary ordering or relations.
- Reducing the count of duplicate elements.

For example, a bug occurs only when two elements are duplicates. The shrinker may reduce `[5, 9, 5, 3, 7]` to `[0, 0]`. Two matching elements suffice to reproduce the bug; the remaining elements merely lengthen the data.

When order matters, never sort the list as an arbitrary shrink step. If a property depends on positions, altering order creates a different situation.

### 6.4. Objects and records

For multi-field objects, a shrinker can:

- Drop optional fields.
- Reset values to valid defaults.
- Reduce element counts in list fields.
- Reduce nesting depth of sub-objects.
- Simplify individual fields or coupled field groups.
- Retain required fields so the object remains valid.

For example, a checkout request contains customer, address, item list, coupon code, shipping method, and payment method. If a bug depends only on two items sharing a SKU, the shrinker should be able to drop secondary addresses, coupons, and unrelated fields while keeping required fields so the system accepts the request.

### 6.5. Trees and recursive structures

For syntax trees, expression trees, or nested structures, a shrinker can:

- Remove subtrees.
- Replace a subtree with a leaf node.
- Reduce depth.
- Simplify node values.
- Reduce branch counts.
- Keep structures valid per grammar.

For example, a parser fails on an expression nested six levels deep. The shrinker can gradually strip unneeded branches to find the shortest expression that still breaks the parser. If grammar requires balanced parentheses, the shrinker must maintain that structure or generate only grammar-valid candidates.

### 6.6. Maps, sets, and relational data

For maps or sets, entries can be removed, keys/values simplified, and sizes reduced. However, note:

- Keys may need to be unique.
- Map ordering may not be guaranteed.
- One value may reference another key.
- Records may have foreign keys or parent-child relations.
- Deleting one entry may invalidate remaining data.

When objects depend on each other, the shrinker should drop entire coupled groups or reconstruct relations validly.

## 7. Shrinking operation sequences and stateful testing

Not every counterexample is a single value. In state-based testing, the input can be a sequence of commands or events.

For example, an e-wallet test has an operation sequence:

1. Create account.
2. Deposit funds.
3. Create transfer transaction.
4. Cancel transaction.
5. Receive late success callback.
6. Query balance.

If the balance is deducted twice, shrinking can try dropping unnecessary operations, shortening the sequence, and simplifying amounts. The final counterexample may reduce to creating the transaction, cancelling it, receiving the late callback, and checking balance.

### 7.1. Operation sequence reductions

- Removing a command or a slice of commands.
- Reducing repetition counts.
- Simplifying command parameters.
- Replacing a command variant with a simpler variant.
- Reducing the number of participating objects.
- Simplifying order when commands are independent.
- Retaining commands needed to construct source state.

Every candidate must be executed from a freshly reset initial state. Reusing leftover state from a previous attempt makes shrinking results unreliable.

### 7.2. Keeping operation sequences valid

A command may only be valid after an earlier command establishes the right state. For instance, you cannot refund an unpaid order if the system does not support that operation.

The shrinker must understand before-and-after dependencies or use a model to keep sequences valid. Deleting the order creation command while keeping the payment command can make the candidate fail purely from a precondition violation. That is not an equivalent counterexample for the original bug.

For stateful testing, record:
- Initial state.
- Command sequence and parameters.
- State after key commands.
- Simulated external events or callbacks.
- Failure condition.
- How the system is reset between candidates.

### 7.3. Shrinking concurrent execution schedules

A concurrency bug may depend on interleaving order between operations. When tools support it, shrinking can reduce thread counts, operation counts, and schedule complexity while preserving the failing order.

Do not replace a schedule with an arbitrary sequential order if the bug triggers only when two operations interleave. Counterexamples must preserve crucial happens-before/after relationships to reproduce race conditions.

## 8. Constraints and validity of shrink candidates

A good shrinker must preserve the constraints that give an input meaning. Otherwise, the process can generate many invalid candidates and land on an unrelated error.

For example, a time-span object has `start` and `end` with the rule that `end` must follow `start`. If the shrinker reduces `end` while holding `start` fixed, it may create `end` before `start`. The test then fails on invalid data, whereas the original bug lay in duration calculation for valid intervals.

### 8.1. Classifying constraints

- **Structural constraints:** list minimum length, tree root node, string matching grammar.
- **Value range constraints:** non-negative amounts, valid dates, enum within supported set.
- **Relational constraints:** `end` after `start`, line totals equal invoice total, foreign key references an existing record.
- **State constraints:** payment allowed only when order is pending, refund allowed only after capture.
- **Environment constraints:** locale, timezone, protocol version, or feature flags must match.

### 8.2. Ways to preserve constraints

Apply the following approaches:

1. **Constructive generators:** generate only valid inputs from the start.
2. **Dependent generation:** generate a value based on a previously generated value, e.g., picking `end` after `start`.
3. **Custom shrinkers:** shrink multiple fields together to preserve relationships.
4. **Invariant-aware shrinking:** after each mutation, check data invariants before executing the property.
5. **Reject invalid candidates:** discard candidates violating preconditions if violation is not the test target.
6. **Model-based sequence generation:** propose only actions valid under current state.

Using conditional filters to discard too many candidates can slow shrinking or prevent finding small counterexamples. Whenever possible, design generators and shrinkers to produce valid candidates directly.

### 8.3. Do not exclude bad data when testing bad data handling

There is an important exception: if the property verifies how the system rejects invalid inputs, bad data is precisely the domain under test. Do not reject those candidates merely because they violate input rules.

Example:
- Property: any malformed string must be safely rejected.
- Generator: produces both valid and invalid formatted strings.
- Shrinker: can shrink a malformed string down to a single character or delimiter that must still be rejected.

Shrinker constraints must align with the property's goal. Preserve validity when testing valid business rules; preserve the invalid trait when testing rejection mechanisms.

## 9. Minimal, 1-minimal, and limits of shrinking

A shrunk counterexample is not necessarily the absolute smallest across the entire data domain.

Concepts to distinguish:

- **Initial counterexample:** the first input causing the property to fail.
- **Reduced counterexample:** a simplified input that still fails the property.
- **1-minimal under the shrink relation:** no candidate produced by direct defined reductions still fails.
- **Global minimum:** the smallest counterexample according to a specific metric across the entire valid data domain.

Standard shrinkers typically find a local minimum dictated by reduction operations and trial order. They do not guarantee a global minimum. A smaller candidate might exist yet go unproposed by the shrink strategy or get skipped due to time budgets.

### 9.1. "Smallest" requires a metric

A list may be smaller by element count while holding larger element values. A string may be shorter while containing hard-to-read Unicode characters. An operation sequence may have fewer commands while requiring heavier fixture data.

Define simplification criteria by data type:

| Input Type | Common Metric |
|---|---|
| List | Element count, then complexity of individual elements. |
| String | Length, character class count, and character complexity. |
| Number | Distance to simple values or relevant boundaries. |
| Tree | Node count, depth, and payload complexity. |
| Object | Count of non-default fields and value complexity. |
| Command sequence | Command count, object count, and parameter complexity. |
| Concurrent schedule | Process count, step count, and required interleavings. |

No single metric fits every domain. A helpful counterexample should be small along criteria tied to the root cause while preserving enough context to reproduce.

### 9.2. Why a shrinker can stop early

- Evaluation budget or time limit reached.
- Smaller candidates were not proposed by the shrink strategy.
- The failure disappears upon further simplification attempts.
- Candidates were rejected for violating constraints.
- Failure is flaky, so a candidate passes sometimes and fails other times.
- Multiple local minima exist and the shrinker found one branch first.
- Environment or state setup is too expensive.

When shrinking stops, report the result as a counterexample shrunk under the current strategy and limits. Do not claim it is the globally minimal counterexample.

## 10. Flaky failures and reproducibility

Shrinking must rerun the property many times. If the same input passes sometimes and fails other times, the shrinker struggles to tell whether a candidate actually preserves the bug.

Common causes:

- Shared data across tests.
- Test-order dependencies.
- Changing system clock or timezone.
- Uncontrolled randomness.
- Unstable external services.
- Race conditions or varying concurrency schedules.
- Timeouts sensitive to machine load.
- Incomplete cleanup between runs.

### 10.1. Define a stable failure predicate

Specify what counts as the same failure. Examples:
- Boolean property returns `False`.
- A specific invariant is violated.
- A defined error code or exception type occurs.
- A duplicate record is created.
- A forbidden final state is reached.

If a candidate causes a different failure, do not automatically treat it as a better counterexample for the defect under investigation. Saving a failure signature or assertion ID helps distinguish them.

### 10.2. Controlling randomness and seeds

Save the seed or reproduction data provided by the tool. Seeds regenerate the initial data stream in compatible environments, yet do not guarantee reproducing bugs dependent on wall-clock time, external services, or concurrency.

When reproducing:
- Use the same code and library versions.
- Use the same generator and shrinker configuration.
- Set up the same initial data.
- Control clock, timezone, and locale if influential.
- Mock dependent services when needed.
- Note explicitly if the failure reproduces intermittently.

### 10.3. Distinguishing product bugs from environment failures

If a candidate fails merely because the database was unavailable or the test server was overloaded, shrinking can steer the team toward an irrelevant counterexample. Triage environment issues separately, resolve or isolate the cause, and rerun PBT before concluding.

## 11. Designing custom shrinkers

PBT libraries typically include built-in shrinking strategies for common types. When data types are specialized or carry business constraints, custom shrinkers may be needed.

A custom shrinker should yield candidates that are:
- Simpler under the chosen metric.
- Valid within the domain under test.
- Likely to preserve the failure condition.
- Tried in a sensible priority order.
- Reproducible and repeatedly testable.

### 11.1. Design principles

1. Define an input complexity metric.
2. Define reductions that decrease that metric.
3. Ensure candidates preserve required constraints.
4. Avoid generating duplicate candidates.
5. Prioritize reductions likely to clarify root cause.
6. Test the shrinker on passing and failing inputs.
7. Monitor evaluation counts and execution time.

### 11.2. Example: shrinking a date interval

Suppose inputs have `start` and `end` with `end` required after `start`. The property tests a non-negative duration calculation function.

A naive shrinker reducing each field independently might place `end` before `start`. A relation-aware shrinker should:
- Shrink the gap between the two timestamps.
- Shift both timestamps together toward a baseline date.
- Keep `end` after `start`.
- Try the shortest interval that still fails the property.

If a bug triggers only when the interval crosses a daylight saving time boundary, the shrinker needs to preserve timezone and related date relationships. Stripping timezone could stop the candidate from reproducing the original bug.

### 11.3. Avoiding shrinkers overfitted to one bug

If a shrinker produces only one known counterexample shape, it may fail to help on other bugs. Design generic reductions based on data structure and keep business rules in the generator/model layer.

For new data types, write tests for the shrinker itself: are candidates genuinely simpler, do they stay valid, and can it shrink diverse inputs?

## 12. Workflow for investigating counterexamples after shrinking

A small counterexample still needs analysis and conversion into corrective action.

### Step 1: Save counterexample and context

Record initial input, final input, seed, code revision, environment, generator/shrinker settings, and failure signature.

### Step 2: Reproduce independently

Rerun the test using the final counterexample in a stable environment. Confirm the defect still occurs and the failure matches the one under investigation.

### Step 3: Identify the violated rule

Cross-check actual output against the property, invariant, API contract, or business rule. Identify the minimal condition producing the discrepancy.

### Step 4: Analyze the shrink trace

Inspect which components were dropped and which values were simplified. This clarifies whether the bug depends on:
- Element count.
- Specific values.
- Ordering.
- Cross-field relationships.
- A particular operation or event.
- A data or time boundary.

### Step 5: Determine root cause

Distinguish defects in algorithms, data processing, state, synchronization, fixtures, generators, or properties. Properties themselves can be buggy or missing preconditions; verify the contract before changing code.

### Step 6: Create a regression test

Convert the final counterexample into a fixed test with a behavior-descriptive name. Keep the property-based test to continue exploring other inputs. The regression test guards the known bug; PBT continues searching for unknown cases.

### Step 7: Rerun after fixing

Run the regression test, property-based test, and related suites. Verify the old bug does not recur and the fix does not break other properties.

### Step 8: Record traceability

Link property, counterexample, defect, code change, and regression test. If the property changed, record the reason and business owner confirmation.

## 13. Second example: shrinking an order creation sequence

Suppose an e-commerce system has the property:

**After the same order-creation request is resent with the same idempotency key, the system creates only one order and reserves inventory once.**

A stateful test might generate the operation sequence:
- Create cart.
- Submit order creation request.
- Simulate client-side timeout.
- Resend request with the same key.
- Receive response.
- Query orders and inventory.

If the system creates two orders, the property fails. The shrinker can try dropping unneeded operations while preserving:
- A valid cart.
- Two submissions of the same request and same key.
- The timeout or lost-response condition if that is the trigger.
- Assertions on order count and inventory quantity.

The counterexample may shrink to the sequence:

~~~text
1. SubmitOrder(cart, key=K) -> server creates order O1, client times out.
2. SubmitOrder(cart, key=K) -> server creates order O2.
3. QueryOrders(key=K) -> 2 orders exist.
~~~

The expected result per the property is that only one order is created. Shrinking must not drop the second submission, because that operation is required to reproduce the bug. Nor should it change the key on the second submission, because the test would then be testing a different business scenario.

This example illustrates that shrinkers must preserve failure-relevant conditions, not merely minimize operation count. A three-step counterexample is more useful than a shorter sequence that no longer models timeout and same-key retry.

## 14. Common mistakes when using shrinking

- **Slicing data once manually:** candidates may no longer trigger the failure. Re-run the property on every candidate.
- **Accepting any failure type:** the shrinker may drift from a business defect into a fixture or environment error. Define a failure predicate and failure signature.
- **Breaking constraints:** candidates become invalid data and only trigger validation errors. Use relation-aware generators or shrinkers.
- **Treating the final counterexample as globally minimal:** shrinkers usually minimize only relative to their reductions and limits. Describe minimality accurately.
- **Shrinking values only, not structure:** lists, trees, or sequences remain oversized. Prioritize removing unneeded components.
- **Shrinking structure only, not values:** counterexamples still contain unreadable numbers or strings. Add per-value simplifications.
- **Shrinking coupled fields independently:** dependent fields become contradictory. Shrink in groups or along relations.
- **Not resetting state between attempts:** one candidate is polluted by the previous run. Reset fixtures for each evaluation.
- **Not controlling randomness:** bugs cannot be reproduced or failures shift across runs. Save seeds and configs.
- **Disabling PBT after adding a regression test:** known bugs are guarded while new bugs go unexplored. Keep both regression tests and property tests.
- **Using overly slow shrinkers:** too many candidates inflate investigation time. Deduplicate candidates, prioritize valuable reductions, and cap budgets deliberately.
- **Editing the property to pass without confirming rules:** may mask a product bug with a wrong property. Check contracts and business owners.

## 15. Pre-handoff counterexample checklist

Before reporting a bug discovered via PBT and shrinking, confirm:

- The property describes a grounded rule or invariant.
- The generator creates data belonging to the domain under test.
- The initial counterexample is saved.
- The failure predicate is clearly defined.
- The shrinker re-checks the property on each candidate.
- Reductions preserve necessary constraints.
- The final counterexample still reproduces the same defect under investigation.
- Minimality level is described accurately per the shrink strategy.
- Seeds, versions, configs, and environment are saved.
- Fixtures and state are reset between attempts.
- The shrink trace or key reduction steps can be reviewed.
- Expected result and actual result are clearly recorded.
- A regression test is created for the confirmed counterexample.
- The property-based test remains active for further exploration.
- The defect links to the property, counterexample, and execution evidence.

## 16. Practical principles

Treat shrinking as the step that turns a confusing failure into an analyzable counterexample. Start with a property that has a clear expected result, a domain-valid generator, and reproducible data. When a property fails, define the failure to preserve, then try simplifying structure and values through suitable reductions. Every candidate must be re-evaluated under controlled conditions and must still exhibit the discrepancy under investigation.

A small counterexample is valuable when it remains valid for the test objective, reproduces the bug, and retains only necessary factors. Do not equate a shrunk counterexample with the globally smallest solution. By saving seeds, shrink traces, expected results, and regression tests, teams can turn PBT's exploratory findings into reproducible, long-lived evidence.
