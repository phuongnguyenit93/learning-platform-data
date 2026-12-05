# Comparing API Changes and Query Defaults Across Version Lines

When upgrading Spring Data KeyValue, you must check three areas simultaneously: the public APIs your application calls, the paired Spring Data Commons/Spring Framework versions, and the default behavior of the query engine/adapter. An application may compile cleanly yet still change its query, sort, or mapping behavior when dependencies are upgraded. Conversely, a major-version change in Spring Data Commons can affect custom repositories even when KeyValue-specific APIs have not changed.

This lesson uses the Spring Data KeyValue 3.5.x and 4.0.x version lines as comparison examples. At the time of reference, the 3.5.13 and 4.0.9 documentation show the same primary defaults for Map repositories and `KeyValueTemplate`; the 4.0 line adds the `KeySpaceStore`/`keySpaceStoreRef` API, while Spring Data 4 switches to JSpecify nullability annotations. An important security change involving `Sort` and `SpelPropertyComparator` also has its own patched version milestones.

## 1. Identifying the Exact Versions to Compare

Before reading Javadoc, know the exact versions your application currently uses. Spring Data comprises multiple modules that can carry different major/minor numbers; do not deduce the KeyValue version solely from the Spring Boot or Spring Data Commons version.

Record at minimum:

- Spring Boot version (if the application uses Boot).
- Spring Framework version.
- Spring Data Commons version.
- Spring Data KeyValue version.
- Additional adapters or integrations used by the application.
- Java runtime and build tool.

Example pre-upgrade comparison table:

| Component | Current Line | Target Line |
|---|---|---|
| Spring Data KeyValue | 3.5.x | 4.0.x |
| Spring Data Commons | Matching 3.5.x | Matching 4.0.x |
| Spring Framework | Per current release train | Per target release train requirements |
| Adapter | Current compatible version | Version compatible with target KeyValue |
| Java | Current runtime | Target platform minimum runtime |

Do not upgrade `spring-data-keyvalue` alone to an arbitrary version while keeping `spring-data-commons` on another version. Use the Spring Data Release Train BOM to obtain a compatibility-tested set of versions. If the application uses Spring Boot, Boot already manages a Spring Data set; override the BOM only for an explicit reason after verifying compatibility.

Maven example using the Spring Data BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data-release}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
```

`spring-data-release` is the release train version, not the `spring-data-keyvalue` module version. If using Spring Boot dependency management, importing a separate standalone BOM is normally unnecessary; follow Boot's guidance and inspect the dependency tree after making changes.

## 2. Comparing APIs Using Version-Matched Documentation

Do not use the `current` documentation page to conclude whether an API existed in an older version. Open the version-specific Javadoc for both lines and compare:

1. Does the class/interface still exist?
2. Did the package change?
3. Did constructors or method signatures change?
4. Were overloads or generic bounds added or removed?
5. Did annotations gain attributes, change defaults, or change types?
6. Does the API have `@Deprecated`, `since`, or a replacement?
7. Did the nullability contract change?

For KeyValue, the API categories to inspect directly include:

| Area | APIs to Compare |
|---|---|
| Mapping | `@KeySpace`, `KeyValueMappingContext`, `KeyValuePersistentEntity` |
| Template | `KeyValueOperations`, `KeyValueTemplate`, `KeyValueAdapter` |
| Map storage | `MapKeyValueAdapter`, `KeySpaceStore`, `@EnableMapRepositories` |
| Repository | `KeyValueRepository`, `SimpleKeyValueRepository` |
| Query | `KeyValueQuery`, `QueryEngine`, `PredicateQueryCreator`, `SpELQueryEngine` |
| Repository factory | `KeyValueRepositoryFactory`, `KeyValueRepositoryFactoryBean`, `QueryCreatorType` |

Pay special attention to application code extending classes in `support` packages, implementing adapters, custom query creators, custom query engines, or custom repository factories. These extension points are usually more sensitive than basic CRUD APIs.

## 3. Example API Added in 4.0: KeySpaceStore

A concrete change in Map repository configuration is `KeySpaceStore` and the `keySpaceStoreRef` attribute on `@EnableMapRepositories`. Javadoc marks `keySpaceStoreRef` as available since Spring Data KeyValue 4.0.

This API lets you configure a `KeySpaceStore` bean as the provider of Maps per keyspace. It expands how the storage backend underneath Map repositories can be selected:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.KeySpaceStore;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(keySpaceStoreRef = "store")
class MapStoreConfiguration {

    @Bean
    KeySpaceStore store() {
        Map<String, Map<Object, Object>> keyspaces =
                new ConcurrentHashMap<>();

        return new KeySpaceStore() {

            @Override
            public Map<Object, Object> getKeySpace(String keyspace) {
                return keyspaces.computeIfAbsent(
                        keyspace,
                        ignored -> new ConcurrentHashMap<>()
                );
            }

            @Override
            public void clear() {
                keyspaces.clear();
            }
        };
    }
}
```

The example still uses an in-memory Map, but replaces what manages the Maps per keyspace. Another implementation can plug in a different storage abstraction as long as it satisfies the `KeySpaceStore` contract.

When `keySpaceStoreRef` is configured, it selects the `KeySpaceStore` bean by name. `@EnableMapRepositories` Javadoc also notes that `mapType` defaults to `ConcurrentHashMap`; `mapType` is ignored when an explicit `KeySpaceStore` is present or when the `ApplicationContext` already has its own `KeyValueTemplate`. Therefore, if your application relies on `mapType`, check whether an upgrade adds `keySpaceStoreRef` or a custom template that alters the storage source.

In the 3.5 line, Map repository configuration typically chooses the Map type via `mapType` or provides a custom `KeyValueTemplate`/adapter. Do not reference `KeySpaceStore` or `keySpaceStoreRef` in source that must compile against 3.5.x; this API is marked `Since 4.0`.

## 4. Map Repository Query Defaults: 3.5 and 4.0

Comparing the Map Repositories documentation for Spring Data KeyValue 3.5.13 and 4.0.9 shows that the default query creator remains `PredicateQueryCreator`. It allows Spring Data to derive query and sort expressions from repository method names.

Example:

```java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;
import org.springframework.data.repository.CrudRepository;

@Configuration
@EnableMapRepositories(basePackageClasses = PersonRepository.class)
class KeyValueConfiguration {
}

interface PersonRepository extends CrudRepository<Person, String> {
    List<Person> findByLastname(String lastname);
}
```

In both compared documentation lines:

- `@EnableMapRepositories` activates Map repositories.
- Map repositories run on `KeyValueTemplate`.
- The default query creator is `PredicateQueryCreator`.
- `QueryEngine` and `QueryCreator` can be replaced with custom configuration.
- The query engine must understand the query type produced by the query creator.

| Map Repository Behavior | 3.5.13 | 4.0.9 |
|---|---|---|
| Default query creator | `PredicateQueryCreator` | `PredicateQueryCreator` |
| Derived queries by method name | Yes | Yes |
| Derived sorting by method name | Yes | Yes |
| Customizable `QueryEngine`/`QueryCreator` | Yes | Yes |
| Requires query engine compatible with creator | Yes | Yes |
| `keySpaceStoreRef` configuration | Not in 3.5 line | Yes, since 4.0 |

Therefore, do not assume upgrading from 3.5 to 4.0 automatically changes all derived query semantics on Map repositories. Inspect the actual query methods and adapter in use, and check whether newly added configuration APIs change the backend.

## 5. Distinguishing Repository Query Defaults from Template Query Defaults

A common source of confusion is conflating Map repository's query creator with `KeyValueTemplate`'s query engine. These are two related configuration paths with different roles.

**Map repository:** both the 3.5 and 4.0 docs state `PredicateQueryCreator` is the default query creator to build predicates from method names.

**KeyValueTemplate:** documentation for both lines describes the default Map adapter as using `ConcurrentHashMap`, and direct queries/sorts through the template default to `SpELQueryEngine`. Sorting is handled via `SpelPropertyComparator` derived from the `Sort` clause.

| Component | Documented Default | Scope |
|---|---|---|
| Template's default Map adapter | Map backed by `ConcurrentHashMap` | In-memory storage |
| Map repository query creator | `PredicateQueryCreator` | Derived queries from method names |
| Template query engine | `SpELQueryEngine` | Direct queries via `KeyValueTemplate` |
| Template sort | `SpelPropertyComparator` | Property sorting via SpEL |

Example of querying directly via template:

```java
import java.util.List;

import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("lastname == 'targaryen'");

List<Person> people = keyValueTemplate.find(query, Person.class);
```

Sorting example:

```java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("lastname == 'baratheon'");

query.setSort(Sort.by(Sort.Direction.DESC, "age"));

List<Person> people = keyValueTemplate.find(query, Person.class);
```

When using SpEL to query or sort properties, entities need appropriate getters and setters per the Template API docs. If the application switches from a repository method to querying directly via template, do not assume both paths use the same query creator.

## 6. QueryEngine and QueryCreator Must Be Compatible

`QueryCreator` converts derived query metadata into a criteria representation. `QueryEngine` executes those criteria against the adapter. If you customize one side without the other, the repository may initialize successfully yet fail when queries execute.

For example, configuring a creator that emits `Predicate` requires a query engine capable of evaluating that predicate. If the engine only processes SpEL expressions, the configuration pair is incompatible.

When upgrading, verify:

- Does `@EnableMapRepositories.queryCreator` still reference an existing class with the right constructor?
- Does `queryEngineFactory` still implement the current contract?
- Is any custom `SortAccessor` or comparator still compatible?
- Does a custom `KeyValueAdapter` support the criteria type passed down by the query engine?
- Do tests run actual queries on real data rather than merely verifying the repository bean is created?

Have a test for each critical query pattern: equality, range, `In`, nested properties if used, sorting, paging, and empty queries. Keywords or operators unsupported by the adapter should be explicitly defined in the application's contract.

## 7. Nullability Changes in Spring Data 4

Spring Data 4 together with Spring Framework 7 migrate API nullability to JSpecify. Spring's own nullability annotations such as `org.springframework.lang.Nullable` and `@NonNullApi` are marked deprecated in Spring Framework 7; Spring Data recommends using JSpecify for new nullability constraints.

This is especially relevant if your application:

- Writes custom repository interfaces or custom repository implementations.
- Overrides methods from Spring Data APIs.
- Integrates Kotlin and relies on Java API null-safety.
- Uses reflection to inspect nullability annotations.
- Has custom utilities parsing `@NonNullApi` or `@Nullable`.

Example declaring a possibly absent result with JSpecify:

```java
import org.jspecify.annotations.Nullable;

public interface ProductLookup {

    @Nullable
    Product findLegacyProduct(String id);
}
```

For CRUD repositories, prefer return types that express absence explicitly such as `Optional<Product>` for single-value lookups. When overriding methods with nullness contracts, repeat the appropriate annotations; nullness annotations are not automatically inherited in the way one might assume from a superclass.

In Spring Data Commons, `NullableUtils` is marked deprecated starting in 4.0 in favor of `Nullness` and JSpecify. If internal code calls this utility directly, read the Javadoc of your exact version to migrate to the replacement API. This is a change in shared Commons, not a KeyValue-specific query creator change.

## 8. Security Considerations When Upgrading Queries and Sort

Spring disclosed CVE-2026-41719 for Spring Data KeyValue: SpEL injection can occur if an application passes a `Sort` from untrusted input into a repository query method that uses `SpelPropertyComparator`.

The advisory specifies conditions that must all hold:

1. The application uses `SpelPropertyComparator` for sorting.
2. The method can be invoked from untrusted input, such as a custom REST endpoint.
3. Unsanitized sort input is passed directly into the method.

Affected versions listed by the advisory include 4.0.0–4.0.5, 3.5.0–3.5.11, and some older lines. The corresponding OSS patched milestones are 4.0.6 and 3.5.12. When upgrading, adopt the latest supported patch release in a compatible release train rather than stopping at the minimum patch version if newer service releases exist.

In addition to upgrading versions, APIs accepting sort parameters from clients should use an allow-list:

```java
private static final Set<String> ALLOWED_SORT_PROPERTIES =
        Set.of("name", "price", "createdAt");

Sort toSort(String requestedProperty, boolean descending) {
    if (!ALLOWED_SORT_PROPERTIES.contains(requestedProperty)) {
        throw new IllegalArgumentException("Unsupported sort property");
    }

    Sort.Direction direction = descending
            ? Sort.Direction.DESC
            : Sort.Direction.ASC;

    return Sort.by(direction, requestedProperty);
}
```

Do not pass arbitrary sort strings from query parameters straight into `Sort.by(...)`. An allow-list restricts clients to properties explicitly exposed by the API and reduces risk when sort accessors or comparators differ between versions.

## 9. Comparing Dependencies and APIs in Your Project

When verifying that the application loads the right versions, use your build tool's dependency report:

```bash
mvn dependency:tree -Dincludes=org.springframework.data:*,org.springframework:spring-core
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Check the following points in the output:

- Only one effective version exists for each Spring Data artifact.
- `spring-data-keyvalue` and `spring-data-commons` belong to the same compatible release train.
- Spring Framework version matches the release train.
- No dependency transitively pulls in an unexpectedly older version.
- External adapters are upgraded alongside the module they integrate with.

If compilation fails after changing versions, classify by cause:

| Symptom | Investigation Direction |
|---|---|
| `cannot find symbol` | Class/method was renamed, moved package, or does not exist in target version |
| `method does not override` | Superclass/interface method signature changed |
| Constructor mismatch | Factory/adapter extension point has new constructor or generic bounds |
| Nullability/Kotlin errors | JSpecify contract, `@Nullable`, or override annotations |
| `NoSuchMethodError` at runtime | Dependency conflict; compile classpath and runtime classpath differ |
| Repository creates fine, but queries fail | Incompatible `QueryCreator`, `QueryEngine`, criteria, or adapter |
| Sort fails on input | Check comparator, allow-list, and CVE-2026-41719 |

## 10. Step-by-Step Upgrade Procedure

Upgrading across a major line should follow controlled steps:

1. **Capture a baseline:** record the dependency tree, JDK, Spring Boot/Framework versions, test results, and key queries.
2. **Choose the release train:** verify Boot/Framework compatibility and use the BOM to align Spring Data modules.
3. **Read release notes:** if jumping across multiple lines, read the notes for every intermediate line, not just the target version.
4. **Cross-check Javadoc:** inspect constructors, methods, annotation attributes, defaults, and deprecations for all extension points used.
5. **Verify query defaults:** confirm `PredicateQueryCreator`, `SpELQueryEngine`, sort accessors, and adapter configuration.
6. **Review new APIs:** if on 4.0+, consider `KeySpaceStore`/`keySpaceStoreRef` when custom storage backends are needed.
7. **Review nullability:** migrate custom APIs to JSpecify and handle deprecated utilities in Commons.
8. **Review security:** verify patched versions for CVE-2026-41719 and ensure client sort inputs are allow-listed.
9. **Compile first:** fix compilation errors and do not ignore newly surfaced deprecation warnings.
10. **Run repository tests:** CRUD, ID generation, duplicate keys, derived queries, sorting, paging, mapping, and custom adapters.
11. **Run integration tests:** verify semantics on the real adapter, especially if the adapter has its own query engine.
12. **Compare against baseline:** compare before/after results using the same dataset and assertions; also check latency if the query engine or sort accessor changed.
13. **Deploy with observability:** monitor exceptions, query latency, heap, and logs after upgrading; keep rollback readiness per your application's release process.

## 11. Regression Test Matrix for KeyValue

A compact matrix ensures default behaviors are not overlooked:

| Area | Required Test | What to Confirm |
|---|---|---|
| Mapping | Save and read entity with `@Id`, `@KeySpace` | ID, keyspace, and property mapping remain unchanged |
| CRUD | Insert, update, delete, exists, find | Repository contract still holds |
| ID | Auto-generated IDs and pre-assigned IDs | Entity state detection and generator work properly |
| Derived query | Equality, range, `In`, `And`/`Or` in use | `PredicateQueryCreator` produces expected results |
| Template query | Direct SpEL queries | `SpELQueryEngine` and property accessors work |
| Sort | Fixed sort and API-driven sort | Ordering is accurate; input properties are allow-listed |
| Query customization | Custom `QueryCreator`/`QueryEngine` | Both components are compatible |
| Storage | `mapType`, `KeySpaceStore`, or custom template | Right store selected with proper lifecycle |
| Nullability | Custom repository APIs and Kotlin callers if any | JSpecify contract is accurate |
| Adapter | Integration tests on real store | Queries, transactions, and errors match adapter semantics |

Do not merely test that the application starts up. Many differences only appear when queries execute with specific data, sorts, or property types.

## 12. Common Mistakes When Comparing Versions

**Using `current` Javadoc for an older version.** A new method may not exist in the currently running version. Open versioned docs for both source and target.

**Upgrading one Spring Data module alone.** This can create incompatible Commons/KeyValue combinations. Use the release train BOM and inspect the dependency tree.

**Confusing query creator with query engine.** Map repository's `PredicateQueryCreator` and template query's `SpELQueryEngine` are two separate parts. Inspect the exact query path your application uses.

**Assuming query defaults changed merely because the major version incremented.** Documentation comparisons show 3.5.13 and 4.0.9 both describe `PredicateQueryCreator` as default for Map repositories. Check each default instead of guessing from the major number.

**Overlooking new Map storage APIs.** `KeySpaceStore`/`keySpaceStoreRef` exist since 4.0; when needing a custom backend, check this API instead of forcing everything through `mapType`.

**Ignoring JSpecify.** Custom repository overrides or Kotlin integrations can emit nullability warnings or contract mismatches when moving to Spring Data 4.

**Passing `Sort` directly from clients.** Untrusted sort properties can open SpEL risks on affected versions. Upgrade to patched releases and allow-list properties.

**Compiling without running queries.** Query engine and adapter may be incompatible even when repository beans instantiate fine. Run integration tests with real queries.

## 13. Versioned Reference Documentation

- [Spring Data KeyValue 3.5 — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/3.5/keyvalue/repository/map-repositories.html)
- [Spring Data KeyValue 4.0 — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.0/keyvalue/repository/map-repositories.html)
- [Spring Data KeyValue 3.5 — Template API](https://docs.spring.io/spring-data/keyvalue/reference/3.5/keyvalue/template.html)
- [Spring Data KeyValue 4.0 — Template API](https://docs.spring.io/spring-data/keyvalue/reference/4.0/keyvalue/template.html)
- [Javadoc: EnableMapRepositories](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Spring Data Commons — Dependencies and BOM](https://docs.spring.io/spring-data/commons/reference/dependencies.html)
- [Spring Data Commons — Null Handling and JSpecify](https://docs.spring.io/spring-data/commons/reference/repositories/null-handling.html)
- [Spring Security Advisory: CVE-2026-41719](https://spring.io/security/cve-2026-41719)

Version comparison is effective when you compare matching release trains, read APIs and defaults for the exact versions, and verify with tests on the real adapter. For Map repositories, the 3.5 and 4.0 lines keep the same default query creator in the compared docs; the notable differences lie in 4.0's new storage API, Spring Data 4 nullability, and security patches related to SpEL sorting.
