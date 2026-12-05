# Repository Contracts and Store-Provided Transaction Configuration

## Objectives and Scope

In the **Transaction Boundaries** chapter of Spring Data Commons, the first question to answer is: when calling a repository, which guarantees come from the common contract and which guarantees depend on the data store?

A successful `save` call is not enough to conclude that multiple changes have been committed together. An interface extending `CrudRepository` also does not tell you which transaction manager the application is using.

After this lesson, you will be able to:

- Distinguish the Commons repository abstraction from the store module's transaction mechanism.
- Determine the atomic scope of a use case with multiple data operations.
- Place transaction boundaries at the appropriate layer and select the right transaction manager.
- Explain the limits of attributes such as `readOnly`, isolation, and propagation.
- Identify false assumptions when switching between JPA, JDBC, MongoDB, and R2DBC.

This lesson focuses on contracts and configuration. The JPA examples only illustrate one specific store; do not treat JPA-specific behavior as a rule for all of Spring Data.

## 1. Four Layers of Responsibility to Distinguish

A Spring Data application typically has the following layers of responsibility:

| Layer | What does it provide? | What cannot be inferred automatically? |
|---|---|---|
| Spring Data Commons | Repository interfaces, metadata, and shared abstractions | That every store has the same transaction model |
| Store module | Repository implementations, mapping, and data access integration | That all application operations participate in the same transaction |
| Spring transaction infrastructure | Mechanisms to open, join, commit, rollback, and apply transaction attributes | That the backend supports every declared isolation or propagation level |
| Driver and storage system | Execution capabilities, locking, consistency levels, and actual atomicity | That resources outside the backend are committed together |

For example, `CrudRepository<T, ID>` defines CRUD methods. When an application uses Spring Data JPA, the concrete implementation works through JPA. When using another module, the mapping and execution come from that module.

Therefore, a contract must be read in two dimensions:

1. **API contract:** what the method accepts, what it returns, and how not-found results or errors are represented.
2. **Execution contract:** which transaction the method runs in, on which resource, and with what capabilities the store actually supports.

Having the same name `save` does not mean having the same write strategy, command dispatch timing, or transaction scope.

## 2. CRUD Contracts Do Not Replace Transaction Contracts

Consider the generic interface:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {
}
```

This interface describes how the application calls the repository. It does not fully describe how persistence, the transaction manager, isolation, or backend connections are configured.

Some important distinctions:

| Method or behavior | Meaning at the repository usage level | Conclusion to avoid |
|---|---|---|
| `save(entity)` | Persists the entity and returns the resulting instance | That the return value proves the outer transaction has committed |
| `saveAll(entities)` | Persists the passed entities according to the repository contract | That every store executes the entire batch in a single transaction |
| `findById(id)` | Looks up an entity by ID, possibly returning empty | That the entity cannot be modified by another transaction after the read |
| `deleteById(id)` | Requests deletion per the implementation contract | That changes outside the database are rolled back along with it |
| Throwing a data access exception | Signals that the operation did not complete as expected | That all resources touched by the use case have been rolled back |

Use the instance returned by `save` if you still need to work with the saved result. The implementation may return a different instance or a result containing values generated during persistence.

For example:

```java
Customer saved = customers.save(draft);
return saved.getId();
```

Even in this example, having an ID does not replace confirming that the transaction has committed. An enclosing transaction could still be rolled back after the code above executes.

### Do Not Conflate save, flush, and commit

In JPA, a change can be tracked in the persistence context before the corresponding statement is sent to the database. Flushing synchronizes changes with the database within the current transaction; committing is the step that ends the transaction successfully.

Therefore:

- `save` does not mean the outer transaction has ended.
- Flush is not synonymous with commit.
- A constraint violation error may surface at flush time or commit time.
- A successful flush can still be rolled back by an error that occurs afterward.

Concepts like persistence context and flush here are JPA-specific. Do not impose them on a store that does not have that model.

## 3. From Repository Calls to Business Boundaries

Suppose a feature performs:

1. Updating customer information.
2. Writing a change history record to the same database.
3. Returning the result to the caller.

If each operation runs in its own transaction, the system can end up in a state where the customer was modified but the history was not written.

```text
Without a transaction enclosing the entire use case:

save(customer)    -> transaction A commits
save(changeLog)   -> transaction B fails

Possible outcome:
customer changed, changeLog not written
```

An enclosing transaction boundary, when both repositories share the same resource and use an appropriate manager, allows both changes to succeed together or roll back together.

```text
Service starts transaction A
    |
    +-- read customer
    +-- update customer
    +-- write changeLog
    |
Service ends
    +-- success: commit A
    +-- error requiring rollback: rollback A
```

The right boundary usually corresponds to a business invariant that must be preserved. For example: "every customer name change must have a history record in the same database."

Do not widen a transaction merely because a controller calls multiple methods. Independent operations may not need a shared boundary, whereas a use case calling multiple repositories may need one transaction at the service layer.

## 4. Service Boundaries and Per-Method Repository Transactions

Two cases must be distinguished:

### 4.1. Transactions Only on Repository Methods

A store can configure repository methods to start or join a transaction on their own. When there is no outer transaction, each call can be its own separate boundary.

For example, with typical JPA repository configuration, inherited CRUD methods get their transaction configuration from the base repository implementation; read operations usually have the `readOnly` attribute, while write operations have write transaction configuration.

This is the behavior of Spring Data JPA and its configuration, not a transactional guarantee that applies to every `CrudRepository` implementation.

### 4.2. With an Enclosing Service Transaction

When the service has already started a transaction and the repositories join that transaction, the operations belong to the same outer boundary.

Under standard `REQUIRED` propagation configuration:

- If no suitable transaction exists yet, start a new one.
- If a suitable transaction already exists, join the current one.
- Returning from a repository method does not end the service's transaction.

The attributes of the already-opened outer boundary govern the ongoing transaction. Do not assume that a read method with `readOnly = true` turns an enclosing write transaction into a read-only transaction.

If you want incompatible attributes to be rejected when joining an existing transaction, check the validation capabilities and configuration of the transaction manager in use.

## 5. JPA Example: Updating and Recording History in the Same Transaction

Assume the application already has:

- A JPA entity `Customer` with a `Long` ID and a `rename(String)` method.
- A JPA entity `CustomerChange` with a constructor accepting the customer ID and the new name.
- Both entities managed by the same `EntityManagerFactory`.
- A transaction manager named `customerTx` managing that persistence unit.
- Corresponding mappings and schema already configured.

The following snippets focus on repository contracts and service boundaries; they are not the complete configuration of a standalone runnable application.

### 5.1. Two Repositories for the Same Store

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
```

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerChangeRepository
        extends JpaRepository<CustomerChange, Long> {
}
```

`JpaRepository` is used here to make the example's store explicit. You do not need to convert every Commons repository in an application to JPA.

### 5.2. Service Defining the Atomic Scope

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {

    private final CustomerRepository customers;
    private final CustomerChangeRepository changes;

    public CustomerService(
            CustomerRepository customers,
            CustomerChangeRepository changes) {
        this.customers = customers;
        this.changes = changes;
    }

    @Transactional(transactionManager = "customerTx")
    public Long rename(Long customerId, String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException(
                    "Customer name must not be blank");
        }

        Customer customer = customers.findById(customerId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Customer not found: " + customerId));

        customer.rename(newName);

        Customer saved = customers.save(customer);

        changes.save(new CustomerChange(
                saved.getId(),
                newName));

        return saved.getId();
    }
}
```

When the call passes through the appropriate transactional proxy:

1. `customerTx` starts or joins a transaction.
2. Both repositories operate against the corresponding persistence unit.
3. If writing the history throws an error that causes the transaction to roll back, the customer change in the same transaction also rolls back.
4. If the method completes normally and is not marked rollback-only, the transaction can be committed at the appropriate boundary.

If the service is joining an outer transaction, the commit point lies at that outer boundary.

In JPA, a managed entity can be synchronized via dirty checking without calling `save` again. The example still calls `save` to illustrate the repository contract and using the return value. Do not assume that other stores have dirty checking like JPA.

The example also does not guarantee protection against all concurrent update conflicts. If the business logic needs to detect lost updates, you need a mechanism such as optimistic locking with `@Version` in a supporting store or an appropriate locking strategy.

## 6. Configuration Must Wire Repositories to the Right Resource

A transaction manager name only matters if that bean actually manages the resource that the repositories use.

Example explicit configuration for a group of JPA repositories:

```java
import jakarta.persistence.EntityManagerFactory;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.orm.jpa.JpaTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@EnableJpaRepositories(
        basePackages = "example.customer.persistence",
        entityManagerFactoryRef = "customerEmf",
        transactionManagerRef = "customerTx")
public class CustomerPersistenceConfig {

    @Bean(name = "customerTx")
    public PlatformTransactionManager customerTransactionManager(
            @Qualifier("customerEmf")
            EntityManagerFactory entityManagerFactory) {

        return new JpaTransactionManager(entityManagerFactory);
    }
}
```

The example assumes the `customerEmf` bean is already declared, entities are scanned properly, and JPA infrastructure is ready.

In a Spring Boot project, part of the infrastructure may be provided by auto-configuration. Do not duplicate configuration if the application already has an equivalent setup.

Verify the wiring chain:

```text
CustomerService
    @Transactional("customerTx")
            |
            v
customerTx
            |
            v
customerEmf
            |
            v
DataSource of the customer group
            ^
            |
CustomerRepository and CustomerChangeRepository
```

The bean names above are just examples. In a multi-database system, declaring the right name while wiring the wrong `EntityManagerFactory` still leads to a broken transaction boundary.

## 7. Each Store Has Its Own Mechanisms and Limits

The table below serves as a guide for selecting infrastructure, not a replacement for inspecting the specific application configuration.

| Store or model | Common transaction infrastructure | What must be verified |
|---|---|---|
| Spring Data JPA | `JpaTransactionManager` with `EntityManagerFactory`; possibly JTA infrastructure when appropriate | Persistence unit, datasource, flush, locking, and transaction boundaries |
| Spring Data JDBC | JDBC transaction manager, such as `JdbcTransactionManager`, with `DataSource` | Which datasource the repository actually uses, and whether aggregate update steps are within the transaction |
| Spring Data R2DBC | `R2dbcTransactionManager` with `ConnectionFactory` | Whether the reactive pipeline runs inside the transaction context and uses the same factory |
| Spring Data MongoDB | `MongoTransactionManager` or `ReactiveMongoTransactionManager` depending on the access model | Session configuration, topology, and MongoDB transaction capabilities |
| Other stores | Module- or backend-specific integration | Whether transactions are supported, the scope of atomicity, and supported attributes |

You cannot replace `JpaTransactionManager` with an arbitrary manager just because all repositories have a `save` method.

### Single-Record Atomicity Is Not Multi-Record Transactions

MongoDB provides atomicity guarantees at the document level, but that does not automatically turn a sequence of multi-document changes into a transaction.

Similarly, a store having an atomic update operation for one key or one aggregate does not mean every repository in the application participates together in a multi-resource transaction.

When the backend only guarantees atomicity within a narrower scope than the business invariant, you should:

1. Adjust the data model if appropriate.
2. Use a transaction mechanism that the backend actually supports.
3. Or design a multi-step workflow with its own consistency mechanism.

You cannot add a missing backend capability merely by adding annotations.

## 8. Derived Queries, Declared Queries, and Fragments Must Be Examined Separately

Spring Data provides several ways to supply repository methods:

- Inherited CRUD methods.
- Derived queries such as `findByEmail`.
- Queries declared with store annotations.
- Default methods on the interface.
- Repository fragments with custom implementations.

Do not assume that all of these automatically receive the same transaction configuration.

In Spring Data JPA, user-declared query methods do not automatically inherit the transaction configuration of all base CRUD methods. If a transaction boundary is needed, configure it at the service or on the appropriate method/interface.

Example of an explicitly declared read method:

```java
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.transaction.annotation.Transactional;

public interface CustomerLookupRepository
        extends JpaRepository<Customer, Long> {

    @Transactional(
            transactionManager = "customerTx",
            readOnly = true)
    Optional<Customer> findByEmail(String email);
}
```

The snippet assumes the entity has an `email` property and the repository group uses the JPA configuration mentioned earlier.

A JPA modifying query operation may require `@Modifying` to describe how the query is executed. `@Modifying` does not replace a transaction boundary.

With custom fragments, check which `EntityManager`, template, driver, or connection the implementation uses. A fragment that creates an independent connection may not join the transaction opened by the service.

If a query is meant to use the transaction already opened by the service, you do not have to repeat the annotation on every repository method. The goal is a clear contract, not increasing the number of annotations.

## 9. Understanding Transaction Attributes Correctly

### 9.1. readOnly Is a Configuration Hint, Not an Authorization Mechanism

`readOnly = true` expresses read intent and may be used by the transaction manager, provider, or driver to optimize or apply an appropriate mode.

Do not use this attribute as proof that:

- Every backend will block all write commands.
- Every query always reads the same snapshot.
- The caller does not have permission to write data.
- Results cannot change between two reads.

Authorization, snapshots, and consistency levels must be configured separately according to the system.

In particular, do not place a read-only transaction around a write use case and expect an annotation on an inner write method to automatically alter every attribute of the existing transaction.

### 9.2. Isolation Depends on the Transaction Manager and Backend

Isolation levels describe levels of protection against certain concurrent read and write anomalies. Not every backend supports all levels that the API allows declaring.

Choosing an isolation level also requires considering:

- Which concurrency anomalies actually need to be prevented.
- How the backend implements that isolation level.
- The cost of locking, contention, or retries.
- Whether the attribute applies when joining an existing transaction.

Two `findById` calls in the same service do not by themselves prove that data cannot change between the two reads. You must examine the actual transaction and isolation level.

### 9.3. Propagation Defines the Relationship to the Current Transaction

| Option | General meaning | Points to watch out for |
|---|---|---|
| `REQUIRED` | Joins the current transaction or creates a new one | Steps may share the same rollback decision |
| `REQUIRES_NEW` | Runs in a new independent transaction, with supporting infrastructure | Its own commit can persist even if the outer transaction rolls back; requires additional resources |
| `NESTED` | Executes nested with a savepoint when supported by the manager and resource | Not synonymous with an independent transaction like `REQUIRES_NEW` |

Do not use `REQUIRES_NEW` merely to "make sure the data is saved." Saving a part independently can break the use case's invariant.

Also, do not assume every transaction manager supports savepoints or nested transactions in the same way.

### 9.4. Timeout Is Not a Guarantee for Everything Inside the Method

A transaction timeout is enforced according to the capabilities of the manager and participating resources. It is not a mechanism that guarantees all computations, HTTP calls, or tasks outside the database will stop right at that deadline.

Keeping transactions short and including only the steps that need to share a data boundary generally helps reduce resource hold time.

## 10. Conditions for Annotations to Actually Take Effect

When using standard proxy mechanisms, `@Transactional` takes effect when the call is intercepted and handled by Spring's transaction infrastructure.

Commonly overlooked cases:

### Self-Invocation Within the Same Instance

```java
public void importCustomers() {
    this.renameOne();
}

@Transactional
public void renameOne() {
    // data operations
}
```

The `this.renameOne()` call does not go through the outer proxy in standard proxy mode. Therefore, you should not rely on that annotation to open a new transaction for each internal call.

You can place the boundary on the externally called method or extract the responsibility into another bean when a separate boundary is genuinely needed.

### Manual Object Instantiation

```java
CustomerService service =
        new CustomerService(customers, changes);
```

An object created like this does not automatically become a bean with a transactional proxy. Injecting repositories into it is not enough to activate annotations on the service.

### Choosing the Wrong Manager

An annotation selecting a manager that manages datasource A does not automatically cover a repository using datasource B.

### Offloading Work to Another Thread or Pipeline

Imperative transactions typically bind resources to the execution thread. Spawning a thread manually or submitting work to an executor does not automatically propagate the current transaction to that work.

Reactive transactions use the reactive pipeline's context. Do not use knowledge of thread-bound transactions to infer how reactive transactions behave.

These cases must be evaluated alongside proxy mode, method signatures, and actual configuration; annotations in source code only express intent.

## 11. Rollback Must Be Understood by Actual Rules

Under Spring's familiar default `@Transactional` configuration, `RuntimeException` and `Error` are the error types that trigger rollback; checked exceptions do not follow the same rule by default. Application or annotation configuration can change that behavior.

Example specifying a checked exception that triggers rollback:

```java
@Transactional(
        transactionManager = "customerTx",
        rollbackFor = CustomerImportException.class)
public void importCustomers() throws CustomerImportException {
    // read, validate, and write data
}
```

The snippet assumes `CustomerImportException` is an application-defined exception.

You also need to distinguish whether the exception crosses the transaction boundary:

```java
@Transactional(transactionManager = "customerTx")
public void updateCustomer() {
    try {
        performUpdate();
    } catch (RuntimeException ex) {
        // Only log the error and continue returning normally.
    }
}
```

If the error is caught and the method returns normally, the transaction interceptor at the outer boundary may not observe that error. Conversely, an inner operation may have already marked the transaction as rollback-only, causing the transaction to fail to commit even though the exception was caught.

Therefore, you cannot conclude that "catching an exception lets it commit" or "every exception automatically rolls back." You must examine the exception type, rollback rules, and transaction state.

Do not use return values such as `false` or `Optional.empty()` expecting the infrastructure to automatically treat them as rollback requests.

## 12. Reactive Repositories: Transactions Must Enclose the Right Pipeline

Method names do not determine the execution model. With reactive repositories, return types are typically `Mono` or `Flux`; work is usually executed upon subscription.

A conceptual example using `TransactionalOperator`:

```java
import org.springframework.transaction.reactive.TransactionalOperator;

import reactor.core.publisher.Mono;

public class ReactiveCustomerService {

    private final ReactiveCustomerRepository customers;
    private final ReactiveCustomerChangeRepository changes;
    private final TransactionalOperator transactions;

    public ReactiveCustomerService(
            ReactiveCustomerRepository customers,
            ReactiveCustomerChangeRepository changes,
            TransactionalOperator transactions) {
        this.customers = customers;
        this.changes = changes;
        this.transactions = transactions;
    }

    public Mono<Customer> rename(
            Long customerId,
            String newName) {

        Mono<Customer> work = customers.findById(customerId)
                .switchIfEmpty(Mono.error(
                        new IllegalArgumentException(
                                "Customer not found")))
                .flatMap(customer -> {
                    customer.rename(newName);
                    return customers.save(customer);
                })
                .flatMap(saved -> changes.save(
                        new CustomerChange(
                                saved.getId(),
                                newName))
                        .thenReturn(saved));

        return transactions.transactional(work);
    }
}
```

The example assumes the repositories and operator are configured with the same transaction-capable reactive infrastructure, such as R2DBC and `R2dbcTransactionManager`.

Dependent operations are chained into a single pipeline. Do not call `subscribe()` directly inside the service to run the history write while returning a different publisher, because that work can become detached from the intended transaction lifecycle.

In addition:

- Creating a publisher does not mean the data has been committed.
- Re-subscribing or retrying may re-execute the work.
- Do not use a JDBC/JPA transaction manager to manage R2DBC I/O.
- Converting to coroutines via adapters does not automatically choose a transaction manager or create a new boundary.

The ability to use annotations on reactive or coroutine methods must match the method signature, transaction manager, and integration of the framework in use.

## 13. Multiple Repositories Do Not Mean Multiple Resources Commit Together

Two repositories both belonging to Spring Data can still use:

- Two independent datasources.
- Two persistence units.
- One relational database and one MongoDB.
- One database and one search engine.
- One database and one external HTTP service.

A local transaction manager only manages the scope of its own resource. Placing `@Transactional` on a service does not automatically create a distributed transaction across all of these systems.

For example:

```text
Database A transaction:
    update customer
    make HTTP call to send notification
    error while writing changeLog
    roll back database A

HTTP already sent successfully:
    not automatically undone by database A
```

If you need to emit events externally after data changes, consider:

- Storing business data and an outbox record in the same database transaction.
- Having an outbox processor component and a retry mechanism.
- Designing consumers or external tasks to tolerate duplicate messages.

Outbox does not by itself provide end-to-end exactly-once guarantees across the entire system. It creates a durable record within the transaction scope that the database can guarantee.

An after-commit callback helps order processing timing, but having a callback alone does not create a durable queue if the process crashes unexpectedly.

## 14. Other Commons Abstractions Do Not Extend Atomicity

Familiar Commons features still operate within the store's capabilities:

| Abstraction or feature | Relationship to transactions |
|---|---|
| Derived query | Provides convenient query methods; does not choose business isolation automatically |
| Projection | Shapes the returned data; does not automatically create a shared snapshot |
| `Pageable`, `Page`, `Slice`, `Sort` | Represent retrieval requests and results; do not guarantee multiple queries see the same state |
| Query by Example | Describes conditions from an example; does not lock entities just by using an example |
| Auditing | Sets metadata such as creator/modifier and timestamps per store integration; not an independent commit receipt |
| Repository fragment | Extends behavior; requires checking the resources and transactions of the custom code |
| Repository/entity metadata | Describes structure and domain types; does not prove the backend supports multi-record transactions |

For instance, a `Page` result may require a data query and a count query. If both parts must reflect a consistent data state, you must examine execution, transactions, and isolation; the `Page` type itself provides no such guarantee.

Similarly, seeing that `lastModifiedDate` has been populated on an object does not mean the change has committed. An in-memory object and committed database state are two things that must be kept distinct.

## 15. How to Read a Repository's Contract in a Project

When you need to determine whether a use case is properly protected, trace through the following questions:

1. Which store module does the repository belong to?
2. Which resource does the implementation or fragment actually use?
3. Is the method being called an inherited CRUD method or a custom query?
4. Does the transaction start at the service, repository, or via a programmatic API?
5. Does the call pass through the appropriate transaction infrastructure?
6. Which bean is selected as the transaction manager and which resource does it manage?
7. Do the operations requiring atomicity participate in that same scope?
8. Which isolation, propagation, and timeout attributes does the store support?
9. Which errors should trigger rollback and do the configured rules satisfy them?
10. Are there non-transactional tasks, HTTP calls, or work with a detached lifecycle?

These questions help shift from inferring based on interface names to determining the concrete execution contract.

You do not need to document every driver detail in a business API. Simply document clearly the guarantees callers rely on, such as:

> Renaming a customer and recording history are performed in the same customer database transaction. Sending notifications is a separate process with retries.

Such a description is more accurate than saying "the service is transactional so everything is always consistent."

## 16. Diagnosing Common Misconceptions

| Symptom or assumption | What to check |
|---|---|
| `save` returned a result but no record exists in the end | Did the outer transaction roll back or fail to commit? |
| One step was saved even though a later step failed | Is there a separate transaction, `REQUIRES_NEW`, or a different resource? |
| Annotation is present but no transaction is observed | Is the bean Spring-managed, does the call go through the proxy, and is the manager correct? |
| A new query method behaves differently from inherited CRUD | Is the user-declared query configured with the appropriate transaction settings? |
| Outer transaction is read-only but inner code wants to write | Is the write method joining an existing read-only transaction? |
| Exception was caught but commit still failed | Was the transaction already marked rollback-only? |
| Two repositories do not roll back together | Do they share the same resource and transaction manager? |
| Reactive service executes no queries | Does the pipeline have a subscription and contain all the work? |
| Auditing metadata changed but database did not | Are you inspecting the in-memory object or committed data? |
| Page data and total count mismatch under concurrent updates | Do the data query and count query share the desired consistency guarantee? |

Diagnosis must start from specific boundaries and resources. Adding annotations to every method often makes configuration harder to understand if the root cause has not been identified.

## 17. Practice Exercise

Choose a store whose test/learning environment is configured to support transactions. With the JPA example above:

1. Create two entities and repositories for customer and change history.
2. Configure them to share the same persistence unit and transaction manager.
3. Write a service that renames and then records history within the same boundary.
4. Simulate a failure in the history-writing step and observe the data after the transaction ends.
5. Contrast this with calling the two steps independently without an enclosing service transaction.
6. Add a custom-declared query method and identify which transaction boundary it uses.
7. Describe what changes if history is moved to a different database.
8. Explain why an HTTP call inside the service does not automatically roll back with the database.

When verifying rollback in a real environment, re-read the data after the transaction under test has ended, using an appropriate read scope. Do not merely inspect objects still sitting in the persistence context.

If there is an enclosing transaction created by the test infrastructure, account for it when interpreting commit and rollback timing. A test that only calls a mock repository cannot verify real resource participation in a transaction.

## 18. Key Takeaways

Spring Data Commons repository contracts let applications express data operations in a unified model. Transaction guarantees come from the coordination between the store module, transaction manager, driver, and backend.

A proper boundary must cover the operations that preserve the same invariant, use the right resources, and exist within the actual execution lifecycle. `CrudRepository`, the `save` method name, or the `@Transactional` annotation alone does not fully describe that guarantee.

When switching stores or replacing an imperative model with reactive/coroutines, re-verify the transaction contract rather than merely keeping the same method names.
