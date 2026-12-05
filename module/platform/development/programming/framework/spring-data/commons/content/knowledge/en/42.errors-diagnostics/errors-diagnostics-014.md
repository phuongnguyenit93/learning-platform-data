# Minimal reproduction workflow and reading stack traces across infrastructure layers

A repository error often surfaces externally as a bean creation error, a request execution failure, or a transaction error. The direct fault may lie deeper: unresolved generic types, a nonexistent property in a derived query, an uncomposed fragment, data violating a constraint, or a driver unable to execute an operation.

In the **Errors and diagnostics** chapter of the **SPRING_DATA_COMMONS** module, this lesson builds a workflow going from an observed error to a small, readable, and verifiable reproduction. Repositories, CRUD, queries, pagination, projections, and auditing all traverse multiple infrastructure layers; the goal is not to bypass those layers, but to identify which layer detected the failure and which conditions brought the system there.

## 1. Record the exact symptom before minimizing

Before editing code, describe the error with a repeatable action.

A description like "Spring Data doesn't work" does not supply enough conditions. A better description:

```text
When initializing CustomerRepository of the JPA module,
query method findByEmali(String) fails to build.
The application reports a customerService bean creation error,
yet the cause chain contains an error on property emali of Customer.
```

Record at least:

- The failing operation or initialization step.
- The repository, method, and domain type involved.
- Timing: bootstrap, first call, query, mapping, flush, or commit.
- The outer exception type and relevant inner cause.
- Runtime, Spring Data, store module, driver, and datastore versions.
- Data, configuration, or operation sequence needed to trigger the error.

Do not immediately change dependencies, wipe data, and rewrite queries in the same pass. When multiple variables change at once, it becomes hard to tell what fixed the error versus what merely hid it.

### 1.1. Preserve the error signature, do not lock onto every character

When minimizing, messages may change bean names or line numbers. What must stay constant is the meaningful symptom: the same method, the same kind of invalid condition, and the same detection stage.

A new connection error appearing in place of a query parsing error is not proof that you reproduced the old error in a smaller configuration.

## 2. Sketch the path through the infrastructure

A typical imperative execution path may include:

```text
Controller or adapter
        |
        v
Service and transaction proxy
        |
        v
Repository proxy
        |
        +-- Query method
        +-- Custom fragment
        +-- Base CRUD or repository aspect
        |
        v
Store module and mapping
        |
        v
Data access provider or template
        |
        v
Driver -> datastore
```

Initialization errors can occur before any request or business data arrives. Reactive errors may surface only when the publisher is subscribed to. Therefore, the diagram above is a reasoning aid, not a promise that every error traverses all boxes along the same stack.

### 2.1. The layer detecting an error is not always the layer to fix

Spring Data's parser detects a nonexistent property, yet the place to fix may be the method name on the repository. The database detects a unique constraint violation, yet the business root cause may be a duplicate request or missing constraint in request-handling design.

Conversely, not every failure inside a library is caused by application code. To distinguish them, you need a reproduction preserving the right contract and version set rather than judging solely from the top frame's package.

## 3. Read stack trace structure

A Java exception can contain a message, stack frames, a cause, and suppressed exceptions. They serve distinct roles, documented in [Java's Throwable API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Throwable.html).

| Component | Diagnostic meaning |
| --- | --- |
| Outermost exception | What the final calling layer observed |
| Message | Bean name, method, property, error code, or other context |
| `at` lines | Execution location when the throwable's stack was captured |
| `Caused by` | Causal link preserved by the wrapper layer |
| `Suppressed` | Additional exceptions or info not promoted as the primary failure |
| `... N more` | Shared frames elided for brevity, not N hidden errors |

### 3.1. Read in two passes

**Pass one: outside in.** Identify the impact at the outer layer, follow `Caused by` links, and note relevant names. Do not stop at `BeanCreationException` or a similar wrapper if a more specific cause sits beneath it.

**Pass two: from the relevant cause back out to application code.** Locate the declaration or call that fed the data and configuration onto that failing path. Identify one verifiable change.

An application frame close to the library helps pinpoint the entry point, yet does not by itself prove that line is buggy. It may simply be calling a valid API where infrastructure detected bad data underneath.

### 3.2. Do not grab only the last line of the log

Throwables form a tree with `Suppressed` and `Caused by` branches, not always a single linear column. The last line of text might be resource cleanup info, a shared frame, or a secondary branch.

The deepest cause might also reveal only the technical symptom without explaining the business decision that led to it. Read the messages and context across the entire relevant chain.

## 4. Example: service creation error masking a derived query error

This is a **condensed illustrative** chain, not a stack trace captured from a live run in this lesson:

```text
UnsatisfiedDependencyException: could not create customerService
  Caused by: BeanCreationException: could not create customerRepository
    Caused by: QueryCreationException: could not create query for findByEmali
      Caused by: PropertyReferenceException: invalid property emali of Customer
```

It can be read as:

1. The service could not be created because its repository dependency failed.
2. The repository failed while the infrastructure created a query method.
3. The parser could not find the property expressed in the method.
4. Cross-check `findByEmali` against the real domain type rather than only editing service injection.

Suppose the domain has property `email`:

```java
public class Customer {

    private String email;

    public String getEmail() {
        return email;
    }
}
```

Faulty declaration:

```java
Optional<Customer> findByEmali(String email);
```

Correct intent:

```java
Optional<Customer> findByEmail(String email);
```

Derived queries parse domain properties according to the query lookup mechanism and corresponding store. Property naming and path rules are described in [Spring Data Commons defining query methods](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html).

### 4.1. Cross-check Java properties against storage column names

If JPA mapping uses:

```java
@Column(name = "email_address")
private String email;
```

the domain property is still `email`. Do not rename the method based purely on the SQL column and assume the parser understands the same thing. Clarify whether you are writing a property-based derived method or a schema-based native query.

### 4.2. The same exception type can point to a different investigation path

If the method is `searchByCriteria(CustomerCriteria)` and the original intent was to use a custom fragment, a missing `criteria` property can signal that the fragment was not composed, causing the method to enter query lookup unexpectedly.

Before renaming a method or adding fields, establish whether the method was meant to be a derived query, a declared query, or a custom fragment. Do not apply a single recipe to every occurrence of the same exception class.

## 5. Build a minimal reproduction that still triggers the right error

**Minimal** means stripping away parts unnecessary to reproduce the symptom, not stripping away relevant infrastructure and producing a different, smaller error.

A minimization loop:

```text
Have a repeatable failing case
        |
        v
Hypothesize one unnecessary factor
        |
        v
Remove or simplify only that factor
        |
        v
Re-run the same trigger step
        |
        +-- Same error persists -> keep the reduced version
        |
        +-- Error disappears or changes -> restore and test another factor
```

### 5.1. What to keep by error category

| Error category | Components usually required |
| --- | --- |
| Query name parsing | Method, domain properties, parameter types, and required parser or store |
| Generic repository | Interface inheritance chain and metadata of the final repository |
| Fragment discovery | Interface, implementation, package, postfix, and registration configuration |
| Entity or DTO mapping | Relevant attributes, constructors, and query shape |
| Transaction or commit | Proxy, manager, propagation, and transaction completion timing |
| Driver or database | Real store or compatible reproduction environment, schema, and data types |
| Concurrency | At least the work units and synchronization order required |
| Reactive | Pipeline, subscription, context, and operators affecting failure |

A controller can usually be dropped from a repository-parsing reproduction, yet you must not drop the service proxy if investigating self-invocation preventing a transaction from opening.

A substitute database may make a test harness easier to stand up, yet is unsuitable if the bug depends on `UUID` types, collation, isolation, or dialect-specific syntax from the original database.

### 5.2. Smallest fixture sufficient to prove the condition

- A property error during query creation may need zero business records.
- A single-result error with multiple rows needs at least two matching records.
- A uniqueness error needs data or operations that cause an actual conflict.
- A pagination error may need equal sort values to expose a missing tie-breaker key.
- A tenant isolation error needs at least one in-scope record and one out-of-scope control record.

Do not load an entire large dataset when two records already express the condition. At the same time, do not reduce to one record and erase the very cardinality bug under investigation.

## 6. Narrow the hypothesis with a parser test

For the `emali` typo example, you can test property parsing in isolation without starting JPA or a database:

```java
import org.junit.jupiter.api.Test;
import org.springframework.data.mapping.PropertyReferenceException;
import org.springframework.data.repository.query.parser.PartTree;

import static org.junit.jupiter.api.Assertions.*;

class CustomerQueryParsingTest {

    @Test
    void misspelledPropertyCannotBeParsed() {
        assertThrows(PropertyReferenceException.class, () ->
                new PartTree("findByEmali", Customer.class));
    }

    @Test
    void existingPropertyCanBeParsed() {
        assertDoesNotThrow(() ->
                new PartTree("findByEmail", Customer.class));
    }

    static class Customer {
        private String email;

        public String getEmail() {
            return email;
        }
    }
}
```

This test supports the property-parsing error hypothesis in the example. It does not prove the real repository used the right domain, that a fragment was composed, or that a specific database supports the full query.

After verifying the narrow check, return to the real repository initialization or invocation path to confirm the original bug is resolved. If the production repository uses a `Customer` from a different package, testing with the simple inner `Customer` class above will not catch that wrong import.

### 6.1. From a narrow check to an integration reproduction

An integration reproduction might keep only:

```text
One test configuration for the active store
One domain type with relevant attributes
One repository containing the failing method
One context startup or method call triggering the error
Minimal data if the error depends on data
```

For a repository creation error, the observed event may be startup failure; there does not have to be a test method whose body runs to completion. For lazy bootstrap, include the usage call to reach actual initialization.

Do not treat mocking a repository to return expected values as reproducing a real repository query-creation failure.

## 7. Pinpoint exactly when a persistence error surfaces

A write operation can have distinct milestones:

```text
save
    -> perform or schedule persistence operation
flush
    -> synchronize changes via provider mechanism
commit
    -> complete transaction and check remaining constraints
```

This model must be cross-checked per store; not every module has an explicit flush API like JPA.

### 7.1. Why a `catch` around `save` can miss a commit error?

If a transaction proxy manages the boundary around a service method, commit can happen after the method body has returned normally. In that case, a `try/catch` inside the method body around `save` does not enclose the outer commit step.

When reproducing an error that occurs only at commit, transaction completion must fall inside the test's observation scope. A test that rolls back by default may never pass through the failing stage.

### 7.2. Flush exposes some errors, but does not replace commit

In JPA, adding an intentional `flush` can help confirm constraint errors occurring during synchronization. However, a successful flush does not prove commit will succeed, and data can still roll back after flushing.

Do not add `flush` to every repository as a general fix. Use it to test a hypothesis about execution timing, then choose the appropriate business boundary.

### 7.3. Errors reported after commit require checking the final state

Post-commit callbacks or tasks can fail even after the write transaction has completed. The caller receiving an exception does not always mean all changes rolled back.

If you need to know the final state, re-read using an appropriate observation unit after the prior transaction ends, and determine whether any independent transaction or external resource participated.

## 8. Preserve causes and cross-referenceable details

A properly written wrapper exception should preserve the original throwable:

```java
public class CustomerLookupException extends RuntimeException {

    public CustomerLookupException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

When translating error semantics at an application boundary, use that constructor rather than building a new exception solely from `ex.getMessage()`.

### 8.1. Log with the real throwable

Example using an SLF4J-style logging API:

```java
log.error("Customer lookup failed; requestId={} method={}",
        requestId, "findByEmail", exception);
```

Passing the throwable as the last argument preserves the stack trace and cause under the logging framework. Logging only `exception.getMessage()` usually loses the details needed to trace across infrastructure layers.

Keep enough context to correlate events: request ID, repository or method, stage, and relevant input shape. When exact production data is unnecessary for reproduction, use substitute fixtures while keeping the relevant types, null states, lengths, or duplicates.

### 8.2. Avoid logging the same error at every layer

If every layer logs and rethrows the same exception, a single failure can produce multiple stack traces looking like separate incidents. Pick an appropriate logging boundary, preserve `cause` when wrapping exceptions, and correlate events with context.

Do not turn every failure into a "data not found" string. Absent results, mapping errors, and connection errors are distinct phenomena requiring distinct handling contracts.

### 8.3. `cause` does not replace all other sources of information

Beyond the exception chain, you may need the query, parameter types, driver error codes, or constraint names. These details help separate data errors, mapping errors, and infrastructure failures.

A helper returning only the deepest root cause does not replace keeping the full throwable. It can discard bean or method context held by outer wrappers, as well as important `Suppressed` branches.

## 9. Read reactive errors by assembly and execution

In reactive code, where a pipeline is built and where it runs can differ. The stack at subscription time often contains many operator or driver frames without pointing to the application code that assembled the failing path.

You can add meaningful checkpoints:

```java
Mono<Customer> result = reactiveRepository.findByEmail(email)
        .checkpoint("customer lookup: findByEmail");
```

This snippet assumes the reactive repository returns `Mono<Customer>` and the store supports the method. A checkpoint is an observation marker; it does not fix queries, open transactions, or trigger subscription by itself.

[Debugging Reactor](https://projectreactor.io/docs/core/release/reference/debugging.html) explains assembly tracebacks, suppressed info, and checkpoints. Global stack-capture modes carry their own overhead; choose instrumentation matching your diagnostic goal rather than turning on every heavy mode by default.

### 9.1. Do not reproduce lazy errors merely by creating a publisher

A reactive test must subscribe and observe terminal or error signals, such as with an appropriate reactive test utility. Asserting only that the publisher is non-null does not execute the data work.

Do not call `.subscribe()` and assert immediately on the next line, because the error may emit after the test has already passed the assertion. Let the test tool await and verify the exact signal.

### 9.2. Do not blame thread names

An error executing on another driver thread does not by itself prove transactions or context were lost. For reactive transactions, inspect the pipeline, Reactor `Context`, and the actual data-access components involved.

When minimizing, preserve operators that can alter error shapes or lifecycles such as `retry`, `timeout`, `take`, `single`, and separate subscription branches if relevant to the symptom.

### 9.3. `Suppressed` can hold useful assembly clues

In Reactor tracebacks, `Suppressed` can contain the assembly trace or observation site, not merely a resource-closing error. Read the branch names and contents before deciding to omit them from diagnostics.

## 10. Classify by stage to avoid fixing the wrong layer

| Stage or symptom | Usually appropriate investigation direction |
| --- | --- |
| Building repository metadata | Domain, ID generics, base interfaces, and `NoRepositoryBean` |
| Binding repository to store | Module factory, discovery scope, and mapping annotations |
| Query creation | Property names, lookup strategy, declared queries, and custom fragments |
| Parameter binding or method call | ID type, parameter types, nulls, and actual overload invoked |
| Result mapping | DTO constructor, aliases, column types, nulls, and projections |
| Driver execution | Actual query, schema, connection, and datastore errors |
| Flush or commit | Constraints, versions, transaction manager, and transaction state |
| Single result expected, multiple rows returned | Query cardinality and fixture data |
| Reactive fails only on subscribe | Pipeline, terminal signal, context, and assembly site |
| Post-commit or asynchronous | Callbacks, outbox, background tasks, and persisted state |

This table guides investigation rather than mapping exception names one-to-one to root causes. For example, a mapping error can be wrapped in a bean creation error or execution error depending on when the framework detects it.

## 11. Verify hypotheses with one targeted change

Every edit should tie to a prediction:

```text
Hypothesis:
    The method uses nonexistent property emali.

Change:
    Change to email while keeping everything else relevant unchanged.

Prediction:
    PropertyReferenceException during query creation disappears.
    The real repository initializes and the query finds the right fixture.
```

If the error shifts to wrong cardinality because data contains two identical emails, that is the next step to explain. Do not treat a new error class as the same already-proven cause.

### 11.1. After fixing, verify successful behavior too

A check verifying only that no exception occurred can miss a query being skipped or a bean dropped from discovery. Add contract observations: right records, right post-commit state, or right fragment invoked.

For example, excluding a repository from scanning stops the startup parse error yet leaves the application without the needed bean; that is not a successful fix for the same requirement.

### 11.2. Keep regression tests in the right scope

If the bug is generic structure, a small metadata check keeps the lesson at the right layer. If the bug depends on the database or commit, keep an integration test preserving those conditions.

Do not pull the entire application into every test just to feel "real enough," and do not use a pure Java unit test to claim you verified a store-specific feature.

## 12. A reproduction report others can use

A concise report with full context might include:

```text
Goal:
    Repository needs to find customers by email.

Expected:
    Context initializes; method queries by email property.

Actual:
    Repository creation fails; relevant cause is property error on emali.

Trigger step:
    Initialize store configuration containing that exact repository.

Minimal components:
    Customer domain with email, repository with findByEmali,
    store configuration, and reproducing version set.

Required data:
    No business records needed to surface this parse error.

Excluded:
    Controllers and background tasks do not affect the symptom in the reduced case.

Evidence:
    Full relevant cause chain, repository method, and real domain.

Attempted change:
    Rename emali to email; re-verify initialization and query results.
```

For another error, fill in details matching that symptom rather than reusing a template and omitting essential transactions, data, or operators.

An effective diagnostic workflow maintains three links: which operation triggered the failure, which infrastructure layer detected it, and which configuration or data produced that condition. Stack traces help traverse the layers; minimal reproductions verify reasoning. When both reinforce each other, repository fixes become evidence-driven and far less reliant on guesswork.
