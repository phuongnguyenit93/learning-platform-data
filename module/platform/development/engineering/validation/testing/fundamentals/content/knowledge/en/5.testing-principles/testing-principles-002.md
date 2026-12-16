# Why Exhaustive Testing of All Combinations Is Impossible in Most Systems

> **Chapter: Testing Principles** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> Software testing helps uncover defects and gather evidence about quality, but most products have far too many inputs, states, and execution paths to try every possibility. Therefore, testers must understand **why exhaustive testing is usually infeasible**, select test cases **based on requirements and risk**, design boundary data, combine manual and automated testing, and honestly report what has and has not been verified.

## 1. Learning Objectives

After this lesson, learners can:

1. Define **exhaustive testing** and distinguish it from "running many tests," "testing all requirements," or "achieving 100% code coverage."
2. Calculate combination counts across multiple input factors, explain **combinatorial explosion**, and recognize complexity arising from ordering, state, timing, concurrency, and environment.
3. Explain why a test suite can **pass 100%** and still miss defects, and why finding bugs does not equal proving the software has no remaining bugs.
4. Select justified tests using **equivalence partitioning, boundary value analysis, decision tables, pairwise combinatorial coverage, state testing, and risk-based testing**.
5. Explain the limitations of coverage metrics and produce a report detailing test scope, evidence, and remaining risks for a given release.

## 2. What Is Exhaustive Testing?

**Exhaustive testing** is the idea of executing and evaluating **every possibility within a defined scope**. "Every possibility" must be clarified: every input value, every configuration combination, every action sequence, every state, or every execution ordering? These scopes differ dramatically in size and verifiability.

For instance, a pure function taking two Boolean values has only `2 × 2 = 4` input pairs. If conditions and environment are fixed, testing all four pairs is practical. However, a checkout feature depending on items, discounts, inventory, accounts, devices, networks, and multiple services can produce thousands or millions of scenarios.

**Key Principle:** *Exhaustive testing is infeasible in most real-world systems, except for sufficiently small components or input domains.* Consequently, we must rely on test design techniques, risk analysis, and prioritization rather than assuming that simply adding more tests will eventually cover everything.

| Concept | Reality | What Should Not Be Inferred |
| --- | --- | --- |
| **Exhaustive over a small finite domain** | Runs every defined combination within that small domain | Proves all integration layers, other configurations, and production environments are correct |
| **Many test cases** | Has a large count of test cases | Automatically implies high quality or strong risk coverage |
| **100% requirement coverage** | Requirements in scope are linked to tests or verification activities by measurement convention | Every variant and hidden scenario within each requirement was tested |
| **100% statement/branch coverage** | Every statement/branch per tool measurement executed | Every boundary value, data combination, action sequence, and business outcome was checked |
| **100% test pass** | All tests **that were executed** in the reported set passed | There are no defects in untested areas, or the test oracle is always right |

### 2.1. From "Test Everything" to "Everything of What?"

For a `POST /checkout` API, "every case" could encompass:

- **Inputs:** item quantities, subtotal, promo code, address, payment method, invalid data.
- **Prior states:** empty cart, expired login session, already-used voucher, item just went out of stock, payment in progress.
- **Action sequences:** add item → apply code → pay; apply code → remove item → pay; click confirm twice.
- **Environment combinations:** browser/app, device, fee configuration, service version, cache state.
- **Timing and concurrency:** multiple customers ordering the last item, payment callback arriving late or twice.
- **Observable outputs:** UI, API response, order in database, recorded charges, notifications sent.

As the scope of "everything" expands, the number of scenarios grows rapidly; many cases also depend on unknown future data or hard-to-reproduce execution schedules.

## 3. Combinatorial Explosion: Just a Few Dimensions Yield Thousands of Cases

Suppose a team develops a shopping application and lists eight testing factors:

| Factor | Levels Chosen for Modeling | Level Count |
| --- | --- | ---: |
| Customer state | Guest, logged in, session expired | 3 |
| Pre-discount cart | Empty, below free-shipping threshold, at threshold, above threshold | 4 |
| Promo code | None, valid, expired, invalid | 4 |
| Inventory | Sufficient, insufficient, changed during checkout | 3 |
| Payment | Card, bank transfer, cash on delivery | 3 |
| Fulfillment | Standard shipping, express shipping, store pickup | 3 |
| Network | Stable, slow, interrupted | 3 |
| Platform | Desktop browser, mobile browser, mobile app | 3 |

Assuming **every level of one factor can combine with every level of every other factor**, the theoretical configuration count is:

\[
N = \prod_{i=1}^{8} n_i = 3\times4\times4\times3\times3\times3\times3\times3 = 11\,664.
\]

This **eight-factor** model alone has **11,664 combinations**. If each combination takes an average of 5 minutes to prepare, execute, verify, and record evidence, the hypothetical sequential total time is:

\[
11\,664\times5 = 58\,320\ \text{minutes} = 972\ \text{hours}
\]

This equals roughly **121.5 eight-hour workdays**, assuming every test costs the same, with zero test fixes, bug investigations, or environment maintenance. This is a **scale illustration**, not a real project schedule forecast.

Some combinations in the table may be business-invalid, such as store pickup while testing home-delivery fees. **Validity constraints** should be stated so meaningless tests are avoided. Still, cases rejected due to invalid inputs or states may need dedicated tests expecting **safe and proper rejection**, rather than automatically deleting them all.

### 3.1. Adding One Factor Multiplies the Count

Keeping the 11,664 combinations and adding one two-level factor turns the count into `23,328`. Adding one five-level factor gives `58,320`. Every new factor multiplies the scale by its level count.

Example for binary factors:

| Number of factors, 2 levels each | Combinations `2^n` |
| ---: | ---: |
| 5 | 32 |
| 10 | 1,024 |
| 15 | 32,768 |
| 20 | 1,048,576 |
| 30 | 1,073,741,824 |

This model only addresses **single-attempt combinations**; it does not yet count action sequences, detailed data inside each level, or environmental variations. Picking "cart above threshold" as one level does not mean all carts above the threshold are equivalent: item count, post-discount amount, rounding, taxes, and voucher rules can still alter the result.

### 3.2. Counting Combinations with a Small Script

Python can help count a finite model without generating every test case:

```python
from math import prod

dimensions = {
    "customer": 3,
    "cart": 4,
    "voucher": 4,
    "inventory": 3,
    "payment": 3,
    "fulfillment": 3,
    "network": 3,
    "platform": 3,
}

total_combinations = prod(dimensions.values())
print(total_combinations)  # 11664
```

This is a **count over a chosen value model**, not all possible system inputs. If every customer can enter arbitrary-length name or address strings, one cannot replace such a broad value set with a few numbers and call the result "all real-world possibilities."

## 4. Forms of Complexity Simple Multiplication Does Not Count

Combinatorial explosion is only part of the problem. In real systems, complete testing also faces **ordering, state, large data domains, and non-deterministic behavior**.

### 4.1. Action Sequences Create New Paths

Suppose a user has four distinct actions: add item, apply voucher, change address, confirm order. Assuming all four are executed **once each and every order is valid**, there are `4! = 24` permutations. With seven actions, that is `7! = 5,040` permutations.

In a real product, an action can be performed **multiple times**, skipped, or interrupted mid-way. For example:

1. Add item → apply voucher → remove one item → confirm.
2. Apply voucher → log out → log back in → confirm.
3. Click "Pay" twice after network disconnect.
4. Open two tabs, modify cart in tab A, then confirm in tab B.

Each sequence can bring the system to a different state. Factorials only illustrate a very narrow scope; when repetition is allowed, sequence counts keep growing with length and cannot be represented by a short list.

### 4.2. Hidden State and Operation History

Two API requests with **identical payloads** are not guaranteed to yield the same result if server state differs:

- The voucher has already been used once.
- Product price or inventory changed after the user opened the page.
- A previous order is pending payment.
- The access session expired.
- Cache is out of sync with the database.
- A prior transaction already sent a notification but has not marked completion.

Hence, tests must specify **preconditions**, state setup, inputs, execution steps, and **postconditions**. Repeating the same request JSON does not guarantee repeating the exact same test.

### 4.3. Timing, Concurrency, and External Dependencies

An inventory update defect might appear only if two requests both read "1 item remaining" before either writes an order. Thread execution order, database locks, network delays, and response times determine whether a failure surfaces in a particular run.

Similarly, a payment gateway callback may arrive after a timeout notice, arrive twice, or arrive out of order. That scenario is entirely different from "payment succeeds once on a healthy network."

**Practical takeaway:** we cannot just count input fields on a screen. We must model **states, events, execution schedules, and postconditions** for critical areas.

### 4.4. Even Testing Heavily Still Requires a Reliable Oracle

A **test oracle** is the standard or mechanism providing the expected result to compare against the actual result. As test volume grows, the problem is not only execution but also **knowing which answer is right**.

For example, a payment API returns HTTP 200. A test checking only the status code will pass, even if the customer is charged twice or two orders are created. A proper oracle must verify recorded transaction count, order uniqueness, user-facing response, and related side effects.

For recommender systems, generative content, or complex calculations, some outputs lack a single absolute answer. In such cases, we can test **invariants, metamorphic relations, quality standards, statistical properties, or expert evaluations**, while still stating the scope of our conclusions.

## 5. Why Can't We Infer "No Bugs Left" from a Green Test Suite?

A finite test suite provides evidence only for **the observed cases, conditions, and outcomes**.

```mermaid
flowchart TD
    A["Space of possible scenarios"] --> B["Select finite test suite"]
    B --> C["Set up data, environment, build"]
    C --> D["Execute & check against oracle"]
    D --> E{"Result?"}
    E -->|"Fail"| F["Investigate failure/defect and impact scope"]
    E -->|"Pass"| G["Evidence obtained for tested scenarios"]
    G --> H["Risks in untested combinations, states, or environments remain"]
    F --> I["Fix, update tests, and run regression"]
    I --> C
```

This connects to another foundational testing principle: **testing can show the presence of defects, but cannot absolutely prove the absence of all defects**. Finding a failure gives actionable evidence of a problem requiring investigation. When no failure is found, a sounder conclusion is "**no issues were observed within the tested scope and conditions**."

We must distinguish sources of uncertainty:

| Symptom | Why Can Test Results Mislead? |
| --- | --- |
| Trigger condition not tested | Defect at an exact threshold or rare combination does not surface |
| Defective code traversed, but data causes no divergence | Coverage rises while faulty behavior stays hidden |
| Failure happens, but assertions are too weak | Test passes despite corrupted stored data or side effects |
| Test runs in a config different from the release artifact | Evidence does not reflect the artifact being shipped |
| Specification fails to capture real user needs | System passes every spec-based test yet remains unhelpful |
| Bug appears only after extended duration | A short test fails to reflect expirations, resource leaks, or state accumulation |

**"Cannot test exhaustively"** does not mean testing is futile. On the contrary, this constraint makes **choosing the right cases** far more important than counting test cases.

## 6. Running Example: Checkout and Shipping Fee

Consider a hypothetical e-commerce system. These rules are created solely to illustrate test-selection techniques:

> **REQ-CHECKOUT-01:** For orders eligible for domestic standard shipping, the shipping fee is 0 VND if the item subtotal **after valid discounts** is **500,000 VND or higher**; otherwise it is 30,000 VND.
>
> **REQ-CHECKOUT-02:** An order must not be confirmed if the cart is empty or inventory is insufficient at confirmation time.
>
> **REQ-CHECKOUT-03:** When a buyer resends the same order request after a timeout with **the same valid idempotency key**, the system must not create duplicate orders or duplicate payment requests for the same logical transaction.
>
> **REQ-CHECKOUT-04:** When a required login session has expired, the system must not complete unauthorized ordering or cause unintended payment side effects; it should prompt re-authentication.

The above requirements are **exercise assumptions**, not necessarily true for any specific store's policies. Other shipping methods and guest-checkout policies require separate specifications.

### 6.1. If We Only Run the Happy Path, What Gets Missed?

A happy-path scenario is: logged-in customer, 700,000 VND cart, no discount, sufficient inventory, standard shipping, single payment, stable network. This test can pass even if all of the following defects exist:

- Free-shipping condition uses `> 500_000` instead of `>= 500_000`.
- System calculates the fee on the **pre-discount** total, failing when a voucher pulls the total below the threshold.
- Empty cart still creates an order with a 0 VND total.
- Duplicate payment callback creates two orders.
- Out-of-stock right at confirmation still leaves the order in confirmed status.
- Expired login session continues processing unauthorized actions.

Re-running the happy path 100 more times still will not expose these bugs, because it traverses only a narrow slice of the scenario space.

### 6.2. Equivalence Partitioning: Choosing Representatives for a Reason

**Equivalence partitioning** groups values that, based on our understanding of requirements and system handling, we **expect** to lead to the same type of behavior. Rather than testing every integer VND amount, for REQ-CHECKOUT-01 we can partition **post-discount** amounts into:

1. Less than 0: **invalid** if policy forbids negative totals.
2. From 0 to 499,999 VND: fee 30,000 VND, provided the cart has items and ordering is permitted.
3. From 500,000 VND upward: fee 0 VND, within the scope of eligible orders.

Partitions are **hypotheses for test selection**, not proof that every value inside a partition is always processed identically. For example, within the 500,000 VND and above group, overflow errors at very large amounts or bugs from specific discount types can still occur.

### 6.3. Boundary Value Analysis: Checking Where Conditions Flip

With a 500,000 VND threshold, prioritize **499,999**, **500,000**, and **500,001**. Add cases where pre-discount subtotal differs from post-discount subtotal to catch wrong formulas.

| Test ID | Pre-discount Total (VND) | Valid Discount (VND) | Post-discount Total (VND) | Expected Fee | Targeted Risk |
| --- | ---: | ---: | ---: | ---: | --- |
| TC-FEE-01 | 499,999 | 0 | 499,999 | 30,000 | Just below threshold |
| TC-FEE-02 | 500,000 | 0 | 500,000 | 0 | Exactly at threshold |
| TC-FEE-03 | 500,001 | 0 | 500,001 | 0 | Just above threshold |
| TC-FEE-04 | 520,000 | 20,000 | 500,000 | 0 | Post-discount equals threshold |
| TC-FEE-05 | 520,000 | 20,001 | 499,999 | 30,000 | Discount drops total below threshold |
| TC-FEE-06 | 100,000 | 100,001 | Invalid | Reject input | Discount exceeds item price |

**TC-FEE-05** can catch using the pre-discount total instead of post-discount total, while **TC-FEE-02** can catch using `>` instead of `>=`. Two targeted tests accomplish far more than picking dozens of random large totals.

For negative values or wrong data types, the rejection behavior and error codes must be specified in the API contract. Do not arbitrarily treat any random exception as correct behavior if requirements have not specified it.

### 6.4. A Data-Driven Automated Test Example

Suppose the core fee function accepts two validated integer VND amounts:

```python
# shipping.py
def shipping_fee(subtotal_vnd: int, discount_vnd: int) -> int:
    if type(subtotal_vnd) is not int or type(discount_vnd) is not int:
        raise TypeError("Amounts must be integer VND")
    if subtotal_vnd < 0 or not (0 <= discount_vnd <= subtotal_vnd):
        raise ValueError("Invalid monetary values")

    amount_after_discount = subtotal_vnd - discount_vnd
    return 0 if amount_after_discount >= 500_000 else 30_000
```

A concise, repeatable unit test suite:

```python
# test_shipping.py
import pytest
from shipping import shipping_fee


@pytest.mark.parametrize(
    ("subtotal", "discount", "expected"),
    [
        (499_999, 0, 30_000),     # TC-FEE-01
        (500_000, 0, 0),          # TC-FEE-02
        (500_001, 0, 0),          # TC-FEE-03
        (520_000, 20_000, 0),     # TC-FEE-04
        (520_000, 20_001, 30_000),# TC-FEE-05
    ],
)
def test_shipping_fee_boundaries(subtotal, discount, expected):
    assert shipping_fee(subtotal, discount) == expected


def test_discount_cannot_exceed_subtotal():
    with pytest.raises(ValueError):
        shipping_fee(100_000, 100_001)
```

Code examples demonstrate test design, **not an execution record on a real system**. At the integration level, we must also verify that fees on the API, UI, and persisted order all use the same data and policy; unit tests of the formula alone do not verify that coordination.

## 7. Decision Tables: Testing Combinations That Affect Rules

Business conditions are rarely independent. To avoid missing an important interaction, we can use a **decision table**: identify conditions, meaningful combinations, and expected actions. For instance, in a validated order-confirmation flow:

| Condition / Rule | R1 | R2 | R3 | R4 | R5 |
| --- | :---: | :---: | :---: | :---: | :---: |
| Cart has at least one item? | No | Yes | Yes | Yes | Yes |
| Inventory sufficient at confirmation? | — | No | Yes | Yes | Yes |
| Voucher valid and applied? | — | — | No | Yes | Yes |
| Total **after valid discount** ≥ 500,000 VND? | — | — | No | No | Yes |
| **Primary action** | Reject empty cart | Reject out-of-stock | Fee 30,000 VND | Fee 30,000 VND | Fee 0 VND |

The dash "—" means that condition **does not need to be evaluated to determine the described behavior** under the assumed priority rules, not that real data fields are omitted. R3 illustrates that even when no voucher is applied, the post-discount total must still be evaluated per policy. This table **does not list every way voucher errors are communicated**, nor does it replace tests for payment, authorization, or invalid inputs.

Two important questions when designing the table:

1. **Can every combination in the table occur?** For example, if the cart is empty, "inventory sufficient" may have no operational meaning. Specify constraints and clear rejection outcomes.
2. **Is a high-impact rule missing?** For example, a voucher initially valid **expires right before confirmation**, or inventory was sufficient when opening the cart but ran out when writing the order. These events require separate state/timing tests.

This reduces test counts by selecting **meaningful business combinations** while preserving exception testing.

## 8. Pairwise Testing: Cutting Test Counts with Known Limits

Another data-selection method is **pairwise testing**. The goal of a pairwise suite is: for **every pair of factors**, every **valid, in-scope** pair of values from those two factors appears together in **at least one** test.

Pairwise does not require testing every combination of **three, four, or more** factors. The pragmatic hypothesis is that many interaction bugs are triggered by one or two factors; however, **there is no guarantee** that every defect depends on at most two factors.

### 8.1. Small Example: Reducing 27 Combinations to 9 Tests

Suppose we test three independent factors, each with three levels:

- **Browser:** Chrome, Firefox, Edge.
- **Role:** Guest, Member, Admin.
- **Network:** Stable, Slow, Offline.

Testing every combination: `3 × 3 × 3 = 27` cases. The following nine-test set covers **all pairs of levels** between every two factors:

| Test | Browser | Role | Network |
| --- | --- | --- | --- |
| P-01 | Chrome | Guest | Stable |
| P-02 | Chrome | Member | Slow |
| P-03 | Chrome | Admin | Offline |
| P-04 | Firefox | Guest | Slow |
| P-05 | Firefox | Member | Offline |
| P-06 | Firefox | Admin | Stable |
| P-07 | Edge | Guest | Offline |
| P-08 | Edge | Member | Stable |
| P-09 | Edge | Admin | Slow |

Visual check:

- Every **browser–role** pair appears once.
- Every **browser–network** pair appears once.
- Every **role–network** pair also appears once.

We went from **27 down to 9** tests in this hypothetical model, cutting tests by two-thirds while keeping pairwise coverage. However, **Chrome + Member + Offline** is **absent** from the table. If a defect triggers only when **all three** conditions hold simultaneously, this pairwise set can miss it.

**Note:** Some real-world combinations may be prohibited or meaningless. For example, an admin-only tool cannot be "offline yet syncing live orders." The pairwise generator must be supplied with constraints; prohibited values may require rejection tests depending on requirements.

### 8.2. Pairwise Does Not Equal Quality Assurance

Do not interpret "we ran pairwise" as:

- Every **three-way combination** has been tested.
- Every **program path** has executed.
- **Boundary values** of each factor were properly selected.
- Every **historical state** and concurrency bug was reproduced.
- Tests already have **oracles** that catch corrupted data.
- Fewer tests mean high-risk tests can be skipped.

When a particularly critical interaction exists, **add that scenario directly** or raise the combinatorial strength (*t-wise coverage* for three or more factors), though costs will rise. For instance, in payments, **interrupted network + duplicate callback + same idempotency key** must be verified explicitly even if a pairwise suite already exists.

## 9. State Transition and Action-Sequence Testing

Partitioning, boundary values, and pairwise typically focus on **inputs/combinations at a single point in time**. For stateful workflows, we need **state transition testing**.

Example hypothetical payment lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Draft: Create request
    Draft --> Pending: Send payment request
    Pending --> Paid: Confirm success
    Pending --> Failed: Rejected
    Pending --> Pending: Receive callback again / valid retry
    Failed --> Pending: Retry per policy
    Paid --> Paid: Duplicate callback, no extra transaction recorded
```

The model above illustrates only selected states; a real product may also include canceled, refunded, awaiting reconciliation, and other intermediate states.

Test design asks not only "what are the inputs?" but also:

- **What is the starting state?** Draft, Pending, Paid, or Failed?
- **What event occurs?** Initial request, callback, retry, timeout, cancel?
- **Which state transitions are allowed or forbidden?**
- **Which postconditions are invariant?** For example, the same logical payment request never creates duplicate charges.

| Test ID | Prior State | Event | Expected Result |
| --- | --- | --- | --- |
| TC-STATE-01 | Draft | Send valid payment | Transitions to Pending and records appropriate request |
| TC-STATE-02 | Pending | Success callback | Transitions to Paid, recorded only once per policy |
| TC-STATE-03 | Paid | Duplicate success callback | No duplicate order or duplicate payment created |
| TC-STATE-04 | Pending | Client timeout then retry with same valid key | Preserves idempotency, provides a way to query final status |
| TC-STATE-05 | Paid | Request to "pay again" for same logical transaction | No extra charge; response conforms to API contract |

These tests cover paths that static combinatorial suites struggle to express. During execution, control or simulate callback ordering and reconcile data across both the transaction store and order records.

## 10. Using Risk to Decide Which Cases Are Worth Testing First

Because resources are finite, test selection should align with **quality risk**: the impact if a bug occurs, the likelihood of encountering that scenario, and uncertainty about the solution. This is the core of **risk-based testing**.

A simple illustration scores **impact** and **likelihood** on a 1–5 scale, computing `score = impact × likelihood`. Scores only aid **discussion and rough ordering**, not statistical probabilities or objective measurements. Teams must agree on scoring criteria and factor in detectability and recoverability.

| Hypothetical Risk | Impact (1–5) | Likelihood (1–5) | Illustrative Score | Priority Testing Activity |
| --- | :---: | :---: | :---: | --- |
| Confirming more orders than stock under contention | 5 | 4 | **20** | Integration/concurrency tests, verify inventory postconditions |
| Duplicate payment or order after timeout/retry | 5 | 3 | **15** | Idempotency tests, duplicate callbacks, network fault injection |
| Wrong shipping fee at post-discount threshold | 3 | 4 | **12** | Boundary unit tests, API tests, reconcile persisted orders |
| Expired promo code still applied | 3 | 3 | **9** | Decision table, time testing, and voucher rules |
| Misaligned spacing between two buttons on rare devices | 1 | 3 | **3** | Visual check proportional to impact and user segment |

Do not treat a score of "3" as permission to skip accessibility risks if that screen is the sole entry point for users needing assistive technology. Legal, security, safety, and customer commitments can make certain tests **mandatory**, regardless of model scores.

### 10.1. Choosing Techniques by the Failure Mode You Want to Catch

| Risk Type | Suitable Technique | Example |
| --- | --- | --- |
| Wrong comparison operator or threshold | Boundary value analysis | 499,999 / 500,000 / 500,001 VND |
| Missing business cases | Decision table | Valid code but out of stock, expired session |
| Multi-configuration interaction bugs | Constrained pairwise or t-wise | Browser × role × network |
| Ordering and state bugs | State transition testing | Duplicate callback after Paid |
| Concurrency bugs | Concurrency/integration testing | Two orders buying the last item simultaneously |
| Broad/unpredictable input space | Property-based testing, controlled fuzzing | Monetary amounts, input strings, data invariants |
| Usability, experience risks | Task trials with representative users | Buyer recovering payment after network drop |
| Fixes breaking existing behavior | Regression testing | Shipping fee stays right after changing voucher logic |

**Context determines technique:** a financial calculation problem may prioritize arithmetic precision, consistency, and regression; an entertainment feature may prioritize device compatibility and user flow. No single technique set fits every product.

### 10.2. Distributing Across Test Levels

- **Review / static testing:** catch ambiguous specs, missing conditions, and wrong formulas before running code. This reduces how many scenarios require debugging later.
- **Unit testing:** quickly verify isolated formulas, boundaries, and business branches; well suited for automation.
- **Integration testing:** test APIs, data stores, payment gateways, caches, and transactions with representative dependencies.
- **System / end-to-end testing:** verify user flows, including state and postconditions across components.
- **Acceptance / validation:** confirm the system solves the right task and meets users' real operational policies.

Using multiple levels purposefully is usually more effective than merely multiplying tests at one level. For example, 200 fee-calculation unit tests cannot verify **no double-charging** at the payment gateway.

## 11. Additional Techniques to Increase Detection Power

Since exhaustive testing is impossible, every test should carry maximum information. The following approaches help, though each has its own limits.

### 11.1. Property-Based Testing: Checking Properties Across Many Inputs

Instead of writing an individual expectation for every number, we can define **invariants**. For our hypothetical domestic standard shipping policy:

- With `0 <= discount <= subtotal`, the fee must belong to `{0, 30000}`.
- If **post-discount total** does not change, the fee must not change.
- Under identical shipping conditions, if the post-discount total increases from below the threshold to at or above the threshold, the fee must never **increase**.
- The persisted order record and displayed result must use the same fee when input data is unchanged.

A property-based tool can generate many valid inputs to test properties and shrink failing cases. **However:** generating many samples does not automatically cover the entire integer domain or all system states. A wrong or overly weak property can still let defects slip through.

### 11.2. Metamorphic Testing: Comparing Outputs Under Input Transformations

When writing a per-case oracle is difficult, we can check relationships across multiple runs. For instance, if the fee policy depends solely on **post-discount** total and shipping method, then:

> Order A has pre-discount total 520,000 VND and discount 20,000 VND; Order B has pre-discount total 500,000 VND and no discount. If all other shipping conditions match and both are valid, **their shipping fees must be equal**.

This relation detects calculations using the wrong field. However, a broken implementation that always returns 0 VND also satisfies "both fees are equal," so it must be **combined** with tests checking specific expected values.

### 11.3. Fuzzing, Mutation Testing, and Reviews

- **Fuzzing:** feeds numerous mutated, abnormal, or auto-generated inputs to uncover crashes, parser bugs, security flaws, and unforeseen behaviors. Requires bounding inputs, observing postconditions, and managing failing inputs.
- **Mutation testing:** intentionally injects small code changes (e.g., changing `>=` to `>`) to see if tests detect the change. If tests fail to "kill" a meaningful mutant, assertions may be weak. A surviving mutant does not always indicate a real defect; some mutants are equivalent or out of scope.
- **Requirements, design, and code reviews:** can uncover gaps or contradictions before execution. Targeted reading reduces unnecessary tests, though it does not replace running the system.

None of these techniques alone proves a system **has no bugs**. Value comes from combining them by risk type and independent sources of evidence.

## 12. Planning Finite Yet Defensible Testing

A test-selection workflow applicable to a new feature:

```mermaid
flowchart TD
    A["Understand requirements, goals, and risks"] --> B["List input variables, states, and environments"]
    B --> C["Define validity constraints, postconditions, and oracles"]
    C --> D["Select partitions, boundary values, and decision tables"]
    D --> E["Add pairwise/t-wise, state, and concurrency tests as needed"]
    E --> F["Prioritize by impact, likelihood, and cost"]
    F --> G["Execute on designated build & environment"]
    G --> H["Record results, defects, coverage, and limits"]
    H --> I{"Is residual risk acceptable?"}
    I -->|"Not yet"| J["Add tests / fix bugs / clarify requirements"]
    J --> C
    I -->|"Approved"| K["Release with evidence and continue monitoring"]
```

### Step 1 — Define Scope and Testable Requirements

For instance, replace the vague requirement "System handles payments properly" with criteria such as:

- Once a transaction is confirmed and recorded successfully, order status reflects the agreed rules.
- Upon duplicate callbacks for the same logical transaction, no duplicate order or duplicate charge effect is created.
- When out of stock at confirmation time, do not finalize an order violating inventory limits.
- When domestic standard shipping qualifies, the fee is calculated on the post-discount total.

Conditions must be clarified with product owners, engineering, and stakeholders. Clear requirements are prerequisites for designing **oracles** and classifying failures accurately.

### Step 2 — Map Dimensions and Constraints

Identify factors and representative test levels; classify combinations:

1. **Valid and meaningful:** e.g., domestic standard shipping + valid promo code.
2. **Invalid and must be safely rejected:** e.g., empty cart or discount exceeding subtotal.
3. **Impossible by design:** e.g., two mutually exclusive states in the same data field; state the reason rather than miscounting.
4. **Undefined:** e.g., fee rules for store pickup; clarify requirements before inventing an oracle.

### Step 3 — Guarantee Mandatory Cases

Build a risk-based minimum checklist:

- Boundary values and invalid inputs.
- Multi-condition combinations leading to distinct actions.
- State changes occurring after page load but before confirmation.
- Duplicate retries/callbacks and consistency after network errors.
- Authorization, data protection, and compliance requirements.
- Behaviors with prior defects: **regression tests**.

Only then use pairwise/t-wise to add configuration **breadth** while controlling cost.

### Step 4 — Choose Automation Level and Environment

Prioritize **automation** for stable, frequently repeated tests with clear oracles (unit, API, regression). **Manual or exploratory testing** suits new flows, hard-to-specify requirements, usability, and observing unexpected behavior. When many dependencies exist, use focused **integration/system tests** to observe actual postconditions.

Data and environment details to record:

| Attribute | Examples That Must Be Known |
| --- | --- |
| Version | Commit, build, container/artifact, API version |
| Configuration | Fee thresholds, feature flags, promotion policy version |
| Pre-test data | Products, inventory, cart, promo codes, and order history |
| Dependencies | Test payment gateway, DB, queue, cache, timeout simulation |
| Device/network | Platform, browser, latency, and connection state |
| Postconditions | Order count, payment status, inventory changes, notifications, and logs |

If tests run only against a mocked payment gateway, record **the unverified risk regarding real integration or representative environments**. Also avoid casually using sensitive real payment or customer data in tests.

### Step 5 — Track Changes and Unresolved Risks

Each critical requirement should link to:

**Requirement ID → Test ID → Environment/Build → Result → Related Defects → Release Decision.**

When changing fee tiers, adding payment methods, or fixing retry bugs, evaluate impacted tests and run **risk-based regression**. Old suites may no longer suffice if state models and user assumptions have changed.

## 13. How Do We Measure Coverage Without Exhaustive Testing?

Do not collapse all coverage types into one number. Each metric answers a different question:

| Metric | Interpretation | Limitation That Must Be Stated |
| --- | --- | --- |
| **Requirement coverage** | In-scope requirements have linked tests or verification activities per measurement definition | Linking a test does not prove all scenarios inside the requirement were tested |
| **Statement coverage** | Percentage of statements executed per tool measurement | Does not prove conditions are right for all values |
| **Branch coverage** | Decision branches executed | May miss boundary values and multi-condition interactions |
| **Pairwise coverage** | Proportion of valid two-factor level pairs appearing in the test suite | Does not prove three-factor combinations or state sequences |
| **State/transition coverage** | States/transitions in the model that were tested | Model may omit real states or long sequences |
| **Risk coverage** | Extent to which key risks have appropriate tests and evidence | Depends on quality of risk identification, evaluation, and updates |
| **Pass rate** | Proportion of tests passing within the **executed set** on a specific build | Does not reflect unwritten tests, skipped tests, or weak oracles unless reported separately |

**Example:** 9 tests from the pairwise table in section 8 are run and all pass. If all pairs to be tested are valid and the table is complete, we can report **100% pairwise coverage within the selected 3-factor model**. Do not report "100% of all browser–role–network combinations" because 18 three-factor combinations were not run.

In a report of **60 passing tests / 65 executed tests**, the pass rate within executed tests is `60/65 ≈ 92.3%`. Yet we must also state **how many tests were not run or skipped**, which risks the failures affect, and whether tests ran on the right artifact.

### 13.1. Example of an Honest Test Report

> **Hypothetical build:** `checkout-2026.12.14-rc1`  
> **Tested:** shipping fees at key boundaries, valid/invalid promo codes, empty cart, out of stock, basic payment states, duplicate callbacks in the test environment.  
> **Hypothetical results:** 42/44 tests passed; two failures in the post-timeout retry flow are under investigation.  
> **Incompletely verified scope:** consistency under multi-instance load and interaction with the real payment gateway under intermittent networks.  
> **Risk assessment:** 42/44 cannot be used to infer it is safe to release; the impact of the two failures and release-acceptance conditions must be reviewed.

These figures **illustrate reporting style**, not actual executed results. Presenting this way informs decision-makers **how far the evidence reaches** and **what is still missing**.

### 13.2. Exit Criteria Are Not "Tested Everything"

In most projects, sensible stopping criteria are agreed upon **before and during testing**, based on:

- **High-risk** requirements and scenarios have sufficient evidence on the target build.
- Severe defects are fixed or remaining risks are accepted by an authorized stakeholder.
- Pass rates, coverage, and regression checks meet justified, defined thresholds.
- No unverified changes remain in critical parts of the release.
- Documented limitations, deployment/rollback guides, and post-release monitoring plans exist.

**No single coverage percentage or "standard" test count suffices to guarantee quality for every product.** A bank, medical device, game, or internal tool has different risk tolerances; context-driven testing optimizes resources while upholding quality accountability.

## 14. When Is Exhaustive Testing or Formal Proof Feasible?

The principle "exhaustive testing is impossible" **is not an absolute statement for every program**:

- **Very small finite domain:** a function taking two Booleans has four combinations; if behavior is pure and assumptions are controlled, all four can be tested.
- **Small rule table:** a decision table with finite conditions and few states can execute all valid combinations.
- **Bounded state model:** analysis techniques or **model checking** can inspect all states within a **finite model and declared assumptions**.
- **Formal proof / invariant checking:** in certain systems, properties can be proven under explicit mathematical models and assumptions instead of running every concrete test.

Yet even after exhaustively testing or proving **a model**, we must still ask: does the model accurately reflect requirements? Do real configurations obey assumptions? Are there integration, environment, or user-need errors outside scope?

This explains why **"infeasible in most systems"** is more accurate than saying "exhaustive testing is always impossible."

## 15. Practice Exercises

### Exercise 1 — Calculating Combination Scale

A login screen has four factors:

- Role: 3 levels.
- Device: 4 levels.
- Connection state: 3 levels.
- Account status: 5 levels.

**Questions:** How many theoretical combinations exist assuming independent factors? If a 3-state OTP factor is added, what is the new total? Why do those numbers still not reflect every scenario?

**Reference Answer:** `3 × 4 × 3 × 5 = 180`. With a 3-level OTP factor added: `180 × 3 = 540`. These represent only value combinations at a single point in time, excluding login sequences, retries, expiration timing, configurations, and invalid combinations.

### Exercise 2 — Which Test Catches a Threshold Operator Bug?

A developer mistakenly writes `> 500_000` instead of `>= 500_000` when calculating free shipping. The tester only runs post-discount orders of 200,000, 400,000, and 900,000 VND.

**Questions:** Why can all three tests pass? Which test should be added first?

**Reference Answer:** The chosen values do not distinguish the two operators: below 500,000 both charge a fee, and above 500,000 both give free shipping. Adding **exactly 500,000 VND** is the top priority to expose the discrepancy; also add 499,999 and 500,001 to verify surrounding boundaries.

### Exercise 3 — Is Pairwise Enough?

The pairwise suite in section 8 has 9 passing tests, yet a defect only occurs under **Chrome + Member + Offline**.

**Questions:** Why did pairwise miss it? What should be done if that combination carries high risk?

**Reference Answer:** A pairwise table covers **pairs**, not all **triples**. Simply add a specific test for Chrome + Member + Offline (if valid and meaningful), or apply a constrained 3-wise strategy when many three-way interaction risks exist. The test must have a proper oracle, e.g., offline mode neither leaks data nor writes corrupted state.

### Exercise 4 — Selecting Tests with Time for Only Five Cases

Suppose we must pick the **first five tests** for the domestic standard shipping policy. Known risks include wrong threshold, using pre-discount total, accepting empty carts, and completing orders when out of stock.

**Proposed justified test set:**

1. Post-discount total **499,999** → fee 30,000 VND.
2. Post-discount total **500,000** → fee 0 VND.
3. Pre-discount total 520,000, discount 20,001 → post-discount total 499,999, fee 30,000 VND.
4. Empty cart → reject order creation.
5. Non-empty cart with insufficient stock **at confirmation time** → reject and create no invalid payment side effects.

Do not call this a "complete test suite." When time permits, add 500,001, expired promo codes, concurrency, retries, and integration environments based on risk.

### Exercise 5 — Interpreting a Quality Report

A team reports "1,500 automated tests passed 100%, 95% branch coverage" but has not tested duplicate payment callbacks after a timeout.

**Questions:** What can and cannot be concluded? Write two honest reporting sentences.

**Reference Answer:** "On the recorded build and environment, all 1,500 tests in the current suite passed, with 95% measured branch coverage." "Insufficient evidence exists for idempotency when duplicate payment callbacks arrive after a timeout; dedicated testing and assessment of duplicate charge or duplicate order risks are required before the release decision."

### Exercise 6 — Distinguishing Model Limits from Execution Bugs

A system has only four valid configurations per specification, and the QA team tested all four. In real usage, errors occur when multiple users update simultaneously.

**Question:** Is the claim "we did exhaustive testing" true or false?

**Reference Answer:** It may be **true within the scope of the four modeled configurations**, but **false for overall system behavior** if the model omitted operation ordering and concurrency. Risk scope must be expanded to add state transition models and concurrency postconditions.

## 16. Checklist Before Saying "Testing Is Sufficient"

- [ ] Clearly defined **requirements, users, goals, and context** to verify.
- [ ] Listed key input dimensions, data, states, configurations, and environments.
- [ ] Identified **valid, invalid-to-reject, and impossible** combinations.
- [ ] Checked **boundary values**, business conditions, and high-impact interactions.
- [ ] Considered **pairwise/t-wise** without relying on it to replace high-risk scenarios.
- [ ] Evaluated **action sequences, callbacks/retries, timing, and concurrency** where relevant.
- [ ] Each test has appropriate **expected results, postconditions, and oracles**.
- [ ] Coordinated **unit, integration, system, acceptance**, or other testing activities based on where risks live.
- [ ] Recorded **build, data, environment, results, and defects** in a traceable manner.
- [ ] Coverage reports state exact **denominators and measurement scope**, never using one percentage to imply everything was tested.
- [ ] Maintained a list of **unverified risks** and acceptance/mitigation decisions by authorized stakeholders.

---

## Key Takeaways

**Exhaustive testing of all combinations is impossible in most systems** because possibilities grow as the product of factors, while state, ordering, timing, concurrency, and environment dependencies expand that space further. **Running many tests or achieving high coverage does not mean zero defects remain.** The effective approach is choosing a finite test suite **with justification**: prioritize requirements and risks, use equivalence partitioning and boundary value analysis for data, decision tables and pairwise for interactions, state testing for stateful workflows, and add invariants and integration testing where needed. Finally, state precisely **what was verified, on which build, with what evidence, and which risks remain**.
