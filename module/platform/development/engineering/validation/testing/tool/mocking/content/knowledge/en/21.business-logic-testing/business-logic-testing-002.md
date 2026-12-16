# Verifying Business Rules Before Calling Dependencies

A unit test must do more than prove a method returns the right value. For operations with side effects such as transferring money, creating orders, or sending emails, tests must also protect an important principle: **when input violates a business rule that can be checked immediately, the system must reject it before calling unnecessary dependencies**.

For example, a transfer request with a negative amount must be rejected immediately, without querying the balance and certainly without sending a transfer instruction. Conversely, to conclude that a structurally valid request has **insufficient balance**, the application must query the balance source first before knowing to reject it. These two situations differ in which interactions are permitted.

This lesson belongs to the **Business Logic Testing** chapter in the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. We will use Java 17, JUnit 5, and Mockito to model rules, isolate dependencies with mocks/stubs, verify `verifyNoInteractions` and `never()` with the right scope, use `ArgumentCaptor` for the success branch, and avoid brittle tests that verify every unnecessary internal step.

## 1. Clearly Defining the "Before Calling Dependencies" Contract

Before testing, distinguish **pure input rules** from **rules requiring external information**.

| Rule group | Example | Must dependency be called to decide? | Expected interaction on failure |
| --- | --- | --- | --- |
| **Structural check** | `null` request, blank source account | No | Do not call repository, gateway, or publisher |
| **Value check** | Non-positive amount, exceeds fixed limit | No | Do not call dependency |
| **Cross-field relationship check** | Source account equals destination account | No | Do not call dependency |
| **Rule based on external data** | Current balance is insufficient | Yes, need to read balance | Allow reading balance; do **not** execute transfer |
| **Rule based on access permissions** | User is not allowed to operate on the account | May need auth/authorization port | May call auth port; do **not** call execution port |
| **Accepted operation** | Valid input, sufficient balance, and authorized | Yes | Call the right execution dependency with required business data |

"Do not call dependencies" must always be understood **with scope**. When input is invalid and we already have enough data to reject it, usually no external port needs to be called. But when insufficient balance or missing permission results from a dependency's response, forbidding that lookup call too would contradict the business logic.

**Design rule:** check conditions decidable from already-available data **before** reaching outward; then call only the specific port needed to evaluate the next condition.

## 2. Why Does This Condition Matter?

Failing fast provides more benefits than simply throwing the right exception:

1. **Prevents invalid side effects.** Avoids creating transactions, sending notifications, or issuing invoices from an invalid request.
2. **Eliminates wasted I/O.** No need to touch a database or network when the amount is already 0.
3. **Reduces dependence on environment state.** Pure validation should not fail because a gateway is slow or disconnected.
4. **Clarifies workflow priority.** Simple rules are checked first; rules needing external data are evaluated only once input is valid.
5. **Improves safety and security.** Keeps invalid commands away from side-effecting ports; with sensitive data, avoids writing data outside the necessary scope.
6. **Gives tests clear signals.** When a mock is not allowed to receive calls, `verifyNoInteractions(mock)` expresses this requirement cleanly.

However, the goal is not "as few calls as possible" in an absolute sense. For example, checking a **dynamic** limit based on user policy may have to call `PolicyPort`; only the money-execution port must remain uncalled when the policy result is a rejection.

## 3. Business Example: VND Transfer with Three Guard Layers

We build a `TransferService` with the following contract:

1. Request must not be `null`.
2. Source and destination accounts must have non-blank IDs and must not be identical.
3. VND amount must be positive and **must not exceed 50,000,000 VND** per request.
4. Currency must be `"VND"`.
5. Only when the conditions above hold, call the balance port to see if the source account has enough funds.
6. Only when balance is sufficient, call the transfer execution port.

The 50,000,000 VND limit is an **illustrative rule for this lesson**, not a claim about real-world bank transaction limits. We use `long amountVnd` to represent whole VND amounts, avoiding `double` and floating-point inaccuracies.

### 3.1. DTOs, dependency ports, and exception

```java
record TransferRequest(
    String fromAccount,
    String toAccount,
    long amountVnd,
    String currency
) {}

record TransferInstruction(
    String fromAccount,
    String toAccount,
    long amountVnd,
    String currency
) {}

interface BalancePort {
    long availableVnd(String accountId);
}

interface TransferPort {
    String execute(TransferInstruction instruction);
}

final class InsufficientFundsException extends RuntimeException {
    InsufficientFundsException() {
        super("Insufficient balance");
    }
}
```

`BalancePort` only reads the balance, while `TransferPort` represents an operation with side effects. In unit tests, they are replaced with Mockito mocks; no real database or bank is needed.

`TransferRequest` and `TransferInstruction` are immutable Java `record` types for their declared fields. Their `equals()` compares each component by value; this is convenient for inspecting data, though asserting the entire object is not mandatory in every test.

### 3.2. Real service: validation first, dependencies second

```java
import java.util.Objects;

final class TransferService {
    static final long MAX_TRANSFER_VND = 50_000_000L;

    private final BalancePort balances;
    private final TransferPort transfers;

    TransferService(BalancePort balances, TransferPort transfers) {
        this.balances = Objects.requireNonNull(balances);
        this.transfers = Objects.requireNonNull(transfers);
    }

    String transfer(TransferRequest request) {
        validateRequest(request);

        long available = balances.availableVnd(request.fromAccount());
        if (available < request.amountVnd()) {
            throw new InsufficientFundsException();
        }

        TransferInstruction instruction = new TransferInstruction(
            request.fromAccount(),
            request.toAccount(),
            request.amountVnd(),
            request.currency()
        );
        return transfers.execute(instruction);
    }

    private void validateRequest(TransferRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("request is required");
        }
        if (request.fromAccount() == null
                || request.fromAccount().isBlank()) {
            throw new IllegalArgumentException("source is required");
        }
        if (request.toAccount() == null
                || request.toAccount().isBlank()) {
            throw new IllegalArgumentException("destination is required");
        }
        if (request.fromAccount().equals(request.toAccount())) {
            throw new IllegalArgumentException("accounts must differ");
        }
        if (request.amountVnd() <= 0
                || request.amountVnd() > MAX_TRANSFER_VND) {
            throw new IllegalArgumentException("invalid amount");
        }
        if (!"VND".equals(request.currency())) {
            throw new IllegalArgumentException("unsupported currency");
        }
    }
}
```

This is a plain Java service with constructor-injected dependencies. `validateRequest` calls no external ports; it only checks data already in hand. After validation completes, the service queries `BalancePort`; only when the balance is sufficient does it call `TransferPort`.

**Do not spy to verify the private method `validateRequest` directly.** The rule worth protecting is **invalid input → business error → no external interactions**. Tests based on this behavior stay stable when moving validation from a private helper to a validator class or changing internal structure.

### 3.3. Decision diagram

```mermaid
flowchart TD
    A["Receive TransferRequest"] --> B{"Request and fields valid?"}
    B -- "No" --> C["IllegalArgumentException"]
    C --> D["Do not call BalancePort or TransferPort"]
    B -- "Yes" --> E["BalancePort.availableVnd"]
    E --> F{"Sufficient balance?"}
    F -- "No" --> G["InsufficientFundsException"]
    G --> H["Do not call TransferPort"]
    F -- "Yes" --> I["TransferPort.execute"]
    I --> J["Return transaction ID"]
```

The diagram shows two levels of negation:

- Invalid input **before lookup**: do not call any port.
- Insufficient balance **after lookup**: the balance-reading port was called, but the transfer port was not called.

## 4. Testing Invalid Input with `verifyNoInteractions`

This is the core test of the lesson: every invalid input must be rejected **without touching any dependency**. We use JUnit 5 Parameterized Tests to cover multiple values.

```java
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class TransferValidationTest {
    @Mock
    BalancePort balances;

    @Mock
    TransferPort transfers;

    private TransferService service;

    @BeforeEach
    void setUp() {
        service = new TransferService(balances, transfers);
    }

    static Stream<Arguments> invalidRequests() {
        return Stream.of(
            Arguments.of("null request", (TransferRequest) null),
            Arguments.of("null source",
                new TransferRequest(null, "B-2", 1_000L, "VND")),
            Arguments.of("blank source",
                new TransferRequest(" ", "B-2", 1_000L, "VND")),
            Arguments.of("null destination",
                new TransferRequest("A-1", null, 1_000L, "VND")),
            Arguments.of("blank destination",
                new TransferRequest("A-1", "", 1_000L, "VND")),
            Arguments.of("same accounts",
                new TransferRequest("A-1", "A-1", 1_000L, "VND")),
            Arguments.of("zero amount",
                new TransferRequest("A-1", "B-2", 0L, "VND")),
            Arguments.of("negative amount",
                new TransferRequest("A-1", "B-2", -1L, "VND")),
            Arguments.of("amount exceeds limit",
                new TransferRequest("A-1", "B-2", 50_000_001L, "VND")),
            Arguments.of("null currency",
                new TransferRequest("A-1", "B-2", 1_000L, null)),
            Arguments.of("unsupported currency",
                new TransferRequest("A-1", "B-2", 1_000L, "USD"))
        );
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("invalidRequests")
    void rejectsInvalidRequestBeforeTouchingPorts(
        String scenario, TransferRequest request
    ) {
        assertThrows(IllegalArgumentException.class,
            () -> service.transfer(request));

        verifyNoInteractions(balances, transfers);
    }
}
```

Explanation:

1. `MockitoExtension` initializes fresh mocks for each test execution under JUnit 5's default lifecycle.
2. `@BeforeEach` only creates the **real SUT**, without stubbing or calling the ports.
3. Each element of `@MethodSource` is an invalid-input scenario.
4. `assertThrows` checks that the request is rejected; the test does not depend on a specific exception message if the message is not part of the contract.
5. `verifyNoInteractions(balances, transfers)` proves **zero calls** were made to either mock.

To use `@ParameterizedTest`, the project needs the `junit-jupiter-params` dependency compatible with JUnit Jupiter. The business types `TransferService`, `TransferRequest`, and the two ports were declared in Section 3.

**Why not stub beforehand?** These branches must not call dependencies. If you put `when(balances.availableVnd("A-1")).thenReturn(...)` in `@BeforeEach`, that stub goes unused in invalid-input tests and can raise `UnnecessaryStubbingException` when `STRICT_STUBS` is enabled. Omitting stubs also keeps the test concise and clarifies that pure validation requires no I/O.

## 5. How Does `verifyNoInteractions` Differ from `never()`?

For a mock with multiple methods, the two forms of negative verification have different scopes.

```java
verifyNoInteractions(transfers);
```

Requires that **the entire `transfers` mock has received no calls at all**. It fits when a business branch must stop before touching the dependency.

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

verify(transfers, never()).execute(any());
```

Only requires that **the `execute(...)` method was not called with arguments matching the matcher**. If `TransferPort` also had `isHealthy()` or `traceStatus()` methods and those were called, `never().execute(any())` could still pass while `verifyNoInteractions(transfers)` would fail.

| API | Scope prohibited | Best used when |
| --- | --- | --- |
| `verifyNoInteractions(balances, transfers)` | Every call on **both mocks** | Invalid input must be rejected before all dependencies |
| `verifyNoInteractions(transfers)` | Every call on the execution port | Balance was checked, but transfer port must not be touched |
| `verify(transfers, never()).execute(any())` | Calls to `execute` matching the matcher | Only execution is forbidden, while auxiliary methods may be valid |
| `verify(transfers, times(0)).execute(any())` | Equivalent to `never()` with count 0 | Valid, though `never()` expresses intent more readably |
| `verifyNoMoreInteractions(transfers)` | No other **unverified** calls | Does not mean the mock was never called |

**Matchers also determine the breadth of negation.** `never().execute(eq(instruction))` only forbids one specific `instruction` value; a different instruction could still slip through. With `any(TransferInstruction.class)`, modern Mockito versions generally do not match `null`; plain `any()` can match `null`. If you want to assert *completely zero interaction with the execution port*, `verifyNoInteractions(transfers)` is both clearer and avoids matcher traps.

Do not append `verifyNoMoreInteractions(...)` to the end of every test by default. It can cause tests to fail when the service adds a legitimate auxiliary interaction, even while the rule forbidding transfers on invalid input remains intact.

## 6. Balance Rule: Allowed to Read, Forbidden to Transfer

Once input is valid, the service **must call** `BalancePort` to know the balance. This is a situation where `verifyNoInteractions(balances, transfers)` cannot be used.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class TransferInsufficientFundsTest {
    @Mock
    BalancePort balances;

    @Mock
    TransferPort transfers;

    @Test
    void refusesTransferAfterReadingInsufficientBalance() {
        when(balances.availableVnd("A-1")).thenReturn(500L);
        TransferService service = new TransferService(balances, transfers);

        TransferRequest request =
            new TransferRequest("A-1", "B-2", 1_000L, "VND");

        assertThrows(InsufficientFundsException.class,
            () -> service.transfer(request));

        verify(balances).availableVnd("A-1");
        verifyNoInteractions(transfers);
    }
}
```

The test checks two distinct things:

- `BalancePort` is queried for the source account's balance because this information is required to make the decision.
- `TransferPort` is **not used** due to insufficient balance, even though the request input is valid.

`verify(balances).availableVnd("A-1")` is helpful when querying the exact source account's balance is an important requirement. In other tests, if you only want to protect the outcome and block side effects, the exception assertion plus `verifyNoInteractions(transfers)` may suffice. Avoid verifying every internal call just "to be sure."

**Distinguish the two types of rejection:**

- `IllegalArgumentException` due to invalid input: rejected **before all ports**.
- `InsufficientFundsException` due to insufficient balance: rejected **after reading balance**, before transferring money.

Do not force both branches to have the same interaction count.

## 7. What If the Data-Reading Dependency Fails?

When the balance port encounters a technical error, the service must not execute a transfer simply because it could not verify the balance. In the illustrative design, the service lets the error from `BalancePort` propagate and does not touch `TransferPort`.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class BalancePortFailureTest {
    @Test
    void doesNotExecuteIfBalanceLookupFails() {
        BalancePort balances = mock(BalancePort.class);
        TransferPort transfers = mock(TransferPort.class);
        TransferService service = new TransferService(balances, transfers);

        when(balances.availableVnd("A-1"))
            .thenThrow(new IllegalStateException("Balance service unavailable"));

        TransferRequest request =
            new TransferRequest("A-1", "B-2", 1_000L, "VND");

        assertThrows(IllegalStateException.class,
            () -> service.transfer(request));

        verifyNoInteractions(transfers);
    }
}
```

Here, the test does not assume sufficient balance when the lookup fails. Failing closed—not executing the transfer—is a safety property of the workflow.

In production applications, external errors may be mapped to a domain exception, HTTP response, or retry mechanism. If retries are permitted, **only retry appropriate read operations**; do not blindly retry a money-execution command without idempotency controls. Those policies need separate tests.

## 8. Success Branch: Assert Output and Capture the Execution Instruction

A test suite checking only rejected branches does not prove the valid flow works. Add a case where:

- Input is valid.
- Balance is sufficient.
- The instruction sent to the execution port contains the right business data.
- The service returns the appropriate result.

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class TransferSuccessTest {
    @Test
    void sendsCorrectInstructionWhenAllRulesPass() {
        BalancePort balances = mock(BalancePort.class);
        TransferPort transfers = mock(TransferPort.class);
        TransferService service = new TransferService(balances, transfers);

        when(balances.availableVnd("A-1"))
            .thenReturn(10_000L);
        when(transfers.execute(any(TransferInstruction.class)))
            .thenReturn("TX-900");

        String confirmation = service.transfer(
            new TransferRequest("A-1", "B-2", 4_000L, "VND")
        );

        assertEquals("TX-900", confirmation);

        ArgumentCaptor<TransferInstruction> captor =
            ArgumentCaptor.forClass(TransferInstruction.class);
        verify(transfers).execute(captor.capture());

        TransferInstruction sent = captor.getValue();
        assertEquals("A-1", sent.fromAccount());
        assertEquals("B-2", sent.toAccount());
        assertEquals(4_000L, sent.amountVnd());
        assertEquals("VND", sent.currency());
    }
}
```

`ArgumentCaptor` lets us inspect the data the SUT sends across the dependency boundary. In this example, all four fields are business information that must be accurate. If `TransferInstruction` later adds `traceId`, timestamp, or routing metadata, you do not have to assert every one of those fields in this same test **unless** they belong to the contract being protected.

We only `verify(transfers).execute(...)` because it is the critical boundary. Adding `verify(balances).availableVnd("A-1")` to the success test can be useful for a separate constraint, though not always mandatory: the insufficient-funds test in Section 6 already protects the decision to block execution when balance is too low.

**Do not misunderstand:** `verify(transfers).execute(...)` proves the SUT sent the request to the *mock*. It **does not prove the real bank transferred money**, that the transaction committed, or that an external system confirmed it. That is the job of integration/contract tests.

## 9. Checking Amount Boundaries: At the Limit and Beyond the Limit

Limit rules are prone to `<`/`<=` or `>`/`>=` bugs. We should test boundary values:

| `amountVnd` value | Expected | Calls `BalancePort`? | Calls `TransferPort`? |
| --- | --- | --- | --- |
| `-1` | Reject input | No | No |
| `0` | Reject input | No | No |
| `1` | Can proceed if sufficient balance | Yes | Yes if sufficient balance |
| `50_000_000` | **Allowed** right at the limit | Yes | Yes if sufficient balance |
| `50_000_001` | Reject input | No | No |

Invalid inputs at `0` and `50_000_001` were already tested in `TransferValidationTest`. To protect the valid side of the boundary as well:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class TransferBoundaryTest {
    @ParameterizedTest
    @ValueSource(longs = {1L, 50_000_000L})
    void allowsPositiveAmountsUpToInclusiveLimit(long amount) {
        BalancePort balances = mock(BalancePort.class);
        TransferPort transfers = mock(TransferPort.class);
        TransferService service = new TransferService(balances, transfers);

        when(balances.availableVnd("A-1"))
            .thenReturn(50_000_000L);
        when(transfers.execute(any(TransferInstruction.class)))
            .thenReturn("TX-OK");

        String id = service.transfer(
            new TransferRequest("A-1", "B-2", amount, "VND")
        );

        assertEquals("TX-OK", id);

        ArgumentCaptor<TransferInstruction> captor =
            ArgumentCaptor.forClass(TransferInstruction.class);
        verify(transfers).execute(captor.capture());
        assertEquals(amount, captor.getValue().amountVnd());
    }
}
```

This test catches accidentally rejecting an amount equal to the limit, or sending the wrong amount to the execution port. There is no need to test every amount from 1 to 50 million; equivalence classes and boundary points usually give better signal.

## 10. How Not to Write Tests: Stubbing Rejected Branches Too

A common anti-pattern is declaring all stubbing in `@BeforeEach`:

```java
@BeforeEach
void setUp() {
    balances = mock(BalancePort.class);
    transfers = mock(TransferPort.class);

    when(balances.availableVnd("A-1"))
        .thenReturn(10_000L); // Not used in all tests.
    when(transfers.execute(any(TransferInstruction.class)))
        .thenReturn("TX-DEFAULT"); // Also unused on invalid input.

    service = new TransferService(balances, transfers);
}
```

When testing invalid input, neither stub is used. If the test uses `MockitoExtension` or `MockitoSession` with `Strictness.STRICT_STUBS`, Mockito may report `UnnecessaryStubbingException` at the end of the test.

The error does not mean the service is wrong to stop early. It indicates **the fixture describes more behavior than the scenario needs**. Preferred fixes:

1. Keep `@BeforeEach` for constructing the SUT and mocks.
2. Move `when(balances...)` into tests that need balance data.
3. Move `when(transfers...)` into tests that actually execute a transfer.
4. Do not use `lenient()` everywhere just to hide redundant stubs.

A minimal setup version:

```java
@Mock
BalancePort balances;

@Mock
TransferPort transfers;

TransferService service;

@BeforeEach
void setUp() {
    service = new TransferService(balances, transfers);
}
```

In tests using `MockitoExtension`, mocks are initialized by the extension; do not also call `MockitoAnnotations.openMocks(this)`. To learn how to write durable tests, **stub state should live close to the assertions it supports**.

## 11. Where Is `verify` Enough?

One way to self-evaluate is to build a "behavior → evidence" table:

| Contract to protect | Appropriate evidence | Usually unnecessary |
| --- | --- | --- |
| Invalid input does not touch dependencies | `assertThrows` + `verifyNoInteractions(...)` | `InOrder`, captor, verifying every method |
| Insufficient funds does not execute transfer | `assertThrows(InsufficientFundsException...)` + `verifyNoInteractions(transfers)` | `verifyNoInteractions(balances)` since balance must be read |
| Sufficient funds sends right instruction | Output assertion + `ArgumentCaptor` at execution port | Re-verifying every internal helper |
| Forbid **one method** while allowing others | `verify(mock, never()).method(...)` | Overly strict `verifyNoInteractions(mock)` |
| Must not call dependency in a validation branch | `verifyNoInteractions` directly | `verifyNoMoreInteractions` when mock has other calls |
| Rule requires call order between two ports | `InOrder` only if ordering is part of the contract | Using `InOrder` by default in every test |

Questions to ask before each `verify` line:

- If this verification were removed, **which specific business bug** could slip through?
- If the service changes its implementation while keeping outcomes and valid side effects, would this verification break the test?
- Does the rule forbid only one specific call or **all interactions** with the dependency?

Specifically, do not verify `validateRequest(...)` or private helpers of the SUT. Unit tests should verify observable outcomes and ports, not how many internal operations the service performs.

## 12. When a Dependency Is Needed to Check Permissions

Some business rules are determined via an **authorization port**. For example, before submitting a transfer instruction, the application asks whether the user has permission to operate on the source account.

```java
interface AuthorizationPort {
    boolean mayTransfer(String userId, String sourceAccount);
}

final class AuthorizedTransferService {
    private final AuthorizationPort authorization;
    private final TransferPort transfers;

    AuthorizedTransferService(
        AuthorizationPort authorization,
        TransferPort transfers
    ) {
        this.authorization = authorization;
        this.transfers = transfers;
    }

    String submit(String userId, TransferInstruction instruction) {
        if (userId == null || userId.isBlank()
                || instruction == null
                || instruction.amountVnd() <= 0) {
            throw new IllegalArgumentException("invalid transfer request");
        }
        if (!authorization.mayTransfer(
                userId, instruction.fromAccount())) {
            throw new SecurityException("not authorized");
        }
        return transfers.execute(instruction);
    }
}
```

This is a **standalone, simplified** example to illustrate the authorization boundary; it does not replace all validation rules of `TransferService` in Section 3.

Testing both layers of conditions:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class AuthorizedTransferServiceTest {
    @Test
    void invalidUserIsRejectedBeforeAuthorizationLookup() {
        AuthorizationPort authorization = mock(AuthorizationPort.class);
        TransferPort transfers = mock(TransferPort.class);
        AuthorizedTransferService service =
            new AuthorizedTransferService(authorization, transfers);
        TransferInstruction instruction =
            new TransferInstruction("A-1", "B-2", 1_000L, "VND");

        assertThrows(IllegalArgumentException.class,
            () -> service.submit(" ", instruction));

        verifyNoInteractions(authorization, transfers);
    }

    @Test
    void deniedPermissionNeverReachesTransferPort() {
        AuthorizationPort authorization = mock(AuthorizationPort.class);
        TransferPort transfers = mock(TransferPort.class);
        AuthorizedTransferService service =
            new AuthorizedTransferService(authorization, transfers);
        TransferInstruction instruction =
            new TransferInstruction("A-1", "B-2", 1_000L, "VND");

        when(authorization.mayTransfer("U-1", "A-1"))
            .thenReturn(false);

        assertThrows(SecurityException.class,
            () -> service.submit("U-1", instruction));

        verify(authorization).mayTransfer("U-1", "A-1");
        verifyNoInteractions(transfers);
    }
}
```

The first test protects **invalid input → do not query permissions, do not transfer**. The second protects **permission queried → denied → do not transfer**. That is why you cannot apply the same `verifyNoInteractions(authorization, transfers)` to both scenarios.

If permissions are already present in a validated token or request, the decision can move to a pure function; if it must be retrieved from an external service, mock `AuthorizationPort`. The "before dependencies" property depends on **which data is actually available at decision time**.

## 13. Do Not Confuse Call Order with End-to-End Safety

`InOrder` can check that `balances.availableVnd(...)` is called before `transfers.execute(...)`:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

InOrder order = inOrder(balances, transfers);
order.verify(balances).availableVnd("A-1");
order.verify(transfers).execute(any(TransferInstruction.class));
```

This is an **illustrative snippet within a success-branch test that already ran the SUT**. However, it only states that methods on mocks were called in sequence. It does not by itself prove:

- The balance read reflects the latest balance.
- The funds still exist when the execution command reaches the bank.
- The transfer order committed successfully.
- Two concurrent requests do not spend the same balance.

In particular, `availableVnd(...)` followed by `execute(...)` are **two separate operations**. If the system requires atomicity, transaction locking, concurrency limits, or idempotency, those are design requirements and require additional integration tests. A Mockito unit test can prove the service **does not intentionally transfer before checking**, but it does not replace data-consistency mechanisms in a real system.

If the dependency returns a `CompletableFuture`, calling the lookup method first does not mean the lookup task has completed; in that case, compose the future with `thenCompose` or an appropriate mechanism to ensure continuation only happens after a successful result. A plain `InOrder` does not replace verifying completion.

## 14. Distinguishing Mock, Stub, Fake, and Spy in This Problem

| Test double | Possible role | Suitability |
| --- | --- | --- |
| **Mock** `BalancePort` | Records calls and allows `verifyNoInteractions` | Very suitable for proving zero-I/O validation |
| **Stub** balance | `when(balances.availableVnd(...)).thenReturn(...)` | Suitable for sufficient/insufficient funds branches |
| **Mock** `TransferPort` | Isolates real money transfer and captures sent instructions | Very suitable for testing side effects only occur when valid |
| **Fake** in-memory repository | Simulates account state across multiple operations | Useful for long workflows or stateful needs; take care not to rebuild a second financial system |
| **Spy** on real object | Keeps part of real logic, overrides a few calls | Less suitable if real object opens connections or has dangerous side effects |
| **Dummy** | Value passed through but unused in the test branch | Sufficient for irrelevant parameters; Mockito is not needed for every object |

A mock can simultaneously act as a **stub** and an **interaction-verifying mock**: the terms describe usage intent, not just how the object is created.

In this lesson, we deliberately do not spy `TransferService` to stub `validateRequest`. If you stub the very rule being tested, the test only proves **your stub** works, not the business logic.

## 15. Anti-Patterns to Avoid

### 15.1. Verifying interactions without calling the SUT

```java
TransferPort port = mock(TransferPort.class);
port.execute(new TransferInstruction("A-1", "B-2", 1_000L, "VND"));
verify(port).execute(any(TransferInstruction.class));
```

Tests like this only prove Mockito records a call made by **the test itself**. It does not test `TransferService`'s validation rules. Always invoke the real SUT method to produce the behavior under observation.

### 15.2. Asserting only the exception without checking side effects

```java
assertThrows(IllegalArgumentException.class,
    () -> service.transfer(invalidRequest));
```

If a buggy implementation calls `transfers.execute(...)` **before** throwing the exception, this assertion can still pass. Adding `verifyNoInteractions(transfers)` or both ports when the contract requires zero interactions catches the improper side effect.

### 15.3. Checking only no transfer, ignoring wasted data reads

If input is invalid from the start and the test only writes:

```java
verifyNoInteractions(transfers);
```

then the service could still query `BalancePort` needlessly. If the contract is **validation before all I/O**, verify both `balances` and `transfers`. Conversely, for the insufficient-balance branch, verifying both is **too strict and wrong per the requirements**.

### 15.4. Overly broad matchers masking wrong parameters

```java
when(balances.availableVnd(anyString()))
    .thenReturn(10_000L);
```

This stub returns a balance for **any non-null string**, which can hide the SUT reading the wrong source account. If the test specifically expects `"A-1"`, prefer:

```java
when(balances.availableVnd("A-1"))
    .thenReturn(10_000L);
```

To check outgoing data, use `ArgumentCaptor` or `argThat` with business conditions; do not use `any()` just to avoid fixing an argument error.

### 15.5. Forbidding all interactions after already reading the balance

```java
// Wrong for the insufficient-funds branch: BalancePort must be called to know the balance.
// verifyNoInteractions(balances, transfers);
```

The right check is `verifyNoInteractions(transfers)`, while `balances` may have been used. Distinguish **reading data** from **side effects** to choose the right negation scope.

### 15.6. Locking every internal step with `InOrder`

If the service is refactored to a pure validator or extracted helper, business outcomes may stay unchanged. Tests using `InOrder` to verify every helper or assert call counts on internal components will break easily. Only protect ordering when it is truly an observable boundary requirement.

## 16. Table of Recommended Test Scenarios

| Scenario | Input/simulated condition | Result assertion | Important interaction |
| --- | --- | --- | --- |
| Null request | `request == null` | `IllegalArgumentException` | Neither port called |
| Blank account ID | Blank source/destination | `IllegalArgumentException` | Neither port called |
| Identical source and destination | `"A-1" → "A-1"` | `IllegalArgumentException` | Neither port called |
| Zero or negative amount | `amountVnd <= 0` | `IllegalArgumentException` | Neither port called |
| Exceeds limit | `50_000_001` | `IllegalArgumentException` | Neither port called |
| Wrong currency | `"USD"` | `IllegalArgumentException` | Neither port called |
| Insufficient funds | Balance 500, requested 1,000 | `InsufficientFundsException` | Balance read; Transfer not called |
| Balance source failure | Balance throws exception | Error handled per contract | Transfer not called |
| Exact minimum amount | Amount = 1, sufficient balance | Right transaction ID | Instruction contains amount = 1 |
| Exact maximum amount | Amount = 50 million, sufficient balance | Right transaction ID | Instruction contains 50 million |
| Valid transaction | Different source/dest, sufficient funds | Returns confirmation | Capture exact instruction |

This is a starting table; real projects may also have transfer fees, daily limits, account lock rules, beneficiary checks, exchange rates, AML, or authorization. Do not merge everything into one giant test. For each rule, pick representative cases, boundary points, and necessary dependency states.

## 17. Test Design Workflow for Pre-Dependency Rules

```mermaid
flowchart TD
    A["Choose a business rule"] --> B{"Enough data to decide?"}
    B -- "Yes" --> C["Create representative invalid input"]
    C --> D["Call real SUT"]
    D --> E["Assert rejection"]
    E --> F["verifyNoInteractions on forbidden ports"]
    B -- "No" --> G["Stub dependency providing required data"]
    G --> H["Call SUT and observe decision"]
    H --> I["Assert result and no side-effecting port calls"]
    F --> J["Verify contract only; remove extra stubs"]
    I --> J
```

Practical checklist:

1. **Write the requirement in Given–When–Then form.** "Given amount equals 0, when calling transfer, then throw an error and do not touch balance/transfer ports."
2. **Classify the condition.** Purely on the request or requiring an external result?
3. **Define clear dependency boundaries.** Use constructor injection to mock ports in unit tests.
4. **Choose the fewest mocks needed.** Do not mock pure values like `TransferRequest` or domain formulas without I/O.
5. **Do not stub invalid-input branches.** Fresh mocks have no interactions; assert the exception and `verifyNoInteractions`.
6. **Stub precisely for branches needing data.** Use `when(...).thenReturn(...)` or `thenThrow(...)`, without widening matchers unnecessarily.
7. **Check the success side too.** Assert the result and the outgoing instruction with a captor when the data is meaningful.
8. **Cover boundary values.** 0, 1, exact limit, and above limit; avoid testing only "nice" values.
9. **Read `STRICT_STUBS` errors as design signals.** Redundant stubs usually reflect unfocused setup.
10. **Avoid claims beyond unit test scope.** Mockito does not prove transaction commits, atomicity, or external service outcomes.

## 18. Self-Check Questions

**Question 1.** For a transfer request with a negative amount, should `balances.availableVnd(...)` be stubbed in the test?

**Answer:** No. The SUT must reject it before querying the balance. The test should assert the exception and `verifyNoInteractions(balances, transfers)`.

**Question 2.** For a valid request with insufficient balance, is `verifyNoInteractions(balances, transfers)` correct?

**Answer:** No. The service must call `balances` to know funds are insufficient. Only require that the execution port is not called; you can verify the right account was read if that is part of the contract.

**Question 3.** Does `assertThrows(IllegalArgumentException.class, ...)` by itself prove there are no side effects?

**Answer:** No. The SUT could call a dependency and only then throw the error. To protect "reject before dependency," negative verification at the right boundary is required.

**Question 4.** What is the difference between `verify(transfers, never()).execute(any())` and `verifyNoInteractions(transfers)`?

**Answer:** The former forbids calls to `execute` matching the matcher; the latter forbids **all interactions** on the `transfers` mock. Choose based on the contract you actually need to protect.

**Question 5.** Why shouldn't stubbing for balance and transfer be placed in `@BeforeEach` across all tests?

**Answer:** Invalid branches do not use those stubs, creating redundant fixture setup and potentially triggering `UnnecessaryStubbingException` under `STRICT_STUBS`. Declare stubs close to the scenarios that need them.

**Question 6.** Does a success test with `ArgumentCaptor` prove the banking system completed the transfer?

**Answer:** No. It only proves the SUT called the `TransferPort` mock with the right instruction. Real execution must be verified at the integration/contract layer with the appropriate system.

**Question 7.** If balance is sufficient when read, yet two concurrent transactions drive the account negative, can a Mockito unit test of `TransferService` guarantee that will not happen?

**Answer:** No. Reading the balance and executing the command separately does not inherently guarantee atomicity. Synchronization/transactions/idempotency must be designed and tested at the appropriate layer.

**Question 8.** When changing an internal validator implementation while keeping the business rules intact, which test is more durable: verifying a helper method or checking the exception + zero external interactions?

**Answer:** Checking the exception and interactions at the dependency boundary is more durable. Helpers are internal details that can be refactored without changing the observable contract.

**Remember:** To prove **business rules are checked before calling dependencies**, you must combine **assertions on the decision** with **properly scoped negative verification**. For pure input conditions, `verifyNoInteractions` protects rejection before all I/O; for conditions based on external data, allow the appropriate lookup port while forbidding side-effecting ports when not permitted. Mockito isolates boundaries, JUnit checks outcomes, and integration tests prove real resource behavior. Testing enough of the contract—without testing every implementation step—helps Java unit tests catch business bugs while remaining resilient to refactoring.
