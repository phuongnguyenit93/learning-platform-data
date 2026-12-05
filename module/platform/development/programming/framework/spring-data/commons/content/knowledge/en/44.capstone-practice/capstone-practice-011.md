# Testing Contracts, Boundary Data, Reactive Flows, and Performance

## 1. Practice Objectives and Scope

A repository returning a single record in a simple scenario is not enough to prove an application accesses data properly. Bugs typically surface when there are no results, multiple records share sort keys, data sits right at page boundaries, two updates use the same version, or a subscriber cancels a reactive stream.

This practice in the **SPRING_DATA_COMMONS** module combines Repository, CRUD, derived queries, pagination, sorting, projections, and auditing into a unified testing strategy. The target outcomes consist of three groups of evidence:

- Data access behavior satisfies the published contract.
- Reactive streams emit accurate values, errors, and completion signals under specific subscription conditions.
- Execution cost is measured on a meaningful workload, with explicit environment details and measurement boundaries.

Spring Data Commons provides shared abstractions; mappings, queries, drivers, transactions, and reactive support are determined by the store module. This lesson picks **Spring Data MongoDB reactive** as the integration path, using Java records, JUnit Jupiter, and `reactor-test`. When applying this to JPA, JDBC, or R2DBC, keep the business requirements while adjusting models, fixtures, and expectations to match the store. A standard JPA repository does not become reactive merely by wrapping it in `Mono`.

The examples are code for learners to integrate into a project with compatible dependencies and a dedicated test MongoDB instance. Do not assume the snippets below form a standalone runnable application on their own.

## 2. Writing the Contract Before Writing Assertions

Suppose an application manages tenant-scoped learning cards. Each card has an ID, title, state, and version. Users can view published cards for the current tenant, ordered by title and then ID.

A sufficiently concrete contract can be described as follows:

| Operation | Condition | Observable outcome |
| --- | --- | --- |
| Create card | Valid model, no version assigned yet | Data is saved and the returned snapshot is used for subsequent steps. |
| Read by ID | No matching ID exists | Publisher completes without emitting an entity. |
| Find published cards | Multi-tenant, multi-state data exists | Returns only records matching both tenant and state. |
| Sorting | Multiple cards share the same title | Relative order is resolved next by ID. |
| Pagination | Stable dataset, positive page size | Each page holds exact items matching offset and sort. |
| Update | Snapshot holds stale version | Fails with optimistic locking error on supported write paths. |
| Reactive | Subscriber requests or cancels | Signal behavior matches the tested scenario. |
| Projection | Uses a declared view | View properties hold accurate values without mixing tenant data. |
| Auditing | Auditor present or absent per policy | Metadata accurately reflects policy and operation timing. |

This is the **practice contract**, combining application rules and infrastructure expectations. Not every row is a universal guarantee of every Spring Data repository. For example, having `tenantId` on an entity does not make `findById(id)` filter by tenant automatically. Application flows require tenant-scoped queries or appropriate authorization checks.

Reactive CRUD contracts distinguish missing records, versioned entities, and delete-by-ID operations; check [ReactiveCrudRepository](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/org/springframework/data/repository/reactive/ReactiveCrudRepository.html) before assigning identical expectations to every overload.

## 3. Dividing Testing Responsibilities

No single test category provides sufficient evidence for all requirements.

| Test layer | Real subject | What it can verify |
| --- | --- | --- |
| Domain unit tests | Constructors, value objects, state-change commands | Data rules and model invariants. |
| Service unit tests | Service with repository replaced by test double | Missing-data branches, error mapping, operation orchestration. |
| Repository integration tests | Repository proxy, mapping, converters, driver, store | Query names, binding, materialization, and actual write semantics. |
| Application flow tests | API or use cases with related infrastructure | Access control, tenancy, auditing, and contracted responses. |
| Performance tests | Workload under a controlled environment | Cost and throughput/latency of that workload. |

A mock returning `Flux.just(...)` is useful when testing a service. It does not prove derived queries parse correctly, indexes exist, or converters are registered. Similarly, a test hitting a real store that only calls `count()` does not prove entity reading, projections, or auditing work.

You can structure a shared contract class and run it through per-store adapters. Reuse only genuinely shared expectations. Behaviors around collation, nulls, enums, transactions, or versioning require additional store-specific tests.

## 4. Illustrative Model and Repository

### 4.1. A Small Model with Clear Boundaries

Java types in this lesson reside in packages scanned by the application; place each public type in its corresponding Java file when implementing.

```java
public enum CardState {
    DRAFT,
    PUBLISHED
}
```

```java
import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("capstone_cards")
public record Card(
        @Id String id,
        String tenantId,
        String title,
        CardState state,
        @Version Long version) {

    public Card {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing ID");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant");
        }
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Missing title");
        }
        Objects.requireNonNull(state, "Missing state");
        title = title.strip();
    }

    public Card rename(String newTitle) {
        return new Card(id, tenantId, newTitle, state, version);
    }
}
```

IDs are supplied by fixtures or the application. `version` uses nullable `Long` and starts as `null` on creation. On the chosen MongoDB mapping path, `version` supports new-entity detection and optimistic locking. Do not manually assign a new version inside `rename`.

Titles have leading and trailing whitespace trimmed per the model's own policy. The constructor does not automatically enforce max length, Unicode normalization, or uniqueness. If business rules require those, add the validation rules and matching tests.

### 4.2. Repository with Clear Query Scope

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface CardRepository extends ReactiveCrudRepository<Card, String> {

    Flux<Card> findByTenantIdAndState(
            String tenantId, CardState state, Pageable pageable);

    Mono<Void> deleteByTenantId(String tenantId);
}
```

The repository uses `Pageable` to push offset, limit, and sorting down to the query. The return type is `Flux<Card>`, without total-page metadata. Spring Data MongoDB reactive does not support returning `Mono<Page<...>>` as an automatic `Page` lookup; see [MongoDB-specific Query Methods](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/query-methods.html).

Do not call `collectList()` followed by `subList(...)` to simulate store-side pagination. Such a test might pass output list checks while hiding that the entire dataset was loaded into application memory.

## 5. Fixtures and Integration Contract Class

### 5.1. Isolating Data per Test

Each test allocates two distinct tenants. The second tenant supplies distractor data to catch queries missing the tenant predicate. Fixtures use prefixed IDs to avoid depending on random IDs when comparing ordering.

Tests require a dedicated test database, reactive MongoDB dependencies, JUnit Jupiter, `reactor-test`, and an application context capable of instantiating repositories. When using containers, wait for store readiness before running and verify connection settings point to the test instance.

Do not rely on assuming `@Transactional` automatically rolls back every reactive test. The transaction manager, Reactor Context, subscription point, and store deployment must align. In this example, data is cleaned up per tenant after tests rather than dropping the entire shared collection.

### 5.2. Base Contract Class

The class below contains tests run directly against a real repository. There are no mocks in this class.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.function.Tuples;

abstract class ReactiveCardRepositoryContract {

    protected static final Duration VERIFY_LIMIT = Duration.ofSeconds(10);
    protected static final Sort ORDER =
            Sort.by("title").ascending().and(Sort.by("id").ascending());

    protected String tenant;
    protected String otherTenant;

    protected abstract CardRepository repository();

    @BeforeEach
    void allocateFixtureScope() {
        tenant = "contract-" + UUID.randomUUID();
        otherTenant = "other-" + UUID.randomUUID();
    }

    @AfterEach
    void cleanFixtureScope() {
        Mono<Void> cleanup = Flux.just(tenant, otherTenant)
                .concatMap(value -> repository().deleteByTenantId(value))
                .then();

        StepVerifier.create(cleanup)
                .expectComplete()
                .verify(VERIFY_LIMIT);
    }

    protected String id(String suffix) {
        return tenant + "-" + suffix;
    }

    protected Card card(String suffix, String title, CardState state) {
        return new Card(id(suffix), tenant, title, state, null);
    }

    protected Mono<Void> seed(Card... cards) {
        return Flux.fromArray(cards)
                .concatMap(value -> repository().save(value))
                .then();
    }

    @Test
    void saveAndReadPreserveTheSavedSnapshot() {
        Card original = card("01", "  Java  ", CardState.PUBLISHED);

        var scenario = repository().save(original)
                .flatMap(saved -> repository().findById(saved.id())
                        .map(loaded -> Tuples.of(saved, loaded)));

        StepVerifier.create(scenario)
                .assertNext(pair -> {
                    Card saved = pair.getT1();
                    Card loaded = pair.getT2();
                    assertEquals(original.id(), saved.id());
                    assertNotNull(saved.version());
                    assertEquals(saved, loaded);
                    assertEquals("Java", loaded.title());
                })
                .expectComplete()
                .verify(VERIFY_LIMIT);
    }

    @Test
    void missingIdCompletesWithoutAnEntity() {
        StepVerifier.create(repository().findById(id("missing")))
                .expectComplete()
                .verify(VERIFY_LIMIT);
    }

    @Test
    void filterTenantStateAndPageWithAStableOrder() {
        Card outsider = new Card(
                otherTenant + "-01", otherTenant,
                "Java", CardState.PUBLISHED, null);

        var firstPage = PageRequest.of(0, 2, ORDER);
        var secondPage = PageRequest.of(1, 2, ORDER);

        Flux<String> scenario = seed(
                card("02", "Java", CardState.PUBLISHED),
                card("03", "Spring", CardState.PUBLISHED),
                card("01", "Java", CardState.PUBLISHED),
                card("04", "Abc", CardState.DRAFT),
                outsider)
                .thenMany(repository().findByTenantIdAndState(
                        tenant, CardState.PUBLISHED, firstPage))
                .concatWith(repository().findByTenantIdAndState(
                        tenant, CardState.PUBLISHED, secondPage))
                .map(Card::id);

        StepVerifier.create(scenario)
                .expectNext(id("01"), id("02"), id("03"))
                .expectComplete()
                .verify(VERIFY_LIMIT);
    }

    @Test
    void staleVersionFailsAndKeepsTheWinningUpdate() {
        var scenario = repository()
                .save(card("01", "V1", CardState.PUBLISHED))
                .flatMap(saved -> {
                    Card winner = saved.rename("V2");
                    Card stale = saved.rename("V3");
                    return repository().save(winner)
                            .then(repository().save(stale));
                });

        StepVerifier.create(scenario)
                .expectError(OptimisticLockingFailureException.class)
                .verify(VERIFY_LIMIT);

        StepVerifier.create(repository().findById(id("01")))
                .assertNext(current -> assertEquals("V2", current.title()))
                .expectComplete()
                .verify(VERIFY_LIMIT);
    }
}
```

An adapter in a Spring Boot application can supply the repository to the contract class:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class MongoCardRepositoryTest extends ReactiveCardRepositoryContract {

    @Autowired
    CardRepository cardRepository;

    @Override
    protected CardRepository repository() {
        return cardRepository;
    }
}
```

The adapter assumes the project already has application configuration, repository scanning, and a test store connection. You can replace the full application context with a version-appropriate data test slice to reduce startup cost, provided the slice includes the mappings, converters, and auditing the contract tests.

### 5.3. What These Tests Prove

The round-trip test compares the post-save snapshot with the re-read snapshot. It does not rely on reference identity or a specific initial version number. The query test deliberately inserts data out of order, with duplicate titles and out-of-scope records; assertions cannot pass accidentally due to favorable insertion order.

The version test creates two updates from the same snapshot and writes them sequentially. It reproduces stale updates deterministically without two racing threads. With MongoDB, detecting this error reliably requires an appropriate write concern; see the optimistic locking section in [Saving, Updating, and Removing Documents](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-crud-operations.html).

The suite above tests only two pages on a small dataset. It does not yet prove all page sizes, all boundary data, or behavior when the dataset mutates between two queries.

## 6. Designing Boundary Data Systematically

### 6.1. Pagination Boundaries

For page size `k`, test the following total matching item counts:

| Item count | What to verify |
| --- | --- |
| `0` | First page emits no items and the publisher completes. |
| `1` | Exactly one item, not duplicated by mapping or joins. |
| `k - 1` | First page is one item short of the limit. |
| `k` | First page is full; next page is empty. |
| `k + 1` | Next page has exactly one item. |
| `2k` | Two full pages; third page is empty. |

You can use parameterized tests with a small `k`, such as `3`, so fixtures stay readable. Construct the expected ID list independently from input data, then compare each page against slices of that list. Never use the query under test to build expected results.

Check both per-page counts and overall element ordering. Merely flattening pages and checking total size can miss cases where the first page returns too many items and the next page too few. To catch offset bugs, know precisely which IDs belong on each page.

Sorting by `title` then `id` makes ordering deterministic on a static dataset. It does not create a consistent snapshot across two queries if concurrent inserts or deletes occur. If an API promises zero skipped items under interleaved writes, select appropriate semantics—such as a store-supported cursor/snapshot mechanism—and test that promise separately.

### 6.2. Input and Model Boundaries

| Data category | Cases to select | Where to assert outcome |
| --- | --- | --- |
| Required strings | `null`, empty, whitespace-only | Constructor unit tests or API-boundary validation. |
| Length | Shortest, max bound, over bound | Business rules and storage type limits if applicable. |
| Unicode | Vietnamese diacritics, emoji, different Unicode normalizations | Chosen normalization, sort, and collation policies. |
| Special characters | Quotes, `%`, `_`, regex characters | Specific query semantics; do not apply one rule across all stores. |
| Enums | All valid values, retired historical values | Converters and mapping against real data. |
| Optional values | Missing field, `null`, default value | Model contract and legacy-data read policy. |
| Parameter collections | Empty set, duplicate elements, large set | Query semantics and actual driver/store limits. |
| IDs | Non-existent, wrong tenant, invalid format | Distinguish validation errors, not-found, and unauthorized. |

If title length limits count user-perceived characters, `String.length()` may not be the right measure because it counts UTF-16 code units. Tests must reflect how the business defines length. Likewise, do not assert Vietnamese diacritic sort order unless collation is configured and tested.

Do not pass `null` into every API to represent "unbounded". Abstractions have explicit values for that intent such as `Pageable.unpaged()` and `Sort.unsorted()`. Special parameter usage is described in [Defining Query Methods](https://docs.spring.io/spring-data/mongodb/reference/repositories/query-methods-details.html).

### 6.3. Do Not Collapse All Errors into One Expectation

Distinguish these failure points:

- Constructor rejects invalid data immediately upon instantiation.
- Repository rejects invalid arguments synchronously when the method is called.
- Publisher emits an error signal after subscription.
- Store rejects a write due to constraints or version mismatch.

Do not assume every reactive error must arrive via `onError`; a Java invocation with invalid arguments can fail immediately before returning a publisher. If a service explicitly promises errors via the publisher, wrap creation and execution in `Mono.defer(...)` to move them to subscription time and test that exact boundary.

## 7. Projections, Converters, and Auditing in the Same Contract Suite

### 7.1. Testing Views and Data-Transfer Cost Separately

You can add a closed projection:

```java
public interface CardSummary {
    String getId();
    String getTitle();
}
```

And add a view-returning query method to `CardRepository`:

```java
Flux<CardSummary> findSummaryByTenantIdAndState(
        String tenantId, CardState state, Pageable pageable);
```

Functional tests must invoke accessors and verify ID, title, order, tenant, and empty-result cases. Checking only that the object is non-`null` is insufficient to catch misspelled property names or broken view mappings.

Closed projections inform the infrastructure which properties are needed, though optimization still depends on store and query. Thus, accurate view results do not prove only those fields were fetched from the database. To claim reduced payload transfer, inspect store-level queries and responses. Consult [Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html) when choosing projection types.

### 7.2. Converters Need Both Direct Tests and Mapping Tests

If expanding `title` or another field into a value object, test converters directly for valid, boundary, and legacy values. Then save and read back through the real repository and inspect the raw document representation in fixture tests.

Both test types catch different bugs: a converter that works when invoked directly yet is unregistered still breaks integration; a repository reading an object back does not prove the stored shape matches the contract if default mapping accidentally wrote a nested document instead of a scalar string.

Also test query parameters using the value object when those queries are in scope. Field-writing conversion and query-parameter binding conversion can expose distinct missing configurations.

### 7.3. Auditing Requires Deterministic Time and Identity

The minimal `Card` model does not include audit fields yet. When extending the model and enabling module-specific auditing, add these scenarios:

| Scenario | What to verify |
| --- | --- |
| Create entity | Created metadata is populated per configuration. |
| Update entity | Created metadata is preserved; modified metadata reflects the update. |
| Save failure | Do not mistake in-memory object metadata for committed write proof. |
| Missing auditor | Enforces policy: allow blank, system account, or error. |
| Two requests with different auditors | Identities never bleed across subscriptions. |
| Timezone or storage precision differences | Compare using the agreed type and precision. |

Use a controllable time source, such as an appropriately configured `DateTimeProvider`, instead of sleeping and hoping timestamps advance. Populating modified metadata on initial creation should also match your chosen configuration. Auditing must be enabled via store infrastructure; adding annotations to the entity alone does not complete setup. See [Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html).

## 8. Testing Reactive Streams by Signals

### 8.1. Subscription Is Part of the Scenario

Creating a publisher is not proof an operation finished. `StepVerifier` lets you declare expected values and terminal signals, then initiates verification when calling `verify(...)`.

In integration tests, supply a timeout bound so connection failures or non-terminating streams do not hang the suite indefinitely. `VERIFY_LIMIT` in the example is a technical test guard; it is not a product latency requirement. Scenario construction and timeouts are documented in [StepVerifier Javadoc](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html).

Never call `subscribe()` manually and immediately assert on a variable mutated by a callback. The test may finish before the callback runs or swallow errors. Nor should you call `block()` inside a reactive repository chain to make sequencing look simpler; compose steps with operators and verify the final publisher.

### 8.2. Demand and Cancellation

The method below can be added to the base contract class. Setup is awaited to completion before testing query demand.

```java
@Test
void querySupportsIncrementalDemandAndCancellation() {
    StepVerifier.create(seed(
                    card("01", "Java", CardState.PUBLISHED),
                    card("02", "Java", CardState.PUBLISHED),
                    card("03", "Spring", CardState.PUBLISHED)))
            .expectComplete()
            .verify(VERIFY_LIMIT);

    Flux<String> result = repository().findByTenantIdAndState(
                    tenant, CardState.PUBLISHED, PageRequest.of(0, 10, ORDER))
            .map(Card::id);

    StepVerifier.create(result, 0)
            .expectSubscription()
            .thenRequest(1)
            .expectNext(id("01"))
            .thenRequest(1)
            .expectNext(id("02"))
            .thenCancel()
            .verify(VERIFY_LIMIT);
}
```

This test verifies incremental demand and cancellation at the observed publisher boundary. It does not prove the database read strictly two documents, skipped prefetching, or closed the cursor instantaneously. Drivers apply their own batching and buffering; inspect resources, commands, or connections separately to draw conclusions about underlying infrastructure.

If a service uses `flatMap`, do not assume output order still matches input order. Assert order only when the contract guarantees order. For unordered result sets, compare as sets or multisets while still checking item counts so duplicates are not masked.

### 8.3. Empty, Error, and Fallback Paths

At the service layer, add tests for independent branches:

- Query yields no entity and the service translates it into a "not found" result.
- Query emits a store error and the service preserves or maps the error per contract.
- Fallback publisher is subscribed to only when the primary branch is empty.
- Subscriber cancels before the next branch completes.

`PublisherProbe` helps verify whether an alternative publisher was subscribed to; `TestPublisher` controls signals from a fake source. These are tools for publisher-orchestration logic, not substitutes for real store integration tests. These utilities are introduced in [Reactor Testing](https://projectreactor.io/docs/core/release/reference/testing.html).

Never add `onErrorResume(error -> Mono.empty())` just to make tests pass. It can turn store outages into "not found" results and silently violate business contracts.

## 9. Reactor Context and Auditor

Context attaches to the subscriber and is read according to operator position in the chain. It suits propagating contextual data through reactive pipelines; a singleton field holding "current user" cannot provide that isolation. `contextWrite` and `deferContextual` mechanics are explained in [Adding a Context to a Reactive Sequence](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html).

The following example tests only the auditor-reading adapter. It does not yet verify MongoDB's auditing callbacks:

```java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.data.domain.ReactiveAuditorAware;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.function.Tuples;

class AuditorContextTest {

    @Test
    void eachSubscriptionReadsItsOwnAuditor() {
        ReactiveAuditorAware<String> aware = () -> Mono.deferContextual(
                context -> Mono.justOrEmpty(
                        context.<String>getOrEmpty("test.auditor")));

        Mono<String> first = aware.getCurrentAuditor()
                .contextWrite(context -> context.put("test.auditor", "an"));
        Mono<String> second = aware.getCurrentAuditor()
                .contextWrite(context -> context.put("test.auditor", "binh"));

        StepVerifier.create(Mono.zip(first, second))
                .expectNext(Tuples.of("an", "binh"))
                .expectComplete()
                .verify(Duration.ofSeconds(2));

        StepVerifier.create(aware.getCurrentAuditor())
                .expectComplete()
                .verify(Duration.ofSeconds(2));
    }
}
```

In extended integration tests, register the auditor provider in the real auditing configuration, save entities under different contexts, and read metadata back. If the application switches schedulers or runs concurrent requests, test those paths as well. The adapter test above demonstrates context reading and empty-context policy for the adapter; it does not prove the entire application never leaks context.

## 10. Virtual Time for Time-Based Operators

For retry, timeout, or delay logic at the orchestration layer, virtual time allows testing without waiting in real time. Publishers and time operators must be constructed inside the `withVirtualTime` supplier so they use the virtual scheduler.

This example simulates a read operation failing transiently twice before succeeding. It performs no database I/O:

```java
import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class ReadRetryTest {

    @Test
    void retryTransientReadFailureWithControlledTime() {
        AtomicInteger attempts = new AtomicInteger();

        StepVerifier.withVirtualTime(() -> Mono.defer(() -> {
                    int attempt = attempts.incrementAndGet();
                    return attempt < 3
                            ? Mono.<String>error(new IOException("temporary"))
                            : Mono.just("ok");
                })
                .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                        .jitter(0)
                        .filter(IOException.class::isInstance)))
                .expectSubscription()
                .thenAwait(Duration.ofSeconds(1))
                .expectNext("ok")
                .expectComplete()
                .verify(Duration.ofSeconds(2));
    }
}
```

Two retries plus the initial call produce up to three attempts. In an application, also test non-retryable errors, retry exhaustion, and cancellation stopping the sequence. Never apply write retries mechanically: after a network error, the outcome of a previous write may be ambiguous; design idempotency and error classification accordingly.

Virtual time does not accelerate MongoDB, the network, or drivers running on resources outside the substituted scheduler. Supplier usage and virtual-time limits are covered in [Reactor Testing: Manipulating Time](https://projectreactor.io/docs/core/release/reference/testing.html#_manipulating_time).

## 11. Measuring Performance on a Concrete Workload

### 11.1. Framing the Measurement Question

Do not take a 300 ms integration test and conclude a repository is "fast" or "slow". Know whether the measured interval covers context startup, connection opening, index creation, query execution, mapping, or the full response.

A measurement plan for the card list might include:

| Workload dimension | Values to specify |
| --- | --- |
| Scale | Number of tenants, cards per tenant, and large/small tenant distribution. |
| Selectivity | Share of `PUBLISHED` cards and share of empty-result queries. |
| Data shape | Title length, large fields, and relations/value objects if any. |
| Read path | Full entity, projection, first page, and deep pages. |
| Concurrency | Active requests, arrival rate, and connection pool size. |
| Environment | App version, driver, store, indexes, CPU, RAM, and network topology. |
| Measurement span | From subscription to terminal signal, or from API request to full response. |

These parameters are experiment inputs, not existing measurements. Pick a workload close to operational needs and keep it constant when comparing changes.

### 11.2. Await Execution Completion Before Recording Time

For reactive streams, timing `Flux` creation typically measures only assembly. To measure query execution, subscribe and observe the expected items and terminal signal for the scenario.

If you observe only the first element, label that metric time-to-first-item. If you cancel after two elements, the result is not total read time for the dataset. Record counts of successes, errors, timeouts, and cancellations separately; excluding failures from latency statistics creates overly optimistic numbers.

Do not collect all items into a list solely for timing if the real use case is streaming. Doing so alters memory pressure and backpressure behavior of the workload.

### 11.3. Metrics to Read Together

- Median latency and percentiles such as p95 and p99, alongside sample size and run duration.
- Successful throughput under the described load conditions.
- Rates of errors, timeouts, and cancelled requests.
- Pool wait times, active connections, memory, CPU, and store resources.
- Query/command counts, transferred payload, and mapping overhead when explaining bottlenecks.

A handful of runs will not yield stable p99 estimates. Separate warm-up from the measurement window, collect enough samples, and repeat experiments under equivalent conditions. If using closed-loop load with fixed concurrency, document that model explicitly; when the system slows down, the load generator slows down as well.

A `verify(Duration...)` guard used to prevent hung tests is not a substitute for a production SLO. Performance regression checks need thresholds grounded in baselines, environment noise, and operational goals.

## 12. Inspecting Query Plans and Indexes

For a query filtering on tenant + state and sorting by title + ID, a candidate index in the MongoDB example is:

```javascript
// Apply only in the practice environment prepared by the learner.
db.capstone_cards.createIndex({
    tenantId: 1,
    state: 1,
    title: 1,
    _id: 1
});
```

In raw MongoDB documents, the ID property maps to `_id`; hence raw queries and indexes use the storage field name. The index above is a candidate to experiment with, not a guarantee of optimality across all collations, data distributions, or query shapes.

You can inspect the execution plan for a corresponding query:

```javascript
db.capstone_cards
    .find({ tenantId: "tenant-benchmark", state: "PUBLISHED" })
    .sort({ title: 1, _id: 1 })
    .skip(10000)
    .limit(20)
    .explain("executionStats");
```

When running the practice, confirm raw field names and enum representations match actual mappings. Compare returned document count, examined keys/documents, index usage, and in-memory sorting. Explain output structures can vary across versions; baseline interpretation is covered in [MongoDB: Interpret Explain Plan Results](https://www.mongodb.com/docs/manual/tutorial/analyze-query-plan/).

Do not assert that every query must have an exact stage name at a fixed JSON path if the real goal is controlling cost. Planners and plan shapes can evolve even while behavior remains sound. Instead, keep the workload fixed, inspect plans, and track metrics tied directly to performance requirements.

Deep offset pages can require substantially more work than the first page; having an index does not eliminate all offset cost. If a use case frequently traverses very deep pages, evaluate store-supported key/cursor queries and test sort fields, duplicates, and mutating-data behavior.

If an API combines `content` from one query and `total` from a separate count query, measure both. Two separate queries do not automatically create a consistent snapshot under interleaved writes. When totals are unnecessary, a contract returning only content and whether a next page exists may fit better, though it must be designed and tested separately.

## 13. Keeping the Test Suite Reliable

The following patterns often produce green suites with weak evidence:

| Practice | Problem | Improvement |
| --- | --- | --- |
| Only `expectNextCount(3)` | Does not verify which three IDs arrived | Assert exact content and data scope. |
| Expected built from query under test | Bugs replicate identically in actual and expected | Build expected values independently from fixtures. |
| Single-tenant dataset | Queries dropping the tenant predicate still pass | Add distractor records for another tenant. |
| All titles are distinct | Misses missing tie-breaker sort keys | Add duplicate titles and insert out of order. |
| Sleeping to await callbacks | Depends on machine speed and scheduling | Use completion signals or virtual time appropriately. |
| `subscribe()` without waiting | Assertions finish before I/O and miss errors | Verify the final publisher with a timeout bound. |
| Cleanup publisher not subscribed | Stale fixtures linger in the store | Await cleanup completion as a publisher. |
| Assumed rollback | Transaction does not cover reactive subscription | Confirm real scope or isolate fixtures. |
| Measuring only publisher assembly | Never measures query execution | Measure subscription path to terminal signal. |
| Only mocking repositories | Skips query parser, converters, and store | Add integration tests for store-backed contracts. |

If parallel test execution is enabled, never share mutable fixture fields across multiple test methods on a shared test instance without isolation. Random prefixes isolate stored records, but cannot fix races where tests overwrite each other's `tenant` field.

When a test fails, classify by phase: context creation, seeding, subscription, query, mapping, assertion, or cleanup. Preserve enough fixture and error details to reproduce failures rather than blindly raising timeouts until the test passes.

## 14. Practice Completion Criteria

This practice is complete when you can present evidence for the following requirements:

1. Model and API boundaries have tests for valid, missing, blank, and published business constraints.
2. Repository integration tests verify save–read round trips, not-found behavior, scope filtering, and versioned updates.
3. Pagination is tested across size boundaries with secondary tie-breaker sorting and independent expected results.
4. Projections and converters are verified through real mappings whenever used by the application.
5. Auditing uses a controllable time/identity source and tests missing-context policies.
6. Reactive tests verify emitted values, terminal signals, errors, demand, and cancellation along relevant call paths.
7. Fixtures are isolated and cleanup is awaited to completion; outcomes do not depend on test execution order.
8. Performance reports document workload, environment, measurement method, error counts, and scope limitations; query plans are used where needed to explain cost.

A strong test suite clarifies which promises have been verified and which still require evidence at another layer. In Spring Data Commons, the same abstraction can be implemented by multiple stores; hence business contracts, module semantics, and actual measurements must all be evaluated together.
