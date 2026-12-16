# Combining property-based testing with concrete business examples

In **VALIDATION_TESTING_TEST_DESIGN**, a good test case needs inputs, expected results, and links to source rules. Concrete business examples help readers understand a specific scenario and its required outcome. Property-based testing (PBT) checks a general law across many automatically generated inputs. Combining the two preserves crucial, easy-to-review cases while expanding test scope beyond a handful of manually written datasets.

For instance, an order with a subtotal of 200,000 VND, a discount of 20,000 VND, and a shipping fee of 15,000 VND must have a payable total of 195,000 VND. An example test confirms this exact case. A more general property states: for every valid cart, payable total equals subtotal minus valid discount plus shipping fee. A generator can create many carts varying line counts, quantities, unit prices, discounts, and shipping fees to uncover cases violating the formula.

The two testing approaches play distinct roles:

- Concrete examples anchor behavior to confirmed business scenarios.
- Properties verify general laws across a data domain.
- Boundary values, negative tests, and stateful tests cover high-risk cases.
- Counterexamples found by properties can be shrunk and saved as regression example tests.

After this lesson, learners can:

- Distinguish the goals and value of example tests versus property-based tests.
- Translate a confirmed business scenario into an example with a concrete expected result.
- Generalize an example into a property with clear applicable domains and preconditions.
- Combine fixed data, boundary data, and generated data.
- Select independent oracles to verify both examples and properties.
- Use counterexamples and shrinking to create understandable regression tests.
- Apply this combination to pricing, inventory, authorization, and state transitions.
- Maintain traceability from requirements to examples, properties, and discovered defects.

## 1. Why combine both approaches?

An example-based test checks one or a few chosen inputs. It is usually easy to read, easy to explain, and suited to rules with concrete outcomes. However, each example proves behavior only for that dataset.

A property-based test describes a law holding for all inputs in a defined domain. The tool generates many inputs to search for counterexamples. This catches bugs in combinations test authors never thought of, yet properties can be hard to grasp without illustrative business scenarios.

| Aspect | Concrete Example Tests | Property-Based Tests |
|---|---|---|
| Inputs | Explicitly chosen datasets | Many inputs produced by generators |
| Expected | Concrete outcome for the example | Relation or law that must hold |
| Strengths | Easy to read, easy to review, stably reproducible | Explores broad values and combinations |
| Limitations | Scope limited by example count | Depends on property, generator, and oracle quality |
| Best fit | Core rules, known defects, boundary cases | Invariants, recurring laws, general relations |
| Failure output | Usually points directly to failing case | May require shrinking to find a small counterexample |

### Concrete examples clarify property semantics

A property such as:

~~~text
total = subtotal - discount + shippingFee
~~~

may remain ambiguous until you know:

- whether `subtotal` includes tax;
- whether `discount` has a maximum cap;
- whether `shippingFee` can be discounted;
- whether money is rounded per line or at the total;
- whether `discount` may exceed `subtotal`.

A business example with concrete data and arithmetic forces the team to resolve assumptions. Once policy is confirmed, the property acquires an exact applicable domain.

### Properties test more than initial examples

With only a test containing a two-line cart, defects may appear only when:

- the list has one line or many lines;
- a line has a large quantity;
- shipping fee equals 0;
- discount equals subtotal;
- values produce fractions during currency conversion or rounding;
- line items appear in a different order.

Properties generate these variants, while example tests retain representative and critical cases.

## 2. Workflow for combining examples and properties

Start from confirmed business rules, pick an understandable example, then generalize into a property. Never write generators before understanding rules and data domains.

### Step 1: Select a business rule

Find a rule applicable across many inputs or repeated executions:

- Payable total must follow a formula.
- Sum of allocations must conserve the source amount.
- Reservations cannot exceed available stock.
- Repeated requests with the same idempotency key create no duplicate side effects.
- Orders cannot be dispatched before payment and stock reservation criteria are met.

### Step 2: Write a canonical business example

Choose easily verifiable numbers and clearly document:

- Preconditions.
- Inputs.
- Action.
- Expected result.
- Confirmation evidence.

Canonical examples align stakeholders on meaning before expanding scope.

### Step 3: Identify what stays fixed and what varies

When generalizing, determine:

- Mandatory domain conditions.
- Parameters allowed to vary.
- Constrained values.
- Exceptions or special policies.
- Factors that do not affect the property.

Do not generalize a rule beyond its scope. For instance, total amount is not necessarily invariant under line-item permutations if promotional policy depends on line order.

### Step 4: Write the property and preconditions

Express the property as an evaluable predicate:

~~~text
For all input in domain D:
    if Precondition(input) holds
    then Property(input) must hold
~~~

Domains and preconditions must originate from contracts or source rules.

### Step 5: Build targeted generators

Generators should produce:

- Common business data.
- Boundary and near-boundary values.
- Small, large, empty, or multi-element structures if permitted.
- Combinations involving parameter interactions.
- Past defect scenarios.

For negative tests, create a separate strategy generating constraint-violating inputs.

### Step 6: Share rules while keeping appropriate oracles

Example tests carry concrete expectations. Properties carry oracles verifying general relations. Both sides must remain sufficiently independent so they do not replicate an implementation defect.

### Step 7: Keep examples and counterexamples as regressions

When a property finds a bug:

1. Save the seed and failing input.
2. Shrink to find a smaller counterexample.
3. Confirm the violated rule.
4. Create an example test reproducing the defect.
5. Keep the property to continue exploring other cases.

## 3. Primary example: order total calculation

Suppose policy is confirmed for the problem scope:

- Each line item has a positive integer quantity.
- Unit prices are non-negative and lines share one currency.
- `subtotal` is the sum of quantity times unit price across lines.
- `discount` is a valid deduction not exceeding `subtotal`.
- `shippingFee` is non-negative and excluded from discount base.
- `total` equals `subtotal` minus `discount` plus `shippingFee`.
- Monetary values are stored in the smallest currency unit, avoiding binary floating point.

### Concrete example test

**TC-EX-CART-01 — Calculate total for a two-line cart**

| Data | Value |
|---|---:|
| Line 1 | 2 × 50,000 = 100,000 VND |
| Line 2 | 1 × 100,000 = 100,000 VND |
| Subtotal | 200,000 VND |
| Discount | 20,000 VND |
| Shipping fee | 15,000 VND |
| **Expected total** | **195,000 VND** |

This test verifies a clear, reviewable scenario. If the output differs from 195,000 VND, testers can inspect each component directly.

### General property

For a valid list of line items \(L\):

\[
subtotal = \sum_{i=1}^{n}(quantity_i \times unitPrice_i)
\]

\[
total = subtotal - discount + shippingFee
\]

Preconditions:

- List contains at least one line if policy forbids empty carts.
- `quantity_i` is a positive integer.
- `unitPrice_i` is non-negative.
- `0 ≤ discount ≤ subtotal`.
- `shippingFee` is non-negative.
- All values share the same currency and unit.

Property:

~~~text
for every valid cart:
    calculateTotal(cart)
        == referenceSubtotal(cart)
           - cart.discount
           + cart.shippingFee
~~~

### Additional fixed examples

| Test ID | Subtotal | Discount | Shipping | Expected total | Objective |
|---|---:|---:|---:|---:|---|
| TC-EX-CART-02 | 100,000 | 0 | 0 | 100,000 | No discount and no shipping fee |
| TC-EX-CART-03 | 100,000 | 100,000 | 15,000 | 15,000 | Discount equals full subtotal |
| TC-EX-CART-04 | 100,000 | 20,000 | 0 | 80,000 | Free shipping |
| TC-EX-CART-05 | 200,000 | 20,000 | 15,000 | 195,000 | Standard multi-line values |

Fixed examples protect chosen business cases. Properties broaden checks across varied quantities, unit prices, line counts, and fees.

### Complementary relational properties

If line order does not affect policy:

~~~text
total(cart.items) = total(permutation(cart.items))
~~~

If `shippingFee` increases by a non-negative `delta` while other factors remain unchanged:

~~~text
total(cart with shippingFee + delta)
    = total(cart) + delta
~~~

If one line's quantity increases with non-negative unit price, `subtotal` must not decrease. However, final `total` may depend on promotional thresholds; state the property for the right variable.

### Example counterexample discovered by a property

Suppose a generator creates a three-line cart and the property detects the total off by one unit when fractional amounts arise during conversion. The shrinker simplifies the cart down to one line and a small fee, exposing inconsistent step-by-step rounding.

After confirming rounding policy, save that small dataset as a regression example test. Keep the total property to continue testing other values.

## 4. Example: inventory and allocation limits

Suppose a warehouse tracks:

- `onHand`: physical stock currently present.
- `available`: stock eligible to reserve for new orders.
- `reserved`: stock reserved yet not dispatched.

Within scope without damaged or separately locked goods:

~~~text
available >= 0
reserved >= 0
available + reserved <= onHand
~~~

### Concrete example test

Initially:

| Field | Value |
|---|---:|
| `onHand` | 10 |
| `available` | 10 |
| `reserved` | 0 |

Reserve 3 units:

| Field | Before | After |
|---|---:|---:|
| `onHand` | 10 | 10 |
| `available` | 10 | 7 |
| `reserved` | 0 | 3 |

Expected: `7 + 3 ≤ 10`, quantities are non-negative, and the order reserves exactly 3 units.

### Property across multiple operations

For all valid command sequences:

~~~text
available >= 0
reserved >= 0
available + reserved <= onHand
~~~

The generator produces `Reserve`, `Release`, and `Dispatch` sequences meeting valid preconditions. After each command, check the invariant. For invalid commands, use a separate negative suite to confirm rejection without altering inventory.

### Fixed example tests and variants

| Test ID | Initial State | Action | Expected |
|---|---|---|---|
| TC-EX-STOCK-01 | 10 available | Reserve 3 | `available = 7`, `reserved = 3` |
| TC-EX-STOCK-02 | 10 available | Reserve 10 | `available = 0`, `reserved = 10` |
| TC-EX-STOCK-03 | 10 available | Reserve 11 | Rejected; figures unchanged |
| TC-EX-STOCK-04 | 7 available, 3 reserved | Release 2 | `available = 9`, `reserved = 1` |

Properties exercise diverse reserve, release, and dispatch sequences. Example tests protect critical, readable scenarios.

Note: upon dispatch, `onHand` and `reserved` must update per explicit rules. If the model tracks in-transit goods, defective goods, or inventory adjustments, extend the invariant to reflect those stock buckets.

## 5. Example: invoice access authorization

Suppose policy states:

- Account must be active and not locked.
- Users may view an invoice if they own the order or hold billing permission for the matching legal entity.

Decision logic:

~~~text
CAN_VIEW =
    accountActive
    AND NOT accountLocked
    AND (isOrderOwner OR (hasBillingPermission AND legalEntityMatches))
~~~

### Concrete example tests

| Test ID | Active | Locked | Owner | Billing permission | Matching legal entity | Expected |
|---|---|---|---|---|---|---|
| TC-EX-AUTH-01 | Yes | No | Yes | No | N/A | Allow |
| TC-EX-AUTH-02 | Yes | No | No | Yes | Yes | Allow |
| TC-EX-AUTH-03 | Yes | No | No | Yes | No | Deny |
| TC-EX-AUTH-04 | No | No | Yes | No | N/A | Deny |
| TC-EX-AUTH-05 | Yes | Yes | Yes | No | N/A | Deny |

These examples anchor policy across critical branches. Properties can generate varied users, roles, invoices, and legal-entity relationships to verify the rule across a broader domain.

### Authorization property

For all users and invoices in the test domain:

~~~text
if not accountActive or accountLocked:
    access must be denied

if not isOrderOwner
   and not (hasBillingPermission and legalEntityMatches):
    access must be denied
~~~

The allow property should be written symmetrically:

~~~text
if accountActive
   and not accountLocked
   and (isOrderOwner
        or (hasBillingPermission and legalEntityMatches)):
    access is allowed
~~~

Do not check only allow/deny status codes. Verify invoice contents are withheld upon denial and cross-entity data cannot be accessed.

Generators must produce controlled independent combinations of ownership, permissions, and legal entities. If all generated data grants valid access, the property fails to test denial branches.

## 6. Example: order workflows and states

Some rules hold only across operation sequences. In those cases, combine scenario-based example tests with stateful properties.

Suppose rules state:

- Dispatch orders only after payment is confirmed and stock is reserved.
- Never create shipments for cancelled orders.
- Resending the same shipment creation command with the same idempotency key never creates a second shipment.

### Concrete example tests

| Test ID | Initial State | Operation Sequence | Expected |
|---|---|---|---|
| TC-EX-ORDER-01 | Pending payment, unreserved | Capture payment → reserve stock → dispatch | Dispatched; one shipment exists |
| TC-EX-ORDER-02 | Pending payment | Attempt dispatch before payment | Rejected; no shipment created |
| TC-EX-ORDER-03 | Cancelled, stock released | Send dispatch request | Rejected; status remains cancelled |
| TC-EX-ORDER-04 | Paid, stock reserved | Send shipment command twice with same key | Only one shipment exists |

### Stateful property

For all generated command sequences in domain:

~~~text
shipmentCreated
    => paymentCaptured AND stockReservedOrDispatched

orderCancelled
    => no new shipment may be created

same idempotency key
    => no duplicate shipment side effect
~~~

Predicates must align with proper observation timing. For example, if order status updates asynchronously, specify convergence criteria before verifying global invariants.

### Reference model

Maintain a lightweight model tracking:

- `orderStatus`;
- `paymentStatus`;
- `inventoryStatus`;
- `shipmentCount`.

The generator creates valid command sequences alongside intentional duplicate or out-of-order events. After each command, compare system state against the model or verify invariants. Keep the model sufficiently independent of the implementation.

## 7. Designing a combined dataset: fixed examples and generators

A practical test suite can organize data into three layers:

### Layer 1: Fixed business examples

Select representative scenarios:

- Standard case.
- Case without optional fields.
- Case right at policy thresholds.
- Exception or rejection case.
- Fixed historical defect.

These examples should have clear inputs and expected results, rerun cleanly, and read clearly in reports.

### Layer 2: Generated property data

Generators create varied domain instances:

- Diverse quantities, unit prices, and line counts.
- Diverse permission setups and entity relations.
- Diverse state operation sequences.
- Diverse data shapes and optional fields.

Prioritize boundary values, empty/small/large shapes, and historically buggy combinations.

### Layer 3: Intentional negative tests

Negative generators or dedicated example tests create violating inputs:

- Total discount exceeding subtotal.
- Reservation request exceeding available stock.
- Unauthorized user viewing an invoice.
- Dispatching an order before prerequisites pass.
- Wrong-type payload or missing required fields.

Expectations must confirm rejection or contract-compliant handling with zero partial data mutations.

### Do not mix expectations across the three layers

Example tests need concrete expected values. Properties need general relations. Negative tests need rejection behavior. Applying the right oracle to each goal clarifies outcomes and avoids cramming too many assertions into a single test.

## 8. Independent oracles for examples and properties

An oracle defines how to judge correctness. Both example tests and properties need oracles, though expressed differently.

| Target | Example Oracle | Property Oracle |
|---|---|---|
| Pricing | Independently calculated concrete total | Reference formula over generated data |
| Inventory | Before/after counts for one concrete step | Invariants across every step of a sequence |
| Authorization | Outcome for one user and invoice | Access predicate across generated relations |
| State transition | State after a concrete event sequence | Invariants and reference model across sequences |
| Serialization | Concrete payload and expected shape | Round-trip relation across varied objects |

### Avoid reusing the same logic on both sides

If `calculateTotal` is buggy, never use it to compute expected values for example tests or properties. Compute expected results via an independent formula or reference model.

If generator and implementation share a conversion library containing the same bug, properties may pass falsely. For high-risk rules, use an oracle built via an independent approach or supplement with independent invariants.

### Concrete examples can sanity-check general properties

A fixed example should belong to the property's domain. If a property fails on a confirmed valid example, then either:

- the general property is wrong;
- preconditions are incomplete;
- the example was misunderstood; or
- the oracle is inconsistent.

Investigate discrepancies rather than tweaking tests just to pass.

## 9. Boundary values in combined test suites

Random generators rarely hit exact boundaries. Retain fixed boundary examples while raising sampling weights near boundaries.

Example with quantity bounds 1 to 100:

| Test ID | Quantity | Objective |
|---|---:|---|
| TC-EX-BOUND-01 | 0 | Just below valid domain |
| TC-EX-BOUND-02 | 1 | Valid lower boundary |
| TC-EX-BOUND-03 | 2 | Just above lower boundary |
| TC-EX-BOUND-04 | 99 | Just below upper boundary |
| TC-EX-BOUND-05 | 100 | Valid upper boundary |
| TC-EX-BOUND-06 | 101 | Just above valid domain |

Properties can verify for all valid quantities:

~~~text
1 <= quantity <= 100
~~~

Negative properties can verify all out-of-domain values are rejected. Fixed tests at 0, 1, 100, and 101 remain useful because they explicitly state exact expected boundaries.

### Multi-parameter boundaries

For the rule that total guests do not exceed capacity:

~~~text
adultCount + childCount <= capacity
~~~

Hold `capacity = 100` and `adultCount = 40`, and pick `childCount` of 59, 60, and 61 to test below, at, and above the boundary. Properties generate many numeric pairs while fixed examples protect known boundaries.

## 10. Counterexamples, shrinking, and regression

Properties can find failing inputs absent from manual examples. Initial data can be large or hard to read. Shrinking simplifies the counterexample while preserving the bug.

### Counterexample handling workflow

1. Save seed, version, and generated input.
2. Rerun to confirm reproducibility.
3. Shrink data or operation sequence.
4. Identify violated rule and core triggering condition.
5. Verify expected behavior with an independent oracle.
6. Create a small example regression test.
7. Keep the property to continue exploring other cases.

### Example

A property checking that sorting drops no elements fails on a 40-element list. Shrinking narrows it to two duplicate elements, exposing unintended deduplication in the implementation.

Concrete regression test:

~~~text
Input: [A, A]
Operation: sort
Expected: [A, A]
Property: multiset(output) = multiset(input)
~~~

The small example makes the bug obvious. The property keeps testing varied lists to catch future defects.

### Do not replace properties with shrunk counterexamples

A regression test protects only one scenario. Deleting the property after adding the regression loses exploratory coverage of unknown inputs. Retain both when run cost allows.

## 11. Organizing execution and reporting results

For maintainability, categorize tests:

- **Examples:** fixed, fast, readable example tests.
- **Properties:** generated-data rule checks.
- **Boundaries:** fixed boundary and near-boundary tests.
- **Negative:** constraint-violating input tests.
- **Regression:** counterexample tests from confirmed defects.
- **Stateful:** property tests over operation sequences.

### Recording property run details

On property failure, reports should capture:

- Property ID and property name.
- Iteration count and generator configuration.
- Seed or reproduction method.
- Post-shrinking input data.
- Code, library, and environment versions.
- Oracle result and actual result.
- Defect ID once confirmed.
- Regression Test ID created after fixing.

Do not report merely "property failed after 2,000 runs". Preserve enough data for others to reproduce and understand the violated rule.

### Choosing generation counts

Iteration count depends on:

- Input domain breadth.
- Generator complexity.
- Expected defect frequency.
- Execution cost.
- Rule risk level.

Running more iterations does not automatically improve tests if the generator produces repetitive values. Improve data distributions, raise boundary weights, and add generators for varied structures or states.

### Reproducing results

In CI, support rerunning exact seeds or saving failing payloads. For critical bugs, turn counterexamples into fixed regressions so tests do not rely on future seeds or generator algorithms.

## 12. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using only fixed examples | Insufficient domain exploration | Add properties for general laws |
| Using only properties | Rules hard to read and lack clear business examples | Keep representative examples for key branches |
| Over-generalizing | Property fails on valid exceptions | Document preconditions and scope |
| Using examples as the sole oracle for everything | No general way to compute expectations | Build independent oracles |
| Generator skips boundaries | Threshold bugs rarely caught | Keep fixed boundary tests and weighted generation |
| Generated data violates valid domain | False failures or testing unspecified behavior | Separate valid generators and negative tests |
| Using implementation as oracle | Shared bugs cause false passes | Use independent formulas or models |
| Not saving seeds and payloads | Hard to reproduce bugs | Save seeds, shrunk inputs, and versions |
| Deleting properties after adding regressions | Loses discovery of new bugs | Keep properties alongside example tests |
| Ignoring async conditions | Fails while system is still converging | Define observation timing and wait criteria |
| Testing too many rules in one test | Hard to localize failure cause | Split properties per rule and link them |

## 13. Templates for pairing examples and properties

### Rule specification template

| Field | Content |
|---|---|
| Requirement / Rule ID | Source rule |
| Business scenario | Concrete business situation |
| Example Test ID | Representative example test |
| Property ID | General property |
| Domain | Data or state domain |
| Preconditions | Applicability conditions |
| Property statement | Predicate that must hold |
| Oracle | Independent verification method |
| Generator | Data generation strategy |
| Boundary examples | Fixed boundary values |
| Negative examples | Violating inputs to reject |
| Regression links | Regression tests from confirmed defects |

### Example test template

~~~text
Test ID:
Requirement / Rule ID:
Business scenario:
Preconditions:
Input:
Action:
Expected result:
Evidence / Oracle:
Related Property ID:
~~~

### Property template

~~~text
Property ID:
Requirement / Rule ID:
Property name:

Domain:
Precondition:
Property statement:

Generator:
- Common data:
- Boundary values:
- Cross-field constraints:
- Risk variants:

Oracle:
Expected relation:
Run count / seed:
Shrinking:
Counterexample:
Regression Test ID:
Related Example Test IDs:
~~~

### Example traceability matrix

| Requirement / Rule | Example Test | Property | Boundary / Negative | Regression |
|---|---|---|---|---|
| RULE-CART-01: Total formula | TC-EX-CART-01 | PROP-CART-TOTAL-01 | TC-EX-CART-02 to 05 | TC-REG-CART-ROUND-01 |
| INV-STOCK-01: Never reserve past available | TC-EX-STOCK-01, 03 | PROP-STOCK-01 | Exact and over available | TC-REG-STOCK-RACE-01 |
| RULE-AUTH-01: Invoice access | TC-EX-AUTH-01 to 05 | PROP-AUTH-01 | Other entity, locked account | TC-REG-AUTH-REVOKE-01 |
| INV-ORDER-01: No dispatch pre-requisites | TC-EX-ORDER-01 to 04 | PROP-ORDER-FLOW-01 | Early dispatch, duplicate callback | TC-REG-ORDER-RETRY-01 |

IDs in the table are illustrative examples. In real projects, use managed requirement and test identifiers from the team's system.

## 14. Project application workflow

1. **Select a rule:** pull from confirmed requirements or invariants.
2. **Write a canonical example:** choose readable numbers and a concrete expected result.
3. **Review the example:** confirm assumptions on units, states, exceptions, and timing.
4. **Generalize:** define domains, preconditions, and properties.
5. **Build generators:** produce valid, boundary, and high-risk variants.
6. **Define oracles:** use independent formulas, models, or relations.
7. **Run properties:** record seeds, trial counts, and counterexamples.
8. **Create regressions:** shrink counterexamples and save example tests once bugs are confirmed.
9. **Maintain suite:** retain examples, properties, boundary tests, and negative tests by purpose.
10. **Trace:** link Requirement ID, Rule ID, Example Test ID, Property ID, and Regression ID.

## 15. Pre-completion checklist

- [ ] Source rule and applicable scope are confirmed.
- [ ] At least one clear business example has concrete inputs and expected result.
- [ ] Property accurately generalizes the rule without omitting exceptions.
- [ ] Data domains and preconditions are explicitly documented.
- [ ] Generators create meaningful, constraint-compliant data.
- [ ] Boundary values are preserved in fixed examples or weighted generation.
- [ ] Negative tests are separated when rejection behavior must be verified.
- [ ] Oracle is independent of implementation.
- [ ] Fixed examples fall within the property's applicable domain or have clear exception notes.
- [ ] Counterexamples retain seeds and shrunk data for reproduction.
- [ ] Confirmed defects are saved as regression tests.
- [ ] Properties remain active to explore other inputs.
- [ ] Stateful tests explicitly define timing for invariant checks.
- [ ] Traceability matrix links requirements, examples, properties, and regressions.

## Conclusion

Concrete example tests clarify rules with reviewable data and outcomes; property-based testing expands rule verification across many generated inputs. An effective combination starts from a confirmed rule, writes a canonical example, generalizes into a property with clear domains and preconditions, and employs independent generators and oracles to explore further. When counterexamples are shrunk and saved as regressions, the team keeps understandable business scenarios while continuously catching new defect variants.
