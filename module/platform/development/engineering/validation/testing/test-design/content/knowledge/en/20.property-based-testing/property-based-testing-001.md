# Property-based testing and how it differs from fixed-input examples

When testing a feature, the familiar approach is to choose a few specific inputs, run the program, and compare the result against a pre-written expected result. This approach is useful when the team knows the exact important scenarios to verify. However, a few fixed examples can miss many other values in the same data domain, especially when inputs have complex structures or multiple interacting fields.

**Property-based testing (PBT)** verifies a general rule of the system across many automatically generated inputs. Instead of only asking "for this input, is the result correct?", PBT asks "for inputs belonging to the defined domain, what property must always hold?". The test suite generates many cases, runs the program, evaluates the property, and typically shrinks the input when a failure is found to produce an understandable counterexample.

PBT aligns with the goal of test design: turning requirements and business rules into test cases with clear inputs, expected results, and traceability. This technique helps broaden data coverage, discover unexpected combinations, and check business invariants. It does not completely replace example-based testing; the two approaches complement each other and should be chosen based on objectives, oracles, and risks.

## 1. What is example-based testing?

Example-based testing predefines a set of specific inputs and their corresponding expected results. Each test case typically includes preconditions, data, execution steps, and an expected result.

For example, testing an addition function:

~~~python
def test_add_two_numbers():
    assert add(2, 3) == 5
~~~

This test verifies a clear example: adding 2 and 3 must yield 5. It is easy to read, easy to diagnose, and has a concrete result.

For a shipping fee calculation feature, example-based tests might include:

| Test ID | Delivery Area | Order Value | Expected |
|---|---|---:|---:|
| TC-SHIP-001 | Inner city | 500,000 VND | 20,000 VND |
| TC-SHIP-002 | Suburban | 500,000 VND | 35,000 VND |
| TC-SHIP-003 | Inner city | 1,000,000 VND | 0 VND under free-shipping policy |

These tests are useful because each case represents a known rule or scenario.

### Strengths of fixed examples

- Concrete expected results that are easy to review and approve.
- Each test can be linked to a requirement or business rule.
- Easy to reproduce because the data is predetermined.
- Suitable for acceptance criteria, known defects, and critical business cases.
- Easy to explain to non-technical stakeholders.

### Limitations of fixed examples

- The test suite only checks the inputs that were chosen.
- Authors may miss rare values, unusual combinations, or near-boundary data.
- When the input domain is large, many tests must be written and maintained to cover diversity.
- Some defects only appear with data structures or event sequences that the team did not anticipate.

For example, testing the addition of 2 and 3 does not prove the addition function works for negative numbers, very large numbers, decimals, or other data types. If a function has a wide domain, either many examples or a way to check general rules is needed.

## 2. What is property-based testing?

PBT checks one or more **properties** expected to hold for all inputs belonging to a defined domain. The testing library generates data to exercise the property many times.

A property typically has:

- **Input domain:** the values or states allowed to be generated.
- **Action:** the function or workflow executed on the input.
- **Assertion to hold:** the relation or invariant used to evaluate the result.
- **Applicability conditions:** the assumptions, preconditions, or domain constraints.

Example with integer addition:

~~~python
@given(integers(), integers())
def test_addition_is_commutative(a, b):
    assert add(a, b) == add(b, a)
~~~

The property here is commutativity: swapping the order of two operands does not change the result. The generator can try many different pairs of values instead of only the pair 2 and 3.

PBT does not mean generating every possible input. Practical data domains are often infinite. The tool selects a sample set according to the generation strategy, run count limit, and configured settings. Therefore, the result provides stronger evidence over the explored set of inputs, but does not automatically constitute a mathematical proof that the property holds for the entire domain.

### 2.1. How a property differs from a single expected value

Fixed example:

~~~python
assert normalize_phone("0901234567") == "+84901234567"
~~~

A general property might be:

~~~python
@given(valid_local_phone_numbers())
def test_normalization_is_idempotent(phone):
    normalized = normalize_phone(phone)
    assert normalize_phone(normalized) == normalized
~~~

The idempotence property states that normalizing an already normalized value again does not change the result. It checks a broader rule than a single specific input/output pair.

A property is only valid when preconditions hold. The generator must produce phone numbers belonging to the set of formats the system commits to supporting; if it generates arbitrary random strings, the test may fail due to out-of-domain data rather than a wrong property.

## 3. Differences between PBT and example-based testing

| Criterion | Example-based testing | Property-based testing |
|---|---|---|
| Specification style | Specific inputs and specific results | A general rule that must hold across a domain |
| Data | Chosen by the author | Generator produces many cases |
| Expected result | Usually a concrete value or state | Predicate, invariant, or relation that must hold |
| Scope | The defined examples | Many values generated within the domain |
| Reproducibility | Usually easy because inputs are fixed | Requires seed, shrunk data, and generation configuration |
| Diagnosis | Usually points directly to the failing case | May require shrinking to find a small counterexample |
| Best fit | Specific rules, acceptance, defect regression | Invariants, general relations, data structures, and many combinations |
| Main risk | Missing unchosen values | Wrong property, domain-skewed generator, or weak oracle |

The two approaches are not opposites. A good test suite often uses fixed examples for critical business cases and PBT to explore many inputs within the same domain.

### When should you choose fixed examples?

- The expected result is known and needs explicit approval.
- An acceptance criterion requires one exact specific behavior.
- A production defect has already been reproduced with a minimal input.
- The test needs to illustrate a rule for readers.
- Behavior depends on external data that is not easy to generate or simulate.

### When does PBT have an advantage?

- The input domain is large or hard to enumerate exhaustively.
- There are clear invariants or mathematical relations.
- Data has nested structures, many fields, or multiple states.
- Many combinations could trigger unexpected defects.
- You want to find counterexamples the author has not thought of.
- You can build a valid generator and a reliable oracle.

## 4. Writing good properties before writing generators

PBT quality depends first and foremost on the property. A generator can produce thousands of inputs, but if the property checks the wrong thing or is too weak, the results still have no value.

A good property should:

1. Originate from confirmed requirements, business rules, invariants, or contracts.
2. Describe observable and verifiable behavior.
3. Explicitly state the input domain and preconditions.
4. Not duplicate the implementation logic in a way that causes the same bug to appear in both code and oracle.
5. Be capable of detecting a meaningful class of defects.

### 4.1. Properties from business domain examples

Suppose the system applies discounts:

- Order subtotal is non-negative.
- Discount rate is within the range 0% to 100%.
- Payable amount is non-negative.
- Discount must not exceed subtotal.

Possible properties include:

~~~python
@given(subtotals(), discount_rates())
def test_payable_is_never_negative(subtotal, rate):
    result = calculate_discount(subtotal, rate)
    assert result.payable >= 0

@given(subtotals(), discount_rates())
def test_discount_does_not_exceed_subtotal(subtotal, rate):
    result = calculate_discount(subtotal, rate)
    assert 0 <= result.discount <= subtotal
~~~

The examples above are only sketches. The subtotal and discount rate generators must reflect the currency type, smallest currency unit, valid range, and rounding policy of the product.

### 4.2. Distinguishing properties from input conditions

Avoid writing a property such as "if the input is valid, then the output is valid" without defining what constitutes valid input and valid output.

Specify clearly:

- What inputs are generated?
- What conditions must hold before calling the function?
- What outputs are observed?
- What predicate must hold?
- If the input is invalid, must the system reject or normalize it?

If a test only generates valid data, separate tests or a dedicated negative-class generator are needed for invalid data. Do not filter out all invalid inputs and claim that validation has been tested.

## 5. Building generators and data generation strategies

A generator (strategy) describes how to create input data. It must reflect the business domain, data types, and relevant constraints.

Common generator types:

- Integers, decimals, and value ranges.
- Strings by length or pattern.
- Dates, times, time zones, and date ranges.
- Lists, sets, dictionaries, or nested objects.
- Enums and states.
- Linked records such as customers, orders, and transactions.
- Sequences of events or operations over time.

### 5.1. Generators for the valid domain

For example, order quantity from 1 to 8:

~~~python
@given(quantity=integers(min_value=1, max_value=8))
def test_order_quantity_is_preserved(quantity):
    order = create_order(quantity=quantity)
    assert order.quantity == quantity
~~~

This generator only produces valid values within the quantity domain. It does not test 0, negative values, or values above 8. Those cases require a negative generator or separate boundary tests.

### 5.2. Generators for invalid classes

Invalid input groups can be defined:

- Wrong type.
- Null or missing field.
- Below-domain value.
- Above-domain value.
- Malformed pattern string.
- Invalid cross-field relation.
- State that does not permit the action.

Example:

~~~python
@given(quantity=integers(max_value=0))
def test_order_rejects_non_positive_quantity(quantity):
    result = submit_order(quantity=quantity)
    assert result.is_validation_error
    assert result.order_was_not_created
~~~

For the test to be meaningful, verify that the API actually accepts these values as inputs and that the contract specifies how they are rejected. If data types block the value before reaching the function, place the test at the right data ingestion boundary.

### 5.3. Constrained generators

Many objects are only valid when fields relate to one another. For example:

- `start_date` is less than `end_date`.
- `child_count` does not exceed `party_size`.
- `discount` does not exceed `subtotal`.
- `reserved_quantity` does not exceed `available_stock`.

You can build generators for objects that already satisfy constraints instead of generating every field independently and discarding most cases.

~~~python
@composite
def valid_booking(draw):
    party_size = draw(integers(min_value=1, max_value=8))
    child_count = draw(integers(min_value=0, max_value=party_size))
    return {
        "party_size": party_size,
        "child_count": child_count,
    }
~~~

This generator guarantees that the number of children does not exceed the total party size. To test validation for that relationship, create another generator that intentionally violates the constraint, or mutate a valid object into an invalid one.

### 5.4. Avoiding overly skewed generators

A generator may produce thousands of values that mostly cluster in a low-risk region. For example, generating quantities from 1 to 1,000 while almost never generating 1,000, or generating short strings that never reach the maximum length.

Consider:

- Increasing the likelihood of boundary values.
- Generating both typical values and rare but valid values.
- Including null, empty values, or special characters when they are within scope.
- Inspecting the actual distribution of generated data.
- Using separate generators for classes with distinct behaviors.

PBT does not replace BVA. If a boundary is critical, write a fixed test right at that boundary and complement it with a generator to explore the surrounding region.

## 6. Shrinking: minimizing counterexamples when defects are found

When PBT finds an input that causes a property to fail, the initial input can be very large or complex. **Shrinking** is the process of trying to reduce the complexity or value of an input while keeping the failure, in order to find a smaller counterexample.

For example, a generator creates a list of 200 transactions and the property detects an incorrect balance sum. The shrinker can successively:

- Reduce the number of elements in the list.
- Reduce the amount of each transaction.
- Remove unnecessary attributes.
- Shorten strings or nested structures.
- Move values closer to 0 or a simpler boundary.

The result may shrink from 200 transactions down to two transactions sufficient to reproduce a lost update.

### 6.1. How shrinking helps

- Makes failure conditions easy to understand.
- Makes it easy to turn the counterexample into a fixed regression test.
- Reduces reproduction and investigation time.
- Eliminates irrelevant data.
- Produces concise evidence for defect reports.

Shrinking does not guarantee finding the absolute smallest counterexample. It depends on generator structure, shrinking rules, and whether the property continues to fail after each attempt.

### 6.2. Not every failure shrinks cleanly

For failures dependent on timing, external system state, concurrency, or data created by multiple services, shrinking can remove the triggering condition. For example, deleting an event from a sequence can make a race condition disappear.

In such cases:

- Preserve the necessary event ordering and synchronization constraints.
- Shrink data while preserving the temporal structure.
- Save the initial trace and seed.
- Explicitly document factors that cannot be removed.
- Turn the result into a minimal controlled reproduction scenario.

## 7. Seeds and reproducibility

Many PBT frameworks use a seed or generator state to produce data. When a test fails, sufficient information must be saved to rerun the exact same scenario.

Information that should be saved:

- Property name and test version.
- Seed or counterexample data provided by the framework.
- Run count and data size configuration.
- Generator library version.
- Application version and environment.
- Environment variables or configurations affecting the result.
- Post-shrinking data.

Do not merely record "PBT failed on run 312". Without the seed or counterexample, the team may be unable to reproduce the failure.

### 7.1. Turning a counterexample into a regression test

When PBT finds a defect:

1. Save the seed and shrunk counterexample.
2. Confirm the defect and expected behavior from requirements.
3. Write a fixed test using that exact minimal counterexample.
4. Link the test to the defect, requirement, and related property.
5. Keep the property to continue exploring other cases.

The fixed test guards against the known defect quickly and clearly. The property continues searching for new defects across a broader data domain.

## 8. Common property categories

Not every property is a single expected value. Many properties describe relationships between calls, inputs, or states.

### 8.1. Invariants

An invariant is a condition that must always hold in every valid state or after every operation.

Examples:

- Confirmed seats do not exceed total capacity.
- Account balance is non-negative if business rules forbid negative balances.
- A transaction ID is charged at most once.
- Total allocated amount equals source amount under defined rounding rules.
- A cancelled order cannot transition to delivered if the state model forbids it.

~~~python
@given(valid_booking_requests())
def test_confirmed_capacity_never_exceeds_limit(requests):
    system = create_booking_system(capacity=requests.capacity)
    apply_requests(system, requests.items)
    assert system.confirmed_seats <= system.capacity
~~~

This test needs to accurately model succeeded, rejected, and cancelled requests. If it only checks a single total field while ignoring pending bookings or temporary holds, the invariant may not fully reflect the rules.

### 8.2. Metamorphic properties

Metamorphic testing uses a relationship between the outputs of multiple runs when the input is transformed in a defined way. This technique is useful when it is hard to know the exact output for each individual input.

Examples:

- Sorting a list and then sorting it again does not change the ordered result.
- Normalizing an already normalized value does not change the value.
- Splitting an aggregation into groups and summing the group results must equal the direct sum, under the same rounding rules.
- Adding an element with value 0 to a sum does not change the sum.

~~~python
@given(valid_phone_numbers())
def test_phone_normalization_is_idempotent(phone):
    once = normalize_phone(phone)
    twice = normalize_phone(once)
    assert twice == once
~~~

Metamorphic relations must hold according to business rules. For example, sorting might not preserve order if the system applies priority, pagination, or tie-breakers. Define conditions and scope before using a property.

### 8.3. Round-trip properties

Round-trip properties verify data after encoding then decoding, or writing then reading back.

~~~python
@given(valid_customer_records())
def test_customer_record_round_trip(record):
    encoded = serialize(record)
    decoded = deserialize(encoded)
    assert decoded == record
~~~

In real systems, comparisons may need to ignore auto-generated fields or apply published normalization rules. For example, timestamps may be converted to UTC, strings may be NFC-normalized, and JSON property ordering may be insignificant.

### 8.4. Idempotence properties

An operation is idempotent when repeated execution does not change the business outcome after the first execution, as defined by the contract.

For example, resending the same payment callback with the same idempotency key must not record a second payment.

~~~python
@given(valid_payment_callbacks())
def test_repeated_callback_is_idempotent(callback):
    first = process_callback(callback)
    state_after_first = read_payment_state(callback.transaction_id)
    second = process_callback(callback)
    state_after_second = read_payment_state(callback.transaction_id)
    assert state_after_second == state_after_first
    assert payment_effect_count(callback.transaction_id) == 1
~~~

If the contract allows the second response to differ from the first, the property should check state and business side effects rather than requiring two identical responses.

### 8.5. Monotonicity properties

An output may be required to increase or not decrease as an input increases, within a fixed domain and fixed conditions.

For example, the pre-discount subtotal does not decrease when product quantity increases, assuming a fixed unit price and no tiered discounts.

~~~python
@given(
    quantity=integers(min_value=1, max_value=99),
    extra=integers(min_value=0, max_value=99),
)
def test_subtotal_is_monotonic(quantity, extra):
    first = subtotal(unit_price=1000, quantity=quantity)
    second = subtotal(unit_price=1000, quantity=quantity + extra)
    assert second >= first
~~~

If there is a quantity limit, constrain the generator so it does not exceed the domain. If pricing is tiered or promotional, update the property to match the actual rules.

### 8.6. Commutativity and associativity

Some operations have commutative or associative properties:

- Commutativity: swapping the order of two inputs does not change the result.
- Associativity: grouping operations differently does not change the result.

These properties are useful for addition, set union, or certain aggregations. They do not hold for all business logic. For example, applying a discount before tax versus after tax may produce different results; processing order must follow financial rules.

## 9. Stateful property-based testing

Some bugs only emerge after a sequence of actions and cannot be tested by calling a single standalone function. Stateful PBT generates sequences of operations over a state model and compares system behavior against a reference model.

Shopping cart example:

- Add item.
- Change quantity.
- Remove item.
- Apply coupon.
- Remove coupon.
- Checkout.

A simple model can track expected quantities and totals. The generator produces operation sequences; after each operation, the test compares the real system against the model.

~~~python
class CartModel:
    def __init__(self):
        self.items = {}

    def add(self, sku, quantity):
        self.items[sku] = self.items.get(sku, 0) + quantity

    def remove(self, sku):
        self.items.pop(sku, None)

    def total_quantity(self):
        return sum(self.items.values())
~~~

This model only illustrates quantities and does not yet model pricing, inventory, discounts, or payment status. In real tests, the model must be accurate enough for the rules under test and should not copy the system's implementation verbatim.

### 9.1. Choosing commands and preconditions

For each command, define:

- When is the command allowed to run?
- How are inputs generated?
- How does the model state change?
- Which API or interface is called on the system under test?
- After the command, what properties must hold?

For example, `remove item` may be called when the SKU exists or does not exist. The two cases may have different behaviors. The generator should cover both if specified by the contract.

### 9.2. Comparing the model with the real system

The model serves as a reference oracle. After each command, the test can compare:

- Item quantities.
- Total amount.
- Cart status.
- Applied discount code.
- Created records or events.

The model does not always need to know every system detail. Choose a small, clear scope with confirmed rules. If the model uses the same buggy algorithm as the implementation, both sides may be wrong in the same way while the test still passes.

### 9.3. Shrinking operation sequences

When a failure happens after 30 commands, a stateful shrinker can try removing commands or simplifying parameters while keeping the failure. The counterexample might become:

1. Add SKU A with quantity 1.
2. Apply discount code X.
3. Remove SKU A.
4. Verify the cart no longer applies the discount.

A shorter sequence clearly reveals stale state that was not refreshed after item removal.

## 10. Oracles when the exact result is unknown

A challenge in PBT is that many inputs are generated automatically, so the author cannot prepare exact outputs in advance for every single case. Properties solve this by verifying relations or invariants rather than constants.

Usable oracles include:

- Confirmed invariants.
- Metamorphic relations.
- Independent reference models.
- Round-trip or serialization contracts.
- Database data invariants.
- Relationships between two independent versions or calculation methods.
- External service contracts in a sandbox environment.

### 10.1. Avoiding weak oracles

A property like "the result is not null" is usually too weak. A function can return a non-null object where every field is wrong.

A property like "the function does not throw exceptions for any input" is also incorrect if the domain includes invalid inputs that must be rejected. You must define which inputs are accepted and which exceptions or errors are expected.

### 10.2. Avoiding oracles that duplicate the implementation

If a test computes the expected result by calling the production function itself or copying the exact algorithm, defects can appear in both places.

Use:

- An independently confirmed formula.
- A simple model derived from business rules.
- Another reference library when appropriate.
- An invariant independent of the specific algorithm.
- Several fixed examples calculated and reviewed independently.

For instance, in billing calculations, you can check invariants that discount does not exceed subtotal and payable equals subtotal minus discount in the smallest currency unit, while keeping several fixed tests for rounding rules.

## 11. Combining PBT with equivalence partitioning and boundary value analysis

PBT does not automatically know which equivalence classes or boundaries matter. The designer needs to encode domain knowledge into the generator.

One way to combine them:

1. Partition the domain into valid and invalid classes.
2. Identify boundaries and resolution/step size.
3. Create generators for each class or group with distinct behavior.
4. Increase generation probability for near-boundary values if the framework supports it.
5. Keep fixed tests for mandatory boundary points.
6. Write properties for general rules within each class.

Example for quantity from 1 to 99:

| Group | Generated Values | Objective |
|---|---|---|
| Typical values | 2–98 | Explore interior of domain |
| Lower boundary | 1 | Verify minimum valid value |
| Just below boundary | 0 | Verify rejection |
| Upper boundary | 99 | Verify maximum valid value |
| Just above boundary | 100 | Verify rejection |

PBT can generate values across all groups, while fixed tests for 0, 1, 99, and 100 ensure critical boundaries always run, even if generator settings change.

## 12. Combining PBT with decision tables and state transitions

Decision tables describe outcomes by combinations of conditions; state transitions describe behavior by states and events. PBT can generate many condition combinations or event sequences to verify those rules.

### 12.1. Properties for decision tables

Suppose coupon application rules are:

- The code is active.
- The customer is eligible.
- The order meets the minimum threshold.

The property can be: only when all three conditions are true is the code accepted; in all other cases, the code is rejected.

~~~python
@given(
    active=booleans(),
    eligible=booleans(),
    minimum_met=booleans(),
)
def test_coupon_requires_all_conditions(active, eligible, minimum_met):
    result = apply_coupon(active, eligible, minimum_met)
    assert result.accepted == (active and eligible and minimum_met)
~~~

If there is error precedence or multiple side effects, the property needs to check both reason codes and side effects. Only asserting `accepted` can miss cases where the system returns the wrong reason.

### 12.2. Properties for state transitions

For orders, you might define:

- An order can only be shipped when paid and confirmed.
- A cancelled order cannot be shipped.
- Invalid state transitions must be rejected and must not mutate state.

A stateful generator creates event sequences such as `PAY`, `CONFIRM`, `CANCEL`, `SHIP`. After each event, check the state machine invariant and system response.

Do not generate completely arbitrary event sequences and assume all of them must succeed. The generator must produce both valid and invalid events along with their corresponding expected behaviors.

## 13. Property-based testing for APIs and structured data

PBT can test APIs by generating structured payloads:

- JSON objects with required and optional fields.
- Arrays of varying lengths.
- Enums, nulls, and boundary values.
- Relationships between fields.
- Headers, query parameters, or path parameters.

Commonly useful properties:

- Valid payloads are accepted and stored with correct semantics.
- Invalid payloads are rejected according to schema.
- Reading back a created record preserves data per the contract.
- Repeated requests behave idempotently if the API commits to it.
- An actor cannot access resources outside their scope.
- Changing JSON property order does not change payload semantics.

### 13.1. Schema validation does not replace business rules

A payload can satisfy the schema yet violate business rules. For example, `start_date` and `end_date` are both valid date strings, but the end date precedes the start date.

Have properties for:

- Schema and data types.
- Per-field domains.
- Cross-field constraints.
- Permissions and data scope.
- State and side effects.

Do not merge all errors into a single property if expected errors differ or require separate traceability.

## 14. Controlling generated data and execution cost

PBT can generate a very large number of cases. Run count alone does not determine quality; you must balance exploration scope, execution time, and reproducibility.

Factors to control:

- Number of examples or iterations.
- Nesting depth of structures.
- List or string sizes.
- Value distributions and weights.
- Timeout per run.
- Resource limits.
- Seed and shrinking configuration.
- Handling of exceptions and environment errors.

A property running 100 cases with a good generator and a strong oracle can be more valuable than a property running 10,000 cases where most inputs are meaningless.

### 14.1. Separating fast tests from extended tests

| Group | Suggested Configuration | Objective |
|---|---|---|
| Pull request / fast CI | Fewer iterations, small structures, deterministic seed when needed | Fast and stable feedback |
| Scheduled regression | More iterations, additional data classes and boundaries | Broader exploration |
| Nightly / extended | Large data, stateful sequences, concurrency, or multiple seeds | Find rare and sequence-dependent bugs |
| Defect regression | Fixed minimized counterexample | Protect against known defects on every run |

This is a reference organization. Each project needs to set iteration counts and timeouts based on pipeline time, resources, and risk.

### 14.2. Controlled randomness management

Randomness can make tests hard to reproduce if seeds are not saved. You should:

- Record the seed when a test fails.
- Provide a way to rerun a specific seed.
- Avoid using unstable external data without control.
- Keep shrunk counterexamples in defect reports or regressions.
- Distinguish product bugs from generator, timeout, or environment issues.

Do not pin a single seed for the entire PBT lifecycle, as that reduces exploration capability. You can use a stable seed for certain fast runs while using varying, logged seeds for extended runs.

## 15. Limitations and risks of using PBT

PBT is powerful, but it does not automatically produce good tests. Limitations to be aware of:

- **Wrong property:** a test can pass despite wrong business behavior because the predicate is incorrect.
- **Skewed generator:** data does not represent the real domain or fails to generate critical classes.
- **Weak oracle:** checks only an overly generic condition.
- **Shrinking loses context:** a smaller counterexample no longer represents the actual defect.
- **Hard to reproduce:** missing seed, version, or configuration.
- **High cost:** generating large data, calling many services, or creating many states.
- **External interactions:** payment systems, email, or production services are unsuitable for receiving uncontrolled random data.
- **Does not replace business review:** a generator does not decide on its own which rules are correct.

### 15.1. Never use PBT to send random data to production

Property tests should run in test environments, sandboxes, or isolated systems with mocked/simulated data. Never send random requests to production without explicit processes and controls. Generated data can create transactions, send notifications, consume resources, or mutate real state.

### 15.2. Do not confuse run count with coverage

Running many iterations does not prove every equivalence class or boundary was tested. Track:

- Which data classes appeared.
- Which boundaries were hit.
- Which branches or states were triggered.
- The proportion of data discarded by preconditions.
- Which combinations or commands were generated.
- Which properties still lack a sufficiently strong oracle.

PBT coverage should be evaluated by domain and rule coverage, not just sample count.

## 16. From property failure to fixed regression test

When a property fails, turn the result into manageable evidence.

Workflow:

1. Record the property ID, seed, version, and configuration.
2. Retrieve the post-shrinking counterexample.
3. Reproduce the failure independently of the initial run.
4. Confirm expected behavior from requirements or contracts.
5. File a defect if the behavior violates a rule.
6. Write a fixed test with the minimal counterexample.
7. Link the fixed test to the property and defect.
8. Keep the property in the suite to continue exploring other inputs.

For example, PBT detects a fee calculation function returning a negative number when `subtotal` is very small and the discount rate is high. After shrinking, the counterexample is:

~~~text
subtotal = 1 smallest currency unit
discount_rate = 100%
~~~

If policy allows a 100% discount, `payable` must equal 0 and never be negative. You can create a fixed test:

~~~python
def test_full_discount_never_creates_negative_payable():
    result = calculate_payable(subtotal=1, discount_rate=100)
    assert result.payable == 0
~~~

The general property continues testing many `subtotal` and `discount_rate` values across the domain.

## 17. Traceable property specification template

Before implementing in a framework, describe the property in testing language:

| Field | Content |
|---|---|
| Property ID | Unique identifier of the property |
| Requirement / Rule | Source requirement or rule |
| Business invariant | Condition that must always hold |
| Input domain | Domain and data types |
| Preconditions | Constraints before execution |
| Generator | How data or action sequences are generated |
| Action | Function, API, or workflow invoked |
| Oracle | Predicate or relation used for evaluation |
| Shrinking | How to shrink or conditions to preserve |
| Reproducibility | Seed, counterexample, and configuration |
| Risk | Risk level and rationale |
| Regression link | Related fixed test or defect |

Example:

| Attribute | Value |
|---|---|
| Property ID | PROP-ORDER-QTY-001 |
| Requirement | REQ-ORDER-QTY-01 |
| Invariant | Confirmed order quantity is in domain 1–8 |
| Input domain | Integer from 1 to 8 |
| Generator | Generate quantity within domain; product Active with sufficient stock |
| Action | Create order |
| Oracle | Order is created with exact input quantity |
| Shrinking | Reduce quantity toward smaller value that still reproduces defect |
| Risk | Wrong quantity may affect inventory and billing |
| Regression link | Fixed test for defect if PBT finds a counterexample |

## 18. Complete example: properties for a shopping cart

Suppose business rules state:

- Each SKU has a non-negative unit price.
- Quantity of each SKU is a positive integer.
- Pre-discount subtotal equals the sum of line amounts.
- Removing an SKU from the cart means that SKU no longer contributes to the subtotal.
- Applying the same discount code twice must not double the discount if the contract specifies an idempotent operation.

### 18.1. Testable properties

| Property | Statement |
|---|---|
| PROP-CART-001 | Pre-discount subtotal equals sum of lines |
| PROP-CART-002 | Removing an SKU removes that SKU from the cart |
| PROP-CART-003 | Quantity of each line is always a positive integer |
| PROP-CART-004 | Subtotal value is non-negative |
| PROP-CART-005 | Reapplying the same code does not double the discount if contract specifies idempotence |
| PROP-CART-006 | Serialize then deserialize preserves cart semantics |

### 18.2. Example subtotal property

~~~python
@given(cart=valid_carts())
def test_cart_subtotal_equals_sum_of_lines(cart):
    expected = sum(
        item.unit_price * item.quantity
        for item in cart.items
    )
    actual = calculate_subtotal(cart)
    assert actual == expected
~~~

To keep the oracle independent, `calculate_subtotal` in the test should not call the same production helper used to compute each line. Verify the smallest currency unit and any rounding rules.

### 18.3. Example SKU removal property

~~~python
@given(cart=non_empty_carts(), sku=existing_skus())
def test_removed_sku_does_not_contribute(cart, sku):
    updated = remove_item(cart, sku)
    assert sku not in updated.items
    assert updated.subtotal == sum(
        item.unit_price * item.quantity
        for item in updated.items.values()
    )
~~~

The generator must ensure the SKU belongs to the cart. If you want to test removing a non-existent SKU, create a separate property with its corresponding expected result.

## 19. Combining fixed examples and properties in a test strategy

A balanced test suite can be organized as follows:

| Test Type | Role | Example |
|---|---|---|
| Example-based | Protect specific scenarios and expected results | 2-item order with total 200,000 VND |
| Boundary tests | Protect critical transition points | Quantity 0, 1, 8, 9 |
| Property-based | Explore many values and verify invariants | Cart subtotal equals sum of lines |
| Stateful property | Verify operation sequences and state | Add, remove, apply code, remove code |
| Regression example | Protect discovered counterexamples | Minimal input causing negative payable |
| Exploratory testing | Uncover new risks and hypotheses | Try rare flows or unusual interactions |

Not every property needs to be placed in the same pipeline. Categorize them by execution time, stability, and risk.

### 19.1. One example can support multiple objectives

A counterexample discovered by PBT can be preserved as a regression example while also serving as a basis to improve the generator or property. That does not create two duplicate tests provided:

- The regression example checks the specific defect quickly.
- The property checks the general rule over a wide domain.

If both merely execute the exact same input and assertion, review the incremental value of the test.

## 20. Common mistakes

- **Writing overly generic properties:** only checking that the result is non-null or raises no exception.
- **Generator does not reflect domain:** generating meaningless data or missing important classes.
- **Generating only valid data:** failing to test validation and rejection of invalid data.
- **Ignoring boundaries:** random values rarely hit exact limits.
- **Property duplicates implementation:** oracle and code share the same bug.
- **Not recording seeds:** failing runs cannot be reproduced.
- **Discarding counterexamples after fixing:** losing evidence for known regressions.
- **Trusting shrinking blindly:** a small counterexample may lose defect context.
- **Using non-independent models:** reference model may repeat production bugs.
- **Generating unconstrained state sequences:** test fails due to out-of-scope invalid commands.
- **Running too many iterations without measuring coverage:** increases execution time without increasing exploratory value.
- **Using random data against production:** can create real transactions or side effects.
- **Replacing all fixed examples with PBT:** loses important, readable acceptance cases and regressions.

## 21. Property-based test design checklist

| Group | Review Question |
|---|---|
| Requirement | Does the property originate from a confirmed requirement or rule? |
| Domain | Are data types, valid domain, and applicability conditions clear? |
| Generator | Does the generator produce representative data for each key class? |
| Constraints | Are cross-field relationships and valid states modeled? |
| Negative data | Is there a separate generator or test for invalid inputs? |
| Boundaries | Are values just below, at, and above boundaries guaranteed to appear? |
| Property | Is the predicate strong enough to detect meaningful bugs? |
| Oracle | Is it independent of implementation and grounded in the contract? |
| Shrinking | Can counterexamples be shrunk while preserving failure conditions? |
| Seed | Can seeds or counterexamples be saved and replayed? |
| Stateful | Are commands, preconditions, and model state clear? |
| Metamorphic | Do relations across runs match business rules? |
| Side effects | Do tests run in an isolated environment with controlled side effects? |
| Cost | Are iteration counts, data sizes, and timeouts appropriate? |
| Regression | Do confirmed counterexamples have fixed tests and defect links? |
| Traceability | Are Property ID, requirement, risk, and test runs linked? |

## 22. Practical workflow

When applying property-based testing to a feature:

1. Identify the requirement, business rule, or invariant to verify.
2. Write the property in clear language before choosing a framework.
3. Define the input domain, valid classes, invalid classes, and constraints.
4. Build a generator representative of the domain, paying attention to boundaries and rare data.
5. Choose an independent oracle such as an invariant, metamorphic relation, or reference model.
6. Add fixed examples for acceptance cases and mandatory boundaries.
7. Run the property with appropriate iteration counts and data sizes.
8. On failure, save the seed, counterexample, version, and configuration.
9. Use shrinking to minimize the scenario while preserving the triggering condition.
10. Verify the bug against requirements and create a fixed regression test.
11. Keep the property in the suite to continue exploring other inputs.
12. Measure coverage by class, boundary, state, and property; adjust generators as needed.
13. Place tests into CI, scheduled regression, or extended suites based on cost and risk.
14. Review properties, generators, and oracles whenever business rules change.

Property-based testing expands exploratory capability by verifying general rules across many automatically generated inputs. Example-based testing remains necessary to protect acceptance cases, boundaries, and known defects. When combining domain-accurate generators, meaningful properties, controlled shrinking, and seed-based reproducibility, teams can discover new counterexamples, convert them into regression tests, and maintain a test suite with clear inputs, expected results, and traceability.
