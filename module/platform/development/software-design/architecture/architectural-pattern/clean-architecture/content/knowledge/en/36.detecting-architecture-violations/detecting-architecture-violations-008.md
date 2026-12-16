# Tests Depending on Heavy Frameworks When Verifying a Single Business Rule

## 1. Choosing the Right Test Scope

A business rule such as "do not allow withdrawing more money than the balance" can be verified by constructing an entity, calling the behavior, and checking the result. If a test only needs that rule yet boots the entire Spring Boot context, connects to a database, loads security configuration, and creates dozens of beans, the testing cost outweighs what is being verified.

This is a sign that the test depends on frameworks far too heavily for its objective. Such tests can be slow, fragile due to environment configuration, hard to diagnose on failure, and force authors to understand infrastructure unrelated to the rule.

In Clean Architecture, domain and application policies should be testable independently of web frameworks, ORMs, databases, and dependency injection containers. Frameworks still need testing at the boundaries where they genuinely participate; pick the right test type for the question you need to answer.

```mermaid
flowchart TB
    RULE["Business rule: withdrawal <= balance"]
    UNIT["Pure domain unit test"]
    APP["Application use case"]
    ADAPTER["Framework / database adapter"]
    IT["Integration test when needed"]
    RULE --> UNIT
    APP --> RULE
    ADAPTER --> IT
```

This lesson belongs to the **Detecting Architecture Violations** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module focuses on separating business policies from the UI, database, and frameworks according to the Dependency Rule; learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests to keep systems adaptable.

After this lesson, you will be able to spot tests that boot frameworks unnecessarily, move rules into domain/application, write independent unit tests, and decide when integration tests are truly needed.

## 2. Signs That a Test Pulls Frameworks In Too Deeply

Suppose we need to verify a withdrawal rule. The test below uses a Spring Boot context even though it calls no beans, repositories, transactions, or HTTP endpoints:

```java
// Anti-pattern: BankAccountSpringTest.java
package example.domain;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class BankAccountSpringTest {
    @Test
    void rejectsWithdrawalAboveBalance() {
        var account = new BankAccount("A-1", 10_000);

        assertThrows(
                InsufficientFunds.class,
                () -> account.withdraw(12_000));
    }
}
```

This test verifies a single comparison and a domain condition. The Spring context plays no part in deciding whether the withdrawal is allowed. If the application context lacks a datasource, needs a secret, or has a bean that fails to initialize, the test can fail even while the domain rule remains correct.

Common signs:

- Tests only construct pure objects yet use `@SpringBootTest` or boot a web server.
- Tests must configure datasources, brokers, credentials, or profiles without ever calling those dependencies.
- An unrelated change in bean configuration breaks a domain test.
- Tests are slow due to container startup, yet the assertion checks only a single value or exception.
- Tests must mock numerous framework services just to invoke one business method.

Not every test with a Spring annotation is wrong. The issue is an initialization scope disproportionate to the behavior being verified.

## 3. Moving Rules into the Domain for Independent Testing

The example uses Java 17. Monetary amounts are represented in the currency's smallest unit (minor unit), avoiding floating-point numbers for financial calculations.

### 3.1. Domain Entity and Business Exception

```java
// src/main/java/example/domain/InsufficientFunds.java
package example.domain;

public final class InsufficientFunds extends RuntimeException {
    public InsufficientFunds() {
        super("Insufficient balance to complete the transaction");
    }
}
```

```java
// src/main/java/example/domain/BankAccount.java
package example.domain;

public record BankAccount(String id, long balanceMinor) {
    public BankAccount {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid account ID");
        }
        if (balanceMinor < 0) {
            throw new IllegalArgumentException("Balance cannot be negative");
        }
    }

    public BankAccount withdraw(long amountMinor) {
        if (amountMinor <= 0) {
            throw new IllegalArgumentException(
                    "Withdrawal amount must be greater than 0");
        }
        if (amountMinor > balanceMinor) {
            throw new InsufficientFunds();
        }
        return new BankAccount(id, balanceMinor - amountMinor);
    }
}
```

The rule belongs in the entity because it protects the account's invariants: balance is non-negative and only a positive amount not exceeding the balance can be withdrawn. The immutable entity returns a new `BankAccount`; if the operation is rejected, the original object remains unchanged.

Domain imports no Spring, JPA, JDBC, or other frameworks. It accepts data, enforces rules, and returns a result or domain error. Consequently, tests can run directly on the JVM with JUnit.

### 3.2. Unit Tests Using Only JUnit

```java
// src/test/java/example/domain/BankAccountTest.java
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BankAccountTest {
    @Test
    void withdrawsAmountWithinBalance() {
        var account = new BankAccount("A-1", 10_000);

        var updated = account.withdraw(3_500);

        assertEquals(6_500, updated.balanceMinor());
        assertEquals(10_000, account.balanceMinor());
    }

    @Test
    void allowsWithdrawalOfExactBalance() {
        var account = new BankAccount("A-2", 10_000);

        var updated = account.withdraw(10_000);

        assertEquals(0, updated.balanceMinor());
    }

    @Test
    void rejectsWithdrawalAboveBalanceAndKeepsOriginalState() {
        var account = new BankAccount("A-3", 10_000);

        assertThrows(
                InsufficientFunds.class,
                () -> account.withdraw(10_001));

        assertEquals(10_000, account.balanceMinor());
    }

    @Test
    void rejectsZeroOrNegativeWithdrawal() {
        var account = new BankAccount("A-4", 10_000);

        assertAll(
                () -> assertThrows(
                        IllegalArgumentException.class,
                        () -> account.withdraw(0)),
                () -> assertThrows(
                        IllegalArgumentException.class,
                        () -> account.withdraw(-1)));
    }

    @Test
    void rejectsNegativeOpeningBalance() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new BankAccount("A-5", -1));
    }
}
```

This test suite verifies the key boundaries: withdrawing less than the balance, withdrawing the exact balance, withdrawing over the balance, invalid amounts, and construction invariants. No Spring context, database, or mocks are needed because no external dependencies participate in this rule.

## 4. If the Rule Lives in a Use Case, Test Through Ports

Not every rule lives inside an entity. A use case may coordinate multiple entities or evaluate a policy. In that case, invoke the input port and replace output ports with small fakes rather than booting a framework.

Example use case that loads an account, applies the withdrawal rule, and saves the new state:

```java
// src/main/java/example/application/AccountRepository.java
package example.application;

import example.domain.BankAccount;
import java.util.Optional;

public interface AccountRepository {
    Optional<BankAccount> findById(String accountId);
    void save(BankAccount account);
}
```

```java
// src/main/java/example/application/WithdrawFundsInputPort.java
package example.application;

public interface WithdrawFundsInputPort {
    long withdraw(String accountId, long amountMinor);
}
```

```java
// src/main/java/example/application/AccountNotFound.java
package example.application;

public final class AccountNotFound extends RuntimeException {
    public AccountNotFound(String accountId) {
        super("Account not found");
    }
}
```

```java
// src/main/java/example/application/WithdrawFundsInteractor.java
package example.application;

import example.domain.BankAccount;
import java.util.Objects;

public final class WithdrawFundsInteractor
        implements WithdrawFundsInputPort {
    private final AccountRepository accounts;

    public WithdrawFundsInteractor(AccountRepository accounts) {
        this.accounts = Objects.requireNonNull(accounts);
    }

    @Override
    public long withdraw(String accountId, long amountMinor) {
        BankAccount account = accounts.findById(accountId)
                .orElseThrow(() -> new AccountNotFound(accountId));
        BankAccount updated = account.withdraw(amountMinor);
        accounts.save(updated);
        return updated.balanceMinor();
    }
}
```

Fake repository for use case tests:

```java
// src/test/java/example/application/FakeAccountRepository.java
package example.application;

import example.domain.BankAccount;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class FakeAccountRepository implements AccountRepository {
    private final Map<String, BankAccount> data = new HashMap<>();
    private int saveCalls;

    void add(BankAccount account) {
        data.put(account.id(), account);
    }

    @Override
    public Optional<BankAccount> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(BankAccount account) {
        saveCalls++;
        data.put(account.id(), account);
    }

    BankAccount stored(String id) {
        return data.get(id);
    }

    int saveCalls() {
        return saveCalls;
    }
}
```

```java
// src/test/java/example/application/WithdrawFundsInteractorTest.java
package example.application;

import example.domain.BankAccount;
import example.domain.InsufficientFunds;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class WithdrawFundsInteractorTest {
    @Test
    void savesUpdatedAccountWhenWithdrawalIsAllowed() {
        var repository = new FakeAccountRepository();
        repository.add(new BankAccount("A-10", 20_000));
        var useCase = new WithdrawFundsInteractor(repository);

        long remaining = useCase.withdraw("A-10", 5_000);

        assertEquals(15_000, remaining);
        assertEquals(15_000, repository.stored("A-10").balanceMinor());
        assertEquals(1, repository.saveCalls());
    }

    @Test
    void doesNotSaveWhenDomainRejectsWithdrawal() {
        var repository = new FakeAccountRepository();
        repository.add(new BankAccount("A-11", 2_000));
        var useCase = new WithdrawFundsInteractor(repository);

        assertThrows(
                InsufficientFunds.class,
                () -> useCase.withdraw("A-11", 3_000));

        assertEquals(2_000, repository.stored("A-11").balanceMinor());
        assertEquals(0, repository.saveCalls());
    }

    @Test
    void reportsMissingAccountWithoutSaving() {
        var repository = new FakeAccountRepository();
        var useCase = new WithdrawFundsInteractor(repository);

        assertThrows(
                AccountNotFound.class,
                () -> useCase.withdraw("missing", 1_000));

        assertNull(repository.stored("missing"));
        assertEquals(0, repository.saveCalls());
    }
}
```

The fake keeps data in memory and implements the exact output port the use case needs. Tests can verify both outcomes and side effects without Mockito, Spring Data, or a database. When verifying a specific interaction is required, mocks can also be used; do not mock every object out of habit.

## 5. Running Unit Tests Without Booting Spring

If the project uses Gradle and JUnit 5, pure tests can run via the standard `test` task. Minimal configuration example:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.test {
    useJUnitPlatform()
}
```

If the project already includes `spring-boot-starter-test`, there is no need to remove that dependency just because a domain test does not use Spring. What to avoid is attaching `@SpringBootTest` to tests that do not need a container. The same project can have pure unit tests, adapter integration tests, and application context tests at their respective layers.

## 6. When Are Framework Tests Actually Necessary?

Boot the framework only when the behavior under verification depends on the framework or external integration.

| Question to answer | Appropriate test type | Why |
| --- | --- | --- |
| Does the entity reject withdrawing more than the balance? | Domain unit test | Pure rule, no infrastructure needed |
| Does the use case save the account after a valid withdrawal? | Application unit test with fake | Needs to verify orchestration through the port |
| Does the JPA adapter map columns and queries accurately? | Persistence integration test | Needs a real ORM/database or test database |
| Does the transaction roll back when a write fails? | Transaction integration test | Needs the transaction manager and database |
| Does Spring inject the right implementation for the port? | Context/bootstrap test | Needs to check the DI graph |
| Does the security filter block unauthenticated requests? | Web/security slice test | Needs the framework's security pipeline |
| Does the controller map requests/responses accurately? | Web MVC slice or HTTP integration test | Needs serialization, routing, and binding |

A `@SpringBootTest` remains appropriate when the goal is verifying that the application is assembled and runs together. Using it to verify a balance comparison, however, only couples the test to the environment without increasing confidence in the assertion.

## 7. If a Rule Is Trapped Inside a Framework Service

A service annotated with `@Service` is not necessarily the right place for every rule. If a method only computes a business condition, consider moving the rule into an entity or pure domain policy:

```java
// Before: business rule sits inside a Spring-managed service
@Service
public class WithdrawalService {
    public boolean canWithdraw(long balance, long amount) {
        return amount > 0 && amount <= balance;
    }
}
```

```java
// After: domain policy independent of Spring
package example.domain;

public final class WithdrawalPolicy {
    private WithdrawalPolicy() {}

    public static boolean canWithdraw(long balance, long amount) {
        return amount > 0 && amount <= balance;
    }
}
```

`WithdrawalPolicy` can then be tested with plain JUnit. If the policy genuinely needs a dependency (such as time, exchange rates, or configured limits), declare a narrow abstraction for that data; never pass the entire application context into the domain.

Seeing an annotation does not automatically mean you must refactor. A Spring service may coordinate transactions, call repositories, and invoke multiple ports; an integration test for that service may require Spring. Separate pure business decisions from framework orchestration, then test each part at its proper boundary.

## 8. Common Mistakes and Fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Using `@SpringBootTest` for pure entities | Slow tests tied to unrelated configuration | Call the entity directly with JUnit |
| Using a real database to verify calculations | Tests are hard to run and failures hard to isolate | Verify rules in domain unit tests |
| Mocking framework services to call a pure method | Tests couple tightly to implementation | Move rules into domain/policy |
| Testing only through controllers | Cannot distinguish mapping errors from business errors | Test domain/use cases directly and test controllers separately |
| Using fakes and concluding SQL is correct | Misses mapping, query, and transaction bugs | Add adapter integration tests |
| Refactoring all services out of Spring just to test | Unnecessary churn | Extract only the policies that can stand independently |

## 9. Checklist for Choosing Lightweight vs. Heavy Tests

1. Is the assertion protecting a pure invariant or integrated behavior?
2. Can the rule run by instantiating an entity/value object and calling a method?
3. Does the test actually need a Spring container, database, HTTP server, or broker?
4. If the framework is removed from the test, what cannot be verified?
5. Can external dependencies be replaced with fakes through output ports?
6. Does a failing test point to a business bug or unrelated configuration?
7. Are there separate integration tests for transactions, ORM, security, and wiring that truly need the framework?
8. Are domain/application kept independent of frameworks according to the Dependency Rule?

## 10. Self-Assessment Exercises

**Exercise A — Choosing scope.** You need to verify that an account cannot withdraw beyond its balance. Do you need `@SpringBootTest`?

*Hint:* No. This is a domain invariant; instantiate the entity and call `withdraw` directly.

**Exercise B — Choosing test doubles.** A use case needs to read an account and save the new balance. What can replace the repository?

*Hint:* An in-memory fake repository implementing the output port; no database is needed when only checking orchestration.

**Exercise C — When is Spring needed?** You want to verify transaction rollback when a database update fails. Is a domain unit test enough?

*Hint:* No. You need an integration test with an appropriate transaction manager and database.

**Exercise D — Spotting the violation.** A test checks a pure calculation yet fails because an environment variable configuring the datasource is missing. Where is the problem?

*Hint:* The test is initializing a framework scope broader than its goal; remove the context from the domain test or separate wiring tests.

## 11. Remember

**Use the lightest test possible that verifies the exact behavior you need to protect.** Domain rules should be verified by pure unit tests; use cases can use fakes/mocks at output ports; framework integration tests are for wiring, transactions, ORM, security, and real communication.

Do not measure test quality by annotation count or how closely every test resembles production. A small, fast, focused unit test protects an invariant more accurately than a heavy context test. Keep domain/application independent of frameworks under the Dependency Rule while still integration-testing places where the framework genuinely produces behavior.
