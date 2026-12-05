# Interceptors, Exception Translation, and Spring Integration Classes

A repository call can pass through several processing layers before reaching the store: proxy, interceptors, transaction mechanism, query or fragment dispatch, template, and driver. When an error occurs, the exception can also be translated into Spring's data-access exception hierarchy before returning to the application.

Spring Data Commons provides the shared repository infrastructure. Store integration modules and Spring Framework add the mechanisms needed for repositories to participate in the container, transactions, and error handling. Understanding these boundaries explains why the same method can return a result, fail at invocation time, or fail only when the transaction completes.

This lesson belongs to the **Proxies and Components** chapter and focuses on interceptors, exception translation, and commonly encountered Spring integration classes. Exact configuration details and advice ordering must be verified against the actual module, version, and repository initialization mode.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish interceptors wrapping a call from the implementation executing the method.
- Explain the `proceed` lifecycle, results, and exceptions across an interceptor chain.
- State the roles of `DataAccessException` and `PersistenceExceptionTranslator`.
- Distinguish proxy-based exception translation integration from translation inside templates.
- Determine the right place to handle errors raised on invocation, flush, commit, or publisher execution.
- Recognize the limits of `@Repository`, `@Transactional`, self-invocation, and retries.
- Choose meaningful tests for the execution paths your application actually uses.

## 2. Placing Each Component in Its Right Role

| Component | Primary role |
| --- | --- |
| Repository interface | Contract for methods, domain, ID, and result types |
| Repository factory | Builds execution infrastructure, composition, and proxies per module |
| Interceptor or advice | Handles before, after, or failure logic; may dispatch onward |
| Query executor, fragment, or base implementation | Executes the selected method |
| Template, provider, driver | Translates operations to a concrete data-access technology |
| Transaction manager | Coordinates transaction boundaries for configured resources |
| Exception translator | Converts recognized data-access errors to appropriate Spring exception types |

A conceptual flow:

```text
Service or caller
        |
        v
Repository proxy
        |
        v
Configured interceptors/advice
        |
        v
Method dispatch
        +-- query method
        +-- custom fragment
        +-- base implementation
        |
        v
Template / provider / driver / store
```

The diagram shows responsibility layers only. It does not dictate a single advice order across all versions or modules. An application may also add proxy layers at the service tier or external advisors outside the repository proxy.

## 3. An Interceptor Is a Point Wrapping a Call

A method interceptor receives information about the method invocation and can call `proceed()` to pass execution to the next link in the chain.

Typical structure:

```text
Before proceed
    -> forwards call inward
        -> receives result or exception
    -> post-processing on success, error, or completion
```

If there are two interceptors A and B with A outside B:

```text
A: before
    B: before
        implementation
    B: after
A: after
```

When the implementation throws an exception, the exception unwinds back out through the participating interceptors. Each interceptor can observe, transform, or rethrow it according to its responsibility.

Not every interceptor is required to call `proceed()` in all cases. A mechanism may reject a call or supply an early result if that is its designed behavior. Therefore, adding an interceptor can affect results rather than merely logging.

### 3.1. Timing Example Using `MethodInterceptor`

The snippet below illustrates the call lifecycle; it does not automatically register advice onto every repository:

```java
import java.util.logging.Logger;

import org.aopalliance.intercept.MethodInterceptor;
import org.aopalliance.intercept.MethodInvocation;

public final class MethodTimingInterceptor implements MethodInterceptor {
    private static final Logger LOG =
            Logger.getLogger(MethodTimingInterceptor.class.getName());

    @Override
    public Object invoke(MethodInvocation invocation) throws Throwable {
        long started = System.nanoTime();
        try {
            return invocation.proceed();
        } finally {
            long elapsed = System.nanoTime() - started;
            LOG.fine(() -> invocation.getMethod().getName()
                    + " completed in " + elapsed + " ns");
        }
    }
}
```

`finally` lets you observe duration even when inner code throws an error. The code passes through the exact result or exception from `proceed`; it does not turn an error into a successful result.

In a production measurement mechanism, recording must be designed not to mask original exceptions or alter business behavior. Metrics must also be interpreted by execution boundary: the time to create a reactive publisher does not equal the time to complete I/O.

### 3.2. Multiple Interceptors Do Not Mean Multiple Fragments All Run

Interceptors form a chain wrapping a call. A fragment is a component supplying a method implementation.

A call may pass through transaction and timing advice while selecting only one matching fragment to execute the method body. Do not assume every fragment sharing a signature will run sequentially just because the interceptor chain has multiple steps.

## 4. Commonly Encountered Integration Classes

The names below help when reading documentation or stack traces. They are not a list of classes an application must instantiate manually.

| Class or contract | Responsibility area | Meaning |
| --- | --- | --- |
| `RepositoryFactorySupport` | Spring Data repository infrastructure | Base for module-specific repository and proxy creation |
| `RepositoryFactoryBeanSupport` | Container integration | Connects repository configuration with the `FactoryBean` mechanism |
| `RepositoryProxyPostProcessor` | Repository factory extension point | Allows customizing proxies as they are registered by the factory |
| `TransactionalRepositoryFactoryBeanSupport` | Repository integration with corresponding support | Connects transaction- and exception-translation-related components |
| `TransactionInterceptor` | Spring transaction infrastructure | Applies transaction attributes when a call passes through advice |
| `PersistenceExceptionTranslator` | Spring data access abstraction | Contract for recognizing and converting data-access exceptions |
| `PersistenceExceptionTranslationInterceptor` | Call-based exception translation integration | Translates matching errors at configured boundaries |
| `PersistenceExceptionTranslationPostProcessor` | Bean post-processing | Adds exception translation integration to eligible beans, typically associated with `@Repository` |

Store factory classes build upon infrastructure appropriate for that technology. Not every module uses the exact same set of interceptors or provides the same default transactions.

Internally, there is also handling for query methods, default methods, and implementation composition. Those details should be checked per version during deep diagnostics; business code should generally depend on public interfaces rather than proxy class names or internal implementations.

## 5. Why Is Exception Translation Needed?

Data-access technologies have their own exception hierarchies. If services had to understand every provider, driver, and database exception directly, they would become tightly coupled to infrastructure details.

Spring provides an exception hierarchy rooted at `DataAccessException`, which is a runtime exception. Exception translation attempts to express data-access error categories using more general concepts while preserving the underlying cause.

```text
Technology-specific exception
        |
        v
Does the translator recognize it?
        |
        +-- yes: appropriate DataAccessException, preserving cause
        |
        +-- no: original error can continue propagating
```

Translating errors does not mean every exception becomes the same single type. Nor does it automatically turn a technical error into a user-friendly business message.

### 5.1. Understanding the Translator Contract

A translator exposes a method conceptually like:

```java
DataAccessException translateExceptionIfPossible(RuntimeException exception);
```

The result can be `null` if the translator does not recognize the error. A concise Java illustration:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.dao.support.PersistenceExceptionTranslator;

public final class TranslationExample {
    private TranslationExample() {
    }

    public static RuntimeException translatedOrOriginal(
            RuntimeException failure,
            PersistenceExceptionTranslator translator) {

        DataAccessException translated =
                translator.translateExceptionIfPossible(failure);

        return translated != null ? translated : failure;
    }
}
```

This illustrates the contract, not a requirement for applications to re-translate every error already handled by a repository or template. Real interceptor mechanisms also carry specific policies and context, such as handling exceptions declared on the method contract.

### 5.2. Not Every Error Belongs to Persistence Scope

An `IllegalArgumentException` from input validation, a domain-rule exception, or an arbitrary programming bug does not become a `DataAccessException` simply because it happened inside a repository class.

A translator can only convert error types it knows how to map. For errors outside its responsibility, propagating the original error unchanged can be the right behavior.

## 6. Reading the Exception Hierarchy by Meaning

| Common Spring exception type | Starting meaning for analysis | What CANNOT be concluded from type name alone |
| --- | --- | --- |
| `DataIntegrityViolationException` | A data integrity constraint was violated per technology mapping | That it is always a duplicate email or the exact same constraint |
| `DuplicateKeyException` | Duplicate key error mapped to this type | That every module uses this exact subtype for all unique violations |
| `OptimisticLockingFailureException` | Conflict detected under the relevant optimistic locking mechanism | That simply calling save again on stale state is right |
| `IncorrectResultSizeDataAccessException` | Result count did not match the operation's expectation | That missing data and too many matching rows are the same case |
| `DataAccessResourceFailureException` | Data-access resource hit a severe failure per mapping | That zero changes were definitely persisted |
| `QueryTimeoutException` | Query exceeded time limit per detection and translation capabilities | That every retry is safe or guaranteed to succeed |

Exact subtypes depend on the module and technology. A single business requirement may need to handle multiple valid mappings instead of catching only one narrow subtype.

`Optional.empty()` when `findById` finds nothing is a normal contract outcome, not a data-access error that must be thrown.

Similarly, a single-result query matching multiple records is a different problem from not finding any record. Do not convert every case into a "not found" message.

## 7. Exception Translation Can Happen at Multiple Boundaries

### 7.1. Repository Factory Integration

Repositories created by Spring Data can be outfitted with appropriate transaction and exception-translation mechanisms by the module's factory. Applications do not have to annotate every repository interface with `@Repository` to replace this mechanism.

The actual set of post-processors and interceptors depends on how the repository is created. If you build a factory manually or swap out part of the infrastructure, verify which integrations are still registered.

### 7.2. Custom DAOs Annotated with `@Repository`

A DAO class annotated with `@Repository` can have translation applied by `PersistenceExceptionTranslationPostProcessor` when appropriate infrastructure and translators are present.

The annotation is a marker for the integration mechanism; it does not perform translation on its own without the container or supporting components. An object created via `new` does not become a post-processed bean.

### 7.3. Templates Handle Errors per Technology

Templates such as `JdbcTemplate` or `MongoTemplate` have their own error-handling and translation mechanisms along their operation paths. Thus, translation does not always originate solely from an advice wrapping a DAO.

A DAO not wrapped in a proxy that uses a template can still receive `DataAccessException` from the template. Conversely, a DAO calling a raw driver directly does not acquire the same behavior merely from its class name or package.

| Execution path | Where to inspect exception translation |
| --- | --- |
| Spring Data repository bean | Factory, interceptors, and underlying store infrastructure |
| Container-managed custom DAO | Post-processor, annotation, and matching translator |
| Template invocation | Exception-handling mechanism inside the template |
| Raw provider/driver invocation | Technology APIs and integrations actually used by the application |

Avoid wrapping `DataAccessException` repeatedly just to "standardize errors". Preserve cause information and convert to a business exception only when there is clear meaning.

## 8. When an Error Happens Matters as Much as Its Type

An operation might not have completed all I/O when the Java method returns. You must determine where the work actually executes before placing `try/catch`.

### 8.1. Errors During a Synchronous Call

If the driver or template throws while the repository is executing, interceptors wrapping that path get a chance to observe and translate the error appropriately.

```text
repository method
    -> store operation
    -> error
    <- translation if mechanism applies
<- exception to caller
```

### 8.2. Errors at Flush or Commit Time

With JPA, a state-changing operation might not trigger all database checks during `save` itself. Constraint errors may appear on flush or when the transaction commits.

An example to analyze:

```java
try {
    repository.save(customer);
} catch (DataIntegrityViolationException ex) {
    // Handle errors actually thrown by this call.
}
```

This `catch` block only wraps the `save` call. If the enclosing transaction commits after the service method finishes, a commit error can occur after control has already exited the `catch` block.

`saveAndFlush`, when provided by the module, can surface some errors earlier. It does not guarantee all errors can only occur at flush and does not replace commit.

### 8.3. Transaction Errors Do Not Necessarily Pass Through the Same Repository Interceptor

If a service owns a transaction spanning beyond the repository call, the commit step may be executed later by the service's transaction interceptor and transaction manager.

By then, the repository interceptor has already returned and is not observing errors that occur later. The transaction manager or ORM infrastructure may have its own error conversion mechanism.

Therefore, to handle errors across an entire business unit of work, align the error-catching boundary with the work completion boundary, not just the line calling `save`.

## 9. Translating Technical Errors to Business Errors Intentionally

Suppose customer registration requires a unique email. Not every `DataIntegrityViolationException` means the email is already taken: it could be a `NOT NULL` constraint, foreign key, or another rule.

A sound handling design must determine:

1. Which constraint expresses email uniqueness.
2. How the module/store maps errors from that constraint.
3. When the error can surface: operation, flush, or commit.
4. Where responsibility lies for turning it into a business response.
5. How the technical cause is preserved for diagnostics.

A structure that works when appropriate is:

```text
Business outcome handling component
    -> calls bean executing transaction
        -> writes data
        -> completes transaction at designed boundary
    <- receives success or failure of that boundary
    -> classifies known errors and translates to business response
```

This structure only covers commit errors at that point if the observed transaction genuinely completes before the inner call returns. If the call merely joins an outer transaction that stays open longer, revisit where handling lives.

Do not catch every `DataAccessException` and return success or "customer already exists". A connection error means something very different from uniqueness; the write outcome state may even need verification.

When creating a business exception, preserve the cause rather than keeping only `getMessage()` and losing the causal chain. User-facing messages and diagnostic data are two distinct needs that must be organized clearly.

## 10. Transactions, Rollback, and Self-Invocation

### 10.1. Exception Translation Does Not Open Transactions

Error translation standardizes exception representation. It does not by itself supply atomicity, isolation, unique constraints, or concurrency control.

A repository whose errors are properly translated can still be called outside the transaction boundary required by business logic. A properly created transaction also does not replace data constraints or conditional update rules.

Default transaction attributes on repositories depend on the module and method. Do not assume every derived query, fragment, or store shares the same behavior as standard CRUD methods.

### 10.2. Catching an Exception Does Not Make a Transaction Valid Again

An inner error may mark the transaction rollback-only. If a service catches the error and continues as if it succeeded, transaction completion can still fail or roll back.

Check the contract of the transaction boundary, rollback policy, and post-error continuation rules for the technology in use. Do not use `catch` as a default way to clear a transaction's failure state.

### 10.3. Self-Invocation in Proxy-Based Spring AOP

With standard proxy-based AOP, a target method calling `this.someMethod()` does not re-enter the outer proxy to apply advice to `someMethod`.

If `someMethod` is annotated with `@Transactional`, that can prevent the service transaction boundary expected by the author from activating on that internal call.

This does not mean all inner data access necessarily lacks transactions: repositories or templates may participate via other mechanisms. What needs verification is the concrete transaction boundary at the service tier.

When needed, extract the transactional operation to a separate bean called through its proxy, or use an appropriate explicit transaction mechanism. Do not fix this by arbitrarily unwrapping repository proxies or calling internal implementations.

## 11. Reactive: Exceptions Can Surface After the Method Returns

A reactive method typically returns a publisher describing work. I/O errors can be emitted as error signals when the publisher is subscribed to and executed.

The following example does not wrap the publisher's full execution lifetime:

```java
try {
    Mono<Customer> result = repository.findById(customerId);
    return result;
} catch (DataAccessException ex) {
    // Only catches exceptions thrown immediately while executing this Java block.
}
```

The example assumes a reactive repository returning `Mono` and corresponding dependencies. If the publisher emits an error later, handling must be placed inside the pipeline using appropriate operators to transform or handle error signals.

That does not mean it is okay to turn every error into `Mono.empty()`. A missing result and a data-access error must remain distinct per contract.

Reactive transactions require reactive transaction mechanisms, resources, and context. Do not infer that an imperative transaction interceptor automatically covers an entire publisher merely because the method returns quickly.

Likewise, the timing interceptor shown earlier measures the Java method call duration. To measure pipeline completion time, observe the publisher lifecycle, including completion, error, or cancellation depending on your measurement goal.

## 12. Resources and Errors Raised During Lazy Reading

Some APIs return streams or result types consumed after the initial method returns. Iterating over data can trigger I/O and errors at consumption time.

When a module supports closeable result types, manage resource lifecycles properly, such as `try-with-resources` for eligible streams. Also check whether the transaction boundary remains open until the data is read.

Do not assume an interceptor wrapping stream creation observes every exception thrown later while the client iterates the stream. Error origin and translation mechanisms must be evaluated against the actual implementation.

This follows the same principle as reactive: a return type representing pending work or open resources requires understanding execution lifecycle, not just method signature.

## 13. Retries and Advice Ordering Must Be Designed Together

Some exceptions classified as transient may suggest retrying. That does not prove every operation is safe to repeat.

Consider:

- Is the operation idempotent or guarded by an idempotency/request key?
- Could the previous attempt have written successfully while the response was lost?
- Does each attempt use a valid transaction?
- Does a conflict require re-reading and recomputing business state?
- What is the retry count and timeout/backoff policy?

Two diagrams mean different things:

```text
Retry wraps the transaction boundary
    -> each attempt passes through configured transaction open/complete mechanism

Transaction wraps retry
    -> multiple attempts may share the same already-faulted transaction
```

Whether a fresh transaction is actually created per attempt also depends on propagation and resources. Do not just reorder two annotations and assume the outcome is right.

In particular, optimistic locking typically requires re-reading data and re-evaluating rules before writing. Retrying `save` on the exact same stale state is not a general solution for all conflicts.

## 14. Customizing Proxies Through Appropriate Extension Points

`RepositoryProxyPostProcessor` is an extension point for repository factories that support it. Conceptually, it can add advice when a proxy is created.

Distinguish between:

- Writing an implementation of the extension contract.
- Registering it with the right factory or configuration mechanism.
- Defining advice ordering and scope.
- Verifying impact on results, exceptions, and transactions.

A bean named `MethodTimingInterceptor` is not automatically discovered and attached to proxies by every repository factory. Similarly, marking a custom post-processor as a component does not guarantee a factory will use it if the integration mechanism requires explicit registration.

If the goal is to observe service calls, advice at the service boundary may be more appropriate than customizing repository factories. If the goal is to replace data-access algorithms, fragments or repository base classes can be clearer extension points.

Do not depend on proxy class names, cast to base implementations, or mutate proxies at runtime just to bypass configured mechanisms. Extensions should have boundaries the team can understand and test.

## 15. Integration Testing Based on What Needs Guarantees

| Scenario | Evidence to observe |
| --- | --- |
| Successful read operation | Proxy output matches contract; advice makes no unintended changes |
| ID not found | Empty result preserved properly, not converted into a data-access error |
| Known constraint violation | Exception type and cause suffice to handle the relevant rule accurately |
| Business error in custom fragment | Not converted into an inappropriate persistence error |
| Error on flush or commit | Handling boundary actually observes the error and does not return false success |
| Failed transaction | Rollback and post-error state meet requirements |
| Reactive error signal | Pipeline observes, transforms, or propagates errors per contract |
| Retries enabled | No unintended duplicate business data and appropriate transaction per attempt |

Mocking repositories can test service branches, yet it does not verify real translators, providers, or transaction managers. Unit tests for an interceptor can test `proceed` and error propagation, yet they do not prove it is attached to repository beans.

When testing database errors, trigger real store-specific error conditions rather than throwing a synthetic exception and concluding the translation mechanism works.

For errors that can occur on commit, the test must genuinely reach the transaction completion boundary under observation. A test that always rolls back without hitting the error condition may not actually test the assumption.

## 16. Diagnosing by Causal Chain

| Symptom | What to investigate |
| --- | --- |
| Driver exception leaks straight to service | Did the call pass through a translating proxy/template, and does the translator recognize the error type? |
| `@Repository` present yet expected translation is missing | Is the bean container-managed, and are post-processor and translator configured? |
| `catch` around save does not run yet request still fails | Error arises at flush/commit or deferred execution time |
| Caught error yet transaction completion still fails | Rollback-only state and outer transaction boundary |
| Timing advice does not execute | Is advice registered, and do calls go through the appropriate proxy? |
| Reactive duration looks suspiciously short | Are you measuring publisher creation or pipeline completion? |
| Retry creates duplicate data | Repeat semantics, idempotency, and prior attempt's write outcome |
| Reordering advice changes behavior | Transaction, translation, retry boundaries, and actual proxy layers |

When reading stack traces, locate the root cause and originating boundary, not just the outermost exception class name. A service failure can originate from a store constraint, mapping, or fragment logic; handling must differ accordingly.

Preserving causes keeps this trail intact. Converting all errors into a `RuntimeException` holding only a message string discards details the integration layers worked to preserve.

## 17. Practice Scenario

A customer registration service catches `DataIntegrityViolationException` directly around `repository.save`, returning success if that block does not throw. After an upgrade or transaction restructuring, requests start failing at commit time without entering the duplicate-email branch.

Analyze:

1. Is the service inside a transaction broader than the repository call?
2. At which operation and time is the email constraint checked?
3. Is the exception translated in the template, repository interceptor, or transaction manager?
4. Does the catch block actually wrap the transaction completion boundary?
5. Does the duplicate-email check distinguish it from other constraints?
6. Is any code catching an error and continuing inside an already-marked-failed transaction?

Handling design should align with the business boundary that completes the work and the identified error types. Merely widening a `catch` block does not fix error timing or transaction semantics.

## 18. Self-Check Questions

### Question 1

A repository has three interceptors and two fragments sharing a method. Can you conclude both fragments' methods execute?

**Suggested answer:** No. The interceptor chain wrapping a call differs from implementation selection in composition. Inspect the method dispatch mechanism.

### Question 2

Must `PersistenceExceptionTranslator` convert every `RuntimeException` into a `DataAccessException`?

**Suggested answer:** No. A translator may not recognize an error and provide no translation. Business or programming errors do not automatically become persistence errors either.

### Question 3

Is putting `@Repository` on an object instantiated with `new` enough to apply container post-processing?

**Suggested answer:** No. The object must participate in the proper integration mechanism. Still, a template used by the object can translate errors along the template's own operation path.

### Question 4

Why might a `catch` around `save` miss a constraint error?

**Suggested answer:** The error may occur during flush or commit outside the `catch` block's scope, depending on the store, provider, and transaction boundary.

### Question 5

Does a `try/catch` around obtaining a `Mono` catch all database errors emitted upon subscription?

**Suggested answer:** No. Errors emitted later as signals must be observed and handled inside the reactive pipeline or an appropriate reactive boundary.

### Question 6

Does catching an exception restore a rollback-only transaction back to success?

**Suggested answer:** There is no such guarantee. You must check transaction state and policy; completion can still roll back or fail.

### Question 7

Why is seeing `DataIntegrityViolationException` alone insufficient to return a duplicate-email message?

**Suggested answer:** This exception type covers many constraints. You must identify the exact constraint or cause that the business logic intends to translate.
