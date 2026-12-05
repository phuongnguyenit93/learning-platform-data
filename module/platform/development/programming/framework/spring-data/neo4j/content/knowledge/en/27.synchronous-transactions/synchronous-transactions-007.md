# Rollback, rollbackFor, and Exception Handling

In Spring Data Neo4j (SDN), synchronous repository, Neo4jTemplate, and Neo4jClient operations can join a Spring-managed transaction. When an error occurs mid-way, the transaction must decide whether to commit or roll back so the graph is not saved in an incomplete business state.

Spring decides rollback based on the type of exception escaping the transactional boundary and the declared rollback rules. By default, RuntimeException and Error trigger a transaction rollback; checked exceptions do not roll back automatically. The @Transactional annotation lets you customize this behavior using rollbackFor and noRollbackFor.

This lesson focuses on synchronous transactions in Spring Data Neo4j applications: choosing rollback rules, the impact of try/catch, rollback-only, nested exceptions, and the limits to keep in mind when handling errors.

## 1. Synchronous Transactions in Spring Data Neo4j

A service typically coordinates multiple graph operations within a single business workflow. For example, when creating an order, the application creates an Order node, links it to a Customer, and writes an audit node. If one operation fails, changes belonging to the same transaction should be rolled back.

~~~mermaid
flowchart TD
    A["Service method with @Transactional"] --> B["Write Order"]
    B --> C["Create relationship to Customer"]
    C --> D["Write Audit"]
    D --> E{"Rollback-triggering exception?"}
    E -->|No| F["Commit transaction"]
    E -->|Yes| G["Rollback transaction"]
~~~

In an imperative application, Spring typically uses Neo4jTransactionManager together with the Neo4j Java Driver to manage transactions. Spring Boot can auto-configure the transaction manager when using the SDN starter. Repositories, Neo4jTemplate, and Neo4jClient must use the same Driver/transaction manager configuration to join the same transaction.

Service example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orderRepository;
    private final CustomerRepository customerRepository;
    private final AuditRepository auditRepository;

    public OrderService(
            OrderRepository orderRepository,
            CustomerRepository customerRepository,
            AuditRepository auditRepository) {
        this.orderRepository = orderRepository;
        this.customerRepository = customerRepository;
        this.auditRepository = auditRepository;
    }

    @Transactional
    public Order createOrder(String customerId, Order order) {
        Customer customer = customerRepository.findById(customerId)
            .orElseThrow();

        order.assignCustomer(customer);
        Order saved = orderRepository.save(order);

        auditRepository.recordOrderCreated(saved.getId());

        return saved;
    }
}
~~~

If an exception matching a rollback rule escapes the transactional method, the graph operations participating in the transaction will not be committed. Rollback applies only to database operations participating in that transaction; it does not automatically undo sent emails, HTTP requests to other services, or external file writes.

## 2. Default Rollback Rules

Defaults for Spring declarative transactions:

| Exception Type Escaping the Method | Default Behavior |
| --- | --- |
| RuntimeException | Rollback |
| Subclass of RuntimeException | Rollback |
| Error | Rollback |
| Checked exception, e.g., IOException | Does not roll back automatically |
| Exception caught and not rethrown | Does not trigger the outer interceptor's rollback rule |

Unchecked exception example:

~~~java
@Transactional
public void transferMembership(String teamId, String personId) {
    teamRepository.addMember(teamId, personId);

    if (!personRepository.existsById(personId)) {
        throw new IllegalStateException("Person does not exist");
    }
}
~~~

IllegalStateException is a RuntimeException. If it escapes the transactional method, Spring marks the transaction for rollback. The addMember operation will not be committed.

This rule is based on the actual exception type thrown at runtime, not on the method name or whether the method declares throws. A checked exception can be declared in the method signature and still not roll back by default unless an additional rollback rule is specified.

## 3. Checked Exceptions and rollbackFor

Checked exceptions typically represent errors that Java requires the caller to handle or declare. Spring does not roll back checked exceptions under the default rules. If a checked exception represents a failure requiring all database changes to be undone, declare rollbackFor.

~~~java
public class InventoryUnavailableException extends Exception {

    public InventoryUnavailableException(String message) {
        super(message);
    }
}
~~~

~~~java
import org.springframework.transaction.annotation.Transactional;

@Transactional(rollbackFor = InventoryUnavailableException.class)
public Order placeOrder(String customerId, Order order)
        throws InventoryUnavailableException {

    Customer customer = customerRepository.findById(customerId)
        .orElseThrow();

    Order saved = orderRepository.save(order);

    if (!inventoryService.reserve(order)) {
        throw new InventoryUnavailableException("Insufficient inventory");
    }

    saved.assignCustomer(customer);
    return orderRepository.save(saved);
}
~~~

When InventoryUnavailableException escapes the method, Spring rolls back the transaction even though the exception is checked. Changes made in the Neo4j transaction are not committed.

Multiple exception types can be declared:

~~~java
@Transactional(rollbackFor = {
    InventoryUnavailableException.class,
    IOException.class
})
public void processOrder() throws InventoryUnavailableException, IOException {
    // Persistence operations.
}
~~~

If all exceptions under a specific type hierarchy should trigger rollback, an appropriate parent class such as rollbackFor = Exception.class can be used. Choose the narrowest scope that satisfies the business logic to avoid unexpected rollbacks.

## 4. noRollbackFor: Exception Is Thrown but Transaction Commits

Sometimes an exception represents a business outcome that the application wants to report to the caller, while changes already written still need to be persisted. In that case, noRollbackFor can be used.

For example, the system records a rejected enrollment attempt and then throws an exception so the API layer returns an appropriate message:

~~~java
public class EnrollmentRejectedException extends RuntimeException {

    public EnrollmentRejectedException(String message) {
        super(message);
    }
}
~~~

~~~java
@Transactional(noRollbackFor = EnrollmentRejectedException.class)
public void enroll(String studentId, String courseId) {
    enrollmentAuditRepository.recordRejectedAttempt(
        studentId,
        courseId,
        "COURSE_CLOSED"
    );

    throw new EnrollmentRejectedException("Course enrollment is closed");
}
~~~

In this example, if EnrollmentRejectedException is the only exception escaping the transaction and the transaction has not been marked rollback-only elsewhere, Spring commits the audit record and propagates the exception to the caller.

noRollbackFor does not mean Spring ignores all errors. Other exceptions still follow their respective rollback rules. Use this exception rule deliberately, because the caller receives an error while the transaction's data is still committed.

Do not use noRollbackFor for exceptions indicating that graph data is in an inconsistent state. If the business logic requires undoing all changes on error, let the rollback occur.

## 5. Choosing Rollback Rules by Exception Type

@Transactional supports the following key attributes:

| Attribute | Purpose |
| --- | --- |
| rollbackFor | Specifies exception types that trigger rollback |
| rollbackForClassName | Specifies exception class name patterns that trigger rollback |
| noRollbackFor | Specifies exception types that do not trigger rollback |
| noRollbackForClassName | Specifies exception class name patterns that do not trigger rollback |

Prefer rollbackFor and noRollbackFor using class literals for type safety and easier refactoring:

~~~java
@Transactional(
    rollbackFor = PaymentDeclinedException.class,
    noRollbackFor = AuditRecordedException.class
)
public void processPayment() throws PaymentDeclinedException {
    // Execute business logic.
}
~~~

The ClassName attributes use class name patterns, not regular expressions. Patterns match substrings within the exception's fully qualified name; this can accidentally match another class with a similar name. Only use patterns when the class cannot be referenced directly, and choose sufficiently specific names.

If an exception matches multiple rollback rules, Spring applies the most specific rule based on type hierarchy proximity. Therefore, avoid declaring confusing overlapping rules. Write a small set of rules that can be explained in business terms and covered by tests.

## 6. What Happens When an Exception Is Caught?

Rollback rules are applied by the transaction interceptor when an exception escapes the transactional method. If code catches the exception and returns normally, the interceptor does not see that exception and may commit the transaction.

The example below does not automatically roll back just because save threw an exception that was caught:

~~~java
@Transactional
public OperationResult updatePerson(String personId, String newName) {
    try {
        personRepository.updateName(personId, newName);
        return OperationResult.success();
    } catch (DataAccessException exception) {
        return OperationResult.failure("Unable to update");
    }
}
~~~

If you want to roll back and still return a result instead of throwing an exception, you can mark the current transaction as rollback-only:

~~~java
import org.springframework.transaction.interceptor.TransactionAspectSupport;

@Transactional
public OperationResult updatePerson(String personId, String newName) {
    try {
        personRepository.updateName(personId, newName);
        return OperationResult.success();
    } catch (DataAccessException exception) {
        TransactionAspectSupport.currentTransactionStatus().setRollbackOnly();
        return OperationResult.failure("Unable to update");
    }
}
~~~

setRollbackOnly() requests the transaction to roll back when it completes, even if the method returns normally. Call it only inside a Spring-managed transaction. This approach is useful when an error must be converted into a business result while still undoing all database changes.

Another approach is logging and rethrowing the exception or wrapping it into an unchecked exception:

~~~java
@Transactional
public void updatePerson(String personId, String newName) {
    try {
        personRepository.updateName(personId, newName);
    } catch (DataAccessException exception) {
        log.error("Failed to update Person", exception);
        throw new PersonUpdateException("Unable to update profile", exception);
    }
}
~~~

Because PersonUpdateException is an unchecked exception, it triggers rollback by default. Always keep the original exception as the cause so diagnostic information is not lost.

## 7. Rollback-Only and UnexpectedRollbackException

A surprising situation arises when multiple transactional methods participate in the same transaction using the default REQUIRED propagation.

Suppose an outer method calls an inner method through a Spring proxy. The inner method throws an unchecked exception; the inner method's interceptor marks the shared transaction as rollback-only. The outer method catches the exception and continues, yet the transaction can no longer commit.

~~~java
@Service
public class InnerService {

    @Transactional
    public void writeThenFail() {
        auditRepository.recordAttempt();
        throw new IllegalStateException("Error in child operation");
    }
}
~~~

~~~java
@Service
public class OuterService {

    private final InnerService innerService;

    public OuterService(InnerService innerService) {
        this.innerService = innerService;
    }

    @Transactional
    public void runWorkflow() {
        try {
            innerService.writeThenFail();
        } catch (IllegalStateException exception) {
            // Error handled to continue other logic.
        }

        // The shared transaction may still have been marked rollback-only.
    }
}
~~~

When runWorkflow() completes, Spring attempts to commit but discovers the transaction is already rollback-only. The result can be an UnexpectedRollbackException at the outer method's commit boundary. The audit record is not committed.

Key distinctions:

- If an exception is thrown and caught within the same method with no nested transactional interceptor seeing the exception, the transaction does not roll back merely because an exception was once thrown.
- If a proxied transactional call has already marked the shared transaction rollback-only, catching the exception outside does not clear the rollback-only state.
- If the inner method uses an independent transaction such as REQUIRES_NEW, its commit/rollback outcome has its own lifecycle; only use this when the business logic truly requires an independent transaction unit.

Do not catch an exception and assume the transaction can still commit. Once a transaction is rollback-only, end the business flow and let the rollback occur.

## 8. Proxy Boundaries and Self-Invocation

In Spring's default proxy mode, @Transactional is applied when calls go through the Spring proxy. Calling another transactional method on the same object using this bypasses the proxy, so the annotation on the internally called method may not apply as expected.

~~~java
@Service
public class PersonService {

    public void update() {
        this.updateInTransaction(); // Self-invocation: does not go through proxy.
    }

    @Transactional
    public void updateInTransaction() {
        // Do not assume this internal call opens a transaction.
    }
}
~~~

A cleaner approach is placing the transaction boundary on a public method invoked from another bean, or extracting the transactional part into a separate service injected via constructor. This allows the transaction interceptor to observe exceptions and apply rollback rules at the right time.

In addition, do not dispatch synchronous work to a new thread expecting the transaction context to propagate automatically to that thread. Spring's synchronous transactions are typically bound to the current thread. If asynchronous processing is needed, design a separate transaction on the worker side or use a mechanism suited to the execution model.

## 9. Exceptions from Spring Data Neo4j

Persistence errors are typically translated by Spring into the DataAccessException hierarchy, which consists of unchecked exceptions. When such an exception escapes a @Transactional method, rollback occurs by default.

Common error categories include:

| Error Category | Example | Handling Approach |
| --- | --- | --- |
| Data not found | No node found for ID | Use Optional, validate business rules before writing |
| Constraint violation | Duplicate unique value | Validate input data and handle conflicts |
| Query error | Invalid Cypher syntax or parameters | Check query, aliases, and bound parameters |
| Connection error | Server unavailable or connection dropped | Handle infrastructure error, bounded retries if the operation is safe |
| Optimistic locking | Version no longer matches | Reload data and resolve conflict per business logic |

Do not catch every DataAccessException and ignore it. A constraint violation or query error usually means the business operation did not complete. When translating an exception into a response, decide explicitly whether the transaction must roll back or commit.

## 10. Rollback Scope and Side Effects Outside Neo4j

Rollback only undoes changes belonging to the Neo4j transaction. For example, if a service writes a node, sends an email, and then the transaction rolls back, the sent email does not automatically disappear.

~~~java
@Transactional
public void createAccount(Account account) {
    accountRepository.save(account);
    emailGateway.sendWelcomeEmail(account.getEmail());
    throw new IllegalStateException("Error after sending email");
}
~~~

The database can roll back, yet the email has already been sent externally. For tasks requiring synchronization between database state and external side effects, consider the Transactional Outbox pattern: write an event/outbox record in the same Neo4j transaction, and after commit have a separate worker read the record and send the message/email. The worker needs proper retry and idempotency mechanisms.

Do not use database rollback as a mechanism for undoing actions on external systems.

## 11. Testing Rollback Rules

There should be integration tests verifying graph state after a transactional method completes or throws an exception. Example testing rollback on a checked exception:

~~~java
@Test
void rollsBackWhenCheckedExceptionMatchesRule() {
    assertThatThrownBy(() ->
        orderService.placeOrderWithFailure("customer-1")
    ).isInstanceOf(InventoryUnavailableException.class);

    assertThat(orderRepository.findById("order-1")).isEmpty();
}
~~~

And testing that noRollbackFor retains the audit record:

~~~java
@Test
void commitsAuditWhenRejectionIsConfiguredAsNoRollback() {
    assertThatThrownBy(() ->
        enrollmentService.enrollClosedCourse("student-1", "course-1")
    ).isInstanceOf(EnrollmentRejectedException.class);

    assertThat(auditRepository.existsRejectedAttempt(
        "student-1", "course-1"
    )).isTrue();
}
~~~

These examples assume the fixtures and test service create the corresponding IDs. When writing integration tests, call the service through the injected Spring bean so the transaction proxy actually participates. Calling new Service(...) directly does not test transaction annotations.

Scenarios that should be tested:

1. RuntimeException rolls back by default.
2. Checked exceptions do not roll back without an additional rule.
3. Checked exceptions roll back when matching rollbackFor.
4. Exceptions declared in noRollbackFor are still thrown while the transaction commits.
5. Caught exceptions without marking rollback-only allow the transaction to commit.
6. Catching an exception after the transaction was already marked rollback-only results in rollback and may raise UnexpectedRollbackException.
7. Graph and repository operations in the same transaction roll back together.

## 12. Process for Choosing Exception Handling

When designing a transactional service, determine step by step:

1. Which exceptions can occur in the use case?
2. Which exceptions mean all graph changes must be undone?
3. Which exceptions are purely business signals where audit data still needs to commit?
4. Is the exception caught within the same method or allowed to escape through the transaction proxy?
5. Has any nested transactional call already marked the transaction rollback-only?
6. Are there external side effects outside Neo4j requiring an outbox or compensating mechanism?
7. Have integration tests verified the graph state after both commit and rollback?

Prefer letting exceptions reflect genuine business semantics, declaring specific rollback rules, and handling exceptions at the appropriate layer. Avoid mechanically using rollbackFor = Exception.class or noRollbackFor = RuntimeException.class without evaluating the impact across all possible errors.

## 13. Self-Check Exercises

1. How does Spring roll back RuntimeException and Error by default?
2. Why do checked exceptions not roll back automatically by default?
3. When should rollbackFor be used?
4. What does noRollbackFor mean if the exception still escapes the method?
5. Why can catching an exception and returning a normal result cause the transaction to commit?
6. How does setRollbackOnly() change the outcome of a transaction?
7. Why might an outer method encounter UnexpectedRollbackException after catching an exception from an inner method?
8. How does self-invocation affect @Transactional in proxy mode?
9. Does a Neo4j rollback undo already sent emails or completed HTTP requests?

Upon completing this lesson, you should be able to predict whether a transaction will commit or roll back based on exception type, configure rollbackFor/noRollbackFor, handle caught exceptions properly, and understand the rollback-only state. These rules help node, relationship, and repository operations in Spring Data Neo4j stay consistent when business errors occur.

## References

- [Spring Framework – Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html)
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Data Neo4j – Transactions](https://docs.spring.io/spring-data/neo4j/reference/transactions.html)
