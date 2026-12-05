# Transaction Boundaries When Consuming a Stream

In the **Streams and Wrappers** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), a repository can represent multiple results with `Stream<T>`. When a stream still depends on data store resources, the read operation has not ended simply because the repository returned a Java object.

The boundary to design is **the unit of work that encompasses opening the stream, consuming the data, and closing the stream**. For data stores that require a transaction during reading, all three steps must take place while an appropriate transaction remains active.

This lesson uses an imperative, synchronous flow on the same thread. Transaction examples use Spring Data JPA; they are not a guarantee that every Spring Data module manages connections, cursors, or sessions in the same way.

## 1. Distinguish Transaction, Stream, and Fetched Result

The following three objects have distinct lifecycles:

| Object | Role | Points to determine |
| --- | --- | --- |
| Transaction | Defines the read or write scope and how work completes. | Who opens it, who ends it, and does it participate in an outer transaction? |
| Query result stream | Allows the application to traverse results through a pipeline. | Does the source still require store resources during traversal? |
| Computed result | For example, a monetary total or a list of DTOs with value fields. | Will entities or lazy properties still be accessed after returning? |

In Spring Data, support for returning `Stream<T>` depends on the module. A query stream may hold store-specific resources and must be closed after use. Do not infer the resource management rules of a query stream from `List.of(...).stream()`. See [Spring Data Commons: Streaming Query Results](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.query-streaming).

Running business example: compute the total amount of invoices with status `READY` for a tenant. The caller needs a computed `BigDecimal`; the caller does not need to retain control over a database read source.

## 2. Deferring Consumption Does Not Mean Deferring All Query Activity

Java Stream intermediate operations like `map` and `filter` build a pipeline. Terminal operations such as `reduce`, `forEach`, or `findFirst` trigger consumption of the source. These are the semantics of [Java Stream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html).

However, the repository call may still prepare or execute the query, open resources, and check the transaction at the moment the stream is created. Fetching additional rows may also continue during traversal. Do not use the rule "Java Streams are lazy" to conclude that no store access occurs before the terminal operation.

A read pass can be visualized as follows:

```text
Caller
  -> goes through the service's transactional proxy
  -> starts or joins an appropriate transaction
  -> calls repository, receives stream
  -> traverses and computes result
  -> closes stream
  -> service completes
  -> transaction scope ends or returns to outer transaction
  -> caller receives the computed result
```

If the service joins an outer transaction, the service returning does not mean the physical transaction has committed. What matters here is that the stream has been consumed and closed before leaving the scope controlled by the service.

## 3. Declaring a Query in a Repository Does Not Define the Consumption Boundary

Suppose the application has a JPA entity `Invoice` with the following properties:

| Property | Java type | Example assumption |
| --- | --- | --- |
| `id` | `Long` | Non-null identifier with stable ordering. |
| `tenantId` | `String` | Tenant identifier to filter by. |
| `state` | `String` | One possible value is `READY`. |
| `amount` | `BigDecimal` | Non-null; invoices in the report use the same currency unit. |

Assume the entity is mapped, has corresponding getters, and repository scanning is configured for JPA. The repository only needs to declare the query capability:

```java
import java.util.stream.Stream;

import org.springframework.data.repository.Repository;

public interface InvoiceRepository extends Repository<Invoice, Long> {

    Stream<Invoice> findByTenantIdAndStateOrderByIdAsc(
        String tenantId,
        String state
    );
}
```

`Repository` is the common abstraction; the actual implementation is provided by Spring Data JPA in this example. The method name expresses the filter and ordering, while the return type expresses the consumption style.

According to [Spring Data JPA: Transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html), user-declared query methods do not automatically receive the same default transaction configuration as inherited CRUD methods. A service can define a transaction encompassing both the query and result usage.

Do not take the fact that a CRUD read method is transactional to infer that every stream-returning derived query automatically has an appropriate transaction for its caller.

## 4. The Service Finishes Computing the Result Before Returning

A service for the unit of work above:

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.stream.Stream;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InvoiceReportService {

    private final InvoiceRepository repository;

    public InvoiceReportService(InvoiceRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public BigDecimal totalReadyAmount(String tenantId) {
        Objects.requireNonNull(tenantId, "tenantId");

        try (Stream<Invoice> invoices =
                 repository.findByTenantIdAndStateOrderByIdAsc(
                     tenantId,
                     "READY"
                 )) {

            return invoices
                .map(Invoice::getAmount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }
}
```

The caller invokes `totalReadyAmount` through a Spring-managed bean. Transaction configuration must be enabled and use the transaction manager matching the repository's persistence unit.

The steps inside the method share the same scope:

1. The repository receives the call while the transaction is active.
2. `reduce` computes the sum directly inside the method body.
3. `try-with-resources` closes the stream when exiting the block.
4. The computed monetary amount is returned through the transactional proxy.

If there are no matching invoices, addition with identity `BigDecimal.ZERO` returns zero. If a read step throws an error, the method does not return a partial total as though the report succeeded.

The `return` statement inside `try` does not bypass resource closing: Java evaluates the return value and then executes the close step before the method actually completes.

The example uses a stream to illustrate transaction lifecycle. If the requirement is merely an aggregation that can be expressed directly in the store, an aggregate query is also an option to evaluate per use case.

## 5. Why Returning a Stream Out of a Service Easily Loses the Required Scope

Consider the following design:

```java
@Transactional(readOnly = true)
public Stream<Invoice> openReadyInvoices(String tenantId) {
    return repository.findByTenantIdAndStateOrderByIdAsc(
        tenantId,
        "READY"
    );
}
```

The caller performs the consumption separately:

```java
try (Stream<Invoice> invoices = service.openReadyInvoices("ACME")) {
    BigDecimal total = invoices
        .map(Invoice::getAmount)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
}
```

Suppose the caller has no enclosing transaction and the service just created a new one. The service's transaction ends when the method returns. The `reduce` in the caller happens afterward, while the source may still need resources tied to the transaction that just ended.

In Spring Data JPA's implementation, the stream execution path can even detect the missing surrounding transaction before returning the stream. You can inspect this mechanism in [JpaQueryExecution.StreamExecution, Spring Data JPA 3.5.0](https://github.com/spring-projects/spring-data-jpa/blob/3.5.0/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/query/JpaQueryExecution.java). This is an illustration from one implementation, not a universal error message across all stores.

Design patterns that must be distinguished:

| Organization pattern | Conclusion to draw |
| --- | --- |
| Service opens transaction, consumes, and closes stream before returning result | The read lifecycle stays within the scope controlled by the service. |
| Service opens a new transaction and returns an unconsumed stream | The annotation on the service does not extend the transaction until the caller iterates. |
| Caller has a transaction enclosing both the service call and consumption | May work if using the same resources, same thread, and the stream is closed within that scope. |
| Service returns fully constructed DTOs | The caller no longer needs to continue reading from that query stream. |

Putting `@Transactional` only on the repository also does not replace designing the caller's scope. You must know which transaction remains alive when the terminal operation runs.

## 6. Closing the Stream and Ending the Transaction Are Two Responsibilities

A terminal operation finishes computing the result, but does not substitute for calling `close()` on the stream. `BaseStream.close()` invokes the pipeline's close handlers; see [Java BaseStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/BaseStream.html).

Therefore, `try-with-resources` is still needed even when taking only one element:

```java
import java.math.BigDecimal;
import java.util.Optional;

public record InvoiceLine(Long id, BigDecimal amount) {}
```

The following method is placed in the service that uses the repository above:

```java
@Transactional(readOnly = true)
public Optional<InvoiceLine> firstReadyInvoice(String tenantId) {
    try (Stream<Invoice> invoices =
             repository.findByTenantIdAndStateOrderByIdAsc(
                 tenantId,
                 "READY"
             )) {

        return invoices
            .map(invoice -> new InvoiceLine(
                invoice.getId(),
                invoice.getAmount()
            ))
            .findFirst();
    }
}
```

`findFirst` may finish without traversing the entire source. The `try` block still closes the stream. The returned result holds `Long` and `BigDecimal`, without holding entities or lazy accessors that would need to be invoked later.

Two facts to keep separate:

- Closing the stream releases the resources owned by the stream per its implementation.
- Closing the stream is not a command to commit the business transaction.

Likewise, do not use the fact that the transaction will eventually end as a reason to skip the responsibility of closing the stream.

## 7. readOnly and propagation Do Not Extend a Stream's Lifetime

`@Transactional(readOnly = true)` describes a transaction intended for reading. It is a hint to the infrastructure, not a guarantee that all write operations are blocked. Default rollback rules and attribute meanings are documented in the [Transactional API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/annotation/Transactional.html).

In the example, `readOnly` fits because the service only reads values and computes a sum. If a consumer modifies entities or invokes write logic, a different unit of work and corresponding configuration must be defined.

With the default propagation `REQUIRED`, a method may create a new transaction or join an existing one. When joining, the outer transaction's characteristics usually govern the actual transaction. Do not assume an inner method's annotation creates an independent read-only transaction. See [Spring Framework: Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html).

Example trace:

```text
Outer service already has a transaction
    -> calls report service using REQUIRED
    -> reads and closes stream
    -> report service returns result
    -> outer service continues work
    -> outer service later ends its transaction
```

Switching to `REQUIRES_NEW` does not fix a design that returns an unconsumed stream: if the method owning the new transaction returns before the caller reads, the lifetime problem still remains.

## 8. Using a Callback to Keep Stream Ownership in the Service

When row-by-row processing is needed instead of returning a total, the service can accept a synchronous callback. The service retains ownership of opening and closing the source; the callback only receives value data.

The following method also belongs to the service using `InvoiceRepository`:

```java
import java.util.Objects;
import java.util.function.Consumer;
import java.util.stream.Stream;

@Transactional(readOnly = true)
public void visitReadyInvoices(
    String tenantId,
    Consumer<InvoiceLine> consumer
) {
    Objects.requireNonNull(consumer, "consumer");

    try (Stream<Invoice> invoices =
             repository.findByTenantIdAndStateOrderByIdAsc(
                 tenantId,
                 "READY"
             )) {

        invoices
            .map(invoice -> new InvoiceLine(
                invoice.getId(),
                invoice.getAmount()
            ))
            .forEach(consumer);
    }
}
```

The method's contract is that the callback runs synchronously while the service is traversing. The caller does not receive a `Stream` or `Iterator` to retain.

Suppose the callback formats each line and writes it to a bounded buffer. The callback's speed dictates how fast the service finishes the read pass. If the callback waits on a slow external system, the read transaction must wait along with it.

If the callback pushes `InvoiceLine` onto a queue for later processing, subsequent work lies outside the read pass's transaction scope. Only the constructed value data crosses over; the transaction does not travel with the DTO.

The callback design makes resource ownership visible, but it does not automatically create retry, checkpointing, or coordinated completion policies with the receiving system.

## 9. TransactionTemplate: Putting All Consumption Inside a Transaction Callback

Scopes can be defined programmatically when the work boundary is cleanly expressed with a callback. For imperative flows, Spring provides `TransactionTemplate`; see [Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html).

Another version of the summing service:

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.stream.Stream;

import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class ProgrammaticInvoiceReport {

    private final InvoiceRepository repository;
    private final TransactionTemplate readTransaction;

    public ProgrammaticInvoiceReport(
        InvoiceRepository repository,
        PlatformTransactionManager transactionManager
    ) {
        this.repository = repository;
        this.readTransaction =
            new TransactionTemplate(transactionManager);
        this.readTransaction.setReadOnly(true);
    }

    public BigDecimal totalReadyAmount(String tenantId) {
        BigDecimal result = readTransaction.execute(status -> {
            try (Stream<Invoice> invoices =
                     repository.findByTenantIdAndStateOrderByIdAsc(
                         tenantId,
                         "READY"
                     )) {

                return invoices
                    .map(Invoice::getAmount)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
            }
        });

        return Objects.requireNonNull(result);
    }
}
```

The injected transaction manager must manage the exact JPA resources in use. If the application has multiple managers, select the right bean according to the application configuration.

The callback must return the computed result. Do not write:

```java
Stream<Invoice> invoices = readTransaction.execute(status ->
    repository.findByTenantIdAndStateOrderByIdAsc("ACME", "READY")
);
```

That snippet moves the reading work back outside the callback. `TransactionTemplate` manages the execution duration of the callback; it does not track future consumption of a Java Stream returned from the callback. See the [TransactionTemplate.execute](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionTemplate.html) contract.

Nor should you open the stream first and then wrap only the terminal operation in another transaction. Creating the source may already require a transaction, and the source's resources do not automatically migrate to a new transaction.

## 10. Calls Must Pass Through the Actual Transaction Mechanism

In standard proxy mode, annotations only take effect when calls pass through the appropriate proxy. An internal self-call like the following does not create a new transaction for the helper:

```java
public BigDecimal runReport(String tenantId) {
    return this.totalReadyAmount(tenantId);
}

@Transactional(readOnly = true)
public BigDecimal totalReadyAmount(String tenantId) {
    // Open, consume, and close the stream here.
    // If runReport does not have a transaction yet, the annotation on
    // this.totalReadyAmount does not add a transaction in proxy mode.
    return calculateInsideCurrentScope(tenantId);
}
```

This is an illustrative call diagram; `calculateInsideCurrentScope` represents the stream-processing body shown earlier, not a Spring Data API.

You can place the boundary on a public method invoked by an external caller via the bean, extract it into a separate bean, or use `TransactionTemplate` to express the scope explicitly. Self-invocation rules are explained in [Spring Framework: Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

An instance created with `new InvoiceReportService(...)` also has no transactional proxy. Distinguish between Java being able to invoke a method and Spring infrastructure applying a transaction to that call.

## 11. Do Not Move an Open Stream to Another Thread to "Continue the Transaction"

With a typical imperative transaction manager, transaction resources are thread-bound. Callbacks executed by `parallel()`, an executor, or async tasks do not automatically inherit the transaction of the thread that opened the stream. Thread-bound resource management is described in [TransactionSynchronizationManager](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronizationManager.html).

Patterns like the following must be avoided while still depending on an open source:

```java
// Do not use this as a way to share the current read transaction.
invoices.parallel().forEach(this::processInvoice);

// Do not let a task continue consuming the source after the service closes it.
executor.submit(() -> invoices.forEach(this::processInvoice));
```

If the work needs parallelism, one approach is to read a bounded batch into value DTOs, close the stream and finish the read scope, and then hand the batch to independent processing tasks. Any task that needs to write to the store establishes its own appropriate transaction.

That changes the unit of work: reading the batch and subsequent processing no longer belong to the same transaction by default.

Java `Stream<T>` is also not a reactive publisher. Do not copy the thread and `try-with-resources` model from this lesson directly onto `Flux<T>` and treat the two transaction lifecycles as equivalent.

## 12. Read Errors, Processing Errors, and Effects Outside the Transaction

A report pass can fail at several points:

| Stage | Example | Consequence for the method contract |
| --- | --- | --- |
| Opening the source | Store refuses to create query or required transaction is missing. | No complete report result exists. |
| Traversing the source | Failed to fetch the next row. | Accumulated result is only partial. |
| Running callback | Consumer throws an error while processing a row. | Partial external side effects may have already occurred. |
| Closing the source | Close handler throws an error. | Cannot assume the read pass finished normally. |
| Completing transaction | Infrastructure fails to complete the transaction. | Caller may receive an error after the method body finished computing. |

`try-with-resources` still executes closing when the block body throws an error. If both the body and closing fail, inspect suppressed exceptions when diagnosing.

Under Spring's default configuration without custom rollback rules, `RuntimeException` and `Error` trigger rollback; checked exceptions do not follow the same rule by default. For a callback with write operations, design error propagation and rollback accordingly rather than simply adding `try/catch` and returning normally.

The original example only reads and sums amounts in memory. If you change the callback to send an email per invoice, rolling back the database does not unsend those emails. If the entire pass needs retrying, the designer must define how to avoid repeating already-succeeded effects.

A Stream does not save a business cursor position to resume from. A failed terminal operation also does not turn the stream into a source that can be re-read from the beginning.

## 13. Long Transactions and Assumptions About the Data Store

Suppose there are 200,000 invoices. Each callback waits 50 ms on an external service. Sequential wait time alone is roughly 10,000 seconds, or about 2 hours and 47 minutes.

If the stream and read transaction are held throughout that entire pass, the cost is not just the number of elements in Java variables. How connections, cursors, sessions, and data versions are retained depends on the store and configuration.

Options to consider based on job requirements:

| Requirement | Potentially suitable organization | Additional details to define |
| --- | --- | --- |
| Compute a small report quickly | Consume stream inside a read transaction. | Duration and store capabilities. |
| Process very large data, needing resume after failure | Split into batches or use checkpointed cursor/scroll positions. | Stable ordering, impact of changing data, retry policy. |
| Must wait on external systems after reading | Build value data inside read scope, process further under a separate contract. | Completion boundary and idempotency/duplicate-effect risk. |
| Need a consistent data snapshot | Design around store isolation and snapshot mechanisms. | Do not infer snapshot guarantees from the `Stream` type alone. |

With JPA, read entities can also be retained by the persistence context. Consuming via a stream does not automatically guarantee constant total application memory. Driver buffer size, provider fetching strategy, and consumer result accumulation must all be evaluated in the real environment.

Projections can help select only the needed fields, yet a projection fetched via a query stream still does not remove the need to manage the source's lifecycle.

Additionally, Open EntityManager in View keeps the `EntityManager` open for request processing, not as a promise to extend a service transaction until the end of the request. The purpose and scope of this mechanism are stated in [OpenEntityManagerInViewFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/jpa/support/OpenEntityManagerInViewFilter.html).

## 14. Practice Exercise: Identify Boundaries Before Changing Code

With the invoice repository above, analyze each scenario:

1. The controller calls the summing service; the service opens, consumes, and closes the stream.
2. The service returns a stream; the controller calls `findFirst` after the service returns, and the caller has no outer transaction.
3. The service returns a fully constructed `List<InvoiceLine>`; the controller iterates over that list after the service returns.
4. The service runs `forEach`, and the callback throws an error on the fourth invoice.
5. The service receives a stream and hands it off to an executor.
6. A test already has an active transaction and calls the stream-returning service, making the design in scenario 2 appear to work.

The analysis should highlight:

| Scenario | Key takeaway |
| --- | --- |
| 1 | Caller receives only the computed result; stream stays entirely within the service's scope. |
| 2 | Fix the open and consumption boundary; an annotation on a stream-returning method is insufficient. |
| 3 | Iterating a value list no longer reads from that query source; list size must still be evaluated. |
| 4 | The source must be closed; distinguish already-executed side effects from a completed report. |
| 5 | Transactions and resource ownership do not automatically transfer to an executor. |
| 6 | A test-provided transaction can mask the fact that real callers lack an enclosing transaction. |

When testing integration in an environment with a real store, observe when the service is called through the proxy, when the first element is fetched, when the source is closed, and when the caller receives the result. Do not use a stream created from an in-memory collection as proof that repository resource lifecycles are correct.

The design goal is to make clear who owns the source, who consumes it, and which scope remains valid throughout the read pass. When the caller receives a complete result and resources have been closed within the proper scope, the service's contract becomes easier to use and verify.