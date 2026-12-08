# Boundary Values, Missing Data, and Invalid Inputs

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. In the **Correctness** chapter, one of the most important questions is: *How does the program behave when data sits right on an allowed boundary, lacks information, or violates the input contract?*

Software is often tested with “clean” examples: quantity 5, price 100,000 VND, customer name with sufficient characters. Yet many bugs only surface at **0, maximum values, empty strings, missing fields, end-of-month dates, or values off by a single unit from a limit**. Correctness requires well-defined behavior for all those cases, including rejecting invalid inputs in a predictable way.

After this lesson, you will be able to:

- Identify the valid input set, boundaries, and invariants of a feature.
- Distinguish an absent field, `null`, empty string, whitespace, default values, and mistyped data.
- Select boundary-value and equivalence-partitioning test cases instead of testing only typical data.
- Write Java input validation code without hiding business errors.
- Evaluate bugs related to arithmetic, Unicode strings, dates and times, collections, and cross-field relationships.
- Design clear error response contracts across system layers.

## 1. Correctness Starts with the Input Contract

A calculation that produces the right result on “normal” data can still be wrong on other inputs. For instance, a discount function written as `if (quantity > 10)` behaves differently from `if (quantity >= 10)` when quantity is exactly 10. You cannot decide which condition is right by coding preference: it must be grounded in **business rules**.

An operation's contract should answer at least five questions:

1. **What inputs are accepted?** Data types, units, value ranges, lengths, formats, and cross-field relationships.
2. **Which values are required?** If a field is absent or `null`, how must the system handle it?
3. **How are invalid inputs reported?** Reject the entire operation, return structured error codes, or use an agreed fallback value?
4. **When does the operation produce side effects?** Should persisting an order, emitting an event, or charging money happen only after required conditions pass?
5. **What outputs must hold?** Results, stored state, and invariants to preserve even at boundaries.

For example, for an order subtotal calculation requirement:

| Field | Illustrative Contract |
| --- | --- |
| `quantity` | Required; integer from **1 to 100**, inclusive. |
| `unitPrice` | Required; VND amount **greater than 0**, **not exceeding 100,000,000**, and a whole VND value. |
| `note` | Optional; absent or `null` means no note; whitespace-only is also treated as no note; non-empty note up to 200 Unicode code points. |
| Output | `amount = quantity × unitPrice`; if input is invalid, do not produce a successful result. |

This is an **example contract** for learning verification; real systems may choose different limits, rounding policies, currencies, and `null` rules. Every decision must be agreed upon before implementation.

The overall flow can be illustrated as follows:

```mermaid
flowchart TD
    A["Receive input"] --> B{"Valid syntax and types?"}
    B -- "No" --> C["Format / type error"]
    B -- "Yes" --> D{"Required fields present and in range?"}
    D -- "No" --> E["Data validation error"]
    D -- "Yes" --> F{"Cross-field rules satisfied?"}
    F -- "No" --> G["Business rule error"]
    F -- "Yes" --> H["Execute business logic"]
    H --> I["Valid output and state"]
```

Validation at boundaries does not replace invariant checks in the business layer. For example, a request already validated by the frontend must still be evaluated by the backend; requests can arrive from older clients, scripts, or another service.

## 2. What Are Boundary Values and Why Do They Fail Easily?

**Boundary values** are inputs located right on or adjacent to a limit where behavior changes: minimum, maximum, exact threshold, before/after a deadline, start/end of a range, or when a collection transitions from empty to non-empty.

For a valid integer range from **1 to 100**, start with these points:

| Value | Role | Result per Contract |
| ---: | --- | --- |
| `0` | Just below lower bound | Reject |
| `1` | Exact lower bound | Accept |
| `2` | Just above lower bound | Accept |
| `50` | Typical mid-range value | Accept |
| `99` | Just below upper bound | Accept |
| `100` | Exact upper bound | Accept |
| `101` | Just above upper bound | Reject |

This is **boundary value analysis**. Testing only 1 and 100 is not enough, because bugs often hide in `<` vs. `<=` or `>` vs. `>=` operators. Conversely, there is no need to test every integer from 1 to 100 just to verify a simple range rule.

### 2.1. Equivalence Partitioning

**Equivalence partitioning** divides inputs into groups expected to be handled similarly; pick representatives from each group to avoid infinite testing.

For `quantity`:

- Valid partition: integers in `[1, 100]`.
- Too-small partition: `quantity < 1`.
- Too-large partition: `quantity > 100`.
- Missing-value partition: absent field or `null`.
- Wrong-type partition at ingestion level: string `"five"`, object, or fractional number when the API requires an integer.

Partitioning and boundary testing complement each other: partitioning identifies **which categories of scenarios to check**, while boundary values pinpoint **the error-prone points within each category**.

### 2.2. Closed Intervals, Open Intervals, and Thresholds

Read contract phrasing carefully:

| Business Description | Mathematical Expression | Java Condition |
| --- | --- | --- |
| At least 10 | `x ≥ 10` | `x >= 10` |
| Greater than 10 | `x > 10` | `x > 10` |
| At most 10 | `x ≤ 10` | `x <= 10` |
| Less than 10 | `x < 10` | `x < 10` |
| From 1 to 100, inclusive | `1 ≤ x ≤ 100` | `x >= 1 && x <= 100` |
| After deadline | `time > deadline` | `time.isAfter(deadline)` |

Explicitly record whether a threshold is **inclusive** or **exclusive**. For example, “free shipping for orders from 500,000 VND” usually means `subtotal >= 500000`; “free shipping for orders above 500,000 VND” means `subtotal > 500000`. The two statements produce different results right at 500,000 VND.

### 2.3. Boundaries Do Not Only Occur in Integers

- **Decimals and money:** zero, smallest permitted fractional unit, rounding limits, and scale limits.
- **Strings:** 0, 1, maximum, and maximum + 1 characters in the defined unit; whitespace, emoji, and combining marks.
- **Lists:** 0, 1, exact limit, over-limit elements; duplicate elements or `null` elements.
- **Dates and times:** exact deadline, one unit before, one unit after, end of month, and timezone/DST transitions.
- **Pagination:** first page, last page, non-existent page, page size 0 or exceeding maximum.
- **Payload size:** empty payload, maximum allowed size, one byte over, and overly deep nesting.

There is no universal “boundary value set” for every feature: limits must be derived from the **actual contract**, not guessed from data types.

## 3. Missing Data: Distinguishing Similar-Looking Cases

“No data” has multiple representations, and each can carry a different business meaning:

| Situation | JSON Example | Possible Meaning |
| --- | --- | --- |
| **Absent field** | `{}` | Sender omitted it, or requests keeping the current value in a partial update. |
| **Null value** | `{"note": null}` | Sender explicitly indicated no value; in PATCH sometimes means clearing the value. |
| **Empty string** | `{"note": ""}` | Field is present with length 0. |
| **Whitespace only** | `{"note": "   "}` | Contains characters but may be treated as empty after normalization. |
| **Number 0** | `{"quantity": 0}` | A concrete numeric value; must not be assumed to mean “missing.” |
| **Empty list** | `{"items": []}` | List is present with zero elements; may be valid or invalid. |
| **Wrong type** | `{"quantity": "five"}` | Data is present but fails the integer type requirement. |

These cases are **not equivalent by default**. In the subtotal example, `note` may collapse absent/`null`/blank strings to “no note.” Yet for profile updates, omitting `phone` may mean “keep existing number,” whereas `"phone": null` means “remove number.” Merging the two causes data loss.

### 3.1. Primitives and Non-Existent Values in Java

When binding JSON, verify how the framework maps absent or `null` fields into Java types. Under some binding configurations, using primitive `int` erases the distinction between **not supplied** and **value 0**. Using `Integer` allows representing the missing state in a Java object:

```java
record QuoteRequest(Integer quantity, BigDecimal unitPrice, String note) {}
```

This declaration requires `import java.math.BigDecimal;`. Once data is bound into `QuoteRequest`, both an absent `quantity` field and `"quantity": null` *may* produce `quantity() == null`, depending on library configuration. If the contract must distinguish **absent** from **explicit null**, inspect the raw JSON structure or use a dedicated presence-modeling type.

Example with Jackson `JsonNode`:

```java
JsonNode root = objectMapper.readTree(json);
boolean supplied = root.has("phone");
boolean explicitNull = supplied && root.get("phone").isNull();
```

For a standard JSON object, `has("phone")` tells whether the property exists; `get("phone").isNull()` distinguishes a property with value `null`. This illustrates JSON-level checking, assuming `objectMapper` and `json` exist. Default mapping, duplicate-key handling, and unknown fields still depend on parser configuration.

### 3.2. When Are Default Values Safe?

A default value is safe only when **published in the contract** and it does not alter the user's intent. For example, a missing `pageSize` may default to 20 if the API specifies it. However, defaulting `quantity = 1` when missing in an order request could make a customer buy an item they never intended to purchase.

Do not use empty string, `0`, `false`, or the current date as substitutes for missing data merely because they are convenient in the programming language. Wrong defaults can cause the system to return **plausible-looking yet business-incorrect results**, which are harder to detect than an explicit error.

## 4. Invalid Inputs: Classifying to Respond Properly

Not all input errors share the same root cause:

| Error Category | Example | Appropriate Handling |
| --- | --- | --- |
| Syntax or format | Malformed JSON missing a brace, badly formatted date | Reject at the decoding layer; return clear format error details. |
| Wrong type or unrepresentable | `quantity = "abc"`, integer overflowing target type | Reject type conversion; avoid silent overflow or lossy implicit coercion. |
| Missing required field | Missing `unitPrice` | Reject naming the field and requirement rule. |
| Out of valid range | `quantity = -2` or `101` | Reject stating valid bounds. |
| Cross-field rule violation | `endDate < startDate` | Validate fields together and reject. |
| Business state violation | Ordering with an expired promo code | Return a handleable business error, not masquerading as a coding bug. |
| System or dependency failure | Database unresponsive | Handle as an operational failure; do not blame user input if the input was valid. |

“Invalid” is defined **relative to the contract**. For example, `"0012"` may be a valid postal code yet an invalid quantity; user accounts may allow spaces in names while identifiers forbid them.

### 4.1. Validate Data Before Side Effects

If an API both persists an order and emits an event, verify all checkable conditions before executing side effects. For persisted data or concurrently mutable state, constraints such as “sufficient stock remains” must also be protected within an appropriate transaction or coordination mechanism.

A common mistake is writing partial data first and only then discovering invalid input. The result can be half-written records, mismatched events, or unpredictable recovery costs.

### 4.2. Normalization Does Not Mean Silently Fixing Invalid Input

Certain normalizations are permissible when explicitly defined in the contract: trimming leading/trailing whitespace on a **note**, turning blank strings into “no note,” or canonicalizing date or region-code formats.

Do not arbitrarily strip characters, truncate over-length strings, alter identifiers, coerce invalid dates into valid ones, or round prices just to make input “fit” the valid range. Doing so hides caller bugs and turns the request into something with a different meaning.

Examples:

- `"  Afternoon delivery  "` → `"Afternoon delivery"` may match the note contract.
- `"00001234"` → `"1234"` may be **wrong** if this is a customer ID or postal code.
- `quantity = 101` → silently clamping to `100` reduces the quantity the customer wanted without telling them.

For inputs used in identity authentication or authorization, be especially careful: normalization must be consistent across creation, storage, and comparison.

## 5. Java Example: Checking Boundaries and Missing Data

We implement the subtotal contract from Section 1 using Java 17+. We use `Integer` so missing state remains distinguishable after binding, `BigDecimal` for exact decimal monetary math, and a service class testable without a database.

```java
import java.math.BigDecimal;

record QuoteRequest(Integer quantity, BigDecimal unitPrice, String note) {}
record QuoteResult(BigDecimal amount, String normalizedNote) {}

final class QuoteService {
    private static final BigDecimal MAX_UNIT_PRICE =
            new BigDecimal("100000000");

    static QuoteResult calculate(QuoteRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("request is required");
        }

        Integer quantity = request.quantity();
        if (quantity == null) {
            throw new IllegalArgumentException("quantity is required");
        }
        if (quantity < 1 || quantity > 100) {
            throw new IllegalArgumentException("quantity must be 1..100");
        }

        BigDecimal unitPrice = request.unitPrice();
        if (unitPrice == null) {
            throw new IllegalArgumentException("unitPrice is required");
        }
        if (unitPrice.signum() <= 0
                || unitPrice.compareTo(MAX_UNIT_PRICE) > 0
                || unitPrice.stripTrailingZeros().scale() > 0) {
            throw new IllegalArgumentException(
                    "unitPrice must be a positive whole VND amount <= 100000000");
        }

        String note = request.note();
        if (note != null) {
            note = note.strip();
            if (note.isEmpty()) {
                note = null;
            } else if (note.codePointCount(0, note.length()) > 200) {
                throw new IllegalArgumentException(
                        "note must not exceed 200 Unicode code points");
            }
        }

        BigDecimal amount =
                unitPrice.multiply(BigDecimal.valueOf(quantity));
        return new QuoteResult(amount, note);
    }
}
```

Key points in this example:

1. **No dereference before checking:** `request == null` and `quantity == null` are handled explicitly, preventing accidental `NullPointerException` inside business logic.
2. **Exact boundary checks:** `quantity < 1 || quantity > 100` rejects 0 and 101 while accepting 1 and 100.
3. **Numeric comparison for money:** `BigDecimal.compareTo` ignores representational differences such as `10` vs. `10.00`. `stripTrailingZeros().scale() > 0` rejects truly fractional amounts while accepting `10.00` since it equals exactly 10 VND. This policy is a choice of the example contract.
4. **Exact arithmetic:** `BigDecimal.multiply` avoids binary floating-point representation errors common with `double` for money. Bounding unit price and quantity also bounds the output range.
5. **Note normalization per specification:** `String.strip` removes leading/trailing whitespace per Java's definition; blank strings become `null`, while non-empty strings are bounded by Unicode code point count.
6. **Deliberate rejection:** in this example class, `IllegalArgumentException` makes input errors clear. In a real API application, map these errors to a controlled structured response rather than exposing internal stack traces.

**Unicode note:** a Unicode code point is not the same as a “user-perceived character” (grapheme cluster). A letter with combining accents or a composite emoji can use multiple code points. If note length is specified in visible characters, agree on the proper counting unit and test Unicode combinations rather than relying solely on `String.length()`.

In larger projects, checks can be extracted into a validated value object, Bean Validation at the API boundary, or a structured error collector. The aim here is to show **each contract decision**, not to force every program to use the same exception type.

## 6. Testing: Accepting Correctly and Rejecting Correctly

Testing correctness must verify **both directions**: valid cases produce accurate results; invalid cases are rejected **for the right reason and before any side effects**. Merely checking that “the program does not crash” is insufficient.

### 6.1. Test Matrix from the Contract

| Input or Scenario | Expectation |
| --- | --- |
| Quantity 1, unit price 10,000 | Accept, total 10,000 |
| Quantity 100, unit price 10,000 | Accept, total 1,000,000 |
| Quantity 0, -1, or 101 | Reject `quantity` |
| Quantity missing or `null` | Reject as required |
| Unit price 0 or negative | Reject `unitPrice` |
| Unit price 100,000,000 | Accept at upper bound |
| Unit price 100,000,001 | Reject for exceeding bound |
| Unit price 10.00 | Accept if represented as `BigDecimal("10.00")` |
| Unit price 10.25 | Reject for fractional Dong |
| Unit price missing or `null` | Reject as required |
| Note absent, `null`, `""`, or whitespace-only | Accept, `normalizedNote == null` |
| Note with exactly 200 code points | Accept |
| Note with 201 code points | Reject |
| Malformed JSON, wrong type, or unparseable number | Reject at decoding/binding layer before invoking service |

In the table, “Malformed JSON” must be tested at the HTTP or parser layer because `QuoteService` receives an already constructed Java object. Do not assume unit tests on the service prove the JSON library handles data-type errors properly.

### 6.2. JUnit 5 Test Example

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class QuoteServiceTest {
    private static QuoteRequest request(Integer quantity, String price,
                                        String note) {
        return new QuoteRequest(
                quantity, new BigDecimal(price), note);
    }

    @Test
    void acceptsBothQuantityBoundaries() {
        assertEquals(new BigDecimal("10000"),
                QuoteService.calculate(request(1, "10000", null)).amount());
        assertEquals(new BigDecimal("1000000"),
                QuoteService.calculate(request(100, "10000", null)).amount());
    }

    @ParameterizedTest
    @ValueSource(ints = {-1, 0, 101})
    void rejectsQuantitiesOutsideTheAllowedRange(int quantity) {
        assertThrows(IllegalArgumentException.class,
                () -> QuoteService.calculate(request(quantity, "10000", null)));
    }

    @Test
    void rejectsMissingRequiredValues() {
        assertThrows(IllegalArgumentException.class,
                () -> QuoteService.calculate(request(null, "10000", null)));
        assertThrows(IllegalArgumentException.class,
                () -> QuoteService.calculate(new QuoteRequest(1, null, null)));
        assertThrows(IllegalArgumentException.class,
                () -> QuoteService.calculate(null));
    }

    @Test
    void verifiesPriceRangeAndFractionalValues() {
        assertEquals(new BigDecimal("100000000"),
                QuoteService.calculate(request(1, "100000000", null)).amount());
        assertEquals(new BigDecimal("10.00"),
                QuoteService.calculate(request(1, "10.00", null)).amount());
        for (String invalid : new String[]{"0", "-1", "10.25", "100000001"}) {
            assertThrows(IllegalArgumentException.class,
                    () -> QuoteService.calculate(request(1, invalid, null)));
        }
    }

    @Test
    void normalizesOptionalNoteAndChecksItsLength() {
        assertNull(QuoteService.calculate(request(1, "10", "   ")).normalizedNote());
        assertEquals("Afternoon delivery",
                QuoteService.calculate(request(1, "10", "  Afternoon delivery  "))
                        .normalizedNote());
        assertEquals("x".repeat(200),
                QuoteService.calculate(request(1, "10", "x".repeat(200)))
                        .normalizedNote());
        assertThrows(IllegalArgumentException.class,
                () -> QuoteService.calculate(request(1, "10", "x".repeat(201))));
    }
}
```

Note: `BigDecimal("10.00")` has scale 2 and is compared with `equals` against that exact representation in the example. When you only need to compare **numeric value**, use `compareTo(...) == 0`, or canonicalize monetary scale before asserting; `BigDecimal.equals` also checks `scale`.

These cases test key points of the sample contract. They **do not prove** that the JSON decoder, HTTP status codes, schema, or database transactions are handled correctly; those require tests at their respective layers.

## 7. Boundary Values Commonly Overlooked

The following cases often cause bugs even when a program already has input validation statements.

### 7.1. Integer Overflow and Casting

Java `int` spans `-2_147_483_648` to `2_147_483_647`. If an operation exceeds these bounds, ordinary `int` addition or multiplication can **overflow without throwing an exception**.

```java
int quantity = 100_000;
int unitPrice = 100_000;

int wrongTotal = quantity * unitPrice; // int overflow
long safeTotal = (long) quantity * unitPrice; // 10_000_000_000
```

Here, casting `quantity` to `long` **before multiplication** ensures arithmetic runs in `long`. Casting after multiplying in `int` cannot recover the overflowed bits. If the calculation can still exceed `long`, use `Math.multiplyExact` to detect overflow or wider types like `BigInteger`/`BigDecimal` as appropriate.

Tests should cover:

- Largest business-valid values.
- Products or sums reaching maximum sizes stored or sent via API.
- Values unrepresentable in the target type.
- Unexpected negative numbers when the contract permits only positive values.

For instance, `Integer.parseInt("2147483648")` throws `NumberFormatException` because it exceeds `int` bounds; this is an input parsing error, not a reason to default to 0 and continue business processing.

### 7.2. Floating-Point Numbers and Comparisons

In many cases, `double` cannot represent decimal fractions such as 0.1 exactly. When money is needed, consider constructing `BigDecimal` from **decimal strings** or a controlled representation:

```java
BigDecimal exact = new BigDecimal("0.1");
BigDecimal fromDouble = new BigDecimal(0.1);
// The two values are not strictly equivalent.
```

Do not use direct floating-point equality to decide an exact business threshold. If a contract allows tolerance, explicitly define the tolerance threshold and how it applies; do not use an arbitrary epsilon for every quantity.

When designing JSON formats, specify how `NaN`, infinity, very large numbers, numeric strings, and scientific notation are handled. Standard JSON does not represent `NaN` or infinity as numeric values; how parsers handle non-standard values depends on configuration.

### 7.3. Strings, Unicode, and Whitespace

`String.length()` returns the number of **UTF-16 code units**, not necessarily Unicode code points or visible characters. Therefore, a limit like “name at most 50 characters” must specify how “character” is counted.

Inputs to consider:

- Empty string, spaces only, tabs, or newlines.
- Non-ASCII characters, emoji, letters with combining marks.
- Strings containing control characters or invisible characters.
- Text right at the limit and over the limit after normalization.
- Very long strings that could consume excessive memory or processing time.

For example, `"é"` can be represented as a single precomposed code point or as `e` plus a combining acute accent; both render identically yet differ in byte sequences and code point counts. If the business requires matching under Unicode normalization, choose a consistent policy and verify it at both creation and lookup; do not blindly apply normalization to passwords, technical keys, or digital signatures.

### 7.4. Dates, Times, and Time Zones

A date is more than a well-formatted string. You must verify whether the calendar date exists, whether exact deadline instants are valid, and whether data carries a time zone.

Examples:

- February 29 exists only in leap years.
- `endDate` earlier than `startDate` is invalid if the contract requires an ordered range.
- For an event expiring at 10:00, is 10:00 sharp included or excluded?
- Local wall-clock times during Daylight Saving Time transitions can repeat or fail to exist in certain time zones.

Use types matching semantics: `LocalDate` for calendar dates, `Instant` for global instants, `ZonedDateTime` when time-zone context is needed. For rules depending on current time, inject a `Clock` into business components so tests can deterministically verify before, on, and after deadlines without depending on the system clock.

### 7.5. Collections and Relationships Between Elements

A valid list may have size limits, nesting depth limits, ordering requirements, or uniqueness rules. Cases to inspect include:

- Missing list property; `null` list; empty list `[]`.
- Single valid element; exact limit count; exceeding limit.
- `null` elements or mistyped elements; duplicate elements.
- Two line items with the same product ID but different prices.
- Aggregate sum across elements exceeding a limit even though each element is individually valid.

Validating each element is necessary but insufficient if the contract also includes **collection-level invariants**, such as total quantity per SKU not exceeding stock.

## 8. Cross-Field Constraints and Invariants

An input can pass every single-field check yet remain invalid when fields are combined. For example, both `startDate` and `endDate` are valid dates, yet `endDate` precedes `startDate`.

```java
import java.time.LocalDate;

final class DateRangeRules {
    static void check(LocalDate startDate, LocalDate endDate) {
        if (startDate == null || endDate == null) {
            throw new IllegalArgumentException("startDate and endDate are required");
        }
        if (endDate.isBefore(startDate)) {
            throw new IllegalArgumentException("endDate must be on or after startDate");
        }
    }
}
```

Here, the date range allows equal endpoints. If the contract requires at least one full day, the right condition differs. Clarify “is the end date inclusive?” when translating date ranges into data queries; many APIs prefer half-open intervals `[start, end)` to avoid double-counting across adjacent ranges.

Other common cross-field invariants:

- If `paymentMethod = "CARD"`, a valid confirmation reference must be present.
- If `discountPercent` is non-null, it must fall within the specified range and not coexist with an incompatible discount type.
- `minPrice <= maxPrice` when both bounds are provided.
- Delivery time must follow order creation time if business rules require it.
- Ordered quantity must not exceed inventory at the moment the transaction executes.

Rules tied to **concurrently mutable state**, such as available warehouse stock, must be protected by transactions or appropriate contention controls. An earlier “in stock” check performed on the frontend or in an unlocked query does not guarantee the condition still holds when writing the order.

## 9. Designing Error Responses So Callers Can Recover

When input is invalid, correct behavior includes **not executing the forbidden action** and **telling the sender how to fix it**. For an API, an error payload might be structured as:

```json
{
  "code": "INVALID_FIELD",
  "field": "quantity",
  "message": "quantity must be between 1 and 100",
  "details": {
    "minimum": 1,
    "maximum": 100
  }
}
```

This is an illustrative design, not a mandatory standard. HTTP status choice depends on the contract: `400 Bad Request` is commonly used for invalid request data, `422 Unprocessable Content` may distinguish semantic errors in some APIs, and `409 Conflict` may suit state conflicts. Do not change classification arbitrarily across endpoints; callers need a consistent contract. Dependency failures or implementation bugs must never be disguised as client input errors.

A helpful error response should:

- Provide a **stable error code** for machine handling and an explanatory message for humans.
- Identify the violated field or rule whenever possible.
- Never leak stack traces, SQL queries, secrets, sensitive identifiers, or infrastructure details.
- Behave consistently when multiple fields are invalid simultaneously: returning either the first error or a collection of errors is fine if specified by the contract.
- Support tracing in logs/telemetry via a correlation ID without logging unnecessary sensitive data.

If an API needs to return multiple errors at once, an `errors[]` structure containing error codes and field paths can be used. Even when an API returns only the first error, validation order should stay consistent so tests and callers can predict it.

### Layer Responsibilities

| Layer | Validation Types to Handle | Examples |
| --- | --- | --- |
| Decoder and binding | Syntax, types, payload size, unparseable values | Malformed JSON, number outside `int` range. |
| HTTP / API layer | Required fields, formats, request acceptance rules | Consistent status codes and error payload structure. |
| Business layer | Value domains, cross-field relations, invariants, permissions | Allowed quantities, valid date ranges, order policies. |
| Storage / transaction layer | Constraints enforced on write, including concurrent updates | Unique keys, stock checks, referential constraints. |

Not every check needs to be duplicated in every layer. However, critical constraints must never rely solely on UI validation, since the backend receives requests from other sources too.

## 10. Building a Meaningful Test Suite

A systematic way to select tests for a new feature:

1. **Write the contract.** List fields, types, valid ranges, defaults, cross-field rules, and expected outputs/errors.
2. **Partition the inputs.** Include valid data, missing data, wrong types, out-of-range values, invalid states, and oversized payloads.
3. **Locate the boundaries.** For integers choose `min-1, min, min+1, max-1, max, max+1` where representable; for time choose before/at/after deadlines.
4. **Pick high-risk combinations.** You do not need the full Cartesian product of all fields; prioritize pairs or combinations that interact semantically, such as “exact max quantity” combined with “exact max unit price.”
5. **Verify both output and side effects.** When input is invalid, check that no new order or stray transaction was created if the feature mutates state.
6. **Add integration tests.** Verify parser, binding, validation, HTTP responses, and database constraints under realistic configuration.
7. **Learn from past bugs.** Every fixed boundary bug should get a regression test confirming expected behavior and preventing recurrence.

**Property-based testing** can complement fixed examples. Instead of picking only 5 values, generate many valid values and assert invariants—for example, “for `1 <= quantity <= 100`, result equals `unitPrice × quantity`,” or “every out-of-range `quantity` must be rejected.” Constrain generated data so property assumptions hold, while keeping explicit near-boundary cases since they document the contract more clearly.

**Fuzz testing** with random or malformed inputs can uncover crashes, parser mishandling, and excessive resource consumption. Still, “no crash” is not sufficient proof of correctness: a successful return with a miscalculated price is still a bug.

When writing automated checks, distinguish:

- **Oracle:** the right outcome or behavior derived from requirements, not mechanically copied from the formula under test.
- **Determinism:** tests must not unnecessarily depend on current wall-clock time, shared mutable data, or execution order.
- **Failure messages:** clearly state inputs, violated rules, and observed outputs so developers can isolate defects quickly.

## 11. Common Mistakes to Avoid

| Mistake | Why It Is Dangerous | How to Fix |
| --- | --- | --- |
| Testing only mid-range values | Misses `<`/`<=` bugs at boundaries | Test exact thresholds and adjacent values. |
| Treating `null`, absent fields, `0`, and `""` as identical | Can fabricate dummy values or delete data on update | Define each case's meaning in the contract. |
| Coercing types automatically to “salvage” data | Can lose decimals, strip leading zeros, or overflow | Convert explicitly and reject unrepresentable values. |
| Testing only the happy path | Leaves error handling unknown | Test invalid data and confirm absence of side effects. |
| Relying solely on frontend validation | Backend can still receive requests from other callers | Enforce critical invariants in backend/transactions. |
| Silently rounding or truncating inputs | Quietly alters sender intent | Normalize only per contract; otherwise reject with explanation. |
| Measuring length via `String.length()` when the contract specifies visible characters | Unicode may be counted unexpectedly | Agree on the measurement unit and test Unicode. |
| Checking stock once and assuming it stays valid | Concurrency races between requests can occur | Protect constraints at transaction commit time. |

## 12. Practice Scenario

An order creation API has these fields:

- `productId`: required, string code of length 1 to 30 following the system's published character rules.
- `quantity`: required, integer from 1 to 20.
- `couponCode`: optional; absent means no promo code, and `null` is also accepted under this contract.
- `deliveryDate`: required, delivery date no earlier than today in the configured business time zone.

Carry out the following:

1. **Partition the data:** for `quantity` and `productId`, list at least three valid/invalid partitions. Identify what constraints must be further specified before implementation (such as the allowed character set for product IDs).
2. **Choose boundary cases:** propose test values for quantity `0, 1, 2, 19, 20, 21`; predict acceptance or rejection for each.
3. **Identify missing data:** compare `couponCode` absent, `null`, `""`, and `"   "`; which cases are equivalent only if the contract explicitly says so?
4. **Test delivery dates:** design cases for before today, today, tomorrow, and a time-zone boundary case. Explain why a controlled `Clock` or current date should be injected into tests.
5. **Test safely:** given `quantity = 21`, describe how to verify no order was created and no order-confirmation event was emitted; what information should the error response contain?

**Self-check hints:** `quantity = 1` and `20` are valid on the closed interval; `0` and `21` are rejected. For `couponCode`, only *absent* and `null` are already equivalent per the contract; policy for empty and whitespace-only strings still needs a decision. Because delivery date relies on local calendar dates, two machines in different time zones can observe different “todays” at the exact same instant, so date bounds must rely on the designated business time zone.

## Key Takeaways

Correctness is not merely returning the right output for familiar valid inputs. Programs must also **accept exact boundary values, accurately distinguish forms of missing data, and reject unsuitable inputs in a controlled manner**. A reliable approach is to define the contract first, partition input domains, test near boundaries, protect invariants at the right layer, and test both success and failure paths. When contracts are explicit, readers understand intent, maintainers can predict impact, and the system behaves more reliably under unexpected inputs.
