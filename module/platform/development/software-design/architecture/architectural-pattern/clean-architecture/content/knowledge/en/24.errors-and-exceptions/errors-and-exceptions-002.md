# Designing Typed Results, Stable Error Codes, or Exceptions Based on Need

## Objectives

After this lesson, learners will be able to:

- Distinguish expected business outcomes from technical failures or programming defects.
- Choose `Result`/sealed types or exceptions based on semantics and control flow.
- Design stable error codes independent of HTTP, databases, and frameworks.
- Translate errors in adapters into application contracts without leaking infrastructure details.
- Verify error behavior, transaction rollback, and safe error information.

## 1. Classify Before Choosing a Representation

Do not use a single handling style for every situation. Classify according to **meaning for the use case**:

| Category | Example | Typical Appropriate Representation |
| --- | --- | --- |
| Invalid input | Negative amount, blank ID | Validation result or structured input error |
| Expected business rejection | Insufficient balance, blocked account | Result type with explicit branches |
| Resource not found | No matching account | NotFound result if this is a use case outcome |
| State conflict | Version changed, command no longer valid | Conflict result or classified application error |
| Infrastructure failure | Database timeout, object storage unavailable | Technical exception standardized by the adapter |
| Programming defect | Unexpected null, internal assumption violation | Exception to surface and handle at the system boundary |

**Pragmatic rule:** if the caller needs to branch normally on the outcome, represent that outcome with a data type. If the operation cannot complete due to a failure outside the normal contract, an exception is usually more appropriate. Do not turn a timeout into `INSUFFICIENT_FUNDS`, and do not throw an exception just to represent a business decision that callers handle regularly.

## 2. Typed Results for Business Outcomes

Consider a money transfer use case. Policy assumptions: both accounts use the same currency; the amount must be positive; both accounts must exist and be active; balance must be sufficient; updates must use versioning to prevent concurrent overwrites.

With Java 17, a sealed interface makes the set of valid outcomes explicit:

~~~java
// application/TransferResult.java
package example.application;

public sealed interface TransferResult
    permits TransferResult.Completed,
            TransferResult.AccountNotFound,
            TransferResult.AccountBlocked,
            TransferResult.InsufficientFunds,
            TransferResult.Conflict,
            TransferResult.InvalidAmount {

    record Completed() implements TransferResult {}
    record AccountNotFound() implements TransferResult {}
    record AccountBlocked() implements TransferResult {}
    record InsufficientFunds(long available, long requested)
        implements TransferResult {}
    record Conflict() implements TransferResult {}
    record InvalidAmount() implements TransferResult {}
}
~~~

Callers handle the declared branches; the compiler can help check switch exhaustiveness. Result types belong to the application layer and must not contain `ResponseEntity`, `HttpStatus`, `SQLException`, or ORM exceptions.

### Domain Protects Invariants

~~~java
// domain/Account.java
package example.domain;

public final class Account {
    private final String id;
    private long balance;
    private final boolean blocked;

    public Account(String id, long balance, boolean blocked) {
        if (id == null || id.isBlank() || balance < 0) {
            throw new IllegalArgumentException("INVALID_ACCOUNT");
        }
        this.id = id;
        this.balance = balance;
        this.blocked = blocked;
    }

    public boolean blocked() { return blocked; }
    public long balance() { return balance; }
    public String id() { return id; }

    public void debit(long amount) {
        if (amount <= 0) throw new IllegalArgumentException("INVALID_AMOUNT");
        if (blocked) throw new IllegalStateException("ACCOUNT_BLOCKED");
        if (balance < amount) throw new InsufficientBalance();
        balance = Math.subtractExact(balance, amount);
    }

    public void credit(long amount) {
        if (amount <= 0) throw new IllegalArgumentException("INVALID_AMOUNT");
        if (blocked) throw new IllegalStateException("ACCOUNT_BLOCKED");
        balance = Math.addExact(balance, amount);
    }
}
~~~

~~~java
// domain/InsufficientBalance.java
package example.domain;

public final class InsufficientBalance extends RuntimeException {
    public InsufficientBalance() {
        super("INSUFFICIENT_BALANCE");
    }
}
~~~

The `debit` method throws `InsufficientBalance` because that protects the invariant when a caller tries to deduct more than the available balance. If the use case treats insufficient balance as an expected outcome, it can check beforehand and return `TransferResult.InsufficientFunds`. Another option is to have `debit` return `DomainResult<Debited, InsufficientFunds>`. Both approaches are valid as long as semantics remain consistent.

Do not both return a `Result` and throw the same error type for the same condition without good reason. That makes the contract unpredictable.

## 3. Use Case Returns Meaningful Results

~~~java
// application/AccountRepository.java
package example.application;

import example.domain.Account;
import java.util.Optional;

public interface AccountRepository {
    Optional<LoadedAccount> findById(String id);
    // Must update both balances atomically; if either version mismatches,
    // the adapter rolls back all updates in the operation and returns false.
    boolean saveBalances(
        Account source, Account destination,
        long sourceVersion, long destinationVersion
    );
}
~~~

~~~java
// application/LoadedAccount.java
package example.application;

import example.domain.Account;

public record LoadedAccount(Account account, long version) {}
~~~

~~~java
// application/TransferMoney.java
package example.application;

import example.domain.Account;

public final class TransferMoney {
    private final AccountRepository accounts;

    public TransferMoney(AccountRepository accounts) {
        this.accounts = java.util.Objects.requireNonNull(accounts);
    }

    public TransferResult execute(
        String sourceId, String destinationId, long amount
    ) {
        if (amount <= 0 || sourceId == null || destinationId == null
            || sourceId.isBlank() || destinationId.isBlank()
            || sourceId.equals(destinationId)) {
            return new TransferResult.InvalidAmount();
        }
        var source = accounts.findById(sourceId);
        var destination = accounts.findById(destinationId);
        if (source.isEmpty() || destination.isEmpty()) {
            return new TransferResult.AccountNotFound();
        }

        var from = source.orElseThrow();
        var to = destination.orElseThrow();
        Account debitAccount = from.account();
        Account creditAccount = to.account();
        if (debitAccount.blocked() || creditAccount.blocked()) {
            return new TransferResult.AccountBlocked();
        }
        if (debitAccount.balance() < amount) {
            return new TransferResult.InsufficientFunds(
                debitAccount.balance(), amount
            );
        }
        if (creditAccount.balance() > Long.MAX_VALUE - amount) {
            return new TransferResult.InvalidAmount();
        }

        // Domain methods still enforce invariants if called from elsewhere.
        debitAccount.debit(amount);
        creditAccount.credit(amount);
        boolean saved = accounts.saveBalances(
            debitAccount, creditAccount,
            from.version(), to.version()
        );
        return saved
            ? new TransferResult.Completed()
            : new TransferResult.Conflict();
    }
}
~~~

This example focuses on how to represent outcomes rather than a production-grade money transfer model: production would need currency handling, credit behavior, overflow checks, real transaction IDs, and idempotency. The port must persist both balances in the same transaction and enforce version checks; checking a snapshot inside the use case **does not eliminate race conditions**.

Key point: `NotFound`, `Blocked`, `InsufficientFunds`, and `Conflict` are branches that callers can handle deliberately. A database timeout or connection failure must **not** be converted into `Conflict` or `NotFound`.

## 4. Stable Error Codes, Independent of HTTP

Error codes are part of the contract between components. Choose names with business meaning and keep them stable across interface changes:

| Application Code | Meaning | Illustrative HTTP |
| --- | --- | --- |
| ACCOUNT_NOT_FOUND | Account not found within the use case scope | 404 |
| ACCOUNT_BLOCKED | Account is not permitted to transfer funds | 409 or 422 per API policy |
| INSUFFICIENT_FUNDS | Balance is insufficient | 409 or 422 per API policy |
| TRANSFER_CONFLICT | Concurrent version/state change | 409 |
| INVALID_AMOUNT | Invalid amount | 400 or 422 |
| DEPENDENCY_UNAVAILABLE | Dependent infrastructure is temporarily unavailable | 503 |
| INTERNAL_ERROR | Unexpected error | 500 |

The HTTP status is a **presenter/HTTP adapter decision**. A CLI can display a message; a message consumer can retry according to the error type; the same application outcome does not need to change its code simply because the delivery channel differs.

Avoid overly generic codes like `ERROR_1` or codes tied to implementation details like `HIBERNATE_STALE_OBJECT`. Once a public code is integrated by clients, renaming it or reusing it for a different meaning can break compatibility.

The presenter maps outcomes to public codes without requiring the use case to know about HTTP:

~~~java
// adapter/http/TransferErrorPresenter.java
package example.adapter.http;

import example.application.TransferResult;

public final class TransferErrorPresenter {
    public ApiError toError(TransferResult result) {
        if (result instanceof TransferResult.AccountNotFound) {
            return new ApiError("ACCOUNT_NOT_FOUND", "Account not found");
        }
        if (result instanceof TransferResult.AccountBlocked) {
            return new ApiError("ACCOUNT_BLOCKED", "Account is blocked");
        }
        if (result instanceof TransferResult.InsufficientFunds) {
            return new ApiError("INSUFFICIENT_FUNDS", "Insufficient funds");
        }
        if (result instanceof TransferResult.Conflict) {
            return new ApiError("TRANSFER_CONFLICT", "Data has changed");
        }
        if (result instanceof TransferResult.InvalidAmount) {
            return new ApiError("INVALID_AMOUNT", "Invalid amount");
        }
        throw new IllegalArgumentException("RESULT_IS_NOT_AN_ERROR");
    }

    public record ApiError(String code, String message) {}
}
~~~

The codes in the presenter illustrate an API contract; once published to clients, they require versioning and a deprecation process. Never return an exception class name, SQL message, or stack trace as an error code.

## 5. Technical Exceptions and Translation at the Adapter

A port can raise infrastructure errors. The adapter should normalize library exceptions into a set of technical errors that the application boundary can recognize, without **hiding the root cause in internal logs**.

~~~java
// application/DependencyUnavailable.java
package example.application;

public final class DependencyUnavailable extends RuntimeException {
    public DependencyUnavailable(String dependency, Throwable cause) {
        super("DEPENDENCY_UNAVAILABLE: " + dependency, cause);
    }
}
~~~

~~~java
// adapter/persistence/JdbcAccountRepository.java
package example.adapter.persistence;

import example.application.DependencyUnavailable;
import org.springframework.dao.TransientDataAccessException;

public final class JdbcAccountRepository {
    public void updateBalances(/* values */) {
        try {
            // JDBC update...
        } catch (TransientDataAccessException ex) {
            throw new DependencyUnavailable("account-store", ex);
        }
    }
}
~~~

An adapter should classify exceptions only according to **verified semantics**. Do not catch every `RuntimeException` and label it `DEPENDENCY_UNAVAILABLE`: programming defects, invalid data, or constraint violations may require different handling. A unique constraint violation might be a conflict if it corresponds to a defined invariant or race condition; not every SQL error is a business rejection.

### Exception Mapping in the HTTP Adapter

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(DependencyUnavailable.class)
    ResponseEntity<ApiError> dependencyUnavailable(
            DependencyUnavailable ex
    ) {
        return ResponseEntity.status(503).body(
            new ApiError("DEPENDENCY_UNAVAILABLE",
                         "Service is temporarily unavailable")
        );
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ApiError> unexpected(Exception ex) {
        // Log ex with correlation ID on the server; do not return message/stack.
        return ResponseEntity.status(500).body(
            new ApiError("INTERNAL_ERROR",
                         "An unexpected error occurred")
        );
    }
}

public record ApiError(String code, String message) {}
~~~

This is adapter code: `RestControllerAdvice`, `ResponseEntity`, and HTTP 503 must not be imported into the use case. In a real system, log the full exception on the server with a correlation/trace ID, redacting secrets and personal data; the response should return only controlled public codes and messages.

## 6. Transactions: A Normal Result Can Cause a Transaction to Commit

This is a critical distinction when choosing between a `Result` and an exception:

- Transaction frameworks usually **commit when a method returns normally**.
- Exceptions can trigger rollback according to the transaction manager configuration. For example, Spring rolls back on unchecked exceptions and `Error` by default; checked exceptions usually require explicit rollback rules.
- If a use case writes partial data and then returns `Result.Failed` as a normal value, the transaction may commit those partial writes.

Therefore:

1. Validate business conditions before writing whenever possible.
2. For multiple writes that must be atomic, place the transaction boundary around the entire use case in an adapter or decorator.
3. If a failure outcome occurs after a write and must roll back, design an explicit transaction policy: throw an appropriate exception, mark rollback-only at the boundary, or use a transaction API in the adapter.
4. Do not catch an exception and continue returning `Success`; do not confuse a flush with a commit.
5. When calling external services outside the database, use outbox/saga/idempotency as appropriate; a DB transaction cannot roll back an email or a payment already completed in another system.

Do not turn every business error into an exception just so Spring will roll back. Choose the return type according to semantics, then ensure the transaction enforces the right postconditions.

## 7. Testing the Error Contract Properly

### Unit Testing Use Case Outcomes

~~~java
// Test fixture: fake implementing the application port contract.
class TransferMoneyTest {
static final class FakeAccountRepository implements AccountRepository {
    private final java.util.Map<String, LoadedAccount> data =
        new java.util.HashMap<>();
    private int saves;

    FakeAccountRepository(Account... accounts) {
        for (Account account : accounts) {
            data.put(account.id(), new LoadedAccount(
                new Account(account.id(), account.balance(), account.blocked()),
                1L));
        }
    }

    @Override
    public java.util.Optional<LoadedAccount> findById(String id) {
        LoadedAccount stored = data.get(id);
        if (stored == null) return java.util.Optional.empty();
        Account snapshot = stored.account();
        return java.util.Optional.of(new LoadedAccount(
            new Account(snapshot.id(), snapshot.balance(), snapshot.blocked()),
            stored.version()));
    }

    @Override
    public boolean saveBalances(
            Account source, Account destination,
            long sourceVersion, long destinationVersion
    ) {
        saves++;
        LoadedAccount oldSource = data.get(source.id());
        LoadedAccount oldDestination = data.get(destination.id());
        if (oldSource.version() != sourceVersion
            || oldDestination.version() != destinationVersion) {
            return false;
        }
        data.put(source.id(), new LoadedAccount(
            new Account(source.id(), source.balance(), source.blocked()),
            sourceVersion + 1));
        data.put(destination.id(),
            new LoadedAccount(
                new Account(destination.id(), destination.balance(),
                            destination.blocked()),
                destinationVersion + 1));
        return true;
    }

    int saveCount() { return saves; }
}

private static Account account(String id, long balance, boolean blocked) {
    return new Account(id, balance, blocked);
}

@Test
void insufficientFundsReturnsTypedOutcomeWithoutSaving() {
    var repository = new FakeAccountRepository(
        account("a-1", 500, false),
        account("a-2", 100, false)
    );
    var result = new TransferMoney(repository)
        .execute("a-1", "a-2", 800);

    assertInstanceOf(TransferResult.InsufficientFunds.class, result);
    assertEquals(0, repository.saveCount());
}

@Test
void successfulTransferUpdatesBothSnapshots() {
    var repository = new FakeAccountRepository(
        account("a-1", 500, false),
        account("a-2", 100, false)
    );
    var result = new TransferMoney(repository)
        .execute("a-1", "a-2", 200);

    assertInstanceOf(TransferResult.Completed.class, result);
    assertEquals(300,
        repository.findById("a-1").orElseThrow().account().balance());
    assertEquals(300,
        repository.findById("a-2").orElseThrow().account().balance());
}
}
~~~

These tests verify the outcome and confirm no data is persisted when balance is insufficient. `FakeAccountRepository` is a test double for the port; neither Spring nor a database is needed. The fake only needs to count saves and keep account snapshots, without simulating SQL.

### Testing Technical Exceptions

~~~java
// Method in a separate test class.
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TransferMoneyFailureTest {
@Test
void storageFailureIsNotReportedAsBusinessRejection() {
    AccountRepository failing = new AccountRepository() {
        public Optional<LoadedAccount> findById(String id) {
            throw new DependencyUnavailable(
                "account-store", new RuntimeException("connection reset")
            );
        }
        public boolean saveBalances(
            Account a, Account b, long av, long bv
        ) {
            throw new AssertionError("must not save");
        }
    };

    assertThrows(
        DependencyUnavailable.class,
        () -> new TransferMoney(failing).execute("a-1", "a-2", 100)
    );
}
}
~~~

### Minimum Test Matrix

| Layer | Checks |
| --- | --- |
| Domain | Negative amount; insufficient balance; blocked account; invariants preserved |
| Application | Every typed outcome; port not called on rejection; conflict not reported as success |
| Persistence adapter | Duplicate/constraint; timeout classified; optimistic lock; transaction rollback |
| HTTP adapter | Outcome → status/code; technical exception → 503; unexpected error → 500 without leaking stack |
| Integration | Multi-table write in one transaction; commit failure; retry/idempotency |

Adapter tests must use a real database or test environment with production-like semantics to verify locks and constraints. A mock repository does not prove real rollback or concurrency behavior.

## 8. Common Design Mistakes

| Anti-pattern | Consequence | Fix Direction |
| --- | --- | --- |
| Returning `ResponseEntity` from a use case | Core depends on HTTP | Application result + presenter |
| Returning `SQLException` through a port | Core knows about the database | Adapter translates into an appropriate technical/application error |
| Using exceptions for every expected branch | Normal flow becomes hard to read, encourages `catch` abuse | Typed `Result` for outcomes callers need to handle |
| Catching `Exception` and returning `NOT_FOUND` | Hides system failures and corrupts semantics | Classify errors at the proper boundary |
| Deriving error codes from Hibernate class names | Public codes depend on the ORM | Semantically stable codes |
| Returning `Result.Failed` after partial writes without rollback | Partial data may commit | Explicit transaction policy |
| Returning stack traces/SQL to clients | Leaks internal details | Safe public messages, controlled internal logs |

## Key Takeaways

**Choose `Result` for business outcomes that callers need to handle; choose exceptions for unexpected errors or failures that prevent completing the contract.** Error codes should be stable and express application semantics, while HTTP status codes, SQL exceptions, and display messages are mapped in adapters.

Good error modeling makes use cases clear, tests accurate, and preserves the Dependency Rule. Still, proper error representation must go hand in hand with correct transaction/rollback handling, evidence-based exception classification, and preventing internal details from leaking.
