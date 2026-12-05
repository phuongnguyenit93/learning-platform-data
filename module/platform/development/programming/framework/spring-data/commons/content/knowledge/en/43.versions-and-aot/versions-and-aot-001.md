# Tracking Release Trains and Commons Contract Changes

## 1. Upgrading Spring Data Commons Changes a Set of Dependencies

Spring Data Commons provides shared abstractions such as Repository, CRUD, derived queries, pagination, sorting, projection, query by example, mapping metadata, and auditing. Storage modules build their concrete capabilities on top of this foundation.

Therefore, a Commons change can affect many repositories even when application code does not directly call any internal Commons classes. Conversely, upgrading a single Commons JAR on its own does not upgrade all query creators, mapping, drivers, or transaction infrastructure of the stores.

Two layers of information need to be tracked:

- **Compatible version set:** Spring Boot if used, Spring Framework, the Spring Data release train, individual modules, providers, drivers, and the related Java/runtime.
- **Contracts used by the application:** repository interfaces, method signatures, query behavior, metadata, callbacks, auditing, and the AOT/native execution path.

The goal is to know the exact version set currently running and which contracts must be verified when moving to the target set. Project compilation should not be treated as complete proof of compatibility.

## 2. Release Train and Module Version Are Two Different Identifiers

### 2.1. The Release Train Coordinates Modules

A Spring Data release train brings together module versions released and coordinated with one another. Members can include Commons, JPA, MongoDB, JDBC, R2DBC, along with other modules within the scope of the corresponding train.

The train is typically represented and managed by the Spring Data BOM, which has the Maven coordinates:

```text
org.springframework.data:spring-data-bom
```

The Commons module has its own coordinates:

```text
org.springframework.data:spring-data-commons
```

The BOM version must not be used by default as the version of the Commons JAR. Nor should one assume every member module has the exact same version number. The version set managed by the train is the information that must be cross-checked.

### 2.2. A BOM Manages Versions, Not Automatically Adding Every Dependency

Importing a BOM provides version management rules for dependencies within the scope it manages. The application still needs to declare the dependencies it actually uses or obtain them through starters or other modules.

The Spring Data BOM also does not guarantee by itself that all infrastructure outside the train is aligned. Java, Spring Framework, persistence providers, drivers, database servers, and native tooling still need to be checked against the relevant compatibility matrix.

When using Spring Boot, Boot's dependency management usually manages an aligned Spring Data set along with many related components. Therefore, you should start from the set managed by the target Boot version before deciding on any individual override.

## 3. Choosing a Clear Source of Version Management

### 3.1. Applications Managed by Spring Boot

Example Maven dependency for a JPA application using aligned dependency management:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
</dependency>
```

The example omits a version directly on the starter because it assumes the project is already managed by the corresponding Boot configuration. A standalone dependency snippet is not enough to produce a working project if version management and other infrastructure are missing.

In this model, adding a separate Commons version can skew the selected set. You need to understand the reason for the override, the affected modules, and the test suite used to verify it.

### 3.2. Applications Managing Spring Data Independently

The BOM can be imported in dependency management:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data-train.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

```xml
<dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-jpa</artifactId>
</dependency>
```

`${spring-data-train.version}` is a property that the application must determine from the target release train that has been evaluated for compatibility. The example demonstrates the management mechanism rather than providing a current version set to copy.

If there are multiple BOMs or dependency management layers, you must determine the final resolved version. Reading a single version line in a declaration file is not enough to know the artifact actually used at compile time and runtime.

### 3.3. Do Not Assemble a Set by Picking the Latest Number for Each JAR

A mix of a newer Commons, an older store module, and a provider from a different line may partially compile yet fail during repository initialization or method invocation.

In particular, overriding to get a new method in Commons does not guarantee that an older store module has the corresponding implementation or query support. An API appearing on the classpath and the ability to execute it on the datastore are two things that must be verified separately.

## 4. What Information to Track for the Current and Target Sets?

A useful evaluation table includes:

| Component | Current Set | Target Set | Evidence to Cross-Check |
| --- | --- | --- | --- |
| Java/runtime | Version currently building and running | Planned runtime | Requirements of Framework, Boot, provider, and build tools |
| Spring Boot if used | Current dependency management | Target release line | Managed dependency set and upgrade guide |
| Spring Framework | Actual resolved version | Target aligned version | Compatibility conditions and platform changes |
| Spring Data train | BOM or set selected by Boot | Target train | Members and module versions |
| Commons and store modules | Actual JARs | Versions in the target set | Release notes and API/behavior changes |
| Provider/driver | Implementation currently in use | Compatible set | Mapping, transaction, protocol, and runtime requirements |
| AOT/native if applicable | Current pipeline and runtime | Target pipeline | Support scope and execution results of the corresponding artifact |

The table is an analysis tool; specific train names or version numbers must come from official information for the set being evaluated. Do not infer compatibility just because two versions share a few digits.

You also need to distinguish between a currently maintained line and a line that has reached end of support. Support status changes over time and by vendor, so confirm it at decision time rather than memorizing a fixed milestone.

## 5. Reading Release Notes Against the Contracts the Application Uses

### 5.1. Sources to Combine

When evaluating an upgrade, cross-check:

1. Release train information and member BOM.
2. Release notes, migration guides, and version-specific documentation for Commons.
3. Change documentation for each store module in use.
4. Spring Boot/Framework guides if the application upgrades alongside them.
5. Conditions of the provider, driver, and AOT/native toolchain when relevant.

Documentation for another version may describe APIs that do not exist in the running set. Always tie each guide to a specific target version.

### 5.2. From Change Announcements to Actual Impact

Not every item in release notes has the same impact on the application. For each relevant change, turn it into concrete questions:

- Which application interfaces extend the changed type?
- Do custom fragments or custom base repositories override related signatures?
- Which query methods use affected keywords, property paths, or return types?
- Which domain models depend on changing constructors, converters, or metadata?
- Do callbacks and auditing rely on a specific order or timing?
- Does the native path require metadata types that the new version handles differently?

The desired output is a verifiable impact checklist, not merely a note saying “read the changelog”.

## 6. Compatibility Contracts Have Multiple Layers

| Contract Layer | Examples | Required Evidence |
| --- | --- | --- |
| Source compatibility | Methods remain on interfaces, generics and return types remain compatible | Compile consumer code and custom implementations |
| Binary compatibility | Runtime classes/methods match the artifacts used at compile time | Consistent resolved dependencies and deployed artifacts |
| API behavior | Empty results, errors, ordering, or new entity detection | Behavioral tests on representative data |
| Mapping and data | Converters, constructors, field names, ID/version | Reading old data and writing new data according to contract |
| Store-specific queries | Operators, projections, count, pagination | Repository integration tests against the appropriate store |
| Configuration and bootstrap | Scanning, factories, dependencies, and query creation timing | Context tests with realistic configuration |
| AOT/native | Required proxies, reflection, resources, and dynamic types | Building and running the target artifact on relevant paths |

An upgrade can preserve the source API while changing the thrown exception or query creation path. It can also compile cleanly in the main application while causing a shared library to fail when executed against another artifact.

Major, minor, or patch classification helps guide how you read changes, but it does not replace release notes and verification. Do not assume a patch cannot affect important application behavior.

## 7. Historical Example: Relationship Between Sorting and CRUD Changed

A change introduced in Spring Data 3.0 is that sorting repositories no longer automatically extend the corresponding CRUD repositories as before. This illustrates an inheritance contract change, not merely adding a new method.

For example, declaring only:

```java
interface CustomerRepository
        extends PagingAndSortingRepository<Customer, Long> {
}
```

is not enough by default to have the entire CRUD API under that new contract line. When the application needs both capabilities, it can declare explicitly:

```java
interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                PagingAndSortingRepository<Customer, Long> {
}
```

In the same period, `ListCrudRepository` provides variants returning `List` for corresponding operations instead of `Iterable`. A base interface can be organized when the target set supports it:

```java
@NoRepositoryBean
interface ApplicationRepository<T, ID>
        extends ListCrudRepository<T, ID>,
                ListPagingAndSortingRepository<T, ID> {
}
```

```java
interface CustomerRepository
        extends ApplicationRepository<Customer, Long> {
}
```

The example uses Spring Data Commons interfaces, omitting imports and the mapping of `Customer`. `@NoRepositoryBean` is placed on the base interface so it is not instantiated as a concrete repository with unresolved generics.

The takeaway is to re-read the hierarchy of the abstractions you use. If a repository already extends a store-specific interface such as `JpaRepository`, inspect that interface's hierarchy in the target set before adding or replacing base interfaces.

Do not copy this change as a universal rule to upgrade every application to a specific version. It serves as an example of how a foundational change can affect code calling `save`, `findById`, `findAll`, or shared classes.

## 8. Commons Contracts to Review Deliberately

### 8.1. CRUD, Generics, and New Entity Detection

Custom implementations must keep the proper generic signatures, for example:

```java
interface ValidatedSave<T> {
    <S extends T> S save(S entity);
}
```

After an upgrade, confirm that fragment/base implementations still compose as intended. Do not just check that methods have the same name.

For entities with pre-assigned IDs, versions, or `Persistable.isNew()`, check that new vs. existing state is interpreted correctly in the module. Changes in metadata or application logic can affect insert/update paths and populated auditing fields.

### 8.2. Pagination and Sorting

Review `Page`, `Slice`, `Pageable`, `Sort`, and any extensions in use. Things to preserve include content, total element count when required by contract, stable ordering, and empty-case handling.

If the target set offers new scrolling or limiting APIs, the presence of a Commons API does not prove every query type on every store supports it. Cross-check the capabilities of the module and the specific query.

### 8.3. Derived Queries and Query by Example

Check method names, operators, property traversal, and special parameters. A parser change can cause an ambiguous name to be handled differently or cause errors to be detected at a different time.

For query by example, check matchers, nulls, string handling, and ignored properties against the actual store. Do not turn a general API description into a guarantee about collation or operator support across every datastore.

### 8.4. Projections, Nullability, and Return Types

Projection interfaces, DTO constructors, dynamic projections, or nullability annotations can affect compilation, type inference, and result conversion. For Kotlin or code generators, type metadata changes can also matter even when Java consumers do not report errors.

Confirm that each field is mapped accurately and null/empty cases preserve the contract. Successful compilation does not detect every mismatch in returned data.

### 8.5. Callbacks, Converters, and Auditing

Identify which callbacks belong to Commons SPIs, which interfaces belong to modules, and which write paths trigger them. Tests should observe required outcomes rather than depending on unguaranteed internal details.

If callbacks are responsible for required fields, verify relevant CRUD paths, custom queries, and bulk operations. Do not infer that all write paths share the same lifecycle merely because they live on the same repository API.

## 9. Distinguishing Version Skew Errors from Application Errors After an Upgrade

| Symptom | Hypothesis to Check |
| --- | --- |
| `NoSuchMethodError` | The runtime artifact does not provide the signature compiled against, or there is a related binary change |
| `AbstractMethodError` | Interface and implementation do not match the execution contract |
| `ClassNotFoundException` | The class to load is missing or not found in the corresponding loading mechanism |
| `NoClassDefFoundError` | A dependency definition may be missing or an earlier class initialization failed; read the cause |
| Repository/query creation error | Parser, module, configuration, model, or query signature is incompatible |
| Different query results | Query/mapping behavior, driver, collation, or data may have changed |
| Runs on JVM but fails in native | Metadata, resources, proxies, or AOT/native support must be checked |

The table is not a one-to-one mapping from one exception to one cause. For example, a class failure in native does not by itself prove you only need to add a reflection hint. That type might have been missing from dependencies or build configuration from the start.

Before editing business code to fix a `NoSuchMethodError`, compare the resolved versions at compile time and runtime, packaged artifacts, and dependency overrides. Adding the latest JAR randomly can introduce further version skew.

Conversely, a `PropertyReferenceException` after a domain refactor may simply be a wrong query name. Do not assume every error appearing during an upgrade is caused by an incompatible release train.

## 10. AOT and Native Are a Separate Verification Dimension

### 10.1. Spring AOT and Native Image Are Not Identical

Spring AOT processes part of the configuration and application information at build time, potentially generating code or metadata for the corresponding execution model. Native image also has its own constraints and toolchain, such as reachability analysis for types and resources.

Therefore, distinguish between:

- Normal JVM application execution.
- Running with the AOT-processed configuration supported by the version set.
- Building and running the native artifact with the target toolchain.

Success on one execution path does not prove the others are correct. At the same time, AOT does not mean store query, mapping, or transaction operations are skipped at runtime.

### 10.2. Repository Points to Pay Attention To

Factors that may be involved include:

- Required repository interfaces and proxies.
- Domain types, constructors, and property access.
- Projections/DTOs used in queries.
- Converters, callbacks, and auditing implementations.
- Resources containing queries or configuration needed by the application at runtime.
- Types selected dynamically by name or configuration.

How much the framework infers automatically versus how much requires additional declaration depends on the version and module. Do not add hints wholesale before identifying what information is missing and why the build path did not know about it.

### 10.3. Build Configuration Must Represent Deployment

Some decisions about the bean graph and configuration conditions can be processed during AOT. Check the rules of the target set when using profiles or properties that may alter repository and infrastructure structure.

Do not assume every runtime change to bean structure will take effect the same way as in a non-AOT JVM model. The verification suite must use build and runtime configurations representative of the deployment environment.

A successful native build still requires running repository-using flows. A rarely used projection or a converter chosen only on a specific data path may not be exercised by a startup-only smoke test.

## 11. Verification Suite for Contract Changes

| Group | Examples to Check |
| --- | --- |
| Initialization | Repository beans, fragments, and queries created under target configuration |
| CRUD | Create, read, update, delete; ID/version and new entity state |
| Queries | Derived queries, declared queries, binding, and no-data cases |
| Pagination/sorting | Content, ordering, totals, or continuation indicators |
| Projection/QBE | Field mapping and matchers supported by the store |
| Lifecycle | Converters, callbacks, auditing, and alternative write paths |
| Transactions/resources | Required rollbacks, closed streams, reactive pipelines preserving scope |
| Legacy data | Reading data persisted before the upgrade and handling legacy representations |
| AOT/native | The flows above in the target artifact when required |

You do not need to rewrite every test just to duplicate the implementation itself. Choose benchmark data capable of detecting important contract changes: different tenants, null values, two records with the same sort key, old versions, or data representations from a prior version.

For reactive repositories, you must subscribe and observe results/errors. For streams, you must consume them and confirm resource management. For JPA, some write errors only appear at flush/commit; tests calling only `save()` may not cover that checkpoint.

Tests using mocked repositories do not execute the parser, mapping, or repository factory. They remain valuable for service logic, but integration tests are needed to verify the contracts of the new Spring Data set.

## 12. An Explainable and Reproducible Upgrade Process

### Step 1: Lock Down the Currently Running Set

Identify the actual resolved dependencies, the source of version management, any overrides, and the deployment artifact. Document whether the runtime is JVM or native along with relevant configuration.

### Step 2: Select a Target Set with Clear Compatibility Relationships

Start from Boot dependency management if used, or the Spring Data BOM with compatible foundational components. Do not pick individual modules solely by highest version number.

### Step 3: Read Changes Across the Transition Range

If crossing multiple release lines, review relevant intermediate changes. An API removed in the target set may have been deprecated earlier with a concrete migration path.

### Step 4: Map Changes to Application Code and Contracts

Identify affected repository base interfaces, fragments, query methods, domain mapping, and AOT paths. Each change needs an appropriate verification method.

### Step 5: Compile and Run a Representative Verification Suite

Classify source errors, binary errors, configuration errors, and behavioral errors. Keep queries, data, and required guarantees consistent for meaningful comparison.

### Step 6: Verify the Deployment Artifact

Check packaged dependencies, runtime configuration, and key data flows. For native, execute the target native artifact itself rather than only JVM tests.

### Step 7: Monitor After Deployment

Observe repository/query errors, latency, store operation counts, retry rates, allocations, and key business outcomes. An upgrade that preserves results can still alter query plans or materialization cost that need evaluation.

## 13. Library Upgrades Differ from Data Migration

A new version set may read the same legacy data without schema changes, but that must not be assumed for every accompanying model or converter change.

Situations requiring separate attention include renamed storage fields, changed enum/value-object representations, altered ID types, or changed type metadata stored in some datastores. If old and new versions run concurrently during a rolling deployment, both need a compatible data contract throughout the transition window.

Binary rollback also does not automatically undo data written under a new representation. The deployment plan must separate dependency upgrade decisions from migration/backfill and data recovery procedures when relevant.

This is especially important when a converter is changed to support the new version set. You need to know whether it still reads legacy data or requires controlled migration, rather than testing only with newly created test data.

## 14. Practical Scenario

An internal library only extends `PagingAndSortingRepository`. An application using that library just upgraded its Spring Data set and added a separate Commons override to use a new API. Code calling `save()` stops compiling; after some fixes, deployment reports a runtime method error. A JVM smoke test passes, but the native artifact fails when invoking a rarely used projection.

At least three layers of issues must be separated:

1. The inheritance contract of the repository base must be reviewed and declared according to actual CRUD/sorting needs.
2. The compile/runtime sets and overrides must be inspected to resolve artifact skew.
3. Projections and metadata in the native path must be verified according to the target toolchain/module.

Fixing the interface only solves the first layer. Removing an override may synchronize the dependency set without proving the native projection works. Each hypothesis needs evidence at the right layer.

## 15. Applied Exercise

A system uses JPA for business operations and MongoDB for its read model. The team wants to upgrade Commons alone, keep the store modules unchanged, and run only unit tests with mocked repositories. The application also has a custom `save`, query by example, auditing, and a native job that reads DTOs by dynamically selected type.

Propose a plan to:

1. Identify the current release train and version management source.
2. Select a target set and the external components outside the train to cross-check.
3. List the contracts of base interfaces, fragments, queries, mapping, and auditing.
4. Select data and integration tests to detect discrepancies per store.
5. Verify the required JVM/AOT/native paths and the dynamic types actually used.
6. Clarify legacy data readability, concurrent two-version deployment, and recovery if needed.

A good solution must state which versions are actually resolved and why the test suite can observe the relevant changes. Merely listing new dependencies or seeing the application start up is not enough.

## 16. Key Takeaways

The release train coordinates Spring Data modules; BOMs and dependency management help select a version set, yet the contracts used by the application still require verification. The train version, Commons version, and store module versions are pieces of information that must be cross-checked in their proper roles.

Effective upgrade tracking connects release notes to repository APIs, queries, mapping, lifecycle, and deployment artifacts. Source compatibility, runtime compatibility, legacy data, and AOT/native are complementary layers of evidence that must be evaluated against the capabilities of each module and actual datastore.
