# Normal, Boundary, Error, and Unusual Data Cases

A test suite can pass hundreds of cases yet still miss the most important defects: failing right at a threshold, accepting invalid data, mishandling special characters, or leaving corrupted state after an exception. This happens when we only test **a few familiar examples**, instead of actively seeking the different classes of situations software must handle.

In the **Test Evidence** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, the goal is to understand how testing provides **scoped yet verifiable evidence** for code quality: whether code is reliable, understandable, and safe to change. This lesson focuses on four complementary categories of test cases: **normal, boundary, error, and unusual data**.

## 1. What are tests evidence of?

A **test case** is more than a function call. It needs to specify:

- **Initial conditions:** data, state, dependencies, configuration, or environment before execution.
- **Action:** the method, API, or workflow being executed.
- **Expected outcome:** return value, exception, state, side effects, and what **must not happen**.
- **Actual outcome:** what is observed when running the test.
- **Comparison criteria:** the rule determining pass or fail.

The expected outcome is also determined via a **test oracle**: the source used to decide whether the software behaves correctly. The oracle should be based on **business requirements, contracts, or independent rules**, rather than merely copying the formula already inside the code under test.

For example, if the requirement states “orders of **500,000 VND or more** receive free shipping”, the oracle for a **500,000 VND** order is a shipping fee of **0 VND**. If the test simply repeats the implementation's expression **subtotal > 500_000**, both code and test can share the same comparison operator bug.

### 1.1. Why is testing not absolute proof?

A passing test case proves that **under those preconditions and observations**, the system satisfies the oracle. It does not prove that all inputs, all concurrency schedules, and all external failures are handled properly.

For example, a test passing with one record may still miss defects when:

- The dataset has millions of records.
- Two users update a value concurrently.
- The database returns an error after the first step has already written.
- A string contains Unicode characters or newline characters.
- A request is retried after a timeout, causing duplicate side effects.

Therefore, the value of a test suite comes from **the chosen risk scope**, **accurate oracles**, **reproducibility**, and **appropriate observability**, not solely from case count or green pass rate.

## 2. Four categories of test cases

| Category | Primary goal | Example | Question when testing |
| --- | --- | --- | --- |
| **Normal** | Prove typical valid flows work properly | Buying 2 books at a defined price | Does the result match common rules? |
| **Boundary** | Find defects at transition points between value domains | Quantity 1, 100; fee threshold 500,000 | Are **<**, **<=**, **>**, **>=** exact? |
| **Error** | Verify rejection or recovery when preconditions are invalid or operations fail | Quantity 0; DB query failure | Do exceptions, state, and side effects follow the contract? |
| **Unusual/anomalous data** | Uncover hidden assumptions about format, structure, or data distribution | Strings with spaces, Unicode, control chars, large files, or duplicate records | Does the system handle them consistently, safely, and intentionally? |

**The categories are not four isolated boxes.** For example, an empty string is both a length boundary case and potentially an error input. A **Long.MAX_VALUE** value is both a numeric type boundary and a potential multiplication overflow trigger. Classify by **testing intent** rather than arguing a case belongs strictly to one box.

An important point: **unusual data does not mean invalid data**. A username with Vietnamese diacritics, apostrophes, or unusual length may be completely valid. The system must follow the contract, not reject data simply because it is uncommon.

## 3. Designing normal cases

Normal cases confirm that a feature satisfies the main workflow when inputs and dependencies are valid.

Example of a line-item pricing system:

~~~text
Input: SKU BOOK-7
Quantity: 2
Unit price: 90,000 VND
Result: 180,000 VND
~~~

This case is useful because the result is easy to understand and represents common user actions. However, with only this case, the following defects could remain hidden:

- The program only accepts quantities of 2 or more, missing valid quantity 1.
- The program accidentally allows quantity 101 beyond the limit.
- SKUs with trailing spaces are silently accepted.
- Multiplying large numbers overflows the numeric type.

A good set of normal cases should include **meaningful representatives**, such as a free item priced at 0 if business rules allow it, a typical high-value order, or an SKU containing valid hyphens.

There is no need to create hundreds of variants differing only in SKU name without exercising new behavior.

## 4. Designing boundary cases

### 4.1. Equivalence partitioning

**Equivalence partitioning** divides the input domain into groups expected to trigger similar handling behavior under a rule.

Suppose valid quantities are **1 to 100**, inclusive:

| Data partition | Example | Expectation |
| --- | --- | --- |
| Below valid range | -1 or 0 | Reject |
| Within valid range | 2 or 50 | Accept |
| Above valid range | 101 or 1,000 | Reject |

One representative case per partition can illustrate general handling. However, bugs very often occur at **transition points**, so boundary value testing is needed.

### 4.2. Boundary value analysis

For the valid range **1..100**, a typically useful value set is:

~~~text
0 | 1 | 2 ... 99 | 100 | 101
    ^                 ^
    Lower bound       Upper bound
~~~

| Value | Purpose |
| ---: | --- |
| 0 | Just below lower bound; must be rejected |
| 1 | At exact lower bound; must be accepted |
| 2 | Just above lower bound; must be accepted |
| 99 | Just below upper bound; must be accepted |
| 100 | At exact upper bound; must be accepted |
| 101 | Just above upper bound; must be rejected |

If the rule is **500,000 VND or more is free**, test **499,999**, **500,000**, and **500,001** in integer VND. If a time rule says “after deadline” rather than “from expiration time onward”, check timestamps **before, equal to, and after** the deadline at the system's precision.

**Do not overlook data type boundaries.** For example, if totals are stored as **long**, multiplying quantity by unit price can overflow. Individually valid inputs do not guarantee the result is representable.

### 4.3. Boundaries are not only numbers

Other boundaries worth checking:

- **String length:** 0, 1, maximum allowed, maximum + 1 characters.
- **Element count:** empty list, single element, exact limit, over limit.
- **Time:** exact registration closing time, 1 ms before/after, leap days if relevant.
- **Access rights:** exact session expiration time, authorization boundaries.
- **State:** steps right before/after an order transitions from **PENDING** to **PAID**.
- **System load:** when a connection pool has one connection left or is exhausted, if relevant to the contract.

Not all of these require a test case in every function. Select only the boundaries that affect the **rules of the unit under test**.

## 5. Testing error cases

Error cases must verify not only that **an error occurs**, but also that **the error is reported at the right place and leaves no corrupted state**.

They can be grouped as:

| Error category | Example | Evidence to obtain |
| --- | --- | --- |
| Invalid input | Negative quantity, empty SKU | Rejected with appropriate error type and details |
| Arithmetic error | Integer overflow, disallowed division | Does not return a wrong value or silently round outside contract |
| Dependency failure | DB unavailable, network service timeout | Error propagated/mapped properly; does not falsely report success |
| Mid-step failure | Partial data written, then next step fails | Transaction rolls back or valid intermediate state is recorded |
| Retry failure | Lost response after external party processed request | No duplicate side effects if request supports idempotency |
| Cleanup failure | Closing connection/file fails | Resource handled per contract and original error is not masked |

### 5.1. Checking exceptions and post-exception state

Suppose a transfer method throws **IllegalStateException** on insufficient balance. Testing only:

~~~java
assertThrows(IllegalStateException.class,
        () -> ledger.transfer(500_000L));
~~~

is insufficient if the code already deducted the source balance **before** throwing the exception. Add:

~~~java
long sourceBefore = ledger.sourceBalance();
long targetBefore = ledger.targetBalance();

assertThrows(IllegalStateException.class,
        () -> ledger.transfer(500_000L));

assertEquals(sourceBefore, ledger.sourceBalance());
assertEquals(targetBefore, ledger.targetBalance());
~~~

**ledger** is an illustrative object with an API defined in context; the two snippets are not a complete Java class. The key point is **checking invariants after failure**, not merely checking the throw path.

### 5.2. Expected errors vs. unexpected errors

If a user enters quantity 0, that is a predictable **validation error**. If the DB connection fails while saving an order, that is an **operational error**. API contracts may map these to different response statuses; never catch all exceptions and default to returning success.

Tests need to decide:

- Which error type does the caller receive?
- Is there an appropriate message without leaking sensitive data?
- What had the system already written or sent before the failure?
- Can it be retried? Does retrying require an idempotency key?
- Are resources and state cleaned up consistently?

## 6. Unusual data and hidden assumptions

Unusual data may still be **valid**, or invalid depending on the published rule. The goal of testing is to uncover unstated assumptions.

### 6.1. Strings and Unicode

For instance, a user display name might contain:

- Accented characters: **Đặng**, **Nguyễn**.
- Leading/trailing spaces or consecutive spaces.
- Single quotes, double quotes, hyphens.
- Emoji or characters outside the Basic Multilingual Plane.
- Two visually identical strings with different Unicode normalization forms.
- Empty strings, whitespace-only strings, or overly long strings.
- Newlines, tabs, and control characters.

Handling policy depends on the **role of the field**. Vietnamese diacritics in a display name are normally valid; an internal product code might be restricted to a specific ASCII pattern. Do not apply the same rule to two different data domains.

If the system needs Unicode normalization, specify the normalization form and test consistency. Do not arbitrarily uppercase an identifier or strip spaces if doing so can change the identifier's meaning.

### 6.2. Collection and file data

| Unusual data | Risk | Test example |
| --- | --- | --- |
| Empty list | Assuming a first element always exists | Summing an empty list per contract |
| Duplicate records | Duplicate writes, double counting | Two CSV rows with the same identifier |
| Missing or extra columns | Shifted column mapping | File with headers in a different order |
| Different line endings | Wrong line splitting | CRLF and LF |
| Leading BOM | First column name mismatch | UTF-8 CSV with BOM |
| Extremely large values | Overflow, out-of-memory | Quantities at type bounds or very large files |
| Out-of-order values | Assuming data is already sorted | Event B arrives before Event A |
| Case differences in IDs | Mismatched key lookup | Two codes differing only in letter case |

Some of these should be tested at the **parser or integration layer**, rather than cramming everything into tests for a pure arithmetic function.

### 6.3. Missing data vs. zero value

For instance, a unit price of **0 VND** may be valid for a promotional gift item. However, **omitting the unit price field** in a request is not necessarily equivalent to a unit price of 0.

If a DTO uses primitive **long**, certain mapping mechanisms might substitute 0 for a missing value depending on configuration. When the contract needs to distinguish “missing” from “0”, use input types or validation rules that preserve the distinction.

Similarly, a **null** string, empty string, and whitespace-only string do not necessarily mean the same thing. Tests must reflect **each field's contract**, rather than applying one default assumption.

## 7. Self-contained Java example: line total calculation

Consider a pure API calculating the total price of a line item. Example contract:

1. **sku** is a product code of **1 to 12 ASCII characters**; the first character is uppercase **A–Z**, and subsequent characters are **A–Z**, **0–9**, or hyphen **-**. Do not automatically trim or change letter case.
2. **quantity** is in **1..100**, inclusive.
3. **unitPriceVnd** is a **non-negative** integer; price 0 is accepted.
4. **totalVnd** equals **quantity × unitPriceVnd**; if it exceeds the **long** range, the API throws **ArithmeticException** rather than returning an overflowed result.
5. Invalid data violating the first three conditions causes the API to throw **IllegalArgumentException**.
6. No I/O or external state mutation; identical inputs produce identical results or errors.

This is an **illustrative contract**, not a mandatory rule for every application. Accented or lowercase SKUs may be completely valid in another system.

### 7.1. Implementation

~~~java
public record LineQuote(
        String sku,
        int quantity,
        long unitPriceVnd,
        long totalVnd) {}
~~~

~~~java
import java.util.regex.Pattern;

public final class LinePricing {
    private static final Pattern SKU_PATTERN =
            Pattern.compile("[A-Z][A-Z0-9-]{0,11}");

    private LinePricing() {}

    public static LineQuote quote(
            String sku, int quantity, long unitPriceVnd) {
        if (sku == null || !SKU_PATTERN.matcher(sku).matches()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity < 1 || quantity > 100) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        if (unitPriceVnd < 0) {
            throw new IllegalArgumentException("Negative price");
        }

        long totalVnd = Math.multiplyExact(unitPriceVnd, quantity);
        return new LineQuote(sku, quantity, unitPriceVnd, totalVnd);
    }
}
~~~

This snippet uses **record**, available since Java 16; the two **public** declarations are shown separately, corresponding to two Java source files in a real project. The **Pattern** requires an initial **A–Z** character followed by up to 11 characters, giving a total length of **1..12**. **Math.multiplyExact** ensures multiplication does not silently overflow.

### 7.2. Test case table from the contract

| Category | sku | quantity | unitPriceVnd | Expectation |
| --- | --- | ---: | ---: | --- |
| Normal | BOOK-7 | 2 | 90,000 | totalVnd = 180,000 |
| Normal | A9 | 5 | 20,000 | totalVnd = 100,000 |
| Lower bound | A | 1 | 0 | totalVnd = 0 |
| Quantity upper bound | A12345678901 | 100 | 9,000 | totalVnd = 900,000 |
| Numeric type bound | B | 1 | Long.MAX_VALUE | totalVnd = Long.MAX_VALUE |
| Quantity error | BOOK-7 | 0 | 90,000 | IllegalArgumentException |
| Quantity error | BOOK-7 | 101 | 90,000 | IllegalArgumentException |
| Unit price error | BOOK-7 | 2 | -1 | IllegalArgumentException |
| Overflow error | B | 2 | Long.MAX_VALUE | ArithmeticException |
| Unusual data | book-7 | 2 | 90,000 | Invalid SKU due to lowercase |
| Unusual data | BOOK-7 with trailing space | 2 | 90,000 | Invalid SKU; no auto-trim |
| Unusual data | SÁCH-1 | 2 | 90,000 | Invalid SKU per example ASCII pattern |
| Unusual data | null or empty string | 2 | 90,000 | Invalid SKU |

**Oracles are derived from the contract before looking at code.** For example, quantity 100 is valid under the “1..100” rule; quantity 101 is rejected. If the code checks **quantity >= 100** and rejects 100 as well, the boundary case will catch that bug.

### 7.3. JUnit 5 tests for valid cases

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.params.provider.Arguments.arguments;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class LinePricingValidTest {
    static Stream<Arguments> validLines() {
        return Stream.of(
                arguments("BOOK-7", 2, 90_000L, 180_000L),
                arguments("A9", 5, 20_000L, 100_000L),
                arguments("A", 1, 0L, 0L),
                arguments("A12345678901", 100, 9_000L, 900_000L),
                arguments("B", 1, Long.MAX_VALUE, Long.MAX_VALUE));
    }

    @ParameterizedTest
    @MethodSource("validLines")
    void quotesNormalAndBoundaryValues(
            String sku, int quantity,
            long unitPriceVnd, long expectedTotalVnd) {
        LineQuote result =
                LinePricing.quote(sku, quantity, unitPriceVnd);

        assertEquals(sku, result.sku());
        assertEquals(quantity, result.quantity());
        assertEquals(unitPriceVnd, result.unitPriceVnd());
        assertEquals(expectedTotalVnd, result.totalVnd());
    }
}
~~~

The **expectedTotalVnd** values are written directly from the oracle table. Do not call **Math.multiplyExact** inside the expected expression, so that tests do not accidentally copy the exact same calculation bug as the implementation if the formula later becomes more complex.

### 7.4. JUnit 5 tests for error and unusual data cases

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;

class LinePricingInvalidTest {
    @ParameterizedTest
    @ValueSource(ints = {-1, 0, 101, 1_000})
    void rejectsQuantityOutsideOneToHundred(int quantity) {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> LinePricing.quote("BOOK-7", quantity, 90_000L));
        assertEquals("Invalid quantity", error.getMessage());
    }

    @Test
    void rejectsNegativePrice() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> LinePricing.quote("BOOK-7", 2, -1L));
        assertEquals("Negative price", error.getMessage());
    }

    @Test
    void rejectsArithmeticOverflow() {
        assertThrows(ArithmeticException.class,
                () -> LinePricing.quote("B", 2, Long.MAX_VALUE));
    }

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {
        "book-7",
        "BOOK-7 ",
        "A B",
        "SÁCH-1",
        "A123456789012",
        "A\nB"
    })
    void rejectsUnexpectedSkuFormats(String sku) {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> LinePricing.quote(sku, 2, 90_000L));
        assertEquals("Invalid SKU", error.getMessage());
    }
}
~~~

In Java string literals, **"A\nB"** represents a code containing a **newline character**, not two separate codes. In a real project, the **JUnit Jupiter Params** dependency is required for parameterized test annotations.

The tests here verify **both the exception type and the message for validation errors** because the example contract specifies those messages. If messages are not part of a public contract, prefer stable error types or error codes so tests do not become brittle over wording tweaks.

### 7.5. What has not been covered by this example?

This is a pure calculation, so there is no need to simulate a database or network yet. However, if the function is called from an order API, additional boundary tests are needed:

- Is a JSON payload missing **quantity** mapped to an unintended value?
- Are two orders with the same request ID persisted or charged twice on retry?
- When **quote** rejects data, is the payment gateway guaranteed **not to have been called**?
- For a multi-line list, if one line is invalid, is the whole order rejected or only that line skipped per contract?
- When data comes from a file with a BOM or different line endings, does the parser map it properly into the input fields?

These checks belong to the API, parser, or orchestration layer, because they depend on how the system combines components rather than on **LinePricing** alone.

## 8. Choosing test cases by risk, not by count

Not every combination needs its own test case. If an input has 20 fields, trying every value of every field can create an enormous combinatorial space. Prioritize by:

1. **Severity:** can a bug cause financial loss, data leaks, or broken authorization?
2. **Likelihood:** do users encounter that scenario often?
3. **Rule complexity:** are there many branches, thresholds, states, and dependencies?
4. **Defect history:** which areas have caused incidents or repeated fixes?
5. **Integration boundaries:** does data cross systems with differing format assumptions?
6. **Observability:** if wrong, will the system catch it quickly or let it persist silently?

For instance, in a payment API, testing retry after timeout may matter far more than trying 100 order IDs differing only in the last digit. For a CSV parser, data with quotes, commas, and embedded newlines may matter more than varying ordinary numeric values.

### 8.1. Condition-based test case selection table

| Condition present in contract | Try at minimum |
| --- | --- |
| Comparison threshold | Below, equal to, above threshold |
| Valid value range | Just outside and just inside both boundaries |
| Required field | Missing, null, empty, or whitespace-only depending on type |
| Unicode data | Valid representatives and disallowed forms per rules |
| Arithmetic calculation | 0 if valid, large values, overflow, rounding |
| Collections | Empty, single item, duplicate items, multiple items |
| State machine | Valid transitions and forbidden transitions |
| I/O or transactions | Success, failure before and after write step, recovery |
| Timeouts/retries | Uncertain outcome, retry, potential duplicate side effects |
| Concurrent access | Two operations competing for the same data |

This table is a **risk-driven checklist of suggestions**, not a demand to force every data type into every test suite.

## 9. Combining test levels

A single risk may need evidence at multiple levels.

| Level | Suitable tests | Limits |
| --- | --- | --- |
| **Unit test** | Pricing functions, validation, in-memory state transitions | Does not prove DB/network works properly |
| **Component test** | Parser handling unusual data, repository with test DB | Does not yet prove the full end-to-end flow runs in reality |
| **Integration test** | DB writes, rollbacks, API synchronization, queues | Time-consuming and requires environment management |
| **End-to-end test** | User performing workflow and observing outcome | Hard to isolate causes, usually slower |
| **Load/soak test** | High load, resource leaks, p95/p99 latency | Does not substitute for functional correctness checks on individual values |

Examples:

- Unit tests catch **>** instead of **>=** at a threshold.
- Integration tests catch a DTO missing a field being turned into a wrong default value.
- Concurrency tests catch two requests updating a record from stale data.
- Long-running load tests catch connections not being returned to the pool after error paths.

Do not force a unit test to prove properties observable only across an integrated system.

## 10. Test evidence must be trustworthy

### 10.1. Reproducibility

A good test should control data, time, randomness, and dependencies where possible.

For example, testing “at exact expiration time” should not rely directly on **LocalDateTime.now()** and hope the thread executes in the exact second needed. Inject **Clock.fixed(...)** or pass a specific timestamp into the policy.

For concurrency tests, use **CountDownLatch** or suitable coordination tools to create contention instead of sleeping an arbitrary duration. Even so, passing once does not prove every concurrent schedule is safe.

### 10.2. Independent and sufficiently strong oracles

A weak assertion:

~~~java
assertNotNull(LinePricing.quote("BOOK-7", 2, 90_000L));
~~~

This test passes even if the calculation returns the wrong total. A stronger assertion checks **180,000 VND**, the relevant result fields, and any conditions required by the contract.

For flows with side effects, the oracle may need to check **no email sent**, **no charge made**, or **no DB write** when input is rejected. Checking only HTTP 400 without verifying post-error state can miss dangerous behavior.

### 10.3. Measuring coverage without equating it to quality

**Code coverage** shows which code was executed in tests according to the chosen metric (lines, branches, etc.). It **does not show whether assertions are accurate or strong**. A branch that is executed without verifying its output can still harbor defects.

**Mutation testing** introduces intentional modifications, such as changing **quantity > 100** to **quantity >= 100**, to see whether the test suite catches the difference. If the test for exact quantity **100** exists with a valid oracle, this change should cause the test to fail.

Mutation testing is useful for evaluating the defect-detection strength of assertions, though it has limits: some mutations are behaviorally equivalent, or irrelevant to the business risks of interest. Do not use a single percentage as a complete measure of software quality.

### 10.4. Distinguishing stable tests from flaky tests

A *flaky* test can pass or fail without meaningful code changes. Some causes:

- Dependence on real-time clocks or runner time zones.
- Dependence on test execution order.
- Using shared data that is not cleaned up.
- Races between asynchronous tasks.
- Unstable connections to external services.
- Waiting with overly short sleeps or overloaded test environments.

Unstable red results reduce evidence value because teams struggle to distinguish real bugs from noise. Fix the root cause and document the environment instead of defaulting to re-running until green.

## 11. Documenting results and traceability

When a test suite is used as evidence in reviews, CI, or acceptance, readers need to know:

- Which **requirement/contract** is being verified.
- Which **risk category** the test case represents.
- Which **inputs, environment, and baseline data** were used.
- Where **expected results** were derived from.
- **Actual results** and pass/fail conditions.
- **Remaining limits**: which defect types were not tested and why a blanket conclusion cannot be drawn.

Sample evidence table template (**illustrative** data, not actual run results):

| Case ID | Requirement | Key inputs | Oracle | Result |
| --- | --- | --- | --- | --- |
| LN-N01 | Line total price | BOOK-7, 2, 90,000 | 180,000 | Not run |
| LN-B01 | quantity = 100 valid | A, 100, 9,000 | 900,000 | Not run |
| LN-B02 | quantity = 101 invalid | A, 101, 9,000 | Invalid quantity | Not run |
| LN-E01 | No overflow | B, 2, Long.MAX_VALUE | ArithmeticException | Not run |
| LN-U01 | No auto-trim on SKU | BOOK-7 with trailing space | Invalid SKU | Not run |

In practice, the **Result** column must be populated from an actual test run with code version, environment, and proper logs. Do not turn a test design table into a “passed” claim if the tests have not actually run.

### 11.1. When requirements change

If the policy changes to “quantity from **1 to 120**”, you must:

1. Update the contract and user examples.
2. Update boundary cases for **119, 120, 121** (and keep lower-bound checks).
3. Update the implementation per the new contract.
4. Regression-test unchanged rules such as price 0, SKU, and overflow.
5. Re-run relevant tests to gather evidence for the new version.

The key point is that **test suites are derived from contracts**, not frozen like an immutable dataset even after business rules change.

## 12. Common misconceptions

**“Having a happy-path case means the feature is tested.”** It only confirms a few typical values; bugs at thresholds, missing inputs, or mid-step failures can still exist.

**“Unusual data must be rejected.”** A name with Vietnamese accents or emoji can be valid. Evaluate according to the field's contract, not familiarity.

**“Catching the exception is enough.”** Check data and side effects after the exception. Code that throws after mutating state beforehand can still be wrong.

**“All boundary values are 0 and negative numbers.”** Boundaries can be lengths, timestamps, collection sizes, connection counts, permission thresholds, or states.

**“High coverage means few bugs.”** Coverage only reflects executed code; assertions and oracles may still be weak or wrong.

**“Green tests prove there are no bugs.”** They only provide evidence within the tested conditions and scope. Untested risks still remain.

**“Just add more tests.”** Many tests repeating one data partition can be worth less than a few targeted tests covering critical boundaries.

**“One unstable test doesn't matter.”** Flaky tests can mask real bugs and condition teams to ignore alerts. Reproducibility is part of evidence quality.

## 13. Practice scenario

A workshop registration API accepts:

~~~text
name: attendee name, Unicode allowed
age: age from 16 to 100 (inclusive)
email: required, must match application format rules
sessionId: session ID must exist and have available capacity
~~~

On successful registration, the system writes a registration record and sends a confirmation notification. On invalid input, neither registration nor notification may occur. When the session is full, capacity must not be exceeded even when multiple users register concurrently.

Build a test table including:

1. **Two normal cases:** valid attendee, valid data, and session with available seats.
2. **Boundary cases:** ages **15, 16, 17, 99, 100, 101**, plus session capacity boundaries.
3. **Error cases:** missing email, non-existent sessionId, DB failure after write attempt.
4. **Unusual data cases:** name with Vietnamese accents, apostrophe, emoji; whitespace-only name; email with leading/trailing spaces per chosen handling policy.
5. **Concurrency case:** two requests competing for the last seat.
6. **Retry case:** caller receives no response after the server saves successfully, then retries with the same request ID.

For each case, specify **inputs**, **expected result**, **final state**, **allowed side effects**, and the appropriate **test level**. Do not treat all of these as unit tests for a single validation function.

**Reference guide:** Values 16 and 100 must be accepted; 15 and 101 rejected. Unicode names should not be rejected by default if the contract allows them. Invalid inputs must stop before persisting or sending notifications. Contention for the last seat requires integration testing with conditional updates or proper locking. Retrying after an uncertain outcome needs an idempotency contract to avoid creating two registrations. DB failures require verifying rollback or recovery state rather than only HTTP status codes.

## 14. Key takeaways

- A strong test evidence suite includes **normal, boundary, error, and unusual data cases**, chosen by **contract and risk**.
- **Equivalence partitioning** helps pick representative groups; **boundary value analysis** catches defects right at thresholds.
- Error cases must check **exceptions, post-error state, and side effects**, not merely that a method threw.
- Infrequent data is **not invalid by default**; validity depends on each field's and boundary's rules.
- A green run is **scoped evidence**, not absolute proof. Accurate oracles, meaningful assertions, reproducible tests, and traceability make evidence trustworthy.
