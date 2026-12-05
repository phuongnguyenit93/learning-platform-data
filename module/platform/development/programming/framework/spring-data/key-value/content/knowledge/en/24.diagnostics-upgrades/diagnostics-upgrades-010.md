# Regression Testing When Upgrading or Swapping Storage Adapters

Spring Data KeyValue decouples data manipulation APIs from how an adapter stores keys and values. Thanks to this abstraction, an application can continue using `KeyValueTemplate` or repositories when upgrading Spring Data versions or switching to another adapter. However, the same API call does not guarantee every adapter shares identical behavior for mapping, querying, sorting, resource lifecycles, concurrency, or data durability.

Regression testing must define the contract the application actually depends on, run the same test suite against both the current adapter and the target adapter, and then additionally test intentional differences of the new backend. When upgrading the framework, test dependency alignment, configuration, mapping, and changed APIs. When swapping adapters, additionally test existing data, serialization, query semantics, and the data migration plan.

## 1. Scoping Changes Before Upgrading

Two common types of changes:

| Change | Example | Risks to Verify |
|---|---|---|
| Upgrade Spring Data KeyValue | Bump version via Spring Boot BOM | APIs, dependency alignment, mapping, query engine, bean configuration |
| Swap adapter | Move from Map adapter to another backend adapter | Keyspace, IDs, conversion, query semantics, durability, concurrency |
| Upgrade both framework and adapter | Upgrade Spring Boot, Spring Data, and backend client together | Hard to isolate root cause when regressions appear |

If possible, separate framework upgrades and adapter swaps into distinct changes. When both must happen together, document every changed component and prepare tests capable of isolating failures by layer.

Before modifying code, record the application baseline:

- Active Spring Boot and Spring Data versions.
- Adapter implementation and backend client version.
- Keyspace, converter, type metadata, and repository scanning configurations.
- Query methods and template operations invoked by use cases.
- Sorting, range, null, duplicate ID, concurrency, and lifecycle behaviors the application relies on.
- Data scale, restart handling, backups, and durability requirements.

The baseline helps distinguish behavioral changes caused by the upgrade from changes caused by the application or test data.

## 2. Defining the Storage Contract Your Application Needs

Do not write regression tests based solely on the method list of `KeyValueAdapter`. First describe the behavior the application requires from the store:

1. Each entity is located by keyspace and ID.
2. Insert, read, update, and delete produce accurate results.
3. Mapping preserves IDs, inherited properties, and required nested properties.
4. Criteria queries return the right entity set under the operators used by the application.
5. `count`, `exists`, sorting, and ranges have semantics suitable for the use case.
6. Iterators or Streams are closed properly if the adapter allocates iteration resources.
7. Update conflicts are handled under the chosen concurrency policy.
8. Adapter lifecycle and post-restart data match operational requirements.

This contract forms the shared baseline to run on both the old and new adapters. Features supported only by the new backend—such as transactions, indexes, or TTL—need separate tests rather than forcing every adapter to share identical features.

## 3. Using a Stable Entity for Contract Tests

Create a fixture representing the mappings your application uses:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String name;
    private String status;
    private Instant createdAt;

    protected Person() {
    }

    public Person(String id, String name, String status, Instant createdAt) {
        this.id = id;
        this.name = name;
        this.status = status;
        this.createdAt = createdAt;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public String getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }

    public void rename(String name) {
        this.name = name;
    }
}
```

If the application uses entity inheritance, collections, enums, custom converters, or temporal types, include representative cases in the fixture. You do not need to put every domain object into one contract test; choose the data types and mappings your application actually relies on.

## 4. Organizing Shared Contract Tests

An effective approach is writing a contract test suite and running it under each adapter configuration. The shared tests depend only on `KeyValueTemplate`; each dedicated test configuration supplies a template wired to the adapter under test.

Example structure:

```text
src/test/java
└── storage
    ├── KeyValueAdapterContract.java
    ├── MapAdapterContractTest.java
    └── TargetAdapterContractTest.java
```

Contract tests should focus on shared behavior without directly accessing internal structures of a specific adapter. For backend-specific differences, add supplementary tests in separate test classes.

Example CRUD contract section:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

abstract class KeyValueAdapterContract {

    @Autowired
    protected KeyValueTemplate template;

    protected Person person(String id, String status) {
        return new Person(
            id,
            "Person " + id,
            status,
            Instant.parse("2026-01-10T08:00:00Z")
        );
    }

    @BeforeEach
    void cleanKeyspace() {
        template.deleteAllOf(Person.class);
    }

    @Test
    void supportsInsertReadUpdateAndDelete() {
        Person person = new Person(
            "contract-101", "An", "ACTIVE",
            Instant.parse("2026-01-10T08:00:00Z")
        );

        template.insert(person);

        Person loaded = template.findById("contract-101", Person.class);
        assertThat(loaded).isNotNull();
        assertThat(loaded.getName()).isEqualTo("An");

        loaded.rename("An Nguyen");
        template.update(loaded);

        Person updated = template.findById("contract-101", Person.class);
        assertThat(updated.getName()).isEqualTo("An Nguyen");

        template.delete("contract-101", Person.class);
        assertThat(template.findById("contract-101", Person.class)).isNull();
    }
}
```

This is an illustrative base test class. Each concrete test must load a Spring context with the appropriate adapter and supply a `KeyValueTemplate`. Configuration may use profiles, test configurations, or Testcontainers depending on the backend. If the API in your version returns `Optional` or another result type for an operation, adjust assertions to match the actual signature.

## 5. Running the Same Contract on Old and New Adapters

Two concrete test classes can extend the contract:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("keyvalue-map")
class MapAdapterContractTest extends KeyValueAdapterContract {
}
```

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("keyvalue-target")
class TargetAdapterContractTest extends KeyValueAdapterContract {
}
```

Each test profile should configure one corresponding adapter and a single `KeyValueTemplate` in the context. If both adapters can be active in the same JVM, use separate contexts or configurations to avoid bean ambiguity and prevent two adapters from registering for the same repository.

When migrating adapters, run the contract against the old adapter first to confirm the baseline. Then run the exact same contract against the new adapter. Compare results by the application contract, not by internal details such as Map iteration order or object identity if the application does not guarantee those properties.

## 6. CRUD and Keyspace Test Matrix

Verify at minimum:

| Group | Case | Expected Outcome |
|---|---|---|
| Insert | New ID in keyspace | Entity can be read back |
| Duplicate ID | Write an already-existing ID | Behavior matches application/adapter insert contract |
| Read | Existing ID | Correct entity and properties |
| Read missing | Nonexistent ID | Absent result matching API return type |
| Update | Modify property | Updated value is read back |
| Delete | Delete existing ID | Entity is no longer in keyspace |
| Delete missing | Delete nonexistent ID | Stable behavior without affecting other entities |
| Keyspace isolation | Two entities with same ID in two keyspaces | No cross-overwrite or cross-deletion |
| Bulk operation | Multiple entities | Accurate counts and result sets |

In particular, do not assume `insert` and `update` share identical semantics across backends. Some adapters treat duplicate keys as an error, while others may replace entries depending on the API invoked. The application must choose an explicit contract and test that behavior.

## 7. Testing Mapping and Conversion

A new adapter may use a different serializer or converter than the old adapter. Test round-trips for:

- `@Id` and `@KeySpace` keyspaces.
- Properties inherited from a parent class.
- Enums, temporal types, and numeric types.
- Collections, nested Maps, and child objects.
- Nulls or missing properties.
- Custom converters and type metadata.
- Properties whose name or type changed across application versions.

Round-trip test example:

```java
@Test
void preservesMappedPropertiesAcrossRoundTrip() {
    Instant createdAt = Instant.parse("2026-02-12T09:30:00Z");
    Person person = new Person("mapping-101", "Binh", "ACTIVE", createdAt);

    template.insert(person);

    Person loaded = template.findById("mapping-101", Person.class);

    assertThat(loaded.getId()).isEqualTo("mapping-101");
    assertThat(loaded.getName()).isEqualTo("Binh");
    assertThat(loaded.getStatus()).isEqualTo("ACTIVE");
    assertThat(loaded.getCreatedAt()).isEqualTo(createdAt);
}
```

Do not use `isSameAs(person)` as a default round-trip assertion. An adapter may serialize values and construct a new instance on read. Usually what needs to be preserved is values and mapping, not Java object identity.

## 8. Testing Query Semantics

Query methods and `KeyValueTemplate` queries can depend on the query engine, criteria accessor, and adapter capabilities. Build a test suite for the exact operators your application uses:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

@Test
void filtersByCriteriaAndCountsTheSameResultSet() {
    template.insert(person("q-1", "ACTIVE"));
    template.insert(person("q-2", "INACTIVE"));
    template.insert(person("q-3", "ACTIVE"));

    KeyValueQuery<Criteria> query = new KeyValueQuery<>(
        Criteria.where("status").is("ACTIVE")
    );

    List<Person> result = new ArrayList<>();
    template.find(query, Person.class).forEach(result::add);

    assertThat(result).hasSize(2);
    assertThat(template.count(query, Person.class)).isEqualTo(2L);
    assertThat(template.exists(query, Person.class)).isTrue();
}
```

Cases to include:

1. Single-value equality criteria.
2. `and`/`or` combinations if used by the application.
3. Greater-than/less-than, `in`, or ignore-case operators if supported.
4. Non-matching queries return empty collections, count of 0, and `exists` false.
5. Queries on inherited or nested properties.
6. Values containing special characters handled safely as values.
7. Queries stay scoped to the entity type's keyspace.

Do not force a new adapter to support operators the application does not use. However, every query that has become part of a use case's contract must have a regression test.

## 9. Testing Sort, Range, and Result Ordering

If the application uses `findInRange`, verify `offset` and `rows` with a deterministically sized dataset:

```java
@Test
void returnsRequestedRange() {
    template.insert(person("r-1", "ACTIVE"));
    template.insert(person("r-2", "ACTIVE"));
    template.insert(person("r-3", "ACTIVE"));
    template.insert(person("r-4", "ACTIVE"));

    KeyValueQuery<Criteria> query = new KeyValueQuery<>(
        Criteria.where("status").is("ACTIVE")
    );

    List<Person> range = new ArrayList<>();
    template.findInRange(query, Person.class, 1, 2).forEach(range::add);

    assertThat(range).hasSize(2);
}
```

This test verifies only the size of the slice. If the application relies on a specific order, configure an adapter-supported sort and assert by ID. Never rely on incidental Map iteration order as a contract.

Also test offset equal to 0, offset past the end, `rows` smaller than remaining items, empty queries, and sorting with duplicate values. If sorting is unsupported or has different semantics on the new adapter, decide whether that is an acceptable difference or a blocker.

## 10. Testing Lifecycle and Resources

If an adapter returns a `CloseableIterator` when iterating entries, regression tests must verify:

- Reading to completion and closing releases the cursor.
- Stopping early still closes the cursor.
- Exceptions during entry processing still close the cursor.
- Streams created from iterators are closed properly.
- Multiple iterators do not unintentionally share a cursor.
- `KeyValueAdapter.destroy()` releases adapter-level resources according to the bean lifecycle.

Moving from a Map adapter to a backend with cursors or network connections can require stricter cleanup. Tests that only exhaust the iterator without checking `close()` can miss resource leaks.

## 11. Testing Concurrency and Durability by Contract

Do not assume every adapter has identical concurrency semantics. Define what the application needs:

- Are single-key updates atomic?
- Is there optimistic locking or version checking?
- Can two concurrent read-modify-write requests on the same entity cause a lost update?
- Do multiple instances see the same data?
- Does data survive restarts?
- Does the adapter support transactions or only single-key atomic operations?

The Map adapter is typically suited for transient data in a single JVM and does not provide durability across restarts. A new backend may persist durably yet introduce its own consistency, transaction, and retry semantics. Test these requirements against the application contract and document intentional differences.

## 12. Upgrading Spring Data Versions Safely

When upgrading Spring Boot or Spring Data:

1. Check the dependency tree to verify Spring Data modules are managed together under a compatible release train.
2. Prefer Spring Boot's dependency management/BOM over overriding individual artifacts piecemeal.
3. Inspect deprecated APIs, package moves, and method signatures implemented by custom adapters.
4. Check repository scanning configuration, bean names, and constructor injection.
5. Run unit tests, adapter contract tests, and integration tests.
6. Inspect startup logs for repository assignment or mapping warnings.
7. Run smoke tests in a production-like environment before deploying.

Do not upgrade a single Spring Data artifact to a version from a different release train while related modules are incompatible. The dependency tree and dependency management are the authoritative check for the versions actually built.

## 13. Swapping Adapters and Controlling Data Migration

When swapping adapters, testing on empty data is not enough. Prepare fixtures representative of existing production data:

- Real keyspaces and IDs.
- Values written by previous application versions.
- Active entity types and custom converters.
- Nulls, missing fields, enums, and legacy temporal types.
- Data carrying older versions/schemas.
- Entry counts and value sizes close to operational data.

If the serialization format changes, provide a migration or compatibility reader. Do not assume the new adapter can read legacy data merely because the same entity classes compile.

A cutover workflow can include:

1. Taking a backup or exporting data from the old adapter.
2. Running migration against a copy of the data.
3. Reading back with the new adapter and verifying counts, IDs, keyspaces, and critical checksums/values.
4. Running contract and use-case integration tests on the migrated data.
5. Rehearsing rollback or keeping a path back to the old adapter.
6. Shifting traffic only once data and behavior have been verified.

If using dual-write during a transition period, ensure idempotency, discrepancy reconciliation, and a policy for handling cases where one store succeeds and the other fails. Do not use dual-write without a mechanism to detect and repair divergence.

## 14. Distinguishing Shared Contract from Backend-Specific Capabilities

Not every difference between adapters is a regression. Split tests into two categories:

| Group | Example | How to Handle |
|---|---|---|
| Shared application contract | CRUD, keyspace isolation, mapping, active queries | Must pass on every accepted adapter |
| Backend-specific capability | TTL, transactions, native indexes, scan cursors, atomic increments | Test separately and document deployment preconditions |
| Differences the application does not depend on | Iteration order, object identity, internal exception types | Avoid turning into shared assertions |
| Differences breaking use cases | Lost properties, wrong queries, cross-keyspace deletes | Regressions to fix, or the adapter is unsuitable |

This classification keeps the test suite from being either too weak or overly tied to implementation details. Shared contracts protect application behavior; capability tests protect specialized features the application intentionally uses.

## 15. CI Gate for Adapter or Dependency Changes

A suitable pipeline can run in order:

```text
Compile
  -> Unit tests
  -> Shared adapter contract tests
  -> Adapter-specific integration tests
  -> Migration/compatibility tests
  -> Concurrency and lifecycle tests (when applicable)
  -> Package and startup smoke test
```

Promote artifacts only when mandatory tests pass. If backend integration requires an external service, use Testcontainers or a managed CI environment; do not replace integration tests with mocks and conclude the backend is compatible.

Archive test results by adapter profile and dependency version so when a regression appears, you can pinpoint which change caused it. For migration tests, keep legacy data fixtures in the test repository so future upgrades can re-run them.

## 16. Common Mistakes

**Testing only the new adapter.** Without a baseline, it is hard to detect legacy behaviors the application depended on.

**Testing only CRUD.** Mapping, Criteria, sorting, ranges, lifecycles, and concurrency can change independently.

**Comparing object identity across adapters.** Adapters may serialize and instantiate new objects; usually compare values instead.

**Assuming every adapter supports identical query operators.** Test only the contract the application uses and guaranteed capabilities.

**Using Map tests to represent a production backend.** Maps do not prove durability, transactions, network failures, or distributed concurrency.

**Ignoring existing data when swapping adapters.** Serialization and type metadata can render old data unreadable.

**Upgrading multiple dependencies simultaneously without a baseline.** When tests fail, it is difficult to tell which change broke them.

**Using `@Transactional` to clean up all adapters.** Adapters that do not participate in a transaction manager will not roll back as expected.

## 17. Checklist Before Accepting an Upgrade

- Recorded current Spring Boot, Spring Data, and adapter versions.
- Defined the KeyValue contract that use cases depend on.
- Ran the same contract tests on both old and new adapters.
- Verified CRUD, duplicate IDs, and keyspace isolation.
- Verified round-trip mapping, converters, and inherited data.
- Verified Criteria, `count`, `exists`, sorting, and ranges for queries used by the application.
- Verified Iterator, Stream, and adapter lifecycles where resources exist.
- Evaluated concurrency, transactions, and durability against real requirements.
- Managed dependency versions consistently.
- Rehearsed legacy data fixtures and migration/rollback when swapping adapters.
- Executed integration tests against the real backend or Testcontainers.
- Configured CI gates and stored results by adapter/version.

Regression testing during upgrades or adapter swaps must protect the contract the application actually uses while recognizing backend-dependent capabilities. Running the same contract tests on old and new adapters, testing mapping/querying/lifecycle, and testing migration on representative data catches behavioral changes before deployment.
