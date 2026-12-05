# Validating Before Side Effects to Prevent Partial Updates

## 1. Why Validate Before Mutating Data?

A command can perform multiple steps: reading data, checking conditions, updating a database, writing files, sending notifications, or calling an external system. If the program mutates state right away and only later discovers invalid input, the system can end up in a partially completed state.

For example, a fund-transfer command between two accounts must check:

- Do the source and destination account IDs exist?
- Are the two accounts distinct?
- Are both accounts active?
- Do both accounts use the same currency?
- Is the source balance sufficient for the transfer amount?

If the program debits the source account first and only then discovers the destination account is locked, data becomes inconsistent if the first operation was already saved or committed. The safe organization is checking all required conditions before the first mutation, then performing updates inside an appropriate transaction.

With Spring Shell, validation on command parameters filters out invalid input right before the command method is invoked. Conditions depending on the database or business state still need to be checked inside the service, where transactions and side effects can be controlled.

## 2. Defining Boundaries Between Stages

A command processing flow can be divided into stages:

1. **Parsing and type conversion:** identify the command, options, and arguments, and convert tokens to Java types.
2. **Parameter validation:** check required fields, formats, numeric limits, and local constraints.
3. **Business validation:** read necessary state and verify all conditions before writing.
4. **Apply changes:** update related entities inside a transaction.
5. **Trigger external side effects:** send emails, notifications, API calls, or publish events after data is committed.
6. **Return result:** report success only once the service has completed the operation per contract.

~~~mermaid
flowchart TD
    A[User invokes command] --> B[Parse and convert types]
    B --> C[Bean Validation on parameters]
    C --> D[Command calls service]
    D --> E[Read state and check business rules]
    E --> F{All conditions valid?}
    F -->|No| X[Return error, write no data]
    F -->|Yes| G[Begin changes in transaction]
    G --> H[Save all changes]
    H --> I[Commit transaction]
    I --> J[Post-commit side effects]
    J --> K[Command returns result]
~~~

This is a common structural pattern. Depending on the application, the transaction may begin before reading state to acquire locks or provide appropriate isolation. The core principle is never performing mutations or irreversible side effects before completing all required checks.

## 3. Validating Input Right at the Command

Spring Shell integrates Bean Validation. Constraints on command parameters are evaluated before the command method executes. If input fails, the shell reports an error and skips calling the method body.

Example command receiving a fund-transfer request:

~~~java
package com.example.transfer;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotBlank;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class TransferCommands {

    private final TransferService transferService;

    public TransferCommands(TransferService transferService) {
        this.transferService = transferService;
    }

    @Command(
            name = "account transfer",
            description = "Transfer funds between two accounts",
            group = "Account",
            help = "Example: account transfer --from=A001 --to=A002 --amount=125000.00")
    public String transfer(
            @Option(longName = "from", required = true,
                    description = "Source account ID")
            @NotBlank String from,
            @Option(longName = "to", required = true,
                    description = "Destination account ID")
            @NotBlank String to,
            @Option(longName = "amount", required = true,
                    description = "Amount to transfer")
            @DecimalMin("0.01")
            @Digits(integer = 12, fraction = 2) BigDecimal amount) {

        TransferRequest request = new TransferRequest(from, to, amount);
        TransferReceipt receipt = transferService.transfer(request);

        return "Transferred " + receipt.amount()
                + " from " + receipt.sourceId()
                + " to " + receipt.destinationId();
    }
}
~~~

The constraints have clear responsibilities:

- `required = true` requires the user to supply the option.
- `@NotBlank` rejects null, empty, or whitespace-only account IDs.
- `@DecimalMin("0.01")` requires a minimum amount of 0.01.
- `@Digits(integer = 12, fraction = 2)` limits integer and fractional digits.

These checks require no database access, so they can run before calling the service. To use Jakarta constraints in a Spring Boot application, a Bean Validation implementation is needed, typically provided via `spring-boot-starter-validation`.

Examples of invalid commands blocked before `transfer(...)` is invoked:

~~~text
account transfer --from=A001 --to=A002 --amount=0
account transfer --from="   " --to=A002 --amount=100
account transfer --from=A001 --to=A002 --amount=12.345
~~~

However, command-level validation cannot verify current balances, account statuses, or operation permissions. Those conditions belong in the service because they depend on system data and can change concurrently.

## 4. Validating All Business Conditions Before the First Write

Create a request object to pass a well-structured request:

~~~java
package com.example.transfer;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record TransferRequest(
        @NotBlank String sourceId,
        @NotBlank String destinationId,
        @NotNull
        @DecimalMin("0.01")
        @Digits(integer = 12, fraction = 2)
        BigDecimal amount) {
}
~~~

The service validates the request and the state of both accounts before updating:

~~~java
package com.example.transfer;

import java.util.Set;
import java.util.stream.Collectors;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {

    private final AccountRepository accountRepository;
    private final Validator validator;
    private final ApplicationEventPublisher eventPublisher;

    public TransferService(
            AccountRepository accountRepository,
            Validator validator,
            ApplicationEventPublisher eventPublisher) {
        this.accountRepository = accountRepository;
        this.validator = validator;
        this.eventPublisher = eventPublisher;
    }

    @Transactional
    public TransferReceipt transfer(TransferRequest request) {
        validateRequest(request);

        if (request.sourceId().equals(request.destinationId())) {
            throw new InvalidTransferException(
                    "Source and destination accounts must be different");
        }

        // Lock in a consistent ID order to reduce deadlock risk when
        // another transaction transfers funds in the opposite direction.
        String firstId = request.sourceId().compareTo(request.destinationId()) < 0
                ? request.sourceId() : request.destinationId();
        String secondId = request.sourceId().equals(firstId)
                ? request.destinationId() : request.sourceId();

        Account first = accountRepository.findByIdForUpdate(firstId)
                .orElseThrow(() -> new AccountNotFoundException(firstId));
        Account second = accountRepository.findByIdForUpdate(secondId)
                .orElseThrow(() -> new AccountNotFoundException(secondId));

        Account source = request.sourceId().equals(firstId) ? first : second;
        Account destination = request.destinationId().equals(firstId) ? first : second;

        // Validation phase: no account has been modified yet.
        validateAccountCanTransfer(source, request.amount());
        validateDestinationCanReceive(destination);
        validateCurrencyMatches(source, destination);

        // Begin mutations only after all checks succeed.
        source.debit(request.amount());
        destination.credit(request.amount());

        accountRepository.saveAll(java.util.List.of(source, destination));

        eventPublisher.publishEvent(new TransferCompletedEvent(
                source.id(), destination.id(), request.amount()));

        return new TransferReceipt(
                source.id(), destination.id(), request.amount());
    }

    private void validateRequest(TransferRequest request) {
        Set<ConstraintViolation<TransferRequest>> violations =
                validator.validate(request);

        if (!violations.isEmpty()) {
            String message = violations.stream()
                    .map(v -> v.getPropertyPath() + ": " + v.getMessage())
                    .sorted()
                    .collect(Collectors.joining("; "));
            throw new InvalidTransferException(message);
        }
    }

    private void validateAccountCanTransfer(Account source,
            java.math.BigDecimal amount) {
        if (!source.isActive()) {
            throw new InvalidTransferException("Source account is inactive");
        }
        if (source.balance().compareTo(amount) < 0) {
            throw new InsufficientFundsException(source.id());
        }
    }

    private void validateDestinationCanReceive(Account destination) {
        if (!destination.isActive()) {
            throw new InvalidTransferException("Destination account is inactive");
        }
    }

    private void validateCurrencyMatches(Account source, Account destination) {
        if (!source.currency().equals(destination.currency())) {
            throw new InvalidTransferException(
                    "Both accounts must use the same currency");
        }
    }
}
~~~

`Account`, `AccountRepository`, `TransferReceipt`, `TransferCompletedEvent`, and the domain exceptions are types belonging to the example application and must be defined in the project. The repository must implement `findByIdForUpdate(...)` using an appropriate locking mechanism for the database in use.

Domain exceptions such as `InvalidTransferException`, `AccountNotFoundException`, and `InsufficientFundsException` should extend `RuntimeException` if you want Spring to apply default rollback rules. If they are checked exceptions, declare `rollbackFor` accordingly on the transaction.

`findByIdForUpdate(...)` is an illustrative repository method name for reading an account with an appropriate lock. With JPA, it can be implemented using `@Lock(LockModeType.PESSIMISTIC_WRITE)` and a query fetching the account by ID. If the system uses optimistic locking, you can use `@Version` and handle commit-time conflicts. The example sorts IDs before acquiring locks to reduce deadlock risk when two transactions transfer funds in opposite directions.

Ordering is crucial: both source and destination accounts are read, then all conditions are checked. Only when zero errors remain are `debit`, `credit`, and persistence invoked. If the destination account does not exist, is inactive, or uses a mismatched currency, the source account is never debited.

Calling `validator.validate(request)` in the service protects business logic when the service is called from outside the CLI, such as a REST API, background job, or another command. Never assume every caller already passed through Spring Shell's Bean Validation.

## 5. Transactions Protect Atomicity of Data Changes

Validating before writing prevents many early-detectable errors. Still, errors can happen during persistence, such as dropped database connections, constraint violations, or failed updates. When multiple updates target the same database, wrap the operation in a transaction so changes commit together or roll back on error.

`@Transactional` is typically placed on the service method:

~~~java
@Transactional
public TransferReceipt transfer(TransferRequest request) {
    // Read, validate, mutate, and persist accounts
}
~~~

When a `RuntimeException` or `Error` escapes a transactional method, Spring marks the transaction for rollback by default. Checked exceptions do not trigger rollback by default; if business logic uses checked exceptions, configure `rollbackFor` appropriately or switch to runtime exceptions per application convention.

Transaction management must be enabled in the application and the call must go through Spring's transaction proxy. Placing `@Transactional` on a method and calling it from another method in the same object (self-invocation) bypasses the proxy in default mode.

A transaction protects atomicity across resources participating in the same transaction manager, typically database operations. It does not automatically roll back sent emails, written files, dispatched HTTP requests, or messages sent to a non-transactional system.

### Distinguishing Pre-Validation from Rollback

| Mechanism | What Does It Protect? | When to Use |
|---|---|---|
| Pre-mutation validation | Prevents changes when input or current state is already invalid. | Before the first write, especially in multi-step commands. |
| Transaction | Ensures updates within the transaction commit or roll back together. | When one operation updates multiple records or tables. |
| Locks or optimistic versioning | Prevents two concurrent threads from reading stale state and overwriting each other. | When validity conditions can change between read and write. |
| Outbox or coordination pattern | Ensures external notifications or sync can be retried reliably. | When business logic combines a database with a message broker/API/email. |

These mechanisms complement one another. Transactions do not replace business validation, and pre-validation does not replace transactions when multiple updates require atomicity.

## 6. Avoiding Side Effects Before Transaction Commit

Suppose a service updates two accounts and immediately sends an email inside the transaction:

~~~java
@Transactional
public void transfer(...) {
    source.debit(amount);
    destination.credit(amount);
    accountRepository.saveAll(...);

    notificationService.sendTransferEmail(...); // Unsafe
}
~~~

If the email is sent but the database transaction fails afterward, the recipient receives notification of an uncommitted transaction. A database rollback cannot unsend an email.

One option is publishing an application event inside the transaction and handling it after commit with `@TransactionalEventListener`:

~~~java
public record TransferCompletedEvent(
        String sourceId,
        String destinationId,
        java.math.BigDecimal amount) {
}
~~~

Inside the service, publish the event after preparing the updates:

~~~java
eventPublisher.publishEvent(new TransferCompletedEvent(
        source.id(), destination.id(), request.amount()));
~~~

The listener runs only after the transaction commits successfully:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class TransferNotificationListener {

    private final NotificationService notificationService;

    public TransferNotificationListener(NotificationService notificationService) {
        this.notificationService = notificationService;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onTransferCompleted(TransferCompletedEvent event) {
        notificationService.sendTransferNotification(event);
    }
}
~~~

`AFTER_COMMIT` is the default phase of `@TransactionalEventListener`. If the transaction rolls back, this listener does not run. Consequently, notifications are never sent for uncommitted transactions.

Transactional listeners run synchronously unless configured for async execution. If sending the notification throws an exception, that exception can propagate back to the caller after the database has already committed; the caller sees an error even though the transaction completed. Therefore, the listener should catch and record errors for retry, or enqueue work in an outbox. Never let a notification failure mislead callers into thinking the database transaction rolled back.

However, an after-commit listener does not provide durable delivery guarantees. If the process crashes after database commit but before the listener sends the notification, the in-memory event is lost. For reliable delivery requirements, write a **transactional outbox** record in the same business transaction; a separate worker reads the outbox, dispatches the message, and marks it processed. The worker must support retries and idempotent handling to avoid duplicates upon redelivery.

## 7. Validating the Entire Batch Before Updating

The same principle applies to commands importing or updating multiple records. Avoid sequential “read one row, validate, save immediately” processing when the requirement is that the entire batch must be valid before any updates occur.

Suppose an import file has three lines:

~~~text
SKU-001,10
SKU-002,5
SKU-003,-2
~~~

If the program saves SKU-001 and SKU-002 and only then discovers SKU-003 has a negative quantity, data is left partially updated. Split processing into two passes:

1. Read and parse the entire file into a list of requests.
2. Validate every row: non-blank SKU, valid quantity, no disallowed duplicates, product exists and is updatable.
3. If any errors exist, return the error list by line number and stop before the first write.
4. If everything is valid, apply updates inside a single transaction.

Example structure:

~~~java
@Transactional
public ImportResult importStock(List<StockChange> changes) {
    List<ValidatedStockChange> plan = preflight(changes);

    // preflight completes for the entire list before any data is mutated.
    for (ValidatedStockChange change : plan) {
        change.product().adjustStock(change.quantity());
    }

    productRepository.saveAll(
            plan.stream().map(ValidatedStockChange::product).toList());

    return new ImportResult(plan.size());
}
~~~

`preflight(...)` must finish structural, duplicate, and product-state checks, then return a validated update plan. If data volume is too large to hold in a single long transaction, design an explicit batch policy: chunk into batches, track per-batch state, support resumption, and report exact succeeded/failed lines. Never claim “all-or-nothing” if each chunk commits independently.

## 8. Handling Errors and Returning User Output

A command should return a success message only after the service method completes and the transaction has committed through its proxy. Never print “updated” before persistence succeeds.

Errors should be clearly distinguished:

| Error | Example Message | Expected Behavior |
|---|---|---|
| Invalid input | `--amount must be greater than 0` | Do not call service if caught on command parameters. |
| Invalid business rule | `Insufficient balance in account A001` | Perform no mutations. |
| Non-existent resource | `Account A002 not found` | Perform no mutations. |
| Concurrency conflict | `Account was just updated by another transaction; please retry` | Roll back and ask caller to retry per policy. |
| Persistence failure | `Unable to complete transaction` | Transaction rolls back if exception triggers rollback. |
| Post-commit notification error | `Transaction completed; notification pending retry` | Do not reverse committed transaction; retry via notification/outbox. |

You can use `ExitStatusExceptionMapper` to map business exceptions to appropriate shell statuses. Keep in mind that a command mapper cannot turn an already-committed transaction into a rollback; post-commit error handling needs its own mechanism.

For commands run from scripts, keep a non-`0` exit code when business execution fails. If the transaction committed while notification is pending retry, the message and exit code must reflect actual status; do not report the entire transaction as failed if only notification delivery was delayed.

## 9. Testing to Prove No Partial Updates Occur

A test that only checks an error message is insufficient. Verify data state and confirm collaborators are never called when validation fails.

### Testing Command-Level Validation

With Spring Shell test support (`@ShellTest`, `ShellTestClient`, and `ShellAssertions`), send a command with an invalid amount and verify:

- The shell displays the constraint violation error.
- `TransferService.transfer(...)` is never invoked.
- No notification or repository write takes place.

### Testing Service Preflight

Example using Mockito to confirm the source account is not saved when the destination account is invalid:

~~~java
@Test
void shouldNotSaveAnyAccountWhenDestinationIsInactive() {
    Account source = activeAccount("A001", "VND", "500000");
    Account destination = inactiveAccount("A002", "VND", "100000");

    when(accountRepository.findByIdForUpdate("A001"))
            .thenReturn(Optional.of(source));
    when(accountRepository.findByIdForUpdate("A002"))
            .thenReturn(Optional.of(destination));

    assertThatThrownBy(() -> transferService.transfer(
            new TransferRequest("A001", "A002", new BigDecimal("100000"))))
            .isInstanceOf(InvalidTransferException.class);

    assertThat(source.balance()).isEqualByComparingTo("500000");
    verify(accountRepository, never()).saveAll(anyList());
    verifyNoInteractions(eventPublisher);
}
~~~

Factory methods `activeAccount(...)`, `inactiveAccount(...)`, and fixtures can be defined in the test. `eventPublisher` is a mock injected into the service. This unit test verifies that preflight stops execution before saving and before publishing events.

### Testing Rollback with a Real Database or Testcontainers

To verify transaction rollback, write an integration test with the real transaction manager and corresponding database. Seed initial data, force a persistence step or a business step after the first mutation to throw a runtime exception, then re-read the data in a new transaction to verify both accounts retain their original balances.

Do not inspect only in-memory Java objects: a JPA persistence context may still hold modified object state even after a transaction rolls back. Re-query from the database after the transaction ends to verify durable results.

### Testing Post-Commit Events

Test listeners to verify:

- Events are published inside the transaction, yet `AFTER_COMMIT` listeners run only after a successful commit.
- When the transaction rolls back, the notification service is never called.
- If notification fails after commit, business data remains committed and the retry/outbox mechanism records the remaining work.

## 10. Pre-Release Checklist for Commands with Side Effects

- Local constraints are declared on command parameters.
- The service re-validates the request at the business boundary to protect all callers.
- All state-dependent conditions are verified before the first mutation.
- Updates requiring atomicity run inside the same transaction.
- Appropriate locks, optimistic versioning, or constraints exist when data can change concurrently.
- No emails, API calls, or irreversible file writes occur before commit.
- Post-commit events support retries; use an outbox when durable delivery is needed.
- The command reports success only after the service completes.
- Tests confirm zero writes on preflight failure and rollback on mid-transaction errors.

## Conclusion

To avoid partially updated state, validate input right at the command, check all business rules in the service before the first mutation, and apply related changes within a transaction. Transactions protect database operations within scope, while external side effects should be deferred until after commit or coordinated via a transactional outbox. Combining preflight checks, transactions, concurrency control, and final-state testing makes Spring Shell commands safer when performing operations that mutate data.

## References

- [Spring Shell 4.x – Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html)
- [Spring Framework – Using `@Transactional`](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Framework – Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework – Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html)
