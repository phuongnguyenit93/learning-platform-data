# Selecting Test Cases with Equivalence Partitioning and Boundary Value Analysis

A program can receive millions, billions, or nearly infinite inputs. Testing everything is usually infeasible; picking a few inputs at random easily misses bugs. Two techniques—**equivalence partitioning (EP)** and **boundary value analysis (BVA)**—help systematically select test cases from requirements: dividing the data space into meaningful groups and focusing on where rules change.

This lesson belongs to the **Testing and Debugging** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, part of a curriculum building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity. The techniques connect to data received via UIs, network APIs, databases, and practical business rules.

After this lesson, learners will be able to:

- Distinguish valid equivalence classes, invalid classes, and classes defined by business behavior.
- Identify points immediately below, right at, and immediately above each critical threshold.
- Select test cases combining EP and BVA, documenting inputs, expected results, and test objectives.
- Handle numbers, strings, dates/times, collections, missing values, and multiple parameters.
- Automate test suites, evaluate coverage, and recognize limitations of the methods.

## 1. Why select test cases methodically?

Suppose an API has three fields: integer age 18–65 (48 values), payment method with 4 choices, and a day in a normal year (365 values). Just these three factors produce:

~~~text
48 * 4 * 365 = 70,080 combinations
~~~

That does not yet count malformed strings, missing values, invalid dates, account states, or network errors. With long strings or floating-point numbers, the input space is even larger.

The key question is **which values follow the same rule, and at which points does the rule change?**

- **EP:** groups values expected to be processed by the same type of rule, selecting representatives for each group.
- **BVA:** tests right at and adjacent to boundaries, where comparison operator mistakes and off-by-one bugs commonly occur.
- **Interaction testing:** adds important combinations when two or more conditions jointly determine the outcome.

These techniques provide reasoned sampling, but they **do not prove** a program is completely bug-free.

## 2. What is an equivalence class?

An **equivalence class** is a group of values that the program is expected to treat identically **with respect to the rule under test**.

Consider the requirement: "A user is eligible if age is an integer from 18 to 65, inclusive."

| Class ID | Integer age domain | Valid? | Representative | Expected result |
| --- | --- | --- | ---: | --- |
| E1 | age < 18 | No | 12 | Rejected for being underage |
| E2 | 18 ≤ age ≤ 65 | Yes | 35 | Meets age requirement |
| E3 | age > 65 | No | 72 | Rejected for exceeding limit |

If the API receives JSON, one must also consider classes such as the string `"18"`, float `18.5`, `null`, missing field, and boolean. These do not belong to the *valid integer* class unless the contract allows type coercion.

### 2.1. The meaning of "equivalence"

This is a **test-selection hypothesis**, not a theorem guaranteeing every value in the class runs correctly. Picking age 35 does not prove ages 18 and 65 are accepted. That is why we add BVA.

A complete partition on domain D has classes E1, E2, …, Ek satisfying:

~~~text
E1 ∪ E2 ∪ ... ∪ Ek = D

Ei ∩ Ej = ∅ if i != j
~~~

That means every value in the considered domain falls into one class, and classes within the **same partition** do not overlap. Conditions like "valid age" and "logged in" can both hold simultaneously because they belong to different dimensions; partition each dimension separately and then consider meaningful combinations.

**Same class does not mean identical output.** A squaring function gives different outputs for 2 and 3, even though both values belong to the same class "positive integers using the squaring rule." We group by **processing behavior or property to test**, not necessarily identical arithmetic output.

## 3. Process for partitioning from requirements

1. **List inputs:** name, type, unit, requiredness, valid domain, format, and context.
2. **Read all clauses:** acceptance conditions, rejection conditions, formulas, and branching rules.
3. **Divide valid classes:** split further if two valid subranges are processed differently.
4. **Divide invalid classes:** out of range, wrong type, wrong format, missing, nonexistent, expired, unauthorized, or disallowed state.
5. **Choose representatives:** one or more clear values with unambiguous expected outcomes.
6. **Identify all boundaries:** including business-rule transition thresholds **inside** the valid domain.
7. **Review combinations:** does one attribute alter how another attribute is processed?

Examples:

| Requirement | Important classes |
| --- | --- |
| x from 10 to 20, inclusive | x < 10; 10–20; x > 20 |
| x must be positive | x ≤ 0; x > 0 |
| x in {1,2,3} | x = 1; x = 2; x = 3; outside set; wrong type |
| x in 0–100, x ≥ 80 gets bonus | x < 0; 0–79; 80–100; x > 100 |
| Discount code may be blank | no code; valid code; bad format; expired; nonexistent |

Splitting 0–100 merely into "valid" and "invalid" would miss the bonus threshold at 80.

## 4. Boundary value analysis

**Boundary values** are values at or near the edges of a domain, a business branch, or data representation limits. Typical bugs:

- Confusing **<** with **≤**, or **>** with **≥**.
- Confusing inclusive vs. exclusive endpoints.
- *Off-by-one* errors when iterating arrays or computing sizes.
- Type casting, rounding, and unit mismatches at thresholds.
- Forgetting transitions between fee tiers.

For example, specification "18 ≤ age ≤ 65", but code is written wrongly:

~~~python
def valid_age(age):
    return age > 18 and age < 65  # Wrong at 18 and 65.
~~~

Testing 25, 35, 45 may all pass without revealing the bug. Testing **18** and **65** directly catches it.

### 4.1. Three points around a threshold

For integer data with step size 1:

~~~text
b - 1       b       b + 1
below       at      above
~~~

Value set around age range 18–65:

| Position | Age | Expectation |
| --- | ---: | --- |
| Outside lower bound | 17 | Invalid |
| At lower bound | 18 | Valid |
| Inside lower bound | 19 | Valid |
| Inside upper bound | 64 | Valid |
| At upper bound | 65 | Valid |
| Outside upper bound | 66 | Invalid |

Also test a middle value such as 35. **Step size of one** only applies when appropriate for the domain: integers use 1, integer VND currency uses 1 VND, millisecond timestamps can use 1 ms. For floating-point numbers, do not assume subtracting 1 is "immediately below."

### 4.2. Open and closed boundaries

| Rule | Immediately below b | At b | Immediately above b |
| --- | --- | --- | --- |
| x ≥ b | False | True | True |
| x > b | False | False | True |
| x ≤ b | True | True | False |
| x < b | True | False | False |

Interval **[a,b]** includes a and b; **(a,b)** excludes both endpoints; **[a,b)** includes a but excludes b. Check wording such as "at least," "over," "at most," "before," and "up to and including" in specifications.

### 4.3. Two-point vs. three-point methods

Some BVA procedures pick two points on opposite sides of a boundary; others include the point **right at the boundary**. Literature may use different terminology. This lesson uses the **below–at–above** triple when those values actually exist, because it clearly evaluates comparison operators.

For a domain containing only 0 and 1, there is no "middle" point. Avoid generating duplicate cases or values meaningless for categorical types.

## 5. Combining EP and BVA on the age example

Testing only 12, 35, 72 (class representatives) can miss bugs at 18 and 65. Testing only 17, 18, 19, 64, 65, 66 can miss other behaviors in the middle.

An illustrative test suite:

| ID | Age | Purpose |
| --- | ---: | --- |
| A01 | 12 | Representative of below-range class |
| A02 | 17 | Immediately outside lower bound |
| A03 | 18 | Right at lower bound |
| A04 | 19 | Immediately inside lower bound |
| A05 | 35 | Interior representative |
| A06 | 64 | Immediately inside upper bound |
| A07 | 65 | Right at upper bound |
| A08 | 66 | Immediately outside upper bound |
| A09 | 72 | Representative of above-range class |

Cases can be trimmed when risk permits, while ensuring every important boundary and class still has coverage. Strings `"18"`, float `18.5`, `null`, and missing fields form **separate classes by data type**.

## 6. Running example: calculating delivery fees

Consider the function **delivery_fee(subtotal_vnd, zone)** of a shopping app. The example focuses on test-case selection where expected results can be verified with simple calculations.

### 6.1. Input specification

**subtotal_vnd**:

- Integer VND amount, from **0 to 2,000,000**, inclusive.
- Rejects negative numbers, numbers greater than 2,000,000, floats, strings, booleans, or null.
- Value 0 is treated as valid to illustrate the fee rule, not representing the entire order approval workflow.

**zone**:

- Accepts only `"inner"` (inner city) or `"outer"` (outer city).
- Case-sensitive; does not automatically convert `"INNER"` to `"inner"`.

### 6.2. Output specification

| Zone | Condition on valid subtotal | Fee (VND) |
| --- | --- | ---: |
| inner | 0 ≤ subtotal < 500,000 | 20,000 |
| inner | 500,000 ≤ subtotal ≤ 2,000,000 | 0 |
| outer | 0 ≤ subtotal < 1,000,000 | 40,000 |
| outer | 1,000,000 ≤ subtotal ≤ 2,000,000 | 0 |

Error responses:

- Wrong type for `subtotal_vnd` → **TypeError**.
- Integer `subtotal_vnd` out of range → **ValueError**.
- Unsupported `zone` → **ValueError**.
- If both parameters are invalid, validate `subtotal` before `zone`.

In a real API, controllers may map function errors to JSON and HTTP status codes; the contract here is a **pure function** to avoid ambiguity.

### 6.3. Partitioning by input domain

| Code | Subtotal range/type | Valid? | Representative |
| --- | --- | --- | --- |
| S1 | Integer < 0 | No | -100 |
| S2 | Integer 0–2,000,000 | Yes | 750,000 |
| S3 | Integer > 2,000,000 | No | 2,100,000 |
| S4 | Float | No | 500000.0 |
| S5 | Numeric string | No | `"500000"` |
| S6 | Boolean | No | `True` |
| S7 | None | No | `None` |
| S8 | Missing argument | No | Omit `subtotal` |

In Python, **bool is a subclass of int**; thus `isinstance(True, int)` returns `True`. If the contract rejects booleans, type checking in code must explicitly handle this case.

### 6.4. Partitioning by business branch

| Code | Combined condition | Valid? | Fee |
| --- | --- | --- | ---: |
| R1 | inner, subtotal 0–499,999 | Yes | 20,000 |
| R2 | inner, subtotal 500,000–2,000,000 | Yes | 0 |
| R3 | outer, subtotal 0–999,999 | Yes | 40,000 |
| R4 | outer, subtotal 1,000,000–2,000,000 | Yes | 0 |
| R5 | unsupported zone | No | ValueError |

R1–R4 are classes across **two attributes simultaneously**. A subtotal of 750,000 belongs to R2 in `inner` but R3 in `outer`. Testing only one representative of "valid subtotal" without varying `zone` will fail to cover the rules properly.

### 6.5. Decision diagram

~~~mermaid
flowchart TD
    A["Receive subtotal and zone"] --> B{"subtotal right type and in domain?"}
    B -- "No" --> E["Report subtotal error"]
    B -- "Yes" --> C{"zone valid?"}
    C -- "No" --> F["Report zone error"]
    C -- "Yes" --> D{"zone = inner?"}
    D -- "Yes" --> G{"subtotal >= 500,000?"}
    D -- "No" --> H{"subtotal >= 1,000,000?"}
    G -- "Yes" --> Z["Fee = 0"]
    G -- "No" --> I["Fee = 20,000"]
    H -- "Yes" --> Z
    H -- "No" --> J["Fee = 40,000"]
~~~

The diagram highlights **validity boundaries** at 0 and 2,000,000, plus **fee-tier boundaries** at 500,000 and 1,000,000.

## 7. BVA for delivery fee calculation

Because `subtotal_vnd` is integer VND, points adjacent to a threshold differ by **1 VND**.

### 7.1. Valid domain boundaries

| Threshold | Immediately below | Right at | Immediately above |
| --- | ---: | ---: | ---: |
| 0 | -1: error | 0: valid | 1: valid |
| 2,000,000 | 1,999,999: valid | 2,000,000: valid | 2,000,001: error |

### 7.2. Fee transition boundaries

| Zone | Threshold | Immediately below | Right at | Immediately above |
| --- | ---: | --- | --- | --- |
| inner | 500,000 | 499,999 → 20,000 | 500,000 → 0 | 500,001 → 0 |
| outer | 1,000,000 | 999,999 → 40,000 | 1,000,000 → 0 | 1,000,001 → 0 |

Both sides of 500,000 and 1,000,000 can be **valid**: checking only domain min/max misses fee calculation bugs.

`Zone` is categorical data; `"inner + 1"` has no meaning. Instead of arithmetic BVA, use EP: the two valid labels and invalid forms such as `"INNER"`, `"unknown"`, `""`, `None`, and missing field.

## 8. Building a test case table: inputs, expected outcomes, and objectives

Each test row should state **input**, **expected result**, and **reason for selection**. With only a list of numbers, it is hard to know which case protects which requirement.

### 8.1. Valid cases

| ID | subtotal_vnd | zone | Expected fee | Purpose |
| --- | ---: | --- | ---: | --- |
| F01 | 0 | inner | 20,000 | Valid lower boundary |
| F02 | 1 | inner | 20,000 | Immediately inside lower boundary |
| F03 | 100,000 | inner | 20,000 | Representative of R1 |
| F04 | 499,999 | inner | 20,000 | Below inner threshold |
| F05 | 500,000 | inner | 0 | At inner threshold |
| F06 | 500,001 | inner | 0 | Above inner threshold |
| F07 | 750,000 | inner | 0 | Representative of R2 |
| F08 | 1,999,999 | inner | 0 | Adjacent to upper boundary |
| F09 | 2,000,000 | inner | 0 | Valid upper boundary |
| F10 | 0 | outer | 40,000 | Lower boundary for outer |
| F11 | 750,000 | outer | 40,000 | Same subtotal as F07 |
| F12 | 999,999 | outer | 40,000 | Below outer threshold |
| F13 | 1,000,000 | outer | 0 | At outer threshold |
| F14 | 1,000,001 | outer | 0 | Above outer threshold |
| F15 | 1,500,000 | outer | 0 | Representative of R4 |
| F16 | 2,000,000 | outer | 0 | Upper boundary for outer |
| F17 | 500,000 | outer | 40,000 | Do not apply inner threshold to outer |
| F18 | 999,999 | inner | 0 | Do not apply outer threshold to inner |

F07 and F11 are especially useful: **the same 750,000 subtotal with different zones** produces two different fee levels. A test suite that only varies subtotal with a fixed zone can miss this defect.

### 8.2. Invalid cases

| ID | subtotal_vnd | zone | Expectation | Purpose |
| --- | --- | --- | --- | --- |
| I01 | -1 | inner | ValueError | Immediately below min |
| I02 | -100 | inner | ValueError | Negative number representative |
| I03 | 2,000,001 | outer | ValueError | Immediately above max |
| I04 | 2,100,000 | inner | ValueError | Above-cap representative |
| I05 | 500000.0 | inner | TypeError | Reject float |
| I06 | `"500000"` | inner | TypeError | Reject numeric string |
| I07 | `True` | inner | TypeError | Reject boolean |
| I08 | `None` | inner | TypeError | Null value |
| I09 | 100,000 | `"INNER"` | ValueError | Case sensitivity |
| I10 | 100,000 | `"unknown"` | ValueError | Nonexistent zone |
| I11 | 100,000 | `""` | ValueError | Empty zone string |
| I12 | 100,000 | `None` | ValueError | Null zone |
| I13 | -1 | `"unknown"` | ValueError from subtotal | Verify error precedence |
| I14 | Missing argument | inner | Function-call TypeError | Missing field/argument |

I13 only has a clear expected outcome because the contract **explicitly specifies** checking `subtotal` before `zone`. Without this requirement, tests should not lock onto an arbitrary validation order in code. In HTTP APIs, omitting a JSON field and passing `null` can be separate classes, whereas a missing argument is Python language behavior.

### 8.3. Requirement coverage table

| Rule | Related tests |
| --- | --- |
| subtotal cannot be negative | I01, I02 |
| subtotal cannot exceed 2,000,000 | I03, I04 |
| Both endpoints accepted | F01, F09, F10, F16 |
| Inner free from 500,000 | F04, F05, F06 |
| Outer free from 1,000,000 | F12, F13, F14 |
| Zone changes fee outcome | F07, F11, F17, F18 |
| subtotal type checking | I05–I08 |
| zone validation | I09–I12 |
| Precedence when multiple fields invalid | I13 |

The table helps reveal untested classes or thresholds and prevents deleting an important case merely because it looks "similar" to another.

## 9. Automating with Python and pytest

Below is an illustrative function following the contract. In a real project, expected test values must come from an **independent specification**, rather than mechanically copying the same conditional expression being implemented.

~~~python
def delivery_fee(subtotal_vnd: int, zone: str) -> int:
    # Prevent True from being treated as integer 1 in Python.
    if type(subtotal_vnd) is not int:
        raise TypeError("subtotal_vnd must be an integer VND amount")

    if subtotal_vnd < 0 or subtotal_vnd > 2_000_000:
        raise ValueError("subtotal_vnd is out of range")

    if zone not in ("inner", "outer"):
        raise ValueError("zone is not supported")

    if zone == "inner":
        return 0 if subtotal_vnd >= 500_000 else 20_000

    return 0 if subtotal_vnd >= 1_000_000 else 40_000
~~~

Test cases parameterized with the **pytest** library. In real usage, import the function from the application module or place it alongside the tests for self-study:

~~~python
import pytest


@pytest.mark.parametrize(
    "subtotal,zone,expected",
    [
        (0, "inner", 20_000),
        (1, "inner", 20_000),
        (100_000, "inner", 20_000),
        (499_999, "inner", 20_000),
        (500_000, "inner", 0),
        (500_001, "inner", 0),
        (750_000, "inner", 0),
        (1_999_999, "inner", 0),
        (2_000_000, "inner", 0),
        (0, "outer", 40_000),
        (750_000, "outer", 40_000),
        (999_999, "outer", 40_000),
        (1_000_000, "outer", 0),
        (1_000_001, "outer", 0),
        (1_500_000, "outer", 0),
        (2_000_000, "outer", 0),
        (500_000, "outer", 40_000),
        (999_999, "inner", 0),
    ],
)
def test_delivery_fee_valid(subtotal, zone, expected):
    assert delivery_fee(subtotal, zone) == expected


@pytest.mark.parametrize(
    "subtotal,zone,error_type",
    [
        (-1, "inner", ValueError),
        (-100, "inner", ValueError),
        (2_000_001, "outer", ValueError),
        (2_100_000, "inner", ValueError),
        (500_000.0, "inner", TypeError),
        ("500000", "inner", TypeError),
        (True, "inner", TypeError),
        (None, "inner", TypeError),
        (100_000, "INNER", ValueError),
        (100_000, "unknown", ValueError),
        (100_000, "", ValueError),
        (100_000, None, ValueError),
        (-1, "unknown", ValueError),
    ],
)
def test_delivery_fee_invalid(subtotal, zone, error_type):
    with pytest.raises(error_type):
        delivery_fee(subtotal, zone)


def test_missing_subtotal():
    with pytest.raises(TypeError):
        delivery_fee(zone="inner")
~~~

This suite focuses on **inputs/outputs and exceptions**, requiring no database. A real application also needs HTTP, real data, authentication, and other dependency tests.

### 9.1. Example of a comparison bug right at the boundary

If the `inner` condition is altered to:

~~~python
# Wrong because exactly 500,000 must be free.
if zone == "inner":
    return 0 if subtotal_vnd > 500_000 else 20_000
~~~

F04 with 499,999 still passes; F06 with 500,001 still passes; yet **F05 with 500,000 fails**. That is why testing "at the boundary" has distinct value. *Mutation testing* deliberately introduces small changes in conditions to evaluate whether a test suite detects bugs.

## 10. Domain boundaries, business boundaries, and representation boundaries

Not every boundary is the min/max of a variable.

### 10.1. Domain boundaries

For integers from 1 to 99:

~~~text
0 | 1 | 2 | ... | 98 | 99 | 100
invalid valid valid  valid valid invalid
~~~

Cases 0, 1, 2, 98, 99, 100 are very effective for catching comparison bugs.

### 10.2. Rule-transition boundaries

Suppose a loyalty-points rule is:

~~~text
0–199,999 VND     -> 0 points
200,000–999,999   -> 10 points
From 1,000,000    -> 50 points
~~~

Test **199,999, 200,000, 200,001** and **999,999, 1,000,000, 1,000,001**. All of them may lie inside the valid money domain, yet behavior changes at 200,000 and 1,000,000.

### 10.3. Data representation boundaries

An 8-bit unsigned integer stores 0–255. A b-bit signed integer in two's complement typically spans -2^(b-1) to 2^(b-1)-1. JavaScript's **Number** type only guarantees exact integer representation within ±(2^53−1).

If requirements use values beyond safe representation limits, conversions must be evaluated and an appropriate type chosen—such as big integers or strings per contract. Representation boundaries can cause **overflow, precision loss, or unexpected values**, even when the value is business-valid.

## 11. EP/BVA for strings and text

Suppose a username is 3 to 20 **unaccented Latin letters or digits**, starting with a letter. Classes may include:

| Class | Representative | Expectation |
| --- | --- | --- |
| Valid format, length 3–20 | `"user01"` | Valid |
| Too short | `"ab"` | Rejected |
| Too long | Valid string of 21 chars | Rejected |
| Starts with digit | `"1abc"` | Rejected |
| Disallowed character | `"ab!"` | Rejected |
| Empty | `""` | Rejected |
| Null / missing | `null` / omitted field | Per contract; assume rejected |
| Wrong type | `12345` | Rejected |

Length boundaries: **2, 3, 4, 19, 20, 21**. When testing length limits, keep all other conditions valid so you know the exact cause of failure.

### 11.1. "Character length" requires a clear unit

With Unicode text, there are multiple ways to count:

- **UTF-8 bytes:** one code point can take multiple bytes.
- **Unicode code points:** code unit of Unicode, not identical to bytes.
- **UTF-16 code units:** used by some runtimes to compute string length.
- **Grapheme clusters:** a user-perceived character that may consist of multiple code points.

For example, an accented letter may exist as a composed character or as a base letter plus combining mark that looks identical. Compound emojis can also span multiple code points. If a system supports Unicode, a requirement like "at most 20 characters" must specify **what is counted and how normalization works**.

If the limit is 20 **bytes**, construct strings of exactly 19, 20, and 21 encoded bytes rather than just counting visual characters. If the limit is 20 **graphemes**, use a grapheme-counting method rather than UTF-16 code-unit length.

## 12. EP/BVA for floating-point numbers and money

For floating-point numbers, "immediately above b" depends on **domain and allowed precision**. If valid temperature is 0.0–100.0 °C with 0.1 °C measurement increments, points around the lower end are -0.1, 0.0, 0.1 and around the upper end are 99.9, 100.0, 100.1.

If arbitrary real numbers are allowed, 0.1 is **not** the floating-point number closest to 0. Floating-point types only represent discrete values; when testing machine-representation boundaries, functions like **nextafter** can be used. Do not pick an arbitrary step without grounding in the type or specification.

### 12.1. Representation error

In Python using binary floats:

~~~python
print(0.1 + 0.2 == 0.3)
# False
~~~

When precision is required for money, consider integers in minor currency units or decimal types with defined rounding rules. If the requirement specifies "integer VND," an input of `500000.0` may have to be **rejected by type** even though mathematically equal to 500000.

### 12.2. Rounding boundaries

Cases near 0.5 units can change results depending on policy:

- Round half-up, half-even, or toward zero?
- Round per line item then sum, or sum first then round?
- How many decimal places are permitted?
- Do negative values follow the same rule?

If rounding behavior is unspecified, complete the specification before writing expected values.

## 13. EP/BVA for dates, times, and deadlines

Dates and times have many boundaries: final minute of a deadline, end of month, leap years, time zones, and Daylight Saving Time (*DST*) transitions where applicable.

For example, requirement "allow cancellation **before 17:00:00 on 30/06/2026 Vietnam time**"; the system resolves to the second:

| Timestamp (Asia/Ho_Chi_Minh) | Result |
| --- | --- |
| 16:59:59 | Allowed |
| 17:00:00 | Rejected |
| 17:00:01 | Rejected |

If the requirement changes to "up to and including 17:00:00," the point **right at** the boundary gives a different outcome. Tests must reflect the actual open/closed condition.

Classes to consider:

- Feb 28, Feb 29, Mar 01 in leap and non-leap years.
- End of 30-day or 31-day months, month rollovers, and year rollovers.
- Timestamp strings with offset, without offset, or malformed.
- Locales where an hour is skipped or occurs twice due to DST.
- Expiration dates measured to **start of day** vs. **end of day**.

Do not blindly add 24 hours and assume it is always "the same local time tomorrow": in some regions a calendar day can be 23 or 25 hours long. Choose operations on absolute instants vs. calendar dates depending on business intent.

## 14. EP/BVA for arrays, files, and pagination

### 14.1. Element counts and indices

If an API accepts 1–50 product codes, test sizes **0, 1, 2, 49, 50, 51**. Beyond element count, include classes such as **duplicate codes, null elements, and malformed elements** if forbidden by the contract.

For a 0-indexed array of n elements, valid indices are normally **0 to n−1**. With n = 5, points -1, 0, 1, 3, 4, 5 catch the wrong condition **index ≤ n** instead of **index < n**. Test n = 0 specifically because no valid index exists.

### 14.2. Byte size differs from list length

A list of 50 short names may satisfy the element-count limit, yet total JSON still exceeds limits if each name is a very long string. If an API limits **payload size**, partition and test boundaries by **bytes** separately.

### 14.3. Pagination

Suppose `page` starts at 1, and `pageSize` is an integer 1–100. Boundaries are:

- `page` = 0, 1, 2.
- `pageSize` = 0, 1, 2, 99, 100, 101.
- Total records equal to 0, `pageSize`, `pageSize+1`, `k×pageSize`, or `k×pageSize+1`.

"Exact last page" and "last page with one record" cases often expose off-by-one bugs returning extra items, missing items, or empty pages. Whether requesting beyond total pages returns an empty list or an error must be **specified**, not inferred from examples.

## 15. Multiple parameters and combinatorial explosion

Suppose there are n independent numeric variables, each tested at five values **min, min+1, nominal, max−1, max**. Combining all of them yields:

~~~text
Full combination count = 5^n

n = 2 -> 25 cases
n = 3 -> 125 cases
n = 5 -> 3,125 cases
~~~

One way to reduce cases is **varying one variable at a time**, keeping others at nominal values. In the five-value model, four non-nominal points per variable gives:

~~~text
One-at-a-time BVA cases = 4n + 1
~~~

Adding two out-of-range values **min−1** and **max+1** per variable, a form of **robust BVA** yields:

~~~text
One-at-a-time robust BVA cases = 6n + 1
~~~

These are **formulas for a specific point-selection model**, not universal rules for every problem. Very short domains have overlapping points; step sizes other than 1, internal thresholds, or dependent parameters all require adjustments.

### 15.1. Risks of varying only one variable at a time

In the delivery example:

- If we always keep `zone = inner`, we **fail to test** the 1,000,000 threshold for `outer`.
- If we always keep `subtotal = 750,000`, we see differences by zone but **fail to test** the 500,000/1,000,000 boundaries.

Add a **decision table** or business-meaningful combinations.

### 15.2. Pairwise and higher-order interactions

*Pairwise testing* aims to ensure every pair of values or classes across two parameters appears in at least one test case. It is useful when most bugs stem from interactions between two factors, but it does not guarantee catching defects triggered only when **three or more conditions hold simultaneously**.

If requirements specify a three-condition combination, write a direct test for it regardless of which combinatorial reduction tool is used.

## 16. Choosing negative cases and handling multiple invalid fields

If `quantity` must be an **integer 1–20**:

| Invalid class | Example | Cause |
| --- | --- | --- |
| Below lower bound | 0, -1 | Violates min |
| Above upper bound | 21, 100 | Violates max |
| Decimal number | 1.5 | Wrong type or non-integer |
| Numeric string | `"10"` | Could be unintentionally coerced |
| Boolean | `True` | Could be interpreted as 1 |
| Null | `None` | Null-value policy |
| Missing | Omit `quantity` | Required-field policy |
| Too large | Number exceeding safe storage range | Overflow or precision loss |

To **isolate causes**, usually put only one invalid condition in each negative test while keeping other fields valid. Then add multi-error tests if error precedence or simultaneous validation needs checking.

If the specification merely says "age from 18 to 65" without stating whether `18.5` or `"18"` should be converted, we **do not yet have a reliable expected outcome**. Document assumptions or clarify the contract before declaring a bug.

## 17. Measuring coverage by class and boundary

After selecting tests, check coverage **against requirements**. Counting passing tests does not show which boundaries remain untested.

| Metric | Question | Limitation |
| --- | --- | --- |
| Valid class coverage | Does each valid class have at least one test? | Does not prove the entire class is right |
| Invalid class coverage | Does each error category have a representative? | May miss unrecognized error types |
| Boundary coverage | Does each key threshold have points at and on both sides? | Does not guarantee all interior values |
| Business branch coverage | Does each decision branch have a test? | Multi-branch interactions may still be missing |
| Source code coverage | Which statements/branches executed? | Does not prove results meet requirements |
| Combinatorial coverage | Which pairs or condition tuples ran? | Pairwise misses 3-way+ tuples |

For example, if ten classes are identified and eight are touched by at least one test, **class coverage under that definition** is 8/10 = 80%. Yet if the missing classes involve financial loss or privilege escalation, 80% is insufficient to conclude safety.

**Code coverage differs from specification coverage.** An executed branch without proper assertions is still a weak test. Conversely, a rule that was never implemented at all cannot be spotted merely by reading branch coverage reports from existing code.

A management matrix should include: requirement ID, equivalence class, boundary, test ID, expected outcome, priority, latest result, and specification version. When policies change, the table locates the exact tests needing updates.

## 18. When results also depend on system state

EP/BVA for input data is foundational, but many features also depend on **state**.

A well-formed discount code can be:

- Not yet active (before start date).
- Currently active.
- Expired.
- Usage limit exhausted.
- Disabled/locked.
- Valid only for a specific account tier.

These are **state-based equivalence classes**; start and expiration dates add **time boundaries**. When testing from API to database, establish repeatable initial data and test clocks. A test for "code still has remaining uses" whose count decrements on every run easily turns into a **flaky test**.

Example of a promo code valid from 00:00 on 01/08/2026 until **before** 00:00 on 01/09/2026 in Asia/Ho_Chi_Minh:

| Timestamp | Expectation |
| --- | --- |
| 31/07/2026 23:59:59 | Not yet valid |
| 01/08/2026 00:00:00 | Becomes valid |
| 01/08/2026 00:00:01 | Valid |
| 31/08/2026 23:59:59 | Valid |
| 01/09/2026 00:00:00 | Expired |
| 01/09/2026 00:00:01 | Expired |

For pure logic, use **fakes/stubs** to supply state actively. For integration tests, use isolated fixtures or test datasets. Keep expectations consistent across layers.

## 19. Invariant properties and generated test data

EP and BVA can be paired with *property-based testing* or *metamorphic testing*.

For the delivery fee example, we have properties from the **specification**:

1. For valid `subtotal`, fee always belongs to **{0, 20,000, 40,000}**.
2. For the same `zone` and increasing valid `subtotal`, fee **must not increase** under the stated policy.
3. For `inner`, `subtotal` of 500,000 or more always has fee 0.
4. For `outer`, `subtotal` below 1,000,000 always has fee 40,000.
5. Invalid `subtotal` must be rejected, never silently assigned a fee.

When automated tests generate many values, these properties can uncover bugs **in the middle of a class**, not only at boundaries. Avoid inventing "properties" absent from the contract: if fee policies were non-monotonic, property 2 would be invalid.

They can be combined as:

~~~text
BVA:
  499,999, 500,000, 500,001
  999,999, 1,000,000, 1,000,001

Property-based testing:
  Automatically generate many valid subtotals and valid zones.
  Verify confirmed properties.
  On failure, shrink the case for easy reproduction.

Regression testing:
  Save the specific input that broke the program.
~~~

Computing expected values using the exact same conditional expression as the code under test creates **correlated errors**: code and test fail in the same way. Rely on independent decision tables, such as ones verified by the requirement owner.

## 20. Selecting tests by risk

When resources are limited, prioritize:

1. **Thresholds with direct business impact:** age eligibility, discounts, money transfers, limits, fee tiers.
2. **Security-sensitive boundaries:** upload file size, login attempt limits, resource quotas, authorization.
3. **Representation-prone boundaries:** floats, currency, Unicode, timezones, integer overflow, and type coercion.
4. **Common boundaries:** empty fields, single element, first/last page, maximum counts.
5. **High-risk interactions:** user roles, regions, service tiers, or account states altering conditions.

Prioritize by **likelihood and impact of failure**, informed by past incidents. A rare edge case that miscalculates money repeatedly merits higher priority than a minor visual glitch.

EP/BVA can be applied across different layers:

- **Unit tests:** fast, isolated checks of functions, conditions, and calculations.
- **API tests:** JSON types, HTTP status codes, error codes, permissions, and contracts.
- **Integration tests:** data persistence, schemas, and stateful dependencies.
- **End-to-end tests:** critical user journeys.

It is unnecessary to run the same huge table at every layer. Put most boundary values at the **cheapest reliable layer**, then add higher-layer tests for critical integration points.

## 21. Common mistakes

### 21.1. Splitting only into "valid" and "invalid"

If the valid domain has multiple branches—like `inner`/`outer` delivery fees or grade cutoffs at 50 and 80—a single valid class is too broad. Split according to the behavior under test.

### 21.2. Testing only middle numbers

Testing 35 in 18–65 misses a condition written as **>18 and <65**. Add lower and upper boundaries.

### 21.3. Forgetting the exact point at the threshold

For free shipping starting at 500,000, both 499,999 and 500,001 can pass even if code uses **>500,000** instead of **≥500,000**. Testing 500,000 catches it directly.

### 21.4. Blindly picking a step of one for every type

For currency with two decimal places, "immediately above 5.00" may be 5.01; for integers it is 6; for floats it may be the next representable value. Define the domain before generating boundaries.

### 21.5. Packing too many error conditions into one test

If email, age, and password are all invalid and the system returns only the first error, you cannot tell whether the other two fields were validated properly. Usually isolate each error class first, then combine when requirements call for it.

### 21.6. Assuming every value in a class is guaranteed to pass

An equivalence class is a **case-reduction hypothesis**. If an interior value exposes a distinct bug, investigate, split the class if a new rule emerges, and save a regression test.

### 21.7. Copying expected values from existing code

If the code uses the wrong comparison operator, deriving expected outcomes from the code creates "green" tests despite violating specifications. Build expected outcomes from requirements or independent calculation.

### 21.8. Using test count as the sole metric

A hundred redundant tests in the same class are not equivalent to tests covering ten classes and multiple boundaries. Use a coverage matrix and risk assessment rather than just counting cases.

### 21.9. Ignoring initial data and state

Order creation tests depend on inventory, prices, or account state; if data mutates across runs, results become unstable. Use fixtures, test clocks, and controlled dependencies.

### 21.10. Failing to update tests when requirements change

If the delivery threshold changes from 500,000 to 600,000, repartition and re-run BVA. Old passing tests do not prove compliance with the new policy.

## 22. Practical workflow from requirements to test code

**Step 1 — Rewrite the requirement in testable form.**

Example: "`quantity` is an integer 1–20 inclusive; 10 or more gets a 5% discount."

**Step 2 — Identify input types and domains.**

Integer, step 1, required, rejects `null` or numeric strings.

**Step 3 — List equivalence classes.**

- `quantity < 1`: invalid.
- `1–9`: valid, no discount.
- `10–20`: valid, discounted.
- `quantity > 20`: invalid.
- Wrong type, `null`, missing: separate error classes.

**Step 4 — Find all boundaries.**

- `0, 1, 2` around lower bound.
- `9, 10, 11` around discount threshold.
- `19, 20, 21` around upper bound.

**Step 5 — Add interior representatives.**

For instance, 5 in class 1–9 and 15 in class 10–20.

**Step 6 — Build the test case table.**

Record ID, precondition, input, expected result, related class/boundary, and requirement source.

**Step 7 — Automate.**

Use parameterized tests and specific outcome assertions; avoid order dependencies.

**Step 8 — Review gaps.**

Are any wrong-type fields untested? Are there internal thresholds or multi-variable rule changes? Does database state need initialization?

**Step 9 — Run tests and analyze failures.**

When a test fails, distinguish implementation bugs, bugs in expected outcomes, misconfigured environments, and unclear specs. A value revealing new behavior may require revising partitions.

**Step 10 — Save regression cases.**

Keep tests for fixed bugs at the right test level so defects do not return during maintenance.

## 23. Self-practice exercises with solution hints

### Exercise 1 — Score classification

A system accepts integer scores 0–100: 0–49 fail; 50–79 pass; 80–100 distinction.

**Task:** identify equivalence classes, cases at all boundaries, and middle-class representatives.

**Solution hint:**

| Class | Domain | Outcome |
| --- | --- | --- |
| P1 | x < 0 | Invalid |
| P2 | 0–49 | Fail |
| P3 | 50–79 | Pass |
| P4 | 80–100 | Distinction |
| P5 | x > 100 | Invalid |

Key points: **-1, 0, 1; 49, 50, 51; 79, 80, 81; 99, 100, 101**. Also test 25, 65, 90 as valid-class representatives. If scores must be integers, floats and strings are wrong-type classes.

### Exercise 2 — Unicode password

Password of 8 to 64 **Unicode code points**, required to contain at least one letter and one digit.

**Task:** design length and format tests, and explain why 8 code points do not necessarily equal 8 UTF-8 bytes.

**Hint:** lengths **7, 8, 9, 63, 64, 65**; letters only; digits only; valid mix; `null`; missing; string with combining marks. Keep format valid in dedicated length tests. One code point can require multiple UTF-8 bytes.

### Exercise 3 — ATM withdrawal limit

An ATM allows positive integer withdrawals in multiples of **50,000 VND**, not exceeding **2,000,000 VND** per transaction; assume both machine and account have sufficient funds.

**Task:** partition classes and select boundary values for positivity, multiples, and transaction cap.

**Hint:** non-positive numbers; positive numbers not divisible by 50,000; valid multiples 50,000–2,000,000; amounts over the limit; wrong types. Test **0, 1, 49,999, 50,000, 50,001, 1,950,000, 2,000,000, 2,000,001, 2,050,000**. Value 2,050,000 is the **next multiple of 50,000** above the cap; 2,000,001 is just one unit above the cap.

### Exercise 4 — Pagination

An API indexes `page` from 1; `pageSize` is an integer from 1 to 100. There are **201 records** in total with deterministic ordering.

**Task:** design BVA for `pageSize`, and for `page` when `pageSize = 100`.

**Hint:** `pageSize = 0,1,2,99,100,101`. With `pageSize = 100`: pages 1 and 2 have 100 records; page 3 has 1; page 4 exceeds total pages. Whether the API returns an empty page or an error when out of range must be **specified** before asserting.

### Exercise 5 — Voucher validity period

A voucher is usable from **00:00 on 01/08/2026** until **before 00:00 on 01/09/2026**, Asia/Ho_Chi_Minh time, one-second resolution.

**Task:** pick three points around each boundary and describe expected results.

**Hint:** 31/07 23:59:59 (invalid), 01/08 00:00:00 (valid), 01/08 00:00:01 (valid); 31/08 23:59:59 (valid), 01/09 00:00:00 (invalid), 01/09 00:00:01 (invalid). Separately test timestamp strings without a timezone if the API can receive them.

### Exercise 6 — Two customer tiers

Free shipping policy applies if **VIP** spends at least 300,000 VND or **regular customer** spends at least 500,000 VND, with valid integer subtotal 0–2,000,000 VND.

**Task:** create classes by customer type and boundaries per threshold; select interaction test cases.

**Hint:** VIP: 299,999, 300,000, 300,001. Regular: 499,999, 500,000, 500,001. Use the same subtotal **400,000** for VIP and regular to check different expectations. Add -1, 0, 2,000,000, 2,000,001 for domain boundaries.

### Exercise 7 — Evaluating a test suite missing boundaries

A function uses the buggy condition **age > 18 and age <= 65**. The current test suite checks 25, 35, 60, 70.

**Task:** explain why all tests may pass; choose the minimal test that detects the bug and propose a regression-capable BVA suite.

**Hint:** exactly **18** is missing. If 18 is expected to be valid, testing 18 alone catches this specific bug. A broader BVA suite with 17,18,19 and 64,65,66 protects both endpoints against future regressions.

### Exercise 8 — Spotting ambiguous requirements

A prompt states: "Password at most 20 characters; promo code valid until 31/12."

**Task:** list questions that must be clarified before writing tests.

**Hint:** Is 20 counted in bytes, code points, code units, or graphemes? Is there a minimum length? Is Unicode normalized? Does "until 31/12" include that day? Under which timezone? Does expiration end at 23:59:59, the last millisecond, or before 00:00 the next day? How are errors returned for missing fields?

## 24. Completion checklist

- [ ] Expected outcomes are based on a confirmed contract.
- [ ] Data types, measurement units, valid ranges, null handling, and missing fields are clearly defined.
- [ ] Important valid and invalid classes are listed.
- [ ] Valid domains with multiple business branches are partitioned accordingly.
- [ ] Every boundary has **below–at–above** cases where the data type allows.
- [ ] **Internal** policy boundaries are covered, not just overall min/max.
- [ ] Unicode, floating-point, date/time, and representation limits are considered where relevant.
- [ ] Negative cases normally isolate one cause each; multiple errors combined when specified.
- [ ] Interacting parameters or states are tested.
- [ ] Each test documents input, expected outcome, requirement ID, and purpose.
- [ ] Tests use reproducible initial data and environments.
- [ ] A traceability table maps classes, boundaries, and existing test cases.
- [ ] Fixed bugs are saved as regression cases.
- [ ] Risks not covered by EP/BVA are explicitly noted.

## 25. Key takeaways

**Equivalence partitioning** divides a large input domain into classes expected to behave alike per requirements; **boundary value analysis** tests where conditions flip from true to false or where business rules shift. An effective workflow is **read contract → partition → find boundaries → pick representatives and boundary-adjacent points → define expected outcomes → examine interactions → automate and review coverage**.

A smaller test suite with well-reasoned cases is usually far more valuable than many random cases disconnected from requirements. At the same time, **no passing test guarantees every value in the same class is correct**. Combine EP/BVA with stateful testing, integration testing, invariant properties, and other operational risk checks.

In computer science thinking, this is **partitioning an input space**, identifying **transition points of logical predicates**, and sampling to verify outputs. The techniques apply from simple arithmetic functions to complex APIs, UIs, databases, and networked systems.
