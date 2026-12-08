# Standard Examples, Edge Cases, and Invalid Inputs

> **Chapter:** Problems and Specifications  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting to how programs operate on operating systems, networks, databases, and real-world problems.

Suppose a shipping-fee calculation function returns **15,000 VND** for a 500-gram parcel. Is that result correct? If so, will the function be right for a 1,000-gram parcel, a 1,001-gram parcel, 0 grams, or an input string `"500"`? A correct answer on a familiar case does not yet give us the answer.

When turning requirements into programs, we need to specify clearly **which inputs are accepted**, **which results are correct**, and **how the system must react to out-of-domain inputs**. Three groups of test cases—*standard examples*, *edge cases*, and *invalid inputs*—help check three different aspects of a specification.

After this lesson, you can:

1. Write specifications for inputs, outputs, preconditions, processing rules, and error behavior of a feature.
2. Distinguish standard examples, edge cases, invalid inputs, and valid cases returning "not found."
3. Select test cases using **equivalence partitioning** and **boundary value analysis**.
4. Build test tables with expected results derived **independently from the specification**.
5. Write automated tests and explain the limits of evidence provided by tests.
6. Apply test-case selection when studying algorithms, data structures, information representation, operating systems, networks, and databases.

## 1. From Natural-Language Problem to Testable Specification

The requirement "Calculate shipping fee by weight" is insufficient for consistent programming. One developer might assume 1 kg is free, another charges a flat fee; one allows weight 0, another rejects it. Without agreed rules, it is hard to distinguish a **programming bug** from an **unclarified requirement**.

A good specification must answer:

| Component | Question | Details to clarify |
|---|---|---|
| Inputs | What parameters exist, with what types and units? | Integer grams, not floating-point kilograms |
| Validity domain | Which values are meaningful for the feature? | From 1 to 50,000 grams, inclusive of both endpoints |
| Outputs | What does the function return, in which unit? | An integer representing Vietnamese dong (VND) |
| Rules | How are thresholds evaluated? | 1,000 grams belongs to the first fee tier |
| Error behavior | How are wrong types or out-of-domain inputs handled? | Reject with a specified exception type |
| Scope | What is excluded from consideration? | No promotions, delivery zones, or insurance yet |

The specification must be consistent across **preconditions** (conditions on inputs), **postconditions** (guarantees on outputs on success), and the **error contract** (what happens when inputs fail the conditions).

In practice there are two common design choices:

- **Function operates only on the valid domain:** the caller must uphold preconditions; behavior outside the domain may be unspecified. Do not assume the function must check and report errors.
- **Function validates inputs at the boundary:** the contract also specifies returned errors or exceptions on invalid data.

This lesson chooses the second option so both success and rejection behavior can be tested. In a real system, an API may translate exceptions into HTTP responses; that translation rule belongs to the **API-layer specification**, not naturally inferred from a Python function.

### 1.1. Sample Specification: `shipping_fee(weight_grams)`

Suppose a store uses the following **illustrative** rules, without yet considering delivery destination:

- Input `weight_grams` must be a **Python integer of exact type `int`**, from **1** to **50,000** grams (inclusive of both endpoints). The specification intentionally rejects `bool`, even though in Python `bool` is a subclass of `int`.
- If **1 ≤ weight ≤ 1,000**, the fee is **15,000 VND**.
- If **1,001 ≤ weight ≤ 5,000**, the fee is **25,000 VND**.
- If **5,001 ≤ weight ≤ 50,000**, the fee is **45,000 VND**.
- On wrong data type, the function must raise **`TypeError`**; if an integer is outside the valid range, the function must raise **`ValueError`**.
- On success, return a non-negative integer in **VND**. There is no rounding, tax addition, discount, or unit conversion step.

In mathematical notation, with valid input domain \(D=\{w\in\mathbb{Z}\mid 1\leq w\leq 50000\}\):

\[
f(w)=
\begin{cases}
15000 & \text{when } 1\leq w\leq 1000,\\
25000 & \text{when } 1000<w\leq 5000,\\
45000 & \text{when } 5000<w\leq 50000.
\end{cases}
\]

Note that \(f(w)\) **only describes outputs for valid inputs**; out-of-domain inputs follow the error contract above. Explicitly writing \(\leq\) and \(<\) prevents disputes over 1,000 and 5,000 grams.

## 2. Three Test Case Groups and Their Purposes

### 2.1. Standard Examples: Confirming the Normal Flow

A **standard example** is a valid case representing normal behavior of the feature. It helps readers understand how rules apply and provides a "reference point" to cross-check outputs.

For the fee specification:

| Standard example | Why chosen | Expected result |
|---|---|---|
| 350 grams | Represents light tier | 15,000 VND |
| 2,400 grams | Represents medium tier | 25,000 VND |
| 12,000 grams | Represents heavy tier | 45,000 VND |

If we only test 350 grams, we have no evidence that the other two tiers are implemented correctly. Even if we test all three values, we still do not know whether the function handles **exact thresholds** properly.

A standard example is chosen deliberately, not necessarily at random. It should represent a **meaningful rule or processing branch**.

### 2.2. Edge Cases: Where Conditions Easily Off-by-One

**Edge cases** lie at or adjacent to the boundaries of an input domain, a partition, a resource limit, or a branch transition. Bugs here often stem from using `<` instead of `<=`, forgetting empty sequences, miscomputing the last index, or missing a state transition.

With integer grams, around threshold 1,000 test **999, 1,000, 1,001**; around 5,000 test **4,999, 5,000, 5,001**. Both global domain boundaries need **0, 1, 2** and **49,999, 50,000, 50,001**. If data is continuous, choosing "near-boundary" values must account for measurement precision and rounding rules; you cannot mechanically add/subtract 1 for every data type.

Examples:

| Test point | Input | Expected result | Reason |
|---|---:|---|---|
| Below valid domain | 0 | `ValueError` | No 0-gram parcel under this contract |
| Start of valid domain | 1 | 15,000 | Verifies lower endpoint is included |
| Just before first threshold | 999 | 15,000 | Checks before threshold |
| Exactly at first threshold | 1,000 | 15,000 | Endpoint still belongs to light tier |
| Just after first threshold | 1,001 | 25,000 | Transitions to medium tier |
| Just before second threshold | 4,999 | 25,000 | Checks before threshold |
| Exactly at second threshold | 5,000 | 25,000 | Endpoint still belongs to medium tier |
| Just after second threshold | 5,001 | 45,000 | Transitions to heavy tier |
| Upper endpoint | 50,000 | 45,000 | Largest accepted value |
| Just outside upper endpoint | 50,001 | `ValueError` | Must be rejected |

A **boundary value can be valid or invalid**. "Boundary" describes the *location of the test case*, while "valid" describes the *input's relationship to the specification*; those are two orthogonal classification axes.

### 2.3. Invalid Inputs: Testing Rejection Behavior

**Invalid inputs** violate data types, value ranges, formats, inter-field relationships, or a specified precondition. What needs checking is not just "the function fails to compute a fee", but that **it rejects in the specified way** rather than silently guessing how to interpret the data.

| Input | Violated condition | Expected result |
|---|---|---|
| `-2` | Negative integer, out of domain | `ValueError` |
| `0` | Below minimum value | `ValueError` |
| `50001` | Above maximum value | `ValueError` |
| `"1000"` | String instead of integer | `TypeError` |
| `1000.0` | Float instead of integer | `TypeError` |
| `None` | No integer value provided | `TypeError` |
| `True` | Boolean explicitly excluded in specification | `TypeError` |

In particular, `"1000"` **may be a valid string at a UI layer accepting text input**, yet invalid for a **core function** accepting integers. The string-to-integer parsing layer needs its own contract: whether spaces are allowed, commas vs. dots, whether `"1e3"` is accepted, and how overflow or unexpected characters are handled. Never silently coerce strings inside the core function if the specification forbids it.

Similarly, a **valid input returning "not found"** is not necessarily an invalid input. For example, searching for key 27 in a valid list that lacks 27 may return `-1` under the search contract; that is a **valid result**, not a data-type error.

## 3. Equivalence Partitioning: Choosing Few Cases in the Right Places

Testing every integer from 1 to 50,000 is feasible in a tiny example, but in real systems the input domain is often enormous or multi-dimensional. Instead of picking test cases by gut feeling, we **partition into classes** whose members are expected, under the specification model, to behave alike.

For the fee function:

| Class | Condition | Representative | Output / behavior |
|---|---|---|---|
| V1 | Integer from 1 to 1,000 | 350 | 15,000 |
| V2 | Integer from 1,001 to 5,000 | 2,400 | 25,000 |
| V3 | Integer from 5,001 to 50,000 | 12,000 | 45,000 |
| I1 | Integer less than 1 | −2 | `ValueError` |
| I2 | Integer greater than 50,000 | 50,001 | `ValueError` |
| I3 | Type other than true `int` | `"1000"`, `None`, `True` | `TypeError` |

**V** denotes valid classes, **I** denotes invalid classes. Grouping multiple wrong types into I3 fits the contract "all raise `TypeError`"; we can still subdivide it to catch implementation bugs specific to Booleans, strings, or floats. A good partitioning must satisfy:

1. **Coverage:** every input in scope belongs to at least one class.
2. **Disjointness:** classes in the same partition do not overlap on any input.
3. **Same expected behavior:** grouped elements genuinely follow the same key rule for the test objective.

Equivalence partitioning **does not guarantee every element in a class works properly**; it is a sampling technique assuming homogeneous behavior. Therefore, it is normally paired with boundary value analysis. If an implementation has a hidden branch at 20,000 grams, the three representatives above might miss it.

### 3.1. Multi-Field Specifications: Classes Also Depend on Relationships

Consider a delivery scheduling feature with `start` and `end`. Both can be individually valid timestamps, yet the pair `start > end` violates "start no later than end." Checking each field **individually** is therefore insufficient.

Under the rule **`start <= end`**:

- `start < end`: valid pair with positive duration.
- `start == end`: boundary case; whether it is valid must be specified.
- `start > end`: invalid under this contract.

If an API requires positive duration (**`start < end`**), the equal pair becomes invalid. The word "boundary" does not decide the answer by itself; the **specification** decides.

## 4. Boundary Value Analysis: Testing Before, At, and After Thresholds

Whenever a rule like `x <= T`, `x < T`, `x >= T`, or `x > T` appears, programmers easily pick the wrong comparison operator. With integer inputs and step size 1, the triplet **`T−1, T, T+1`** catches many such bugs.

For example, if an author writes mistakenly:

~~~python
# Violates spec: 1000 grams must cost 15000.
if weight_grams < 1000:
    return 15000
~~~

The 350-gram case still passes, but **1,000 grams** mistakenly falls into the second tier. Thus, testing one representative per class cannot replace testing right at thresholds.

### 4.1. Know Whether a Data Type Is Discrete or Continuous

| Boundary type | Near-boundary selection | Notes |
|---|---|---|
| Countable integers | `T−1, T, T+1` | Fits when smallest unit is 1 |
| Array indices | `0, 1, n−2, n−1, n` if meaningful | Distinguish last element and out-of-bounds index |
| String length | Empty, 1 char, max, over max | "Character" must be defined as byte, code point, or grapheme cluster |
| Floating-point numbers | Values near threshold per precision / rounding rule | Do not blindly use `T±1` |
| Dates and times | Just before, right at, just after timestamp | Define time zone and interval rules |
| Capacity / limits | One unit under, exact limit, one unit over | Is the unit bytes, records, or requests/second? |

If an out-of-domain value is expected to fail, check the **exact error type** and post-rejection system state, not just a loose Boolean check like "did not return a fee."

### 4.2. Boundaries Are Not Just Min/Max Values

Beyond domain endpoints, boundaries also occur when:

- A program **switches branches**, e.g., fee tiers at 1,000/1,001 grams.
- A collection transitions from **empty to non-empty**, or from one element to multiple elements.
- A buffer becomes full or overflows; a result page hits exact page size.
- A state transitions from **unauthenticated to authenticated** or from **valid to expired**.
- Two events occur simultaneously, in order, or in reverse order, such as cancelling a request just as a response arrives.

Hence, "boundary analysis" is not just picking negative numbers, 0, and huge numbers; it requires spotting the system's **rule transition points**.

## 5. Reference Implementation Strictly Based on the Specification

The following Python 3 code suffices for manual checking or `unittest`. Conditions run in order: verify type, verify value domain, then determine fee tier.

~~~python
def shipping_fee(weight_grams: int) -> int:
    """Compute fee (VND) for integer grams in [1, 50_000].

    TypeError: input does not have exact type int.
    ValueError: integer outside valid range.
    """
    if type(weight_grams) is not int:
        raise TypeError("weight_grams must be an integer number of grams")
    if not (1 <= weight_grams <= 50_000):
        raise ValueError("weight_grams must be in [1, 50000]")

    if weight_grams <= 1_000:
        return 15_000
    if weight_grams <= 5_000:
        return 25_000
    return 45_000


print(shipping_fee(350))    # 15000
print(shipping_fee(1_000))  # 15000
print(shipping_fee(1_001))  # 25000
print(shipping_fee(5_001))  # 45000
~~~

Because of `type(weight_grams) is not int`, `True` and `1000.0` are rejected, even though `True == 1` and `1000.0 == 1000` in some Python comparisons. This is a **decision of the sample specification**: another system may allow floats or string parsing, but must document that clearly and update both code and tests.

### 5.1. Determining Expected Results Before Running the Program

For testing to be meaningful, we need a **test oracle**: an authoritative source determining the correct result. Here, the oracle is the **agreed fee rule table**, not the return value of the function under test itself.

If we write:

~~~python
# Low-value test example: comparing the function only against itself.
assert shipping_fee(1000) == shipping_fee(1000)
~~~

then a function computing the wrong fee at 1,000 grams would still pass easily. A useful test must compare against **15,000** from the specification or against a trusted independent calculation.

## 6. Turning the Case Table into Automated Tests

The test suite below covers standard examples, tier-transition boundaries, domain boundaries, and rejected input groups. Place `shipping_fee` above and the snippet below in the same Python 3 file to practice. Each expected value is written explicitly for readers to verify.

~~~python
import unittest


class TestShippingFee(unittest.TestCase):
    def test_representative_valid_cases(self):
        cases = [
            (350, 15_000),
            (2_400, 25_000),
            (12_000, 45_000),
        ]
        for weight, expected in cases:
            with self.subTest(weight=weight):
                self.assertEqual(shipping_fee(weight), expected)

    def test_threshold_boundaries(self):
        cases = [
            (999, 15_000),
            (1_000, 15_000),
            (1_001, 25_000),
            (4_999, 25_000),
            (5_000, 25_000),
            (5_001, 45_000),
        ]
        for weight, expected in cases:
            with self.subTest(weight=weight):
                self.assertEqual(shipping_fee(weight), expected)

    def test_domain_boundaries(self):
        self.assertEqual(shipping_fee(1), 15_000)
        self.assertEqual(shipping_fee(2), 15_000)
        self.assertEqual(shipping_fee(49_999), 45_000)
        self.assertEqual(shipping_fee(50_000), 45_000)

    def test_integer_out_of_range(self):
        for weight in (-2, -1, 0, 50_001, 70_000):
            with self.subTest(weight=weight):
                with self.assertRaises(ValueError):
                    shipping_fee(weight)

    def test_wrong_input_type(self):
        for weight in ("1000", 1000.0, None, True, False):
            with self.subTest(weight=repr(weight)):
                with self.assertRaises(TypeError):
                    shipping_fee(weight)

    def test_fee_never_decreases_on_selected_valid_inputs(self):
        samples = [1, 999, 1000, 1001, 5000, 5001, 50_000]
        fees = [shipping_fee(weight) for weight in samples]
        self.assertEqual(fees, sorted(fees))


if __name__ == "__main__":
    unittest.main()
~~~

These test statements are runnable example code, not a report of executed runs. Placed in one file, `if __name__ == "__main__": unittest.main()` runs the tests. `subTest` shows which specific input failed when multiple cases share one test method.

Checking "fee never decreases" is a useful **property**: as weight increases within the valid domain, the fee in the sample table should not drop. However, checking only that property is insufficient: a function always returning 45,000 also never decreases, yet gets the first two tiers wrong. Hence, combine **properties** with **specific expected values**.

### 6.1. Why "Checking That an Exception Was Raised" Is Not Enough

If the contract requires `TypeError` for wrong types yet the program raises `ValueError`, the test must fail. If an API requires structured error payloads, tests must also verify error codes, the `field` attribute, or returned content per contract.

For example, when an HTTP layer requires invalid inputs to return status **400** and JSON with `error_code`, that is a **separate contract to verify**. Do not assume "any exception becomes HTTP 400"; a system may specify 422 or a different error structure.

## 7. Designing a Test Matrix from the Specification

Before writing code, create a matrix listing conditions, concrete inputs, and expected outcomes:

| ID | Group | Input | Expected | Intent |
|---|---|---|---|---|
| N01 | Standard | 350 | 15,000 | Light-tier rule |
| N02 | Standard | 2,400 | 25,000 | Medium-tier rule |
| N03 | Standard | 12,000 | 45,000 | Heavy-tier rule |
| B01 | Lower bound | 1 | 15,000 | Smallest valid weight |
| B02 | Tier boundary | 1,000 | 15,000 | Includes light-tier upper endpoint |
| B03 | Tier boundary | 1,001 | 25,000 | Starts medium tier |
| B04 | Tier boundary | 5,000 | 25,000 | Includes medium-tier upper endpoint |
| B05 | Tier boundary | 5,001 | 45,000 | Starts heavy tier |
| B06 | Upper bound | 50,000 | 45,000 | Largest valid weight |
| I01 | Out of domain | 0 | `ValueError` | Below limit |
| I02 | Out of domain | 50,001 | `ValueError` | Above limit |
| I03 | Wrong type | `"1000"` | `TypeError` | Do not auto-coerce strings |
| I04 | Wrong type | `True` | `TypeError` | Do not confuse Boolean with grams |

A good matrix provides bidirectional traceability: **which test cases cover each key rule?** and **which rule does each test case verify?**. If you cannot answer both, you might write many tests yet miss core parts of the specification.

### 7.1. Coverage Checks Differ from Counting Cases

100 random cases in 100–900 grams may all traverse the same branch. Conversely, a few cases chosen right at thresholds can catch `<`/`<=` bugs. Common complementary coverage metrics include:

- **Requirement coverage:** which clauses of the spec have test cases?
- **Equivalence-class coverage:** is there a representative for each major class?
- **Boundary coverage:** have before, at, and after each threshold been tested?
- **Code branch coverage:** have the branches in the implementation been executed?

High coverage **does not equal complete correctness**. Even 100% branch coverage still does not guarantee the program handles every data or state combination rightly.

### 7.2. With Multiple Parameters, Prioritize Important Interactions

In a real shipping feature, fees may also depend on region, delivery method, customer tier, and promo codes. Total combinations grow rapidly. You can start by:

1. Testing each parameter individually across valid and invalid classes.
2. Testing each parameter's boundaries.
3. Testing **high-risk combinations**, e.g., weight near a threshold with an expired promo code, or changing region alongside tier transitions.
4. If needed, using **pairwise** testing to cover value pairs across parameters, without treating it as a guarantee for all three-way or higher interactions.

Do not pack too many violations into one input and guess which error "ought" to appear, unless the specification defines **error-check priority order**. For example, `shipping_fee("50001")` has the wrong type before integer range is even considered; the right outcome is `TypeError` per the sample contract.

## 8. Distinguishing Edge Cases, Invalid Inputs, and Environment Failures

These three groups are sometimes mixed together in test reports:

| Situation | Appropriate classification | Testing purpose |
|---|---|---|
| Valid list that happens to be empty | Can be a **valid boundary case** | Does the algorithm handle size 0 properly? |
| List required non-empty by contract yet passed empty | **Invalid input**, also at boundary | Is it rejected properly? |
| Search key absent from a valid list | **Valid "not found" result** | Does it return the "absent" convention? |
| Unsorted sequence passed to binary search requiring ascending order | **Precondition violation** | Does the caller meet the contract? |
| Database disconnects during lookup | **Environment / dependency failure** | Does the system react per error policy? |
| Network response arrives past timeout deadline | **Time boundary or dependency failure** | Does the system terminate/retry per contract? |

The situations above can co-occur, yet each case needs a **clear test objective**.

### 8.1. Example with a Search Algorithm

Suppose `binary_search(items, target)` requires `items` sorted ascending, returning any index holding `target` or `-1` if not found:

- `items=[]`: if the specification allows it, this is a **valid boundary case**, and the result is `-1`.
- `items=[3]`, search 3: valid size-1 case, returns index 0.
- `items=[1, 2, 4]`, search 3: valid case with a **negative result**, returns `-1`.
- `items=[2, 1, 4]`, search 2: input **violates the precondition**; do not use its output as evidence that the algorithm fails on its promised domain.
- `items=[1, 3, 3, 3, 5]`, search 3: if the specification only asks for **a valid position**, tests should verify the index is in `1, 2, 3` and the value at that index equals 3; do not demand the first index if unspecified.

The duplicate-elements example shows **expected results must follow the specification closely**. A test that accidentally asserts an unpromised rule can raise false alarms.

### 8.2. Example with a Data Structure

For a *stack* with `push` and `pop`, specify clearly:

- `pop` on an empty stack: is calling it permitted, and if so does it return `None`, an error code, or raise an exception?
- `push` when full: does the stack have bounded capacity? If so, how does it react at/above capacity?
- LIFO order: after `push(A)`, `push(B)`, `pop()` must yield **B**, while empty data may need a different rule.

These are all specification issues; no single behavior is universally right for every stack and API.

## 9. Connections to Data Representation, Operating Systems, Networks, and Databases

### 9.1. Information Representation: Text Length Must State Units

"Name at most 20 characters" is imprecise without defining "character" as **UTF-8 bytes**, **Unicode code points**, or **user-perceived grapheme clusters**.

In Python 3:

~~~python
text = "á"
print(len(text))                  # 1 Unicode code point
print(len(text.encode("utf-8")))  # 2 bytes
~~~

With combining-character strings (base letter + accent), the number of code points can also differ from visible characters. When testing a length-20 boundary, lock in the unit and normalization rules first. Otherwise, two programs can both be "right" under two different interpretations.

### 9.2. Numeric Representation and Arithmetic

For fixed-width integers, test maximum, minimum, and operations risking overflow under the contract. For floating-point numbers, do not rely on `0.1 + 0.2 == 0.3` as a general invariant because binary representation has rounding error. When a specification demands financial exactness, store integers in the smallest currency unit or use a suitable decimal type.

"Invalid" depends on the contract: float `1000.0` is a type error for the sample shipping-fee function, yet completely valid for another function accepting floats.

### 9.3. Operating Systems and Concurrent Programs

For a buffer of capacity `N`, typical boundaries are **0**, **1**, **N−1**, **N**, and attempting to add the **(N+1)**-th item. However, what happens when full must be specified: block waiting, drop data, return an error, or overwrite the oldest item?

In multi-threaded programs, tests must also account for **event ordering**: one thread checking "buffer has space" while another thread writes can invalidate the first thread's check. Concurrency testing cannot be derived solely from an input-value table; state and synchronization must be modeled.

### 9.4. Networks and APIs

Systems receiving packets or HTTP requests can distinguish:

- **Valid request:** all fields present, right types, satisfies business rules.
- **Missing/malformed fields:** e.g., missing `weight_grams`, sending a string instead of a number per JSON schema.
- **Over-limit request:** payload byte count exceeds published maximum size.
- **In-flight failure:** dropped connection, slow dependent service, or service down.

Success, authentication errors, data errors, and timeouts can map to different response codes. Tests must follow the **specific API contract**, including whether operations may be retried and whether retries cause duplicate effects.

For example, if an order-creation API receives the same request twice due to a timeout retry, the expected outcome depends on the **idempotency** policy. Omitting that policy leaves "duplicate send" tests without a reliable expected result.

### 9.5. Databases

When persisting `weight_grams` in a database, distinguish **application-layer constraints** from **database constraints**. If a UI blocks `0` yet direct DB writes still insert `0`, data integrity can break.

Common cases to test:

- Does a **NOT NULL** column reject `NULL`?
- Does a column with **CHECK(weight_grams BETWEEN 1 AND 50000)** reject 0 and 50,001?
- Does a **UNIQUE** key reject duplicate records per declared policy?
- Does a **FOREIGN KEY** block references to non-existent parent records when enabled?

Define expectations according to the actual DBMS and configuration in use. An SQL exception, an API validation error, and a UI message can represent the **same violation**, yet must be tested at the right layer.

## 10. Common Mistakes When Designing Test Cases

| Mistake | Why it causes problems | Fix |
|---|---|---|
| Testing only one easy example | Misses other branches and tier thresholds | Pick representatives for every equivalence class |
| Testing only min/max values and ignoring internal thresholds | Misses `<`/`<=` bugs at rule transition points | List all rule transition points; test before/at/after |
| Assuming empty input is always invalid | Many functions include empty in their valid domain | Define the input domain before classifying |
| Silent type coercion | Masks vague contracts and upstream data bugs | Specify which layer converts and which rejects |
| Labeling every `-1` or `None` as an error | Confuses "not found" result with invalid input | Explicitly separate outcome statuses and errors |
| Using the function's own output as expected result | Faulty behavior validates itself | Derive expectations independently from requirements |
| Checking "raises an error" without checking error type | Can hide the wrong error branch | Verify error type/code and related state |
| Packing too many invalid inputs into one case | Hard to tell which constraint is actually being tested | Split cases by goal or specify error priority order |
| Concluding "tested enough" from high branch coverage | Coverage does not prove correctness for all values | Combine requirements, boundaries, adversarial data, and properties |

### 10.1. Avoid Writing Tests Dependent on Unpromised Implementation Details

Suppose a search specification says "return **an** index containing the element." If a test forces returning the **first occurrence**, it locks down a detail outside the contract. When a valid implementation changes, the test falsely fails even though users are unaffected.

Similarly, if an API only specifies an error code, avoid asserting exact punctuation in an error message string that may change, unless the message format is part of the public contract.

### 10.2. Ordinary Tests Are Not a Universal Proof

Even if all cases above pass, a bug appearing only at 17,777 grams or under two concurrent requests could still slip through. To boost confidence, add:

- **Property-based testing:** generate many valid inputs and verify invariants, e.g., fee is always in `{15000, 25000, 45000}` and never decreases as weight rises.
- **Metamorphic testing:** when exact answers are hard to know, verify relationships between inputs/outputs; e.g., within the same tier, adding a few grams without crossing a threshold must not change the fee.
- **Regression testing:** save any case that once caused a bug so future edits do not reintroduce it.
- **Reasoning and proof:** for algorithms needing correctness across the entire valid domain, use preconditions, invariants, and postconditions to provide evidence that a few test cases cannot.

Remember these properties must also originate from the specification: **monotonicity** holds for the sample fee table, yet may not hold in a system using tiered promotions or other rules.

## 11. Applied Exercises

**Exercise 1 — Classifying inputs.** The `shipping_fee` function in Section 1 receives each value `1`, `1000`, `1001`, `0`, `"500"`, and `True`. Identify which are standard examples, boundary cases, or invalid inputs; state expected behavior. Can one case be both "at the boundary" and "invalid"?

**Exercise 2 — Finding a threshold bug.** A developer writes:

~~~python
if weight_grams <= 1000:
    return 15_000
if weight_grams < 5000:
    return 25_000
return 45_000
~~~

Assume input validation already passed. Which value reveals the bug? Fix the snippet per the specification.

**Exercise 3 — Specifying result pagination.** An API's `page_size` accepts only integers from 1 to 100, inclusive. Propose three valid/invalid input classes and at least six test cases with appropriate expected results. Should string `"10"` be considered valid?

**Exercise 4 — Searching in a sequence.** A search function receives a **sorted** list, possibly empty. For `items=[]`, `items=[7]`, `items=[1, 3, 3, 5]`, design standard, boundary, and not-found cases. Should it require returning the first index of 3 if the specification only says "an index"?

**Exercise 5 — Multi-field relationships.** A room-booking form requires `check_in < check_out` in the same time zone, valid calendar dates, and no booking in the past. Give a standard example, one case at the inequality boundary, and three distinct invalid cases. What extra details must be clarified for consistent expected outcomes?

**Exercise 6 — Evaluating a test suite.** 500 cases all test random parcels from 100 to 900 grams; all return 15,000. Is this suite sufficient to confirm shipping fee calculation is right? Propose a shorter set of cases with stronger bug-finding value.

### Hints and Reference Answers

1. `1` is a valid boundary, returns 15,000; `1000` is a valid boundary, returns 15,000; `1001` is a valid boundary, returns 25,000; `0` is both adjacent to the domain boundary and invalid, raises `ValueError`; `"500"` and `True` have wrong types, raise `TypeError`. Standard examples should be values like 350 or 2,400 rather than near-threshold values.
2. `5000` gets charged 45,000 when it should be 25,000. Fix the second condition to `weight_grams <= 5000`.
3. Classes can be `1..100` (valid), integers `<= 0` (invalid), integers `> 100` (invalid), plus wrong-type class. Representative cases: `0, 1, 2, 99, 100, 101`; add `"10"` to verify type-coercion policy. Whether a string is valid depends on the API contract.
4. Empty and single-element lists are valid boundary cases if allowed; searching an absent value produces a normal "not found" result; duplicate 3s may return **any index** holding 3 under this contract.
5. Example: check-in on day 10, check-out on day 12 of the same future month and year; equality is a boundary case yet **invalid** under `<`. Other cases: non-existent calendar date, check-out earlier than check-in, check-in in the past. Must agree on time zone, precision (date vs. timestamp), definition of "now", and DST handling if applicable.
6. Not sufficient: the suite covers only part of the light tier. A better set includes representatives from all three tiers, thresholds `999/1000/1001`, `4999/5000/5001`, domain endpoints `1/50000`, out-of-domain `0/50001`, and wrong-type cases.

## 12. Checklist When Receiving a New Problem

Before starting implementation or claiming a feature works, check yourself:

- [ ] I have recorded **inputs, types, units, validity domain**, and **outputs**.
- [ ] I distinguish **preconditions**, **normal results**, and **error behavior**.
- [ ] I have clarified **`<`, `<=`, `>`, `>=`** operators and exact values at thresholds.
- [ ] Every key rule has at least one **standard example** for reference.
- [ ] I have identified **rule transition points**, min/max boundaries, and tested before/at/after where appropriate.
- [ ] I have tested **wrong types, missing data, out-of-domain values**, and **inter-field constraints** where present.
- [ ] I do not equate **"not found"** with **"invalid input"**.
- [ ] Expected outcomes come from the **specification or an independent oracle**, not from the function under test itself.
- [ ] I have described the scope of evidence and know what kinds of bugs the current suite could still miss.

**Takeaway:** standard examples verify whether ordinary rules apply; boundary cases check start, end, and branch-transition points; invalid inputs test the edges of the **data-acceptance contract**. Designed from a clear specification, these three groups turn a verbal problem into concrete test criteria, reducing misunderstandings from algorithm study all the way to programs interacting with operating systems, networks, and databases.
