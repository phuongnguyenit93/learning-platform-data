# API Contract Testing and Error Cases

API contract testing verifies that an API fulfills what its documentation promises to callers: which inputs are valid, what outputs are returned, what state changes occur, and which errors are produced when requests are invalid. The contract must remain stable at the public boundary, even if the internal implementation is swapped between in-memory storage, a database, an HTTP adapter, or a newer version.

A good test suite must cover both success paths and failure paths. In particular, when an operation fails, the API must uphold its promised invariants: no partial data writes, no unintended side effects, the documented error type or error code returned, and no internal details leaked.

This lesson uses Java 26 with JUnit Jupiter 6.1.3 for illustration. JUnit is a stable testing library, not a Java preview feature. The examples focus on observable behavior, parameterized testing, reusable contract suites, and verifying errors in Java or HTTP APIs.

## 1. What Does an API Contract Consist Of?

An API contract is the set of rules callers can rely on when integrating. A contract typically includes the following parts:

| Component | Question to Answer | Example |
|---|---|---|
| Input contract | Which parameters are required, and what are their constraints and formats? | `amount` must be greater than 0; `accountId` must not be `null` |
| Output contract | What structure and meaning does the result have? | A successful transfer returns a receipt with a transaction ID |
| Preconditions | What must be true before calling? | Both accounts exist and are distinct |
| Postconditions | What must be true after a successful call? | Source balance decreases by `amount`, target balance increases by `amount` |
| Invariants | What must always remain true before and after the operation? | Total balance remains unchanged during an internal transfer |
| Error contract | On failure, what error types and error codes are published? | `insufficient_funds`, `account_not_found` |
| Side-effect contract | What is the API allowed to mutate? | Do not create a transaction if validation fails |
| Compatibility contract | Do existing callers continue to work? | Do not rename JSON fields or remove public methods |

You should not turn every implementation detail into part of the contract. Private variable names, internal repository call ordering, or non-public class structures are generally not things callers are entitled to depend on.

A contract test should fail when the API breaks published behavior, and continue to pass when the implementation is optimized or refactored without changing behavior.

## 2. Distinguishing Unit Tests, Contract Tests, and Integration Tests

These three test types complement each other:

| Test Type | Scope | Goal |
|---|---|---|
| Unit test | A single class or function | Verify small units of logic with controlled fixtures |
| API contract test | Public boundary of an interface or endpoint | Verify behavior that every caller/implementation must obey |
| Integration test | Multiple real components working together | Verify wiring, database, transactions, serialization, network, and configuration |

For example, one `AccountLedger` implementation might use an in-memory map while another uses JDBC. Dedicated unit tests can verify how each class processes data internally. A shared contract suite verifies that both transfer money accurately, reject invalid amounts, and leave balances untouched when a transfer is rejected. Integration tests against a real database verify database transactions and constraints.

Do not call a test a contract test merely because it calls a public method. The defining point is that the test verifies shared rules that callers or multiple implementations must satisfy.

## 3. Write the Contract Before Writing Tests

Specify inputs, outputs, errors, and side effects clearly before writing test cases. Example transfer API:

~~~java
public interface AccountLedger {
    BigDecimal balance(UUID accountId);

    void transfer(UUID sourceId, UUID targetId, BigDecimal amount);
}
~~~

A sample contract for `transfer`:

| Condition | Promised Outcome |
|---|---|
| `sourceId` or `targetId` is `null` | Throws `InvalidTransferException` with code `invalid_account` |
| Both IDs are equal | Throws `InvalidTransferException` with code `same_account` |
| `amount` is `null`, zero, or negative | Throws `InvalidTransferException` with code `invalid_amount` |
| Account does not exist | Throws `AccountNotFoundException` |
| Insufficient source balance | Throws `InsufficientFundsException` |
| Transfer succeeds | Source balance decreases by `amount`, target increases by `amount` |
| Any rejection error | Neither account's balance changes |
| Transfer succeeds | Sum of the two account balances is preserved |

This is an example API policy. In real systems, the development team must agree on these rules in API documentation, error codes, schemas, and caller agreements.

Decide these details explicitly:

- Does the API accept `null`? If not, is the error a `NullPointerException` or a domain exception?
- Does the API distinguish input validation errors from business state errors?
- Which exceptions are part of the public contract and which are internal details?
- When an error occurs, are earlier writes rolled back?
- Can retrying the same request produce duplicate side effects?
- Are result ordering, pagination, and comparison rules deterministic?

Do not let tests invent a contract different from the API documentation. If tests and documentation conflict, determine which reflects the published behavior and deliberately update the other.

## 4. Verifying Success Outcomes and Invariants

Success tests must verify final outcomes, not merely check that the method throws no exception.

For `transfer`, assertions should cover:

1. The source balance decreased by the exact amount.
2. The target balance increased by the exact amount.
3. The total balance is unchanged.
4. No third account was modified.
5. If the API returns a receipt, the receipt has the identifier and data promised by the contract.

JUnit example:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.util.UUID;

import org.junit.jupiter.api.Test;

abstract class AccountLedgerTest {
    protected abstract AccountLedger createLedger();

    protected abstract void openAccount(
        AccountLedger ledger, UUID id, BigDecimal openingBalance);

    @Test
    void transferMovesExactlyTheRequestedAmount() {
        AccountLedger ledger = createLedger();
        UUID source = UUID.randomUUID();
        UUID target = UUID.randomUUID();

        openAccount(ledger, source, new BigDecimal("100.00"));
        openAccount(ledger, target, new BigDecimal("25.00"));

        ledger.transfer(source, target, new BigDecimal("30.00"));

        assertAll(
            () -> assertMoneyEquals(
                new BigDecimal("70.00"), ledger.balance(source)),
            () -> assertMoneyEquals(
                new BigDecimal("55.00"), ledger.balance(target))
        );
    }

    private static void assertMoneyEquals(
            BigDecimal expected, BigDecimal actual) {
        assertEquals(0, expected.compareTo(actual),
            () -> "Expected " + expected + " but was " + actual);
    }

}
~~~

In this example, `createLedger` and `openAccount` act as fixture hooks for illustration. Real tests should implement them with the fixture of the implementation under test.

Use `BigDecimal.compareTo` when the contract cares only about monetary value. `BigDecimal.equals` also compares scale, so `30.0` and `30.00` are not equal under `equals` even though they represent the same numeric value. If scale is part of the data contract, assert scale separately.

`assertAll` executes every assertion in the group and reports multiple failures at once. Use it for independent postconditions; do not group assertions that depend on a value not yet safely checked.

## 5. Verifying Exceptions Against the Contract

An error test should not stop at "an exception was thrown." Verify:

- The published exception type.
- A stable error code, if the API exposes error codes.
- Data state after the failure.
- No out-of-contract side effects.
- Error details do not leak secrets, SQL, stack traces, or internal details.

Example:

Assume the test fixture has created a ledger with two accounts carrying initial balances; the snippet below focuses on invoking the API and verifying the error contract.

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void insufficientFundsDoesNotChangeEitherBalance() {
    UUID source = UUID.randomUUID();
    UUID target = UUID.randomUUID();

    openAccount(ledger, source, new BigDecimal("10.00"));
    openAccount(ledger, target, new BigDecimal("5.00"));

    InsufficientFundsException error = assertThrows(
        InsufficientFundsException.class,
        () -> ledger.transfer(
            source, target, new BigDecimal("20.00"))
    );

    assertAll(
        () -> assertEquals("insufficient_funds", error.code()),
        () -> assertMoneyEquals(
            new BigDecimal("10.00"), ledger.balance(source)),
        () -> assertMoneyEquals(
            new BigDecimal("5.00"), ledger.balance(target))
    );
}
~~~

`assertThrows` returns the thrown exception so you can inspect its error code or public properties. It accepts the specified exception class or any subclass. If the contract mandates one exact exception class and forbids subclasses, use `assertThrowsExactly`.

Do not couple tests to full error message text unless the exact wording is committed to by the API contract. Messages may be edited for clarity or localized. Stable error codes such as `invalid_amount` or `insufficient_funds` are far better suited for client handling.

### 5.1. Checked vs. Unchecked Exceptions

The contract must document clearly which exceptions can occur. Checked exceptions force callers to catch or declare them in `throws`; unchecked exceptions do not impose the same compile-time constraint.

Do not arbitrarily change between checked and unchecked exceptions once a public API has published specific error types. Such changes can break caller code even when method names and return types remain unchanged.

Also do not catch `Throwable` to turn every failure into a generic business response. `OutOfMemoryError`, linkage errors, and serious JVM errors are not ordinary input errors that an API should swallow.

## 6. Using Parameterized Tests for Input Matrices

Many error cases share the same rule with different input values. Parameterized tests let you run a single test logic across many cases while reporting clearly which input dataset failed.

Example checking `amount`:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.params.provider.Arguments.arguments;

import java.math.BigDecimal;
import java.util.UUID;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class TransferValidationContractTest {
    @ParameterizedTest
    @MethodSource("invalidAmounts")
    void rejectsInvalidAmountWithoutChangingBalances(
            BigDecimal amount, String expectedCode) {

        AccountLedger ledger = createLedgerWithTwoAccounts();
        UUID source = sourceId();
        UUID target = targetId();

        BigDecimal sourceBefore = ledger.balance(source);
        BigDecimal targetBefore = ledger.balance(target);

        InvalidTransferException error = assertThrows(
            InvalidTransferException.class,
            () -> ledger.transfer(source, target, amount)
        );

        assertAll(
            () -> assertEquals(expectedCode, error.code()),
            () -> assertMoneyEquals(
                sourceBefore, ledger.balance(source)),
            () -> assertMoneyEquals(
                targetBefore, ledger.balance(target))
        );
    }

    static Stream<Arguments> invalidAmounts() {
        return Stream.of(
            arguments(null, "invalid_amount"),
            arguments(BigDecimal.ZERO, "invalid_amount"),
            arguments(new BigDecimal("-0.01"), "invalid_amount")
        );
    }

    // Fixture helpers implemented in the test adapter.
}
~~~

Input matrices should focus on categories meaningful to the contract:

| Category | Values to Test |
|---|---|
| Nullability | `null` on each permitted or rejected parameter |
| Empty | Empty strings, empty collections, empty payloads |
| Whitespace | Strings containing only spaces, tabs, newlines |
| Numeric boundary | 0, negative numbers, minimum/maximum values, right around thresholds |
| Precision | Scale, rounding, overflow, and values exceeding precision |
| Text | Unicode, combining characters, maximum length, control characters |
| Time | Leap days, month-ends, offsets, daylight-saving transitions |
| Collection | Duplicate elements, ordering, very large collections |
| Pagination | Page size of 0, negative, over limit, last page, and empty page |

You do not need to test every combination of every field. Choose representative cases for each rule and interacting pairs. For boundary data, include values just below, equal to, and just above the threshold.

## 7. Testing Nulls, Formats, and Validation Errors

If an API rejects `null`, tests must verify the documented behavior. Do not assume every API should throw `NullPointerException`; domain APIs may define `InvalidRequestException` or return a validation result.

Example:

The following test uses a fixture with two pre-created accounts and helpers returning their IDs.

~~~java
@Test
void nullAccountIdIsRejectedBeforeAnyMutation() {
    AccountLedger ledger = createLedgerWithTwoAccounts();

    BigDecimal sourceBefore = ledger.balance(sourceId());
    BigDecimal targetBefore = ledger.balance(targetId());

    InvalidTransferException error = assertThrows(
        InvalidTransferException.class,
        () -> ledger.transfer(null, targetId(), new BigDecimal("1.00"))
    );

    assertAll(
        () -> assertEquals("invalid_account", error.code()),
        () -> assertMoneyEquals(sourceBefore, ledger.balance(sourceId())),
        () -> assertMoneyEquals(targetBefore, ledger.balance(targetId()))
    );
}
~~~

If the API normalizes inputs, test both sides:

- Are accepted values normalized properly?
- Are invalid values rejected consistently?
- Is the caller's original data left unmodified unless mutation is intended?
- Are equivalent representations handled identically per the contract?

Do not inspect internal implementation details via reflection to verify that a private field holds a trimmed value. Call the public API and observe the returned output or promised side effects.

## 8. Testing Failures Without Partial Side Effects

One of the most severe bugs is an operation failing after writing partial data.

For multi-step operations, the contract must define atomicity: either the entire operation succeeds, or no business state changes are persisted.

For example, `transfer` might involve:

1. Validating both accounts.
2. Checking the balance.
3. Debiting the source account.
4. Crediting the target account.
5. Recording transaction history.

If step 4 or 5 fails, the database transaction must roll back earlier changes as promised by the contract. Integration tests should deliberately inject a failure at a step after writes have begun to prove rollback truly occurs.

| Simulated Failure Point | Outcome to Verify |
|---|---|
| Validation fails before writing | No new rows or events created |
| Source debit succeeds, target credit fails | Source balance is restored |
| Balance update succeeds, audit write fails | Outcome matches the published atomicity policy |
| Timeout before commit status is known | API provides clear status lookup or idempotency rules |
| Retrying the same request | No duplicate transaction created when API promises idempotency |

Do not simulate failures by mutating private service fields. Use test seams at dependency boundaries, database constraints, transaction hooks, or controllable adapters. For transactions and locking, write integration tests against a real database or equivalent environment; mocking a repository does not prove database rollback works.

## 9. Shared Contract Tests Across Multiple Implementations

When multiple implementations satisfy the same interface, write a reusable contract suite. Each implementation provides only the fixture and initial data setup; shared rules are defined once.

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.UUID;

import org.junit.jupiter.api.Test;

abstract class AccountLedgerContractTest {
    protected abstract AccountLedger newLedger();

    protected abstract void openAccount(
        AccountLedger ledger, UUID id, BigDecimal openingBalance);

    private static void assertMoneyEquals(
            BigDecimal expected, BigDecimal actual) {
        assertEquals(0, expected.compareTo(actual));
    }

    @Test
    void transferMovesFundsAndPreservesTotal() {
        AccountLedger ledger = newLedger();
        UUID source = UUID.randomUUID();
        UUID target = UUID.randomUUID();

        openAccount(ledger, source, new BigDecimal("100.00"));
        openAccount(ledger, target, new BigDecimal("20.00"));

        ledger.transfer(source, target, new BigDecimal("40.00"));

        assertAll(
            () -> assertMoneyEquals(
                new BigDecimal("60.00"), ledger.balance(source)),
            () -> assertMoneyEquals(
                new BigDecimal("60.00"), ledger.balance(target))
        );
    }

    @Test
    void rejectedTransferDoesNotChangeBalances() {
        AccountLedger ledger = newLedger();
        UUID source = UUID.randomUUID();
        UUID target = UUID.randomUUID();

        openAccount(ledger, source, new BigDecimal("10.00"));
        openAccount(ledger, target, new BigDecimal("20.00"));

        assertThrows(
            InsufficientFundsException.class,
            () -> ledger.transfer(
                source, target, new BigDecimal("50.00"))
        );

        assertAll(
            () -> assertMoneyEquals(
                new BigDecimal("10.00"), ledger.balance(source)),
            () -> assertMoneyEquals(
                new BigDecimal("20.00"), ledger.balance(target))
        );
    }
}
~~~

A concrete test class for the in-memory ledger and another concrete test class for the JDBC ledger can inherit from this contract suite. JUnit Jupiter executes inherited `@Test` methods on each concrete test subclass.

Guidelines for reusing contract suites:

- Each test needs a fresh fixture or reliably reset data.
- Database tests must isolate data per test run without depending on execution order.
- Never share hardcoded account IDs across tests running in parallel.
- Test adapters must supply the exact setup and cleanup each implementation requires.
- If an implementation has different constraints, determine whether that is a contract difference or merely an internal difference.

Never weaken a contract suite to hide a broken implementation. If an implementation violates the contract, fix the implementation or intentionally revise the public contract and update all callers.

## 10. HTTP API Contract Testing

For REST APIs, contracts typically include HTTP methods, paths, request schemas, response schemas, status codes, headers, and error rules. Tests should verify that actual responses match the published OpenAPI specification or schema.

| HTTP Aspect | What to Verify |
|---|---|
| Method and path | Endpoint uses the right method, path, and version |
| Request | Required fields, data types, constraints, and formats |
| Success status | Status code per operation, e.g., 200, 201, or 204 |
| Error status | Status codes for validation, not found, conflict, or server errors per contract |
| Content-Type | Appropriate media type and charset |
| Response body | Required fields, data types, nullability, and enums |
| Headers | `Location`, `ETag`, `Retry-After`, request ID, or pagination links if documented |
| Pagination | Page token rules, sort order, page size, and last page behavior |
| Idempotency | Retrying with the same idempotency key produces defined behavior |
| Compatibility | Older clients can still parse new response and error schemas |

For example, if the API uses RFC 9457 Problem Details, tests can verify the media type and extension error code:

~~~java
assertEquals(422, response.statusCode());
assertEquals(
    "application/problem+json",
    response.headers().firstValue("Content-Type").orElseThrow()
);
assertEquals("invalid_amount", problem.code());
~~~

Status 422 is right only if the API contract assigns that status to this error. Another API might specify 400. Do not impose arbitrary status codes from tests; tests must follow the published contract.

If responses carry user-facing error messages, test message wording only when the wording is part of the contract. For machine clients, prefer stable error codes and structured fields. Never let 5xx responses expose SQL queries, stack traces, file paths, tokens, or internal system details.

### 10.1. Consumer-Provider Contracts

In multi-service systems, consumers and providers must agree on:

- Consumers send only fields and values supported by the provider.
- Providers preserve compatibility with fields currently used by consumers.
- New fields have clear default rules.
- Removed fields go through a deprecation period and sunset schedule.
- New enum values do not break existing clients if clients are expected to handle unknown values.
- Changing status codes or error schemas counts as a breaking contract change.

You can validate OpenAPI schemas on the provider side and run consumer test suites against real or recorded responses. If using consumer-driven contract tooling, verify the tool's support status, version, and contract management rules before adding it to your pipeline. Schema documentation remains the authoritative contract source.

## 11. Testing Ordering, Pagination, and Idempotency

APIs returning collections often hide subtle rules that are easily overlooked:

- Is the default ordering deterministic?
- When two records share the same sort key, is there a tie-breaker?
- Does the last page return an empty list or an error?
- Is an oversized page size rejected or capped at a maximum?
- Do pagination tokens remain valid after underlying data changes?
- Are duplicate results allowed?

If an API commits to sorting by timestamp and ID, tests must verify both keys. Do not check only that the list contains the expected elements while ignoring order.

For operations like order creation, payment, or transfer, test idempotency if promised by the contract. Repeating the same idempotency key and payload must normally return the same business result or created resource without triggering a second side effect. Reusing the same key with a different payload must produce a defined error behavior.

Do not assume every `POST` is idempotent. State retry rules explicitly in the API contract.

## 12. Concurrency Testing When the API Promises Thread Safety

If an API allows multiple threads or requests to update the same resource, the contract may promise consistency under concurrent operations.

Scenarios to test:

- Two transfers reading the same balance before updating.
- Two requests updating the same version or ETag.
- Two requests with the same idempotency key arriving nearly simultaneously.
- Multiple requests writing to a single record.
- A retry arriving while it is still unclear whether the first request committed.

Concurrency tests must use latches, barriers, or controlled synchronization mechanisms. Never use `Thread.sleep` hoping two threads will align at the right moment. Verify postconditions after all tasks finish and collect any exceptions from `Future`s.

Do not run concurrent tests over the same mutable fixture unless the test is designed for shared access. If an API does not guarantee a specific ordering or concurrency behavior, do not turn an incidental observation of an implementation into a contract rule.

## 13. Testing Time, Environment, and Non-Deterministic Data

A contract test should be reproducible. Factors such as the system clock, default timezone, locale, randomness, file system, and network can make tests flaky.

| Factor | How to Control |
|---|---|
| Current time | Inject `Clock` and use `Clock.fixed` in unit/contract tests |
| Timezone | Pass explicit `ZoneId`; do not rely on the runner's timezone |
| Locale | Use an explicit `Locale` when formatting/parsing |
| Randomness | Inject a seed or deterministic random source in tests |
| File system | Use a dedicated temporary directory per test |
| Network | Use a test server or controllable adapter |
| Environment variables | Set and restore values within test scope |
| System properties | Save old values and restore them after the test |

Do not write timing assertions such as "must finish in under 20 ms" inside normal unit suites. Performance belongs in benchmarks or dedicated performance tests in a controlled environment. Unit tests may use timeouts to catch hangs, but a timeout is not a production latency SLA.

If tests use JUnit parallel execution, do not mutate global system properties or the default timezone/locale concurrently across tests without appropriate resource locks. JUnit 6 provides extensions to manage environment settings such as default locale/timezone and system properties; you still must design isolated tests that restore state.

## 14. Do Not Test Implementation Details

Tests tightly coupled to internal implementation can fail even when the API remains correct. Examples:

- Inspecting private fields via reflection.
- Asserting that an internal helper method was called an exact number of times.
- Asserting exact internal SQL strings instead of outcomes and transactional behavior.
- Forcing the implementation to use one specific concrete class.
- Relying on `HashMap` iteration order when the contract makes no ordering promise.
- Asserting internal debug log lines as if they were API responses.

Test through public interfaces, public endpoints, database state, or published events. You may use spies/mocks to verify interactions when an interaction itself is part of the contract—for example, not calling a payment provider when validation fails. But when only the final state matters, assert that final state.

## 15. JUnit 6.1.3 on JDK 26

At the time JDK 26 is used in this module, JUnit 6.1.3 is the current GA release published in JUnit documentation. JUnit 6 requires Java 17 or later at runtime, so it runs on JDK 26.

Maven dependency example:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>${junit.version}</version>
    <scope>test</scope>
</dependency>
~~~

When compiling with JDK 26 and targeting Java 26, set the release target:

~~~xml
<properties>
    <maven.compiler.release>26</maven.compiler.release>
    <junit.version>6.1.3</junit.version>
</properties>
~~~

With Maven Surefire/Failsafe supporting JUnit Platform, run tests via the standard build command:

~~~sh
mvn test
~~~

Use Maven Surefire/Failsafe versions that support JUnit Platform; verify that both the build tool and IDE use the expected JDK. Declaring the JUnit dependency does not by itself guarantee that the compiler or test runner executes on JDK 26.

Distinguish the JUnit components:

| Component | Role | Status |
|---|---|---|
| JUnit Platform | Foundation for discovering and running test engines | Current foundational component |
| JUnit Jupiter | Test authoring API and engine for modern tests | Primary choice for new tests |
| JUnit Vintage | Runs JUnit 3/4 tests on the Platform | Deprecated; keep only temporarily during migration |

JUnit 6.2.0-M1 is a milestone/pre-release and should not be used as a production baseline if your goal is stable GA dependencies. JUnit 6 does not require enabling Java preview features. Annotations such as `@Test`, `@ParameterizedTest`, and the assertion API are library APIs, not JDK preview features.

If the code under test uses JDK 26 preview language features, both compilation and test execution must enable preview on JDK 26. Preview features are bound to a specific release; do not assume JDK 26 preview bytecode will run as stable API on other JDKs. Keep preview code scoped to experiments and re-evaluate on JDK upgrades.

## 16. Running Tests Across Multiple JDKs and Environments

If a library claims support for multiple JDKs, compile and test against every release it commits to. For APIs using Java 26 features, include at least one compile/test job on JDK 26. If code must run on older releases, compile with the corresponding `--release` flag and avoid JDK 26-only APIs.

A simple CI matrix:

| Job | JDK | Goal |
|---|---|---|
| Compile Java 26 | JDK 26 | Verify source and target API compilation |
| Unit/contract tests | JDK 26 | Verify API behavior on the target runtime |
| Integration tests | JDK 26 + test database/services | Verify transactions, serialization, and wiring |
| Compatibility tests | JDKs in the support matrix | Verify behavior across all published runtimes |
| API schema check | Released schema version | Detect breaking changes in HTTP/event contracts |

Do not test on a single JDK and assume every supported runtime is compatible. Conversely, there is no need to run every test on every JDK if the product supports only one runtime; the matrix should reflect actual support commitments.

## 17. Organizing Test Suites for Fast Diagnosis

Separate tests by scope and execution time:

- Unit tests: run frequently, requiring no external network or database.
- Contract tests: run against each implementation or adapter to verify identical behavior.
- Integration tests: verify databases, message brokers, HTTP serialization, and transactions.
- End-to-end tests: verify critical flows spanning multiple services.
- Compatibility tests: compare schemas/APIs against released versions.

Test names should describe the condition and expected outcome, such as `transferRejectsNonPositiveAmount` or `duplicateIdempotencyKeyReturnsOriginalResult`. Avoid generic names like `test1` or `testError`.

When a test fails, failure messages should clearly show inputs, expected contract, and actual result without logging sensitive data. Never log tokens, passwords, private keys, or payloads with real personal data.

## 18. Process for Building a Contract Suite

1. Read public API documentation, OpenAPI/schemas, and error catalogs.
2. Document preconditions, postconditions, invariants, and errors in a table.
3. Choose a representative happy path and verify all postconditions.
4. List invalid, boundary, and state-conflict inputs.
5. For each error, verify the exception/status, error code, and post-failure state.
6. Create parameterized tests for input groups sharing a rule.
7. Package the contract suite to run across all implementations.
8. Add integration tests for transactions, persistence, HTTP, and concurrency.
9. Compile and run tests across JDKs in the support matrix.
10. Gate releases with schema/API compatibility checks in the pipeline.

A contract suite is valuable only when tests reflect rules agreed upon by callers. When changing a contract, update the documentation, tests, clients, and versioning policy together.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only the happy path | Validation bugs and broken error states go undetected | Build an error matrix per API operation |
| Asserting only that an exception occurred | Wrong exception type or wrong error code may slip through | Check exception type, error code, and postconditions |
| Not checking state after failure | Transactions may leave partial writes | Verify invariants and atomicity |
| Coupling tests to full message text | Reworded messages break tests even though contract is intact | Prefer error codes and public fields |
| Testing only one implementation | Other adapters may violate the same interface | Reuse a shared contract suite |
| Using mocks to conclude transactions work | Fails to prove real database rollback | Add database integration tests |
| Using `Thread.sleep` for concurrency | Tests flake under varying machine load | Use latches, barriers, and `Future`s |
| Depending on unpromised collection order | Random test failures or over-constrained implementations | Publish sort order or avoid asserting order |
| Using production data in tests | Privacy risks and hard-to-reproduce tests | Use synthetic or anonymized data |
| Running JUnit milestones as a production baseline | Unstable APIs and behaviors | Use an appropriate JUnit GA release |
| Keeping JUnit Vintage long-term | Maintains a deprecated migration engine | Migrate tests to Jupiter and remove Vintage |
| Enabling `--enable-preview` unnecessarily | Adds unwanted coupling to a specific JDK release | Enable preview only when tests genuinely use preview APIs |
| Ignoring compile target | Tests run on a newer JDK while artifacts leak out-of-baseline APIs | Configure `--release` and test on target runtimes |

## 20. API Contract Testing Checklist

- [ ] Input/output contracts are clearly documented and versioned.
- [ ] Preconditions, postconditions, and invariants are written as verifiable rules.
- [ ] Error types/statuses and machine-readable error codes are defined.
- [ ] Happy-path tests verify all postconditions.
- [ ] Tests cover `null`, empty, malformed, boundary, and out-of-range inputs.
- [ ] Error tests verify data state remains unchanged outside the contract.
- [ ] Exception assertions do not depend on internal messages unless messages are public contract.
- [ ] Tests cover idempotency, pagination, ordering, and concurrency where promised.
- [ ] The contract suite runs against all implementations and adapters.
- [ ] Integration tests verify real transaction, database, and HTTP behavior.
- [ ] HTTP tests verify status codes, headers, schemas, and error bodies.
- [ ] Tests are independent, deterministic, and order-insensitive.
- [ ] Private implementation details are not tested as public contracts.
- [ ] A JUnit Jupiter GA release compatible with the target JDK is used.
- [ ] Compilation and tests run on JDK 26 if the API uses Java 26 features.
- [ ] Preview is enabled only when code genuinely uses preview features of that exact JDK.
- [ ] CI runs the contract suite before publishing APIs or artifacts.

## References

- [JUnit 6.1.3 — User Guide Overview](https://docs.junit.org/6.1.3/overview.html): JUnit Platform/Jupiter/Vintage structure, Java runtime baseline, and build tool support.
- [JUnit 6.1.3 — Writing Tests](https://docs.junit.org/6.1.3/writing-tests/intro.html): test lifecycle, assertions, parameterized tests, and test organization.
- [JUnit 6.1.3 — Release Notes](https://docs.junit.org/6.1.3/release-notes.html): changes in the 6.1.3 GA release and release history.
- [Java SE 26 — Object API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Object.html): `equals` contract and equality properties.
- [Java SE 26 — Comparator API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html): `compare` contract, transitivity, symmetry, and consistency with `equals`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error response format for HTTP APIs.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): describing HTTP API operations, requests, responses, schemas, and contracts.
