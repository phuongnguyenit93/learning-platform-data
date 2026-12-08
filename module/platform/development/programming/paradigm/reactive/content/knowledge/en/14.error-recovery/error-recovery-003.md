# Transforming Errors While Preserving the Original Cause

In a reactive pipeline, errors often traverse multiple layers: an I/O library raises a technical failure, an adapter converts it into a reactive signal, a service interprets it in business terms, and the API layer decides how to respond to the caller. Each layer may need an exception type clearer for its own responsibilities. When transforming errors, keep the original cause so diagnostic information is not lost.

This lesson belongs to the **Errors and Recovery** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches thinking in asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice **Mono**, **Flux**, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. In Project Reactor, the **onErrorMap** operator transforms an error signal into an exception better suited to the current layer while keeping the original exception as the **cause**.

## Why Transform Errors?

A file-reading library may raise an **IOException**. The business layer does not necessarily want I/O exception types appearing directly in a service contract. The service can interpret it as a **DocumentReadException**, and the application layer can classify that error to log it, return an error code, or decide whether to retry.

Transforming errors lets each layer speak the language of its own responsibility:

- The integration layer describes technical failures such as connection, I/O, or protocol errors.
- The business layer describes failed operations such as being unable to load a profile or read a document.
- The external boundary maps business errors into status codes or response structures.

If you create a new exception using only the old error's message, information about the error type, stack trace, and diagnostic data can be lost. The following example does not preserve the original cause:

~~~java
.onErrorMap(error -> new RuntimeException(error.getMessage()))
~~~

The new exception only contains the copied message. It does not know which exception caused the failure, so **getCause()** returns **null** and the original error's stack trace is missing from the cause chain.

Pass the original exception into the new exception's constructor:

~~~java
.onErrorMap(error ->
    new DocumentReadException("Unable to read document", error)
)
~~~

This constructor should call **super(message, cause)**. That way, the new exception provides business context while **getCause()** keeps a reference to the initial exception.

## Transforming Errors with `onErrorMap`

**onErrorMap** accepts a mapping function from **Throwable** to **Throwable**. When upstream emits **onError**, the function is invoked and the returned exception becomes the error received downstream.

For example, creating a domain exception for reading a document:

~~~java
public final class DocumentReadException extends RuntimeException {
    private final String documentId;

    public DocumentReadException(String documentId, Throwable cause) {
        super("Unable to read document: " + documentId, cause);
        this.documentId = documentId;
    }

    public String documentId() {
        return documentId;
    }
}
~~~

An adapter can translate **IOException** into a domain error:

~~~java
Mono<String> readDocument(Path path, String documentId) {
    return Mono.fromCallable(() -> Files.readString(path))
        .subscribeOn(Schedulers.boundedElastic())
        .onErrorMap(IOException.class,
            cause -> new DocumentReadException(documentId, cause));
}
~~~

Here:

1. **Mono.fromCallable** defers the file read until subscription and converts thrown exceptions into an **onError** signal.
2. **subscribeOn(Schedulers.boundedElastic())** isolates the synchronous blocking I/O call from event-processing threads.
3. **onErrorMap(IOException.class, ...)** translates only **IOException** instances into **DocumentReadException**.
4. The new exception preserves **IOException** as its cause by passing **cause** to the constructor.

Other errors that do not match **IOException.class** continue downstream with their original type. For instance, an **IllegalArgumentException** from an invalid parameter is not turned into a document read error just because it occurred in the same pipeline.

## Choosing the Scope of Errors to Transform

Reactor provides commonly used forms of **onErrorMap**:

| Overload | Meaning | When to Use |
|---|---|---|
| **onErrorMap(mapper)** | Transforms every error reaching the operator | Every error at this boundary needs a common error type |
| **onErrorMap(ExceptionType.class, mapper)** | Transforms only errors of the specified type | Translating specific technical errors like **IOException** |
| **onErrorMap(predicate, mapper)** | Transforms errors matching a predicate | Classifying by error attributes or error groups |

Example transforming only connection errors:

~~~java
Mono<Account> account = accountClient.fetch(accountId)
    .onErrorMap(
        error -> error instanceof ConnectException,
        error -> new AccountServiceUnavailableException(accountId, error)
    );
~~~

The more specific the scope, the more predictable the error contract. Avoid mapping every **Throwable** into a single business exception if programming errors, input validation errors, and infrastructure failures need different handling.

Error mapping should not be treated as fixing an unwanted failure. **onErrorMap** only changes the type and context of the error signal; it does not make a failed operation succeed and does not restart the Publisher.

## Cause Chains and Stack Traces

In Java, **Throwable** supports causal relationships through **getCause()**. When a new exception wraps an older one, you can walk the cause chain to find the original failure.

~~~java
public final class AccountLoadException extends RuntimeException {
    public AccountLoadException(String accountId, Throwable cause) {
        super("Unable to load account " + accountId, cause);
    }
}

public final class AccountServiceException extends RuntimeException {
    public AccountServiceException(Throwable cause) {
        super("Account service could not complete the operation", cause);
    }
}
~~~

Layers can add context according to each responsibility:

~~~java
Mono<Account> account = repository.findById(accountId)
    .onErrorMap(
        RepositoryException.class,
        cause -> new AccountLoadException(accountId, cause)
    )
    .onErrorMap(
        AccountLoadException.class,
        cause -> new AccountServiceException(cause)
    );
~~~

As the error travels downstream, the structure can look like:

~~~text
AccountServiceException
  caused by AccountLoadException
    caused by RepositoryException
      caused by IOException or driver error
~~~

The wrapper exception's stack trace shows where it was created. The original exception's stack trace remains inside **cause**, so logging the full exception allows operators to trace where the error actually originated.

Principles when building cause chains:

- Always pass **cause** to the wrapper exception's constructor when there is a specific underlying cause.
- Never copy only **cause.getMessage()** and discard the exception object itself.
- Do not replace an exception that already has context with a generic exception at every layer.
- Keep needed business attributes, such as document ID or account ID, inside the domain exception if handlers need them.
- Avoid putting sensitive data such as tokens, passwords, or document contents into error messages.

**cause** and **suppressed exceptions** serve different purposes. **cause** describes which error triggered this error. **suppressed** typically records secondary errors that occurred while closing resources or handling another failure. Do not use **addSuppressed** instead of a **cause**-accepting constructor when wrapping a primary error.

## Transforming Errors at the Right Boundary

You do not need to re-wrap exceptions at every operator. If every layer adds a wrapper without useful context, the error chain becomes long and hard to read. Transform errors at boundaries where a technical exception type needs to be interpreted as a more meaningful contract.

For example, an adapter can translate library errors:

~~~java
Mono<Profile> fetchProfile(String userId) {
    return legacyClient.fetchProfile(userId)
        .onErrorMap(
            LegacyTransportException.class,
            cause -> new ProfileGatewayException(userId, cause)
        );
}
~~~

The service can keep **ProfileGatewayException** as-is if it already fits the service contract. The API layer then decides how to represent the error to the client without altering the cause chain.

Use **doOnError** to observe an error without altering the signal:

~~~java
Mono<Profile> profile = fetchProfile(userId)
    .doOnError(error -> metrics.recordProfileFailure(userId, error))
    .onErrorMap(
        ProfileGatewayException.class,
        cause -> new ProfileUnavailableException(userId, cause)
    );
~~~

**doOnError** performs side effects like recording metrics or logging; the exception propagated downstream remains the upstream exception. **onErrorMap** is the operator that changes the exception received downstream. Avoid logging the same error at every layer, as duplicate logs create noise and increase operational cost.

For Reactor assembly diagnostics, **checkpoint()** can append pipeline assembly location info to the stack trace on error:

~~~java
Mono<Profile> profile = fetchProfile(userId)
    .checkpoint("profile-service.fetch");
~~~

**checkpoint** helps locate the pipeline assembly site related to an error; it does not replace preserving **cause** and does not transform exception types. Consider full-stack-trace checkpoints only at boundaries needing deep diagnostics, since capturing stack traces carries overhead.

## Distinguishing Error Transformation from Error Recovery

**onErrorMap** and **onErrorResume** both react to **onError**, but their goals differ:

| Operator | Behavior | Downstream Signal |
|---|---|---|
| **onErrorMap** | Creates another exception, usually wrapping the original | Still **onError**, with the mapped exception |
| **onErrorResume** | Subscribes to a replacement Publisher | May emit data or complete normally |
| **doOnError** | Performs an observation side effect | Preserves the original exception and error signal |

Example mapping an error to add context:

~~~java
Mono<Profile> profile = fetchProfile(userId)
    .onErrorMap(cause ->
        new ProfileLoadException(userId, cause)
    );
~~~

The Publisher still terminates with an error. If the calling layer needs a fallback, it can follow up with **onErrorResume**:

~~~java
Mono<Profile> profile = fetchProfile(userId)
    .onErrorMap(
        ProfileGatewayException.class,
        cause -> new ProfileLoadException(userId, cause)
    )
    .onErrorResume(ProfileLoadException.class,
        error -> profileCache.find(userId));
~~~

In this example, the error is interpreted first, and then a specific domain error is used to select a fallback. If the fallback also errors, the fallback's new error propagates downstream; the initial error does not automatically become the cause of the fallback error. If you need to retain the primary source's failure history, record it in logs, metrics, or a domain result type before switching to the fallback.

Do not use **onErrorResume** merely to change an exception type. Conversely, do not use **onErrorMap** when the real goal is trying another source or returning a default result.

## Cancellation Is Not an Exception to Transform

**onErrorMap** only handles **onError** signals. When downstream cancels a subscription, that is a cancellation signal in the reactive protocol, not an exception sent via **onError**. Thus, **onErrorMap** cannot catch cancellation or convert it into a business error.

To release resources on completion, error, or cancellation, use appropriate cleanup mechanisms such as **doFinally** or **using/usingWhen** depending on the resource type. **doFinally** receives **SignalType** to distinguish **ON_COMPLETE**, **ON_ERROR**, and **CANCEL**:

~~~java
Mono<Data> data = loadData()
    .doFinally(signalType -> {
        if (signalType == SignalType.CANCEL) {
            metrics.recordCancelledLoad();
        }
    });
~~~

Do not convert cancellation into **onError** for uniform handling convenience. Doing so can cause callers to record a cancelled operation as a failure, trigger unnecessary retries, or produce side effects after the caller is no longer interested.

## Testing Cause Preservation with `StepVerifier`

A test should verify both the new exception type and the reference to the original cause. Checking only the error message is insufficient.

~~~java
IOException original = new IOException("disk unavailable");

Mono<String> source = Mono.<String>error(original)
    .onErrorMap(
        IOException.class,
        cause -> new DocumentReadException("doc-42", cause)
    );

StepVerifier.create(source)
    .expectErrorSatisfies(error -> {
        assertInstanceOf(DocumentReadException.class, error);
        assertEquals("doc-42",
            ((DocumentReadException) error).documentId());
        assertSame(original, error.getCause());
    })
    .verify();
~~~

**assertSame** verifies that **cause** is the exact original exception instance, not a different exception that merely has the same message. This confirms the cause chain preserves the identity and stack trace of the original failure.

You can also verify that errors outside the mapping scope remain untouched:

~~~java
IllegalStateException original =
    new IllegalStateException("invalid state");

Mono<String> source = Mono.<String>error(original)
    .onErrorMap(
        IOException.class,
        cause -> new DocumentReadException("doc-42", cause)
    );

StepVerifier.create(source)
    .expectErrorMatches(error -> error == original)
    .verify();
~~~

This test ensures **onErrorMap**'s type filter does not alter errors outside the target group.

For multi-layer chains, verify each link:

~~~java
StepVerifier.create(service.loadAccount("A-17"))
    .expectErrorSatisfies(error -> {
        assertInstanceOf(AccountServiceException.class, error);
        Throwable accountCause = error.getCause();
        assertInstanceOf(AccountLoadException.class, accountCause);
        assertInstanceOf(RepositoryException.class,
            accountCause.getCause());
    })
    .verify();
~~~

The exact types in tests depend on the application's exception contract. The goal is to ensure every layer adds proper context without breaking the cause chain.

## Common Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Creating a new exception from **getMessage()** only | Loses reference and stack trace of the original error | Pass the old error into the constructor as **cause** |
| Using **onErrorMap** for every **Throwable** | May mask programming errors or failures outside the layer's responsibility | Filter by specific class or predicate |
| Wrapping errors at every operator | Long exception chain with no extra useful information | Transform errors at meaningful boundaries |
| Using **onErrorMap** intending recovery | Pipeline still terminates with **onError** | Use **onErrorResume** if a replacement Publisher is needed |
| Using **doOnError** expecting the exception type to change | Downstream still receives the original error | Use **onErrorMap** to transform exceptions |
| Treating cancellation as an error | May trigger retries or false failure logs | Handle cancellation with **doFinally** and cleanup hooks |

## Guidelines for Applying Error Mapping

Before transforming an error in a pipeline, determine:

1. Which technical layer does the original error belong to, and how should the current layer interpret it?
2. Which specific exception group is permitted to be transformed?
3. Does the new exception provide a constructor that preserves **cause**?
4. Does the current layer add useful context such as a resource ID or failed operation?
5. Is the goal to change the error type, observe the error, or recover with another Publisher?
6. Do tests verify both the new exception and the cause chain?

**onErrorMap** helps maintain a consistent error contract as a pipeline crosses multiple layers. By passing the original exception as **cause**, scoping mapped errors properly, and testing the cause chain, an application can surface clear business information without losing the diagnostic details needed to troubleshoot incidents.
