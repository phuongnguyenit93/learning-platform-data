# QueryCreationException or query lookup finding no implementation

## 1. Query creation errors differ from missing data

A repository that was detected can still fail initialization because Spring Data cannot find how to execute a method or cannot construct a valid query for it. Along many integration paths, the error surfaces as `QueryCreationException`, possibly wrapped in a bean creation error and then a service dependency error.

What needs diagnosing is not just the exception name, but three questions:

1. Which method is being processed?
2. Does the framework expect to execute it via a base implementation, a fragment, or a query?
3. If taking the query path, is the lookup strategy searching for a declared query or deriving a query from the name?

A valid query returning an empty list or `Optional.empty()` is not a query creation error. Similarly, a connection error or data error at execution time may belong to a different stage, even though the service ultimately receives no results either way.

In Spring Data Commons, query methods and query lookup are shared abstractions. Specific query syntax, keywords, mapping, validation, and query creation timing still depend on the module such as JPA, MongoDB, JDBC, or R2DBC.

## 2. Identify which execution branch a method enters

A repository proxy can combine multiple sources of behavior:

```text
Repository invocation
    -> base method or capability provided by the module
    -> composed custom fragment implementation
    -> default method with a body when applicable
    -> query method needing lookup or derivation
```

This diagram shows the sources of behavior, not a complete precedence algorithm applying to every signature. Composition, reserved methods, and query methods follow specific recognition rules.

For example:

| Declaration | Direction to inspect |
| --- | --- |
| `findById(id)` inherited from base repository | CRUD contract and module implementation |
| `findByEmail(email)` | Could be a derived query or a declared query |
| Method annotated with the module's `@Query` | Declared query and lookup strategy |
| `loadForTenant(id, tenantId)` belonging to a fragment | Was the fragment actually detected and composed? |
| Default method with a body calling other methods | Method body and inner calls |

If the fragment is not composed, a method the author regards as "already implemented" may be treated as a query method. When the framework tries to infer properties from the custom method name, the resulting error may look like a derived query failure.

Therefore, do not rename a custom business method just to stop the parser from failing before verifying whether it should go through the parser at all.

## 3. Understand the three query lookup strategies

Spring Data defines keys in `QueryLookupStrategy.Key`. Support and configuration for each key must be confirmed for the module in use.

| Strategy | Main meaning | Notable failure mode |
| --- | --- | --- |
| `CREATE` | Build query from method name via the module's mechanism | Name, property, operator, or signature cannot form a query |
| `USE_DECLARED_QUERY` | Look up a declared query via mechanisms supported by the module | No matching declared query or invalid declared query |
| `CREATE_IF_NOT_FOUND` | Look up a declared query; if absent, try deriving from method name | Declared query is broken, or the name-derivation branch also fails |

`CREATE_IF_NOT_FOUND` is a common default in Spring Data repository configurations. Still, verify actual settings and capabilities rather than assuming every module/API supports all strategies identically.

### Missing query vs. existing but invalid query

In the declared-query branch, distinguish two situations:

- **No declaration found:** a strategy with fallback can move on to deriving a query from the name.
- **Declaration found but fails creation/validation:** do not expect the framework to skip an invalid query and silently fall back to a derived query.

For instance, a JPA `@Query` with invalid JPQL still needs fixing. Fallback is not a mechanism to hide syntax errors in a selected query.

### JPA-specific configuration example

```java
@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
    basePackageClasses = CustomerRepository.class,
    queryLookupStrategy = QueryLookupStrategy.Key.USE_DECLARED_QUERY
)
class CustomerRepositoryConfiguration {
}
```

This example uses `org.springframework.data.repository.query.QueryLookupStrategy`, omitting other imports. The configuration class must be loaded and suitable JPA infrastructure supplied.

With this configuration, even a syntactically valid derivable method like `findByEmail` still requires a declared query through a supported mechanism. Crafting a grammatically valid method name will not satisfy the `USE_DECLARED_QUERY` strategy.

## 4. Read the exception from the method down to the specific cause

An error chain can be visualized as:

```text
Could not create service due to missing working dependency
    -> could not create repository
    -> could not create query for a specific Java method
    -> could not resolve property or declared query is invalid
```

Exception class names and wrapper depth depend on the module and execution path. An error chain does not need to match the diagram literally before starting diagnosis.

Details worth recording:

- Full name of the repository interface.
- Method signature, including parameters and return type.
- Domain type and module processing the method.
- Effective query lookup strategy.
- Chosen query source: annotation, named query, or derived query.
- Root cause directly explaining the unprocessable part.

`QueryCreationException` indicates the query-creation path, not a complete diagnosis. Reading the cause helps distinguish bad property paths, missing parameters, wrong query language, or features unsupported by the module.

## 5. Derived query branch: right intent, possibly wrong model

### 5.1. Typos and Java property names

Suppose the model has `email` but the method is:

```java
Optional<Customer> findByEamil(String email);
```

The parser cannot find a matching property. An error such as `PropertyReferenceException` may appear directly or inside the cause chain of a query creation error.

Fix the name to match the Java property:

```java
Optional<Customer> findByEmail(String email);
```

If data is stored under `email_address` while the Java property is `emailAddress`, the derived query still relies on `EmailAddress`, not directly on the column or storage field name.

### 5.2. Nested paths and shadowing fields

A model might simultaneously contain:

```text
Customer.addressZipCode
Customer.address.zipCode
```

`findByAddressZipCode` can be interpreted as the direct property when that property exists. To delimit the path explicitly, you can use:

```java
List<Customer> findByAddress_ZipCode(String zipCode);
```

Some errors arise because the parser takes a different camel-case branch than intended, such as matching `addressZip` before examining the rest. Do not just append more words to the method name without checking the actual resolved path.

Even when the parser accepts the Java path, the module may still not support querying across that mapping. Successful parsing and building a datastore query are two separate checks.

### 5.3. Signature does not match the predicate

For example, a method specifies two conditions yet takes only one value:

```java
List<Customer> findByEmailAndStatus(String email);
```

The property names may be right, yet the signature lacks data for the predicate. The method needs corresponding parameters or a revised query requirement.

Other cases include:

- `Between` lacking two suitable values.
- `IsNull` given an unnecessary predicate parameter.
- `In` using a parameter type the module rejects.
- Confusing `Pageable` or `Sort` with values bound to filter conditions.
- Operator incompatible with the property type or unsupported by the store.

Not every signature error produces the same exception or fails at the same time. Read the module's concrete cause instead of only counting parameters by eye.

## 6. Declared query branch: verify the right language and right annotation

### 6.1. JPA example with named parameters

```java
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

interface CustomerRepository extends JpaRepository<Customer, Long> {

    @Query("""
        select c from Customer c
        where c.tenantId = :tenantId and c.email = :email
        """)
    Optional<Customer> findForTenantByEmail(
        @Param("tenantId") String tenantId,
        @Param("email") String email
    );
}
```

This example uses JPQL, assuming an entity named `Customer` with corresponding properties and Java supporting text blocks. Remaining imports and mapping are omitted.

The `@Query` annotation belongs to a specific module. JPA's annotation is not a universal query annotation shared across MongoDB or R2DBC repositories.

### 6.2. JPQL uses entities and properties, not SQL table names

The following is SQL, not JPQL:

```sql
select * from customer where email_address = :email
```

If placed in a query configured as JPQL, the provider may fail to build the query. There are two different design paths:

- Write JPQL using proper entity names and Java properties.
- Deliberately use a native query where supported by the module, with appropriate configuration and result mapping.

Switching to a native query solely to bypass parser errors does not guarantee the SQL is valid. Schema, table name, dialect syntax, or result mapping errors may surface only when the datastore executes it.

If an entity uses a custom name via annotation, the JPQL name must match that entity name. Do not assume the entity name always equals the table name or simple class name.

### 6.3. Parameter binding must be consistent

Check parameter names in the query against `@Param`, positional parameter numbers, and special repository API parameters. Do not mix binding styles arbitrarily.

A refactoring that renames an annotated parameter while leaving the query untouched can break query creation. Using `@Param` explicitly in the example keeps intent independent of whether Java parameter names are preserved in the compiled artifact.

Return types must also fit the selection shape. Queries returning scalars, entities, or DTOs cannot be swapped simply by editing the method signature. Some projection/constructor errors are caught early, while others appear only when actual results arrive.

## 7. Named query not found

In Spring Data JPA, a common convention for named queries is the simple domain class name combined with the method name, such as `Customer.findByEmail`. Applications can also select an explicit named query via the corresponding API.

JPA declaration example:

```java
@NamedQuery(
    name = "Customer.findByEmail",
    query = "select c from Customer c where c.email = ?1"
)
@Entity
class Customer {
    // ID, properties, and constructor per JPA mapping.
}
```

When a named query is not found, inspect:

1. Does the declared name match the name the repository looks up?
2. Does the entity or named query declaration actually belong to the persistence unit?
3. Are query configuration resources present in the artifact and in the location the module actually loads?
4. Is the repository using a different entity manager factory from where the named query is registered?
5. Is another annotation or setting selecting a different explicit query name?

With `USE_DECLARED_QUERY`, a missing declared query must be resolved directly. With a fallback strategy, the method might continue running via a derived query, making the missing named query hard to spot if you only check that the application starts.

If business logic relies on that specific declared query, tests should verify its behavior and specific conditions rather than relying merely on whether the method returns data.

## 8. Custom method not wired to a fragment

### 8.1. A method without `By` may not be a derived query at all

Suppose a repository needs a tenant-scoped customer lookup:

```java
interface CustomerScopedAccess {
    Optional<Customer> loadForTenant(Long id, String tenantId);
}
```

```java
interface CustomerRepository
        extends JpaRepository<Customer, Long>, CustomerScopedAccess {
}
```

An implementation following the default fragment convention could be:

```java
class CustomerScopedAccessImpl implements CustomerScopedAccess {

    private final EntityManager entityManager;

    CustomerScopedAccessImpl(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Override
    public Optional<Customer> loadForTenant(Long id, String tenantId) {
        return entityManager.createQuery("""
                select c from Customer c
                where c.id = :id and c.tenantId = :tenantId
                """, Customer.class)
            .setParameter("id", id)
            .setParameter("tenantId", tenantId)
            .getResultList()
            .stream()
            .findFirst();
    }
}
```

Imports are omitted; `EntityManager` belongs to the appropriate persistence API and must connect to the right persistence unit. Results are fetched as a list and then turned into an in-memory Java stream. The model assumes unique IDs; access control remains the responsibility of business design.

### 8.2. When the implementation is not composed

When `CustomerScopedAccessImpl` is not found or not composed properly, the framework may treat `loadForTenant` as a query method. On the name-derivation branch, the message may say it cannot find a property inferred from the method name. On the declared-query-only branch, the error may be that no corresponding declared query exists.

Items to inspect:

- Does the repository actually extend the fragment interface?
- Does the implementation implement the right interface and signature?
- Does the name and postfix match fragment configuration?
- Do packages and runtime classpath allow discovering the implementation?
- Are multiple implementations or bean names causing unintended selection?
- Are the implementation's dependencies created properly?

Do not turn `loadForTenant` into a very long derived query name just to hide the fact that the fragment was not detected. If you choose to switch completely to a derived query or `@Query`, let that be an intentional design decision and re-verify it.

Nor should you assume adding `@Repository` to any class makes repository composition wire it automatically. Fragment discovery rules and module configuration determine the actual composition path.

## 9. Content query is valid, but count query is wrong

A method returning `Page<T>` may require a count query to provide total metadata. For complex queries, creating or validating the count query can be the point of failure even when the content query looks valid.

A JPA example can declare both parts explicitly:

```java
@Query(
    value = "select c from Customer c where c.status = :status",
    countQuery = "select count(c) from Customer c where c.status = :status"
)
Page<Customer> findPageForStatus(
    @Param("status") String status,
    Pageable pageable
);
```

This simple example shows that the two queries must be consistent. With joins, distinct, grouping, or native queries, determine which business unit the total is counting. A count query that runs without error yet counts the wrong thing is still a bug.

If the UI only needs to know whether more data exists, `Slice` can be a suitable alternative contract. However, do not switch `Page` to `Slice` merely to drop a broken count query when the product still needs an accurate total.

## 10. Error timing and differences across stores

| Stage | Possible errors | Verification direction |
| --- | --- | --- |
| Creating repository or query object | Declared query not found, bad property path, mismatched signature | Inspect method and lookup strategy |
| Provider validation | Invalid JPQL, select type, or mapping | Read provider and model causes |
| First call under deferred bootstrap | Query was not built eagerly | Invoke the method in an appropriate test |
| Execution on datastore | SQL/native syntax, collection/schema, permissions, or connection | Inspect actual operation and store error |
| Reading and converting results | Incompatible DTO constructor, converter, or return type | Test with non-empty results |

Not every query error is a `QueryCreationException`. Some queries are constructed cleanly yet fail only when executed against real data or a real datastore.

With reactive repositories, execution errors may only emit when the publisher is subscribed. Creating a `Mono`/`Flux` does not prove the query runs successfully. Under lazy bootstrap in other models, errors can also be deferred until first call.

A keyword recognized by the Commons parser does not guarantee every store's query creator supports it. Distinguish name grammar errors, mapping errors, and module capability limits to choose the right fix.

## 11. Evidence-based diagnostic workflow

### Step 1: Isolate the exact method

Extract the method signature from the exception, confirming the repository and domain type. If multiple stores exist, identify which factory is processing it.

### Step 2: Determine the intended implementation source

Does the method belong to CRUD, a fragment, a default method, or a query? If a fragment should handle it yet query lookup appears, check composition first.

### Step 3: Confirm the effective lookup strategy

Inspect the configuration that is actually loaded. Do not infer the strategy solely from a configuration class in source that is excluded by a profile or scan scope.

### Step 4: Follow the selected branch

For derived queries, check property paths, keywords, parameters, and return type. For declared queries, check the right module's annotation, named query, syntax, binding, and result mapping.

### Step 5: Distinguish missing declarations from invalid declarations

A missing query may allow fallback; a query already selected that is invalid must be fixed at its source. Do not rely on fallback to ignore errors.

### Step 6: Reproduce in an appropriately small scope

Use the relevant repository and model along with the required test store infrastructure. Keep data capable of proving important conditions such as tenant, status, and cardinality.

### Step 7: Verify both initialization and behavior

A context or repository initializing successfully is only one milestone. Call the method with representative data to verify results, parameters, and edge cases. For methods returning `Page`, verify both content and total count.

## 12. Tests that help distinguish causes

### Parser test for method names

You can use `PartTree` to test Java names and paths in a unit test:

```java
assertThrows(
    PropertyReferenceException.class,
    () -> new PartTree("findByTenantIdAndEamil", Customer.class)
);
```

This example uses Spring Data Commons' parser API and JUnit Jupiter, assuming the model has `tenantId` and `email`. This test does not validate JPQL, does not look up named queries, and does not prove a fragment is composed.

### Repository integration test

For JPA, a slice test like `@DataJpaTest` can help verify queries and mapping if the model, scanning, and infrastructure match. For other stores, use the corresponding module's testing support.

Contrasting data should include two customers with the same email across two tenants so a query forgetting the tenant filter is caught. If a method returns a single element, ensure the data establishes uniqueness; multiple results at execution time are a cardinality issue, not necessarily a query lookup error.

For paginated queries, you can check:

```java
assertThat(page.getContent())
    .extracting(Customer::getId)
    .containsExactlyElementsOf(expectedIds);

assertThat(page.getTotalElements()).isEqualTo(expectedTotal);
```

The example illustrates assertions only, assuming query ordering is defined and fixtures are prepared. There is no need to compare all generated SQL when the goal is query behavior.

### Context test for lookup strategy

If the design intentionally requires `USE_DECLARED_QUERY`, create an isolated test configuration proving a method lacking a declaration is caught. Confirm the actual cause is the missing query, not an unavailable test database.

Intentionally broken repository fixtures should be isolated from other tests' scans. Do not let one broken interface cause every test context to fail unintentionally.

## 13. Fixes that tend to mask the cause

| Fix | What can be masked |
| --- | --- |
| Switching everything to `CREATE_IF_NOT_FOUND` | A required named query is missing |
| Adding `@Query` to a method belonging to a fragment | Composition remains broken; other custom logic is unwired |
| Turning invalid JPQL into a native query without verification | Errors shift to runtime or result mapping |
| Changing every return type to `List` | Cardinality and API contract are altered |
| Enabling lazy bootstrap to get past startup | Query failure merely moves to first call |
| Only mocking repositories in tests | Actual query lookup and validation never run |
| Widening package scan very broadly | Can pull in unintended configurations, repositories, or implementations |
| Catching all exceptions and returning an empty list | System errors get mistaken for empty data |

Fix the specific failing branch, preserve data contracts, and verify with suitable tests. A change that lets the application start does not prove the query uses the intended implementation.

## 14. Practical scenario

A JPA repository recently switched to `USE_DECLARED_QUERY`. It has three methods:

1. `findByEmail` previously worked via derived query but has no declared query yet.
2. `findForTenantByEmail` has `@Query`, yet uses SQL column names in JPQL.
3. `loadForTenant` belongs to a fragment, yet its implementation was moved outside the discovery scope.

The three methods can make the repository fail for three different reasons:

- The first method does not satisfy the declared-query-only strategy.
- The second method has a selected query, yet its body uses the wrong language or mapping.
- The third method should have a custom implementation, yet fell into query lookup.

The fix must decide the explicit policy for each method: add a declaration or choose a suitable strategy, fix the JPQL, and restore fragment composition. No single general annotation can substitute for all three decisions.

## 15. Practice exercise

An application reports `QueryCreationException` during repository creation. Logs mention a custom method and a nonexistent property name. The team proposes renaming the method to `findBy...`, whereas the original design already included a fragment containing tenant logic. At the same time, an old named query went missing from the persistence unit and a paginated query reports an inaccurate total.

Determine:

1. What evidence shows the custom method is mistakenly being treated as a query method?
2. When is fallback valid behavior, and when does it hide a missing declared query?
3. How to separate content query errors from count query errors and returned data bugs?
4. Which tests verify the parser, which verify composition, and which require a real store?
5. Why should you not turn every error into an empty list or merely defer the error to first invocation?

A solid solution must trace the intended implementation source and lookup strategy, then prove the final query enforces the right business conditions.

## 16. Key takeaways

`QueryCreationException` is a starting point to locate the failing method and cause, not a conclusion that every error stems from method names. Query lookup can fail due to a missing declaration, an invalid declaration, an invalid derived query, or an uncomposed fragment routing a method down the wrong branch.

Effective diagnosis identifies the implementation source, lookup strategy, and capabilities of the module in use. Even after the repository initializes, you must still verify results, bindings, cardinality, and pagination metadata on the real store access path.
