# Handling Unordered Queries, Messages, and Collections

## 1. Problem: A Test Passes Because Data Happened to Arrive in the Right Order

A learning platform has a recent enrollments page. A test creates three enrollments in order A, B, C, queries the repository, and asserts the result is A, B, C. On a developer's laptop, PostgreSQL returns rows in that order because the query uses an index and the fixture rows were just inserted. In CI, after adding an index or changing the execution plan, the result comes back B, A, C. The test fails even though business logic is unchanged.

Another flow emits three `EnrollmentCreated` events. The producer sends A, B, C, yet the consumer processes them asynchronously across multiple threads, so completion logs show B, A, C. The test asserts A, B, C assuming the broker guarantees a single global order across the whole pipeline.

In Java, code pulls keys from a `HashMap` and serializes them into a JSON array. One run produces A, B, C; another run produces C, A, B. A snapshot test comparing the raw JSON string fails.

All of these failures share one root cause: **the test turned an accidental order into a contract that the system never promised**.

Ordering may be guaranteed at one boundary yet unguaranteed at the next. SQL is ordered only when the query explicitly requests it; Kafka guarantees ordering per partition, not globally across a topic; RabbitMQ queue delivery order does not imply consumer completion order; and Java Map/Set implementations differ in whether they promise iteration order.

This lesson belongs to the **Time and Determinism** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module teaches how to design integration tests for real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep CI tests stable.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish contract-guaranteed order from accidentally observed order.
2. Explain why SQL without `ORDER BY` makes no row-ordering guarantees.
3. Write deterministic total orders using sort keys with unique tie-breakers.
4. Design stable pagination using composite sort keys and keyset pagination.
5. Understand Kafka ordering by partition/key and the limits of RabbitMQ delivery order.
6. Distinguish message publish order, delivery order, handler start order, and completion order.
7. Identify which Java collections guarantee iteration order and which do not.
8. Write proper assertions when order is not part of the contract while keeping strict checks when order is a business requirement.
9. Build integration tests on real PostgreSQL/brokers that do not depend on execution plans, thread scheduling, or fixture order.
10. Verify ordering across APIs, event streams, outboxes, and serialized collections.

## 2. Determinism and Ordering: One Concept, Many Boundaries

A **deterministic test** produces repeatable verdicts when conditions are controlled, failing only when a tested invariant is violated. That does not mean all data must be sorted into a single rigid sequence. When a contract does not specify ordering, tests should verify the required set of values or relationships instead of inventing an order.

| Boundary | What Can Be Guaranteed | What Must Not Be Assumed |
| --- | --- | --- |
| SQL query | Order explicitly stated in `ORDER BY` | Physical table or index order |
| SQL with multiple sort keys | Order by the listed keys | Order among rows tied on all listed keys |
| Kafka | Offset order within a single partition | Global ordering across partitions |
| RabbitMQ | Configured queue delivery semantics | Consumer completion order with multiple consumers |
| Java `List` | Iteration in list order | List order reflecting DB order if query lacks sorting |
| Java `HashMap`/`HashSet` | No iteration-order contract | Insertion order or matching prior runs |
| Java `LinkedHashMap` | Insertion or access order per mode | Business order if populated from an unordered source |
| Java `TreeMap`/`TreeSet` | Comparator/natural ordering | Source order if comparator differs |
| Parallel stream | Terminal result per operation semantics | `forEach` side effects in encounter order |
| JSON object | Object member semantics independent of textual key order | Byte-for-byte key order across serializer changes |
| JSON array | Element positions are meaningful | Automatic sorting unless promised by API |

### Four Questions Before Writing an Assertion

1. **Who owns the contract?** Database query, API endpoint, event schema, consumer, or collection?
2. **Which order is guaranteed?** FIFO, sorted by a business field, per-key sequence, or unordered?
3. **How are ties handled?** If two records share a timestamp or priority, is their relative order deterministic?
4. **What must the assertion protect?** Element membership, counts/duplicates, causal before-after relations, or full sequence?

If you cannot answer these four questions, an assertion like `containsExactly(A, B, C)` is usually overly strict.

## 3. SQL: A Table Is Not an Ordered List

A relation in a relational database is a set of rows. SQL makes no promise about result ordering unless a query includes `ORDER BY`. PostgreSQL can return rows via a heap scan, index scan, bitmap scan, parallel plan, or another plan depending on statistics, indexes, vacuum state, data volume, and version.

```sql
SELECT enrollment_id, user_id, registered_at
FROM enrollments
WHERE course_id = :courseId;
```

This query requests no order. Results might look like insertion order, primary key order, or index order in one environment, but that is not a contract.

### Why Does Accidental Order Change?

- Adding or dropping an index makes the optimizer pick a different execution plan.
- PostgreSQL switches from sequential scan to index or bitmap scan.
- Parallel queries merge results from multiple workers.
- `VACUUM`, `UPDATE`, `DELETE`, and page layout alter physical row placement.
- Different fixture data alters planner statistics and plans.
- Upgrading the database version or changing planner configuration.
- Extending a query with `JOIN`, `GROUP BY`, or filters triggers a new plan.

**Never write tests expecting a database to always return rows in insertion order.** If an API requires newest-first, that requirement belongs in the query/repository contract.

## 4. `ORDER BY` Must Be Complete Enough to Determine Order

A non-unique sort key still leaves ties:

```sql
SELECT enrollment_id, user_id, registered_at
FROM enrollments
WHERE course_id = :courseId
ORDER BY registered_at DESC;
```

If multiple rows share `registered_at`, the database may return them in any order. For deterministic ordering, add a stable, unique tie-breaker:

```sql
SELECT enrollment_id, user_id, registered_at
FROM enrollments
WHERE course_id = :courseId
ORDER BY registered_at DESC, enrollment_id ASC;
```

Here `enrollment_id` is the assumed primary key. For identical timestamps, the smaller ID comes first. Pick sort directions suited to the business rules; what matters is that the sort tuple uniquely orders every row in the result set.

### The Tie-Breaker Does Not Have to Be an ID

You can use `(created_at, sequence_no)`, `(priority, tenant_id, work_id)`, or `(occurred_at, aggregate_version)`. Choose a key that:

- Has clear semantics.
- Remains stable across repeated queries and retries.
- Is non-null outside an explicit null policy.
- Distinguishes every row in scope when a total order is needed.

A random UUID works as a stable tie-breaker once persisted, though it conveys no "arrived earlier" meaning when chronological order is needed. Never use `now()` as the sole tie-breaker when clock precision or time sources can collide.

### Total Order vs. Partial Order

If the business only requires "high-priority jobs first", relative order between two equal-priority jobs may not matter. Then the contract specifies a partial order by priority. If an API requires stable pagination or exact list assertions, expand it into a total order with a tie-breaker. Do not tack extra sort keys onto every query when the contract does not ask for them.

## 5. `NULL`, Collation, and Data Types Also Affect Ordering

Ordering is more than `ASC`/`DESC`. PostgreSQL has specific semantics for `NULL` values and collation.

### `NULLS FIRST`/`LAST`

```sql
SELECT course_id, published_at
FROM courses
ORDER BY published_at DESC NULLS LAST, course_id ASC;
```

Specifying `NULLS LAST` places unpublished courses after courses with a publish timestamp. Never rely on default `NULL` ordering if the API must behave consistently across database dialects.

### Collation and Casing

String sorting depends on collation and locale. `Apple`, `apple`, `Ánh`, and `banana` sort differently across collations. If an API needs case-insensitive ordering, you can sort by `lower(name)` plus a tie-breaker:

```sql
SELECT course_id, course_name
FROM courses
ORDER BY lower(course_name), course_id;
```

However, `lower()` does not define Unicode normalization or accent folding rules. If a product needs locale-aware ordering, define the exact locale/collation and test it on the target database environment.

### Timestamp Precision

Two timestamps can become equal after precision conversion (for instance, milliseconds from an API stored into a microsecond column). Sorting solely by timestamp still produces ties. Add a stable key:

```sql
ORDER BY created_at DESC, enrollment_id DESC;
```

Never rely on timestamps alone to prove the exact order of two events if the source clock is non-monotonic or lacks sufficient precision.

## 6. Spring Data and Repositories Must Express Ordering in the Contract

### Derived Query with `Sort`

```java
public interface EnrollmentRepository
        extends JpaRepository<Enrollment, UUID> {

    List<Enrollment> findByCourseId(
        UUID courseId,
        Sort sort
    );
}

Sort sort = Sort.by(
    Sort.Order.desc("registeredAt"),
    Sort.Order.asc("id")
);

List<Enrollment> rows =
    repository.findByCourseId(courseId, sort);
```

This illustrates Spring Data JPA. `id` must be the entity property mapped to the unique key; property names in `Sort` refer to entity attributes, not necessarily SQL column names.

### JPQL with Explicit `ORDER BY`

```java
@Query("""
    select e
    from Enrollment e
    where e.course.id = :courseId
    order by e.registeredAt desc, e.id asc
    """)
List<Enrollment> findRecentByCourseId(
    @Param("courseId") UUID courseId
);
```

When ordering is a fixed invariant of the method, putting `ORDER BY` inside the query prevents callers from forgetting to pass `Sort`. When an endpoint allows dynamic sorting, whitelist allowed fields and append a default tie-breaker in the service/repository.

### Native SQL

```java
@Query(value = """
    SELECT e.*
    FROM enrollments e
    WHERE e.course_id = :courseId
    ORDER BY e.registered_at DESC, e.enrollment_id ASC
    """, nativeQuery = true)
List<EnrollmentEntity> findRecent(
    @Param("courseId") UUID courseId
);
```

Native SQL must match column names, type mappings, and dialect for the running PostgreSQL instance. Testcontainers is valuable here because H2 can differ in SQL, ordering, and locking semantics.

## 7. Pagination: Stable `ORDER BY` Is a Prerequisite

Offset pagination is commonly written as:

```sql
SELECT enrollment_id, registered_at
FROM enrollments
WHERE course_id = :courseId
ORDER BY registered_at DESC, enrollment_id ASC
LIMIT :pageSize OFFSET :offset;
```

The sort tuple must be deterministic; otherwise two pages can duplicate or skip rows even when data is static.

### The Problem When Data Changes Between Pages

Assume page size 2:

```text
Initially:
  A(10:00), B(09:00), C(08:00), D(07:00)

Page 1, OFFSET 0:
  A, B

A new row X(11:00) is inserted.

Page 2, OFFSET 2:
  B, C

B is repeated because the new insertion shifted the offset.
```

Even with a total-order `ORDER BY`, offset pagination can duplicate or skip rows when the dataset mutates between queries. If an API requires a consistent snapshot across pages, use snapshot/version/as-of semantics or an appropriate transaction. For continuous feeds, keyset pagination is typically more stable against insertions at the top of the list.

### Keyset/Seek Pagination

For order `registered_at DESC, enrollment_id ASC`, the cursor of the last row on a page encodes both values. The next page queries:

```sql
SELECT enrollment_id, registered_at
FROM enrollments
WHERE course_id = :courseId
  AND (
      registered_at < :lastRegisteredAt
      OR (
          registered_at = :lastRegisteredAt
          AND enrollment_id > :lastEnrollmentId
      )
  )
ORDER BY registered_at DESC, enrollment_id ASC
LIMIT :pageSize;
```

The predicate must match each key's sort direction exactly. If nullable columns are involved, the comparator must model `NULLS FIRST/LAST` explicitly instead of a naive `column < cursor`.

### Cursors Must Encode the Full Sort Tuple

If a cursor stores only the timestamp without the tie-breaker ID, rows with identical timestamps can be skipped or duplicated across page boundaries. Cursors should also include version/filter context where needed, be signed/encoded per API policy, and never be blindly trusted from clients.

### Stable Ordering Does Not Equal a Snapshot

Keyset pagination avoids offset shifts from top insertions, yet it does not provide an immutable snapshot when rows are updated, deleted, or have their sort keys mutated. If the requirement is "read exact state as of time T", use snapshot isolation, exported snapshots, versioned data, or an immutable feed design.

## 8. `ORDER BY` in Aggregates and JSON

`GROUP BY` defines groups without sorting them. When returning a list of groups, add an outer `ORDER BY`.

```sql
SELECT course_id, count(*) AS enrollment_count
FROM enrollments
GROUP BY course_id
ORDER BY course_id;
```

In PostgreSQL, element ordering inside aggregates such as `array_agg`, `json_agg`, or `string_agg` must be specified inside the aggregate whenever order matters:

```sql
SELECT course_id,
       json_agg(
           json_build_object(
               'id', enrollment_id,
               'registeredAt', registered_at
           )
           ORDER BY registered_at DESC, enrollment_id ASC
       ) AS recent_enrollments
FROM enrollments
GROUP BY course_id
ORDER BY course_id;
```

The outer `ORDER BY course_id` orders the groups; the `ORDER BY` inside `json_agg` orders the elements within each JSON array. These are two separate contracts.

**JSON objects must not be tested by textual key order.** Semantically, a JSON object is an unordered key-value map, whereas a JSON array is an ordered sequence. If a serializer reorders object keys while keeping equivalent JSON, tests should parse JSON and compare structure instead of comparing raw strings.

## 9. PostgreSQL Testcontainers: Proving Real Query Ordering

To test `ORDER BY`, use a real database and fixtures with **ties**. If every row has a distinct timestamp, a query missing its tie-breaker can still pass by coincidence.

### Fixture with Duplicate Timestamps

```sql
INSERT INTO enrollments (
    enrollment_id, course_id, user_id, registered_at
) VALUES
('00000000-0000-4000-8000-000000000003',
 '22222222-2222-4222-8222-222222222222',
 '11111111-1111-4111-8111-111111111111',
 '2027-03-01T10:00:00Z'),
('00000000-0000-4000-8000-000000000001',
 '22222222-2222-4222-8222-222222222222',
 '33333333-3333-4333-8333-333333333333',
 '2027-03-01T10:00:00Z'),
('00000000-0000-4000-8000-000000000002',
 '22222222-2222-4222-8222-222222222222',
 '44444444-4444-4444-8444-444444444444',
 '2027-03-01T09:00:00Z');
```

Deliberately insert IDs in order 3, 1, 2; expected order under `registered_at DESC, enrollment_id ASC` is ID 1, 3, 2. Never derive expected order from identity sequences or insertion order.

### Integration Test with `JdbcTemplate`

```java
@Test
void returnsRowsInExplicitTotalOrder() {
    List<UUID> ids = jdbcTemplate.query(
        """
        SELECT enrollment_id
        FROM enrollments
        WHERE course_id = ?
        ORDER BY registered_at DESC, enrollment_id ASC
        """,
        (rs, rowNum) -> rs.getObject("enrollment_id", UUID.class),
        COURSE_ID
    );

    assertThat(ids).containsExactly(
        UUID.fromString("00000000-0000-4000-8000-000000000001"),
        UUID.fromString("00000000-0000-4000-8000-000000000003"),
        UUID.fromString("00000000-0000-4000-8000-000000000002")
    );
}
```

This test guards both the primary sort and the tie-breaker. If `enrollment_id ASC` were dropped, tied timestamps allow the test to expose the bug, though you should never rely on the database definitely reversing tied rows to prove a missing tie-breaker; review the SQL contract and test the real query. You cannot force the optimizer into a specific order when the query does not ask for it.

## 10. Spring Data Integration Test: Verifying Repository Contracts

Repository tests should run against the production database engine. `@DataJpaTest` builds a slice context; when testing PostgreSQL-specific sorting, collations, null handling, or native queries, use PostgreSQL Testcontainers instead of H2.

### Configuring the PostgreSQL Container

```java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Tag("integration")
@DataJpaTest
@Testcontainers
class EnrollmentRepositoryOrderIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Autowired EnrollmentRepository repository;
    @Autowired TestEntityManager entityManager;

    // Test methods in the next section.
}
```

This assumes the entity and repository are defined by the application. If your Spring Boot version supports `@ServiceConnection` and the required dependency is present, you may use it instead of dynamic properties—just never configure both with conflicting URLs. Ensure project migrations/schema initialize properly. With class-scoped containers and Spring context caching, verify lifecycles so no cached context retains a datasource to a stopped container.

### Seed Fixtures Deliberately Out of Expected Order

```java
@Test
void sortsByTimestampThenUniqueId() {
    Enrollment lateHighId = enrollment(
        id("00000000-0000-4000-8000-000000000003"),
        COURSE_ID, instant("2027-03-01T10:00:00Z"));
    Enrollment lateLowId = enrollment(
        id("00000000-0000-4000-8000-000000000001"),
        COURSE_ID, instant("2027-03-01T10:00:00Z"));
    Enrollment early = enrollment(
        id("00000000-0000-4000-8000-000000000002"),
        COURSE_ID, instant("2027-03-01T09:00:00Z"));

    entityManager.persist(lateHighId);
    entityManager.persist(early);
    entityManager.persist(lateLowId);
    entityManager.flush();
    entityManager.clear();

    List<Enrollment> result =
        repository.findRecentByCourseId(COURSE_ID);

    assertThat(result)
        .extracting(Enrollment::getId)
        .containsExactly(
            lateLowId.getId(),
            lateHighId.getId(),
            early.getId()
        );
}
```

`enrollment(...)`, `id(...)`, and `instant(...)` are hypothetical fixture helpers. `flush()` sends SQL to the database; `clear()` evicts the first-level persistence context so results come from the actual query rather than cached entities in the `EntityManager`.

### When Order Is Not Part of the Contract

```java
List<UUID> actual = repository.findAllByCourseId(COURSE_ID)
    .stream()
    .map(Enrollment::getId)
    .toList();

assertThat(actual).containsExactlyInAnyOrder(
    expectedId1, expectedId2, expectedId3
);
```

This assertion still verifies element multiplicity; if a duplicate appears or an element is missing, the test fails. Do not use `containsOnly` when duplicates must be caught, because some "contains only" assertions check set membership without preserving multiplicity.

### Never Sort `actual` to Mask a Missing `ORDER BY`

If the API/repository promises newest-first, never do:

```java
actual.sort(Comparator.comparing(Enrollment::getRegisteredAt));
assertThat(actual).containsExactlyElementsOf(expected);
```

Sorting in the test fixes the output right before asserting; the production query could lack `ORDER BY` and the test would still pass. Sorting `expected`/`actual` is only justified when the contract is **unordered** and you want to compare value multisets; even then, direct set/multiset assertions are usually clearer.

## 11. Pagination and Spring Data `Pageable`

Spring Data `Pageable` can carry client-supplied or server-default sorting. If clients send dynamic sorts, the API must whitelist properties and append a unique tie-breaker to keep page boundaries stable.

### Default Server-Side Sort

```java
Pageable normalize(Pageable requested) {
    Sort sort = requested.getSort();

    if (sort.isUnsorted()) {
        sort = Sort.by(
            Sort.Order.desc("registeredAt"),
            Sort.Order.asc("id")
        );
    } else if (sort.getOrderFor("id") == null) {
        sort = sort.and(Sort.by(Sort.Order.asc("id")));
    }

    return PageRequest.of(
        requested.getPageNumber(),
        Math.min(requested.getPageSize(), 100),
        sort
    );
}
```

This is pseudo-implementation close to Spring Data's API; production code must whitelist allowed sort properties, handle tie-breaker direction, and reject arbitrary client field names. If `id` is not unique in scope, choose another key.

### Integration Test Across Two Pages

Fixtures should include at least:

- Multiple rows sharing the same primary sort value.
- Page size smaller than total row count.
- IDs inserted in reverse order of expected output.
- A separate test inserting a new row between two requests to demonstrate offset pagination behavior.

If the API contract requires a snapshot, the test must exercise a real snapshot/versioning mechanism. If the contract is a live feed, verify that keyset cursors do not duplicate rows from top inserts without demanding immutability when rows are updated or deleted.

### Cursor Carrying the Sort Tuple

Example internal JSON cursor:

```json
{
  "version": 1,
  "registeredAt": "2027-03-01T10:00:00Z",
  "enrollmentId": "00000000-0000-4000-8000-000000000003"
}
```

Public cursors usually need encoding/base64 and integrity protection (signing) so clients cannot tamper with filter/sort context. Base64 **is not encryption**; never put secrets or PII inside cursors without proper protection.

## 12. Kafka: Ordering Is Guaranteed Within a Partition

A Kafka topic has one or more partitions. Each partition is an append-only log with monotonically increasing per-partition offsets. Consumers read records in offset order within a partition; **there is no single global offset across all partitions**.

```mermaid
flowchart TD
    P["Producer"] --> T["Topic: enrollment-events"]
    T --> P0["Partition 0<br/>offset 0, 1, 2"]
    T --> P1["Partition 1<br/>offset 0, 1, 2"]
    P0 --> C0["Consumer member A"]
    P1 --> C1["Consumer member B"]
```

If record A lands in partition 0 and B in partition 1, the broker makes no global promise of A before B or B before A. A consumer group can process both partitions concurrently.

### Keys Keep One Aggregate's Events in the Same Partition

Producers commonly pass a business key:

```java
kafkaTemplate.send(
    "enrollment-events",
    enrollmentId.toString(),
    event
);
```

With the default partitioner and a stable key, records with the same key route to the same partition under a fixed topic partition topology. If partition count increases, the key-to-partition mapping can change; never assume keys keep their old partition index after scaling partitions.

When per-enrollment ordering is needed, use `enrollmentId`/aggregate ID as the key and process each partition sequentially (or enforce sequencing logic). A key does not guarantee side-effect completion order if the listener dispatches work to a parallel executor.

### Publish Order, Offset Order, Completion Order

| Milestone | Meaning | What Can Be Tested |
| --- | --- | --- |
| Producer invocation order | Order in which app calls `send` | Producer-side threading/interleaving |
| Append order | Order records are appended in partition | Increasing offsets |
| Consumer delivery/read order | Order records are polled per partition | Offset/record metadata |
| Handler start order | When listener begins processing | Can differ if dispatched asynchronously |
| Handler completion order | When side effects finish | Can invert under parallel processing |

**Do not assert completion order A, B, C just because the producer called send A, B, C.** If a consumer processes a partition sequentially on one listener thread, handler invocations follow record order; if the listener offloads to an executor, completion order is no longer guaranteed.

### Retries and DLTs Can Alter Observed Order

A record at a lower offset may fail and undergo retries while subsequent records keep processing (depending on error handler/retry mode). Retry topics, non-blocking retries, and dead-letter routing allow later records to complete before a retrying record. If strict per-aggregate ordering is required, pick an order-preserving retry strategy or enforce aggregate version/sequence checks in the consumer.

## 13. Kafka Integration Test: Assert Offsets and Keys, Not Global Order

When testing against a real broker with Testcontainers, record record metadata rather than only comparing payload lists.

### Probe Consumer

```java
record ObservedRecord(
    String key,
    String eventId,
    int partition,
    long offset
) {}

class KafkaRecordProbe {
    private final BlockingQueue<ObservedRecord> received =
        new LinkedBlockingQueue<>();

    @KafkaListener(
        topics = "${test.topic}",
        groupId = "${test.group}"
    )
    void onRecord(ConsumerRecord<String, EnrollmentEvent> record) {
        received.add(new ObservedRecord(
            record.key(),
            record.value().eventId(),
            record.partition(),
            record.offset()
        ));
    }

    ObservedRecord await(Duration timeout)
            throws InterruptedException {
        return received.poll(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
```

This is a test-only probe. Supply dedicated topic/group names via `@DynamicPropertySource`, configure deserializers, and await listener assignment before publishing. Bound the probe queue if tests emit large record volumes.

### Testing Per-Key Order

1. Create a multi-partition topic.
2. Send a sequence of events sharing the same aggregate key with sequences/versions 1, 2, 3.
3. Wait for the probe to capture all three records.
4. Assert they share the same partition and have increasing offsets matching the sequence.
5. If testing listener side effects, keep processing sequential per key/partition and assert the final aggregate version.

Never assert that a record with a different key arrives before or after this key. Across multiple keys and partitions, global order is not part of the contract.

### Do Not Test Ordering Using a List Collected Across Multiple Threads

If a probe runs multiple listener threads appending to a `ConcurrentLinkedQueue`, append order reflects races among callback threads, not necessarily broker append order. Record `(partition, offset)` and compare per partition. To verify consumer business completion, persist sequence/version in the DB.

## 14. RabbitMQ: Delivery Order Does Not Imply Completion Order

A RabbitMQ queue generally delivers messages in queue order under simple conditions, yet features and topology can alter observed ordering:

- Multiple consumers on one queue compete for deliveries.
- Prefetch allows a consumer to hold multiple unacked messages.
- One consumer takes longer on a message than another; completion order inverts.
- Requeue/redelivery returns messages to the queue per broker semantics, potentially affecting position.
- Priority queues prioritize higher-priority messages.
- Multiple queues/exchanges share no global ordering.
- Retry queues/TTL/DLX create separate processing paths.

### Example

```text
Queue delivery:
  Consumer A receives E1 (slow, 2 seconds)
  Consumer B receives E2 (fast, 100 ms)

Business completion:
  E2 completes first
  E1 completes later
```

If business logic requires per-aggregate sequencing, a single FIFO queue with multiple consumers and large prefetch is insufficient. Partition queues by key, restrict to one consumer per aggregate, or persist sequence/version numbers and reject out-of-order updates.

### RabbitMQ Testcontainers

An integration test should:

1. Start a RabbitMQ container with isolated exchange/queue/binding topology.
2. Publish messages with explicit event IDs and sequences.
3. Use a single sequential consumer to verify delivery order in the chosen topology.
4. Use multiple consumers + latches to demonstrate that completion order can invert concurrently.
5. When redelivery/requeue is enabled, verify business idempotency and sequence checks.

Never call `RabbitTemplate.receiveAndConvert()` on the same queue while a production `@RabbitListener` is consuming and expect a specific consumer to get the message; they compete on the same queue. Use a separate probe queue or assert DB state by event ID.

### Contracts Should Be Specific

| Requirement | Typical Design | Test Oracle |
| --- | --- | --- |
| FIFO delivery with single consumer | One queue, one active consumer, simple policy | Delivery IDs match publish order |
| At-most-once business effect per message | Idempotent handler / unique event ID | Single committed side effect |
| Per-aggregate ordering | Key-based queue partitioning or sequence guard | Aggregate version increments contiguously |
| Parallel processing across aggregates | Partitioned queue/consumer concurrency | Each aggregate keeps sequence; no global order demanded |
| Retries preserve sequence | Order-preserving retry or version check | Older event never overwrites newer version |

## 15. Outbox: Database Commit Order and Publish Order Can Differ

A transactional outbox stores events in PostgreSQL inside the same transaction as the aggregate update. Publishers fetch unpublished rows and send them to the broker. With multiple publisher workers, querying by `created_at` does not guarantee global publish order.

### Two Dispatchers Example

```text
Outbox:
  E1 created_at=10:00:00.000
  E2 created_at=10:00:00.000

Dispatcher A claims E1, then pauses.
Dispatcher B claims E2, publishes E2.
Dispatcher A resumes, publishes E1.

Observed broker append order: E2, E1
```

Even `ORDER BY created_at, event_id` only determines row order **within that query**; it does not prevent multiple dispatchers from publishing out of order after claiming. `FOR UPDATE SKIP LOCKED` boosts parallelism yet lets another worker grab the next row while the preceding row is locked.

### When Per-Aggregate Order Matters

Add a monotonically increasing sequence/version inside the aggregate transaction:

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ,
    UNIQUE (aggregate_id, aggregate_version)
);
```

Publishers/consumers can use `aggregate_id` as the Kafka key and check `aggregate_version` when applying. However, if multiple dispatchers publish for the same aggregate, ensure event version `n+1` cannot be published/committed ahead of version `n` per contract (per-aggregate lock/claim, ordered dispatch, or consumer buffering/retry on gap).

### Consumer Sequence Guard

A projection can store `last_applied_version` per aggregate:

```text
event.version == lastVersion + 1:
  apply and advance version

event.version <= lastVersion:
  duplicate/already applied; ignore idempotently

event.version > lastVersion + 1:
  gap detected; defer/retry/reconcile
```

This is a conceptual policy; projection update and version advance must happen in one atomic transaction. Never ack/commit an event with a gap unless the system has a mechanism to replay or reconcile it later.

## 16. Java Collections: Iteration Order Is a Property of the Implementation

Java collection interfaces do not imply all implementations share the same ordering semantics.

| Type | Iteration Order | When to Choose |
| --- | --- | --- |
| `ArrayList` | By list index/insertion | Ordered sequence |
| `LinkedList` | By list links | Sequence, though not self-sorting |
| `HashSet` | No iteration-order contract | Membership, uniqueness |
| `LinkedHashSet` | Insertion order | Unique values keeping insertion order |
| `TreeSet` | Comparator/natural order | Sorted unique values |
| `HashMap` | No iteration-order contract | Key/value lookup |
| `LinkedHashMap` | Insertion order or access order | Predictable iteration per mode |
| `TreeMap` | Sorted by key comparator | Ordered key map |
| `EnumSet` | Enum natural declaration order | Set of enum constants |
| `ConcurrentHashMap` | No encounter-order guarantee | Concurrent lookup/update |

### `HashMap` Is Not an Insertion-Ordered Map

```java
Map<String, Integer> scores = new HashMap<>();
scores.put("alice", 90);
scores.put("bob", 85);
scores.put("carol", 92);

List<String> names = new ArrayList<>(scores.keySet());
```

Do not assert `names` is `alice, bob, carol`. If the API needs insertion order, use `LinkedHashMap`; if alphabetical, sort with a comparator; if order is not part of the contract, assert unordered membership.

### `LinkedHashMap` and Access Order

```java
Map<String, Integer> insertionOrdered =
    new LinkedHashMap<>();

Map<String, Integer> accessOrdered =
    new LinkedHashMap<>(16, 0.75f, true);
```

The final `LinkedHashMap` constructor enables access-order, commonly used in LRU caches. A single `get(key)` call alters iteration order. Cache tests must not assume a `LinkedHashMap` is insertion-ordered when configured for access-order.

### `TreeMap` Requires a Total, Consistent Comparator

If a comparator returns 0 for two distinct keys, `TreeMap` treats them as the same sort key and may retain only one mapping. Comparators must align with key equality semantics and resolve ties explicitly when all entries must be preserved.

## 17. Java Streams: Encounter Order and Parallel Execution

A stream may or may not have an encounter order depending on its source and intermediate operations.

| Operation / Source | Ordering Behavior |
| --- | --- |
| `list.stream()` | Has encounter order from `List` |
| `set.stream()` on `HashSet` | No guaranteed encounter order |
| `map.entrySet().stream()` on `HashMap` | No iteration-order contract |
| `sorted(comparator)` | Produces a stream ordered by comparator |
| `forEach()` on parallel stream | Does not guarantee action runs in encounter order |
| `forEachOrdered()` | Respects encounter order if source is ordered; may limit parallelism |
| `unordered()` | Drops encounter-order constraint to optimize certain operations |
| `Collectors.toSet()` | Does not promise a specific Set type or iteration order |
| `Collectors.toList()` | Preserves encounter order if the stream has encounter order |

### Example of Non-Deterministic Side Effects

```java
List<String> completed = new CopyOnWriteArrayList<>();

items.parallelStream()
    .forEach(item -> completed.add(process(item)));
```

`completed` reflects task completion/append order, not necessarily input order. To keep output in input order, use `map` and collect into a `List` on an ordered stream, or `forEachOrdered` when appropriate. Avoid shared mutable lists/side effects as test oracles when you only need transformed values.

### `Collectors.toSet()` Drops Ordering Contracts

```java
Set<UUID> ids = enrollments.stream()
    .map(Enrollment::getId)
    .collect(Collectors.toSet());
```

This is appropriate when only unique membership is needed. To preserve insertion order, use `Collectors.toCollection(LinkedHashSet::new)`; to sort, use `Collectors.toCollection(TreeSet::new)` with an explicit comparator.

### Stable Sorting and Ties

Java sorting on ordered collections is generally stable with respect to the comparator: equal elements retain their original encounter order. However, if the source is an unordered `HashSet` or `HashMap`, stable sorting cannot make tie ordering deterministic. Add a tie-breaker to the comparator when final ordering must be deterministic.

## 18. JSON APIs: Array Order and Object Key Order Are Two Different Contracts

Suppose an endpoint returns a list of courses:

```json
{
  "items": [
    {"id": "course-a", "name": "Java"},
    {"id": "course-b", "name": "Testing"}
  ],
  "total": 2
}
```

`items` is a JSON array, so element positions carry meaning. If the API promises sorting by name, clients may rely on that order and integration tests must assert the exact sequence. Conversely, key order inside objects like `id` and `name` should not be part of the contract unless a special protocol requires textual canonicalization or signing.

### Structural JSON Comparison

With Spring MockMvc/JSONPath, you can check:

```java
mockMvc.perform(get("/api/courses"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.items[*].id")
        .value(contains("course-a", "course-b")));
```

This assertion depends on JSONPath matchers and value ordering. When order is contracted, use an exact-order matcher (such as Hamcrest `contains` with expected sequence) or deserialize to `List<CourseDto>` and assert `containsExactly`. When order is not contracted, deserialize IDs and assert `containsExactlyInAnyOrder`.

Never compare raw JSON strings merely to check key order. If payloads are signed using byte-level canonical JSON, that is a separate contract: apply an explicit canonicalization specification and test canonical bytes separately.

### DTOs Must Not Expose a `HashMap` as an Array

A common bug:

```java
List<CourseDto> items = new ArrayList<>(
    courseMap.values()
);
return new CourseListResponse(items);
```

If `courseMap` is a `HashMap`, array order is unguaranteed. Sort before constructing the DTO:

```java
List<CourseDto> items = courseMap.values().stream()
    .sorted(Comparator.comparing(CourseDto::name)
        .thenComparing(CourseDto::id))
    .toList();
```

The `id` tie-breaker stabilizes identical names. If no order is needed, the API should state those semantics clearly so clients do not depend on accidental array ordering.

## 19. Choosing Assertions Matching Data Semantics

A good test distinguishes sequences, sets, multisets, and partial orders.

| Structure to Verify | Example | Appropriate Assertion |
| --- | --- | --- |
| Ordered sequence | Newest-first API | `containsExactly(A, B, C)` |
| Unordered set, no duplicates | Set of course IDs | `containsExactlyInAnyOrder(A, B, C)` |
| Multiset, duplicates matter | Event type counts | Compare frequency map/counts |
| Before-after relation | Version 1 before version 2 | Assert version/offset/causal relation |
| Partial order | Priority 1 before priority 2; ties free | Assert grouping/priority, not exact tie order |
| Key/value map | Payload object | Compare entries/JSON structure |
| Per-partition sequence | Kafka records on one partition | Sort/compare by partition + offset |
| Per-aggregate version | Event stream for an aggregate | Assert contiguous, non-duplicate versions |

### Multiset Assertion

When duplicates are meaningful, compare frequencies:

```java
Map<String, Long> actualCounts = actualEvents.stream()
    .collect(Collectors.groupingBy(
        Event::type,
        Collectors.counting()
    ));

assertThat(actualCounts).containsExactlyInAnyOrderEntriesOf(
    Map.of(
        "EnrollmentCreated", 2L,
        "AccessGranted", 1L
    )
);
```

In AssertJ, the exact map-entry API varies by version; you can directly compare expected and actual `Map`s for equality since map order is not contracted. What matters is preserving counts so duplicates are not hidden.

### Do Not Over-Normalize

If a test always sorts `actual` before asserting, it hides SQL/API sorting bugs. If a test always converts lists to sets, it hides duplicates. If a test only checks total count, it misses one missing event paired with one extra event. Normalization must match the semantics the test intends to protect.

## 20. Deterministic Fixtures: Never Use Insertion Order as the Oracle

Fixtures should be crafted to **expose ties and non-deterministic ordering** rather than accidentally avoiding them.

### Fixture Principles

- Use explicit/stable IDs whenever expected ordering relies on IDs.
- Insert in an order different from expected output to prevent accidentally relying on insertion order.
- Seed multiple rows sharing the same primary sort value to test tie-breakers.
- Include `NULL`s when `NULLS FIRST/LAST` is part of the query contract.
- Include strings varying in case and diacritics when collation is in contract.
- Seed records spanning multiple Kafka partitions and aggregate keys.
- Use test-dedicated event IDs instead of global queues carrying leftovers from other tests.
- Never depend on generated identity values drawn from a suite-wide global sequence.

### Seeding with Explicit SQL

Repository tests can use `@Sql` or `JdbcTemplate` to insert fixtures with known IDs. With JPA, call `flush()` and `clear()` before querying so the persistence context does not mask database ordering. When test transactions roll back after each method, remember that other HTTP server/worker threads cannot see uncommitted fixtures; commit fixtures or use isolated test setups.

### Separate Fixture Creation from Assertions

Never build the `expected` list using the very query under test and assert against itself. Expectations must come from an independent contract (business rules, fixed fixture IDs, known comparators); otherwise the test only proves the code agrees with itself.

## 21. Testing Ordering in Concurrent Systems Without Random Timing

With multiple threads, collecting callbacks into a list as they finish does not prove source ordering. Capture each event's metadata and synchronize explicitly at test checkpoints.

### Example: Verifying Contiguous Per-Aggregate Sequence

```java
record AppliedEvent(UUID aggregateId, long version, long offset) {}

List<AppliedEvent> applied =
    projectionRepository.findAppliedEvents(aggregateId);

assertThat(applied)
    .extracting(AppliedEvent::version)
    .containsExactly(1L, 2L, 3L);
```

The `findAppliedEvents` query must itself include `ORDER BY version ASC`. Never rely on physical table row order in audit tables. If the test only needs to verify all versions exist and the repository has no ordering contract, set/multiset comparisons are more appropriate.

### Latches at Start/Completion Boundaries

To demonstrate that completion order can invert:

1. Consumer A receives event E1 and blocks prior to commit.
2. Consumer B processes event E2 and commits.
3. Test waits until the DB reflects E2.
4. Release A and wait for E1 to commit.
5. Assert completion order differs from delivery order if the implementation runs concurrently.

This tests **one specific concurrent configuration**, not proof that the broker always finishes E2 before E1. Never assert timings like "E2 must finish within 100 ms"; assert latch and state transitions.

### Causal Ordering

If E2 is only valid after E1, the consumer must enforce aggregate version, parent event, or dependency checks. Never use millisecond timestamps to infer causal ordering. Clocks can skew; event creation times are not distributed sequence numbers.

## 22. Stable Ordering in Databases Under Concurrent Writes

`ORDER BY created_at DESC, id ASC` guarantees deterministic ordering within **each query snapshot**, but does not make multiple pages or transactions observe the exact same snapshot.

### Read Committed and Separate Reads

PostgreSQL defaults to `READ COMMITTED`. Each statement sees a snapshot as of statement start; two queries inside one transaction can see data committed between them. If a test fetches page 1 and then page 2 across two statements, an intervening insert or delete can shift page boundaries.

### Snapshots Require an Explicit Contract

If an export API must return all records as of a single point in time:

- Use an appropriate transaction isolation level to hold a snapshot across a long transaction (trading off connection/transaction duration).
- Materialize export snapshots/IDs before paginating.
- Use versioning or as-of timestamps when data is versioned.

Avoid holding long snapshot transactions open across arbitrary HTTP requests; that pins connections and can impede vacuum/retention. For ordinary API pagination, keyset cursors and live-feed semantics are usually more practical.

### Testing Concurrent Inserts

1. Seed A, B, C, D with explicit timestamps and IDs.
2. Read page 1 (A, B).
3. Commit X whose sort key precedes A.
4. Read page 2.
5. For offset pagination, verify contract-accepted behavior (duplication/skipping possible).
6. For keyset pagination, verify B is not duplicated by the top insert and that cursor and sort tuple behave properly.

Tests must not expect offset pagination to magically prevent duplicates on mutating datasets. If the product forbids duplicates/skips, change the API/implementation to snapshot or cursor semantics instead of weakening the test.

## 23. Collection Order and Concurrency: Thread-Safe Does Not Mean Ordered

A concurrent collection protects internal structure from data races without enforcing business ordering.

| Collection | Thread-Safety / Concurrency | Ordering |
| --- | --- | --- |
| `ConcurrentHashMap` | Concurrent access per API | No iteration-order guarantee |
| `ConcurrentSkipListMap` | Concurrent sorted map | By comparator |
| `CopyOnWriteArrayList` | Read-friendly snapshots | Insertion order |
| `ConcurrentLinkedQueue` | Concurrent FIFO queue semantics | Queue order follows linearized ops; consumer completion still varies |
| `LinkedBlockingQueue` | Blocking FIFO queue | Queue order, though multiple consumers' completion can invert |
| `PriorityBlockingQueue` | Thread-safe priority queue | Head by comparator; ties not FIFO unless comparator tie-breaks |

### `ConcurrentLinkedQueue` Does Not Turn Multiple Producers into a Business Sequence

If two threads call `offer(A)` and `offer(B)`, queue order reflects the linearized order of those calls, not necessarily request timestamps or client network arrival order. When business rules require server-acceptance order, assign sequence numbers inside a critical section, DB transaction, or atomic sequence and store them as metadata.

### Priority Queues Need Tie-Breakers

If a comparator compares only priority, two equal-priority jobs can emerge in an unspecified order. When FIFO within equal priority is required, sort by `(priority DESC, enqueuedSequence ASC)` or choose a queue structure providing those semantics.

## 24. Ordering in API Collections and MapStruct/Service Transformations

A service often converts repository results into DTOs or maps:

```java
Map<UUID, CourseSummary> byId = courses.stream()
    .collect(Collectors.toMap(
        CourseSummary::id,
        Function.identity()
    ));

return new CourseResponse(
    new ArrayList<>(byId.values())
);
```

`Collectors.toMap` does not promise a `Map` implementation with an API-friendly iteration order. When the response array requires ordering:

```java
Map<UUID, CourseSummary> byId = courses.stream()
    .collect(Collectors.toMap(
        CourseSummary::id,
        Function.identity(),
        (left, right) -> left,
        LinkedHashMap::new
    ));

return byId.values().stream()
    .sorted(Comparator.comparing(CourseSummary::name)
        .thenComparing(CourseSummary::id))
    .toList();
```

Here the final comparator enforces the sort contract. `LinkedHashMap` only preserves insertion order from the input stream; if the source was a `HashSet` or `HashMap`, it merely preserves an unguaranteed order. **Picking an ordered collection does not fix an unordered source.**

### MapStruct

MapStruct mappings from `List` normally preserve list traversal order; mapping from `Set` to `List` does not invent business ordering. When the DTO has a `List` and the source is a `Set`, sort beforehand or write a custom mapping method with a comparator. Tests for mappings should feed unordered source implementations to catch accidental ordering assumptions.

### API Contracts Should State Clearly

- Which field `items` sorts by, and `ASC`/`DESC`?
- Which tie-breaker breaks ties?
- Do nulls sort first or last?
- Is pagination offset, keyset, or snapshot?
- Can clients supply custom sort fields?
- If order is not contracted, must clients sort for presentation?

Never let the frontend rely on an ordering the backend has not promised.

## 25. Timestamps in Fixtures: Identical Times Are a Mandatory Test Case

Many tests generate `Instant.now()` for every fixture row. That creates distinct timestamps and accidentally avoids ties, allowing timestamp-only sorts to pass. To test tie-breakers, **deliberately reuse the exact same `Instant`**.

### Fixed Clock for Business Code

When a service reads the system clock directly:

```java
Instant createdAt = Instant.now();
```

tests struggle to reproduce identical timestamps intentionally. Inject `Clock`:

```java
@Configuration
class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}

@Service
class EnrollmentFactory {
    private final Clock clock;

    EnrollmentFactory(Clock clock) {
        this.clock = clock;
    }

    Enrollment create(...) {
        return new Enrollment(..., Instant.now(clock));
    }
}
```

In tests, override the clock with a fixed one:

```java
@TestConfiguration
class FixedClockConfiguration {
    @Bean
    @Primary
    Clock fixedClock() {
        return Clock.fixed(
            Instant.parse("2027-03-01T10:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
```

Code is abbreviated; constructors and entity fields must fit your application. When multiple records are created at the exact same fixed instant, tests prove the comparator genuinely applies its tie-breaker.

### Never Use Timestamps as Sequence Numbers

Wall-clock time can:

- Collide due to timestamp resolution.
- Jump backwards on NTP adjustments.
- Skew across application instances.
- Truncate during DB storage or serialization.

When business logic requires strict per-aggregate sequencing, use aggregate versions, database sequences, monotonic sequence services, or transaction-assigned ordering keys. Timestamps remain useful for recording occurrence time, not for replacing causal sequences.

### Time Zones

Normalize instants to UTC for storage and transport where appropriate. When sorting on `timestamptz`, PostgreSQL stores instants; display formatting depends on session timezone. Tests should compare `Instant`/UTC semantics rather than local-time strings lacking explicit offsets. Time zones affect day grouping and business dates, but do not alter the chronological ordering of instants.

## 26. Kafka Testcontainers: Testing Real Partition Ordering

A real-broker test should pin topic topology and use dedicated group IDs so it never picks up offsets or messages from other tests.

### Container Configuration

```java
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class KafkaPartitionOrderIT {
    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }
}
```

This illustrates the newer Testcontainers Kafka API; projects may use different packages, images, or APIs depending on version. Pin a compatible version pair in your dependency management rather than copying illustrative versions blindly into production. Create topics with explicit partition counts via `NewTopic`/`AdminClient`; never rely on auto-create defaults.

### Testing by Single Key

```java
@Test
void sameAggregateRecordsStayInOnePartition() throws Exception {
    String aggregateId = UUID.randomUUID().toString();

    kafkaTemplate.send(TOPIC, aggregateId, event(1)).get();
    kafkaTemplate.send(TOPIC, aggregateId, event(2)).get();
    kafkaTemplate.send(TOPIC, aggregateId, event(3)).get();

    List<ObservedRecord> records =
        probe.awaitEvents(aggregateId, 3, Duration.ofSeconds(10));

    assertThat(records).hasSize(3);
    assertThat(records)
        .extracting(ObservedRecord::partition)
        .containsOnly(records.get(0).partition());
    assertThat(records)
        .extracting(ObservedRecord::offset)
        .isSorted();
    assertThat(records)
        .extracting(ObservedRecord::eventId)
        .containsExactly("event-1", "event-2", "event-3");
}
```

This is a pseudo-test requiring a `probe` capturing event IDs and metadata; the listener probe should preserve per-partition record order or sort records by offset **only inside the oracle checking broker log order**. If the probe collects across multiple callback threads, do not assert list append order before grouping/sorting by `(partition, offset)`. Also verify key/partition count and ensure consumer assignment is ready prior to publishing.

### Testing Multiple Keys Without Global Order

Publish keys A and B, verifying that each key's records land in the same partition in increasing offset order. Never assert a global interleaving like A1, B1, A2, B2 because Kafka makes no global ordering guarantees across partitions.

### Partition Count Is Part of Topology

Increasing partition count can remap a key under the default hash partitioner. If long-term ordering across resizes matters, plan partitioning/versioning strategies accordingly; never assume topic expansion leaves key placement unchanged.

## 27. RabbitMQ Testcontainers: Distinguishing Delivery from Completion

```java
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class RabbitMessageOrderIT {
    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:3.13-management-alpine")
        );

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username",
            rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password",
            rabbit::getAdminPassword);
    }
}
```

This is a real-broker test fixture. Pin image versions per project policy; the management image helps diagnostics though is unnecessary if tests only use AMQP. Create dedicated queues/exchanges/bindings per class or test rather than sharing production queues.

### Testing a Single Sequential Consumer

With one listener consumer and a queue free of priority/requeue side effects, publish E1, E2, E3, capture delivery order, and assert against the pinned topology contract. To prove sequential **business completion**, the consumer must process synchronously and commit each effect before picking up/completing the next message per configuration.

### Testing Multiple Consumers

Hold consumer A processing E1 using a latch while consumer B processes E2. Observe delivery, ack, and completion independently. E2 can finish before E1. In tests, do not assert that every natural run produces inverted order; use synchronization to **construct** that completion order deterministically in a targeted scenario.

### Requeue and Redelivery

If E1 is nacked/requeued while E2 goes to another consumer, observed completion order can change. Assert `redelivered`/delivery metadata if exposed by the test API, while keeping the business oracle anchored on idempotent state and sequence versions.

## 28. API/Repository Contract: End-to-End Example

Suppose an API returns the newest courses:

```text
GET /api/courses?sort=createdAt,desc&page=0&size=20

Contract:
  createdAt DESC
  courseId ASC as unique tie-breaker
  null createdAt last
  page cursor contains createdAt + courseId
```

An end-to-end integration test should:

1. Seed PostgreSQL with courses sharing `createdAt` and deliberately reversed IDs.
2. Call real HTTP via `RANDOM_PORT` when verifying server/controller/repository integration; `MockMvc` fits when TCP/server thread boundaries are out of scope.
3. Parse JSON responses into objects/lists.
4. Assert `items` against the exact sort tuple rather than comparing raw JSON strings.
5. Verify the page 2 cursor carries both sort keys.
6. Insert a new course sorting before page 1 and verify keyset pagination does not duplicate boundary rows.
7. If the contract is a snapshot, verify version/snapshot tokens rather than assuming keysets provide snapshots.

### Testing When Order Is Not in the Contract

If an API returns "a set of courses matching filter" without specifying sort order, tests can assert IDs via `containsExactlyInAnyOrder` without demanding exact order. Still, documentation and API schemas should avoid implying an ordering the server does not guarantee.

### Prevent Sort Injection

Client sort parameters must never be concatenated directly into raw SQL. Map properties and directions via a whitelist, reject unknown fields, and always append a server-controlled tie-breaker. Integration tests should send invalid sort fields to verify 400/validation errors per contract.

## 29. Query Plans Are Not Ordering Contracts

You can inspect `EXPLAIN` for performance diagnostics:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT enrollment_id, registered_at
FROM enrollments
WHERE course_id = :courseId
ORDER BY registered_at DESC, enrollment_id ASC;
```

Indexes can accelerate sorting, yet the optimizer remains free to pick any valid plan. **Never assert exact `EXPLAIN` plan text** inside ordinary contract integration tests; plans shift across PostgreSQL versions, statistics, fixture sizes, and configs.

### An Index Suited to the Sort

Illustrative index:

```sql
CREATE INDEX idx_enrollment_course_recent
ON enrollments (
    course_id,
    registered_at DESC,
    enrollment_id ASC
);
```

An index can reduce sorting/filtering cost, yet it never replaces `ORDER BY`. A query omitting `ORDER BY` still has no guaranteed order even if an index scan happens to yield rows in index order today.

### Separate Performance Tests from Correctness Tests

- Correctness tests: output obeys the sort contract on a real database.
- Performance tests: latency, rows scanned, and buffers under controlled data and hardware.
- Plan regression tests: only with specific operational justification and proper baselines/allowlists.

Never make correctness tests depend on the planner selecting a particular index scan.

## 30. Deterministic Test Strategy: What to Assert at Which Layer?

Tests should place assertions at the layer owning each invariant:

| Invariant | Best Testing Layer | Reason |
| --- | --- | --- |
| SQL rows newest-first | Repository / PostgreSQL integration | Query owns the sort |
| API array preserves sort contract | HTTP integration | Tests serialization and endpoint |
| Kafka per-key records share partition | Producer + Kafka broker | Key/partition routing is a broker contract |
| Consumer ignores out-of-order versions | Consumer + DB | Business projection owns sequence |
| `HashSet` makes no iteration-order promise | Unit / component collection test | Part of Java implementation contract |
| Rabbit redelivery causes no duplicate effects | Broker + consumer + DB | Requires protocol and idempotency checks |
| Offset pagination holds a snapshot | API + DB transaction/version | Must prove snapshot semantics across requests |

One end-to-end test does not need to verify everything. Keep repository integration tests for exact SQL ordering, API integration tests for response arrays, Kafka integration tests for offsets/keys, and consumer integration tests for aggregate versions. Smaller tests isolate failures to exact boundaries.

### Avoid One Test with Multiple Vague Oracles

A single test calling an API, publishing to Kafka, running a consumer, querying the DB, and asserting both log order and HTTP latency is hard to diagnose. Split tests by invariant, keeping a handful of end-to-end smoke tests for critical paths.

### Unordered Assertions Must Still Catch Duplicates

When order is not part of the contract:

```java
assertThat(actualIds)
    .containsExactlyInAnyOrderElementsOf(expectedIds);
```

This preserves multiplicity. Converting `Set.copyOf(actualIds)` before asserting drops duplicates and masks bugs. When uniqueness is part of the contract, assert unique counts and DB constraints too.

## 31. Deterministic Fixtures and Transaction Boundaries in Spring TestContext

Fixture order can be skewed by test execution order, generated IDs, transaction rollbacks, and shared database state.

### Never Depend on Test Method Order

JUnit does not guarantee method order unless explicitly configured; even with pinned ordering, tests must remain independent. Never write:

```text
testA inserts rows
testB expects rows inserted by testA
testC sorts data created by testB
```

Every test must create its own fixtures with isolated IDs or owned setup. Ordering annotations do not replace isolation.

### Transaction Rollback Can Hide Fixtures

```java
@Test
@Transactional
void createsFixtureAndCallsAsyncWorker() {
    repository.save(enrollment);
    asyncService.process(enrollment.getId());
}
```

An async worker running on another thread typically does not join the test's transaction. It may not see the uncommitted enrollment. If the worker queries empty and the test only asserts no exception, the test produces a false pass. Commit fixtures prior to dispatch or run services in separate committed transactions.

### JPA Persistence Context

After persisting multiple entities, `EntityManager` may return cached instances from the first-level cache without querying the database. When testing sort queries, call `flush()` then `clear()`; when verifying committed state across threads, query via an independent connection/transaction.

### Testcontainers Lifecycle

Class-scoped PostgreSQL/Kafka/RabbitMQ containers stop when the class finishes while Spring TestContext caches the context. If the next class reuses that context, datasources and listeners point to dead endpoints. Align container lifetimes with context caching, using isolated contexts or suite-scoped containers where needed.

## 32. Stable Sorting in Java: Comparators Must Handle Ties and Nulls

A name-only comparator:

```java
Comparator<CourseSummary> byName =
    Comparator.comparing(CourseSummary::name);
```

If two courses share the same name, the comparator returns 0. For a total order:

```java
Comparator<CourseSummary> stableOrder =
    Comparator.comparing(
        CourseSummary::name,
        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
    ).thenComparing(CourseSummary::id);

List<CourseSummary> sorted = courses.stream()
    .sorted(stableOrder)
    .toList();
```

This puts null names last, compares names case-insensitively, and uses ID as tie-breaker. If `id` can be null, define a null policy for the tie-breaker too. `CASE_INSENSITIVE_ORDER` is not full locale-aware Unicode collation; when locale-specific sorting is required, use `Collator` with an explicit locale and test against the target runtime version.

### Stable Sort Cannot Rescue a Broken Comparator

Comparators must uphold transitivity, antisymmetry/sign consistency, and consistency across comparisons. Inconsistent comparators trigger `IllegalArgumentException: Comparison method violates its general contract!` or unpredictable ordering. Never write comparators depending on current time, randomness, or mutable state changing mid-sort.

### Nulls and `Optional`

Never call `Optional.get()` inside a comparator if a field can be absent. Use `Comparator.nullsFirst`/`nullsLast` or map to an explicit sort key. Tests must include null rows to verify the policy.

## 33. Ordering and API Evolution: Changing Order Can Be a Breaking Change

An API that initially omits a documented sort may happen to return rows by ID. The frontend starts relying on it; later, when the backend adds an index, the UI ordering changes. That is undocumented coupling.

If you want to commit to an order:

- Document sort field, direction, and tie-breaker in the API contract.
- Document null ordering and collation if visible to clients.
- Define cursor/pagination semantics.
- Version or announce changes to sorting that affect clients.

If you do not want to commit:

- State explicitly that item order is unguaranteed.
- Let clients sort for presentation if needed.
- Use unordered assertions in backend tests.

### Event Schemas Need Ordering Semantics Too

Schemas may include `aggregateId`, `aggregateVersion`, `occurredAt`, and `eventId`. `occurredAt` records time; `aggregateVersion` defines business order within the aggregate; `eventId` enables idempotency. Never ask consumers to infer version from timestamps or broker arrival times when causal ordering matters.

## 34. Common Failures and Diagnostics

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Query test occasionally changes order | Missing `ORDER BY` or tie-breaker | Inspect actual SQL; add tied fixtures |
| Passes on H2, fails on PostgreSQL | Dialect/collation/null-ordering differences | Run Testcontainers with production engine |
| Two pages duplicate a row | Offset pagination + concurrent insert | Inspect sort tuple and cursor |
| Row disappears between pages | Cursor missing tie-breaker or sort key mutated | Decode cursor and query predicate |
| JSON snapshot changes despite same data | Object key order or serializer changed | Parse JSON and compare structure |
| API array changes order | Backed by `HashMap`/`HashSet` or unsorted query | Trace repository -> DTO |
| Kafka records for same aggregate switch partition | Key/partitioner/topic topology changed | Check key, partition count, metadata |
| Kafka log order right, DB completion inverted | Async listener dispatch or retries | Compare `(partition, offset)` against DB commits |
| Rabbit queue delivers right, completion inverted | Multiple consumers / prefetch | Check delivery tags, consumer IDs, commit times |
| Outbox events publish out of order | Multiple dispatchers / `SKIP LOCKED` | Check claim times, aggregate versions |
| Broker test receives old events | Shared group ID / offsets / topic | Use dedicated namespaces |
| `HashMap` serialization changes across JDK runs | No iteration-order contract | Choose ordered collection/comparator |
| `TreeMap` drops a key | Comparator returns 0 for distinct keys | Inspect comparator |
| Parallel stream output order changes | `forEach` side effects | Use ordered collect / `forEachOrdered` if needed |
| Concurrency test flakes | Asserted callback arrival order instead of metadata | Use latches and offsets/versions |
| Expected fixture changes along with actual | Expected derived from query under test | Use independent fixture IDs/rules |

### Triage Workflow

1. Determine whether the assertion requires exact order or just membership.
2. Trace back to the final data source and its ordering contract.
3. For SQL, inspect `ORDER BY` and unique tie-breakers.
4. For pagination, check the full cursor sort tuple and concurrent writes.
5. For brokers, log partition/offset/key or delivery metadata.
6. For Java collections, check implementation and encounter-order contracts.
7. Verify test fixtures contain ties, duplicates, and insertion orders opposing expected order.
8. Remove sleeps and unsynchronized collection snapshots.
9. Inspect logs/correlation IDs and compare broker vs. database metadata.

Never "fix a flaky test" by sorting `actual` at the end if order is contracted; never demand exact order if the contract does not promise it.

## 35. Practice Exercise: Enrollment List and `EnrollmentUpdated` Flow

### Context

A service provides:

- API `GET /api/courses/{courseId}/enrollments` returning newest-first list.
- Repository reading PostgreSQL with `registered_at`.
- Cursor-based API pagination.
- `EnrollmentUpdated` events emitted to Kafka.
- Consumer updating a projection.
- Projection returning a collection of enrollment statuses.

Chosen contract:

1. Repository sorts `registered_at DESC, enrollment_id ASC`.
2. `NULL` `registered_at` sorts last.
3. Cursor carries both timestamp and enrollment ID.
4. Kafka key is `enrollmentId`; ordering is required only per enrollment.
5. Consumer checks `aggregateVersion`; version gaps must not overwrite newer state.
6. API JSON array follows sort order; JSON object key order is not contracted.
7. Projection status set is unordered if the API promises no sort.

### Tests

1. **SQL sort:** seed rows in reverse insertion order with duplicate timestamps; assert exact IDs.
2. **NULL handling:** seed one row with `NULL` timestamp; assert it appears last.
3. **Pagination:** page 1 ends on a tied timestamp; cursor stores both timestamp + ID; page 2 repeats no rows.
4. **Concurrent insert:** insert a new row sorting ahead of page 1; keyset cursor obeys contract.
5. **Kafka partition:** send three events with the same enrollment key; assert identical partition and increasing offsets.
6. **Multiple keys:** send events for two enrollments; do not assert global interleaving.
7. **Concurrent consumer:** hold E1, let E2 finish; assert aggregate version guard prevents corrupted state.
8. **Outbox dispatch:** two competing publishers; assert per-aggregate sequence is not inverted if contracted.
9. **Java collection:** map results to DTO array; assert comparator ordering or membership per contract.
10. **JSON:** parse payload and assert array order; never compare raw object key order.
11. **Duplicate:** replay same `eventId`; projection applies only once.
12. **Test isolation:** each test uses dedicated topic/group/aggregate IDs; never reads stale records.

### Given–When–Then

| Test | Given | When | Then |
| --- | --- | --- | --- |
| `ordersRowsByTimestampAndId` | Two rows sharing timestamp, explicit IDs | Repository query | IDs follow `DESC` timestamp, `ASC` ID |
| `placesNullTimestampLast` | One row with `NULL` timestamp | API list | `NULL` row appears last |
| `doesNotRepeatAcrossKeysetPages` | Cursor with timestamp + ID | Request next page | No row repeated at boundary |
| `preservesSameKeyPartitionOrder` | Three events sharing aggregate key | Publish to Kafka | Same partition, increasing offsets |
| `doesNotAssumeGlobalKafkaOrder` | Events across multiple keys | Consume | Assert per-partition/per-key only |
| `guardsAggregateVersionGap` | Version 3 arrives before version 2 | Consumer applies | Defer/retry, do not write invalid v3 state |
| `comparesUnorderedStatusesAsSet` | Statuses with no ordering contract | API response | Membership/multiplicity accurate |
| `serializesOrderedCourseArray` | Sorted DTO list | HTTP response | JSON array matches order |

### Manual Mutation Testing

Try mutating one point at a time:

- Remove `ORDER BY` from the repository.
- Remove the `enrollment_id` tie-breaker.
- Change `NULLS LAST` to default.
- Store only timestamp in the cursor.
- Replace the Kafka key with a random request ID.
- Dispatch listener records into a parallel executor while removing the version guard.
- Use a `HashMap` to construct the response array.
- Use `Collectors.toSet()` and convert it into a `List`.
- Sort `actual` in the test before asserting exact order.
- Use raw JSON string equality to test object key order.

A strong suite must fail on the exact broken invariant. Restore the implementation after each experiment.

## 36. Self-Assessment Questions

1. Why does a SQL query without `ORDER BY` not guarantee insertion order?
2. Why is `ORDER BY registered_at DESC` still non-deterministic when timestamps collide?
3. What properties must a tie-breaker possess?
4. What does `NULLS FIRST/LAST` mean in PostgreSQL?
5. How can collation alter string ordering?
6. Why must the complete sort tuple be stored in a keyset cursor?
7. How does keyset pagination differ from offset pagination under concurrent inserts?
8. Does `GROUP BY` automatically sort groups?
9. Why does `json_agg` need an inner `ORDER BY` when array order matters?
10. How does JSON object key order differ from JSON array element order?
11. Within what scope is Kafka ordering guaranteed?
12. Why does sharing a key normally route records to the same partition?
13. How can increasing partition count affect key mapping?
14. Where does publish order differ from consumer completion order?
15. How can retry topics/DLTs alter observed order?
16. How do RabbitMQ prefetch and multiple consumers affect completion order?
17. Does `FOR UPDATE SKIP LOCKED` guarantee global publish order across multiple outbox dispatchers?
18. Why are aggregate versions more reliable than timestamps for causal ordering?
19. How do `HashMap`, `LinkedHashMap`, and `TreeMap` differ in iteration order?
20. Is a thread-safe collection automatically ordered?
21. How does parallel stream `forEach` differ from `forEachOrdered`?
22. Does stable sort produce a deterministic tie order from a `HashSet`?
23. Why can sorting `actual` in a test mask a repository bug?
24. When order is not part of the contract, which assertion still catches duplicates?
25. Why are `flush()`/`clear()` helpful in JPA repository ordering tests?
26. How can a test-managed transaction hide fixtures from worker threads?
27. Why should you avoid comparing raw JSON text if object key order is not contracted?
28. When is PostgreSQL Testcontainers needed instead of H2?
29. What false conclusions does recording partition/offset in a Kafka test probe prevent?
30. How do you test deterministic order when two events share the exact same timestamp?

## 37. Review Checklist for Ordering and Determinism Integration Tests

- [ ] Every ordering assertion traces back to the contract that owns that order.
- [ ] SQL queries requiring order include an explicit `ORDER BY`.
- [ ] Sort tuples include a tie-breaker that is stable and unique in scope.
- [ ] `NULL` ordering and collation are specified whenever they affect the API.
- [ ] Timestamps are not used as causal sequences when clock/precision is insufficient.
- [ ] Fixtures include ties and insertion orders deliberately opposing expected order.
- [ ] Repository integration tests run on the production database engine when semantics matter.
- [ ] JPA tests call `flush`/`clear` when real SQL query results must be read.
- [ ] Pagination cursors carry all sort keys.
- [ ] Concurrent-insert tests match the documented offset/keyset/snapshot contract.
- [ ] Aggregates/JSON arrays define explicit ordering.
- [ ] JSON object comparisons do not depend on textual key order unless contracted.
- [ ] Kafka tests log key, partition, offset, and group ID.
- [ ] Global ordering across Kafka partitions is never asserted.
- [ ] Async/concurrent listeners distinguish delivery, start, and completion order.
- [ ] Retry/DLT behavior and aggregate versions are tested when ordering matters.
- [ ] RabbitMQ tests distinguish queue delivery, unacked/redelivery, and business completion.
- [ ] Multi-dispatcher outboxes enforce sequencing/claiming policies if per-aggregate order is needed.
- [ ] Java `Map`/`Set` implementations match the ordering requirement.
- [ ] Parallel streams do not use side effects as an encounter-order oracle.
- [ ] Comparators handle ties and `null`s and obey the comparator contract.
- [ ] Unordered assertions preserve duplicate counts whenever multiplicity matters.
- [ ] Tests do not sort `actual` to mask bugs when order is part of the contract.
- [ ] Expected data is derived independently of the query/implementation under test.
- [ ] Fixed `Clock` or explicit fixture timestamps are used when ties are needed.
- [ ] Topics/groups/queues/event IDs and database fixtures are isolated.
- [ ] `Thread.sleep` is never used to guess broker/worker completion.
- [ ] Spring TestContext cache aligns with Testcontainers lifecycles.
- [ ] CI runs suites on pinned engines/versions and preserves diagnostics with correlation IDs.

## 38. Summary

**Order is trustworthy only when guaranteed by a specific contract.** SQL needs `ORDER BY` with tie-breakers; pagination needs cursors carrying the full sort tuple and must distinguish stable ordering from snapshots; Kafka guarantees order per partition rather than globally across topics; RabbitMQ delivery order does not equal consumer completion order; and Java `Map`/`Set`/parallel streams differ in encounter-order semantics.

When writing integration tests, deliberately craft fixtures with ties, `NULL`s, duplicate keys, and insertion orders opposite to expected output. Use PostgreSQL Testcontainers to verify real queries, broker Testcontainers to observe partitions/offsets or queue behavior, Spring TestContext to verify repository/API wiring, and JUnit assertions tailored to sequences, sets, multisets, or partial orders. Record event metadata rather than inferring order from callback completion times, and use aggregate versions whenever causal ordering is needed.

A stable test does not force every component to emit data in an accidental order a developer once observed. It **strictly verifies what the system promised and assumes nothing it did not promise**. That is the foundation for eliminating flaky tests, pagination bugs, duplicate/misordered events, and CI failures caused by harmless execution-plan changes.
