# Translating invariants or domain laws into properties

In **VALIDATION_TESTING_TEST_DESIGN**, test cases must turn requirements and business rules into inputs, expected results, and traceable evidence. For data domains with very many values, writing only individual concrete examples can miss defects in unanticipated combinations. Property-based testing addresses this by describing a rule that must hold for all inputs in the valid domain, then generating many inputs to search for cases where the rule is violated.

The most important point is identifying the right property. A property is not an arbitrary outcome desired by the test suite; it must express a grounded invariant or domain law. A good property can be verified with generated data, has a clear scope of applicability, and has a sufficiently reliable independent oracle.

After this lesson, learners can:

- Distinguish concrete test examples from general properties.
- Identify invariants and laws in a business domain.
- Translate business prose into conditional statements with verifiable outcomes.
- Define valid input domains, preconditions, and exception cases.
- Design generators that produce data aligned with domain rules.
- Choose property forms such as conservation, invariance, idempotence, round-trip/inverse, monotonicity, and consistency.
- Use shrinking, seeds, and reproducible data to analyze counterexamples.
- Combine property-based testing with example tests, boundary values, and stateful testing.
- Link properties to requirements, rules, and test cases.

## 1. From a single example to a general law

Example-based tests check one concrete input:

~~~text
Input:
subtotal = 200000
discount = 20000
shipping = 15000

Expected:
total = 195000
~~~

This example is useful, yet it checks only one set of numbers. A calculation defect might appear only when discount is 0, shipping fee is 0, amounts are large, there are many line items, or rounding occurs.

Property-based testing expresses the general law:

~~~text
For every valid cart:
total = subtotal - discount + shipping
~~~

The generator then creates many valid carts with varying values. Each input is checked against the same property.

### Definition of a property

A property is a predicate that can evaluate to true or false on an input or a sequence of operations. It can be described generally as:

~~~text
For all x in domain D:
    if Precondition(x) holds
    then Property(x) must hold
~~~

In logical notation:

\[
\forall x \in D,\quad Precondition(x) \Rightarrow Property(x)
\]

Where:

- **D** is the data or state domain under consideration.
- **Precondition** is the condition under which the rule applies.
- **Property** is what must always hold within that scope.

Not all representable data belongs to the valid domain. For instance, the cart total property only applies when quantities, unit prices, currency, and discount rules satisfy the contract. If a generator produces data violating preconditions, the test may report false failures or check unspecified behavior.

### Properties do not replace concrete examples

Concrete examples remain necessary to:

- Verify known critical cases.
- Confirm a fixed historical defect.
- Check exact boundary values or special business milestones.
- Clarify a rule that is hard to express generally.

Properties expand scope via many inputs; example tests preserve crucial, readable cases. The two approaches complement each other.

## 2. Invariants and business domain laws

An invariant is a condition that must always hold within a defined scope and point in time. A domain law describes a meaningful relationship among data, transformations, or business behaviors.

### Data invariants

Examples:

- Account balance is non-negative if the product does not support overdrafts.
- Total allocated quantity does not exceed requested quantity.
- Every order line references a valid product.
- Total refunded amount does not exceed total captured amount.
- A transaction identifier has at most one successful capture outcome.

These rules can be checked after creating or updating data, and sometimes need to be checked after a sequence of operations.

### Transformation laws

Examples:

- Normalizing data twice yields the same result as normalizing it once.
- Sorting a list does not alter the multiset of elements.
- Encoding then decoding returns the original data within the supported data domain.
- Converting units back and forth preserves the quantity within allowed tolerance.
- Summing a set of numbers does not depend on grouping if addition and rounding rules permit.

### Business behavior laws

Examples:

- Resending the same command with an idempotency key creates no additional business effect.
- A rejected request does not change state or balance.
- Once an order is completed, disallowed operations cannot move it back to an intermediate state.
- If access is revoked and policy requires immediate effect, subsequent requests must no longer be authorized.

For behavioral laws, a property may require a sequence of operations or a state model rather than a single standalone input.

### Invariants require specifying timing

A rule may hold at every instant or only after a transaction settles:

- **Immediate invariant:** there are never two successful captures for the same transaction code.
- **Eventual consistency invariant:** after services finish processing events, order, payment, and inventory states must be consistent.
- **Phase-scoped invariant:** while an order is in Pending Payment state, no shipping waybill has been created yet.

Do not check an eventual invariant right in the middle of asynchronous processing if the contract allows intermediate states. Clearly document observation timing and conditions.

## 3. Process for turning rules into properties

### Step 1: Find rules applicable to many inputs

Read requirements, acceptance criteria, business rules, API contracts, and data models. Look for general phrasing such as:

- "Always..."
- "Never..."
- "Total must equal..."
- "Every ... must have..."
- "Resending the same request must not..."
- "After normalization, data must..."
- "If condition X holds, then Y must..."

These statements are often good sources for identifying invariants or laws.

### Step 2: Identify the target subject and data domain

Clarify whether the property applies to:

- A single value.
- A record.
- A set or list.
- Multiple linked entities.
- A state or sequence of events.
- A transformation from input to output.

For example, "total quantity must not exceed capacity" requires a collection of registration lines and capacity; it cannot be checked from an isolated quantity field alone.

### Step 3: Write preconditions

Preconditions define when the rule is in effect. For example:

~~~text
Precondition:
- All line items have positive integer quantity.
- Unit prices are non-negative.
- Line items use the same currency.
- Discount code has been validated and is eligible to apply.
~~~

Do not drop preconditions merely to make the generator easier to write. If an out-of-domain input needs testing, create a separate property for rejection behavior.

### Step 4: Write the property as an evaluable predicate

Example:

~~~text
Property:
Payable total equals total merchandise value
minus valid discount plus shipping fee.
~~~

Convert into an expression:

~~~text
total = sum(line.quantity * line.unitPrice)
        - discountAmount
        + shippingFee
~~~

If the rule involves tax, rounding, or multiple fees, include them in the expression in the exact order defined by the specification.

### Step 5: Define the oracle

The oracle is how to determine whether the property holds. Examples:

- Recompute the result using an independent reference model.
- Check a relationship between input and output.
- Compare before and after a transformation.
- Check invariants on records or events.
- Check system state after a sequence of operations.

Avoid using the same implementation function to compute both actual and expected results. If both sides share the same buggy logic, the test may always pass.

### Step 6: Design generators and value regions

Generators need to create data within the domain where the rule applies, while deliberately producing boundary values and high-risk cases:

- Minimum and maximum values.
- 0, 1, and negative values if they can occur.
- Empty, single-element, and multi-element lists.
- Empty strings, Unicode characters, or lengths near limits.
- Different states and condition combinations.

### Step 7: Analyze counterexamples and add regressions

When a property fails, save the input, seed, version, and operation steps. Shrink the counterexample if the tool supports it, find the root cause, and add a regression test for the confirmed defect.

## 4. Common property forms

No single property form fits every domain. Choose the form that directly expresses the rule to protect.

### Conservation

A quantity is neither lost nor created out of thin air during allocation or conversion:

~~~text
sum(allocatedAmounts) = sourceAmount
~~~

For example, when splitting a payment into multiple parts, the sum of the parts must equal the original amount if the process requires full allocation.

If an unallocated remainder is allowed, the rule might be:

~~~text
sum(allocatedAmounts) + remainingAmount = sourceAmount
~~~

You must specify how fees, rounding, and remainders are handled.

### Invariance under transformation

A characteristic does not change after a transformation:

~~~text
sort(items) preserves the multiset of items
~~~

For example, sorting a list does not lose, add, or duplicate elements. The order may change, but the count and content of elements must be preserved.

### Idempotence

Executing the same transformation multiple times yields an outcome equivalent to executing it once:

~~~text
normalize(normalize(x)) = normalize(x)
~~~

For example, normalizing an identifier or formatting an address may need to be idempotent. For business operations, resending the same command with the same idempotency key must not create additional charges or new orders.

Do not apply idempotence to every operation. For example, "increment quantity by one" is not idempotent; calling it twice must add two units if that is the contract.

### Round-trip / inverse

A transformation and its inverse return data to an equivalent original value:

~~~text
decode(encode(x)) = x
~~~

For example, serializing and then parsing a JSON object should preserve data semantics. Comparison should be based on structure or semantic value, not necessarily byte-for-byte string equality, because whitespace and property order may differ.

This property applies only within the value domain supported by the format. If the format cannot represent a data type or precision, constrain the domain or define lossy conversion rules.

### Monotonicity

When an input changes in one direction, the output must not change in the opposite direction if required by domain rules:

~~~text
If quantity increases and other factors remain unchanged,
subtotal must not decrease.
~~~

For example, increasing item quantity with a non-negative unit price must not reduce the subtotal. However, the final payable total might not increase under certain threshold promotions; in that case, state the property for the appropriate quantity and conditions.

### Commutativity or associativity

An operation may be independent of order or grouping:

~~~text
combine(a, b) = combine(b, a)
combine(combine(a, b), c) = combine(a, combine(b, c))
~~~

For example, non-overflowing integer addition is commutative and associative. However, money handling with step-by-step rounding, string concatenation, or state updates may lack these properties.

Do not apply algebraic laws solely because an operation shares a familiar name. Inspect data types, precision, rounding order, and side effects.

### Consistency across representations

Two representations of the same information must remain consistent:

- Screen total and invoice total must match under rounding rules.
- Overall order status must align with component statuses.
- Summary reports must match detailed data within the same filter scope.
- Values in outbound messages must correspond to the source record.

This property form is useful for systems with multiple services or multiple data views.

## 5. Primary example: property for order total

Suppose the confirmed business rules are:

- Each line item has a positive integer quantity and a non-negative unit price.
- Line items use the same currency.
- Valid discount does not exceed subtotal.
- Shipping fee is non-negative.
- Payable total equals subtotal minus discount plus shipping fee.
- Monetary values are stored in the smallest currency unit, such as integer VND or cents.

### Translating rules into properties

Let:

- \(L\) be the list of line items.
- \(q_i\) be the quantity of line \(i\).
- \(p_i\) be the unit price of line \(i\).
- \(d\) be the discount amount.
- \(s\) be the shipping fee.
- \(t\) be the payable total.

Property:

\[
t = \sum_{i=1}^{n}(q_i \times p_i) - d + s
\]

Preconditions:

\[
q_i \ge 1,\quad p_i \ge 0,\quad 0 \le d \le subtotal,\quad s \ge 0
\]

These conditions define the valid domain for testing the formula. If taxes, refunds, handling fees, or custom rounding rules exist, expand the model accordingly.

### Pseudocode for the property

~~~text
property "payable total is calculated accurately":
    input cart from generator validCart

    subtotal = sum(item.quantity * item.unitPrice
                   for item in cart.items)

    expected = subtotal - cart.discount + cart.shippingFee
    actual = calculateTotal(cart)

    assert actual == expected
~~~

In this example, `expected` is computed by a reference formula. To prevent the same defect from appearing on both sides, the reference calculation should not call `calculateTotal` or share summation code with the product.

### Complementary properties

Beyond the total formula, you can verify:

~~~text
discount <= subtotal
shippingFee >= 0
total >= 0
~~~

If a line item with non-negative quantity and unit price is added, the new subtotal must not be less than the old subtotal, with other factors unchanged.

If line items are reordered, the total amount must remain unchanged:

~~~text
calculateTotal(cart.items)
    = calculateTotal(permutation(cart.items))
~~~

This permutation property is valid only if line item order does not affect discount policy, position-based limits, or rounding rules. If the system has a "first line" promotion or allocates discounts sequentially, adjust the property to match policy.

### Data the generator should cover

- Carts with one line and multiple lines.
- Quantity equal to 1 and at the maximum limit.
- Unit price equal to 0 and large values within the supported domain.
- Discount equal to 0, equal to subtotal, and between the two.
- Shipping fee equal to 0 and high fee levels.
- Multiple lines with values that trigger rounding cases.

Do not rely solely on uniform random numbers. Increase probabilities for boundary values and combinations that previously caused defects.

## 6. Example: conservation property when allocating funds

Suppose a captured payment of 1,000,000 smallest currency units is allocated across invoices. The rule requires that the sum of allocated parts plus the remaining part equal the source amount.

### Property

~~~text
sum(allocations) + remaining = capturedAmount
all allocations >= 0
remaining >= 0
~~~

If policy requires full allocation:

~~~text
remaining = 0
sum(allocations) = capturedAmount
~~~

### Testing with generated data

The generator produces:

- Source amount within the allowed domain.
- Number of invoices to allocate across.
- Non-negative allocation parts.
- Remainder per allocation rules.

The property verifies that the total after allocation neither loses nor fabricates money.

### Checking remainders from uneven division

For example, splitting 100 units across three invoices. If the allocation rule gives 34, 33, and 33, the sum still equals 100. If floating-point division is used and each part is rounded without an allocation policy, the sum might become 99 or 101.

Tests must verify the remainder allocation policy: which invoice receives the remainder, in what order it is distributed, or whether it is retained. Do not invent a split rule if requirements have not specified one.

## 7. Example: properties for data normalization and conversion

Some laws apply across many data types without knowing the exact output for each individual input in advance.

### Normalization must be idempotent

If a normalization function strips extra whitespace and normalizes casing per policy:

~~~text
normalize(normalize(value)) = normalize(value)
~~~

The generator should produce:

- Strings with leading and trailing whitespace.
- Multiple consecutive spaces.
- Empty strings if supported.
- Unicode characters.
- Delimiters and punctuation in the allowed domain.

This property does not specify the exact normalized output. Example tests are needed for trimming, casing, and Unicode rules. The property only guarantees that repeated normalization makes no further changes.

### Serialization and parsing

For data within the JSON representation domain:

~~~text
parse(serialize(value)) = value
~~~

Compare by structural semantics. Do not require the serialized JSON string to match the input byte-for-byte if the serializer alters whitespace or key ordering.

The generator must restrict data to supported types, or define conversion rules for dates, decimals, and special values.

### Sorting must preserve elements

For a sortable list:

~~~text
length(sort(items)) = length(items)
multiset(sort(items)) = multiset(items)
sort(items) is nondecreasing
~~~

The three properties verify:

- No elements are lost or added.
- Occurrence counts of duplicate elements are unchanged.
- The output is ordered according to specification.

If the comparator does not define an order between equal elements, do not assert their relative order unless the contract requires a stable sort.

## 8. Generators: producing domain-valid data with testing value

The generator determines what inputs the property will be tested against. A poor generator may create only trivial data, skip boundaries, or produce too much invalid data.

### Generators by type and domain

Examples:

- Integers within a range.
- Strings by length and character set.
- Dates and times within a range and specified time zone.
- Lists sized from 0 to N.
- Objects with required and optional fields.
- Orders with valid line items, discounts, and shipping fees.

### Constrained generators

When multiple parameters depend on each other, the generator should build valid combinations directly instead of generating everything and discarding most samples.

Example:

~~~text
generateValidRefund:
    capturedAmount >= 0
    refundAmount between 0 and capturedAmount
    currency matches captured transaction
~~~

If negative tests are needed, create a separate generator that intentionally violates each constraint. Never use a valid-data generator to conclude that the system properly rejects bad inputs.

### Weighted generators for boundary values

Uniform random distributions rarely hit high-risk values:

- 0 or 1.
- Minimum and maximum values.
- Just below or above a limit.
- Empty or very long lists.
- Strings with lengths near limits.
- Month-end dates, leap days, or timestamps near expiration.

You can design generators that mix common data with boundary data. Document ratios or strategies so the team knows which regions the suite actually explored.

### Avoiding excessive filtering

One way to generate data is to produce arbitrary values and filter out invalid cases. If most samples get discarded, the number of useful runs drops sharply and tests slow down.

Prefer generators that construct valid data from the start. Use filter conditions only when a constraint is hard to express directly and the rejection rate remains acceptable.

### Generators must reflect the real domain

Do not generate impossible combinations if the goal is to test laws over the valid domain. Conversely, if the goal is to verify the system rejects invalid data, provide an explicit negative generator. Document constraint sources so the generator does not become a fabricated copy of product assumptions.

## 9. Shrinking and minimal counterexamples

When a property fails, generated data can be very large: many line items, long strings, many events, or many parameters. Shrinking is the process of simplifying the counterexample to find a smaller case that still makes the property fail.

For example, a test finds an incorrect total on a cart with 18 line items. The shrinker can successively:

- Reduce the number of line items.
- Reduce quantities.
- Reduce unit prices.
- Drop optional fields.
- Shorten strings or lists.

Eventually, the counterexample may have just two line items with a particular value. A small case helps identify the root cause and yields a readable regression test.

### Shrinking must not force validity at all costs

Shrinking must preserve preconditions needed for the property to remain meaningful. If shrinking pushes data outside the valid domain, the resulting failure may become irrelevant.

For example, when testing fund allocation where the sum of parts equals the source amount, the shrinker needs to preserve that relationship if it is a precondition. For negative tests, the shrinker may need to preserve the exact constraint being violated.

### Saving counterexamples

When a test fails, save:

- Input values after shrinking.
- Run seed or reproduction token.
- Code and generator library versions.
- Configuration and environment.
- Event sequence if it is a stateful property.
- Assertion messages and related evidence.

Do not save only the seed if the generator can change across versions. For critical defects, save the concrete failing data as well.

## 10. Property-based testing for stateful behavior

Not every property tests a standalone input. Some rules only make sense after a sequence of commands or events.

### Properties over operation sequences

Shopping cart examples:

- Adding an item increases quantity or subtotal according to rules.
- Removing an unrelated item does not affect remaining lines.
- Adding then removing the same newly created line returns the cart to an equivalent initial state if there are no side effects.
- Reloading data does not duplicate line items.

These properties require a generator that produces valid command sequences and a reference model for comparing state.

### Reference model

A simple model can store expected state and update per command:

~~~text
model = emptyCart()
system = createCart()

for command in generatedCommands:
    apply(command, model)
    apply(command, system)
    assert observe(system) == model
~~~

The reference model needs sufficient independence from the implementation. If both the model and the system call the same buggy calculation function, the test may miss the defect.

### State properties after event sequences

For payments:

- No two capture transactions exist for the same idempotency key.
- A refunded transaction cannot record a second refund exceeding the captured amount.
- Retry events do not lose a confirmed state.
- A cancelled order cannot transition to shipping if policy forbids it.

The generator can create event sequences including requests, success callbacks, duplicate callbacks, timeouts, cancellations, and reconciliation. Generate only valid sequences when testing normal behavior; create abnormal sequences separately for negative tests.

### Time and asynchrony

For properties with timeouts or convergence deadlines, control the clock and wait conditions. Avoid arbitrary `sleep` calls that make tests flaky. Use simulated clocks or bounded condition waits if the architecture supports them.

## 11. Oracles: verifying properties without repeating implementation bugs

A property is valuable only if its verification method is independent enough to catch defects.

### Domain formula oracle

For example, order total is computed using a reference formula written independently of the product's summation function.

### Simple model oracle

For example, a lightweight cart model uses simple data structures to cross-check against the real system.

### Metamorphic relation oracle

For example, reordering line items does not change the total if order has no business meaning.

### Stored invariant oracle

For example, after a sequence of payment commands, there is at most one successful capture record for a given idempotency key.

### Avoiding circular properties

Weak or circular properties can always pass without proving behavior:

- Calling the same product function twice and comparing results when the function is consistently wrong.
- Comparing a value against itself.
- Using a generator that only creates data already satisfying the result without checking the product.
- Writing a reference model by calling the same service or helper as the implementation.

Ask: if the implementation fails in a concrete way, would this property fail? If the answer is no, a different oracle or property is needed.

## 12. Combining properties with example tests and boundary values

Property-based testing does not automatically replace all manual tests. A strong test suite usually has multiple layers:

| Test Layer | Objective | Example |
|---|---|---|
| Example tests | Protect important, readable business cases | Order 200,000, discount 20,000, shipping 15,000 |
| Boundary tests | Check known thresholds | Discount equals subtotal, quantity at max limit |
| Property-based | Verify laws across generated data | Total always follows the formula |
| Negative tests | Verify violating data is rejected | `RefundAmount` greater than `capturedAmount` |
| Stateful property | Verify invariants after operation sequences | Payment retry creates no duplicate charge |

### Preserving known defects as examples

When a property finds a counterexample, add a concrete test for that counterexample if it represents a confirmed defect. This helps:

- Reproduce the defect quickly.
- Guard behavior after fixing.
- Help readers understand edge cases.
- Avoid relying entirely on the generator happening to produce the exact same input again.

### Properties do not replace requirements analysis

A general property can still be wrong if the designer misunderstood the rule. For example, assuming total does not depend on line item order fails if policy grants a discount to the first line. Confirm scope before turning an intuition into a property.

## 13. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Writing properties without rule sources | Testing an unconfirmed assumption | Trace back to approved requirements or invariants |
| Not defining the valid domain | Generator produces out-of-scope data | Explicitly document preconditions and constraints |
| Generator creates only simple data | Misses boundaries and rare cases | Prioritize boundaries, large/small structures, and past defect data |
| Using too many assumptions to filter data | Few inputs are actually tested | Build constraint-aware generators |
| Using the same implementation as oracle | Bugs can appear on both sides | Use independent formulas or reference models |
| Applying algebraic laws in the wrong domain | Property gives false failures or misses bugs | Check types, rounding, overflow, and applicability |
| Ignoring intermediate states | Invariant checked at the wrong time | Specify immediate vs. eventual invariants |
| Not saving seeds and counterexamples | Bugs cannot be reproduced | Save seeds, shrunk data, and versions |
| Shrinking breaks preconditions | Counterexample loses meaning | Preserve required domain and constraints |
| Running only properties without example tests | Hard to explain core rules | Keep example tests for key business cases |
| Increasing run count without improving data quality | Slow runs with little new exploration | Improve generators and measure data distribution |

## 14. Templates for turning invariants into properties

### Property specification template

| Field | Content |
|---|---|
| Property ID | Property identifier |
| Name | Rule to protect |
| Source | Requirement ID, Rule ID, or Invariant ID |
| Subject | Value, record, dataset, or operation sequence |
| Applicable domain | Conditions and data scope |
| Preconditions | What must hold before evaluation |
| Predicate | Expression or relation to check |
| Oracle | How results are computed or observed |
| Generator | How inputs are created |
| Shrinker | How counterexamples are minimized |
| Risk level | Impact if rule is violated |
| Regression | Example test retained after confirmed defect |

### Property test template

~~~text
Property ID:
Name:
Requirement / Rule / Invariant ID:

Predicate:
For all input in domain D,
Precondition(input) => Property(input)

Data domain:
Preconditions:
Generator:
- Types and value ranges:
- Cross-field constraints:
- Prioritized boundary values:

Oracle:
Expected relation:
Action:
Observed result:

Run count / seed:
Shrinking:
Counterexample:
Regression Test ID:
~~~

### Example traceability matrix

| Requirement / Rule | Property ID | Property | Evidence |
|---|---|---|---|
| RULE-CART-01 | PROP-CART-01 | Payable total follows `subtotal - discount + shipping` | System total and reference formula |
| INV-PAY-02 | PROP-PAY-02 | Retrying same idempotency key creates no extra charge | Transaction count and payment status |
| RULE-NORM-01 | PROP-NORM-01 | Repeated normalization does not alter result | Comparison after one and two normalizations |
| INV-ALLOC-01 | PROP-ALLOC-01 | Sum of allocations plus remainder equals source amount | Sum of allocations and remaining balance |

One requirement can yield multiple properties. One property can also support multiple tests with different generators and configurations.

## 15. Practical workflow

1. **Read source rules:** find invariants, relations, or laws applying to many inputs.
2. **Select the subject:** determine the value, record, dataset, or operation sequence to check.
3. **Define domain and preconditions:** specify valid data, exceptions, and when invariants must hold.
4. **Write the predicate:** use an evaluable expression, avoiding vague prose.
5. **Select property form:** conservation, invariance, idempotence, round-trip, monotonicity, commutativity, consistency, or stateful.
6. **Build the generator:** produce valid data, weight boundaries, and add separate negative generators if needed.
7. **Select an independent oracle:** reference formula, model, metamorphic relation, or stored evidence.
8. **Run and analyze:** save seeds, shrink counterexamples, determine root cause, and confirm rules.
9. **Create regressions:** retain minimal examples reproducing confirmed defects.
10. **Trace:** link Property ID, Requirement ID, Rule ID, Test ID, and Risk ID.

## 16. Pre-approval property checklist

- [ ] Property originates from a confirmed requirement, rule, or invariant.
- [ ] Subject and applicable domain are defined.
- [ ] Preconditions and exceptions are explicitly documented.
- [ ] Predicate evaluates cleanly to true/false.
- [ ] Property aligns with data types, precision, and rounding rules.
- [ ] Timing for invariant checks is specified.
- [ ] Generator produces constraint-valid data.
- [ ] Boundary values and past defect data are prioritized.
- [ ] Negative tests have dedicated generators or strategies when needed.
- [ ] Independent oracle is strong enough to detect implementation defects.
- [ ] Shrinker preserves required preconditions.
- [ ] Seeds and counterexamples are saved for reproduction.
- [ ] Confirmed defects have concrete regression tests.
- [ ] Properties are combined with example tests and boundary values where appropriate.
- [ ] Property ID links to requirements, rules, and risks.

## Conclusion

Translating invariants or domain laws into properties begins with identifying the right rule, subject, data domain, and timing of applicability. Predicates must be verifiable, generators must create meaningful inputs, and oracles must be independent enough to catch defects. By combining conservation, idempotence, round-trip, monotonicity, or consistency properties with shrinking, reproducible data, example tests, and traceability, teams can test far more cases while keeping expected results firmly grounded in business rules.
