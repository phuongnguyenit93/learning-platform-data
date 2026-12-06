# Translating Data Access Errors to DataAccessException

In a Spring application, MyBatis-Spring can translate many errors raised when executing Mappers into Spring's `DataAccessException` hierarchy. This allows services to handle error categories such as duplicate keys or connection failures without coupling directly to each database vendor's JDBC error codes.

This mechanism primarily sits along the execution path through `SqlSessionTemplate` and `MyBatisExceptionTranslator`. It does not fix broken SQL, does not decide how business logic should respond, and does not guarantee every exception from every location is converted into the exact same type.

## 1. Why Is a Unified Exception Hierarchy Needed?

A data access error can pass through multiple layers:

```text
Database reports error
    --> JDBC driver creates SQLException
    --> MyBatis wraps execution context
    --> MyBatis-Spring translates error
    --> service receives appropriate DataAccessException
```

If a service depends directly on one driver's error codes or messages, business code easily becomes brittle and hard to test. For example, in the exact same duplicate-key scenario, two databases can produce different vendor codes.

Spring organizes data access errors into categories with relatively stable meaning. Integration libraries can use this hierarchy so applications have a more consistent way to classify failures.

However, that consistency does not eliminate every difference across databases. The exact exception subtype still depends on the information provided by the driver and the translation strategy in use.

## 2. What Is DataAccessException?

`org.springframework.dao.DataAccessException` is the root class of Spring's data access exception hierarchy. It is a runtime exception, so callers are not forced to declare `throws` on every repository or service method.

Part of the hierarchy can be visualized as:

```text
DataAccessException
    +-- NonTransientDataAccessException
    |       +-- DataIntegrityViolationException
    |       |       +-- DuplicateKeyException
    |       +-- other non-transient error groups
    |
    +-- TransientDataAccessException
    |       +-- error groups potentially related to transient conditions
    |
    +-- other groups per Spring classification
```

You do not need to memorize the entire inheritance tree to use it effectively. What matters is handling errors at a specific enough level for application decisions while preserving the root cause for diagnostics.

The `Transient` group name is not a promise that "simply retrying will succeed." It is a classification hint; whether to retry still depends on the unit of work, idempotency, and transaction state.

## 3. Exception Translation Flow in MyBatis-Spring

Spring-managed Mappers are normally invoked through `SqlSessionTemplate`. When MyBatis execution throws an error recognized by the translation mechanism, the template delegates it to `MyBatisExceptionTranslator`.

```text
Service
    |
    +-- Mapper proxy
            |
            +-- SqlSessionTemplate
                    |
                    +-- MyBatis / JDBC raises error
                    |
                    +-- MyBatisExceptionTranslator
                            |
                            +-- Spring SQLException translator
                            |
                            +-- DataAccessException or appropriate type
```

For SQL errors, the translator inspects JDBC error information, such as error codes, SQLState, or exception types according to the configured strategy. From there, it attempts to classify the failure into a corresponding Spring exception.

If no specific subtype matches, the application may receive a more general exception. For internal MyBatis errors that cannot be classified as specific SQL failures, `MyBatisSystemException` is one type that can appear along MyBatis-Spring's translation path.

Do not look solely at the outermost exception name and ignore the cause chain. Details about the statement, driver error, and violated constraint usually remain inside the exception or its retained causes.

## 4. Calls Must Pass Through the Integration Infrastructure Properly

In a typical configuration:

```java
@Configuration
@MapperScan(
        basePackages = "example.persistence.mapper",
        sqlSessionTemplateRef = "appSqlSessionTemplate"
)
public class MapperConfig {

    @Bean("appSqlSessionTemplate")
    public SqlSessionTemplate appSqlSessionTemplate(
            @Qualifier("appSqlSessionFactory")
            SqlSessionFactory sqlSessionFactory) {
        return new SqlSessionTemplate(sqlSessionFactory);
    }
}
```

This snippet assumes `appSqlSessionFactory` has already been created and uses the right data source. The configuration classes belong to Spring and MyBatis-Spring; injected Mappers will use the specified template.

A standard `SqlSessionTemplate` already includes default exception translation. There is no need to add `@Repository` to every Mapper interface just to enable exception translation on calls passing through the template.

If a service opens a `SqlSession` directly from the factory and calls a Mapper through that separate path, do not expect all `SqlSessionTemplate` behaviors to apply automatically. In Spring applications, prefer container-managed Mappers to keep session management, transactions, and exception handling consistent.

When using the MyBatis Spring Boot starter, the corresponding components may be auto-configured. Verify which factory and template Mappers actually use, rather than adding a custom template bean without linking Mappers to it.

## 5. Common Error Categories

| Situation | Possible Spring Type | How to Interpret |
|---|---|---|
| Unique constraint violation | `DuplicateKeyException` or broader integrity violation group | Cannot insert/update due to data constraint |
| Foreign key, `NOT NULL`, or other constraint violation | `DataIntegrityViolationException` | Data or operation ordering violates constraint |
| Invalid SQL or mismatched structural reference | `BadSqlGrammarException` when recognized | Check SQL, table/column names, and schema alignment |
| Unable to acquire connection | Resource error group, possibly including `CannotGetJdbcConnectionException` | Check data source, pool, driver, and connectivity |
| Query execution timeout | `QueryTimeoutException` when recognized | Inspect timeouts, locks, and SQL execution time |
| Lock acquisition failure or concurrency conflict | Categories such as `CannotAcquireLockException` depending on error info | Check transactions, lock order, and retry feasibility |
| MyBatis error not translatable to a specific SQL error | Possibly `MyBatisSystemException` | Inspect root cause, mapping, parameter types, and config |

This table lists common possibilities, not a rigid one-to-one mapping between every database error code and a single Java class. Do not write business code assuming every driver maps a given constraint to the exact same detailed subclass.

`DuplicateKeyException` is a specific case within `DataIntegrityViolationException`. If the parent class is caught first, a subsequent catch block for the subclass becomes unreachable; in Java, `catch` block ordering must respect inheritance.

## 6. Example: Converting a Duplicate Code Error to a Business Exception

Suppose the `product` table has a database-generated ID and a unique constraint on business field `code`. The insert Mapper does not take an ID from the caller:

```java
public interface ProductMapper {
    int insert(@Param("code") String code,
               @Param("name") String name);
}
```

```xml
<mapper namespace="example.persistence.mapper.ProductMapper">
    <insert id="insert">
        INSERT INTO product (code, name)
        VALUES (#{code}, #{name})
    </insert>
</mapper>
```

A service can convert a classified data error into a domain-specific exception:

```java
public class ProductCodeAlreadyExistsException extends RuntimeException {
    public ProductCodeAlreadyExistsException(String code, Throwable cause) {
        super("Product code already exists: " + code, cause);
    }
}
```

```java
@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional
    public void create(String code, String name) {
        try {
            productMapper.insert(code, name);
        } catch (DuplicateKeyException ex) {
            throw new ProductCodeAlreadyExistsException(code, ex);
        }
    }
}
```

`DuplicateKeyException` belongs to `org.springframework.dao`; the service and transaction annotations belong to Spring. The example assumes duplicate-key errors from this statement are properly recognized and the business constraint being handled is the product code.

If a statement can trigger multiple distinct unique constraints with different meanings, do not map every duplicate-key error to "product code already exists." Classify based on the operation contract and reliable constraint details available to the application.

Retaining `cause` allows operations teams to trace the original error. The API layer can map the business exception to an appropriate response without exposing SQL, schema details, or full stack traces to end users.

## 7. How Do Exception Translation and Rollback Relate?

`DataAccessException` is a runtime exception. When it propagates out of a method managed by a `@Transactional` proxy, Spring's default rollback rules normally apply.

```java
@Transactional
public void createProductAndAudit(...) {
    productMapper.insert(...);
    auditMapper.insert(...); // If a runtime error propagates out, the transaction rolls back.
}
```

This assumes both Mappers use the right transactional resource and the database supports transactions for those operations. Exception translation cannot fix a Mapper using a different data source from the transaction manager.

### 7.1. Catching and Swallowing Errors Can Change Transaction Outcomes

```java
@Transactional
public void create(...) {
    try {
        productMapper.insert(...);
    } catch (DataAccessException ex) {
        // Only logs and returns normally.
    }
}
```

If code hides the failure signal, the transaction proxy may not have the same basis to roll back as when the error propagates out. Actual state also depends on the error and database behavior; some SQL errors leave the transaction unable to proceed.

Do not treat "catching an exception" as "the transaction is healthy and can keep running more statements." Decide explicitly: fail the whole unit of work, mark rollback, or design another appropriate transaction boundary.

### 7.2. Wrapping in a Checked Exception Requires Reviewing Rollback

If you convert `DataAccessException` into a checked exception, default rollback rules may behave differently. When business logic requires that checked exception to roll back, declare an explicit rule such as `rollbackFor` for the required exception type.

Do not add broad rollback rules just to mask a misconfigured data source. First verify that all operations share the intended transaction.

## 8. Do Not Use Message Substrings as a Primary Contract

A fragile handling pattern looks like:

```java
if (ex.getMessage().contains("duplicate")) {
    // Treat as duplicate code error.
}
```

Messages can change across drivers, versions, locales, or exception wrappers. A single word in a message is also insufficient to tell which business constraint was violated.

Prefer using the classified exception type for general decisions. When distinguishing specific constraints is necessary, design a persistence-layer handler relying on structured error metadata or conventions verified for the target database system.

Services should not scatter SQLState, vendor code, and constraint-name parsing across many places. Isolating those details makes driver or schema changes easier to manage.

## 9. Not Every Mapper Error Is a Translated SQL Error

Distinguish the following cases:

- Statement not found due to wrong namespace or ID.
- Missing parameter name or invalid dynamic SQL expression.
- Result mapping mismatch with constructor or property types.
- Java code in the service throwing `NullPointerException`.
- Errors occurring before the call enters template execution.

Some MyBatis errors passing through translation can become `MyBatisSystemException`; errors on other paths may remain in their original form. Do not write a contract assuming "every exception from a service method calling a Mapper is a `DataAccessException`."

Likewise, an `UPDATE` returning zero rows does not automatically become an exception. The service must interpret that count according to business rules if "no rows updated" constitutes a failure.

For single-row queries returning no results, MyBatis may return `null` depending on the API and mapping used. Do not assume it throws the same exception type as another library's single-result query API.

## 10. Retries Need Their Own Policy

An error in the transient category may suggest retry eligibility, yet retries must be designed at the unit-of-work level:

- Determine whether the current transaction already requires rollback.
- If retrying, use an appropriate fresh transaction boundary rather than continuing arbitrarily on a failed transaction.
- Cap the number of attempts and apply backoff suited to the error type.
- Verify idempotency of side effects such as writing records, emitting events, or calling external systems.
- Never retry malformed SQL errors or constraint violations simply because they also inherit from `DataAccessException`.

In particular, after a connection failure during commit, the application may need to clarify completion status before repeating an operation with side effects. A broad exception class name alone is not enough to decide to rerun the entire call.

## 11. When Should You Customize the Translator?

Default configuration is usually the right starting point. Consider customization only when real errors are misclassified or when the project requires a specific JDBC translation strategy.

`SqlSessionTemplate` can accept a custom `PersistenceExceptionTranslator` upon construction. `MyBatisExceptionTranslator` is MyBatis-Spring's implementation serving this integration path.

When replacing or customizing, follow these guidelines:

- Do not lose the original exception or essential diagnostic context.
- Translate only errors the translator actually recognizes; do not map every runtime exception to one generic business error.
- Verify output exception types against the real driver and schema.
- Ensure Mappers actually use the template configured with the custom translator.

Do not create a custom translator in services merely to wrap every error into one "database error" message. That reduces the ability to distinguish programming bugs, constraint violations, and infrastructure outages.

## 12. Testing Exception Translation Behavior

An integration test should use a real Mapper, a real template, and a database representative of deployment. Useful scenarios to verify include:

| Scenario | What to Confirm |
|---|---|
| Insert violating unique business key | Exception belongs to expected data category and original cause is preserved |
| Foreign key or `NOT NULL` violation | Not misclassified as duplicate business code |
| Error on second write in a transactional service | First write is rolled back when error propagates per policy |
| Mapper with wrong XML namespace | Configuration error is diagnosable, not hidden behind a generic business error |
| Service converts data error into business runtime exception | Proper response and rollback rules still hold |

If the test environment uses a different database engine than production, do not treat detailed subclass checks in the test engine as proof for the deployment driver. Verify critical classifications on a representative target engine.

Do not mock a Mapper to throw `DuplicateKeyException` and treat that as proof that MyBatis-Spring translates JDBC errors properly. Mocks are useful for service logic; translation requires a test passing through the real data access layer.

## 13. Usage in Application Code

Route Mappers through MyBatis-Spring, handle specific data errors where business rules define a clear decision, and preserve the original cause. Errors that should fail the entire unit of work should propagate across the transaction boundary according to configured policy.

`DataAccessException` unifies error handling language across data access technologies. Its value lies in classification and context preservation, while deciding what messages to expose, how to roll back, and whether to retry must still be designed around the application's actual behavior.
