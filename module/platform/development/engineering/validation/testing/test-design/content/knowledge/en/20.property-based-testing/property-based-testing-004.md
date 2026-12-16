# Valid data constraints and the risk of filtering out too many samples

## Objectives and scope

Property-Based Testing (PBT) creates many input samples according to a generation strategy, executes the system, and verifies properties that must always hold. Instead of preparing only a few fixed examples, the tester describes the data domain, relationships across fields, and business rules so the tool can generate diverse cases, including combinations hard to invent manually.

A key part of PBT is determining which data is valid for each test objective. Data may need the right type, to fall within value bounds, to satisfy cross-field relations, to reference existing entities, or to obey business state rules. However, if too many filter conditions are applied, the tool may discard most generated samples. When that happens, tests run very slowly, fail to reach enough samples, collapse to a narrow slice of data, or skip the very defect cases the team needs to uncover.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on specifying valid data constraints, distinguishing preconditions from the property under test, choosing appropriate data generation methods, and monitoring sample rejection rates. Testers must ensure every constraint has a clear source and purpose. A condition should filter out a sample only when that sample genuinely lies outside the target testing domain. If the system must accept and reject bad data, that data must be retained in a separate negative testing group.

After this lesson, learners can:

- Explain the role of data domains and constraints in PBT.
- Distinguish valid data, invalid data, and undefined data according to test objectives.
- Classify type, range, relational, business, state, and environment constraints.
- Write verifiable preconditions traceable to requirements.
- Distinguish preconditions, assumptions, generator constraints, and property oracles.
- Choose among constructive generation, dependent generation, and sample filtering.
- Recognize the risks when sample rejection rates become too high.
- Measure acceptance rate, rejection rate, and actual sample distribution.
- Detect conflicting constraints, overly tight constraints, or accidental filtering of important data classes.
- Design generators for both valid domains and invalid input classes.
- Retain boundary values, rare cases, and risky combinations.
- Ensure shrinkers still produce smaller inputs valid for the objective.
- Clearly report scope, limits, and generated data quality.

## 1. Data constraints in property-based testing

PBT starts from a property that must hold across many inputs. The tool generates data to search for a counterexample that violates the property. Result quality depends on three factors:

1. The generator produces data aligned with the objective.
2. The property accurately describes the behavior to verify.
3. The data domain and constraints do not accidentally discard valuable cases.

For example, an order total function accepts a list of items, quantities, unit prices, and discount amounts. The generator must create properly structured data for the function to process. Yet if the generator creates only single-item orders with quantity 1 and discount 0, the test can run thousands of times without exercising key relationships.

### 1.1. Input domain

The input domain is the set of values an input or combination of inputs can take within test scope.

Examples:

- `quantity` is a positive integer.
- `unit_price` is a non-negative monetary amount.
- `currency` belongs to the supported currency list.
- `items` is a list whose element count is within prescribed limits.
- `delivery_date` is no earlier than `order_date`.
- `customer_id` references a valid customer in the fixture.

Domains can be very large or infinite. For integers, the domain may span from 0 to data-type limits. For strings, it may include all Unicode strings meeting length and format rules. PBT does not necessarily exhaust the domain; the generator picks samples according to a defined strategy.

### 1.2. Constraints

A constraint is a condition restricting values or relationships among values. Examples:

- `0 < quantity <= max_quantity`.
- `discount_amount <= subtotal`.
- `start_date <= end_date`.
- If `payment_method` is `WALLET`, then `wallet_account_id` must be non-empty.
- If `account_status` is `LOCKED`, then `login_allowed` must be `false`.
- Sum of line allocations must equal total requested allocation.

A constraint can originate from data types, API contracts, business requirements, data structures, or environment setup conditions.

### 1.3. Valid data depends on the test objective

There is no single valid dataset for every test.

For example, `amount = -1` may be invalid for a successful payment flow, yet it is an indispensable input for verifying the API rejects negative amounts.

Similarly:

- A non-existent `user_id` is invalid when testing successful order creation.
- That same `user_id` is useful when testing error handling for missing references.
- An end date preceding a start date is invalid for a successful booking flow.
- Yet it is a necessary negative case to ensure the system rejects invalid date ranges.

Therefore, define the data domain per objective:

- **Valid generator:** creates data expected to pass normal processing paths.
- **Negative generator:** creates intentionally invalid data to verify validation and rejection.
- **Exploratory generator:** creates broader data, potentially including unclassified states or combinations, to uncover unexpected behavior.

Never use the happy-path filter to strip all negative inputs out of the entire test campaign.

## 2. Classifying data constraints

Classifying constraints clarifies their source, where they apply, and how to test them.

### 2.1. Type and structural constraints

Define data shapes and minimal structure:

- Integers, floats, strings, booleans, enums.
- Arrays or lists.
- Nested objects.
- Required and optional fields.
- Nullability rules.
- Formats for dates/times, identifiers, or monetary amounts.

For example, an order creation request contains `customer_id`, `items`, and `shipping_address`. A valid generator must produce objects matching the schema. A negative generator can drop required fields, send wrong types, or use malformed nesting to test validation.

Do not treat all structural errors as one equivalence class. Missing fields, `null`, empty strings, and type mismatches can trigger distinct handling branches.

### 2.2. Value domain constraints

Domain constraints define bounds or value sets for a field:

- `quantity` from 1 to `max_quantity`.
- `username` length within prescribed limits.
- `percentage` between 0 and 100.
- `status` within a published enum set.
- `file_size` not exceeding limits.

Bounds require exact operators. For example, `0 <= discount <= 100` differs from `0 < discount < 100`. Units must also be explicit: bytes vs. kilobytes, seconds vs. milliseconds, integer percentages vs. decimal fractions.

### 2.3. Cross-field relational constraints

Many bugs emerge only when multiple fields interact:

- `start_date <= end_date`.
- `paid_amount <= order_total`.
- `available_stock >= reserved_stock`.
- `min_price <= max_price`.
- If `has_discount = true`, then `discount_code` must be non-empty.
- If `shipping_method = EXPRESS`, then `destination` must be in a supported area.

Relational constraints are typically where generators filter out too many samples if fields are generated independently before checking relations.

### 2.4. Business constraints

Business constraints express product policies:

- Only Active accounts can log in.
- Only Admins have approval permissions.
- Dispatched orders cannot be cancelled via the standard flow.
- A transaction cannot be captured twice.
- Users may only order quantities within their account tier limits.

Link each constraint to a Requirement ID, Rule ID, or approved decision. Do not infer policy from current implementation behavior without authority.

### 2.5. State and history constraints

In stateful testing, data validity depends on prior state and event sequences.

Examples:

- Refunds are allowed only when the transaction is paid.
- Retries are allowed only when the transaction is in a retryable state.
- An expired session cannot confirm an operation.
- Retry count must match recorded request history.

Stateful generators need an internal state model to generate valid actions for the flow under test. A separate generator can intentionally produce out-of-order actions to test rejection.

### 2.6. Environment and fixture constraints

Some data is valid only when the environment holds corresponding resources:

- `customer_id` must exist in the test database.
- Currency code must be enabled in configuration.
- Referenced files must exist in simulated storage.
- Account must have configured permissions or state.
- External services must be stubbed with defined responses.

These are test setup conditions. Do not equate missing fixtures with business-impossible data. If a case can occur in production but the test environment lacks resources, record it as a setup failure or blocked.

### 2.7. Classification table

| Constraint Type | Example | Traceable Source | Application |
|---|---|---|---|
| Type/structure | `items` is a list | API schema | Schema-driven generator |
| Value range | `quantity` from 1 to 20 | Requirement / contract | Range-bounded generator |
| Relational | `start_date <= end_date` | Business rule | Dependent generation or constraint |
| Business | Only Admin can approve | Access policy | Role-based generator and negative tests |
| State | Only PAID can be refunded | State model | Stateful generator |
| Environment | `customer_id` has fixture | Test setup | Fixture factory / setup |
| Temporal | Request before deadline | SLA / rule | Clock control and time generator |

## 3. Distinguishing precondition, assumption, constraint, and property

These four concepts are related but must not be used interchangeably.

### 3.1. Precondition

A precondition is a condition that must be established before running the test or invoking an operation.

Examples:

- Test database contains the test customer.
- Account is in Active status.
- Test clock is pinned to a fixed timestamp.
- Mock payment service is configured with responses.

Preconditions typically belong to test setup. If setup fails, the test may be blocked; do not treat that as samples filtered out by a constraint.

### 3.2. Assumption

An assumption is a supposition used when designing or interpreting tests that is not yet a confirmed rule.

Examples:

- Assuming the system stores timestamps in UTC.
- Assuming one transaction code belongs to a single order.
- Assuming an external service keeps responses constant within a run.

Assumptions must be explicitly recorded, risk-assessed, and confirmed when necessary. Do not silently turn assumptions into hard constraints, as doing so can falsely narrow the data domain.

### 3.3. Generator constraint

A generator constraint restricts the data produced by a generator for a specific objective.

For example, when testing total calculation for valid orders:

~~~python
quantity = integers(min_value=1, max_value=20)
unit_price = integers(min_value=0, max_value=10_000_000)
~~~

These bounds produce data within the valid domain of the billing calculation flow. To verify the system rejects `quantity` equal to 0 or negative, a separate negative generator is needed.

### 3.4. Property / Oracle

A property is what must hold after executing the system with the generated data. It is the pass/fail criterion.

Examples:

- Total amount is non-negative.
- Saved total quantity equals input total quantity.
- Sorting a list neither drops nor duplicates elements.
- Calling refund twice with the same idempotency key does not create two refunds.
- An unauthorized request does not mutate data state.

Do not set a property identical to a generator constraint just so tests always pass. If the generator guarantees every `quantity` is positive and the property only asserts `quantity > 0`, the test fails to verify how the system processes quantities.

### 3.5. Comparison table

| Concept | Question Answered | Example |
|---|---|---|
| Precondition | What must be prepared before running? | Customer exists in test DB |
| Assumption | What is currently being assumed? | Service clocks are synchronized |
| Generator constraint | What data is the generator allowed to produce? | `quantity` from 1 to 20 |
| Property / Oracle | What outcome must always hold? | Saved total equals independent calculation |

## 4. Building a valid data domain

A well-crafted data domain reflects the contract while preserving enough variation to uncover defects.

### 4.1. Start from authoritative sources

Collect:

- API schemas or type definitions.
- Requirements and acceptance criteria.
- Business rules.
- Database constraints.
- State models.
- Configuration limits.
- External service contracts.

For each constraint, document source, version, scope, and confirmer. If sources conflict, flag for clarification rather than picking whichever condition is convenient.

### 4.2. Decompose the domain into independent dimensions

Example for an order object:

| Field | Representative Domain | Notes |
|---|---|---|
| `quantity` | 1..20 | Valid order-creation flow domain |
| `unit_price` | 0..10,000,000 | Smallest currency unit or VND per contract |
| `currency` | VND, USD | List supported in environment |
| `discount_rate` | 0..100 | Must specify type and precision |
| `shipping_method` | STANDARD, EXPRESS | May depend on region |
| `region` | LOCAL, REMOTE | Affects shipping fee |
| `items` | 1..50 elements | Needs separate tests for empty and over-limit lists |

Values are illustrative. In real projects, use approved domains.

### 4.3. Incorporate relationships into the model

Do not define only per-field ranges. Document relationships:

- `discount_amount <= subtotal`.
- `total = subtotal - discount_amount + shipping_fee`.
- `EXPRESS` is allowed only in supported regions.
- Each `item_id` must be unique within an order if required by contract.
- Total quantity does not exceed quota.

A constraint table can be used:

| Constraint ID | Expression | Type | Source | Objective |
|---|---|---|---|---|
| C-ORD-01 | `quantity >= 1` | Domain | REQ-ORD-01 | Valid order creation flow |
| C-ORD-02 | `discount_amount <= subtotal` | Relational | REQ-PRICE-02 | Pricing calculation |
| C-ORD-03 | `EXPRESS implies region_supported` | Business | REQ-SHIP-04 | Shipping selection |
| C-ORD-04 | `item_id` unique within order | Structural/business | API contract | Order persistence |

### 4.4. Constraints must be exact

Small details can alter the domain:

- Inclusive vs. exclusive: `>=` vs. `>`.
- Explicit `null` vs. omitted field.
- Empty string vs. whitespace-only string.
- Timestamp with timezone vs. timestamp without timezone.
- Monetary scale or rounding rules.
- Empty list may be valid in one API and invalid in another.
- A legacy enum value may be accepted on read but disallowed on creation.

Do not collapse these distinctions if the contract differentiates them.

## 5. Two ways to create data: constructive generation and filtering

There are two common strategies for ensuring generated data satisfies conditions.

### 5.1. Constructive generation

The generator is designed to build valid data from the ground up.

For example, instead of generating `subtotal` and `discount` independently and discarding when `discount > subtotal`, generate `subtotal` first and then generate `discount` in `0..subtotal`.

~~~python
subtotal = integers(min_value=0, max_value=1_000_000)
discount = draw(integers(min_value=0, max_value=subtotal))
net_total = subtotal - discount
~~~

Advantages:

- Valid sample rate is typically high.
- Little wasted generation effort.
- Cross-field relationships are explicit.
- Easy to control data distributions and boundaries.
- Easy to create dependent fixtures.

Disadvantages:

- Generators grow more complex when many cross-constraints exist.
- If generator logic is buggy, it can accidentally exclude an entire important region.
- Risk that the generator repeats the same misunderstanding as the implementation.

Review generators independently of product code and cross-check constraints against requirements.

### 5.2. Generate and filter

The tool generates fields independently, then retains only samples satisfying conditions.

~~~python
@given(
    subtotal=integers(min_value=0, max_value=1_000_000),
    discount=integers(min_value=0, max_value=1_000_000),
)
def test_total(subtotal, discount):
    assume(discount <= subtotal)
    ...
~~~

Advantages:

- Easy to write when conditions are simple.
- Can reuse independent generators.
- Useful when constraints are hard to express directly in the generator.

Disadvantages:

- Many samples are discarded if satisfaction probability is low.
- Test runner may need many attempts to collect enough samples.
- Accepted sample distribution may skew away from the target.
- Rare regions or boundaries may almost never appear.
- When constraints are unsatisfiable, tests may stall with insufficient samples or stop without finding counterexamples.

### 5.3. Choosing strategy by constraint structure

| Situation | Appropriate Strategy |
|---|---|
| One field depends on another | Generate parent field first, dependent field second |
| Simple relation, high acceptance rate | Generate and filter can be used |
| Many cross-relations, low acceptance rate | Constructive generator or solver assistance |
| Database-dependent data | Fixture factory and fixture-based generator |
| State sequences | Stateful/model-based generator |
| Bad inputs to verify rejection | Separate negative generator, do not filter out |
| Unclear constraint | Label `Unknown` and clarify before filtering |

## 6. Risks of filtering out too many samples

Sample filtering can make a test suite look valid while actually checking very little data.

### 6.1. Low acceptance rate

Suppose a generator independently produces two integers `a` and `b` from 1 to 1,000, conditioned on `a < b`. Roughly half of samples are accepted, so the discard rate is manageable.

However, if there are five independent variables and only a narrow region is accepted, valid sample rates can plummet. Example:

- `x` in `1..1,000,000`.
- `y` in `1..1,000,000`.
- `z` in `1..1,000,000`.
- Accept only if `x = y = z`.

Under independent uniform generation, the probability all three match is roughly \(1 / 1{,}000{,}000^2\). Virtually all samples are discarded.

This signals that you should generate one value and derive or assign dependent values instead of generating three independent values and filtering.

### 6.2. Cost to reach desired sample count

Let \(p\) be the probability a sample is accepted. To obtain \(N\) valid samples, the expected number of attempts is approximately:

\[
Attempts \approx \frac{N}{p}
\]

Example:

| Acceptance Rate | Rejection Rate | Expected Attempts for 1,000 Valid Samples |
|---:|---:|---:|
| 100% | 0% | 1,000 |
| 50% | 50% | 2,000 |
| 10% | 90% | 10,000 |
| 1% | 99% | 100,000 |
| 0.1% | 99.9% | 1,000,000 |

This estimate assumes a steady acceptance probability. In practice, it also depends on how the framework generates data, retry limits, distributions, and shrinking strategies.

When \(p\) is very small, tests can slow down, exhaust the generation budget, or fail to reach the required iteration count.

### 6.3. Conflicting constraints

If no sample satisfies the conditions, \(p = 0\). This can happen because:

- Constraints actually contradict each other.
- Field domains were defined incorrectly.
- A boundary value was mistakenly excluded.
- Constraints use mismatched units or types.
- The generator cannot hit the feasible region even though it exists.
- Fixtures fail to meet conditions.

Do not cope by raising iteration limits indefinitely. Verify constraint feasibility using concrete examples, solvers, or constructive generators.

### 6.4. Distribution bias

Even with a high acceptance rate, post-filter samples may fail to represent the domain under test.

For instance, a generator draws numbers uniformly from 0 to 1,000,000, keeping only multiples of 100. Accepted values cover some points but miss properties of primes, odd numbers, near-boundary numbers, or other structured patterns.

Filtering on relational conditions induces a conditional distribution different from the original generator distribution. Measure the post-filter distribution rather than inspecting only the initial generator distribution.

### 6.5. Losing boundary cases

An overly strict constraint can accidentally discard:

- Values equal to `min` or `max`.
- Empty lists when empty is permitted.
- `null` values permitted by contract.
- Amounts equal to exact balance.
- Timestamps right at the deadline.
- Maximum-length strings.
- Rare but supported configuration combinations.

These values carry high risk. Use intentional boundary generation strategies instead of hoping random generation hits them by chance.

### 6.6. Masking validation defects

If a generator produces only valid data, tests may never verify that the system rejects bad inputs. For example, a generator that always makes `quantity >= 1` cannot detect a bug where the API accepts `quantity = 0`.

This is not a flaw in the generator if its goal is testing properties over the valid domain. However, the test suite must have separate negative goals. Never cite valid-domain PBT results as proof that input validation is thorough.

## 7. Measuring filtering rates and sample quality

Observe the generator during execution to verify whether it discards too many samples.

### 7.1. Core metrics

- **Generated attempts:** total samples generated before filtering.
- **Accepted samples:** samples passing constraints and tested.
- **Rejected samples:** discarded samples.
- **Acceptance rate:** accepted / generated attempts.
- **Rejection rate:** rejected / generated attempts.
- **Discard ratio by reason:** discard proportion per constraint.
- **Effective test count:** samples actually used to evaluate the property.
- **Generation time:** time spent creating data.
- **Coverage of value classes:** occurrence rate of target data classes.

Formulas:

\[
AcceptanceRate = \frac{Accepted}{GeneratedAttempts} \times 100\%
\]

\[
RejectionRate = \frac{Rejected}{GeneratedAttempts} \times 100\%
\]

For a completely classified sample set:

\[
AcceptanceRate + RejectionRate = 100\%
\]

If generator errors or unclassified samples occur, report them separately rather than folding them into accepted/rejected counts.

### 7.2. Measuring by rejection reason

Example order generator with constraints:

- C-01: valid `quantity`.
- C-02: `discount` does not exceed `subtotal`.
- C-03: shipping method supported in region.
- C-04: `currency` enabled in environment.

Do not report merely "90% of samples discarded". Identify which constraint discards the most. If C-03 discards most samples, region and shipping method may need dependent generation. If C-04 discards many, environment configuration may be out of sync with the declared domain.

### 7.3. Setting alert thresholds

Projects can define alert thresholds based on generator characteristics. Examples:

- Acceptance rate below 20%: review generator.
- One constraint discards over 80% of samples: inspect relations and distributions.
- Fails to reach required valid samples within attempt budget: mark generator failure.
- An important class fails to appear within prescribed iterations: add intentional generation.

These numbers are illustrative, not universal standards. Thresholds should reflect cost, framework, constraint complexity, and coverage goals.

### 7.4. Do not look only at aggregate rates

A 90% overall acceptance rate can hide the fact that a critical class is always discarded. For example, 90% of accepted samples are Standard orders while zero Gold orders are created. Track:

- Frequency per equivalence class.
- Frequency of boundary values.
- Important parameter combinations.
- States and roles.
- Data sizes.
- Error categories or input kinds.

## 8. Designing generators to reduce filtering while keeping diversity

The goal is not to eliminate every filter. The goal is to build valid data efficiently without losing important regions.

### 8.1. Generating dependent fields in order

If B depends on A, generate A first and then generate B within its valid domain.

Example:

~~~python
subtotal = draw(integers(min_value=0, max_value=1_000_000))
discount = draw(integers(min_value=0, max_value=subtotal))
shipping_fee = draw(integers(min_value=0, max_value=100_000))
total = subtotal - discount + shipping_fee
~~~

This generator establishes `discount <= subtotal` from the start. If `total` is under test, let the system compute `total` during the test and compare against an independent oracle; do not merely compare the generator's computed `total` against itself.

### 8.2. Using composite generators

A composite generator constructs a complete object from smaller generators:

- Generate customer.
- Generate address in a supported region.
- Generate item list.
- Generate compatible shipping method.
- Combine into a valid order.

Splitting into small generators aids reuse and isolated testing. Still, avoid coupling generators too tightly to internal implementation structure.

### 8.3. Generating from known valid domains

You can start with an approved valid fixture and vary one dimension at a time:

- Vary `quantity`.
- Vary `unit_price`.
- Vary item count.
- Vary `currency`.
- Vary region.
- Vary account type.

This helps when domains have complex multi-field relations. Ensure the initial fixture does not remain the only case ever tested.

### 8.4. Generating by equivalence class and boundary

Rather than purely random generation, partition into classes:

- Minimum quantity.
- Typical quantity.
- Maximum quantity.
- Below-boundary value.
- At-boundary value.
- Default value.
- Rare or special value.

Weighted generation can increase odds for high-risk classes. Document weights so distributions are understood.

### 8.5. Conditional generation

When one parameter determines another parameter's domain, use conditional generator branches.

Examples:

- If `payment_method` is `CARD`, generate a valid `card_token`.
- If `payment_method` is `WALLET`, generate `wallet_id`.
- If `shipping_method` is `EXPRESS`, generate an address in a supported region.
- If `account_status` is `LOCKED`, do not generate a valid login session for the success flow.

However, if the goal is checking rejection of invalid combinations, build a negative generator that intentionally combines `EXPRESS` with an unsupported region or missing token.

### 8.6. Solver-assisted generation

When constraints are complex, SAT/SMT or constraint solvers can find solutions. Workflow:

1. Describe each variable's domain.
2. Describe relations and business conditions.
3. Verify constraints are satisfiable.
4. Ask solver for solutions.
5. Validate solutions against schemas and real fixtures.
6. Collect diverse solutions.
7. Supplement with boundaries and special classes.

A solver finding one solution does not mean the domain is well explored. Pulling only identical or nearly identical solutions still leaves PBT lacking diversity.

## 9. Retaining critical data classes

Generators need intentional distribution. Randomness does not equate to good coverage.

### 9.1. Boundary values

For domain `[min, max]`, consider:

- `min`.
- `min + 1`.
- Typical value.
- `max - 1`.
- `max`.
- Out-of-domain: `min - 1` and `max + 1` for negative tests.

If the valid generator produces only `[min, max]`, negative tests need a separate generator for out-of-domain values.

### 9.2. Special values

Depending on data type, consider:

- `0` and `-0`.
- Negative numbers.
- Very large numbers.
- `NaN` or `Infinity` if types and contracts allow them.
- `null`.
- Empty string.
- Whitespace-only string.
- Combining Unicode.
- Control characters.
- Empty list.
- Duplicate elements.
- Timestamps on timezone boundaries.
- Leap days.
- Exact deadline values.

Not all special values are valid. The key is identifying which belong to the valid domain and which must be rejected by the system.

### 9.3. Size distributions

For lists or nested structures, generate:

- Empty if permitted.
- Single element.
- Two elements.
- Typical size.
- Near-limit size.
- Maximum size.
- Over-limit for negative tests.

If generators pick only small lists, performance bugs, indexing bugs, or last-element bugs can be missed.

### 9.4. Rare combinations

Some rare yet critical combinations:

- Admin role with locked account.
- Zero unit price with maximum discount.
- Payment succeeding right at timeout.
- Max-size list containing one duplicate element.
- Border zone of a delivery region.
- Locale with multi-byte Unicode characters.

Increase weights or create specialized generators for these combinations.

## 10. Separating valid-domain and invalid-domain testing

A complete PBT strategy requires both groups.

### 10.1. Generators for valid flows

Valid generators create contract-compliant data to test business properties:

- Accurate total calculation.
- Element preservation after sorting.
- Pagination drops no records.
- Idempotent retries.
- State transitions follow permitted rules only.
- Serialize then deserialize loses no contract-defined data.

### 10.2. Generators for invalid inputs

Negative generators create one or more intentional violations:

- Missing required fields.
- Wrong types.
- Out-of-bounds values.
- Conflicting field relations.
- Non-existent references.
- State forbidding the operation.
- Insufficient permissions.
- Invalid token or signature.

Expected results must be defined: reject, return specific error, keep data unchanged, log, or route to exception handling.

### 10.3. Single-violation vs. multi-violation cases

There are two kinds of negative tests:

- **One violation per sample:** pinpoints exactly which rule failed validation.
- **Multiple simultaneous violations:** verifies stability, validation precedence, aggregated error handling, and crash resistance.

Do not use only multi-violation data because failures become hard to diagnose. Nor use only single-violation data if the system has error precedence or aggregation rules to verify.

### 10.4. Do not filter away negative cases

If a generator creates arbitrary data and applies `assume(is_valid)`, all bad inputs are discarded. That design fits properties scoped to the valid domain, but cannot test validation.

Separate clearly:

- Properties over the valid domain.
- Properties for rejecting invalid data.
- Properties for recovery after failed requests.
- Properties for consistency when boundary or unusual data appears.

## 11. Practical example: generator for orders

Suppose an order creation system has fields:

- `items`: list of items.
- `quantity`: quantity per item.
- `unit_price`: unit price.
- `discount`: discount amount.
- `shipping_fee`: delivery fee.
- `total`: payable total.

Illustrative requirements:

- Each `quantity` is 1 to 20.
- `unit_price` is non-negative.
- `discount` does not exceed `subtotal`.
- `total` equals `subtotal` minus `discount` plus `shipping_fee`.
- Orders have at least one item.
- An order has no duplicate `item_id`s.

### 11.1. Constraints for valid data

| ID | Constraint | Meaning |
|---|---|---|
| C-01 | `1 <= quantity <= 20` | Valid quantity |
| C-02 | `unit_price >= 0` | Non-negative unit price |
| C-03 | `discount >= 0` | Non-negative discount |
| C-04 | `discount <= subtotal` | Discount does not exceed item subtotal |
| C-05 | `total = subtotal - discount + shipping_fee` | Total formula |
| C-06 | `items.length >= 1` | Order has at least one item |
| C-07 | `item_id` unique | No duplicate item IDs |

These constraints are illustrative. Verify rounding, monetary units, negative vs. positive shipping fees, and item count limits against the real contract.

### 11.2. Generating relational data

~~~python
items = draw(non_empty_lists(item_generator, max_size=50))
subtotal = sum(item.quantity * item.unit_price for item in items)
discount = draw(integers(min_value=0, max_value=subtotal))
shipping_fee = draw(integers(min_value=0, max_value=100_000))
~~~

Next, call the order creation system with `items`, `discount`, and `shipping_fee`. The property computes `expected_total` via an independently reviewed oracle and compares against the total returned or saved by the system.

Do not take the implementation's summation function directly as the oracle. If the same buggy formula sits on both sides, the test may self-confirm the defect.

### 11.3. Cases to retain

- One item with `quantity = 1`.
- One item with `quantity = 20`.
- Multiple items with distinct `item_id`s.
- `unit_price = 0` if contract permits.
- `discount = 0`.
- `discount = subtotal`.
- `shipping_fee = 0`.
- List near maximum size.
- Total near type limits or business limits.

### 11.4. Negative generators

Create separate groups:

| Group | Data | Expected result |
|---|---|---|
| Invalid quantity | 0 or greater than 20 | Rejected by validation |
| Negative price | `unit_price < 0` | Rejected |
| Excessive discount | `discount > subtotal` | Rejected or handled per approved rule |
| Empty items | empty `items` | Rejected if order requires items |
| Duplicate item | repeated `item_id` | Outcome per contract |
| Overflow | Total exceeds limit | Safe rejection, no corrupted data stored |

Do not use one blanket filter to drop these cases from all tests.

## 12. Avoiding self-confirming properties and constraints

A common design mistake occurs when the generator and oracle share the same logic or flawed assumption.

### 12.1. Generators should not replace oracles

If a generator computes `total = subtotal - discount` and the property merely checks `total` against the exact expression used to generate it, the test does not verify the system's calculation.

Better approach:

- Generator creates `items`, `discount`, and `shipping_fee`.
- The system computes `total`.
- The test uses an independent calculation per approved rules.
- Compare results and side effects.

### 12.2. Do not turn the property under test into a filter condition

Suppose you need to test that the system never produces a negative balance. If the generator only generates requests whose generator logic already ensures the post-transaction balance cannot be negative, the test may never catch a bug allowing overdrafts.

Distinguish:

- Conditions for valid input data.
- Conditions to verify after system processing.
- Negative inputs used to verify system rejection.

Do not filter by the outcome the test is supposed to prove.

### 12.3. Independent oracles

Oracles can come from:

- Approved business formulas.
- Decision tables.
- API contracts.
- An independently verified reference implementation.
- Data invariants.
- Cross-checks against simple, transparent calculations.

If an oracle is complex, review it separately and write fixed examples to verify the oracle itself before using it in PBT.

## 13. Shrinking and the impact of constraints

When PBT finds a counterexample, frameworks usually try shrinking inputs to find the simplest example that still causes the property to fail.

### 13.1. Why shrinking matters

A counterexample may involve 50 items, many fields, and long operation sequences. Shrinking helps reduce:

- List sizes.
- Numeric values.
- String lengths.
- Steps in a sequence.
- Optional fields.
- Structural complexity.

For example, a bug triggers only when two items share the same code. The shrinker can reduce a 50-item list down to two matching items, clarifying the cause.

### 13.2. Overly tight constraints can hinder shrinking

If a generator or filter accepts only a narrow region, the shrinker may:

- Try many smaller values only to have them rejected by the filter.
- Fail to find a smaller example.
- Waste time maintaining cross-field relationships.
- Leave the final counterexample still complex.
- Fail to keep sequence state valid.

Constructive generators and shrink functions aligned with data relations generally shrink more effectively.

### 13.3. Preserving relations while shrinking

If `end_date` depends on `start_date`, shrinking either field must preserve a valid date relation for the property under test.

If `quantity` and `subtotal` depend on each other, do not shrink `subtotal` independently in a way that makes data accidentally invalid.

Define shrinking goals:

- Keep samples in the valid domain when shrinking counterexamples of valid properties.
- For negative testing, preserve the specific violation being reproduced.
- Do not turn a counterexample into a different input class during shrinking.

### 13.4. Recording seeds and counterexamples

When a defect is found, save:

- Seed or reproduction info.
- Post-shrinking input.
- Generator version.
- Property version.
- Applied constraints and assumptions.
- Environment and configuration.
- Operation sequence if stateful.
- Logs and observed outcomes.

A small, reliably reproducible counterexample is far more useful than a report saying "random test occasionally fails".

## 14. Constraints in stateful property-based testing

In stateful PBT, generators produce sequences of actions rather than a single data object.

Example of a bank account:

- `deposit(amount)`.
- `withdraw(amount)`.
- `transfer(target, amount)`.
- `close_account()`.
- `reopen_account()` if policy permits.

Model state stores balance, account status, and transaction history. Valid generators pick actions fitting the current state; negative generators intentionally try disallowed actions.

### 14.1. Preconditions for actions

| Action | Happy-Flow Precondition | Negative Case |
|---|---|---|
| `deposit` | Active account, valid amount | Closed account or negative amount |
| `withdraw` | Active, sufficient balance, valid amount | Overdraft, Locked account |
| `transfer` | Both accounts exist and have permissions | Non-existent target account |
| `close` | State permits closing | Duplicate close or pending transactions |
| `reopen` | Policy permits reopening | Reopen non-recoverable state |

### 14.2. Invariants after each action

Examples:

- Balance is non-negative if the product forbids overdrafts.
- Total debits and credits balance per ledger rules.
- Closed accounts accept no new transactions.
- A `transaction_id` is never recorded twice.
- Model state and system state stay synchronized per contract.

Do not build generators that pick only valid actions and skip all forbidden actions. Separate tests are needed to verify the system handles invalid actions according to rules.

### 14.3. Separating model state from system state

In stateful testing, model state predicts outcomes. System state is the application's actual state. After each operation, compare them using defined properties.

If model state is updated using the same logic as the implementation, self-confirming bugs can appear. Keep the reference model simple, independent, and checked against requirements.

## 15. Handling conflicting or changing constraints

Constraints change frequently across requirements, configurations, and product versions.

### 15.1. Checking constraint feasibility

Before running PBT at scale:

1. List per-field domains.
2. List relationships and guards.
3. Find at least one known valid example.
4. Find boundary values.
5. Check whether constraints conflict.
6. Use a solver or sample trial runs if relations are complex.
7. Verify key classes can still be generated.
8. Record unclear constraints for confirmation.

A known valid example (witness) catches completely locked generators. However, a single witness does not prove every region or class is generated.

### 15.2. Analyzing constraints step by step

If acceptance rate is low, disable or measure individual constraints in a controlled way to identify which condition causes discards. Do not drop constraints in the main suite merely to boost sample count; first confirm whether each constraint is justified.

A tracking table can be used:

| Constraint | Discarded Samples | Discard Rate | Action |
|---|---:|---:|---|
| C-01 | 2% | Low | Keep |
| C-02 | 75% | High | Review relation and generation method |
| C-03 | 8% | Medium | Inspect region distribution |
| C-04 | 0% | None | Verify constraint is actually enforced |

### 15.3. When requirements change

If the `quantity` limit changes from 20 to 50:

- Update the generator.
- Update boundary values.
- Update negative generators.
- Check size distributions.
- Check the shrinker.
- Update expected results if related rules changed.
- Rerun tests and record versions.

Do not simply edit a single number in the generator while keeping an old coverage report.

### 15.4. Configuration-dependent constraints

Some limits vary by tenant, region, or feature flag. The generator must know which configuration is under test.

For example, `max_quantity = 20` for Standard and `50` for Gold. You can:

- Generate `account_type` first.
- Fetch the limit for that account type from approved configuration or oracle.
- Generate `quantity` within the corresponding domain.
- Build negative tests at `limit + 1`.

Do not hard-code one global limit when business logic supports multiple policies.

## 16. Workflow for designing PBT with data constraints

Apply the following sequence:

1. **Lock objectives:** which property needs verification and within what scope?
2. **Define domains:** types, structures, values, and states.
3. **Collect constraints:** pull from requirements, schemas, policies, and state models.
4. **Classify:** precondition, assumption, generator constraint, or property oracle.
5. **Separate valid and invalid domains:** define corresponding generator groups.
6. **Choose generation method:** constructive, dependent, composite, solver, or generate-and-filter.
7. **Verify feasibility:** create a witness, check conflicts, and check boundaries.
8. **Measure generator quality:** acceptance rate, rejection reasons, and distributions.
9. **Preserve risk classes:** boundaries, rare values, key combinations, and defect history.
10. **Design oracle:** independent of generator and implementation.
11. **Check shrinking:** preserve constraints and counterexample class.
12. **Run PBT:** record seeds, sample counts, durations, and results.
13. **Triage failures:** property failure, generator failure, fixture failure, or environment issue.
14. **Update:** adjust generators and constraints when requirements change.
15. **Report:** state domains, assumptions, filter rates, ungenerated classes, and remaining limitations.

## 17. Practical templates

### 17.1. Domain and constraint specification template

| Parameter ID | Field | Type | Domain | Constraint ID | Source |
|---|---|---|---|---|---|
| P-01 | `quantity` | Integer | 1..20 | C-01 | REQ-ORD-01 |
| P-02 | `unit_price` | Integer | 0..MAX | C-02 | API contract |
| P-03 | `discount` | Integer | 0..subtotal | C-03 | REQ-PRICE-02 |
| P-04 | `currency` | Enum | VND, USD | C-04 | ENV/POLICY |

### 17.2. Constraint register template

| Constraint ID | Expression | Type | Source | Generator strategy | Status |
|---|---|---|---|---|---|
| C-01 | `1 <= quantity <= 20` | Domain | REQ-001 | Range generator | Approved |
| C-02 | `discount <= subtotal` | Relational | REQ-002 | Dependent generator | Approved |
| C-03 | `EXPRESS implies supported_region` | Business | REQ-003 | Conditional generator | Approved |
| C-04 | `customer_id exists` | Fixture | Test setup | Fixture factory | Ready |

### 17.3. Generator health report template

| Metric | Value | Interpretation |
|---|---:|---|
| Generated attempts | 10,000 | Total candidate samples generated |
| Accepted samples | 8,500 | Samples passed into property |
| Rejected samples | 1,500 | Samples filtered out |
| Acceptance rate | 85% | Acceptance ratio |
| Rejection rate | 15% | Discard ratio |
| Effective test count | 8,500 | Times property was actually checked |
| Generation time | 4.2 s | Data generation cost |

Numbers are illustrative. Measure from the actual framework and break down discard reasons.

### 17.4. PBT test case template

| Field | Content |
|---|---|
| Test ID | TC-PBT-001 |
| Requirement ID | REQ-PRICE-02 |
| Property | Total amount is calculated accurately |
| Generator version | ORDER-GEN-v1 |
| Input domain | quantity, price, discount, shipping |
| Constraints | C-01, C-02, C-03 |
| Oracle | Approved independent formula |
| Example count | Requested sample count |
| Seed | Reproduction seed |
| Shrunk counterexample | Minimal counterexample |
| Result | Pass / Fail / Gave up / Blocked |
| Evidence | Input, output, logs, and version |

### 17.5. Sample exclusion decision template

| Field | Content |
|---|---|
| Filter ID | FILTER-001 |
| Condition | `discount > subtotal` |
| Source | REQ-PRICE-02 |
| Target suite | Valid-order property |
| Rejection reason | Input outside valid flow domain |
| Negative suite | TC-INVALID-DISCOUNT |
| Review | Approved |
| Recheck trigger | Requirement or pricing rule changes |

This template helps prove that a class excluded from the valid generator is still tested in the negative suite if the product must reject that class.

## 18. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using one valid domain for every goal | Misses negative inputs that need testing | Separate generators by goal |
| Independent generation then filtering rare relations | Wastes most samples | Use dependent generation or solvers |
| Not measuring acceptance rate | Fails to notice excessive discards | Track accepted/rejected counts and reasons |
| Conflicting constraints | Unable to produce samples | Check witness, domains, and solver |
| Overly tight constraints | Loses valid classes and boundaries | Review sources and post-filter distributions |
| Looking only at aggregate rate | Key classes may never appear | Measure coverage by class and combination |
| Filtering by the property to prove | Test filters out its own counterexamples | Separate generator constraints from oracles |
| Sharing logic between generator and oracle | Bugs can self-confirm | Build an independent oracle |
| Lacking negative generators | Validation goes untested | Intentionally generate invalid classes |
| Not keeping seeds and counterexamples | Bugs hard to reproduce | Save seeds, shrunk inputs, and versions |
| Shrinker breaks data relationships | Counterexample no longer fits target | Preserve constraints while shrinking |
| Confusing fixture failure with infeasible | Wrong test status reporting | Separate blocked/setup from data domain |
| Hard-coding config constraints | Tests go stale when policies change | Generate from versioned configurations |
| Raising run counts to fix a bad filter | Higher cost without better diversity | Redesign generators and measure distributions |

## 19. Pre-handoff checklist

- [ ] Property objectives and data scope are clearly defined.
- [ ] Data domains originate from requirements, schemas, or policies.
- [ ] Type, range, relational, business, state, and environment constraints are classified.
- [ ] Preconditions, assumptions, generator constraints, and property oracles are distinguished.
- [ ] Valid and invalid data have separate generation strategies when needed.
- [ ] Constraints have IDs, expressions, sources, and approval status.
- [ ] Dependent constraints are constructed structurally if independent filtering is too costly.
- [ ] At least one valid witness exists per critical domain.
- [ ] Constraint feasibility and conflicts have been checked.
- [ ] Acceptance rate and rejection rate are measured.
- [ ] Sample exclusion reasons are categorized.
- [ ] Post-filter distribution is inspected by class, boundary, and risk combination.
- [ ] Boundary values and rare cases are deliberately retained.
- [ ] Negative cases are not excluded from the entire campaign by valid-suite filters.
- [ ] Property oracle is independent of generator and implementation.
- [ ] Shrinker preserves data class and necessary relationships.
- [ ] Seeds, counterexamples, generator versions, and environments are saved.
- [ ] Fixture failures and blocked runs are distinguished from infeasible domains.
- [ ] Changing constraints trigger impact analysis and coverage updates.
- [ ] Reports state domains, limits, ungenerated classes, and open assumptions.

## Conclusion

Data constraints help PBT produce samples aligned with the domain and rules under test. Yet an overly restrictive filter can discard nearly all samples, slow down tests, skew distributions, and miss important boundary values or negative inputs. Distinguish preconditions, assumptions, generator constraints, and oracle properties.

Prefer constructive generation when fields depend on one another; use filtering when conditions are simple and acceptance rates remain reasonable. Monitor generated counts, accepted counts, rejection reasons, and post-filter distributions. Maintain separate negative generators to verify the system rejects invalid data. A trustworthy property-based test requires a grounded data domain, a sufficiently diverse generator, an independent oracle, and reproducible counterexamples.
