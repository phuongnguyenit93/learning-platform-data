# KeyValuePersistenceExceptionTranslator and UncategorizedKeyValueException

When an operation against a key-value store fails, the adapter may throw an exception from the backend library or from data processing itself. Spring Data KeyValue uses `KeyValuePersistenceExceptionTranslator` to convert eligible runtime exceptions into Spring DAO's unified exception hierarchy. When a more specific error category cannot be determined, `UncategorizedKeyValueException` serves as the exception type for KeyValue errors that are not yet specifically classified.

In `SPRING_DATA_KEY_VALUE`, this mechanism establishes a boundary between adapter/backend-specific exceptions and exceptions that the repository or service layer can handle. It lets the application work with the unified `DataAccessException` hierarchy without erasing the root cause. When receiving an uncategorized error, inspect its message, `cause`, and root cause to identify the actual failure.

## 1. Why Is Exception Translation Needed?

Each backend can use its own library and exception types. A connection failure, data error, operation failure, or state error can carry different exception types across adapters. If the business layer had to understand every backend-specific exception, application code would become tightly coupled to the storage technology.

Spring DAO provides a common exception hierarchy rooted at `DataAccessException`. `PersistenceExceptionTranslator` defines the contract for converting a `RuntimeException` into an exception within this hierarchy when possible.

Key benefits:

- **Reduced backend coupling:** services can catch `DataAccessException` categories instead of knowing every exception from an adapter library.
- **Preserved error semantics:** recognized errors can be translated into more specific types, such as retrieval failures or duplicate-key errors when the implementation provides a corresponding mapping.
- **Preserved root cause:** translated exceptions typically retain the original exception as `cause`, aiding deeper diagnosis.
- **Extensibility point:** applications or adapters can supply a custom translator when custom mapping rules are needed.

Exception translation is not retry, rollback, or data repair. It only changes how errors are represented at the Spring Data boundary.

## 2. The `PersistenceExceptionTranslator` Contract

`KeyValuePersistenceExceptionTranslator` implements the `PersistenceExceptionTranslator` interface in Spring DAO. The primary method is:

```java
DataAccessException translateExceptionIfPossible(RuntimeException exception);
```

The result can be:

- A `DataAccessException` if the translator recognizes and converts the exception.
- `null` if the translator does not handle that exception; in this case, the calling mechanism can continue throwing the original runtime exception.

Returning `null` is part of the contract. Therefore, do not assume every `RuntimeException` is converted into `UncategorizedKeyValueException`.

```mermaid
flowchart TD
    A[RuntimeException from storage operation] --> B[PersistenceExceptionTranslator]
    B --> C{Can translate exception?}
    C -->|Yes| D[DataAccessException]
    C -->|No| E[Return null]
    D --> F[Caller receives translated exception]
    E --> G[Caller still receives original exception]
```

The translator contract allows multiple implementations to participate. An adapter can provide its own translator to recognize backend library exceptions, while the general KeyValue translator provides baseline translation for the KeyValue infrastructure.

## 3. Role of `KeyValuePersistenceExceptionTranslator`

`KeyValuePersistenceExceptionTranslator` is located in package:

```java
org.springframework.data.keyvalue.core
```

It is the `PersistenceExceptionTranslator` implementation for key-value stores. Its job is to translate runtime exceptions into the `org.springframework.dao` hierarchy whenever possible.

In `KeyValueTemplate`, a default translator is used to convert runtime exceptions thrown while executing adapter operations. The template also provides `setExceptionTranslator(...)` to replace the default translator with another implementation.

Conceptual flow:

1. The repository invokes `KeyValueOperations`.
2. `KeyValueTemplate` executes the operation through `KeyValueAdapter`.
3. The adapter or backend throws a `RuntimeException`.
4. The template calls `translateExceptionIfPossible` on the configured translator.
5. If a `DataAccessException` is returned, the template throws the translated exception.
6. If the translator returns `null`, the template keeps the original runtime exception.

```mermaid
sequenceDiagram
    participant Repo as Repository
    participant Template as KeyValueTemplate
    participant Translator as KeyValuePersistenceExceptionTranslator
    participant Adapter as KeyValueAdapter
    participant Backend as Backend

    Repo->>Template: invoke KeyValue operation
    Template->>Adapter: execute read/write/delete
    Adapter->>Backend: backend operation
    Backend-->>Adapter: RuntimeException
    Adapter-->>Template: RuntimeException
    Template->>Translator: translateExceptionIfPossible(exception)
    alt Translator succeeds
        Translator-->>Template: DataAccessException
        Template-->>Repo: throw translated exception
    else No matching mapping
        Translator-->>Template: null
        Template-->>Repo: throw original runtime exception
    end
```

Do not assume the translator is the only place capable of producing exceptions in the entire flow. Some errors are thrown directly by the template, repository, or validation before calling the adapter; those errors may already belong to `DataAccessException` or another exception type from the start.

## 4. What Is `UncategorizedKeyValueException`?

`UncategorizedKeyValueException` is an exception in the `org.springframework.data.keyvalue.core` package. It extends `UncategorizedDataAccessException`, part of Spring's `DataAccessException` hierarchy.

Inheritance hierarchy:

```text
RuntimeException
  └── NestedRuntimeException
      └── DataAccessException
          └── NonTransientDataAccessException
              └── UncategorizedDataAccessException
                  └── UncategorizedKeyValueException
```

The word "Uncategorized" means the storage error has been brought into Spring's exception hierarchy, though it could not be assigned to a more specific error category. This exception type is useful when you need to maintain the KeyValue boundary while preserving details about the backend cause.

The public constructor accepts a message and a cause:

```java
public UncategorizedKeyValueException(String message, Throwable cause)
```

Example constructing the exception to illustrate the cause structure:

```java
RuntimeException backendCause = new RuntimeException(
        "Underlying key-value operation failed"
);

UncategorizedKeyValueException exception =
        new UncategorizedKeyValueException(
                "Key-value operation could not be classified",
                backendCause
        );
```

In normal applications, there is no need to manually instantiate this exception for every failure. Let the template and translator perform translation as configured. Manually wrapping exceptions is only appropriate when implementing an adapter or an integration boundary that needs to represent unclassified errors according to the Spring DAO contract.

## 5. Distinguishing Uncategorized Errors from Specific `DataAccessException` Types

`DataAccessException` is the common root class for data access errors. More specific subclasses express failure modes that callers can handle differently.

| Exception | General Meaning | Typical Application Response |
|---|---|---|
| `DuplicateKeyException` | Insert operation encountered an existing key | Return a conflict error or handle per update rules |
| `DataRetrievalFailureException` | Unable to retrieve data for the requested operation | Check data, backend state, and cause |
| `InvalidDataAccessApiUsageException` | Data access API was called improperly or with invalid arguments | Fix API invocation logic or validation |
| `UncategorizedKeyValueException` | KeyValue error not classified more specifically | Read cause/root cause, log thoroughly, and decide handling based on root cause |

The table above describes the general semantics of these exception types, not a guarantee that `KeyValuePersistenceExceptionTranslator` maps every backend error to those exact classes. Specific mappings depend on the translator, adapter, and Spring Data version. Some exceptions such as `DuplicateKeyException` may be created directly by an insert operation in the template or adapter rather than inferred from a backend exception by the translator.

## 6. Why Must the Cause Still Be Preserved?

`UncategorizedKeyValueException` carries two distinct pieces of information:

- **Outer message:** describes the failed KeyValue operation at a level the application can understand.
- **Inner cause:** holds the original exception thrown by the adapter or backend library.

For example, a stack trace might show:

```text
UncategorizedKeyValueException: Key-value operation failed
  caused by: IllegalStateException: backend connection is closed
```

The outer exception type helps callers handle it within Spring's exception hierarchy. The cause provides the specific reason. If you only log the outer message or construct a new exception without passing the cause, critical information such as timeouts, closed connections, malformed data, or library bugs can be lost.

When diagnosing, inspect:

- `getMessage()` to read the outer message.
- `getCause()` to examine the immediate exception causing the failure.
- `getRootCause()` or `getMostSpecificCause()` to trace down to the deepest cause.
- The full stack trace to identify the adapter/backend class where the failure originated.

Do not return raw internal stack traces to HTTP clients. Log them on the server with a correlation ID and return a safe, API-appropriate response.

## 7. Catching and Handling Errors in the Service Layer

Services can catch `DataAccessException` to handle storage errors uniformly:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer create(Customer customer) {
        try {
            return repository.save(customer);
        } catch (DataAccessException ex) {
            // Log technical details with appropriate context.
            // Convert to an application exception if needed.
            throw new CustomerStorageException(
                    "Unable to save customer", ex
            );
        }
    }
}
```

`CustomerStorageException` is an application-defined exception. Passing `ex` as the cause ensures information from `UncategorizedKeyValueException` or the underlying DAO exception is not lost.

If you want to handle uncategorized errors separately:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.data.keyvalue.core.UncategorizedKeyValueException;

try {
    repository.save(customer);
} catch (UncategorizedKeyValueException ex) {
    Throwable rootCause = ex.getMostSpecificCause();
    // Record the uncategorized error and root cause for investigation.
} catch (DataAccessException ex) {
    // Handle other data access errors.
}
```

Place the specific catch before the general catch because `UncategorizedKeyValueException` is also a `DataAccessException`. Do not catch `RuntimeException` too broadly if the service lacks a policy for every runtime error; doing so can hide programming bugs unrelated to the backend.

## 8. When Should You Retry?

Do not retry simply because an exception is a `DataAccessException` or named `UncategorizedKeyValueException`. Retrying depends on the root cause and the safety of the operation.

| Possible Cause | Could Retry Be Appropriate? | What to Check |
|---|---|---|
| Transient timeout or interrupted connection | Potentially, if the operation is safe to re-run | Could the backend have already processed the request before timing out? |
| Invalid data or parameters | Usually not | Fix the input data or API call logic |
| Duplicate key on insert | Usually do not repeat the same insert | Decide whether business rules reject or update |
| Adapter state or configuration error | Do not retry continuously | Check configuration and resource state |
| Undetermined error | Cannot decide yet | Analyze cause/root cause and cross-check backend logs |

If the operation might already have been executed by the backend before the response was lost, retrying can produce duplicate side effects. Use an idempotency key, conditional write, or reconciliation step when required by business logic.

## 9. Customizing a Translator for a Specific Adapter

If the application integrates an adapter with custom exceptions, it can provide its own `PersistenceExceptionTranslator`. A custom translator should:

1. Accurately recognize exceptions belonging to the library/backend it owns.
2. Convert them into an appropriate `DataAccessException` type when sufficient information exists.
3. Return `null` when it cannot handle an exception so other translators or callers have a chance to handle it.
4. Keep the original exception as `cause` when creating a new exception.
5. Never arbitrarily turn programming bugs or argument errors into backend errors.

`KeyValueTemplate` provides `setExceptionTranslator(PersistenceExceptionTranslator)` to replace the translator used when converting runtime exceptions. If configuring a custom translator, verify that it still preserves default mappings the application needs or replaces them with equivalent rules.

Illustrative example configuring a translator:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@Bean
public KeyValueTemplate keyValueTemplate(KeyValueAdapter adapter) {
    KeyValueTemplate template = new KeyValueTemplate(adapter);
    template.setExceptionTranslator(new ApplicationKeyValueExceptionTranslator());
    return template;
}
```

`ApplicationKeyValueExceptionTranslator` is an application-defined class that must implement `PersistenceExceptionTranslator`. The bean signature and adapter instantiation should match the project's actual configuration. Do not register a new translator without clearly identifying which default translator is being replaced and which exceptions still need to be handled.

## 10. Diagnosing Errors Along the Cause Chain

When receiving `UncategorizedKeyValueException`, walk from the outer layer down to the root cause:

1. **Identify the operation:** did the error occur during insert, update, find, query, delete, or an adapter callback?
2. **Identify the keyspace and key:** verify the namespace, ID, and entity type passed to the operation.
3. **Read the message and cause:** identify the immediate exception wrapped by the translator.
4. **Inspect the root cause:** look for timeouts, closed connections, conversion errors, state errors, or backend library errors.
5. **Check the adapter:** determine whether the adapter performs its own exception translation before throwing to the template.
6. **Check the translator:** verify which translator is configured and whether it returns `DataAccessException` or `null`.
7. **Choose the action:** fix input, fix configuration, handle conflict, retry conditionally, or translate the error into an application response.

| Symptom | Checkpoint | Remediation |
|---|---|---|
| Generic outer exception, cause is timeout | Connection, timeout, and backend status | Bounded retry if idempotent; check backend health |
| Cause is conversion or format error | Converter, serializer, and value type | Fix mapping/codec and inspect legacy data |
| Cause is adapter state error | Adapter lifecycle, configuration, and resources | Restore or reconfigure resources; avoid blind retries |
| Translator returns `null` | Exception type and translator chain | Preserve original exception or add properly scoped mapping |
| Exception lost its cause | Exception wrapping and rethrowing logic | Pass the original exception as cause and preserve stack trace |

## 11. Testing Exception Translation

Translator tests should verify both the exception type and the cause relationship:

1. When the input is already a `DataAccessException`, verify it is preserved according to the implementation in use.
2. For exceptions supported by the translator, verify the result is the expected `DataAccessException`.
3. For exceptions outside the translator's scope, verify `null` or preservation behavior per contract.
4. When constructing `UncategorizedKeyValueException`, verify the message and cause are preserved.
5. Through `KeyValueTemplate.execute`, simulate an error from the adapter and confirm the translator is invoked.
6. Configure a custom translator and verify custom mappings do not break handling for other required errors.
7. Verify the service translates storage errors into application exceptions while preserving the cause.

Example verifying exception structure:

```java
RuntimeException cause = new RuntimeException("backend failure");

UncategorizedKeyValueException exception =
        new UncategorizedKeyValueException("Key-value failure", cause);

assertThat(exception.getCause()).isSameAs(cause);
assertThat(exception.getMostSpecificCause()).isSameAs(cause);
```

This is a unit test for the exception's cause relationship. To verify the default translator of the version you use, write dedicated tests for candidate input exceptions and assert the exact behavior of that implementation. Integration tests with a real adapter help confirm exceptions flow through the template to the service as expected.

## 12. Key Takeaways

- `KeyValuePersistenceExceptionTranslator` implements `PersistenceExceptionTranslator` and translates eligible runtime exceptions into the `org.springframework.dao` hierarchy.
- `translateExceptionIfPossible` can return a `DataAccessException` or `null`; `null` means the translator does not handle that exception.
- `KeyValueTemplate` uses a default translator and allows replacing it via `setExceptionTranslator`.
- `UncategorizedKeyValueException` extends `UncategorizedDataAccessException`, belongs to the `DataAccessException` branch, and represents KeyValue errors not classified more specifically.
- This exception preserves both the message and the cause; inspect `getCause`, `getRootCause`, or `getMostSpecificCause` to find the backend root cause.
- Not every runtime error becomes `UncategorizedKeyValueException`; mapping depends on the translator, adapter, and Spring Data version.
- Never retry based solely on the exception name. Verify the root cause, idempotency, and actual operation state before re-running.

## API References

- [KeyValuePersistenceExceptionTranslator – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValuePersistenceExceptionTranslator.html)
- [UncategorizedKeyValueException – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/UncategorizedKeyValueException.html)
- [Spring DAO exception hierarchy – Spring Framework](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/package-summary.html)

Check the Javadoc matching the Spring Data version declared in your project before relying on specific mapping details.
