# Testing the Domain Model Before Optimizing the Mapping Mechanism

## 1. Why Prove Correctness First?

Spring Data's mapping mechanism must construct objects from stored data, convert types, and supply values to properties. The infrastructure may use constructors, factories, field accessors, setters, or optimized generated accessors depending on the model and module.

A change meant to reduce instantiation overhead can accidentally:

- Bypass validation that used to run inside the constructor.
- Drop the ID or version when creating an immutable copy.
- Alter values processed by getters, setters, or converters.
- Cause historical data to fail to load.
- Cause the framework to mistake an existing object for a new one.
- Overwrite unloaded data when saving an incomplete object.

Therefore, the first question is not "is a generated accessor used?", but "do creating, reading, modifying, and saving the model preserve the expected state and business rules?".

In Spring Data Commons, abstractions such as entity metadata, property metadata, and repositories express the shared model. Yet how converters, repositories, and stores execute an operation must be verified on the actual module.

## 2. Identify the Contracts to Preserve

Before optimizing, write down the observable behaviors the application must preserve.

| Behavior group | Example contract |
| --- | --- |
| Business invariants | Non-blank SKU, quantity greater than 0, non-negative unit price |
| Instantiation | Creator receives all required data without silently dropping state |
| Immutable copies | Changing quantity preserves ID, SKU, unit price, and version |
| Mapping | Property names, storage field names, and data types are handled accurately |
| Persistence lifecycle | Creation, receiving ID, updating, and optimistic locking work properly |
| Historical data | Old records load or are rejected according to the defined policy |
| Projection | Result type contains only requested data and is not used as a full entity |
| Performance | Meets measured targets without breaking any contract above |

You do not need a test for every single line of code. You need tests capable of catching unintended behavioral changes.

For example, a test checking only that a getter returns a field just assigned is far less valuable than a test proving a copy method does not lose the version used for optimistic locking.

## 3. Sample Model: Immutable Purchase Line

The example uses integer amounts representing unit prices in the smallest currency unit to focus on instantiation and mapping. This is not a complete monetary model for every system.

Model using Spring Data Commons annotations:

```java
package com.example.purchase;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.annotation.Transient;
import org.springframework.data.annotation.Version;

public final class PurchaseLine {

    @Id
    private final String id;

    private final String sku;
    private final int quantity;
    private final long unitPriceInCents;

    @Version
    private final Long version;

    @PersistenceCreator
    public PurchaseLine(
            String id,
            String sku,
            int quantity,
            long unitPriceInCents,
            Long version) {

        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                    "sku must not be blank");
        }

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }

        if (unitPriceInCents < 0) {
            throw new IllegalArgumentException(
                    "unitPriceInCents must not be negative");
        }

        this.id = id;
        this.sku = sku;
        this.quantity = quantity;
        this.unitPriceInCents = unitPriceInCents;
        this.version = version;
    }

    public static PurchaseLine create(
            String sku,
            int quantity,
            long unitPriceInCents) {
        return new PurchaseLine(
                null,
                sku,
                quantity,
                unitPriceInCents,
                null);
    }

    public PurchaseLine withId(String newId) {
        return new PurchaseLine(
                newId,
                sku,
                quantity,
                unitPriceInCents,
                version);
    }

    public PurchaseLine withVersion(Long newVersion) {
        return new PurchaseLine(
                id,
                sku,
                quantity,
                unitPriceInCents,
                newVersion);
    }

    public PurchaseLine changeQuantity(int newQuantity) {
        return new PurchaseLine(
                id,
                sku,
                newQuantity,
                unitPriceInCents,
                version);
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public long getUnitPriceInCents() {
        return unitPriceInCents;
    }

    public Long getVersion() {
        return version;
    }

    @Transient
    public long getTotalInCents() {
        return Math.multiplyExact(
                (long) quantity,
                unitPriceInCents);
    }
}
```

### Design Intentions

- The constructor allows null ID and version because a new object may not yet have persistence-assigned metadata.
- Validation applies both when the application creates a new instance and when the mapper rehydrates data.
- The `create` factory is for new creation and is not annotated as a persistence creator.
- The creator used for reads accepts both ID and version.
- State-changing methods return new instances.
- The total price is a derived value, not persisted as a second data source.
- `Math.multiplyExact` exposes overflow errors instead of silently returning a wrong result.

The example uses a regular class, so constructor mapping needs suitable parameter name information. Assume the artifact is compiled with parameter name metadata, such as via `-parameters`, or an equivalent mechanism supported by the mapper.

`@PersistenceCreator` designates the creator; it does not supply names for parameters missing metadata.

The test examples below use JUnit Jupiter. The code is written for inclusion in an application test project and does not replace dependency configuration and a real store environment.

## 4. First Test Layer: Pure Java Business Logic

Testing this layer requires no application context or database.

### 4.1. Rejecting Invalid State

```java
package com.example.purchase;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class PurchaseLineInvariantTest {

    @Test
    void rejectsInvalidBusinessState() {
        assertThrows(
                IllegalArgumentException.class,
                () -> PurchaseLine.create(null, 1, 100));

        assertThrows(
                IllegalArgumentException.class,
                () -> PurchaseLine.create("  ", 1, 100));

        assertThrows(
                IllegalArgumentException.class,
                () -> PurchaseLine.create("BOOK-01", 0, 100));

        assertThrows(
                IllegalArgumentException.class,
                () -> PurchaseLine.create("BOOK-01", 1, -1));
    }
}
```

These tests verify domain policy. They do not yet prove Spring Data uses the right constructor when reading data.

If a requirement emerges to allow quantity 0 to represent a specific state, update the contract and corresponding tests. Do not keep validation merely because it appeared in the example.

### 4.2. Verifying Copies Do Not Lose Metadata

```java
@Test
void quantityChangePreservesPersistentIdentity() {
    PurchaseLine original =
            new PurchaseLine(
                    "line-17",
                    "BOOK-01",
                    2,
                    125_000L,
                    3L);

    PurchaseLine changed = original.changeQuantity(5);

    assertAll(
            () -> assertNotSame(original, changed),
            () -> assertEquals(2, original.getQuantity()),
            () -> assertEquals(5, changed.getQuantity()),
            () -> assertEquals(
                    original.getId(),
                    changed.getId()),
            () -> assertEquals(
                    original.getSku(),
                    changed.getSku()),
            () -> assertEquals(
                    original.getUnitPriceInCents(),
                    changed.getUnitPriceInCents()),
            () -> assertEquals(
                    original.getVersion(),
                    changed.getVersion()),
            () -> assertEquals(
                    625_000L,
                    changed.getTotalInCents()));
}
```

This method snippet uses the corresponding JUnit Jupiter static assertions and belongs inside a test class.

This test catches a critical bug: a copy method mistakenly calling the `create` factory, resetting ID and version back to null.

Do not assert only the new quantity. If metadata is lost, business arithmetic may still look right while the next save breaks persistence lifecycle.

### 4.3. Checking Metadata Update Paths

The `withId` and `withVersion` methods may be used by immutable mapping infrastructure when the module supports that mechanism.

Verify that they:

- Change only the requested value.
- Preserve all remaining state.
- Do not mutate the original instance.
- Do not accidentally re-normalize data under a different policy.

Do not write tests assuming every store automatically discovers and invokes these methods. Whether the infrastructure actually uses them belongs to the mapping and integration test layers.

### 4.4. Checking Arithmetic Boundaries

```java
@Test
void totalFailsExplicitlyOnOverflow() {
    PurchaseLine line =
            PurchaseLine.create(
                    "BULK-01",
                    2,
                    Long.MAX_VALUE);

    assertThrows(
            ArithmeticException.class,
            line::getTotalInCents);
}
```

If the domain requires rejecting overflow immediately at object creation, move the check into the creator and update the test to reflect that policy.

What must be locked down before optimizing is where arithmetic errors are caught—never pick a faster implementation and let behavior change randomly.

## 5. Second Test Layer: Actual Converters and Metadata

An object constructible via `new` is not guaranteed to be reconstructed properly by a mapper. Converter tests catch errors in creators, property names, data types, and non-persistent properties.

The following section illustrates Spring Data MongoDB. Do not use `MappingMongoConverter` to infer JDBC or JPA behavior.

### 5.1. Minimal Converter Fixture

```java
package com.example.purchase;

import org.bson.Document;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.mongodb.core.convert.MappingMongoConverter;
import org.springframework.data.mongodb.core.convert.NoOpDbRefResolver;
import org.springframework.data.mongodb.core.mapping.MongoMappingContext;

import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class PurchaseLineMongoMappingTest {

    private MappingMongoConverter converter;

    @BeforeEach
    void setUp() throws Exception {
        MongoMappingContext context = new MongoMappingContext();
        context.setInitialEntitySet(Set.of(PurchaseLine.class));
        context.afterPropertiesSet();

        converter = new MappingMongoConverter(
                NoOpDbRefResolver.INSTANCE,
                context);
        converter.afterPropertiesSet();
    }

    @Test
    void readsRawDocumentThroughPersistentCreator() {
        Document source = new Document("_id", "line-17")
                .append("sku", "BOOK-01")
                .append("quantity", 2)
                .append("unitPriceInCents", 125_000L)
                .append("version", 3L);

        PurchaseLine restored =
                converter.read(PurchaseLine.class, source);

        assertAll(
                () -> assertEquals(
                        "line-17",
                        restored.getId()),
                () -> assertEquals(
                        "BOOK-01",
                        restored.getSku()),
                () -> assertEquals(
                        2,
                        restored.getQuantity()),
                () -> assertEquals(
                        125_000L,
                        restored.getUnitPriceInCents()),
                () -> assertEquals(
                        Long.valueOf(3L),
                        restored.getVersion()),
                () -> assertEquals(
                        250_000L,
                        restored.getTotalInCents()));
    }

    @Test
    void writesOnlyExpectedPersistentState() {
        PurchaseLine line =
                new PurchaseLine(
                        "line-17",
                        "BOOK-01",
                        2,
                        125_000L,
                        3L);

        Document target = new Document();
        converter.write(line, target);

        assertAll(
                () -> assertEquals(
                        "line-17",
                        target.get("_id")),
                () -> assertEquals(
                        "BOOK-01",
                        target.get("sku")),
                () -> assertEquals(
                        2,
                        ((Number) target.get("quantity")).intValue()),
                () -> assertEquals(
                        125_000L,
                        ((Number) target.get("unitPriceInCents"))
                                .longValue()),
                () -> assertEquals(
                        3L,
                        ((Number) target.get("version")).longValue()),
                () -> assertFalse(
                        target.containsKey("totalInCents")));
    }
}
```

This fixture needs no MongoDB connection and is not meant to test DBRefs. `NoOpDbRefResolver` is suitable because the sample model has no DBRefs.

If the application has custom conversions, naming strategies, type mappers, or other mapping configuration, a minimal fixture does not replace the converter configured in the application. Add tests using that configuration.

### 5.2. Why Prepare Independent Raw Documents?

Testing only:

```text
object → converter.write → converter.read → object
```

can miss bugs where both write and read paths share the same wrong convention.

For example, the application needs a `unit_price` field, yet the converter writes and reads `unitPrice`. A self-written round-trip still passes while real stored data is incompatible.

Therefore, include:

- Raw fixtures modeled on the real schema or production data.
- Independent read-direction tests.
- Independent write-direction tests.
- Selected representative round-trips.

There is no need to copy entire internal documents and assert strictly on every key like `_class` if the application does not treat those internals as a contract. Focus on persistent state and rules the application depends on.

### 5.3. Testing Invalid Data on Load

Create a raw document with `quantity = 0`, then read it with the converter.

The business expectation is that the data is rejected because the constructor forbids that quantity. The error may be wrapped in an instantiation or conversion exception.

When asserting errors:

- Confirm the root cause relates to the expected invariant.
- Distinguish it from missing-creator or type-mismatch errors.
- Avoid coupling tests to the entire internal message string.
- Never catch every exception and mark the test as PASS.

For example, a missing-dependency error also fails the test, yet proves nothing about constructor validation running.

## 6. Data Matrix to Test Before Changing the Instantiation Mechanism

| Scenario | What to confirm |
| --- | --- |
| All fields present, right types | Values assigned properly and metadata preserved |
| Missing optional field | Default or null matches policy |
| Missing required field | Error or planned migration behavior |
| Null value | Not equated with 0 or empty string |
| Differently typed numeric representation | Proper conversion or clear rejection |
| Field name differs from Java name | Renaming metadata is applied |
| Inherited or shadowed property | The right property participates in mapping |
| Computed field or getter | Not mistakenly stored if meant to be transient |
| Creator has validation | Validation still runs on load |
| Immutable object with ID/version | Copies preserve full persistent state |
| Partially projected data | Not treated as a complete entity safe for saving back |

You do not need to implement every row if your domain lacks that characteristic. Pick data capable of changing design decisions.

### Historical Data Is a Distinct Input

A new constructor forbidding null may be right for data created from today onward, yet break reading data stored years ago.

Before tightening invariants or switching primitives to wrappers, determine:

1. What states exist in old data?
2. Does the domain accept them?
3. Is migration required?
4. Do default values erase the "unknown" meaning?
5. Might multiple application versions run concurrently?

Do not handle historical data by silently changing constructors to "accept everything" merely so a benchmark runs.

## 7. Third Test Layer: Operating Against a Real Store

Converter tests do not prove the database assigns IDs, checks versions, or executes statements as expected.

For integration tests, use a test store environment configured like the application's real path at critical points: converters, callbacks, write concerns, transactions, or naming strategies.

### 7.1. Testing the Lifecycle of an Immutable Object

The method below sits in an integration test providing a `MongoTemplate template` field connected to a test MongoDB instance:

```java
@Test
void savesAndReloadsImmutableLine() {
    String collection =
            "purchase_line_test_"
                    + java.util.UUID.randomUUID()
                            .toString()
                            .replace("-", "");

    try {
        PurchaseLine draft =
                PurchaseLine.create(
                        "BOOK-01",
                        2,
                        125_000L);

        PurchaseLine saved =
                template.save(draft, collection);

        assertAll(
                () -> assertNull(draft.getId()),
                () -> assertNull(draft.getVersion()),
                () -> assertNotNull(saved.getId()),
                () -> assertNotNull(saved.getVersion()));

        PurchaseLine loaded =
                template.findById(
                        saved.getId(),
                        PurchaseLine.class,
                        collection);

        assertNotNull(loaded);
        assertAll(
                () -> assertEquals(
                        saved.getId(),
                        loaded.getId()),
                () -> assertEquals(
                        saved.getVersion(),
                        loaded.getVersion()),
                () -> assertEquals(
                        2,
                        loaded.getQuantity()),
                () -> assertEquals(
                        250_000L,
                        loaded.getTotalInCents()));
    } finally {
        template.dropCollection(collection);
    }
}
```

The model does not need `@Document` in the example because the collection is passed explicitly. If using a repository, configure domain type, collection, and package scanning per module.

The test deliberately:

- Retains the result of `save`.
- Does not expect the initial immutable instance to receive an ID in place.
- Does not hardcode the initial version to a specific number when the goal is simply valid metadata.
- Reads back authoritative data from the store.

Assume MongoDB configuration supports auto-generated `String` IDs and the model's annotations per the version in use. If the application has a custom ID policy, fixtures and expectations must follow that policy.

### 7.2. Testing Optimistic Locking with Two Reads

A scenario more meaningful than merely confirming a version field exists:

1. Save a purchase line.
2. Read it into two independent instances A and B.
3. Modify quantity on A and save successfully.
4. B still holds the old version.
5. Save B's change and verify the module's optimistic locking error.

In MongoDB paths supporting versioning, the test can expect `OptimisticLockingFailureException` when saving the stale instance under a write configuration with appropriate acknowledgment.

This scenario catches copy methods that drop version or write configurations failing to perform the expected check.

If switching to custom updates, bulk operations, or native clients, re-test. Those paths are not automatically equivalent to version-managed repository/template saves.

### 7.3. Testing New-Object Detection

ID and version can participate in deciding whether an object is new or already exists.

In particular, with nullable version-based strategies, a copy that drops the version might be treated as new even while still having an ID, depending on infrastructure and configuration.

Include tests ensuring:

- New creation creates only expected records.
- Updates do not turn into accidental inserts.
- Domain methods never lose metadata.
- Objects implementing `Persistable`, if any, return `isNew` accurately across the lifecycle.

Do not alter the `isNew` strategy to mask metadata loss inside a copy method.

## 8. Projections and Partially Loaded Data

A common optimization is fetching only needed fields. That is a query and payload optimization, distinct from creator optimization.

Example DTO:

```java
public record PurchaseLineSummary(
        String sku,
        int quantity) {
}
```

When a module supports DTO projections, the canonical constructor can be used to build this result.

Tests must prove:

- The DTO receives the exact selected fields.
- The constructor matches query names, aliases, and data types.
- Nulls from valid query results follow policy.
- Projections are never routed into a full-entity save path.

Do not load partial data into `PurchaseLine`, fill the rest with defaults, and call `save` as if full state were present. Depending on the store and replace/update semantics, doing so can overwrite unread data.

### Pagination and Sorting

If adding `Pageable` or `Sort`, test results through a store supporting that query path.

Constructor mapping only constructs each element. It does not guarantee stable ordering, accurate total counts, or absence of extra queries.

To optimize latency of a list screen, separate:

- Query and index cost.
- Count cost.
- Returned payload size.
- Conversion and object instantiation cost.

Do not blame all latency on reflection merely because the model has many properties.

## 9. Do Not Conflate Capabilities Across Stores

| Module or read-write path | Appropriate verification approach |
| --- | --- |
| MongoDB mapping | Raw documents, converters, and actual MongoDB operations |
| JDBC/R2DBC mapping | Column values, constructor binding, generated SQL, and generated-value lifecycle |
| JPA | Provider mapping, persistence context, lifecycle, and executed SQL |
| Custom repository fragment | Both fragment logic and wiring the fragment into the repository proxy |
| Custom converter | Individual conversion and verifying the converter is registered in the application path |
| Native client or manual statements | That operation path's specific contract |

Spring Data JPA cannot be evaluated solely with a `MappingMongoConverter` test. JPA entities are also bound by the provider's mechanisms; an immutable final model suitable for another mapper does not automatically become a valid JPA entity.

Similarly, blocking tests do not prove R2DBC or reactive repository paths are non-blocking.

Scoping conclusions strictly to the tested path prevents turning a local PASS into a claim for every store.

## 10. Only Formulate Optimization Hypotheses After Contracts PASS

A testable hypothesis:

> In workloads reading many small objects, instantiation and population account for a significant fraction; changing the instantiation path can reduce allocations or CPU.

An underspecified hypothesis:

> Reflection is slow so we must remove setters.

To evaluate a hypothesis, know:

- Which path is actually consuming time.
- Frequency of object creation.
- Number of properties and data types.
- Whether conversions are complex.
- Whether network or database cost dominates mapping.
- Whether the optimization changes the model or API.

### Do Not Trade Away Contracts Unknowingly

Some changes look like optimizations yet actually alter behavior:

| Change | Regression risk to re-test |
| --- | --- |
| Switch property access to field access | Skips setter normalization or validation |
| Add a no-arg constructor | Selected creator or population path changes |
| Replace full-parameter constructor with factory lacking metadata | Loses ID, version, or stored values |
| Convert class to record | Accessors, equality, nullability, and immutable updates change |
| Change visibility to suit optimized accessors | API surface and accessibility change |
| Remove custom converter | Stored types or historical data become incompatible |
| Load only partial fields | Resulting object is no longer safe to save as a full entity |

Do not change everything at once. Pick one change, re-run relevant contracts, and only then compare measurements.

## 11. Measuring Performance Without Turning Unit Tests into Benchmarks

Do not use an assertion like:

```java
// Do not use as a stable unit test criterion.
// assertTrue(elapsedNanos < 1_000_000);
```

Timings fluctuate due to JIT, class loading, GC, machine load, and CI environments.

### 11.1. Separate Two Measurements

| Measurement | Includes | Question answered |
| --- | --- | --- |
| Mapping-only benchmark | In-memory raw data, conversion, instantiation, and population | Which mapping path costs more CPU or allocations? |
| Application workload measurement | Query, network, mapping, callbacks, and related business logic | Does the change improve real user latency or throughput? |

If using a microbenchmarking tool like JMH, configure proper warmup, measurement, and result consumption. Do not let the JVM dead-code-eliminate the work because results went unused.

### 11.2. Keep Comparison Conditions Equivalent

Both alternatives must use:

- Identical input data and size distributions.
- Identical conversions and business rules.
- Identical JVM configuration, dependencies, and measurement hardware.
- Identical measurement boundaries.
- Enough runs to observe variance.

Do not compare pure Java `new PurchaseLine(...)` against a path including a network query and conclude the difference is mapper overhead.

If a benchmark uses only valid data while production hits missing-data branches or specialized converters, state that limitation clearly.

### 11.3. Metrics Worth Watching

Depending on goals, track:

- Throughput.
- Time per operation.
- Allocations per operation.
- GC pressure.
- Latency of real requests or batches.
- Share of mapping time in total workload.

Do not turn a fixed speedup ratio into a promise for every model. Class characteristics, classloaders, module system, JDK, and Spring Data version can all affect which optimization path is used.

## 12. Do Not Couple Business Tests to Internal Implementation

A good contract test verifies data and behavior.

Do not fail business tests simply because an internal accessor class name changes from one implementation to another while data and behavior remain right.

Nor should you assert "reflection is never used anywhere" across the whole application when the real requirement is simply meeting a specific latency or throughput target.

When you need to verify whether the framework uses generated optimization code or fallback:

- Use appropriate observability, profiling, or diagnostic tools.
- Check version support conditions.
- Keep that observation separate from business contract tests.
- Evaluate impact via measurements.

A working fallback may be fast enough for the workload. A generated accessor cannot fix a missing index on a query or an oversized payload.

## 13. Minimum Regression Suite After a Mapping Change

You do not need to run every test across every module for a local change, but keep all relevant layers covered.

For example, changing `PurchaseLine` to a different constructor model:

1. Run invariant and copy-method tests.
2. Run read-direction raw fixtures.
3. Run write-direction and transient-property tests.
4. Run save–reload tests against the store.
5. Run optimistic locking tests if metadata or creators were affected.
6. Run projection tests if property names or types changed.
7. Re-run the same benchmark after contracts PASS.

If the change is only a query projection, corresponding tests must verify query contents, missing data, and result usability. Do not drag in domain-wide creator rewrites without evidence it is needed.

### Reviewable Result Record

Save enough context for others to understand the decision:

```text
Change: describe one specific change to creator/accessor.
Contract: verified behaviors and store scope.
Data: representative fixtures and relevant historical data.
Environment: JDK, Spring Data, converter, and store.
Measurements: workload, measurement boundary, results, and variance.
Decision: keep or revert the change with reasons.
```

If there is no meaningful improvement in the target workload, there is no reason to keep a harder-to-understand model merely because an isolated benchmark showed a tiny difference.

## 14. Common Thinking Mistakes

| Claim | Problem | Fix |
| --- | --- | --- |
| Unit tests using `new` PASS so mapping must be right | Creator and converter were never tested | Add raw fixtures and mapping tests |
| Round-trip PASSES so schema is right | Both directions may share the same wrong convention | Test independent raw fixtures |
| Version field exists so optimistic locking works | Never tested an actual conflict | Test two instances with the same version |
| `save` ran so old object has new metadata | Immutable models may produce a copy | Use the returned instance |
| Adding a no-arg constructor always helps persistence | May alter the instantiation path | Check creator and invariants |
| Generated accessors always make a huge difference | Mapping cost may be small in the workload | Profile and measure at the right boundary |
| Removing validation is faster so it is a valid optimization | Altered the domain contract | Separate business decisions from technical optimization |
| MongoDB tests PASS so JPA works too | Different mapping and lifecycle | Test with the corresponding module/provider |
| Querying partial fields and saving back is safe | Can lose data | Use DTOs or design selective updates |
| Timing assertion in JUnit proves performance | Noisy and uncontrolled | Use dedicated benchmarks; keep unit tests deterministic |

## 15. Hands-On Exercise

Use an immutable model with ID, version, and at least one invariant.

### Part A: Establish a Correct Baseline

1. Write tests for valid and invalid states.
2. Verify copy methods preserve metadata.
3. Prepare a complete raw fixture and a historical fixture with missing data.
4. Test read and write directions independently.
5. Test save–reload against the application's store.
6. Test version conflicts if the module and model use optimistic locking.

### Part B: Propose Exactly One Change

Pick one change to the creator or property access mechanism supported by the version in use.

Before editing, write down:

- Which behaviors must remain unchanged.
- Which cost is expected to decrease.
- Which tests can catch regressions.
- Which measurement confirms the hypothesis.

After editing, re-run the relevant contracts before measuring performance. If behavior changed, treat it as a design change needing evaluation, not merely an optimization.

### Completion Criteria

- Domain invariants are verified independently of the framework.
- Converters read data conforming to the real schema.
- Immutable copies never drop ID or version.
- The store handles lifecycle and conflicts as required by the application.
- Measurements state clear boundaries and environments.
- Optimization decisions rest on observed benefits while preserving contracts.

A domain model suited to Spring Data must first reconstruct state accurately and enforce rules properly. Optimizing creators or accessors only makes sense once those behaviors are verified and mapping cost is proven to be a problem worth solving.
