# Testing Fragments, Method Conflicts, and Multi-Store Repositories

## 1. A Repository Proxy Can Be Composed of Multiple Parts

A repository does not necessarily consist only of CRUD and derived queries. It can combine a module's base implementation, additional capabilities, and one or more application-provided fragments. When multiple datastores are present, you must also establish which factory created that repository and which store's infrastructure it uses.

Therefore, testing needs to answer distinct questions separately:

1. Is the logic inside the fragment right?
2. Does Spring Data detect and compose the right fragment into the repository proxy?
3. If multiple components provide the same signature, where is the call routed?
4. When multiple stores coexist, does each repository bind to the right module, mapping, and resources?

Spring Data Commons provides the repository composition model and shared abstractions. Entity mapping, queries, transactions, and operation execution still depend on modules such as JPA, MongoDB, JDBC, or R2DBC. A test passing on JPA does not automatically prove the same design will run properly on MongoDB.

## 2. Distinguish Testing Levels

| Testing level | Evidence provided | What it does not yet prove |
| --- | --- | --- |
| Fragment implementation unit test | Input validation, business processing, and interaction with dependencies | That the repository factory discovered the fragment |
| Composition test with real repository | Proxy routes calls to the right implementation | That every query in the fragment is right against the datastore |
| Per-store integration test | Store mapping, queries, and write/read operations work | That simultaneous multi-store configuration is unambiguous |
| Multi-store context test | Repositories initialize together and wire to the right infrastructure | That atomic transactions span all stores |
| Multi-store business flow test | Side effects and failures between steps are handled per design | That every error path outside test scope is covered |

Mocking the repository at the service layer is useful to check that the service calls the right API. It does not test fragment composition, precedence order, or repository factory selection. When testing those mechanisms is the goal, invoke the real repository bean in an appropriate configuration.

## 3. Testing an Isolated Fragment's Logic

### 3.1. Fragment Contract and Dependencies

Suppose an application allows searching customers within a tenant scope. The fragment checks the tenant, trims prefix whitespace, and skips querying if there is no search term:

```java
record CustomerSummary(Long id, String name) {
}

interface CustomerSearch {
    List<CustomerSummary> searchVisible(String tenantId, String prefix);
}

interface CustomerSearchOperations {
    List<CustomerSummary> findVisibleByPrefix(
        String tenantId, String prefix
    );
}
```

```java
class CustomerSearchImpl implements CustomerSearch {

    private final CustomerSearchOperations operations;

    CustomerSearchImpl(CustomerSearchOperations operations) {
        this.operations = operations;
    }

    @Override
    public List<CustomerSummary> searchVisible(
            String tenantId, String prefix) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant");
        }

        String normalized = prefix == null ? "" : prefix.strip();
        if (normalized.isEmpty()) {
            return List.of();
        }

        return operations.findVisibleByPrefix(tenantId, normalized);
    }
}
```

`CustomerSearchOperations` is an application-defined dependency, not a Spring Data Commons API. Its implementation must use a query suited to the real store and apply the tenant condition properly.

Passing `tenantId` into the fragment does not replace access-control checks. Services or security mechanisms must still verify that the caller is permitted to access that tenant.

### 3.2. Unit Tests for Key Conditions

Example using JUnit Jupiter, Mockito, and AssertJ; common imports are omitted:

```java
class CustomerSearchImplTest {

    private final CustomerSearchOperations operations =
        mock(CustomerSearchOperations.class);

    private final CustomerSearchImpl fragment =
        new CustomerSearchImpl(operations);

    @Test
    void rejectsMissingTenantBeforeQuerying() {
        assertThrows(
            IllegalArgumentException.class,
            () -> fragment.searchVisible(" ", "Lan")
        );

        verifyNoInteractions(operations);
    }

    @Test
    void skipsQueryForBlankPrefix() {
        assertThat(fragment.searchVisible("tenant-a", "  "))
            .isEmpty();

        verifyNoInteractions(operations);
    }

    @Test
    void passesTenantAndNormalizedPrefix() {
        var expected = List.of(new CustomerSummary(7L, "Lan"));
        when(operations.findVisibleByPrefix("tenant-a", "Lan"))
            .thenReturn(expected);

        var actual = fragment.searchVisible("tenant-a", "  Lan  ");

        assertThat(actual).containsExactlyElementsOf(expected);
        verify(operations).findVisibleByPrefix("tenant-a", "Lan");
    }
}
```

These tests protect the policy of not querying when input is missing and verify how conditions are passed down to the dependency. They do not prove the real query filters by tenant. Integration tests need two customers with the same name in different tenants to catch a dependency that omits that filter condition.

You do not need to boot the entire application to test these pure Java rules. At the same time, calling `new CustomerSearchImpl(...)` directly must not be taken as proof that Spring Data composed the fragment successfully.

## 4. Testing Implementation Discovery and Repository Composition

A repository can declare a fragment alongside CRUD:

```java
interface CustomerRepository
        extends CrudRepository<Customer, Long>, CustomerSearch {
}
```

Under normal fragment conventions, interface `CustomerSearch` pairs with implementation `CustomerSearchImpl` when using the default `Impl` suffix. The suffix can be configured differently; package, bean names, and scan configuration also affect implementation lookup.

Composition tests should:

1. Load the repository factory of the module under test.
2. Register domain mapping, infrastructure, and the fragment's dependencies.
3. Let the actual fragment-discovery mechanism used by the application participate.
4. Inject `CustomerRepository`, then call `searchVisible()` through that proxy.
5. Verify fragment behavior and the required query results.

If a test builds a proxy directly with a factory and passes the implementation manually, it can verify composition without verifying package-scanning lookup conventions. State the goal explicitly so you do not overlook configuration that production relies on.

With Spring Boot and JPA, a test slice such as `@DataJpaTest` can be used for JPA repositories when scanning, entity mapping, and custom dependencies are configured completely. Do not assume a test slice automatically discovers every service outside its slice scope; you may need to explicitly import configuration or supply test dependencies.

The fragment model consists of an extension interface implemented and composed into the repository. Do not confuse it with simply creating a class named after the repository plus a suffix and assuming custom methods are automatically wired. Tests must align with the composition model the application chose.

## 5. Method Conflicts: Classify Them First

| Scenario | Nature | Appropriate place to test |
| --- | --- | --- |
| Two fragments share the same name and compatible signature | Multiple candidate implementations in composition | Test calling through the repository proxy |
| Fragment has a signature matching a base method like `save` | Intentional or accidental override of base behavior | Test that fragment is invoked and verify save semantics |
| Two methods share a name but differ in valid parameters | Overloading, not necessarily a conflict | Test that the right signature is invoked |
| Same signature with incompatible return types | Java type-system error | Compiler catches before Spring runs |
| Generic methods sharing erasure without valid override | Java declaration conflict | Compiler and interface design |
| Two beans qualify for the same dependency role | Dependency injection ambiguity | Context test and bean qualifier/configuration |
| Two stores both pick up an ambiguously scoped repository | Factory selection or scan ambiguity | Multi-store configuration test |

Do not lump everything into one “Spring picked the wrong method” bug. A conflict that fails to compile is not resolved by fragment order. Similarly, `@Qualifier` can select a dependency but does not replace dispatch rules inside a repository proxy.

## 6. Testing Precedence Between Two Fragments

### 6.1. Use Distinguishable Outcomes to Observe Dispatch

You can build a minimal fixture in the test source set:

```java
interface PrimaryRoute {
    String routingSource();
}

interface SecondaryRoute {
    String routingSource();
}

class PrimaryRouteImpl implements PrimaryRoute {
    @Override
    public String routingSource() {
        return "primary";
    }
}

class SecondaryRouteImpl implements SecondaryRoute {
    @Override
    public String routingSource() {
        return "secondary";
    }
}
```

```java
interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                PrimaryRoute,
                SecondaryRoute {
}
```

In Spring Data's repository fragments model, custom fragments are composed in declaration order; that order resolves cases where multiple fragments contribute the same signature. With the declaration above, tests should verify `PrimaryRoute` is selected.

```java
@Test
void usesFirstDeclaredMatchingFragment() {
    assertThat(customerRepository.routingSource())
        .isEqualTo("primary");
}
```

The test assumes `customerRepository` is injected from a real context, both implementations are discovered under test configuration, and `Customer` has valid mapping for the module. Calling `PrimaryRouteImpl` directly will not test dispatch.

You can create a second repository fixture ordered `SecondaryRoute, PrimaryRoute` to confirm the result switches to `secondary`. Place both fixtures in isolated test scan scopes so test-only repositories and implementations never leak into application configuration.

### 6.2. Do Not Turn Interface Order into an Implicit Business Rule

When changing interface order alters behavior, add tests stating the desired implementation clearly. Still, if two methods are genuinely distinct business operations, giving them different names or separating APIs usually reduces reliance on precedence rules.

A marker like `routingSource()` only proves the dispatch path inside the fixture. It does not prove real queries are sent to the right database or collection. To verify that, perform verifiable data operations against the real store.

## 7. Fragments Overriding CRUD Need Broader Tests Than a Single Call

Custom fragments have higher precedence than the base implementation and repository aspects when resolving matching methods. Thus, a fragment declaring `save` can alter the CRUD execution path.

Example generic contract matching the method to override:

```java
interface ValidatedSave<T> {
    <S extends T> S save(S entity);
}
```

```java
interface CustomerRepository
        extends CrudRepository<Customer, Long>, ValidatedSave<Customer> {
}
```

A `save(Customer)` method must not be assumed to replace every generic call `<S extends T> S save(S entity)`. Understand signatures, generic erasure, and actual composition, then test through the repository interface.

Key behaviors to verify:

- Validation rules run when calling `repository.save()`.
- Valid data is still persisted exactly once as designed.
- Returned result, ID, and new version are handled properly.
- Required mapping, callbacks, and auditing still participate in the chosen write path.
- Errors propagate properly and transactions complete as required.
- Other methods such as `saveAll()` have their behavior defined explicitly.

Do not assume overriding `save()` intercepts every internal operation inside the base implementation of `saveAll()`. Internal self-calls and provider implementations may not pass back through the repository proxy the way authors expect.

Avoid injecting the final repository itself into its fragment and calling `repository.save()` back to “delegate” to the base implementation. That call can loop back into the fragment, causing recursion or circular dependencies. Design delegation explicitly via an appropriate store-access component or a module-supported repository extension mechanism.

When a change must apply across all repositories, a custom base repository may be a different mechanism from a fragment. Tests for that mechanism must verify the factory actually uses the configured base class; testing a single fragment does not replace this step.

## 8. Multi-Store Repositories and Strict Configuration Mode

When repository factories for multiple modules are present simultaneously, Spring Data can enter strict repository configuration mode to decide which store owns each repository. Key signals include module-specific interfaces and annotations on domain types.

Example of store-explicit organization:

```java
interface JpaCustomerRepository
        extends JpaRepository<JpaCustomerRow, Long>, JpaCustomerLookup {
}

interface MongoCustomerRepository
        extends MongoRepository<MongoCustomerDocument, String>,
                MongoCustomerLookup {
}
```

Here, `JpaCustomerLookup` and `MongoCustomerLookup` are two distinct fragments with per-store implementations and dependencies. A shared business contract at the service layer can still be maintained through adapters or application ports without forcing a fragment to touch both infrastructures arbitrarily.

Storage models should also be unambiguous:

```java
@jakarta.persistence.Entity
class JpaCustomerRow {
    @jakarta.persistence.Id
    Long id;

    String tenantId;
    String email;
}
```

```java
@org.springframework.data.mongodb.core.mapping.Document("customers")
class MongoCustomerDocument {
    @org.springframework.data.annotation.Id
    String id;

    String tenantId;
    String email;
}
```

These classes only illustrate store identification; constructors, accessors, and detailed mapping configuration are omitted. ID types in the examples are model choices as well, not a requirement that every JPA entity use `Long` or every document use `String`.

A repository extending only the generic `CrudRepository` may lack enough signal to identify its store if domain metadata is also ambiguous. Placing both JPA and MongoDB annotations on the same domain type can make annotation-based classification ambiguous. Avoid overlapping annotations and relying on scan order as a routing mechanism.

### Shared Base Interfaces Need `@NoRepositoryBean`

```java
@NoRepositoryBean
interface SharedRepository<T, ID> extends CrudRepository<T, ID> {
}
```

This annotation indicates the base interface is not a concrete repository to instantiate as a bean. It does not automatically choose JPA, MongoDB, or a transaction manager for child interfaces. Concrete repositories still need explicit store binding.

## 9. Testing Package Scanning and Referenced Infrastructure

Separating packages by store helps bound factory scopes:

```text
customer
    jpa
        repository
        model
    mongo
        repository
        model
```

Explicit configuration example:

```java
@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
    basePackageClasses = JpaRepositoryPackage.class,
    entityManagerFactoryRef = "jpaEntityManagerFactory",
    transactionManagerRef = "jpaTransactionManager"
)
class JpaRepositoryConfiguration {
}
```

```java
@Configuration(proxyBeanMethods = false)
@EnableMongoRepositories(
    basePackageClasses = MongoRepositoryPackage.class,
    mongoTemplateRef = "customerMongoTemplate"
)
class MongoRepositoryConfiguration {
}
```

`JpaRepositoryPackage` and `MongoRepositoryPackage` are marker types placed in the respective repository packages. The referenced named infrastructure beans must be configured in the application or test. Repository scan configuration does not by itself create the full entity manager factory, mapping context, client, or datastore.

Multi-store context tests should verify:

1. Both concrete repositories exist with their expected types.
2. The base interface is not instantiated as a standalone repository bean.
3. Each repository can perform real operations against the right infrastructure.
4. The JPA fragment does not accidentally receive MongoDB dependencies and vice versa.
5. Test fixture packages are not scanned outside intended scopes.

If both stores have implementations with the same simple name such as `CustomerSearchImpl`, check bean-naming and implementation-discovery rules. Separating fragment interfaces by store or declaring beans explicitly makes intent clearer. Component scan order is not a reliable contract for store selection.

At the service layer, prefer injecting concrete repository types. If injecting a shared business interface with multiple implementations, disambiguate explicitly via qualifiers or configuration. Bean selection must still be verified by behavior, not just bean names.

## 10. Counter-Example Data for Multi-Store Integration Tests

### 10.1. Each Store Needs Distinguishable Data

Example preparing data with the same tenant but distinct emails:

| Store | Test data |
| --- | --- |
| JPA | Customer `only-jpa@example.test` |
| MongoDB | Customer `only-mongo@example.test` |

The test flow should:

1. Provision appropriately isolated test namespaces, databases, or datasets.
2. Write the JPA record via the JPA repository and ensure the required persistence checkpoint is reached.
3. Write the MongoDB document via the MongoDB repository.
4. Read back via the respective repository, preferably from a fresh access scope when verifying actual stored data.
5. Assert each result matches that store's model and data.
6. Clean up test-scoped records by identifier in both stores.

Merely checking that two repository variables are non-null does not prove they connect to the right databases. Nor should you fetch the entire store and expect no other records if tests run on shared infrastructure.

With JPA, the persistence context may hold saved objects; flushing/clearing or reading in a new transaction may be needed to avoid observing only in-memory state. With MongoDB, configure write/read concerns appropriately so results reflect the confirmation level the test requires. Do not apply JPA's flush model verbatim to a document store.

### 10.2. Tenant Data Exposes Fragments Dropping Filter Conditions

To test the search fragment, insert two records sharing the same name prefix in `tenant-a` and `tenant-b`. Query the repository for `tenant-a` and assert the exact returned IDs, rather than merely checking that a result containing `"Lan"` exists.

Unit tests with mocks only show the fragment passed the tenant argument. This test proves the store-accessing dependency actually enforces that condition. If visibility status filtering exists, also add a record in the same tenant that must not be visible.

### 10.3. Derived Queries, Projections, and Fragments Need Separate Evidence

A working fragment does not prove derived query methods on the same repository are all right. Conversely, passing CRUD does not prove a fragment's projection maps properly.

If a fragment returns projections, verify each important business field, especially when two stores use different field names or ID types. For Query by Example, pagination, or sorting used by a fragment, test only capabilities the module actually supports and include a stable sort order when assertions depend on position.

## 11. Do Not Infer Cross-Store Transactions from One Annotation

Suppose a service is annotated with:

```java
@Transactional("jpaTransactionManager")
public void createCustomerAndReadModel() {
    // Write using JpaCustomerRepository.
    // Write using MongoCustomerRepository.
    // A business error occurs afterward.
}
```

This annotation selects the JPA transaction manager. It does not automatically make MongoDB operations participate in an atomic transaction with the relational database.

A deliberate test scenario can run without MongoDB transactions, write to MongoDB successfully with appropriate acknowledgment, and then trigger an error causing the JPA transaction to roll back. After the service exits, read back from independent scopes to observe: the JPA change may have rolled back while the MongoDB document still exists.

The goal is to verify the real guarantee boundary of that configuration, rather than imposing a cross-store rollback expectation the system does not provide. If business logic needs synchronization, explicitly design mechanisms such as an outbox, asynchronous read-model updates, idempotent retries, or appropriate compensation.

Multi-store tests must also clean up data at the right scope. Rolling back a JPA test transaction does not automatically delete MongoDB documents, messages, or side effects in external services.

## 12. Testing Misconfigurations and Failure Causes

Misconfigurations worth creating negative test fixtures for include:

| Misconfiguration | What to confirm |
| --- | --- |
| Fragment not discovered | Method lacks the expected implementation; error or fallback behavior is observed |
| Two matching dependencies without bean selection | Context reports ambiguity at the relevant dependency |
| Shared repository lacks enough store-selection signal | Repository is skipped or fails to materialize as expected per module rules |
| Overlapping scan packages | Repository is not created by the wrong factory or causes unexpected bean conflicts |
| Wrong entity manager factory or template reference | Context or real operation fails right at the configuration under test |
| Model or fragment targets the wrong store | Mapping, query, or behavior exposes the scope mismatch |

Not every ambiguous configuration fails context startup immediately. A factory may skip a repository it does not recognize; consequences may surface only on injection or method invocation. Therefore, tests should verify both repository presence and intended behavior.

If a test expects startup failure, verify the cause belongs to the configuration under test. An unavailable database connection error could make a test “fail as expected” without proving a fragment conflict exists. Use context-testing utilities to capture failures and inspect cause chains; avoid brittle assertions against full error messages when unnecessary.

Negative fixtures should live in isolated test configurations imported intentionally. Never let intentionally broken repositories or implementations get scanned by unrelated tests.

## 13. Test Matrix for a Complete Design

| Goal | Example valuable assertion |
| --- | --- |
| Fragment validation | Missing tenant throws before querying |
| Composition | Calling the method on the real repository proxy enters the fragment |
| Duplicate signature precedence | Result identifies the right fragment per chosen order |
| CRUD override | New rules execute, data still saves properly, errors and metadata match contract |
| Per-store mapping | Read values back from the respective store, not just in-memory objects |
| Multi-store routing | Data present only in JPA/MongoDB is read by the matching repository |
| Tenant isolation | Never returns records with the same prefix belonging to another tenant |
| Transactions | Outcome when a step fails matches the scope of the manager actually managing it |
| Misconfiguration | Failure cause or missing repository matches the test objective |

There is no need to inflate every unit test into a full-application test. Pick the smallest level that can observe the mechanism to prove, then add integration tests for wiring and semantics that mocks cannot confirm.

For reactive modules, tests must subscribe to the publisher and await results/errors with appropriate tooling. Being able to inject a reactive repository or build a `Mono`/`Flux` does not prove the fragment executed a query. Synchronous and reactive callbacks, as well as corresponding transaction managers, must match the access path.

## 14. Practice Exercise

An application has JPA and MongoDB repositories, both extending a generic `CrudRepository` interface. Domain types carry both JPA and MongoDB annotations. Two fragments both declare `save`, and one fragment injects the repository itself to call `save` again. Current tests only mock the repositories and verify the service calls the method once.

Propose a test suite and design changes to clarify:

1. Which repository belongs to which store and which packages each factory manages.
2. Which fragments are composed, which signatures collide, and which implementation takes precedence.
3. Why delegating back through the repository itself risks recursion.
4. How to prove real queries isolate tenants and target the right store.
5. What happens when JPA rolls back after MongoDB has already written successfully.
6. Which misconfigurations need isolated negative test fixtures and which failure causes must be observed.

A strong solution must include fragment behavior tests, proxy composition tests, and data tests on each store. Adding qualifiers alone or merely seeing the context start is not enough to validate the entire design.

## 15. Key Takeaways

Testing fragments requires separating implementation logic from repository composition mechanics. When signatures collide, observe calls through the proxy and guard the chosen precedence order. For multi-store repositories, clearly verify the factory, mapping, dependencies, and resources each repository uses.

Spring Data Commons abstractions organize the shared API; guarantees around queries, CRUD, projections, auditing, and transactions must still be verified on the execution path of each concrete module. A test suite with counter-example data and clear configuration boundaries catches bugs that mock repositories and simple non-null assertions cannot see.
