# Testing Rollback, Auditing, Callbacks, and Concurrent Conflicts

This lesson belongs to the **Testing** chapter of the **SPRING_DATA_NEO4J** module. A Spring Data Neo4j application needs more than tests checking whether repositories save and load nodes properly. Subtle bugs often surface at transaction boundaries, when data must roll back after an exception, auditing must record accurate timestamps, callbacks transform entities before or after mapping, or multiple requests update the same node or relationship concurrently.

A thorough test suite must verify both the final state in the graph and how Spring Data Neo4j coordinates with the transaction manager and Neo4j Java Driver. Scenarios to verify include:

- A business flow spanning multiple write operations must roll back completely on error.
- Created/modified timestamps and auditor fields must be populated accurately.
- Callbacks must run at the right phase and mutate the object being persisted.
- Two operations using the same entity version must not silently overwrite each other's changes.
- Atomic Cypher operations, lock contention, and deadlocks must behave predictably.

## 1. Choosing the Right Test Type

Testing can be divided into three layers:

| Test Type | Scope | Appropriate Tools |
|---|---|---|
| Unit test | Domain rules, pure conversion functions, data processing without database access | JUnit, Mockito, or AssertJ |
| Integration test | Repositories, mapping, auditing, callbacks, Cypher, and real transactions | Spring Boot **@DataNeo4jTest** with Neo4j Testcontainers or Neo4j Test Harness |
| Concurrency/integration stress test | Version conflicts, lock contention, deadlocks, retries, and concurrent load | Real Neo4j or Testcontainers, multiple independent threads/sessions/transactions |

Do not mock repositories when the goal is to test rollback, auditing, or optimistic locking. Those behaviors depend on the transaction manager, mapping context, and real responses from Neo4j.

## 2. Using @DataNeo4jTest for Integration Tests

Spring Boot provides **@DataNeo4jTest** in `spring-boot-starter-test`. This test slice configures components required for SDN testing:

- Driver and connection infrastructure per test configuration.
- `Neo4jClient` and `Neo4jTemplate`.
- The corresponding imperative or reactive transaction manager.
- Discovered Neo4j repositories and entities.
- Spring TestContext for JUnit Jupiter.

**@DataNeo4jTest** does not automatically start a database. Tests must connect to Neo4j Testcontainers, Neo4j Test Harness, or a separately configured test database. Test Harness runs in-JVM and can be fast, though its performance/timing does not necessarily match production environments.

Example using Testcontainers:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.Neo4jContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DataNeo4jTest
class Neo4jSliceTest {

    @Container
    static final Neo4jContainer<?> neo4j =
        new Neo4jContainer<>("neo4j:5");

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add("spring.neo4j.authentication.password", neo4j::getAdminPassword);
    }

    @Autowired
    Neo4jClient neo4jClient;

    @Test
    void shouldConnectToNeo4j() {
        var result = neo4jClient.query("RETURN 1 AS value")
            .fetchAs(Long.class)
            .mappedBy((typeSystem, record) -> record.get("value").asLong())
            .one();

        assertThat(result).contains(1L);
    }
}
~~~

Choose a Neo4j image compatible with the Java Driver, Spring Boot, and SDN versions used by your application. Never use a production database for rollback or concurrency tests because tests create, modify, and delete real data.

**@DataNeo4jTest** is a test slice, so it does not automatically scan every service component in the application. When testing service transactions, import the service into the test context using **@Import(ServiceClass.class)** or use **@SpringBootTest** if the full application context is needed.

## 3. Default Transaction Behavior of @DataNeo4jTest

**@DataNeo4jTest** adds an implicit imperative transaction to each test method. By default, this transaction rolls back after the test finishes. That prevents data created in one test from lingering into the next test.

Example:

~~~java
@DataNeo4jTest
class NoteRepositoryTest {

    @Autowired
    NoteRepository noteRepository;

    @Test
    void shouldPersistNoteInsideTestTransaction() {
        noteRepository.save(new Note("note-1", "Graph basics"));

        assertThat(noteRepository.findById("note-1")).isPresent();
    }
}
~~~

After the test completes, Spring TestContext rolls back the test transaction. However, understand the exact limitations:

- Repository calls in the test typically join the open test transaction.
- If a service uses `REQUIRED` propagation, the service joins that test transaction instead of opening an independent transaction.
- Having the test end with a rollback does not prove that a service transaction rolled back properly at the moment an exception was thrown.
- The default test transaction is imperative. It does not automatically test reactive transactions.

When testing a service's real transaction boundary, disable the test-managed transaction with **@Transactional(propagation = Propagation.NOT_SUPPORTED)**. The Spring-proxied service method will then open and complete its own transaction.

## 4. Testing Rollback of a Multi-Operation Workflow

Suppose a business operation creates a `Note` node and then writes an `AuditMarker` node via Cypher. If the second operation or business logic throws an exception, both changes must roll back when they run inside the same Neo4j transaction.

Entity and repository:

~~~java
package com.example.graph.domain;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.annotation.Version;

@Node("Note")
public class Note {

    @Id
    private String id;

    private String title;

    @Version
    private Long version;

    public Note() {
    }

    public Note(String id, String title) {
        this.id = id;
        this.title = title;
    }

    public String getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public Long getVersion() {
        return version;
    }
}
~~~

~~~java
package com.example.graph.repository;

import com.example.graph.domain.Note;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface NoteRepository extends Neo4jRepository<Note, String> {
}
~~~

Service opening a transaction:

~~~java
package com.example.graph.service;

import com.example.graph.domain.Note;
import com.example.graph.repository.NoteRepository;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class NoteCommandService {

    private final NoteRepository noteRepository;
    private final Neo4jClient neo4jClient;

    public NoteCommandService(
            NoteRepository noteRepository,
            Neo4jClient neo4jClient) {
        this.noteRepository = noteRepository;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public void createThenFail(String id) {
        noteRepository.save(new Note(id, "Draft"));

        neo4jClient.query("""
                CREATE (:AuditMarker {id: $id, action: 'NOTE_CREATED'})
                """)
            .bind(id).to("id")
            .run();

        throw new IllegalStateException("Simulated failure");
    }
}
~~~

The repository and `Neo4jClient` must share the same Driver/transaction manager infrastructure so custom Cypher statements join the open transaction. Do not manually open an independent Driver session/transaction if you expect that operation to roll back alongside the repository.

The test must not run inside a test-managed transaction:

~~~java
import com.example.graph.repository.NoteRepository;
import com.example.graph.service.NoteCommandService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DataNeo4jTest
@Import(NoteCommandService.class)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class TransactionRollbackTest {

    @Autowired
    NoteCommandService noteCommandService;

    @Autowired
    NoteRepository noteRepository;

    @Autowired
    Neo4jClient neo4jClient;

    @Test
    void shouldRollbackAllWritesWhenServiceFails() {
        assertThatThrownBy(() -> noteCommandService.createThenFail("note-rollback"))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("Simulated failure");

        assertThat(noteRepository.findById("note-rollback")).isEmpty();

        var markerCount = neo4jClient.query("""
                MATCH (m:AuditMarker {id: $id})
                RETURN count(m) AS total
                """)
            .bind("note-rollback").to("id")
            .fetchAs(Long.class)
            .mappedBy((typeSystem, record) -> record.get("total").asLong())
            .one();

        assertThat(markerCount).contains(0L);
    }
}
~~~

This test confirms that both the node saved via the repository and the node created via `Neo4jClient` disappear after rollback. If only the repository were checked, an independent transaction accidentally opened by custom Driver code might still commit undetected.

## 5. Rollback Rules with Checked and Unchecked Exceptions

By default in Spring `@Transactional`, transactions roll back when a method throws a `RuntimeException` or `Error`. Checked exceptions do not trigger rollback automatically under default rules.

If business logic uses a checked exception to signal an error requiring rollback, declare it explicitly:

~~~java
public class ImportFailedException extends Exception {

    public ImportFailedException(String message) {
        super(message);
    }
}
~~~

~~~java
import org.springframework.transaction.annotation.Transactional;

@Transactional(rollbackFor = ImportFailedException.class)
public void importGraph() throws ImportFailedException {
    // write multiple nodes and relationships
    throw new ImportFailedException("Invalid graph data");
}
~~~

Do not catch and swallow an exception if you want the transaction to roll back. If you catch an exception to log or translate the error type, rethrow an appropriate exception or explicitly mark the transaction rollback-only when genuinely required.

A common testing mistake is catching an exception inside a `@Transactional` method and returning normally. When that happens, Spring may not receive an error signal to roll back as expected. Let the exception propagate through the transaction interceptor or mark rollback-only explicitly.

## 6. Distinguishing Database Rollback from In-Memory Object State

Rollback restores the graph in the database to its pre-transaction state. It does not automatically revert Java objects held in memory by the application.

For example, after `repository.save(note)`, the `note` object may already have updated ID, version, `@CreatedDate`, or `@LastModifiedDate` fields. If the transaction subsequently rolls back, those values on the object may still remain even though the node does not exist in Neo4j.

Therefore:

- After rollback, do not reuse the mutated object as though it reflects database state.
- To continue processing, reload the entity in a new transaction.
- In tests, verify state via repositories or new queries after the transaction finishes.
- Never use values on an object at the moment of an exception as proof that data was committed.

## 7. Testing Auditing with a Deterministic DateTimeProvider

Spring Data Neo4j auditing supports `@CreatedDate` and `@LastModifiedDate`. Enable `@EnableNeo4jAuditing` and supply a deterministic `DateTimeProvider` in tests.

Add audit fields to the entity:

~~~java
import java.time.Instant;

import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;

@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant lastModifiedAt;

public Instant getCreatedAt() {
    return createdAt;
}

public Instant getLastModifiedAt() {
    return lastModifiedAt;
}
~~~

The provider can use `AtomicReference<Instant>` so tests can control time explicitly:

~~~java
import java.time.Instant;
import java.time.temporal.TemporalAccessor;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.data.auditing.DateTimeProvider;

public class MutableDateTimeProvider implements DateTimeProvider {

    private final AtomicReference<Instant> current =
        new AtomicReference<>();

    public void setNow(Instant instant) {
        current.set(instant);
    }

    @Override
    public Optional<TemporalAccessor> getNow() {
        return Optional.<TemporalAccessor>of(current.get());
    }
}
~~~

Test configuration:

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@TestConfiguration(proxyBeanMethods = false)
@EnableNeo4jAuditing(
    dateTimeProviderRef = "testDateTimeProvider",
    modifyOnCreate = true
)
public class AuditingTestConfiguration {

    @Bean
    MutableDateTimeProvider testDateTimeProvider() {
        return new MutableDateTimeProvider();
    }
}
~~~

Test creating and then updating the same entity:

~~~java
import java.time.Instant;

import com.example.graph.domain.Note;
import com.example.graph.repository.NoteRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.context.annotation.Import;

import static org.assertj.core.api.Assertions.assertThat;

@DataNeo4jTest
@Import(AuditingTestConfiguration.class)
class NoteAuditingTest {

    @Autowired
    NoteRepository noteRepository;

    @Autowired
    MutableDateTimeProvider testDateTimeProvider;

    @Test
    void shouldKeepCreationTimeAndAdvanceModificationTime() {
        Instant createdAt = Instant.parse("2026-05-10T03:00:00Z");
        Instant modifiedAt = Instant.parse("2026-05-10T03:05:00Z");

        testDateTimeProvider.setNow(createdAt);
        Note saved = noteRepository.save(new Note("note-audit", "Draft"));

        assertThat(saved.getCreatedAt()).isEqualTo(createdAt);
        assertThat(saved.getLastModifiedAt()).isEqualTo(createdAt);

        testDateTimeProvider.setNow(modifiedAt);
        Note loaded = noteRepository.findById("note-audit").orElseThrow();
        loaded.setTitle("Published");
        Note updated = noteRepository.save(loaded);

        assertThat(updated.getCreatedAt()).isEqualTo(createdAt);
        assertThat(updated.getLastModifiedAt()).isEqualTo(modifiedAt);
    }
}
~~~

This test uses `modifyOnCreate = true`, so `@LastModifiedDate` is populated on the initial save. If configured with `modifyOnCreate = false`, adjust expectations for creation. Never use `Thread.sleep()` to wait for time to advance; a deterministic provider keeps tests fast and reliably repeatable.

If the entity uses `@CreatedBy` or `@LastModifiedBy`, configure an `AuditorAware<T>` to supply the principal. Tracking only creation/modification dates does not require an auditor provider.

## 8. Testing Auditing on Transaction Rollback

Auditing callbacks run before the entity is bound and written to the graph. If the transaction rolls back, audit properties written within the transaction also roll back along with the node.

A test can:

1. Set `DateTimeProvider` to a fixed timestamp.
2. Call a `@Transactional` service to save an entity with `@CreatedDate`.
3. Intentionally throw an unchecked exception after saving.
4. Confirm the repository cannot find the entity after rollback.
5. Never use the saved Java object as proof that the entity still exists.

Note: if a callback logs or calls an external system, that external action does not automatically roll back with Neo4j. Callbacks should focus on preparing the entity. For side effects that must occur only after commit, use events handled in the `AFTER_COMMIT` phase or a transactional outbox.

## 9. Testing BeforeBindCallback

`BeforeBindCallback<T>` is invoked before SDN converts the entity into a record to write to Neo4j. The callback may return the modified entity itself or a new instance.

Example normalizing the title before saving:

~~~java
import com.example.graph.domain.Note;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;

@TestConfiguration(proxyBeanMethods = false)
public class NoteCallbackConfiguration {

    @Bean
    BeforeBindCallback<Note> normalizeNoteTitle() {
        return note -> {
            note.setTitle(note.getTitle().trim());
            return note;
        };
    }
}
~~~

Testing the callback through the repository:

~~~java
import com.example.graph.domain.Note;
import com.example.graph.repository.NoteRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.context.annotation.Import;

import static org.assertj.core.api.Assertions.assertThat;

@DataNeo4jTest
@Import(NoteCallbackConfiguration.class)
class NoteCallbackTest {

    @Autowired
    NoteRepository noteRepository;

    @Test
    void shouldNormalizeTitleBeforeBinding() {
        noteRepository.save(new Note("note-callback", "  Graph model  "));

        Note loaded = noteRepository.findById("note-callback").orElseThrow();

        assertThat(loaded.getTitle()).isEqualTo("Graph model");
    }
}
~~~

The test reloads the entity from the database to confirm the normalized value was persisted, rather than only inspecting the input object mutated in memory by the callback.

Multiple `BeforeBindCallback` beans can coexist. If ordering matters, implement `Ordered` or use `@Order` to define execution order. Do not rely on arbitrary bean initialization order.

## 10. Testing AfterConvertCallback

`AfterConvertCallback<T>` runs after SDN reads a record and hydrates the entity along with its associations. The callback can adjust the instance returned for the remainder of the read operation.

Example adding a display label used only in the application:

~~~java
import com.example.graph.domain.Note;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.data.neo4j.core.mapping.callback.AfterConvertCallback;

@TestConfiguration(proxyBeanMethods = false)
public class NoteReadCallbackConfiguration {

    @Bean
    AfterConvertCallback<Note> addDisplayTitle() {
        return (note, entity, source) -> {
            note.setDisplayTitle("[loaded] " + note.getTitle());
            return note;
        };
    }
}
~~~

SDN has no separate `ReactiveAfterConvertCallback`; `AfterConvertCallback` can be used for both imperative and reactive flows.

The `displayTitle` field should be annotated with `@Transient` if you do not want it stored as a Neo4j property:

~~~java
import org.springframework.data.annotation.Transient;

@Transient
private String displayTitle;

public String getDisplayTitle() {
    return displayTitle;
}

public void setDisplayTitle(String displayTitle) {
    this.displayTitle = displayTitle;
}
~~~

Tests must distinguish two states:

- The loaded object contains `displayTitle` populated by the callback.
- The graph still lacks any `displayTitle` property if the field is marked transient.

`AfterConvertCallback` is not the place to write changes back to the database. If the callback modifies a persistent field on a loaded object and the application later saves that object, that change may be persisted on the subsequent save; that is a separate persistence operation.

You can verify both the read callback and that the transient property is not persisted:

~~~java
import com.example.graph.domain.Note;
import com.example.graph.repository.NoteRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.neo4j.core.Neo4jClient;

import static org.assertj.core.api.Assertions.assertThat;

@DataNeo4jTest
@Import(NoteReadCallbackConfiguration.class)
class NoteReadCallbackTest {

    @Autowired
    NoteRepository noteRepository;

    @Autowired
    Neo4jClient neo4jClient;

    @Test
    void shouldEnrichLoadedObjectWithoutPersistingTransientField() {
        noteRepository.save(new Note("note-read-callback", "Graph"));

        Note loaded = noteRepository.findById("note-read-callback").orElseThrow();
        assertThat(loaded.getDisplayTitle()).isEqualTo("[loaded] Graph");

        var displayTitleIsNull = neo4jClient.query("""
                MATCH (n:Note {id: $id})
                RETURN n.displayTitle IS NULL AS isNull
                """)
            .bind("note-read-callback").to("id")
            .fetchAs(Boolean.class)
            .mappedBy((typeSystem, record) -> record.get("isNull").asBoolean())
            .one();

        assertThat(displayTitleIsNull).contains(true);
    }
}
~~~

## 11. Do Callbacks and Auditing Run for Every Cypher Query?

No. SDN callbacks are tied to entity mapping.

| Access Path | BeforeBindCallback | Entity Auditing | AfterConvertCallback |
|---|---|---|---|
| `repository.save(entity)` | Yes | Yes, if auditing enabled | May run when hydrating results |
| `Neo4jTemplate.save(entity)` | Yes | Yes, if auditing enabled | May run when hydrating results |
| `Neo4jClient.query(...).run()` raw Cypher write | No | Does not run automatically | No entity to hydrate |
| Direct Driver `Session.run(...)` | No | Does not run automatically | No entity to hydrate |
| Query returning entity via SDN mapping | No entity bind step for write | Does not populate audit on read query | Can run after hydrating entity |

If custom Cypher directly creates or updates nodes, set audit properties explicitly in the statement or route through an audited entity write path. Do not assume annotations on an entity automatically affect arbitrary Cypher commands.

## 12. Optimistic Locking with @Version

Spring Data Neo4j supports optimistic locking via `@Version` on a `Long` field. SDN manages the version automatically:

- New entities receive an initial version managed by SDN.
- On each successful update, the version increments automatically.
- When saving an entity carrying a stale version, SDN detects that the version in the database has changed and throws `OptimisticLockingFailureException`.
- The application must load the latest version, merge business intent, and only then attempt to save again.

Never manually increment or assign the version in business code.
For entities using application-assigned business IDs, `@Version` is also essential metadata for SDN to distinguish new from existing state; new versions typically start at `0`.

Example entity with a business ID:

~~~java
@Node("Note")
public class Note {

    @Id
    private String id;

    private String title;

    @Version
    private Long version;

    // constructors, getters and setters
}
~~~

With application-assigned business IDs, `@Version` also lets SDN distinguish new entities from existing ones. Do not omit the version field just because the ID is already unique.

## 13. Testing Stale Updates Deterministically

You do not necessarily need a hard-to-reproduce thread race to test optimistic locking. You can load the same entity twice, hold two snapshots with the same version, save the first snapshot, and then attempt to save the second snapshot.

The service must be called through its Spring proxy so each method gets its own transaction:

~~~java
import com.example.graph.domain.Note;
import com.example.graph.repository.NoteRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class NoteEditService {

    private final NoteRepository noteRepository;

    public NoteEditService(NoteRepository noteRepository) {
        this.noteRepository = noteRepository;
    }

    @Transactional(readOnly = true)
    public Note loadForEdit(String id) {
        return noteRepository.findById(id).orElseThrow();
    }

    @Transactional
    public Note saveEdit(Note note) {
        return noteRepository.save(note);
    }
}
~~~

Test without an enclosing outer transaction:

~~~java
import com.example.graph.domain.Note;
import com.example.graph.repository.NoteRepository;
import com.example.graph.service.NoteEditService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.context.annotation.Import;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DataNeo4jTest
@Import(NoteEditService.class)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class OptimisticLockingTest {

    @Autowired
    NoteRepository noteRepository;

    @Autowired
    NoteEditService noteEditService;

    @Test
    void shouldRejectAnUpdateBasedOnAnOldVersion() {
        noteRepository.save(new Note("note-version", "Original"));

        Note firstSnapshot = noteEditService.loadForEdit("note-version");
        Note secondSnapshot = noteEditService.loadForEdit("note-version");
        Long initialVersion = firstSnapshot.getVersion();

        assertThat(firstSnapshot.getVersion())
            .isEqualTo(secondSnapshot.getVersion());

        firstSnapshot.setTitle("Updated by first editor");
        Note firstUpdated = noteEditService.saveEdit(firstSnapshot);

        secondSnapshot.setTitle("Updated by second editor");

        assertThatThrownBy(() -> noteEditService.saveEdit(secondSnapshot))
            .isInstanceOf(OptimisticLockingFailureException.class);

        Note latest = noteEditService.loadForEdit("note-version");
        assertThat(latest.getTitle()).isEqualTo("Updated by first editor");
        assertThat(firstUpdated.getVersion()).isGreaterThan(initialVersion);
        assertThat(latest.getVersion()).isEqualTo(firstUpdated.getVersion());
    }
}
~~~

This test simulates two editors reading the same version. After the first editor commits, the second editor is forbidden from writing a stale snapshot and silently overwriting data. Inspect the final entity to confirm the valid update's value is preserved.

## 14. Testing Two Concurrent Transactions with a Barrier

To verify interaction between transactions genuinely running on two threads, you can use a `CountDownLatch` in a test-only service. Each invocation opens its own transaction, reads the same version, waits for both threads to finish reading, and then writes.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import com.example.graph.domain.Note;
import com.example.graph.repository.NoteRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConcurrentNoteService {

    private final NoteRepository noteRepository;

    public ConcurrentNoteService(NoteRepository noteRepository) {
        this.noteRepository = noteRepository;
    }

    @Transactional
    public void updateAfterBothReadersArrive(
            String id,
            String title,
            CountDownLatch readersReady,
            CountDownLatch allowWrites) {

        Note note = noteRepository.findById(id).orElseThrow();
        readersReady.countDown();

        try {
            if (!allowWrites.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Timed out waiting for test barrier");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }

        note.setTitle(title);
        noteRepository.save(note);
    }
}
~~~

The test runs two invocations through the same Spring bean proxy:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import com.example.graph.domain.Note;
import com.example.graph.repository.NoteRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.context.annotation.Import;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;

@DataNeo4jTest
@Import(ConcurrentNoteService.class)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class ConcurrentNoteUpdateTest {

    @Autowired
    NoteRepository noteRepository;

    @Autowired
    ConcurrentNoteService concurrentNoteService;

    @Test
    void onlyOneWriterCanCommitFromTheSameVersion() throws Exception {
        noteRepository.save(new Note("note-race", "Original"));

        CountDownLatch readersReady = new CountDownLatch(2);
        CountDownLatch allowWrites = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Future<?> first = executor.submit(() ->
                concurrentNoteService.updateAfterBothReadersArrive(
                    "note-race", "Writer A", readersReady, allowWrites));

            Future<?> second = executor.submit(() ->
                concurrentNoteService.updateAfterBothReadersArrive(
                    "note-race", "Writer B", readersReady, allowWrites));

            assertThat(readersReady.await(5, TimeUnit.SECONDS)).isTrue();
            allowWrites.countDown();

            int successCount = 0;
            int conflictCount = 0;

            for (Future<?> future : new Future<?>[] {first, second}) {
                try {
                    future.get(10, TimeUnit.SECONDS);
                    successCount++;
                } catch (ExecutionException ex) {
                    Throwable cause = ex.getCause();
                    while (cause != null
                            && !(cause instanceof OptimisticLockingFailureException)) {
                        cause = cause.getCause();
                    }
                    if (cause instanceof OptimisticLockingFailureException) {
                        conflictCount++;
                    } else {
                        throw ex;
                    }
                }
            }

            assertThat(successCount).isEqualTo(1);
            assertThat(conflictCount).isEqualTo(1);

            Note finalNote = noteRepository.findById("note-race").orElseThrow();
            assertThat(finalNote.getTitle()).isIn("Writer A", "Writer B");
        } finally {
            allowWrites.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

The barrier forces both transactions to read before either is allowed to write. Thus, both transactions start with the same version and one must fail after the other commits. The test must include timeouts so CI cannot hang if a thread fails to reach the barrier.

This is a coordinated integration test and should run against a real Neo4j test instance or Testcontainers. Never share a test-managed transaction across threads; each service invocation must pass through the proxy and hold its own transaction.
Waiting on a barrier inside a transaction is strictly for testing to keep two transactions reading the same version; never place waits or external I/O inside production business transactions.

## 15. Handling OptimisticLockingFailureException

Never retry by saving the same stale object again. The right approach is reloading the current version and merging business intent:

~~~java
import com.example.graph.domain.Note;
import org.springframework.stereotype.Service;
import org.springframework.dao.OptimisticLockingFailureException;

@Service
public class NoteRetryCoordinator {

    private final NoteEditService noteEditService;

    public NoteRetryCoordinator(NoteEditService noteEditService) {
        this.noteEditService = noteEditService;
    }

    public Note renameWithRetry(String id, String requestedTitle) {
        try {
            Note latest = noteEditService.loadForEdit(id);
            latest.setTitle(requestedTitle);
            return noteEditService.saveEdit(latest);
        } catch (OptimisticLockingFailureException conflict) {
            Note latest = noteEditService.loadForEdit(id);
            latest.setTitle(requestedTitle);
            return noteEditService.saveEdit(latest);
        }
    }
}
~~~

The coordinator is a separate Spring bean and does not open an enclosing transaction. Calls to `NoteEditService` pass through its proxy so each load/save gets its own transaction boundary. This illustrates a single reload; in production, retries should have limits, backoff, and a business-appropriate merge policy. Not every conflict can be resolved by overwriting someone else's field. If two users edit incompatible fields of the same dataset, return a conflict to the client so the user can decide.

Place retries at the proper service boundary and ensure every attempt starts in a fresh transaction. Never catch an exception and keep using a transaction already marked rollback-only.

## 16. Read-Committed, Write Locks, and Lost Updates in Neo4j

Neo4j defaults to read committed isolation. A transaction reading a node or relationship does not lock that data to prevent another transaction from updating it before the reader finishes. Neo4j automatically acquires write locks when executing many types of write operations, but that does not prevent lost updates across application-level read-modify-write sequences.

Example of a Cypher counter increment that depends directly on the property being updated:

~~~cypher
MATCH (c:Counter {id: $id})
SET c.value = c.value + $delta
RETURN c.value AS value
~~~

Cypher acquires a write lock before reading the property inside the update expression. This protects atomic increments against certain lost-update scenarios.

Conversely, if the application reads the value in one statement, computes in Java, and sends an absolute value in a later statement, two transactions can compute from the same stale value and overwrite each other:

~~~java
long current = counterRepository.findValue(id);
long next = current + delta;
counterRepository.setValue(id, next);
~~~

If the use case is simply incrementing/decrementing a value, prefer performing the arithmetic inside a single Cypher statement referencing the property directly. When protecting an aggregate entity read and modified in Java, use `@Version` to detect stale updates.

## 17. Testing Custom Cypher with Version Compare-and-Set

A custom Cypher query does not pass through `repository.save(entity)` and must not be assumed to automatically apply `@Version` or entity callbacks. If a custom query must update a versioned entity, include the version check directly in the query:

~~~cypher
MATCH (n:Note {id: $id})
WHERE n.version = $expectedVersion
SET n.title = $title,
    n.version = n.version + 1
RETURN n
~~~

If no record is returned, either the version no longer matches or the entity does not exist. The application must distinguish those two cases if required by the API contract, such as checking existence in a separate query or returning a general conflict for stale writes.

Custom query tests should verify:

- The old version permits updating exactly once.
- Using the same old version a second time performs no further update.
- The new version can update successfully.
- Callbacks/auditing do not run automatically on raw write queries; the query must handle required properties itself.

## 18. Deadlocks and Write Ordering

Deadlocks occur when two transactions hold locks that the other transaction needs. For example:

- Transaction A updates node A, then waits for node B.
- Transaction B updates node B, then waits for node A.

Neo4j detects the deadlock and terminates one transaction with a transient error code such as `Neo.TransientError.Transaction.DeadlockDetected`. Locks held by the terminated transaction are released when the transaction rolls back.

To reduce deadlocks:

- Always update multiple nodes/relationships in a consistent deterministic order, such as ascending ID order.
- Avoid long-running transactions and never wait on external services while holding locks.
- Reduce shared entities updated concurrently by many requests.
- Split large batches into smaller transactions.
- Only retry transient errors when the entire operation can safely re-execute.

Do not write unit tests relying on a specific thread schedule to force a deadlock. Deadlocks depend on timing, lock order, and query plans; use controlled stress/integration tests and observe error codes rather than assuming a particular interleaving will always occur.

## 19. Transaction Retries and Idempotency

Neo4j Java Driver managed transaction functions may automatically re-execute callbacks upon encountering transient errors. Because callbacks can execute multiple times, logic inside them must be idempotent:

- Do not send emails or call payment APIs directly inside a transaction callback.
- Do not increment static counters or mutate global state as a side effect of each attempt.
- Use business keys and `MERGE` with stable identifiers for retryable creation operations.
- Only commit external side effects after the transaction has committed, or use a transactional outbox.

Do not assume a Spring `@Transactional` method will automatically retry on a deadlock or optimistic locking failure. If retries are needed at the Spring layer, design an explicit retry boundary so each attempt opens a fresh transaction starting from the latest data.

## 20. Testing Reactive Rollback

`@DataNeo4jTest` can configure both imperative and reactive infrastructure, yet the test slice's implicit transaction is imperative. To test reactive transactions, use `ReactiveTransactionManager` and `TransactionalOperator`.

Example:

~~~java
import com.example.graph.domain.Note;
import com.example.graph.repository.ReactiveNoteRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.transaction.ReactiveTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@DataNeo4jTest
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class ReactiveRollbackTest {

    @Autowired
    ReactiveNoteRepository noteRepository;

    @Autowired
    ReactiveTransactionManager transactionManager;

    @Test
    void shouldRollbackReactiveWriteWhenPublisherFails() {
        TransactionalOperator operator =
            TransactionalOperator.create(transactionManager);

        Mono<Void> work = noteRepository.save(
                new Note("reactive-rollback", "Temporary"))
            .then(Mono.<Void>error(new IllegalStateException("stop")));

        StepVerifier.create(operator.transactional(work))
            .expectError(IllegalStateException.class)
            .verify();

        StepVerifier.create(noteRepository.findById("reactive-rollback"))
            .verifyComplete();
    }
}
~~~

In reactive tests, do not use `block()` or manually call `subscribe()` to test transactions. Chain operations onto the same publisher and use `StepVerifier` to create the subscription. If the test slice opens an imperative test transaction, disable the test-managed transaction for reactive tests and let `TransactionalOperator` govern the transaction under verification.

Reactive repository used in the example:

~~~java
import com.example.graph.domain.Note;
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface ReactiveNoteRepository
        extends ReactiveNeo4jRepository<Note, String> {
}
~~~

## 21. Testing Relationship Entities and Auditing

If a relationship carries its own properties such as `role`, `joinedAt`, or `weight`, test the `@RelationshipProperties` entity and target node in the same transaction. If the relationship entity has `@Version`, test stale relationship updates using two snapshots just like node entities.

Examples of fields to verify:

- The relationship is created with the exact type and direction.
- Relationship properties are persisted along with the relationship.
- `@CreatedDate`/`@LastModifiedDate` on the relationship entity are populated when auditing is enabled and mapping supports it.
- Rollback deletes or restores both the relationship and its properties.
- Version conflicts on the relationship do not overwrite newer data.

When testing relationships, inspect the graph with Cypher queries after saving. Inspecting only collections on Java objects can miss inverted directions, wrong relationship types, or unpersisted properties.

## 22. Common Pitfalls in Testing

| Symptom | Cause | Resolution |
|---|---|---|
| Test passes yet service rollback is broken | Test-managed transaction masks the service's transaction boundary | Use `Propagation.NOT_SUPPORTED` on the test and invoke service via proxy |
| Node remains after rollback | One write used an independent transaction or different transaction manager | Share SDN infrastructure and confirm all writes share the transaction |
| `@CreatedDate` is always null | Auditing not enabled or test lacks auditing configuration | Import `@EnableNeo4jAuditing` configuration and provider |
| Timestamp tests flake | Relying on real wall clock or `Thread.sleep()` | Inject a fixed/controllable `DateTimeProvider` |
| Callback does not run | Writing with raw Driver/Cypher instead of entity persistence | Test through repository or template |
| Callback mutates object yet graph is unchanged | Checking only in-memory object or callback ran on read phase | Reload entity and verify properties in the graph |
| Two writers overwrite each other | Entity lacks `@Version` or custom query ignores version | Use optimistic locking or compare-and-set in Cypher |
| Retries create duplicate data | Transaction callback has non-idempotent side effects | Use stable keys, `MERGE`, outbox, and bounded retries |
| Concurrency test hangs | Barrier/latch lacks timeout or thread never gets released | Set timeouts and always release latches in `finally` |
| Reactive test fails to roll back | Relying on `@DataNeo4jTest`'s implicit imperative transaction | Use `TransactionalOperator` and reactive transaction manager |

## 23. Recommended Test Matrix

| Group | Scenario | Expected Verification |
|---|---|---|
| Rollback | Save node then throw unchecked exception | Node does not exist after transaction ends |
| Multi-abstraction rollback | Repository and `Neo4jClient` write in same transaction | Both changes roll back |
| Checked exception rollback | Checked exception with `rollbackFor` | All changes roll back per configuration |
| Auditing | Create entity with fixed time | Created/modified dates match |
| Auditing | Update entity with new time | Created date unchanged, modified date updated |
| Callback | `BeforeBind` normalizes field | Graph stores normalized value |
| Callback | `AfterConvert` populates transient field | Loaded object has derived field, graph lacks that property |
| Optimistic locking | Two snapshots with same version | Only first write commits, stale write rejected |
| Atomic Cypher | Multiple requests increment counter in one statement | Final value equals sum of deltas |
| Deadlock | Stress test with differing lock order | Transient deadlocks observed and safely retried |
| Reactive rollback | Publisher emits error inside transaction | No data remains after rollback |

## 24. Key Principles to Remember

- Use `@DataNeo4jTest` for repository/mapping integration tests; it does not start a database automatically.
- `@DataNeo4jTest` opens an imperative test transaction by default and rolls back after each test.
- Use `Propagation.NOT_SUPPORTED` when verifying a service's own transaction.
- Repositories and `Neo4jClient` roll back together only when sharing the same transaction manager/Driver.
- By default, Spring rolls back on unchecked exceptions and `Error`; declare `rollbackFor` for checked exceptions that require rollback.
- Verify graph state after the transaction ends, not just in-memory object state.
- Use a deterministic `DateTimeProvider` to test auditing; avoid real clocks or sleep.
- `BeforeBindCallback` runs before entity binding; `AfterConvertCallback` runs after hydration.
- Entity callbacks do not run automatically for raw Cypher writes through Driver or client.
- Use `@Version Long` to detect stale updates and never mutate version manually.
- Upon optimistic conflict, load the fresh entity and merge business intent; never retry stale objects.
- Neo4j defaults to read committed; use atomic Cypher updates or optimistic locking where appropriate.
- Maintain a consistent update order across nodes/relationships to minimize deadlocks.
- Transaction retries must be bounded and built on idempotent logic.
- Reactive rollback requires `ReactiveTransactionManager`/`TransactionalOperator`, never relying on imperative test transactions.

When testing Spring Data Neo4j, write integration tests that mirror your application's actual transaction boundaries. Verify data after rollback, control auditing timestamps, test callbacks along the real persistence path, and simulate stale writers using versions. These tests catch subtle bugs that only emerge when multiple operations or concurrent requests act on the same graph.

## References

- [Spring Data Neo4j 8.1.2 – Testing with Spring Boot and @DataNeo4jTest](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Spring Data Neo4j 8.1 – Metadata-based Mapping and @Version](https://docs.spring.io/spring-data/neo4j/reference/8.1/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j 8.2 – FAQ: Auditing and entity callbacks](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j – BeforeBindCallback API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/BeforeBindCallback.html)
- [Spring Data Neo4j – AfterConvertCallback API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/AfterConvertCallback.html)
- [Spring Data Commons – Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html)
- [Neo4j Operations Manual – Concurrent data access, isolation and locks](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)
- [Neo4j Java Driver Manual – Transactions and rollback](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver Manual – Reactive API](https://neo4j.com/docs/java-manual/current/reactive/)
