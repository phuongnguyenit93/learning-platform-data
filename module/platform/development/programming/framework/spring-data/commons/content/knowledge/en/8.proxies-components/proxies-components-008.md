# Reading Stack Traces to Identify the Stage Handling a Repository Call

A data-access error can pass through the repository proxy, interceptors, query mechanism, implementation, provider, driver, and transaction manager. Thus, a long stack trace does not mean every layer appearing in it has a bug.

The goal when reading a trace is to determine **which operation was executing, at which stage the error was detected, and what evidence points to the root cause to inspect**. Framework class names are landmarks along the call path, not an automatic conclusion about where code needs to change.

In the **Proxies and Components** chapter of the `SPRING_DATA_COMMONS` module, this lesson teaches you how to read traces according to Spring Data's shared roles and connect them to each store's behavior.

## 1. Two Directions to Read a Stack Trace

For a typical synchronous Java exception, the trace records stack frames at the moment the throwable is created. Frames near the top are closer to where the exception was recorded; frames further down show the calls leading there.

There are two complementary ways to read it:

| Goal | How to read |
| --- | --- |
| Identify the exception and root cause | Read the outermost message, then follow each `Caused by` section |
| Understand the application call path | Locate application frames, then follow related frames toward the failure site |

Conceptual example:

```text
DataAccessException: data access operation failed
    at Spring exception translation class
    ...
    at CustomerService.search(...)
Caused by: provider exception
    at provider execution frames
    ...
Caused by: driver exception
    at store communication frames
    ...
```

This is an illustrative diagram, not a concrete log output.

### 1.1. Understanding Java's Trace Markers

| Element | Meaning when reading |
| --- | --- |
| `Caused by` | A throwable retained as the cause of another throwable |
| `Suppressed` | An accompanying exception retained, such as during resource closing |
| `... N more` | A trailing segment of shared frames elided in the trace printout |
| `Unknown Source` or missing line numbers | Corresponding source metadata is unavailable for display |
| Reflection/proxy frames | Indirect invocation mechanism, not proof of a bug in reflection/proxy |

A Throwable can have both a cause and suppressed exceptions. A suppressed exception is not by default the deepest root cause of the primary failure. [Java SE 17 — Throwable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html)

In the examples in this lesson, a standalone `...` marks sections intentionally omitted by the author. That differs from the exact meaning of `... N more` printed by Java.

### 1.2. Do Not Read Only the Last Line

The deepest cause often holds crucial facts, yet it may not contain the full context. Still keep track of the operation, outer exception, and application frames.

An earlier error may have been caught or logged only in another log entry. For example, an exception reporting rollback-only at commit time can be the consequence of an earlier error not fully captured in the current trace.

## 2. Map of Repository Stages

Distinguish at least two flows: creating the repository and handling calls after the repository is created.

```mermaid
flowchart TD
    A["Eager or deferred repository initialization"] --> B["Read metadata, compose components, prepare queries"]
    B --> C["Create repository proxy"]
    C --> D["Application invokes repository method"]
    D --> E["Proxy and applicable advice"]
    E --> F["Query execution or implementation/default method"]
    F --> G["Store API, provider, or driver"]
    G --> H["Process and map results"]
    H --> I["Complete transaction at boundary"]
```

The diagram shows high-level responsibilities. An operation can fail before reaching the store or when the transaction ends. Some work happens early at bootstrap, while some is deferred until first use.

### Quick Identification Table

| Common frame group | Stage to consider |
| --- | --- |
| `RepositoryFactoryBeanSupport`, `RepositoryFactorySupport.getRepository` | Repository creation or initialization |
| `QueryExecutorMethodInterceptor.lookupQuery` | Preparing query for the method |
| `PropertyPath`, `PartTree`, `PartTreeJpaQuery.<init>` | Parsing method name and properties for a derived query |
| `JdkDynamicAopProxy`, `ReflectiveMethodInvocation` | Passing through proxy/advice |
| `QueryExecutorMethodInterceptor.doInvoke` | Routing or executing the query branch |
| `ImplementationMethodExecutionInterceptor`, `RepositoryComposition` | Invoking base implementation or fragment |
| `SimpleJpaRepository`, `SimpleMongoRepository` | Corresponding module repository implementation |
| `EntityManager`, `MongoTemplate`, driver | Concrete store access path |
| Converters, entity instantiators, projection processing | Transforming data into result shape |
| `JpaTransactionManager.doCommit` or corresponding manager | Completing transaction |

Internal class names may change across versions. This lesson uses several names from Spring Data 3.5.0 source code as illustrative landmarks; when reading real errors, verify against your project's dependency versions.

## 3. Recognizing Proxies Without Blaming the Proxy

A trace may contain:

```text
at org.springframework.aop.framework.ReflectiveMethodInvocation.proceed(...)
at org.springframework.aop.framework.JdkDynamicAopProxy.invoke(...)
at jdk.proxyN.$ProxyX.findByEmail(...)
at com.example.customer.CustomerService.search(...)
```

`jdk.proxyN.$ProxyX` is a placeholder name in the example. Actual runtime names are not fixed.

These frames show the call passed through a proxy and an interceptor chain. They do not yet indicate a bad query, a broken connection, or a factory selecting the wrong store.

Spring AOP uses proxies to apply advice before forwarding to the target. Self-invocation on the target has different semantics from calls going through the proxy. [Spring Framework — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/7.0/core/aop/proxying.html)

### 3.1. One Trace Can Contain Multiple Proxies

A service may have a transaction proxy, the repository has its own proxy, and another dependency has its own advice.

Seeing `proceed` appear multiple times is normal in this model. Do not treat the sheer count of proxy frames as proof of recursion.

To suspect a loop, look for structured repetition of application and repository methods, especially when a custom method calls back into the exact same method on the same proxy.

### 3.2. Proxy Names Do Not Confirm the Store

JPA and MongoDB can both use Spring's proxy mechanisms. A `$Proxy...` name does not distinguish between them.

Frames like `SimpleJpaRepository` or `MongoTemplate` give stronger evidence of the execution path under observation. Even then, module class names alone cannot pinpoint the exact database, schema, or collection when the configuration holds multiple resources.

### 3.3. Framework Frames Are Waypoints

When an error originates from an invalid argument, the top frame may sit inside a framework validation class. What needs fixing may be where the application constructs and passes that argument.

Connect the validation frame to the method contract and the application frame that called it.

## 4. Example 1: Error While Preparing a Derived Query

Suppose domain `Customer` has a `Long` ID and a `String` property `email`. The repository has a typo in the property name:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {

    List<Customer> findByEamil(String email);
}
```

Java compiles this method name, yet domain metadata has no property `eamil` to build the intended query.

Abbreviated illustrative trace:

```text
BeanCreationException: could not create customerRepository
    ...
Caused by: QueryCreationException: could not create query for findByEamil
    at QueryExecutorMethodInterceptor.lookupQuery(...)
    at QueryExecutorMethodInterceptor.mapMethodsToQuery(...)
    at QueryExecutorMethodInterceptor.<init>(...)
    at RepositoryFactorySupport.getRepository(...)
    ...
Caused by: PropertyReferenceException: could not find eamil on Customer
    at PropertyPath.<init>(...)
    at PropertyPath.from(...)
    ...
    at PartTree.<init>(...)
    at PartTreeJpaQuery.<init>(...)
    ...
```

Messages have been paraphrased and class names shortened to focus on structure.

### How to Read It

1. The outer exception indicates the repository bean could not be created.
2. `lookupQuery` and `mapMethodsToQuery` point to query preparation.
3. `PropertyPath` alongside `PartTree` points to property parsing from the method name.
4. `eamil` and `Customer` identify what to cross-check.
5. The next step is verifying the property name and the method's intent.

In Commons 3.5.0 source, `QueryExecutorMethodInterceptor` prepares query methods and invokes the query lookup strategy; errors at this step can be wrapped as `QueryCreationException`. [QueryExecutorMethodInterceptor 3.5.0](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/repository/core/support/QueryExecutorMethodInterceptor.java)

`PartTreeJpaQuery` is a JPA landmark for building a query from the parsed method tree. [PartTreeJpaQuery 3.5.0](https://github.com/spring-projects/spring-data-jpa/blob/3.5.0/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/query/PartTreeJpaQuery.java)

### Limits of the Conclusion

This trace does not prove the database received a query or that a connection succeeded. It can fail purely while preparing the query structure.

Do not try to fix this error by creating an index or changing connection pools before checking the property name.

If the method was originally intended as a custom fragment, check whether the implementation was composed. An undiscovered fragment can cause the method to be processed along an unintended branch.

### Eager Bootstrap vs. Deferred Initialization

The same error can appear at application startup or on first use if the repository initializes lazily.

Therefore, when the user sees the exception and which internal stage caused the error are two distinct pieces of information to align.

## 5. Example 2: Query Reached the JPA Execution Path

With a repository having a valid method:

```java
List<Customer> findByEmail(String email);
```

the application can hit an error at query runtime, such as a schema mismatch with mapping or a native query referencing a nonexistent object.

Illustrative trace:

```text
InvalidDataAccessResourceUsageException: query execution error
    at ...JPA/Spring exception translation class...
    ...
Caused by: SQLGrammarException: store could not process statement
    ...
    at AbstractJpaQuery.execute(...)
    ...
    at QueryExecutorMethodInterceptor.doInvoke(...)
    at QueryExecutorMethodInterceptor.invoke(...)
    ...
    at jdk.proxyN.$ProxyX.findByEmail(...)
    at com.example.customer.CustomerService.search(...)
Caused by: SQLException: referenced storage object does not exist
    at ...driver...
    ...
```

Exact exception types depend on the provider and driver. An error whose name mentions SQL grammar still requires reading the detailed message, error code, and database facts.

### How to Read It

| Landmark | What can be inferred |
| --- | --- |
| `CustomerService.search` | Application call site invoking the operation |
| `QueryExecutorMethodInterceptor.doInvoke` | Call passed through the query method mechanism |
| `AbstractJpaQuery.execute` | Executing a repository query via JPA |
| Provider/driver exception in cause chain | Facts available to inspect storage-layer behavior |

`AbstractJpaQuery` fulfills the JPA query role and handles results in its corresponding execution path. [AbstractJpaQuery 3.5.0](https://github.com/spring-projects/spring-data-jpa/blob/3.5.0/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/query/AbstractJpaQuery.java)

### Not Every Query Has to Pass Through `SimpleJpaRepository`

A derived query or declared query has its own execution path. Not seeing `SimpleJpaRepository.findByEmail` is normal, because the base implementation does not need a Java method matching every application query name.

Conversely, `QueryExecutorMethodInterceptor` can also appear while forwarding a call that it does not itself execute as a query. Read the method and subsequent frames rather than jumping to conclusions from the interceptor name alone.

### Content Query and Count Query

A call returning `Page` can trigger both a content query and a count query. If reading content succeeded yet counting failed, the error still originates from that same application repository call.

Frames related to paged execution are a clue; to tell for certain which query failed, check SQL/query logs or store-specific diagnostic output.

## 6. Example 3: Method Is Routing to a Custom Fragment

Suppose the repository exposes `countActiveCustomers()` through an application-written fragment. The implementation fails in configuration validation logic.

Illustrative trace:

```text
IllegalStateException: missing statistics configuration
    at com.example.customer.CustomerStatisticsImpl.countActiveCustomers(...)
    ...method invocation frames...
    at RepositoryComposition$RepositoryFragments.invoke(...)
    at RepositoryComposition.invoke(...)
    at RepositoryFactorySupport$ImplementationMethodExecutionInterceptor.invoke(...)
    ...
    at jdk.proxyN.$ProxyX.countActiveCustomers(...)
    at com.example.customer.CustomerReportService.createReport(...)
```

### How to Read It

- An application implementation frame sits right next to where the exception arose.
- `RepositoryComposition` shows the call was routed across implementation parts.
- `ImplementationMethodExecutionInterceptor` is the proxy's implementation invocation path.
- The current error message describes application configuration, not a query or database error.

In the Commons 3.5.0 factory, the implementation-execution interceptor delegates the call to composition; composition selects the matching fragment to invoke. [RepositoryFactorySupport 3.5.0](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/repository/core/support/RepositoryFactorySupport.java), [RepositoryComposition 3.5.0](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/repository/core/support/RepositoryComposition.java)

### If the Stack Repeats the Same Custom Method

An implementation might accidentally call back into the very repository method it is handling. In that case, the chain of application, proxy, and composition frames can repeat many times.

Inspect delegation and fragment dependencies. Do not interpret every repeated `RepositoryComposition` frame in a trace as a bug in composition; valid nested calls can also produce similar framework segments.

### If Only Base CRUD Frames Appear

A `save` or `findById` call can route to a base implementation such as `SimpleJpaRepository`. Verify the invoked signature and whether a custom fragment overrides it.

Do not assume a method carrying a CRUD name always runs through the default implementation if the application customized it.

## 7. Default Methods and Reflection Frames

A repository can have a Java method body on the interface:

```java
default boolean hasActiveCustomers() {
    return countActiveCustomers() > 0;
}
```

An error in the delegated method can pass through the default method and its corresponding interceptor. In Commons, `DefaultMethodInvokingMethodInterceptor` participates in invoking default methods on compatible proxies. [DefaultMethodInvokingMethodInterceptor 3.5.0](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/projection/DefaultMethodInvokingMethodInterceptor.java)

### Distinguishing Related Layers

| Frame | Role to inspect |
| --- | --- |
| `DefaultMethodInvokingMethodInterceptor` | Supporting invocation of a method with a default body |
| `java.lang.reflect.Method.invoke` or equivalent reflection frame | Method invoked indirectly |
| `MethodHandle` frames | Method invocation mechanism at the JVM/framework layer |
| Application or implementation method higher up | Where to look for the actual behavior leading to the error |

Reflection frames do not replace the cause inside the target method. When a wrapper such as `InvocationTargetException` appears, inspect the retained cause or target exception.

Some framework layers unwrap exceptions before rethrowing. Therefore, not every error passing through reflection must show the exact same wrapper class in the final trace.

## 8. Result Mapping Can Fail After the Query Has Already Run

A data-read error is not always caused by the database rejecting a statement. The query may have returned data, yet the step converting it into domain objects or projections failed.

Landmarks you might see:

| Landmark | Next question |
| --- | --- |
| `MappingMongoConverter.read` | Do the document and Java type match the mapping? |
| Entity instantiator or domain constructor | Did the chosen constructor receive valid values? |
| Projection/result processing | Does the method's result type match the returned data? |
| Converter or conversion service | Can the source value be converted to the target type? |
| Application DTO constructor | Did validation logic inside the constructor throw an exception? |

For instance, a DTO may reject a missing required field on its own. If the trace shows the DTO constructor throwing during result materialization, check both the data and the DTO contract.

### Boundaries to Keep in Mind

- Seeing a converter frame does not mean the query has invalid syntax.
- Receiving results from the store does not mean the query returned the right business data.
- JPA delegates much entity materialization work to the provider; modules with their own mapping may show different classes in the trace.
- Do not use a single exception name to infer the entire state of the data.

To verify, compare the repository return type, mapping, sample data, and the specific operation undergoing conversion.

## 9. Example 4: Error Appearing at Flush or Commit

Consider a service with a transaction boundary:

```java
@Transactional
public Customer createCustomer(String email) {
    return customers.save(new Customer(email));
}
```

Assume `Customer`'s constructor and mapping fit the example, transactions apply via proxy, and `save` joins that transaction.

Data may violate a constraint only when the provider flushes changes or commits. The frame outline might contain:

```text
...exception with cause related to commit error...
    at JpaTransactionManager.doCommit(...)
    at AbstractPlatformTransactionManager.processCommit(...)
    at AbstractPlatformTransactionManager.commit(...)
    at TransactionAspectSupport.commitTransactionAfterReturning(...)
    at TransactionAspectSupport.invokeWithinTransaction(...)
    at TransactionInterceptor.invoke(...)
    ...
    at ...proxy of service.createCustomer(...)
    at com.example.customer.ImportRunner.run(...)
Caused by: ...provider or store exception...
    ...
```

This is an outline of roles, not a fixed outer exception prescribed for every commit failure.

### 9.1. The Service Body May Have Already Returned

When transaction advice commits after the target method returns, the frame for `createCustomer`'s body might no longer appear on the stack when the commit error is recorded.

That does not prove `save` was never called. Connect the commit site with the operation and transaction that produced the pending changes.

`JpaTransactionManager` manages transactions for a JPA `EntityManagerFactory`, so its frames are evidence of the JPA transaction boundary being processed. [JpaTransactionManager API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/jpa/JpaTransactionManager.html)

### 9.2. Flush and Commit Differ

Flush synchronizes persistence context changes down to the database; commit completes the transaction via the corresponding infrastructure.

An error can appear at an early flush or at commit. Even after a successful flush, the transaction is not guaranteed to complete successfully.

An error trace for a write does not always contain `SimpleJpaRepository.save`. For late-detected errors, the `save` call site may have already left the current synchronous call stack.

### 9.3. TransactionInterceptor Does Not Prove Everything About the Transaction

This frame shows the call passed through transaction advice. To verify which manager, which resource, or which transaction was joined, check the corresponding configuration and diagnostic details.

Missing an expected frame is also insufficient to conclude there is no transaction: the trace may be abbreviated, the operation may participate in an outer transaction, or it may use another management model.

### 9.4. UnexpectedRollbackException Requires Reading Earlier Context

If a transaction was marked rollback-only, the caller may receive an exception when attempting to commit. The original error may have been caught and logged in an earlier log entry, no longer appearing completely in the final cause chain.

Search logs sharing the same request/job/transaction context and check exception catch blocks. Do not treat the outer commit exception as always being the initial root cause of the incident.

## 10. Exception Translation Explains the Outer Wrapper

Spring has the `DataAccessException` hierarchy to express data-access error categories in a shared way. A provider error can be converted into a Spring exception when appropriate integration is active.

`PersistenceExceptionTranslationInterceptor` is an interceptor that translates runtime exceptions through a translator when applicable conditions are met. [PersistenceExceptionTranslationInterceptor API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/support/PersistenceExceptionTranslationInterceptor.html)

### Reading Both Layers of Information

| Information | Purpose |
| --- | --- |
| Outer Spring exception | Identifies error category in the application contract |
| Provider/driver cause | Finds specific error code, constraint, query, or store status |

For example, `DataIntegrityViolationException` points to a data integrity violation. To know whether it is a unique key, foreign key, nullability, or another case, read the cause and store details.

A translator frame is usually where the shared exception is created. It is not by itself where bad data was produced.

### Do Not Assume Every Exception Is Translated

Business validation errors in a custom fragment, programming bugs, or exceptions outside the configured mechanism can emerge un-translated.

Do not add broad catch blocks just to turn every error into "data not found". Valid empty results and failed operations must remain distinguishable at the calling layer.

## 11. Adjusting Your Reading by Store and Execution Model

### 11.1. JPA

Names such as `SimpleJpaRepository`, `AbstractJpaQuery`, `EntityManager`, provider classes, and the JDBC driver help isolate the JPA path.

Distinguish query creation, query execution, result materialization, flush, and commit. An error deep in the JDBC driver does not mean the repository interface must change; a property parsing error also does not show JDBC was ever used.

### 11.2. MongoDB and Modules with Dedicated Templates/Mapping

Frames such as `SimpleMongoRepository`, `MongoTemplate`, mapping converters, and the MongoDB driver indicate corresponding responsibilities.

Do not look for `JpaTransactionManager` or SQL exceptions in every MongoDB repository failure. Transactions, mapping, and error codes must be interpreted for the running technology.

An exception from Spring Data's shared hierarchy can still carry a cause specific to an individual store.

### 11.3. Reactive and Asynchronous

In reactive flows, the stack at error time may reflect the thread processing signals rather than the full Java call path that assembled the pipeline.

A repository method returning a publisher does not mean the storage operation has finished. Distinguish assembly, subscription, and execution.

Reactor provides traceback and checkpoint mechanisms to add context. You can place a meaningful checkpoint near the operation to trace:

```java
return reactiveRepository.findByActiveTrue()
        .checkpoint("customer-find-active");
```

This is an illustrative pipeline snippet assuming the reactive repository has that method. Checkpoints aid trace reading; they do not create transactions or fix queries. [Reactor — Debugging Reactor](https://projectreactor.io/docs/core/release/reference/debugging.html)

When seeing suppressed assembly information, read it according to Reactor's traceback role. Do not treat every suppressed exception as the primary root cause.

## 12. A Repeatable Trace-Reading Procedure

### Step 1: Preserve the Operation and Context

Record the repository/method, timing of the error, related request or job, module/provider versions, and active profile.

For the same method, a query-creation error at bootstrap and a runtime query error have different handling paths.

### Step 2: Read the Outermost Exception

Identify whether the application sees a bean creation error, data-access error, transaction error, or business error.

Do not stop at the outer layer, yet do not discard the operation context the outer layer provides.

### Step 3: Follow the Cause Chain

Read each cause message and identify which class adds context. Watch for suppressed exceptions and elided common frames.

Keep the full trace during initial data collection before creating an abbreviated excerpt for analysis.

### Step 4: Locate Application Frames Near the Error

Look for relevant application service, custom implementation, converter, or DTO classes.

An application frame near the exception can pinpoint where data was validated or constructed. An application frame on the caller side identifies which use case triggered the path.

### Step 5: Map Frames to Stages

Use the map: factory, query creation, proxy, query execution, composition, store, mapping, transaction.

You do not need to understand every reflection frame to know whether the error happened during property parsing or commit.

### Step 6: State a Hypothesis with Evidence

Example:

```text
Operation: CustomerRepository.findByEamil
Stage: derived query preparation
Evidence: QueryCreationException, PropertyReferenceException,
          PropertyPath and PartTreeJpaQuery constructor
Cross-check: Customer's email property and custom/query intent
Conclusion scope: not yet confirmed that query was sent to database
```

This is an illustrative diagnostic note, not measured output from a specific application context.

### Step 7: Pick a Small, Targeted Check

| Hypothesis | Next check |
| --- | --- |
| Wrong property in derived query | Compare method name against persistent properties |
| Custom fragment not composed | Check interface, implementation, discovery, and composition |
| Query executed against wrong schema | Check query, schema, and active resources |
| Cannot convert result | Check source data, return type, and converter/constructor |
| Constraint error at commit | Check changes in transaction and specific constraint |
| Rollback-only from earlier error | Search earlier logs with same context and exception catch blocks |
| Missing landmarks in reactive | Add appropriate pipeline/checkpoint context |

Each check should resolve one open question. Avoid changing mappings, queries, transactions, and dependency versions simultaneously without evidence linking them to the error.

## 13. Collecting Traces and Using the Debugger Effectively

### 13.1. Keep the Throwable When Logging

Logging only `exception.getMessage()` discards most frame, cause, and suppressed exception details.

At an appropriate handling boundary, pass the full throwable to the logger per the logging API in use. Keep the operation name and correlation info needed to link logs before and after the failure.

Avoid logging the same exception at every layer and rethrowing, creating confusing duplicate logs of the same incident.

### 13.2. Match Source Code to Binaries Accurately

Line numbers and internal methods depend on versions. When an IDE attaches mismatched sources to runtime JARs, debugger locations can mislead you.

Verify resolved dependencies and actual provider/driver versions. Do not compare a project trace against source from a different branch and conclude the framework took the wrong path.

### 13.3. Place Breakpoints at the Suspected Stage

You can pick observation points in hands-on debugging:

| Point | Question to resolve |
| --- | --- |
| Service before repository call | What are the method and input values in Java types? |
| Custom implementation | Did the call reach the expected fragment? |
| Query lookup/creation | How was the method recognized and query built? |
| Repository query execution | Which query is running and what result type is expected? |
| Converter or DTO constructor | Which value failed conversion or was rejected? |
| Transaction completion | Did the exception appear at flush/commit or earlier? |

Do not put breakpoints on every proxy frame right away. Choosing frames by concrete question keeps diagnosis focused.

### 13.4. Verify Transactions by Behavior

With standard proxy models, calling a service method internally via `this` does not traverse the transaction proxy the way a call from another bean does.

If you suspect advice is not applying, inspect object provenance and call path, then test transaction/rollback behavior in a controlled scenario. Reading annotations in source code does not prove runtime effect. [Spring Framework — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)

Do not infer self-invocation solely from a missing frame name in an abbreviated trace.

## 14. Conclusions That Easily Outrun the Evidence

| Hasty claim | Better-grounded reading |
| --- | --- |
| "Lots of Spring frames, so it's a Spring bug" | Identify cause, operation, and relevant application frames |
| "Saw QueryExecutorMethodInterceptor, so the query reached the database" | Check whether it is in lookup/creation or runtime execution and inspect following frames |
| "No SimpleJpaRepository, so the repository isn't running" | Query methods or fragments can use different execution paths |
| "Error happened when calling save, so the write statement ran right there" | Distinguish save, flush, and commit |
| "TransactionInterceptor is present, so everything shares one proper store transaction" | Verify manager, resources, propagation, and actual boundaries |
| "No TransactionInterceptor seen, so there's definitely no transaction" | Check the full trace and transaction management model |
| "The deepest cause always explains the whole incident" | Keep operation, wrappers, and earlier logs when needed |
| "Converter appears in trace, so the database is corrupted" | Check mapping, data, and result type first |
| "Proxy name confirms the module" | Locate specific implementation/module and verify resources |
| "Reactive trace is the complete history of the Java method" | Consider assembly, subscription, error signals, and added tracebacks |

A stack trace is evidence of the execution path at the moment a throwable is recorded. It does not automatically provide the entire history of data changes, resources, or previously completed operations.

## 15. Trace-Reading Exercises

### Scenario A: PropertyReferenceException

The trace shows `QueryCreationException`, `PropertyPath`, and `PartTreeJpaQuery.<init>` for method `findByEamil`.

**Diagnosis:** derived query preparation stage. Verify the property name and whether the method was actually meant to be a custom fragment. There is no basis yet to conclude a query ran in the database.

### Scenario B: Custom Implementation Throws an Error

The trace shows `CustomerStatisticsImpl.countActiveCustomers` above `RepositoryComposition.invoke`.

**Diagnosis:** the method reached the custom implementation via composition. Start from the implementation's message and logic, then inspect the dependencies it uses.

### Scenario C: Converter/Constructor Fails

The query returned data, yet the trace enters a converter and a DTO constructor throws an exception.

**Diagnosis:** the result-shaping step is failing. Check actual data, return type, and constructor preconditions; do not only tweak query syntax.

### Scenario D: Exception at JpaTransactionManager.doCommit

A log at the end of the service body already printed, and then the caller receives a commit error.

**Diagnosis:** transaction completion can detect errors after the target method returns. Identify changes made within the transaction and the provider/store cause retained in the trace.

### Scenario E: rollback-only Missing the Original Cause

The final trace reports inability to commit because the transaction was marked rollback-only.

**Diagnosis:** search for the earlier error in the same context, especially where an exception was caught. The current commit trace may no longer hold the full initial root cause.

### Scenario F: Reactive with Many Operator Frames

The repository returns a publisher, the error occurs on a signal-processing thread, and frames of the service that built the pipeline are missing.

**Diagnosis:** read traceback/checkpoints and distinguish assembly from execution. Do not treat missing synchronous service frames as proof the service did not participate in building the flow.

When reading repository traces, connect the exception to the operation, the role of the frames, and the capabilities of the active store. A strong conclusion states the identified stage, supporting evidence, and the next check to narrow down the root cause.
