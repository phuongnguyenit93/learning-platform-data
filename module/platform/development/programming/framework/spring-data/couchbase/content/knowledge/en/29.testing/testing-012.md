# Test Data Isolation and Scoped Cleanup in Spring Data Couchbase

In the `SPRING_DATA_COUCHBASE` module, a test can store documents via `CouchbaseRepository`, `ReactiveCouchbaseRepository`, `CouchbaseTemplate`, `ReactiveCouchbaseTemplate`, the Java SDK, SQL++, or transactions. If two tests share a bucket/scope/collection and use the same document ID or identical query criteria, they can corrupt each other's outcomes: one test observes another test's documents, cleanup deletes out-of-scope data, a retry emits duplicate events, or a TTL test expires a key right when another test reads it.

The most dangerous risk is not a failing test, but a **false-green test**. For example: two tests both use ID `order::1001`, test B accidentally updates the document created by test A, and `findById` in both still returns a valid entity. Another case: `@AfterEach repository.deleteAll()` works when run single-threaded, yet in parallel CI runs it wipes fixtures across every test sharing that collection. If the bucket is misconfigured, that call can even destroy non-test data.

This lesson belongs to the **Testing** chapter. The goal is establishing **data ownership boundaries**: which data a test created, in which bucket/scope/collection, under which actor/credentials, when deletion is allowed, and how to prove no unrelated resources were touched. These principles apply to document mapping, repositories, Templates, SQL++, CAS, TTL, transactions, auditing, and reactive access.

> **Core rule:** Clean up only resources for which the test can **prove ownership and exact identity**. Never turn cleanup into a global wipe.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **container/cluster isolation**, **bucket**, **scope/collection**, **tenant**, **document ID**, and **transaction** isolation.
2. Create fixtures with `runId`, `testId`, unique keys, dedicated tenants, and owner markers.
3. Distinguish test-owned documents from data created by other systems or workers.
4. Use `@BeforeEach`, `@AfterEach`, and `try/finally` to plan cleanup before mutations and verify outcomes afterward.
5. Delete exact keys via the SDK, checking owner markers and CAS—never calling `deleteAll()` on shared collections.
6. Handle linked data: orders, outbox, projections, events/inboxes, and index resources.
7. Explain why `@Transactional` rollback or TTL does **not** automatically substitute for cleanup.
8. Control fixtures under parallel execution, reactive publisher resubscriptions, Query Index lag, or ambiguous mutation timeouts.
9. Build a fail-closed recovery/janitor mechanism for orphaned fixtures after crashes without deleting out-of-scope data.
10. Prove isolation using both **non-cross-contamination** tests and an independent SDK oracle.

## 2. “Isolation” Is a Set of Boundaries, Not One Annotation

```mermaid
flowchart TD
    A["CI job / runId"] --> B["Test class / testId"]
    B --> C["Testcontainers / test cluster"]
    C --> D["Bucket: shop_test"]
    D --> E["Scope: commerce"]
    E --> F["Collection: orders"]
    F --> G["Tenant + document ID prefix"]
    G --> H["Fixture run marker + CAS"]
    H --> I["Exact-key cleanup + readback"]
```

Isolation layers differ in strength, cost, and risk:

| Level | Example | Pros | Limitations |
| --- | --- | --- | --- |
| **Dedicated container/cluster** | One Couchbase Testcontainer per test suite | Prevents external test interference; reproducible config | Resource-heavy startup; tests inside the container still share data. |
| **Dedicated bucket** | `shop_test` for one job | Easy to scope permissions and block production mistakes | Tests sharing the bucket can still collide on keyspaces/indexes. |
| **Dedicated scope** | `ci_run_abc` | Scope-level collection boundary | Provision/drop needs privileges and time; impractical per test. |
| **Dedicated collection** | `orders_test_abc` | Strong separation for queries/indexes/fixtures | Repeated create/drop/indexing is costly and resource-bound. |
| **Dedicated tenant** | `tenant::it::run-abc` | Tests filtering/queries/multi-tenancy | Insufficient if code omits tenant predicates or uses admin accounts. |
| **Dedicated document ID** | `it::runId::testId::order::uuid` | Lightweight, suits parallel runs | Broad queries, bad cleanup, or global indexes still interfere. |
| **CAS and owner marker** | `fixtureRunId` + CAS from raw JSON | Helps cleanup avoid deleting foreign documents | Must verify owner and exact collection; does not replace authorization. |

**No single strategy fits every case.** In CI, a common setup is a dedicated test container/bucket for the suite, scopes/collections provisioned once, and **unique IDs/tenants per test method**. Permission, routing, or lifecycle tests may need multiple collections; destructive schema/index tests need stronger environment isolation.

## 3. Common Isolation Mistakes

| Scenario | Why It Is Dangerous | Prevention |
| --- | --- | --- |
| Two tests both use `order::1` | Key collisions, unintended overwrites, or duplicates | Keys include `runId`/`testId` + UUID. |
| Cleanup calls `repository.deleteAll()` | Wipes the entire collection including other fixtures | Ledger tracks exact created IDs. |
| Test A calls `findAll()` asserting 2 rows | Sees rows from Test B | Filter by tenant/run marker; use scoped queries. |
| SQL++ `DELETE WHERE status="NEW"` | Deletes documents not owned by the test | `USE KEYS` from ledger + owner guard. |
| Using admin credentials for all cleanup | A routing bug can destroy real data | Isolated test bucket, keyspace allowlist, test-only setup account. |
| Test verifies only `repository.findById` | Save/find both targeting the wrong collection still passes | SDK raw GET at the exact `bucket.scope.collection`. |
| `@DirtiesContext` after test | Refreshes Spring context only; does not delete Couchbase data | Perform separate database cleanup. |
| `@Transactional` on test expecting rollback of all I/O | Not every API/write joins the transaction | Test with the right manager + explicit cleanup. |
| Ultra-short TTL on every fixture | Document expires between assertions | Safety-net TTL longer than test runtime + explicit primary cleanup. |
| Unawaited reactive `subscribe()` | Cleanup runs before write completes | Use `StepVerifier`/await terminal signal. |
| Parallel suite with shared static registry | One test deletes another's IDs | Per-instance/run ledger, thread-safe where needed. |
| Mutation times out without recording planned key | Server may have persisted it, leaving an orphan | Plan key before writing; inspect owner before deleting. |

## 4. Which Resources Are Owned by the Test?

Before creating fixtures, classify every object:

- **Fixture owned**: documents, outbox events, projections, or test accounts created by the test with verifiable ownership.
- **Shared infrastructure**: buckets/scopes/collections/indexes bootstrapped once for the suite, not owned by individual test methods.
- **External/system data**: pre-existing documents, data from other jobs, or collections outside test configuration.
- **Ephemeral suite resources**: scopes/indexes provisioned exclusively by one suite, reclaimable only once the suite stops and no other consumer exists.

A test updating a **pre-existing document** does not automatically own it for deletion. Safer options are cloning into a new key/fixture or snapshotting + CAS-restoring without deleting system records.

### Ownership Table Needed in Every Test Plan

| Resource | Owner | When Is Deletion Allowed? |
| --- | --- | --- |
| `shop_test.commerce.orders / it::runA::...` | Test A | After `StepVerifier` completes, verifying marker and CAS. |
| `shop_test.operations.outbox_events / it::runA::...` | Test A / tx A | After dispatcher/test stops and event owner is verified. |
| `shop_test.commerce.orders / it::runB::...` | Test B | **Never** by Test A's cleanup. |
| Index `ix_orders_tenant_status` | Suite provisioner | Never drop in `@AfterEach`. |
| Bucket `shop_test` | Test infrastructure | Only on suite/CI teardown when no readers remain. |
| `shop.commerce.orders` | Production | **Never** deletable by tests. |

If a test cannot identify the owner and scope of a resource, **never run destructive cleanup**.

## 5. ID and Tenant Isolation Conventions

A good ID is unique and traceable to its run:

```text
it::<runId>::<testId>::<kind>::<uuid>
```

Examples:

```text
it::ci-81b::save-order::order::913df4e5-...
it::ci-81b::save-order::outbox::0c17d2aa-...
it::ci-81b::parallel-update::order::50f6e7a8-...
```

Do not use only the test class name, because two CI workers running the same suite would collide. Combine a **unique run ID** and UUID to prevent collisions. Never embed passwords, tokens, or PII inside IDs because keys often appear in logs and audit traces.

### Separating Test Tenants from Production Tenants

```java
String runId = java.util.UUID.randomUUID().toString();

String tenantId = "it-tenant-" + runId;

String orderId =
    "it::" + runId + "::order::" +
    java.util.UUID.randomUUID();
```

When tests share a collection with a `tenantId` field, queries must filter by the test tenant. **A test tenant is only a data filter, not a security boundary**: write separate tests for missing tenant predicates and application authorization.

## 6. Fixture Markers: ID Prefixes Alone Are Not Always Enough

Two distinct cases:

**Completely isolated container/bucket per test:** a unique key prefix untouched by other writers can suffice for direct ID-based cleanup.

**Collection shared across CI workers:** embed markers such as `fixtureRunId` and `fixtureTestId` in JSON so cleanup can verify **the actual document at that key** was created by this fixture—especially after ambiguous timeouts, retries, or routing-bug tests.

Example fixture JSON:

```json
{
  "type": "Order",
  "tenantId": "it-tenant-ci81b",
  "status": "NEW",
  "fixtureRunId": "ci81b",
  "fixtureTestId": "save-order"
}
```

These markers are **fixture metadata**. In real products, do not pollute production domain schemas solely for test cleanup when a test-only document type/collection or dedicated fixture mapping works instead. Schema/migration compatibility tests must keep JSON identical to production where required, managing ownership via **test-only key prefixes and reliable manifests** rather than altering real payloads.

### Guarding Against Wrongful Deletion After Write Timeouts

Register the **planned key before mutating**. If a request times out after the server persisted it without the client knowing, teardown still has the key to inspect. However, cleanup must **GET and verify the marker** before deleting; if a collision occurred with a document belonging to another owner, never delete it.

## 7. Spring Data Entity Example for Test-Only Fixtures

```java
package example.shop.testfixture;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class TestOrderDocument {

    @Id
    private String id;

    private String tenantId;
    private String fixtureRunId;
    private String status;

    @Version
    private long version;

    public TestOrderDocument() {}

    public TestOrderDocument(
            String id,
            String tenantId,
            String fixtureRunId,
            String status) {

        this.id = id;
        this.tenantId = tenantId;
        this.fixtureRunId = fixtureRunId;
        this.status = status;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getFixtureRunId() { return fixtureRunId; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }
    public long getVersion() { return version; }
}
```

This class is a **dedicated fixture entity**, not intended to replace production `OrderDocument`. For strict production mapping tests, use the production entity with a test-only key prefix/manifest; if `fixtureRunId` is disallowed by production schemas, do not inject it into JSON.

Test repository:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface TestOrderRepository
        extends ReactiveCouchbaseRepository<TestOrderDocument, String> {
}
```

**Note:** the entity declares `@Scope` and `@Collection`, while the bucket is chosen by Spring Data's client factory/Template. Integration tests must read `shop_test.commerce.orders` independently via the SDK to confirm routing.

## 8. Testcontainers Does Not Replace Isolation Between Test Methods

With Testcontainers:

- A `static @Container` typically lives for the whole **test class**, so test methods within the class **share the same database**.
- A suite-wide shared container can even be shared across test classes.
- Containers may be reused across runs if reusable containers are enabled, increasing leftover-data risks.
- `@TestInstance(PER_METHOD)` creates a fresh JUnit class instance per method, **not** a fresh Couchbase Server.
- `@DirtiesContext` refreshes the Spring `ApplicationContext`, **not** calling Couchbase remove or `DROP`.
- Stopping the container after the suite destroys the environment, yet never stops test A from seeing test B's fixtures **while both are running**.

### Testcontainers Skeleton

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest(properties =
    "spring.data.couchbase.bucket-name=shop_test")
@Testcontainers
class OrderIsolationIT {

    @Container
    @ServiceConnection
    static CouchbaseContainer couchbase =
        new CouchbaseContainer(
            DockerImageName.parse(
                System.getProperty("it.couchbase.image")
            )
        ).withBucket(new BucketDefinition("shop_test"));

    @Test
    void repositorySmoke() {
        // Requires provisioned scope/collection and fixtures.
    }
}
```

Example targets **Testcontainers 2.x**; packages/artifacts in Testcontainers 1.x may differ. CI must supply `it.couchbase.image` as an approved image tag/digest. `withBucket(...)` does not provision scopes, collections, or Query Indexes by default. Provisioning setup must run strictly against test-only environments, never accidentally against production servers.

## 9. Fixture Lifecycle: Plan Before, Clean Up After, Verify Again

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant L as Fixture ledger
    participant R as Spring Data / SDK
    participant C as Couchbase
    T->>L: plan test key + expected owner
    T->>R: INSERT / save fixture
    R->>C: Mutation
    C-->>R: Success or ambiguous timeout
    T->>R: Execute assertions + StepVerifier
    T->>L: teardown in @AfterEach
    L->>C: GET planned key at exact keyspace
    C-->>L: JSON + CAS or NotFound
    L->>L: Compare owner marker
    L->>C: REMOVE only owned document, with CAS
    C-->>L: Success / conflict / error
    L-->>T: cleanup report; fail if unsafe/incomplete
```

Keep steps in strict order:

1. Initialize `runId`/`testId` and the keyspace allowlist.
2. **Plan** keys before creating write publishers.
3. Use insert-only when fixtures require exclusive key ownership; never upsert over pre-existing keys.
4. Wait for reactive operations to complete or cancel, and verify state.
5. In teardown, re-read keys via the SDK at the **exact keyspace**.
6. Verify `fixtureRunId`/owner markers match.
7. Delete with `remove(id, removeOptions().cas(read.cas()))` to catch concurrent interference.
8. Classify NotFound, CAS conflict, authorization, and timeouts separately.
9. Confirm zero test-owned keys remain, reporting cleanup errors rather than swallowing exceptions.

## 10. Example Ledger Recording Exact Keys to Clean Up

A test-suite helper can track owned resources:

```java
package example.shop.testfixture;

import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

public final class FixtureLedger {

    public record TestKey(
        String scope,
        String collection,
        String id
    ) {}

    private final String runId = UUID.randomUUID().toString();
    private final Set<TestKey> planned =
        ConcurrentHashMap.newKeySet();

    public String runId() { return runId; }

    public String newId(String kind) {
        return "it::" + runId + "::" + kind +
            "::" + UUID.randomUUID();
    }

    public void plan(String scope,
                     String collection,
                     String id) {

        if (!Set.of("commerce.orders",
                    "operations.outbox_events")
                .contains(scope + "." + collection)) {
            throw new IllegalArgumentException(
                "Unapproved test collection"
            );
        }

        if (!id.startsWith("it::" + runId + "::")) {
            throw new IllegalArgumentException(
                "ID not owned by this run"
            );
        }

        planned.add(new TestKey(scope, collection, id));
    }

    public Set<TestKey> plannedKeys() {
        return Set.copyOf(planned);
    }
}
```

Here `runId` is scoped per helper instance; you can add `testId` for tracing and parallel runs. This lesson uses `runId` per test-method scope to prevent tests from sharing an uncontrolled static registry.

**Important limitation:** an in-memory ledger disappears if the process crashes. Thus, in CI using persistent test clusters, pair it with run manifests/TTL fallbacks and a **guarded janitor** covered below—never claim `@AfterEach` runs on every crash type.

## 11. SDK Cleanup with Owner Markers and CAS

This cleanup routine runs **against the caller-supplied test bucket `shop_test`**:

```java
package example.shop.testfixture;

import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;

import java.util.ArrayList;
import java.util.List;

import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

public final class FixtureCleanup {

    public static void removeOwned(
            Bucket testBucket, FixtureLedger ledger) {

        List<RuntimeException> problems = new ArrayList<>();

        for (var key : ledger.plannedKeys()) {
            Collection collection = testBucket
                .scope(key.scope())
                .collection(key.collection());

            try {
                GetResult current = collection.get(key.id());

                String owner = current.contentAsObject()
                    .getString("fixtureRunId");

                if (!ledger.runId().equals(owner)) {
                    problems.add(new IllegalStateException(
                        "Refusing to delete unowned key " +
                        key.id()
                    ));
                    continue;
                }

                collection.remove(
                    key.id(),
                    removeOptions().cas(current.cas())
                );

            } catch (DocumentNotFoundException absent) {
                // No key left to clean: normally safe.
            } catch (CasMismatchException conflict) {
                // Another writer just modified the document:
                // NEVER retry blindly with unconditional remove(id).
                problems.add(conflict);
            } catch (RuntimeException unexpected) {
                // RBAC, timeout, serialization, server unavailable...
                problems.add(unexpected);
            }
        }

        if (!problems.isEmpty()) {
            AssertionError error = new AssertionError(
                "Fixture cleanup incomplete: " +
                problems.size() + " error(s)"
            );

            problems.forEach(error::addSuppressed);
            throw error;
        }
    }

    private FixtureCleanup() {}
}
```

**Important constraints of this example:**

- `testBucket` must come from a **test-only cluster**; this routine never accepts arbitrary bucket names from user requests.
- Only keys that were `plan(...)`ned and carry the exact `fixtureRunId` are deleted.
- `DocumentNotFoundException` is treated as idempotent cleanup when the key is genuinely absent.
- `CasMismatchException` signals **concurrent interference** or a fresh mutation; fail teardown to investigate.
- Timeouts or permission errors are never swallowed; they can hide **ambiguous results**.
- This is a test-code helper, never a production cleanup tool.
- If a test intentionally omits the marker to test mapping, this routine refuses deletion; place that test in a dedicated bucket/collection or track ownership via an alternate manifest rather than disabling owner checks suite-wide.

### Why Not Always Delete Directly with remove(id)?

If two tests collide on an ID, bare `remove(id)` can delete a document the second test just wrote. Doing GET → owner check → CAS REMOVE lowers that risk, and reporting conflicts exposes weak isolation design. **CAS does not replace ownership checks**: someone else's document also has a valid CAS.

## 12. Wiring the Ledger into JUnit @AfterEach

JUnit Jupiter normally creates a **new instance per test method** under default lifecycle rules. Keep a dedicated `FixtureLedger` per method and clean up in `@AfterEach`:

```java
import com.couchbase.client.java.Cluster;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import reactor.test.StepVerifier;

import java.time.Duration;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class OrderFixtureIT {

    private final FixtureLedger ledger =
        new FixtureLedger();

    @Autowired TestOrderRepository orders;

    // SDK Cluster pointing to TEST ENV, never production.
    @Autowired Cluster testCluster;

    @AfterEach
    void tearDown() {
        FixtureCleanup.removeOwned(
            testCluster.bucket("shop_test"),
            ledger
        );
    }

    @Test
    void savesOnlyOwnOrder() {
        String id = ledger.newId("order");
        ledger.plan("commerce", "orders", id);

        TestOrderDocument candidate =
            new TestOrderDocument(
                id,
                "it-tenant-" + ledger.runId(),
                ledger.runId(),
                "NEW"
            );

        StepVerifier.create(orders.save(candidate))
            .assertNext(saved -> {
                assertEquals(id, saved.getId());
                assertEquals(
                    ledger.runId(),
                    saved.getFixtureRunId()
                );
            })
            .expectComplete()
            .verify(Duration.ofSeconds(10));
    }
}
```

This is an **integration test skeleton**, requiring a provisioned test database, scanned repositories, and a `Cluster` wired to test connection details. If the runtime account lacks delete permissions, configure a **dedicated fixture-cleanup `Cluster`** scoped solely to the test bucket—never elevate production service privileges.

If using `@TestInstance(PER_CLASS)` or a shared ledger, multiple test methods could collide in one registry. Give each invocation its own ledger managed via JUnit extensions/`TestInfo`, or stick to per-method lifecycles. `@DirtiesContext` never removes Couchbase documents.

### Planning Before Writing and Key Collision Risk

Planning keys before mutations catches **ambiguous timeouts**: the server may have written even if the client never received the ack. However, if a key collides with someone else's document and the write is an upsert, their document could be overwritten before teardown. Hence **use insert-only fixtures wherever possible**, unique UUID/`runId`s, and owner guards during cleanup.

## 13. @AfterEach, try/finally, and Failure Visibility

JUnit runs `@AfterEach` even when assertions fail; `finally` helps when resources are created outside JUnit's method lifecycle:

```java
String id = ledger.newId("order");
ledger.plan("commerce", "orders", id);

try {
    createFixtureAndVerify(id, ledger.runId());
} finally {
    FixtureCleanup.removeOwned(
        testCluster.bucket("shop_test"),
        ledger
    );
}
```

This fragment relies on the helper above. **Never** use both `finally` and `@AfterEach` to clean up the exact same resource unintentionally. With idempotent routines, NotFound may be acceptable; with external or schema resources, double-teardown can mask bugs.

When both the test and cleanup fail, **surface both failures**. Never `catch (Exception ignored)` or merely log and pretend cleanup succeeded. Test reports should expose teardown failures; helpers can attach them as suppressed exceptions so nothing is lost.

**Note:** if the process is killed, CI power-cycles, or Docker dies, `@AfterEach`/`finally` are not guaranteed to run; keep expiry safety nets and guarded janitors for persistent test environments.

## 14. Reactive Lifecycle: Never Clean Up Before Subscriptions Complete

Wrong:

```java
Mono<TestOrderDocument> write = orders.save(candidate);

write.subscribe(); // Does not wait for outcome and easily loses errors.
FixtureCleanup.removeOwned(testBucket, ledger);
```

Cleanup can observe NotFound and exit while the async write applies afterward—leaving an orphan.

Right:

```java
StepVerifier.create(orders.save(candidate))
    .assertNext(saved ->
        assertEquals(
            ledger.runId(),
            saved.getFixtureRunId()
        )
    )
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));

// Clean up on the test thread only after the terminal signal.
FixtureCleanup.removeOwned(testBucket, ledger);
```

In JUnit, `@AfterEach` can run cleanup after `StepVerifier`. If a write times out or cancels, outcomes can be ambiguous; read back by planned ID and owner marker to reconcile. Wait a bounded time or quiesce workers so an in-flight write doesn't recreate documents **after** initial cleanup.

### Cancellation Is Not Rollback

`StepVerifier.thenCancel()` confirms the subscriber canceled, **not** that an already-dispatched Couchbase KV mutation rolled back. Cancellation tests need isolated keys and deadline-bounded post-cancel polling/reconciliation rather than assuming cancel equals no write.

## 15. Reactor usingWhen and Cleanup Callbacks

Reactor provides `Mono.usingWhen` to bind resource cleanup to completion/error/cancel:

```java
Mono<String> result = Mono.usingWhen(
    Mono.just("fixture"),
    resource -> Mono.just(resource.toUpperCase()),
    resource -> Mono.empty()
);

StepVerifier.create(result)
    .expectNext("FIXTURE")
    .verifyComplete();
```

This is a **pure Reactor** test touching no Couchbase. When using `usingWhen` for DB fixtures, the cleanup publisher must receive full identity/keyspace/CAS and **never swallow errors** via `onErrorResume(err -> Mono.empty())`. It also cannot clean up after process crashes or SDK writes committing post-cancellation. Ledger + JUnit teardown is usually easier to audit for multi-document tests.

## 16. Cleaning Up Workflows with Multiple Documents and Side Effects

A single business command can create:

```text
shop_test.commerce.orders          it::runA::order::123
shop_test.operations.outbox_events it::runA::event::456
shop_test.views.order_projection   it::runA::projection::789
```

Cleaning up only the order leaves a `PENDING` outbox event that an async dispatcher might push to a fake broker after the test finishes. Therefore:

1. Plan **order, outbox, and projection/inbox keys** before the transaction.
2. Use deterministic `eventId`/`commandId` tied to the run/test.
3. Stop/quiesce dispatchers or consumers before teardown when background writers exist.
4. Clean dependent resources first or use a cleanup transaction if active observers require invariants.
5. Verify every collection with the SDK oracle.
6. Clean test broker messages/subscriptions or use test-specific consumer groups.
7. Never publish events to production topics from integration tests.

Extend the ledger's allowlist when a test legitimately writes to `views.order_projection`; **never disable the allowlist** bucket-wide.

### Transactions and Cleanup

An order+outbox transaction guarantees SDK commit/rollback semantics when using the right API. Post-transaction cleanup can remove individual documents once no workers are running and resources are strictly test-owned; where concurrent observers demand atomic cleanup, use a proper cleanup transaction. On `TransactionCommitAmbiguousException`, reconcile rather than assuming rollback.

## 17. Background Workers and Schedulers Can Still Write After a Test

Commonly overlooked sources of post-test writes:

- Outbox dispatchers polling `PENDING` events on a schedule.
- Async `@EventListener` launching detached publishers.
- DCP/CDC consumers updating projections.
- Retry queues re-running commands after backoff.
- TTL jobs or migration workers mutating state.
- Manually called `.subscribe()` publishers untracked by tests.

Even after a test method receives `onComplete`, **those sources can still be active**.

| Strategy | Best When | Trade-off |
| --- | --- | --- |
| Disable dispatchers via test profile | Testing pure repositories/Templates | Does not test the real event pipeline. |
| Dedicated test topics/consumer groups | Integration-testing events | Requires broker/inbox cleanup. |
| Fake clock/broker/scheduler | Testing service behavior | Does not prove real external providers. |
| Poll projections to expected state | Testing eventual consistency | Needs deadlines and diagnostics. |
| Exclusive cluster, non-parallel | Complex failover/transaction tests | Resource-heavy, lowers CI throughput. |

Never fall back to production endpoints/credentials merely because a local config lacks a test profile.

## 18. Isolating SQL++ and Repository Queries

A repository method:

```java
Flux<TestOrderDocument> findByStatus(String status);
```

can return rows from multiple tests that share `status=NEW`. If a test asserts exactly two rows, it will flake or false-pass when concurrent tests share data.

Prefer filtering by unique tenant/run:

```java
Flux<TestOrderDocument> findByTenantIdAndStatus(
    String tenantId,
    String status
);
```

Example:

```java
String tenant = "it-tenant-" + ledger.runId();

StepVerifier.create(
        orders.findByTenantIdAndStatus(
            tenant, "NEW"
        ).collectList()
    )
    .assertNext(rows -> {
        assertEquals(2, rows.size());
        assertTrue(rows.stream().allMatch(
            r -> tenant.equals(r.getTenantId())
        ));
    })
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(20));
```

This fragment requires 2 seeded documents, a Query Index, and Query privileges. Without `ORDER BY`, compare **ID sets** rather than asserting arbitrary ordering. Never call `findAll()` to assert total collection row counts unless the collection is truly exclusive.

## 19. Index Consistency Differs from Ground-Truth Data

After KV mutations, SDK `collection.get(id)` in the exact collection is the authoritative oracle for a single key. SQL++ finders using secondary indexes can temporarily miss newly inserted or deleted documents due to index lag.

If a SQL++ query misses a row:

- Does the key genuinely exist via KV?
- Are bucket/scope/collection aligned?
- Does the query filter by tenant/owner/type discriminator?
- Is the index ONLINE?
- Does query scan consistency match the test requirement?

With supporting Spring Data Couchbase fluent query APIs:

```java
import com.couchbase.client.java.query.QueryScanConsistency;

var results = reactiveTemplate
    .findByQuery(TestOrderDocument.class)
    .consistentWith(QueryScanConsistency.REQUEST_PLUS)
    .matching(
        org.springframework.data.couchbase.core.query.Query.query(
            org.springframework.data.couchbase.core.query.QueryCriteria
                .where("tenantId").is(tenant)
        )
    )
    .all();
```

`REQUEST_PLUS` waits for the index to meet the requested consistency level, potentially adding latency. It does not fix missing `query_select` roles, create missing indexes, or replace a raw KV oracle for a single key. **After cleanup, stale SQL++ queries under weak consistency can still return deleted rows; check KV in the exact keyspace before concluding cleanup failed.**

## 20. Key-Scoped SQL++ DELETE with an Owner Guard

Couchbase SQL++ supports `DELETE FROM ... USE KEYS ... WHERE ... RETURNING`. Using the ledger's key list:

```sql
DELETE FROM `shop_test`.`commerce`.`orders` AS o
USE KEYS $ownedKeys
WHERE o.fixtureRunId = $runId
RETURNING META(o).id AS deletedId;
```

- `$ownedKeys`: contains only IDs from this test's ledger.
- `$runId`: the owner marker written when seeding the fixture.
- `shop_test.commerce.orders`: fixed/allowlisted keyspace; never interpolated from request input.
- With `RETURNING`, SQL++ roles may need both Query Delete and Query Select.

Avoid:

```sql
-- NEVER run: wipes every document in a shared test collection!
DELETE FROM `shop_test`.`commerce`.`orders`;

-- NOT narrow enough for cleanup:
DELETE FROM `shop_test`.`commerce`.`orders`
WHERE status = "NEW";
```

SQL++ works well for batch cleanup of test-owned keys given proper permissions and guards, yet KV `GET + CAS REMOVE` is simpler for per-key control and avoids Query Service/index dependencies. If DML fails mid-way or returns uncertain results, reconcile every key by owner; never treat a single DML statement as a multi-document transaction unless explicitly wrapped in one.

## 21. CAS in Teardown: Expose Cross-Contamination Instead of Hiding It

Suppose Test A creates key K with CAS=X, and Test B (due to a routing bug) updates K to CAS=Y. If A's cleanup calls unconditional `remove(K)`, it erases B's modification—hiding evidence of cross-contamination.

With owner markers and CAS:

1. A reads K from the exact test collection.
2. If `fixtureRunId != runId(A)`, **refuse deletion** and report an ownership violation.
3. If the marker still says A while another writer modified it between GET and REMOVE, CAS mismatch → report concurrent interference.
4. Delete only when both marker and CAS match.
5. Re-read the key (or check result and SDK oracle) to verify absence where strict verification is required.

A CAS mismatch alone does not prove which writer was legitimate. **Never retry cleanup infinitely** or drop CAS checks just “to make it clean”. Quiesce writers and inspect owner and domain state before deciding whether a bounded retry makes sense.

### CAS Is Not a Revision Number

`@Version` in Spring Data Couchbase binds to Couchbase Server CAS metadata. Never assume an update increments `version` by 1. Any teardown check relying on `version + 1` or treating CAS order like timestamps is invalid.

## 22. TTL as a Safety Net, Not the Primary Cleanup Strategy

Couchbase supports expiry/TTL. Direct SDK fixtures can set:

```java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

collection.insert(
    id,
    JsonObject.create()
        .put("fixtureRunId", ledger.runId())
        .put("status", "NEW"),
    insertOptions().expiry(Duration.ofHours(2))
);
```

This is a test fragment; the SDK `collection` must point to the right test collection. For Spring Data entities, check TTL annotations/Template APIs for your version rather than assuming every `save` preserves original expiry.

**TTL is only a backup lifetime limit in case tests crash:**

- It does not replace `@AfterEach`, because during those 2 hours other tests could still observe the fixture.
- Never set TTL so short that documents expire mid-test between assertions.
- Once logically expired on the server, the SDK can return NotFound **before physical purge finishes**.
- Bucket/collection `maxTTL` can shorten actual expiry below expectations.
- `replace`/`upsert`/`mutateIn` carry `preserveExpiry` options; omitting them can inadvertently reset or clear expiry.
- Advancing `StepVerifier.withVirtualTime` never advances Couchbase Server's TTL clock.

For **testing TTL behavior**, use a dedicated collection/test with short expiry and deadline polling instead of `Thread.sleep(1000)` expecting millisecond-exact purges.

## 23. @Transactional Rollback Does Not Replace Cleanup Automatically

Pattern:

```java
@Test
@Transactional
void testAndRollback() {
    // ...
}
```

can trick you into thinking tests leave zero data behind. However, in Spring Data Couchbase:

- You must wire the right `CouchbaseTransactionManager` or reactive operator/SDK transactions for your version.
- Only operations genuinely enlisted in the transaction roll back.
- Direct SDK writes outside the transaction or Query DML outside that context **are not rolled back** by the test annotation.
- `@BeforeAll` fixtures seeded outside the transaction do not vanish when a test method rolls back.
- Events, HTTP calls, or emails emitted outside the DB have no shared rollback mechanism.
- Spring's default transaction manager may not target Couchbase when multiple databases exist.
- Ambiguous SDK commits require reconciliation rather than treating exceptions as guaranteed rollbacks.

For Couchbase transactions, Spring Data Couchbase docs note that entities require `@Version Long` for CAS on supported releases and specific operations participate in transactions. Test commit, rollback, failed attempts, and raw server state explicitly.

**Practical takeaway:** use transaction rollback to verify transactional semantics, while keeping **ledgers + scoped cleanup** for multi-path fixtures and workflows.

## 24. Least Privilege and Environment Guards

Reliable cleanup should never run as cluster-wide Couchbase Full Administrator just to delete a few keys:

| Identity | Permissions |
| --- | --- |
| App-under-test | Runtime CRUD/Query scoped to the test keyspace. |
| Setup/provisioner | Create buckets, scopes, collections, indexes, and test users. |
| Fixture cleanup | KV read/remove strictly within **allowlisted test collections**. |
| Oracle client | Read-only KV/query in the inspected collection. |
| CI janitor | Deletes only expired/owner-verified fixtures in test environments. |

Limit **blast radius** across multiple layers:

1. Dedicated test connection strings and secrets.
2. Hardcoded bucket allowlist: `shop_test`, never populated from HTTP requests.
3. Cleanup SDK `Cluster` lacks permissions on any production bucket.
4. Scopes/collections checked against the ledger's allowlist.
5. Delete only planned IDs carrying valid owner markers.
6. Use CAS to detect concurrent mutations.
7. Never log credentials/secrets or relax permissions as a quick fix for failing tests.

Never check only that a bucket name ends with `_test` and assume it cannot be production. Verify endpoint/environment identity and dedicated secret scopes.

## 25. Cleaning Up Scopes, Collections, and Indexes: Only When Exclusively Owned

Some tests create new schema resources to test routing, Query Indexes, or RBAC. In those cases:

- Use unique names per run ID: `ci_run_abcd`, `orders_ci_abcd`.
- Use a test-only bucket and the setup identity.
- Keep a suite-level manifest recording which suite created each resource.
- Stop publishers/workers using the resource before dropping it.
- Drop **only resources created by that suite**, never the shared `orders` collection.
- Never run `DROP INDEX` if another test class relies on that index.
- Wait for indexes online when tests use Query Service; handle index build/failures within bounded timeouts.
- Never drop a scope while another test's collections remain inside it.

**Never** create and drop buckets inside `@BeforeEach/@AfterEach` per test method just for easy isolation. Creating schema resources needs broad privileges, slows CI, and introduces race conditions.

### Who May Drop an Entire Test Bucket?

Only provisioning/CI teardown when the job **exclusively owns** the bucket, no other tests or services use it, and the endpoint/role is verified. On a shared QA cluster, `DROP BUCKET shop_test` is not “scoped cleanup”.

## 26. Modifying an Existing Document Requires Restore, Not Delete

If a test modifies a pre-existing document, the test **does not acquire ownership to delete it**. Distinguish:

- **Created fixture**: freshly created by the test; safe to remove after owner verification.
- **Borrowed fixture**: baseline document created by the suite and read by multiple tests.
- **External data**: documents owned by other systems; never mutated or deleted by tests.

Options:

1. **Preferred:** clone the baseline into a unique key in the test collection.
2. **Next best:** seed a dedicated dataset for the test suite.
3. **Only when exclusive:** snapshot the before-image and CAS-restore after the test.
4. **Never do:** update a shared document and call `remove(id)` to erase traces.

### Restoring with CAS

```text
GET original JSON + CAS=X
UPDATE selected fields with CAS=X
assert business behavior
GET current JSON + current CAS=Y
RESTORE original JSON with CAS=Y
verify original JSON and test-owned state
```

If another writer modified it between get and restore, a CAS mismatch demands investigation. Never force-upsert the original payload over someone else's update. If exclusivity cannot be guaranteed, avoid testing on shared documents altogether.

## 27. Parallel Tests: Independent Execution Is an Invariant

When JUnit/Gradle executes in parallel, assume:

- Two tests initialize contexts and query the same collection concurrently.
- Query Indexes lag behind KV writes.
- Background workers execute between assertions and teardown.
- Test A may fail while Test B is mid-flight.
- Test A's teardown may run while Test B is reading.
- Testcontainers may be shared across multiple classes or CI shards.

A clean structure:

```text
CI run UUID
  |-- class A
  |     |-- method A1: own test IDs + own tenant
  |     |-- method A2: distinct IDs + distinct tenant
  |-- class B
        |-- method B1: distinct IDs + distinct tenant
```

Never use `static String currentTenant` or a mutable singleton registry in parallel suites. `ThreadLocal` can also drop context in Reactor; use per-method test instances, explicit fixture objects, and Reactor Context for principals.

### When Must Parallelism Be Disabled?

Disable parallelism for tests **intentionally mutating shared infrastructure**:

- `CREATE`/`DROP INDEX` on a shared collection.
- Changing RBAC roles/credentials on a shared account.
- Modifying collection-level `maxTTL`.
- Testing failover, rebalance, or cluster service shutdowns.
- Mutating global schemas/type aliases or fixtures with unchangeable keys.

These are **test-infrastructure lock / isolated-suite requirements**, not an excuse to serialize the entire test suite. Use JUnit resource locks or CI job exclusivity matching the affected resource scope.

## 28. Explicitly Testing Non-Cross-Contamination

Create **two independent fixtures** A and B in the same collection with distinct `runId`/tenants:

```text
A: id=it::runA::order::a1
   fixtureRunId=runA
   tenantId=it-tenant-runA

B: id=it::runB::order::b1
   fixtureRunId=runB
   tenantId=it-tenant-runB
```

Tests should prove:

1. Query A by tenant/run marker returns only A's IDs.
2. Query B returns only B's IDs.
3. Cleaning up ledger A removes only key A.
4. After cleaning A, raw SDK GET of key B still succeeds with unchanged CAS and body.
5. After cleaning B, neither exists.
6. No broad SQL++ query or global cleanup affects B.

### Intentional Negative Owner-Guard Test

In an integration-test-only environment, attempt adding key B as a cleanup candidate in ledger A. The owner guard must **reject** that key and leave B intact. This catches regressions if anyone simplifies `GET + owner + CAS` down to bare `remove(id)`.

## 29. Failure-Injection and Recovery Testing

| Failure | Risk | Expected Test Behavior |
| --- | --- | --- |
| Test assertion fails after insert | Fixture left behind | `@AfterEach` still cleans up; reports any cleanup errors. |
| Write times out after server commit | Registry thinks write failed and forgets key | Planned ledger + owner GET finds and cleans it. |
| Delete times out ambiguously | Unknown whether key remains | SDK readback by key; bounded retry/reconcile. |
| CAS conflict during cleanup | Concurrent writer active | Never force remove; fail closed. |
| Key exists with different marker | Collision or routing bug | Refuse deletion; preserve data and raise error. |
| Server goes down during cleanup | Orphaned fixture | Teardown fails; janitor/TTL handles later. |
| JUnit process killed | `@AfterEach` never runs | Orphan manifest/TTL/janitor. |
| SQL++ index lags behind | Query shows stale data | KV oracle + appropriate query consistency. |
| Background consumer updates projection post-delete | Data reappears | Quiesce consumer prior to cleanup. |
| Test A cleans up while B queries | B fails or sees wrong rows | Unique IDs/tenants, zero broad deletes. |
| Wrong bucket/scope/collection | Cleanup touches foreign data | Allowlists + scoped credentials + raw SDK oracle. |
| Cleanup lacks permissions | Data leaks even though assertions pass | Fail teardown; never swallow exceptions. |
| TTL fires mid-test | Fixture vanishes prematurely | Expiry longer than test runtime, or dedicated TTL suite. |

## 30. Post-Crash Orphan Janitors Must “Fail Closed”

When a test cluster is long-lived and CI jobs can be killed, run a janitor **strictly** for test data.

Minimum rules:

1. Run only against **dedicated test environments** with a bucket allowlist.
2. Read a manifest of `runId`s **explicitly marked finished or lease-expired**.
3. Locate candidate keys via the **manifest/known prefixes**, never scanning and wiping arbitrary data.
4. Verify `fixtureRunId`, test owner, and age against raw documents.
5. Before deleting, confirm no active CI run/worker still holds the lease.
6. Delete via KV `GET → owner → CAS conditional remove`, or guarded batches.
7. Log summary counts (deleted, skipped, mismatched, timed out) without secrets.
8. Quarantine/alert for investigation on invalid owner markers or non-allowlisted resources.
9. Require approval/manual review for schema-level resources (scopes/collections/indexes) lacking an exclusive manifest.

### Never Treat Bucket-Wide Prefix Scans as License to Delete

A prefix like `it::` is only a naming convention, not proof of ownership. When multiple CI jobs run concurrently, a janitor running `WHERE META().id LIKE "it::%"` deletes live fixtures. Require run leases/ages/manifests and per-key verification.

### TTL and Janitors Complement Each Other

TTL lets the server eventually expire temporary documents without guaranteeing instant physical purges; janitors clean up resources outside document TTL such as test accounts, indexes, or misconfigured-TTL data. Neither **replaces supervised per-test cleanup**.

## 31. Integration Test Proving Cleanup A Does Not Delete B

The following test demonstrates **two independent ledgers** sharing one test collection. Data is written directly via the SDK to focus on the cleanup contract:

```java
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FixtureIsolationContractIT {

    private final Bucket testBucket;

    FixtureIsolationContractIT(Bucket testBucket) {
        this.testBucket = testBucket;
    }

    @Test
    void cleaningRunALeavesRunBUntouched() {
        FixtureLedger a = new FixtureLedger();
        FixtureLedger b = new FixtureLedger();

        Collection orders = testBucket
            .scope("commerce")
            .collection("orders");

        String idA = a.newId("order");
        String idB = b.newId("order");

        a.plan("commerce", "orders", idA);
        b.plan("commerce", "orders", idB);

        try {
            orders.insert(idA, JsonObject.create()
                .put("fixtureRunId", a.runId())
                .put("status", "NEW"));

            orders.insert(idB, JsonObject.create()
                .put("fixtureRunId", b.runId())
                .put("status", "NEW"));

            long bCasBefore = orders.get(idB).cas();

            FixtureCleanup.removeOwned(testBucket, a);

            assertFalse(orders.exists(idA).exists());
            assertTrue(orders.exists(idB).exists());
            assertEquals(
                bCasBefore, orders.get(idB).cas()
            );
        } finally {
            // Even if assertions on A fail, B is still cleaned up.
            FixtureCleanup.removeOwned(testBucket, b);
        }
    }
}
```

This is a **test skeleton** requiring `Bucket testBucket` injected from a test-only `Cluster` via JUnit/Spring fixtures; constructor injection without a matching extension will not run standalone. The example proves B's existence and CAS remain intact after cleaning A. In real projects, adapt with `@SpringBootTest` and `@Autowired` or a custom test extension, provisioning scopes/collections beforehand.

To test a **negative owner mismatch**, inject key B into ledger A's planned list via a test helper or mock ledger, then assert cleanup rejects it and B remains intact. Never turn a “wrong owner” exception into a forced delete.

## 32. Asserting Cleanup Postconditions Per Key

When teardown reports success, the minimum postcondition is that test-owned keys are no longer reachable via KV:

```java
for (var planned : ledger.plannedKeys()) {
    boolean exists = testBucket
        .scope(planned.scope())
        .collection(planned.collection())
        .exists(planned.id())
        .exists();

    assertFalse(
        exists,
        "Leftover owned document: " + planned.id()
    );
}
```

Use this fragment **only after publishers/workers are quiescent**. SDK `exists(id)` in the right collection is the direct KV existence oracle. If a test also checks SQL++ indexes, run a query with appropriate consistency rather than mistaking index lag for a leftover KV document.

### When Cleanup Errors Yet the Document Disappeared Afterward

A `REMOVE` timeout can happen right after the server commits. **Reconcile**: run GET/EXISTS by key; if absent, record “absent after ambiguous cleanup” per policy; if present with matching owner, do a bounded retry; if owner differs, fail closed. Never treat every timeout as a permission error or guaranteed rollback.

## 33. How a Suite Can Be “False Green” Despite Broken Cleanup

Three commonly hidden failures:

1. **Swallowed cleanup exceptions:** test assertions pass while `@AfterEach` catches and ignores errors.
2. **Wrong keyspace in both save and cleanup:** both hit the same wrong collection, hiding that data went elsewhere.
3. **Query consistency confusion:** cleanup deleted via KV while weak-consistency SQL++ still sees the row, prompting someone to skip the assertion while the fixture ledger remains unverified.

Maintain two independent oracles:

- **Functional oracle:** repository/Template returns right data and behavior.
- **Storage oracle:** SDK raw GET/EXISTS at the expected `bucket.scope.collection`, matching owner and key.

Add a smoke assertion confirming the connection targets a **test-only environment**, not production. For negative tenant tests, assert forbidden resources **never changed CAS, status, or audit metadata**.

## 34. Runbook for Diagnosing Leftover Fixtures

When CI reports `Fixture cleanup incomplete`:

1. Extract `runId`, test method, bucket/scope/collection, and document ID from the test report.
2. Confirm the test actually connected to the right test cluster/credentials.
3. Read raw JSON via the test oracle and verify `fixtureRunId`/owner marker.
4. Classify the failure:
   - NotFound: key may already have been deleted or expired.
   - CAS mismatch: concurrent mutation occurred.
   - Owner mismatch: key is not owned by this test—**do not delete**.
   - Authentication/authorization: cleanup account lacks roles or has wrong secret.
   - Timeout: outcome may be ambiguous; reconcile.
   - Collection not found: resource was dropped out of scope.
5. Inspect logs/traces of background workers or in-flight publishers.
6. If ownership matches and the run finished, clean via the guarded janitor; never run collection-wide SQL++ DELETE.
7. Fix the root cause (shared static fixture ID, missing tenant filter, unawaited async subscribe, wrong Template routing) rather than adding sleeps.

### If Cleanup Unexpectedly Deletes Another Test's Fixtures

This is an **isolation bug**, not ordinary flakiness. Stop broad cleanups immediately, re-partition credentials/collections, add owner + CAS checks, and add an A/B regression test. Do not “fix” it by disabling all parallel tests without investigating the blast radius.

## 35. Data Isolation Test Matrix

| ID | Scenario | Outcome to Prove |
| --- | --- | --- |
| ISO01 | Generate unique fixture key | Never collides with other tests. |
| ISO02 | Plan key before write | Ambiguous timeouts still leave a candidate to reconcile. |
| ISO03 | Insert-only hits duplicate | Never overwrites pre-existing data. |
| ISO04 | Cleanup with matching owner | Deletes the exact test-owned key. |
| ISO05 | Cleanup with mismatched owner | Refuses deletion; foreign key untouched. |
| ISO06 | Cleanup on NotFound key | Idempotent; does not fail tests unreasonably. |
| ISO07 | CAS changes between GET and REMOVE | Detects conflict; never force-deletes. |
| ISO08 | Cleanup times out | Reports/reconciles; never swallows. |
| ISO09 | Test A and Test B run in parallel | A's cleanup leaves B's CAS and body intact. |
| ISO10 | SQL++ finder by tenant | Never reads another test's documents. |
| ISO11 | SQL++ index lag | KV oracle confirms ground-truth data. |
| ISO12 | Reactive save completes subscription | Cleanup never runs before terminal signal. |
| ISO13 | Cancel/timeout on reactive write | Reconciles ambiguous mutation outcomes. |
| ISO14 | Order + outbox workflow | Cleans up all dependent resources. |
| ISO15 | Background worker active | Quiesced or isolated consumer context. |
| ISO16 | Using `@DirtiesContext` | DB fixtures still cleaned up separately. |
| ISO17 | Transaction rollback test | No leftover external side effects. |
| ISO18 | TTL expiry | No cleanup false positives or false negatives. |
| ISO19 | CI process killed | Janitor/expiry reclaims orphans with owner guards. |
| ISO20 | Shared scope/index | Per-test teardown never drops shared schema resources. |
| ISO21 | Wrong bucket/collection | SDK oracle and allowlists catch misrouting. |
| ISO22 | Least-privilege app account | Test-only cleanup cannot touch production. |
| ISO23 | Modifying borrowed document | Exclusive restore/rollback without deleting baseline. |
| ISO24 | Test assertion fails + cleanup fails | Both failures reported. |

## 36. Code Review Checklist

- [ ] Tests use unique `runId`/`testId`, never a shared hardcoded document key.
- [ ] Fixtures run in a dedicated test environment/bucket with anti-production guards.
- [ ] Clear ownership boundaries exist per scope, collection, tenant, and key.
- [ ] When sharing a collection, every query includes proper tenant/run filters.
- [ ] Never call `repository.deleteAll()` or `DROP COLLECTION` in per-test teardown.
- [ ] Ledger records planned IDs **before** mutations run.
- [ ] Fixtures use insert-only wherever collision detection is needed.
- [ ] Owner markers/manifests suffice to reconcile ambiguous timeouts.
- [ ] SDK cleanup follows `GET → owner check → CAS remove`.
- [ ] CAS conflicts are never ignored or bypassed with unconditional deletes.
- [ ] `DocumentNotFound` is ignored only when matching cleanup semantics.
- [ ] Permission/timeout/missing-collection errors fail teardown or trigger reconciliation.
- [ ] Both test failures and cleanup failures are reported.
- [ ] Reactive writes are consumed by `StepVerifier`/transaction results before cleanup.
- [ ] No untracked fire-and-forget background mutations without lifecycle management.
- [ ] Cancellation is never assumed to equal rollback.
- [ ] Orders, outbox, inbox, projections, and external side effects are all tracked.
- [ ] Background workers/schedulers are stopped or isolated before teardown.
- [ ] Testcontainers static containers are understood to be shared across methods.
- [ ] `@DirtiesContext` is never mistaken for Couchbase cleanup.
- [ ] `@Transactional` rollback is expected only for operations genuinely inside transactions.
- [ ] TTL serves only as a safety net, not a replacement for explicit cleanup.
- [ ] Fixture TTL exceeds test runtime; TTL behavior has its own dedicated suite.
- [ ] Schema-level cleanup is performed strictly by an exclusive suite owner.
- [ ] Never drop indexes/scopes/collections shared by other tests.
- [ ] App-under-test identity differs from setup/cleanup identity when testing RBAC.
- [ ] Cleanup credentials hold zero production permissions.
- [ ] SDK oracles inspect the exact `bucket.scope.collection`.
- [ ] SQL++ queries manage indexes/consistency without mistaking index lag for failed cleanup.
- [ ] Parallel suites use independent ledgers, never static mutable IDs/tenants.
- [ ] CI janitors require run leases/manifests and owner checks rather than deleting every `it::` key.
- [ ] Regression tests verify Cleanup A does not delete B.
- [ ] Zero secrets/PII logged in fixture IDs or cleanup reports.
- [ ] Test fixtures are cleaned at the smallest key granularity rather than broad wipes.

## 37. Applied Questions

**Question 1.** Why is `repository.deleteAll()` dangerous in `@AfterEach`?

**Answer:** It can wipe an entire shared collection, including fixtures belonging to other tests or external data. Delete only IDs owned by the test.

**Question 2.** When using Testcontainers, are unique document IDs still needed?

**Answer:** Yes. One container can serve multiple test methods/classes concurrently; container-level isolation is not per-test isolation.

**Question 3.** Does `@DirtiesContext` delete Couchbase documents?

**Answer:** No. It refreshes the Spring context; server data requires separate cleanup.

**Question 4.** Why plan IDs before writing?

**Answer:** If a write times out after committing on the server, the client may not know it succeeded. Planned IDs let teardown read back and clean up safely.

**Question 5.** Could planning an ID before writing cause accidental deletion of an existing key?

**Answer:** Yes, if teardown deletes unconditionally. Use insert-only, unique `runId`s, and owner-marker + CAS guards before removing.

**Question 6.** What does `removeOptions().cas(...)` protect against?

**Answer:** Prevents removing a document mutated between GET and REMOVE. It does not prove test ownership—verify owner markers separately.

**Question 7.** Why should `findAll()` generally not be used to count fixtures in shared collections?

**Answer:** It can read documents from other tests; filter by run/tenant and exact keyspace.

**Question 8.** If a SQL++ finder misses a newly created document, is the write broken?

**Answer:** Not necessarily. Secondary indexes may lag behind KV; check raw KV, Query Indexes, and scan consistency.

**Question 9.** Does a two-hour TTL replace `@AfterEach`?

**Answer:** No. For two hours that fixture can still affect other tests; TTL is strictly a crash safety net.

**Question 10.** Is calling `.subscribe()` followed immediately by teardown safe in reactive tests?

**Answer:** No. The write may still be in flight; await terminal signals via `StepVerifier` or manage subscription/cancel/reconciliation explicitly.

**Question 11.** If a test modifies a pre-existing baseline document, should it delete it afterward?

**Answer:** No. The test does not own that document's creation. Clone a fixture or CAS-restore it in an exclusive environment.

**Question 12.** What should cleanup do when it encounters a CAS mismatch?

**Answer:** Report concurrent interference, stop/inspect writers and owners, and never force an unconditional delete.

**Question 13.** Why is cleaning up just the order insufficient when a service uses an outbox?

**Answer:** The outbox/dispatcher may still see a `PENDING` event and republish or build projections after teardown. Track all side effects.

**Question 14.** May a janitor delete every key prefixed with `it::`?

**Answer:** No. Active CI runs may still own keys; require manifests/leases, owner markers, and test-environment allowlists.

## 38. Suggested Practice Exercises

**Exercise A — Two independent test methods.** Both target `shop_test.commerce.orders`, using unique `runId`/tenants/keys. Run in parallel with `@AfterEach` cleanup; assert zero own keys remain and the sibling test is unaffected.

**Exercise B — Owner guard.** Create A and B with distinct IDs. Attempt to add B's key to ledger A. Cleanup must refuse, leaving B intact with unchanged CAS.

**Exercise C — Reactive cancellation.** Use `StepVerifier` to test a save with timeout/cancellation and inspect server state afterward without assuming cancel equals rollback. Planned-key cleanup must handle writes committing post-cancel.

**Exercise D — Query consistency.** Seed two orders with unique tenant/`runId`, query via derived method and Template `REQUEST_PLUS`, and compare ID sets. Clean up via KV, comparing KV state and post-catch-up SQL++.

**Exercise E — Multi-document workflow.** A transaction creates order + outbox. Record both IDs in the ledger, stop the dispatcher before teardown, remove only those two keys, and verify zero orphan pending events remain.

**Exercise F — CI crash.** Simulate a process dying without running teardown in a dedicated test environment. The janitor may delete only an expired-lease run with matching owner markers, leaving active runs untouched.

**Completion criteria:** the test suite enforces **test-level ownership**, **bounded cleanup**, **negative anti-cross-deletion tests**, **SDK server oracles**, logs sufficient to investigate leaks, and zero production privilege requirements.

## 39. Conclusion

Isolating test data in Spring Data Couchbase is more than picking random IDs or starting Testcontainers. Sound design enforces **strict ownership boundaries** across multiple layers: environment, bucket, scope/collection, tenant, document ID, markers, and CAS. Repositories, Templates, SQL++, direct SDK calls, reactive publishers, and transactions follow different write paths; every test-created resource must be tracked and cleaned up within its exact scope.

Safe cleanup follows **planned keys → raw GET → owner verification → CAS conditional REMOVE → verify**, never `deleteAll()` or `DROP COLLECTION` on shared resources. `@AfterEach` and `try/finally` handle test failures, while TTL and guarded janitors cover crashes under explicit ownership/lease rules. SQL++ Query Index lag must never be confused with KV state; reactive cancellation is not rollback; and transaction rollback does not automatically cover external side effects.

A test suite is trustworthy when **Test A cannot delete or misread Test B's data**, mutation outcomes are confirmed in the exact `bucket.scope.collection`, and teardown failures surface in CI instead of silently leaving debris behind.

## References

1. [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `remove`, `get`, `insert`, CAS optimistic concurrency, and expiry.
2. [Couchbase Java SDK — Collection API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/Collection.html): `remove(String)`, `remove(String, RemoveOptions)`, `get`, `exists` signatures.
3. [Couchbase Java SDK — RemoveOptions API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/RemoveOptions.html): `removeOptions().cas(long)`.
4. [Couchbase Server — DELETE SQL++](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/delete.html): `DELETE FROM`, `USE KEYS`, `WHERE`, `RETURNING`, and RBAC.
5. [Couchbase Server — Expiration](https://docs.couchbase.com/server/current/learn/data/expiration.html): TTL/`maxTTL` and expired document semantics.
6. [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): Repository KV/Query behavior and methods.
7. [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): fluent Template/ReactiveTemplate and keyspace routing.
8. [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): transactional operations, version/CAS requirements, and operators.
9. [Spring Data Couchbase — Entity Modeling](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Version`, ID, mapping, and auditing.
10. [Spring Boot — Testing with Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and test connection details.
11. [Testcontainers Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer`, bucket provisioning, and dependency modules.
12. [JUnit 5 — Test Instance Lifecycle](https://docs.junit.org/current/user-guide/#writing-tests-test-instance-lifecycle): per-method/per-class and parallel tests.
13. [JUnit 5 — Lifecycle Methods](https://docs.junit.org/current/user-guide/#writing-tests-definitions): `@BeforeEach`/`@AfterEach` and teardown execution.
14. [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, completion/cancel/error, and virtual-time limits.
15. [Project Reactor — Using Resources Reactively](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `usingWhen` and cleanup publisher semantics.
