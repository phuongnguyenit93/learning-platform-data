# The `org.springframework.dao` Exception Hierarchy and Exception Translation

Spring provides a consistent data access exception hierarchy in the `org.springframework.dao` package. Instead of forcing services to understand each exception type specific to JDBC, JPA, Redis, or a key-value store, the data access layer can translate technology-specific errors into common `DataAccessException` types with shared semantics. As a result, upper-layer code can handle failures by error nature such as data violations, invalid queries, concurrency conflicts, timeouts, or resource failures.

In Spring Data KeyValue, `KeyValueTemplate` uses a `PersistenceExceptionTranslator` to translate `RuntimeException`s thrown during adapter operations. The module provides `KeyValuePersistenceExceptionTranslator` and `UncategorizedKeyValueException`; applications can also configure a custom translator to map backend-specific exceptions to the appropriate `org.springframework.dao` branch.

## 1. Why Do We Need a Common Exception Hierarchy?

Each storage library represents errors differently. JDBC uses `SQLException` with SQLState/vendor codes; an ORM may throw its own exceptions; a Redis library or a custom adapter also defines exceptions per its API. If services depend directly on all these types, switching backends propagates changes across multiple application layers.

Spring defines `DataAccessException` as the root of its data access exception hierarchy. Integration modules can translate technology-specific errors into subtypes with shared meaning. For example:

- Unique key violations can be represented by `DuplicateKeyException`.
- Constraint or data integrity violations can be represented by `DataIntegrityViolationException`.
- Queries returning a result count outside the contract can be represented by `IncorrectResultSizeDataAccessException`.
- Timeouts can be represented by `QueryTimeoutException`.
- Concurrent update conflicts can be represented by `OptimisticLockingFailureException` or `PessimisticLockingFailureException`.

Services can handle failures by error category without knowing which exception class the underlying library emitted. The original exception should still be preserved as `cause` for logging and diagnostics.

## 2. `DataAccessException` Is an Unchecked Exception

`DataAccessException` resides in `org.springframework.dao` and extends `NestedRuntimeException`, so it is an unchecked exception. Repository/service methods do not need to declare `throws DataAccessException`, and callers are not forced to catch exceptions at every level.

`DataAccessException` is the root abstract class. Three primary branches directly beneath it classify recoverability:

```mermaid
classDiagram
    DataAccessException <|-- NonTransientDataAccessException
    DataAccessException <|-- TransientDataAccessException
    DataAccessException <|-- RecoverableDataAccessException

    NonTransientDataAccessException <|-- DataIntegrityViolationException
    DataIntegrityViolationException <|-- DuplicateKeyException
    NonTransientDataAccessException <|-- DataRetrievalFailureException
    DataRetrievalFailureException <|-- IncorrectResultSizeDataAccessException
    IncorrectResultSizeDataAccessException <|-- EmptyResultDataAccessException
    NonTransientDataAccessException <|-- InvalidDataAccessApiUsageException
    NonTransientDataAccessException <|-- InvalidDataAccessResourceUsageException
    NonTransientDataAccessException <|-- UncategorizedDataAccessException
    UncategorizedDataAccessException <|-- UncategorizedKeyValueException

    TransientDataAccessException <|-- ConcurrencyFailureException
    ConcurrencyFailureException <|-- OptimisticLockingFailureException
    ConcurrencyFailureException <|-- PessimisticLockingFailureException
    TransientDataAccessException <|-- QueryTimeoutException
    TransientDataAccessException <|-- TransientDataAccessResourceException
```

The diagram shows only representative classes commonly encountered in application handling; `org.springframework.dao` contains many more subtypes. Some older classes may have been deprecated in newer Spring Framework versions. Consult the Javadoc of the Spring Framework version used by your project before depending on a specific subtype.

## 3. Classification by Recoverability

| Branch | Meaning | How to Reason About Handling |
| --- | --- | --- |
| `NonTransientDataAccessException` | Retrying the exact same operation will typically continue to fail unless the root cause is fixed. | Check data, schema, query, permissions, or API usage. |
| `TransientDataAccessException` | The error may resolve on its own; retrying may succeed without changing configuration or data. | May be retried with limits if the operation is safe to re-run. |
| `RecoverableDataAccessException` | Recoverable via a recovery step followed by re-running the entire transaction or transaction branch. | Perform the necessary recovery, such as replacing a connection, then re-run the transaction within the proper boundary. |

This classification guides you on the nature of the error, not an automatic retry policy. `TransientDataAccessException` does not mean every write operation can be safely repeated. If the request may have already been processed by the backend before the connection dropped prior to the client receiving the response, re-running the operation can create duplicate data. Consider idempotency and transaction state before retrying.

## 4. Common Exceptions

| Exception | Category / Meaning | Example Scenario |
| --- | --- | --- |
| `DataIntegrityViolationException` | Non-transient; data integrity violation | A value fails a constraint enforced by the backend. |
| `DuplicateKeyException` | Non-transient; primary key or unique key violation | Inserting an already existing key on a backend that checks uniqueness. |
| `DataRetrievalFailureException` | Non-transient; expected data could not be retrieved | The backend cannot return data identified by metadata or identifier. |
| `IncorrectResultSizeDataAccessException` | Non-transient; result count differs from contract expectation | Single-result method where the query matches multiple entities. |
| `EmptyResultDataAccessException` | Non-transient; at least one result required but none found | The API requires one element, but the backend returns an empty result set. |
| `InvalidDataAccessApiUsageException` | Non-transient; incorrect API usage | Passing invalid arguments or calling the API in the wrong order. |
| `InvalidDataAccessResourceUsageException` | Non-transient; incorrect resource usage | Unsupported query structure or resource access pattern. |
| `DataAccessResourceFailureException` | Data access resource failure | Unable to connect, or the resource failed in a way that cannot continue. |
| `QueryTimeoutException` | Transient; query exceeded allowed duration | The backend terminated the query due to timeout. |
| `OptimisticLockingFailureException` | Transient/concurrency; version-based update is no longer valid | The entity was already updated by another thread. |
| `PessimisticLockingFailureException` / `CannotAcquireLockException` | Transient/concurrency; failed to acquire lock | The backend could not grant the lock needed for the operation. |
| `UncategorizedDataAccessException` | Non-transient; cannot classify more specifically | The translator can only determine that the data access resource threw an error. |

The exception name describes the error category, while actual details still depend on the backend. For example, `DuplicateKeyException` only applies when the backend has a notion of uniqueness and the translator recognizes that error. Do not assume `MapKeyValueAdapter` will throw `DuplicateKeyException` when two entities share a business attribute; the Map adapter primarily locates entries by key/ID in the keyspace.

## 5. How Does Exception Translation Work?

Exception translation is the step of converting a storage-library-specific exception into a generic Spring exception. The key contract is `PersistenceExceptionTranslator` in the `org.springframework.dao.support` package:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.dao.support.PersistenceExceptionTranslator;

public interface PersistenceExceptionTranslator {

    DataAccessException translateExceptionIfPossible(RuntimeException exception);
}
```

The `translateExceptionIfPossible(...)` method receives a runtime exception. If the translator understands the error and can map it, it returns an appropriate `DataAccessException`. If the exception is unrelated to persistence or the translator does not recognize it, it can return `null`. Do not mechanically convert every application exception into a data access error; programming bugs or business errors should retain their true nature.

A good translator should:

- Accurately recognize backend-specific exceptions.
- Choose a Spring subtype that reflects the true error category.
- Keep the original exception as `cause` so error codes and stack traces are not lost.
- Return `null` when there is insufficient information to classify.
- Avoid mapping an unrecoverable data error to a transient error merely to trigger retries.

## 6. Translation via `@Repository`

Spring Framework includes `PersistenceExceptionTranslationPostProcessor`. This bean post-processor discovers beans implementing `PersistenceExceptionTranslator`, then applies an exception translation advisor to beans annotated with `@Repository`.

Example of a DAO using a storage library's native API:

```java
import org.springframework.stereotype.Repository;

@Repository
public class NativeCustomerDao {

    private final NativeCustomerStore store;

    public NativeCustomerDao(NativeCustomerStore store) {
        this.store = store;
    }

    public void put(Customer customer) {
        store.put(customer);
    }
}
```

When the bean is managed by Spring and the exception translation infrastructure is registered, native exceptions recognized by a translator can be translated into `DataAccessException` before reaching the caller. Beans outside this proxy mechanism or lacking a matching translator will continue throwing the original exception.

Spring Boot and Spring Data modules can register suitable repository/translation infrastructure via auto-configuration. When configuring a custom DAO or adapter manually, check whether the application context has the required translator and post-processor registered. Adding `@Repository` alone cannot guess how to translate an exception without a translator that understands it.

## 7. Exception Translation in Spring Data KeyValue

Spring Data KeyValue provides two directly relevant components:

- `KeyValuePersistenceExceptionTranslator` implements `PersistenceExceptionTranslator` and translates key-value store runtime exceptions into the `org.springframework.dao` hierarchy.
- `UncategorizedKeyValueException` is a subtype of `UncategorizedDataAccessException`, used when a resource error cannot be classified more specifically.

`KeyValueTemplate` provides `setExceptionTranslator(PersistenceExceptionTranslator)` to configure the translator used when converting `RuntimeException`s thrown during KeyValue operations. This lets the adapter throw backend-API exceptions while callers of the template receive exceptions from Spring's hierarchy.

Example configuring a template with the module's translator:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValuePersistenceExceptionTranslator;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@Configuration
public class KeyValueExceptionConfiguration {

    @Bean
    KeyValueOperations keyValueOperations(KeyValueAdapter adapter) {
        KeyValueTemplate template = new KeyValueTemplate(adapter);
        template.setExceptionTranslator(
                new KeyValuePersistenceExceptionTranslator());
        return template;
    }
}
```

The example above shows how to attach a translator to a template. If the application already uses a template pre-configured by Spring Data, inspect the existing translator before creating another template or overriding the configuration. Repositories need to reference the configured `KeyValueOperations` bean if they are to use the same translator.

With the Map adapter, many distributed backend failures such as network disconnects, cluster errors, or transaction failures will not occur because data resides in process memory. Even so, errors from mapping, the query engine, configuration, or custom adapter code can still happen. With Redis or external adapters, a specific translator can additionally recognize connection, timeout, serialization, or constraint errors reported by the backend.

## 8. Customizing a Translator for a Specific Backend

If an adapter uses a library with its own exceptions, you can write a translator to map known errors to appropriate Spring subtypes. The following example illustrates two hypothetical exception types provided by a backend SDK:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.dao.TransientDataAccessResourceException;
import org.springframework.dao.support.PersistenceExceptionTranslator;

public class StoreExceptionTranslator implements PersistenceExceptionTranslator {

    @Override
    public DataAccessException translateExceptionIfPossible(RuntimeException ex) {

        if (ex instanceof StoreDuplicateKeyException) {
            return new DuplicateKeyException(
                    "The key already exists in the store", ex);
        }

        if (ex instanceof StoreUnavailableException) {
            return new TransientDataAccessResourceException(
                    "The key-value store is temporarily unavailable", ex);
        }

        return null;
    }
}
```

`StoreDuplicateKeyException` and `StoreUnavailableException` are illustrative names and should be replaced with actual backend exceptions. `return null` means this translator does not recognize the exception; it is not meant to ignore or swallow errors.

Attaching a custom translator to the template:

```java
KeyValueTemplate template = new KeyValueTemplate(adapter);
template.setExceptionTranslator(new StoreExceptionTranslator());
```

If you also need to handle exceptions already classified by Spring beforehand, preserve the existing `DataAccessException` instead of wrapping it into another exception. In a multi-backend system, you can use multiple ordered translators or a composite translator; avoid letting an overly broad translator accidentally claim exceptions belonging to another library.

## 9. Handling by Error Category in the Service Layer

Services should catch specific subtypes when there is a clear business action. For example, when the backend can detect duplicate keys:

```java
import org.springframework.dao.DuplicateKeyException;
import org.springframework.stereotype.Service;

@Service
public class CustomerRegistrationService {

    private final CustomerRepository customers;

    public CustomerRegistrationService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer register(Customer customer) {
        try {
            return customers.save(customer);
        } catch (DuplicateKeyException ex) {
            throw new CustomerAlreadyExistsException(customer.getId(), ex);
        }
    }
}
```

`CustomerAlreadyExistsException` is an application-defined business exception. This translation only makes sense when the adapter/backend actually reports duplicate keys with an error mappable to `DuplicateKeyException`. With the Map adapter, if overwriting a key is valid adapter behavior, there is no basis to expect this exception to appear automatically.

Another example is optimistic locking failure when two threads update the same entity concurrently:

```java
try {
    customerRepository.save(updatedCustomer);
} catch (OptimisticLockingFailureException ex) {
    // Re-read the latest version, merge changes per business rules,
    // then decide whether to ask the user to try again or perform a controlled retry.
}
```

Do not blindly retry optimistic locking errors. Data updated concurrently by someone else may contain business changes that need to be preserved or merged.

## 10. Retry Policy: Transient Does Not Mean Infinite Retries

`TransientDataAccessException` indicates a potentially temporary error. When deciding whether to retry, check:

1. Is the operation idempotent? Does running it twice create two entities or execute side effects twice?
2. Could the backend have already completed the operation before the connection dropped?
3. Should retries occur at the transaction/use-case boundary or only for an individual statement?
4. Are there attempt limits, backoff, and jitter to avoid overwhelming the backend?
5. When attempts are exhausted, what error will the application return and what details will be recorded?

Suggested handling by category:

| Category | Appropriate Action |
| --- | --- |
| `TransientDataAccessException` | Bounded retry if the operation is safe to re-run; use backoff and monitor retry counts. |
| `RecoverableDataAccessException` | Perform the required recovery step, replace the resource/connection if needed, and retry the full transaction. |
| `NonTransientDataAccessException` | Do not retry as-is; fix the data, query, configuration, permissions, or API usage. |
| `UncategorizedDataAccessException` | Log the full cause, inspect the backend/adapter, and add a translator once the error type is understood. |

Do not hold onto a broken transaction or connection and repeat the same statement against a failed resource. For write operations that might execute twice, use an idempotency key, a business lock, or a backend state-check mechanism.

## 11. Preserving Cause and Diagnostic Information

`DataAccessException` extends `NestedRuntimeException`, providing methods such as `getRootCause()` and `getMostSpecificCause()`. When logging, preserve both the Spring exception and its cause so you retain classification context alongside storage-library details.

Example:

```java
try {
    customerRepository.save(customer);
} catch (DataAccessException ex) {
    Throwable rootCause = ex.getMostSpecificCause();

    log.error("Cannot persist customer id={}; rootCauseType={}",
            customer.getId(),
            rootCause.getClass().getName(),
            ex);

    throw ex;
}
```

If an exception has already been handled in the service layer, do not rethrow the original error as an unrelated new error. Keep `ex` as the cause when creating the business exception. Avoid logging the full entity payload if it contains tokens, personal information, or sensitive data.

## 12. Common Mistakes in Exception Translation

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Caller still receives the backend's native exception | No suitable translator, or the call path bypasses the template/proxy with translation | Check `PersistenceExceptionTranslator`, `KeyValueTemplate`, and repository configuration. |
| Errors are turned into `UncategorizedKeyValueException` | Translator cannot classify the specific exception | Inspect the cause and add a mapping for recognized backend exceptions. |
| `DuplicateKeyException` is never caught | Backend does not report duplicates or translator does not map that error | Verify uniqueness semantics and the actual translator. |
| Retries create duplicate data | Non-idempotent operation or backend already completed the first write | Use idempotency keys and retry at the appropriate boundary. |
| Business errors become persistence errors | Translator catches every `RuntimeException` without checking origin | Translate only backend exceptions; return `null` when unrecognized. |
| Root error details are lost | Creating a new `DataAccessException` without passing `cause` | Pass the original exception to the constructor accepting a `cause`. |
| Catching `DataAccessException` too broadly and returning a default result | Hides infrastructure failures and misleads callers into thinking the operation succeeded | Only handle subtypes with a clear action; propagate unhandled errors. |

## 13. Testing Exception Translation

Test the translator in isolation as well as through integration tests with `KeyValueTemplate`/repositories.

Testing a custom translator:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.dao.DuplicateKeyException;

class StoreExceptionTranslatorTest {

    private final StoreExceptionTranslator translator =
            new StoreExceptionTranslator();

    @Test
    void translatesDuplicateKeyException() {
        RuntimeException nativeException = new StoreDuplicateKeyException("duplicate");

        var translated = translator.translateExceptionIfPossible(nativeException);

        assertThat(translated).isInstanceOf(DuplicateKeyException.class);
        assertThat(translated.getCause()).isSameAs(nativeException);
    }

    @Test
    void leavesUnknownExceptionsUntranslated() {
        RuntimeException unknown = new IllegalStateException("application bug");

        assertThat(translator.translateExceptionIfPossible(unknown)).isNull();
    }
}
```

`StoreDuplicateKeyException` is a hypothetical backend exception in the example. The test verifies that the translator preserves the cause and does not mistakenly claim out-of-scope exceptions.

For integration tests, configure an adapter or test double to actively throw a native exception during an operation, then invoke it via `KeyValueTemplate`. Verify that the exception received by the caller is the expected Spring subtype and that its cause remains the native exception. Also test the case where the translator returns `null` to ensure errors are not silently swallowed.

## 14. Checklist for Using the `org.springframework.dao` Hierarchy

- Start from `DataAccessException` when general data access error handling is needed.
- Catch specific subtypes when there is a clear business or recovery action.
- Distinguish non-transient, transient, and recoverable errors before designing retries.
- Preserve `cause` when translating native exceptions to Spring or business exceptions.
- Use `PersistenceExceptionTranslator` to translate backend exceptions; do not translate arbitrary code bugs.
- For KeyValue, check `KeyValueTemplate.setExceptionTranslator(...)` and `KeyValuePersistenceExceptionTranslator`.
- Treat `UncategorizedKeyValueException` as a sign of an unclassified KeyValue error; inspect the root cause to diagnose it.
- Do not assume the Map adapter produces relational-database-style constraint errors.
- Ensure retries are bounded, idempotent, and executed at the proper transaction boundary.
- Write tests for known mappings, unrecognized exceptions, and cause preservation.

The `org.springframework.dao` hierarchy establishes a shared error contract between the data access layer and application code. Exception translation decouples services from backend-specific error APIs, while the transient/non-transient/recoverable taxonomy guides appropriate remediation. In Spring Data KeyValue, configure the translator properly on `KeyValueTemplate` or repository infrastructure, preserve the root cause, and retry only when both the operation and backend truly allow it.

## References

- [Spring Framework — DAO Support and Consistent Exception Hierarchy](https://docs.spring.io/spring-framework/reference/data-access/dao.html)
- [Spring Framework — `DataAccessException` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/DataAccessException.html)
- [Spring Framework — `PersistenceExceptionTranslator` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/support/PersistenceExceptionTranslator.html)
- [Spring Framework — `PersistenceExceptionTranslationPostProcessor` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/annotation/PersistenceExceptionTranslationPostProcessor.html)
- [Spring Data KeyValue — `KeyValuePersistenceExceptionTranslator` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValuePersistenceExceptionTranslator.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — `UncategorizedKeyValueException` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/UncategorizedKeyValueException.html)
