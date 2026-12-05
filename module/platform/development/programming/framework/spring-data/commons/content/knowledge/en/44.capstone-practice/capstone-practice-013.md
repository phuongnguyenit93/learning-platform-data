# Reviewing the Commons/Store Boundary and Version Upgrade Plan

In the **Capstone Practice** chapter of **SPRING_DATA_COMMONS**, this lesson connects knowledge of Repository, CRUD, derived queries, pagination, sorting, projections, and auditing into a pre-upgrade review.

The target deliverable is a clear allocation of responsibilities: which parts belong to the shared contract, which parts must be verified against the storage module, and which evidence authorizes moving to the next rollout step. A version upgrade plan must cover application behavior and data alongside successful code compilation.

## 1. Practice Scenario and Deliverables

Suppose a catalog management application has two adapters:

- **JPA** stores the master catalog in a relational database.
- **MongoDB** stores a read model serving a lookup screen.

The application service works with business rules such as tenant, product status, and price. Each adapter has its own repository, mapping, and infrastructure configuration. In this scenario, the MongoDB read model is synchronized after catalog changes; synchronization latency requirements are part of the application contract.

This is a hypothetical practice scenario, not an audit of an existing project. If a project uses only a single store, still perform all review steps thoroughly for that store.

The review must answer four questions:

1. Which module factory creates this repository, and which data does it access?
2. Which behaviors are expressed with Commons APIs yet determined at execution time by the store?
3. Is the target version stack compatible from the platform down through drivers and data servers?
4. After upgrading, what evidence confirms correct behavior and feasible rollback?

You do not need to switch stores to upgrade versions. Nor should you assume upgrading Spring Data requires rewriting every application layer simultaneously.

## 2. Understanding the Boundary Between Contract and Execution

`Repository<T, ID>` declares domain and ID types; CRUD or pagination interfaces add operational contracts. Modules like JPA or MongoDB supply implementations suited to their storage technology. Capabilities of any extension must be checked against the store in use. See [Spring Data Core concepts](https://docs.spring.io/spring-data/jpa/reference/repositories/core-concepts.html).

```mermaid
flowchart TD
    A["Application service: business rules"] --> B["Contract: Repository / Pageable / Sort / Example"]
    B --> C{"Configured storage adapter"}
    C --> D["Spring Data JPA: repository, mapping, transaction"]
    C --> E["Spring Data MongoDB: repository, mapping, session"]
    D --> F["JPA provider + JDBC driver + database"]
    E --> G["MongoDB driver + MongoDB server"]
```

The following table provides a framework for dividing responsibilities during review:

| Capability | Shared part to identify | Store-specific part to verify |
| --- | --- | --- |
| Repository | Domain type, ID, method contracts | Factory, repository implementation, scanning scope |
| CRUD | Signatures of `save`, `findById`, `delete` | New-entity detection, write path, lifecycle, concurrency |
| Derived query | Method names and referenced properties | Supported operators, generated query, path mapping |
| Pagination | `Pageable`, `Page`, `Slice` | Result limiting mechanics, count query, read cost |
| Sorting | Property list, direction, null-handling hints | Collation, null ordering, mapping, and index usability |
| Projection | Output type or data view | Fetched columns/fields, constructor mapping, extra queries |
| QBE, Querydsl | Predicate expression and executors | Module support level, matching semantics, actual queries |
| Auditing | Timestamp/actor metadata and provider SPI | Activation method, listeners/callbacks, whether write paths pass through them |
| Reactive | Publisher-returning contracts and related APIs | Driver, execution model, transaction context, blocking calls |
| AOT/native | Information required to bootstrap the application | Adapter mappings, proxies, converters, and query paths |

This table organizes the practice review workflow. It does not claim every row is supported identically across all stores.

One warning sign to watch for is internal documentation stating "Spring Data always does..." without naming the module and conditions. Rewrite such claims into scoped statements, such as: "In this JPA adapter, under the current transaction configuration, read-after-write observes changes in the verified scenario."

## 3. Inventorying Repositories and Binding the Right Store

### 3.1. Recording per Repository

Use a table like the following in your review document:

| Item to record | Example in practice scenario |
| --- | --- |
| Repository and package | `ProductJpaRepository` in `example.catalog.jpa` |
| Domain and ID | `JpaProduct`, ID type `Long` |
| Specialized interface | `JpaRepository<JpaProduct, Long>` |
| Domain mapping | JPA entity, explicit table and column names |
| Execution infrastructure | `EntityManagerFactory`, transaction manager, datasource |
| Special methods | Derived queries, custom queries, projections, bulk operations |
| Data role | Master catalog or read model |
| Verification evidence | Correct bean instantiation, reads/writes hit right store, behavioral checks |

A repository merely ending in `JpaRepository` does not prove it belongs to JPA. Inspect the type hierarchy, mappings, and actual application bootstrap configuration during the review.

### 3.2. Avoiding Ambiguity with Multiple Modules

When multiple repository factories exist on the classpath, Spring Data applies strict configuration mode to assign modules. Specialized type hierarchies, domain annotations, and scanning scopes are the signals to verify. A generic base interface annotated with `@NoRepositoryBean` prevents creating a bean for the base interface itself, but does not select a store for child repositories automatically. See [Using Repositories with Multiple Spring Data Modules](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html#repositories.multiple-modules).

Example of a selective base interface:

```java
import java.util.Optional;
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface CatalogAccess<T, ID> extends Repository<T, ID> {
    Optional<T> findById(ID identifier);
    <S extends T> S save(S aggregate);
}
```

Two concrete repositories add explicit technology signals:

```java
// In package example.catalog.jpa
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductJpaRepository
        extends CatalogAccess<JpaProduct, Long>,
                JpaRepository<JpaProduct, Long> {
}
```

```java
// In package example.catalog.mongo
import org.springframework.data.mongodb.repository.MongoRepository;

public interface ProductMongoRepository
        extends CatalogAccess<MongoProduct, String>,
                MongoRepository<MongoProduct, String> {
}
```

`JpaProduct` and `MongoProduct` are two distinct persistence models in the example, mapped to fit their respective adapters. `CatalogAccess` lives in a shared package and is imported by both adapters. Extending specialized repository interfaces also exposes those interfaces' methods; a selective base interface does not re-restrict methods inherited from sibling parent interfaces.

Scanning scopes can be specified explicitly:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration
@EnableJpaRepositories(basePackages = "example.catalog.jpa")
class CatalogJpaConfiguration {
}

@Configuration
@EnableMongoRepositories(basePackages = "example.catalog.mongo")
class CatalogMongoConfiguration {
}
```

This configuration snippet illustrates repository scanning scopes, not complete datasource or MongoDB client setup. If multiple infrastructure beans of the same type exist, bind repositories to the right factory, template, and transaction manager per module configuration.

In this practice scenario, do not place both JPA and MongoDB mappings on the same class merely to reuse property names. Two separate persistence models clarify adapter ownership, ID strategies, and mappings. Value objects or DTOs can still be shared where appropriate for the business design.

## 4. Reviewing CRUD and Transactions Along Real Execution Paths

### 4.1. The `save` Contract Does Not Describe Every Write Detail

When reading application code, flag places relying on unverified assumptions:

- `save` always corresponds to a SQL `UPDATE`.
- In-memory entity mutations persist identically across every store.
- `saveAll` is always a single driver-level batch write.
- A non-null ID is always sufficient to identify an existing entity.

Replace each assumption with a verification scenario: create new, update existing, write with pre-assigned ID, concurrent update, and inspect data after re-reading. Use the instance returned from the save operation whenever downstream logic needs updated persisted state.

In JPA, distinguish transactions on inherited CRUD methods from transactions on custom-declared query methods; outer application-service transactions also shape execution boundaries. See [Spring Data JPA Transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html).

### 4.2. Identifying Participating Managers and Resources

In this practice exercise, a service method that both updates the master catalog and writes to the read model must be analyzed per resource:

| Operation | Resource | Mandatory question |
| --- | --- | --- |
| Update master catalog price | JPA datasource | Does it join the right transaction manager? |
| Write read model | MongoDB | Is there a corresponding session/transaction? |
| Report success | API or message | Which part of the flow does success represent? |
| Retry on failure | One or both stores | Could retrying duplicate records or overwrite newer state? |

A `@Transactional` annotation bound to a JPA manager does not automatically create an atomic transaction covering MongoDB as well. For MongoDB, transaction support requires session/transaction infrastructure and matching server prerequisites; see [Sessions & Transactions](https://docs.spring.io/spring-data/mongodb/reference/mongodb/client-session-transactions.html).

With the exercise's asynchronous read-model sync, explicitly define the state "catalog saved but read model not yet updated", retry behavior, and acceptable synchronization lag. If an application has stricter atomicity needs, evaluate coordination mechanisms separately; Commons interface names do not solve distributed atomicity.

Do not change data-consistency models mid-dependency-upgrade without bringing that change into test scope. If both changes are needed, produce separate acceptance evidence for each.

## 5. Reviewing Queries, Pagination, and Projections

### 5.1. Derived Queries and Filters

Consider an illustrative method on a domain with properties `tenantId`, `status`, `price`, and `productKey`:

```java
Page<JpaProduct> findByTenantIdAndStatus(
    String tenantId,
    ProductStatus status,
    Pageable pageable
);
```

The method name expresses predicates over domain properties. Predicate translation and supported operators must be verified against store documentation. Shared keywords do not prove that a relationship path, string match, or declared query works identically across two adapters. See [Defining Query Methods](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html).

In your review, document which flow calls each query method and which invariants must hold—for example: "every catalog page contains only products belonging to the current tenant." With QBE or Querydsl, that invariant must appear in the executed `Example` or predicate itself; it is never inherited automatically from another query method.

### 5.2. Pagination and Sorting

Keep deterministic ordering for verification datasets:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
    0,
    2,
    Sort.by(Sort.Order.asc("price"), Sort.Order.asc("productKey"))
);
```

In this example, `productKey` is a unique business key within a tenant's scope. The same `Pageable` is meaningful only when the query path already enforces the tenant predicate and maps the referenced properties accurately.

Compare both ID/business-key order and `totalElements`, not merely item count per page. When `null` values, casing differences, or special characters are possible, verify expected rules and store collations. Never treat `Sort` as a guarantee that two database engines apply identical comparison rules.

Secondary tie-breaker sorting keeps results deterministic on static data. If data mutates between page reads, offset pagination can still shift item positions; distinguish that behavior from upgrade regressions.

### 5.3. Projections and Actually Fetched Data

Example of an interface projection:

```java
import java.math.BigDecimal;

public interface ProductSummary {
    String getProductKey();
    String getName();
    BigDecimal getPrice();
}
```

The output type is part of the projection contract; field-fetch optimization depends on the module. Mapping entities to DTOs after querying does not automatically alter how much data was fetched from the store. See [Spring Data Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html).

Before and after upgrading, confirm field values, `null` handling, property/alias names, query counts, and any extra data accesses triggered when reading projections. If returning results over HTTP, preserve response shapes per the application contract; do not assume a library upgrade preserves every internal-type serialization detail.

## 6. Reviewing Auditing, Reactive, and AOT by Usage Scope

### 6.1. Auditing

Annotations like `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` provide shared metadata markers, while auditing infrastructure must still be enabled per store. If tracking only timestamps, `AuditorAware` is optional; if tracking actors, configure an accurate auditor provider. See [Spring Data Commons Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html).

Define scenarios for each adapter that actually uses auditing:

1. Create an object with controllable time and auditor in the test environment.
2. Re-read and verify creation fields per configured policy.
3. Modify at a later time; verify creation fields stay intact and modification fields update properly.
4. Repeat for special write paths like bulk updates or template operations if the application uses them, identifying which paths pass through callbacks/listeners.

Do not use a check that "timestamp is non-null" as complete proof. Observe the exact object, exact write path, and exact principal or system account.

### 6.2. Reactive

If the application has a reactive adapter, document the corresponding repository, driver, context source, and transaction manager. Returning `Mono` from a method does not prove every underlying operation is non-blocking.

For an upgrade plan, keep the execution model unchanged unless changing it is explicitly in scope. Migrating from blocking to reactive requires re-verifying context propagation, resources, and publisher consumption—not merely changing return types.

### 6.3. AOT and Native Images

If the product ships native executables, test paths involving repository proxies, converters, projections, and auditing used by the application. Java compilation or executable startup alone does not verify a query branch executed only when a user picks a specific filter.

Document which checks ran on the JVM and which ran on the native executable. Add native metadata or configuration changes to the plan only when backed by need and relevant evidence.

## 7. Pinning the Target Version Stack

Upgrading requires a compatibility matrix, not just a single version number for `spring-data-commons`. Spring Data provides a release train BOM to coordinate module versions; modules in the same train may carry different major/minor numbers. Spring Boot also manages Spring Data versions through its dependency set. See [Spring Data Commons Dependencies](https://docs.spring.io/spring-data/commons/reference/dependencies.html).

Information-gathering table for an implementation project:

| Layer | What to record for current state | What to verify for target version |
| --- | --- | --- |
| JDK | Build and runtime versions | Baseline and support of target platform |
| Spring Boot (if used) | Effective version and parent/BOM | Dependency management and migration guides |
| Spring Framework | Resolved version | Requirements of target Spring Data and Boot |
| Spring Data | Commons, store modules, release train | Compatible version set and intentional overrides |
| Persistence provider | e.g., active JPA provider | Namespace, mapping, and runtime compatibility |
| Driver | JDBC or MongoDB driver | Compatibility with framework and server |
| Data server | Engine, version, relevant config | Support window and required query/transaction features |
| Extensions | Querydsl, converters, serializers, native toolchain if any | APIs, code generation, and integration support |

Distinguish declared versions from resolved dependency versions. A transitive dependency or override can cause the running version to differ from what a quick glance at build configuration suggests.

In this lesson, call the current stack **R0** and the target stack **R1**. These are planning labels; when executing, replace them with concrete version numbers and cutoff dates. Never pick an undated "latest" label as an acceptance criterion.

Read release notes and migration guides across every crossed generation alongside store-specific docs. When upgrading Spring Boot, review Boot changes as well as Boot-managed providers and drivers. A BOM coordinates dependencies, while query and data correctness must still be verified by the application.

## 8. Classifying Changes Before Editing Code

| Change category | Examples to identify | Required evidence |
| --- | --- | --- |
| Source API | Changed signatures, return types, imports | Consumer code compiles on R1 |
| Type hierarchy | Separation of paging and CRUD repositories | All needed application operations remain declared |
| Bootstrap | Store binding, scanning, infrastructure beans | Valid, unambiguous application context |
| Behavior | String matching, projections, auditing | Regression pass on deterministic data |
| Mapping and data | Converters, numeric types, enums, timestamps | R0/R1 read/write under chosen compatibility conditions |
| Operations | Queries, connections, timeouts, native metadata | Observations under representative load and environment |

### 8.1. Example Hierarchy Change from Generation 3.0

Starting in Spring Data 3.0, sorting repositories no longer extend CRUD by default. If an application uses a shared base interface and needs both operation groups, declare both contracts:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.PagingAndSortingRepository;

@NoRepositoryBean
public interface PagedCatalogAccess<T, ID>
        extends CrudRepository<T, ID>,
                PagingAndSortingRepository<T, ID> {
}
```

This is a change to check when crossing that milestone, not a mandatory edit for every project. Store-specific repositories may already provide the needed capabilities. See [Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html).

### 8.2. Example Version Deprecation: TypedSort

The 4.1 API Javadoc marks `Sort.TypedSort` as deprecated since 4.1 and points to `Sort.by(TypedPropertyPath...)` as the replacement. Deprecated does not mean the API was already removed in that same release. Once R1 provides the replacement API, schedule migrating the expression and re-verifying criteria lists, directions, and secondary ordering. See [TypedSort Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Sort.TypedSort.html).

A good review finding states "which code is affected, since which milestone, and which behavior must be preserved." Avoid writing merely "fix deprecations" and treating zero compiler warnings as completion.

### 8.3. Namespaces and Mappings Across Generations

If the target stack moves persistence platforms to a new namespace, verify annotation imports, providers, and companion libraries belong to the same generation. Simply sharing a short annotation name like `Id` or `Entity` does not prove it belongs to the right mapping system.

Similarly, changing converters for enums, timestamps, or decimals must be treated as a change that can affect already-persisted data. Test reading records created by R0 before writing data with R1.

## 9. Phased Upgrade Plan with Exit Gates

| Milestone | Tasks | Exit gate to proceed |
| --- | --- | --- |
| P0 — Lock baseline R0 | Record dependency set, config, business flows, and baseline outputs | Current behavior is reproducible on test data |
| P1 — Select R1 | Finalize compatibility matrix and review relevant changes | No critical component lacks verified support |
| P2 — Prepare code | Resolve ambiguous config, update legacy APIs while still R0-compatible | R0 retains baseline results after prep edits |
| P3 — Switch dependency set | Upgrade together per chosen dependency-management strategy | Compiles and instantiates all repositories properly |
| P4 — Verify adapters | Run read, write, transaction, query, projection, auditing scenarios | Invariants and expected results are confirmed |
| P5 — Verify data compatibility | Test old data, new data, and mixed-version concurrent runs if applicable | Rollout and rollback prerequisites are clear |
| P6 — Observed rollout | Release to a limited scope suited to the system | Metrics and data remain within defined thresholds |
| P7 — End transition phase | Remove temporary compatibility config or dual paths | R0 no longer needed and data is ready for cleanup |

Each milestone does not have to be a separate release. However, evidence must stay separable so failures can be traced to dependencies, application code, configuration, or data conversion.

At each milestone, assign owners for application code, store infrastructure, and data. Never mark a task complete without evidence merely because work on a later milestone has started.

## 10. Designing Before-and-After Upgrade Comparisons

Use a small, purposeful dataset with prices expressed in the same business unit:

| `productKey` | `tenantId` | `status` | `price` |
| --- | --- | --- | --- |
| A1 | tenant-a | ACTIVE | 100 |
| A2 | tenant-a | ACTIVE | 100 |
| A3 | tenant-a | INACTIVE | 80 |
| A4 | tenant-a | ACTIVE | 120 |
| B1 | tenant-b | ACTIVE | 90 |

With filter `tenant-a`, `ACTIVE`, sorted `price ASC, productKey ASC`, expected results are **A1, A2, A4**. Page size 2 yields `[A1, A2]` then `[A4]`, with total count `3`.

Compare via business keys instead of requiring physical IDs across two stores to match. When verifying a single adapter before and after an upgrade, still verify its IDs and persistence data types under that adapter's contract.

| Scenario | What to compare | Defects it can catch |
| --- | --- | --- |
| Query by tenant | Returned key set | Missing predicate or binding change |
| Two products with equal price | Order A1 before A2 | Lost secondary sort criterion |
| Pagination | Content, totals, page boundaries | Count diverges from filter or wrong paging math |
| Projection | Field values, nulls, generated queries | Broken mapping or unexpected extra queries |
| Create and update | Data after re-read | Altered newness detection or write path |
| Concurrent updates (if versioned) | Outcome of two competing edits | Lost conflict detection |
| Auditing | Creation/modification timestamps and auditor | Inactive infrastructure or missing context |
| Transactions | State after mid-flow failure | Rollback boundary breaks assumptions |
| Read-model sync | Values and observed latency | Mapping, retry, or ordering drift |
| Native (if used) | Exact queried path | Missing runtime support or metadata |

Write scenarios or auditing tests need isolated data environments per run. Never compare R0 and R1 against differently mutated data states and blame every discrepancy on library changes.

Set operational thresholds before looking at results. For instance, a project may cap query count per screen and acceptable p95 latency increase. Those thresholds are system decisions, not Spring Data defaults.

A mocked repository suits testing application service orchestration, yet cannot prove an adapter generates valid queries, mappings, or transactions. Store evidence must come from real store infrastructure and representative data.

## 11. Rollout and Rollback Planning

### 11.1. Deriving Rollback Conditions from Data

Distinguish two separate actions:

- Reverting application binaries and config from R1 back to R0.
- Restoring or reconciling data already written by R1.

Application rollback is feasible only if R0 can still read and process current data. An R0 binary artifact cannot magically parse new records containing enums, encodings, or structures unknown to R0.

Before P6, answer concrete questions:

1. Can R1 read all sample data created by R0?
2. During the rollback window, can R0 read new data written by R1?
3. If R0 and R1 run concurrently, do both accept the same schema or document contract?
4. If the read model becomes corrupted, how can it be rebuilt from the master catalog?
5. If data recovery is required, how are the time window and transactions occurring after backup handled?

### 11.2. Scoped Rollout

In the practice scenario, you can limit initial exposure to a slice of read traffic to observe queries, mappings, and projections on R1. For write flows, expand scope only after verifying data compatibility and sync correctness.

When using an expand-and-contract schema strategy, retain fields R0 still requires during parallel execution. Remove them only once the compatibility window closes. Schema changes that break R0 must be documented as a point where rollback conditions change.

Stop-rollout signals should tie directly to observable behavior: wrong product set per tenant, wrong counts, legacy-data mapping failures, auditing losing principals, write error rates, or sync latency breaching thresholds.

Do not duplicate side-effecting write operations purely to compare two versions side by side. Comparison scenarios must account for IDs, auditing, events, and the application's own idempotency handling.

## 12. Review Conclusion Template for the Practice Exercise

A verifiable conclusion should summarize the following sections concisely:

| Section | Acceptable summary content |
| --- | --- |
| Scope | List adapters, read/write flows, and environments being upgraded |
| Commons/store boundary | List shared contracts and behaviors owned by each store |
| Repository binding | State packages, domains, factories, and related infrastructure |
| R0/R1 stacks | Record resolved versions, dependency manager, and cutoff date |
| Code changes | State affected APIs/configurations and invariants to preserve |
| Evidence | Record scenarios, fixtures, expected/actual results, and open discrepancies |
| Data | State old/new data readability, parallel-run status, and read-model rebuild path |
| Rollout | State initial scope, monitoring thresholds, and rollback criteria |

Avoid vague conclusions like "Commons is fine" or "Both JPA and MongoDB support repositories so there is zero risk." A more useful phrasing is: "Both adapters were verified for the listed flows; key sets, pagination metadata, and auditing uphold their contracts; remaining data-compatibility items are listed explicitly prior to rollout." Use such a statement only when backed by real evidence.

This practice is complete when anyone reading the review knows precisely what Commons owns, what each store owns, which edits are required, and what conditions authorize upgrading or rolling back. That is how shared-abstraction knowledge turns into an actionable operational plan for a real application.
