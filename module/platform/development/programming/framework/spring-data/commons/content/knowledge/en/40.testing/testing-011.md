# Testing Converters, Callbacks, Auditing, and Events

## 1. Identify the Behavior to Prove

In the **Testing** chapter of **SPRING_DATA_COMMONS**, converters, callbacks, auditing, and events can all participate in the data path through a repository. However, they are not a single mechanism and do not execute at the same time.

A test calling only a mock repository does not prove any of these mechanisms were triggered. Identify each contract and verify it at the appropriate layer:

| Mechanism | Primary test question |
| --- | --- |
| Converter | Is the domain value converted to its stored representation and read back accurately? |
| Entity callback | Is the callback registered, invoked on the right operation, and producing the expected outcome? |
| Auditing | Are actor and timestamp populated accurately on creation and update? |
| Domain event | Is the event registered and published through a supported repository call path? |
| Transactional event listener | Does the listener run at the right transaction phase and under the right condition? |

Commons abstractions express many of these contracts, yet concrete support and integration belong to each module. Do not apply a MongoDB callback directly to JPA, or assume every store shares the same transaction semantics.

## 2. Use Both Unit Tests and Integration Tests

The two test layers answer different questions:

~~~text
Unit test:
Input → Converter function or callback logic → Output

Integration test:
Real repository → Module infrastructure → Callback/auditing/conversion
                → Real store → Read back data and observe events
~~~

Unit tests verify conversion algorithms and input branches cleanly and quickly. Integration tests verify wiring, metadata, meaningful ordering, and actual stored representation.

For example, a converter turning `CustomerCode` into `String` might pass every unit test yet never be registered in the store mapping. Conversely, a registered converter with buggy normalization might slip past an integration test if the fixture only contains already-normalized values.

Your test suite needs both bug-exposing data and real execution paths.

## 3. Running Example Model

Suppose an application manages customer profiles with these requirements:

- `CustomerCode` is normalized according to business rules.
- The stored representation of the code is a string.
- `searchName` is computed from `displayName` before converting to stored data.
- Creation/update metadata is populated by auditing.
- On rename, the aggregate registers `ProfileRenamed`.

The illustrative snippets use Java 17. The integration portion chooses **Spring Data MongoDB** to provide a concrete context for conversion and entity callbacks. This is a store-module example, not a universal persistence API of Spring Data Commons.

The events portion uses Commons aggregate abstractions; transactions must be configured per store.

### Value Object and Event

~~~java
import java.util.Locale;
import java.util.Objects;

public record CustomerCode(String value) {

    public CustomerCode {
        Objects.requireNonNull(value, "value");
        value = value.strip().toUpperCase(Locale.ROOT);
        if (value.isEmpty()) {
            throw new IllegalArgumentException("CustomerCode must not be empty");
        }
    }
}
~~~

The uppercase rule belongs to the customer code in this example. Do not apply it blindly to every identifier or string field.

~~~java
public record ProfileRenamed(String profileId, String displayName) {
}
~~~

Events should carry the data required by contract. Avoid forcing consumers to read a mutable object that might keep changing after the event is registered.

## 4. Test Converters in Both Directions

Write and read converters have distinct roles. In Spring Data, directional conversion annotations help the module distinguish intent when registering converters.

~~~java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class CustomerCodeWriteConverter
        implements Converter<CustomerCode, String> {

    @Override
    public String convert(CustomerCode source) {
        return source.value();
    }
}
~~~

~~~java
@ReadingConverter
public class CustomerCodeReadConverter
        implements Converter<String, CustomerCode> {

    @Override
    public CustomerCode convert(String source) {
        return new CustomerCode(source);
    }
}
~~~

Both converters must be registered through the module's custom-conversions mechanism. Having annotations on the classes does not by itself prove the application configuration collected and registered them.

### Unit Tests for the Conversion Contract

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class CustomerCodeConverterTest {

    private final CustomerCodeWriteConverter writer =
            new CustomerCodeWriteConverter();

    private final CustomerCodeReadConverter reader =
            new CustomerCodeReadConverter();

    @Test
    void writesCanonicalCode() {
        String stored = writer.convert(new CustomerCode("  c-001  "));

        assertThat(stored).isEqualTo("C-001");
    }

    @Test
    void readsAndNormalizesStoredCode() {
        CustomerCode code = reader.convert(" c-001 ");

        assertThat(code).isEqualTo(new CustomerCode("C-001"));
    }

    @Test
    void roundTripPreservesTheCanonicalValue() {
        CustomerCode original = new CustomerCode("c-001");

        CustomerCode restored =
                reader.convert(writer.convert(original));

        assertThat(restored).isEqualTo(original);
    }

    @Test
    void rejectsBlankCode() {
        assertThatThrownBy(() -> reader.convert("   "))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

The round trip here preserves the normalized value, not the original whitespace or lowercase letters of the initial input.

For `null`, verify the contract of the conversion service and mapping in use. A unit test calling `convert(null)` directly does not necessarily simulate whether the framework invokes the converter with `null` or skips it.

### A Round Trip Alone Does Not Prove Storage Format

If both converters share the same wrong format yet remain symmetric, a read-write test can still pass. Therefore, in addition to a round trip, include an independent assertion on the expected stored representation, such as the string `C-001`.

For timestamps, decimals, or binary data, test precision and meaningful boundary values. Do not pick fixtures that accidentally avoid all information-loss cases.

## 5. Prepare the Aggregate and Module Callback

Domain portion used for the MongoDB example:

~~~java
import java.time.Instant;
import java.util.Locale;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.domain.AbstractAggregateRoot;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document("customer_profile")
public class CustomerProfile
        extends AbstractAggregateRoot<CustomerProfile> {

    @Id
    private String id;

    @Field("customer_code")
    private CustomerCode code;

    private String displayName;

    @Field("search_name")
    private String searchName;

    @CreatedBy
    private String createdBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedBy
    private String lastModifiedBy;

    @LastModifiedDate
    private Instant lastModifiedAt;

    @Version
    private Long version;

    public CustomerProfile() {
    }

    public CustomerProfile(
            String id,
            CustomerCode code,
            String displayName) {
        this.id = id;
        this.code = code;
        this.displayName = displayName.strip();
    }

    public void rename(String newName) {
        this.displayName = newName.strip();
        registerEvent(new ProfileRenamed(id, displayName));
    }

    public void refreshSearchName() {
        this.searchName = displayName.toLowerCase(Locale.ROOT);
    }

    public String getId() { return id; }
    public CustomerCode getCode() { return code; }
    public String getDisplayName() { return displayName; }
    public String getSearchName() { return searchName; }
    public String getCreatedBy() { return createdBy; }
    public Instant getCreatedAt() { return createdAt; }
    public String getLastModifiedBy() { return lastModifiedBy; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }
}
~~~

Getters support assertions; the entity must satisfy the mapping rules of the real configuration. A `Long` version field also participates in new-entity detection and the module's optimistic locking mechanism.

With pre-assigned IDs, understand how `isNew` is determined. Do not assume “non-null ID always means update” or “the first save is definitely treated as create” across all models.

MongoDB callback:

~~~java
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;

public class SearchNameCallback
        implements BeforeConvertCallback<CustomerProfile> {

    @Override
    public CustomerProfile onBeforeConvert(
            CustomerProfile profile,
            String collection) {
        profile.refreshSearchName();
        return profile;
    }
}
~~~

The callback must be registered via the module's mechanism, such as an appropriately configured bean. Instantiating the callback with `new` and calling it directly only tests internal logic, not whether the repository actually invokes the callback.

The example callback returns the same object. If a callback creates a new object, callers and tests must use the saved result returned by the repository instead of inspecting only the input reference.

## 6. Testing Callbacks: Logic, Invocation, and Persisted Data

Distinguish three questions:

1. Does `refreshSearchName` compute accurately?
2. Is `SearchNameCallback` invoked on the save path under test?
3. Does the computed value actually make it into the stored representation?

Unit tests can answer the first question and part of the second when invoking the callback directly. Questions about wiring and persistence require integration tests.

Assuming the real repository is:

~~~java
import org.springframework.data.repository.CrudRepository;

public interface CustomerProfileRepository
        extends CrudRepository<CustomerProfile, String> {
}
~~~

An integration test method can observe both the reloaded domain object and raw BSON:

~~~java
@Test
void savesConvertedCodeAndComputedSearchName() {
    CustomerProfile saved = repository.save(
            new CustomerProfile(
                    "profile-001",
                    new CustomerCode(" c-001 "),
                    "Nguyen An"));

    CustomerProfile reloaded = repository
            .findById(saved.getId())
            .orElseThrow();

    assertThat(reloaded.getCode())
            .isEqualTo(new CustomerCode("C-001"));
    assertThat(reloaded.getSearchName()).isEqualTo("nguyen an");

    org.bson.Document raw = mongoTemplate
            .getCollection("customer_profile")
            .find(com.mongodb.client.model.Filters.eq(
                    "_id", saved.getId()))
            .first();

    assertThat(raw).isNotNull();
    assertThat(raw.get("customer_code"))
            .isInstanceOf(String.class);
    assertThat(raw.getString("customer_code")).isEqualTo("C-001");
    assertThat(raw.getString("search_name")).isEqualTo("nguyen an");
}
~~~

This snippet assumes an isolated fixture, registered custom conversions and callback, and repository/`MongoTemplate` both pointing to the test database.

Reading raw BSON directly catches situations where default mapping stores `CustomerCode` as a nested document instead of a string, even though the reloaded object looks right.

Choose IDs and mappings appropriately. The `profile-001` ID in the example must not be used to infer rules about how every `String` ID converts to a MongoDB storage type.

### Callback Ordering

If two callbacks depend on each other, declare order using the ordering mechanism supported by the module and assert the observable result.

Do not rely on bean declaration order or class names. Nor should you invent a universal rule such as “all callbacks always run before all events” across all stores.

You can use a trace in tests to record checkpoints to verify. Only assert ordering relationships that belong to the contract, avoiding coupling tests to unnecessary internal details.

In the example, `searchName` does not depend on when auditing runs, so there is no need to force an order between that callback and auditing.

## 7. Auditing Needs Controllable Time and Actor Sources

Auditing typically populates properties such as `CreatedBy`, `CreatedDate`, `LastModifiedBy`, and `LastModifiedDate`. For deterministic tests, avoid depending directly on real wall-clock time or random identities from the execution environment.

Use two fixed timestamps:

~~~text
T0 = 2030-01-01T08:00:00Z, actor = alice
T1 = 2030-01-01T09:00:00Z, actor = bob
~~~

Fixture backing the time and auditor providers:

~~~java
import java.time.Instant;

public class AuditScenario {

    private String actor = "alice";
    private Instant now = Instant.parse("2030-01-01T08:00:00Z");

    public String actor() {
        return actor;
    }

    public Instant now() {
        return now;
    }

    public void changeTo(String actor, Instant now) {
        this.actor = actor;
        this.now = now;
    }
}
~~~

Illustrative configuration for imperative MongoDB tests:

~~~java
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.mongodb.config.EnableMongoAuditing;

@Configuration
@EnableMongoAuditing(
        auditorAwareRef = "testAuditor",
        dateTimeProviderRef = "testTime",
        modifyOnCreate = true)
public class AuditingTestConfiguration {

    @Bean
    AuditScenario auditScenario() {
        return new AuditScenario();
    }

    @Bean
    AuditorAware<String> testAuditor(AuditScenario scenario) {
        return () -> Optional.ofNullable(scenario.actor());
    }

    @Bean
    DateTimeProvider testTime(AuditScenario scenario) {
        return () -> Optional.of(scenario.now());
    }
}
~~~

Tests must load this configuration into the active context. If a test slice does not automatically scan all application beans, import or configure it explicitly.

`AuditScenario` is a mutable fixture. Reset it between tests and do not allow parallel tests to mutate the same instance concurrently. If the suite needs to run in parallel, use an appropriate isolation mechanism.

Timestamps should match the precision supported by the store. Do not assert full nanosecond equality if the actual storage path only preserves milliseconds.

## 8. Testing Auditing on Creation and Update

With `modifyOnCreate` explicitly set to `true`, the test expects both creation and modification metadata to be populated on initial creation.

~~~java
@Test
void keepsCreationMetadataAndChangesModificationMetadata() {
    Instant t0 = Instant.parse("2030-01-01T08:00:00Z");
    Instant t1 = Instant.parse("2030-01-01T09:00:00Z");

    auditScenario.changeTo("alice", t0);

    CustomerProfile created = repository.save(
            new CustomerProfile(
                    "profile-audit",
                    new CustomerCode("C-002"),
                    "Nguyen An"));

    assertThat(created.getCreatedBy()).isEqualTo("alice");
    assertThat(created.getCreatedAt()).isEqualTo(t0);
    assertThat(created.getLastModifiedBy()).isEqualTo("alice");
    assertThat(created.getLastModifiedAt()).isEqualTo(t0);

    auditScenario.changeTo("bob", t1);

    CustomerProfile current = repository
            .findById(created.getId())
            .orElseThrow();

    current.rename("Nguyen Binh");
    CustomerProfile updated = repository.save(current);

    CustomerProfile reloaded = repository
            .findById(updated.getId())
            .orElseThrow();

    assertThat(reloaded.getCreatedBy()).isEqualTo("alice");
    assertThat(reloaded.getCreatedAt()).isEqualTo(t0);
    assertThat(reloaded.getLastModifiedBy()).isEqualTo("bob");
    assertThat(reloaded.getLastModifiedAt()).isEqualTo(t1);
}
~~~

This test proves the policy of this configuration, not that every auditing setup must populate modified metadata on creation.

Read and save with the current version when the module uses optimistic locking. Do not construct a new object with the same ID while dropping the version and treat that as an equivalent update.

### Additional Auditing Cases to Cover

| Case | Contract to establish |
| --- | --- |
| No current auditor | Leave blank, retain old value, or must the application reject the operation? |
| Object recognized as new | Is creation metadata populated per policy? |
| Object recognized as existing | Is creation metadata preserved? |
| Legacy data lacking audit fields | What is the backfill or compatibility policy? |
| Writes via bulk/native updates | Does that write path pass through auditing? |
| Reactive repository | Are auditor and timestamp resolved in the right reactive context? |

`AuditorAware` returning `Optional.empty()` is not automatically an authentication error. If business logic requires an actor identity, enforce a dedicated rule and test that rule.

## 9. Distinguish Domain Events from Lifecycle Events and Callbacks

Three mechanisms can appear together without sharing the same meaning:

| Mechanism | Origin | Example |
| --- | --- | --- |
| Domain event | Aggregate registers a business event | `ProfileRenamed` |
| Store lifecycle event | Module infrastructure announces a data-processing milestone | Events before or after a module mapping/save operation |
| Entity callback | Infrastructure invokes an entity extension point | MongoDB's `BeforeConvertCallback` |

A store lifecycle event is not automatically a business event. A pre-write callback does not prove a transaction committed. Nor does a published domain event prove an out-of-process consumer durably received a message.

Do not place all side effects inside any hook named “after” and assume they all run post-commit.

## 10. Testing Domain Events Through the Real Repository

`AbstractAggregateRoot` supports registering domain events. Repository infrastructure can publish these events through supported operations, commonly `save`.

What needs testing is the path:

~~~text
Mutate aggregate state
  → registerEvent
    → Call supported repository method
      → Publish event
        → Listener observes
~~~

Calling `rename` does not mean the event has been published. Issuing a native update is also not equivalent to saving the aggregate through the repository.

A synchronous probe for tests:

~~~java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.springframework.context.event.EventListener;

public class ProfileEventProbe {

    private final List<ProfileRenamed> events =
            new CopyOnWriteArrayList<>();

    @EventListener
    public void on(ProfileRenamed event) {
        events.add(event);
    }

    public List<ProfileRenamed> snapshot() {
        return List.copyOf(events);
    }

    public void clear() {
        events.clear();
    }
}
~~~

The probe must be a bean in the test context. With the synchronous event setup under test, you can observe immediately after the repository call:

~~~java
@Test
void publishesRenameEventAndDoesNotRepublishClearedEvents() {
    CustomerProfile saved = repository.save(
            new CustomerProfile(
                    "profile-event",
                    new CustomerCode("C-003"),
                    "An"));

    eventProbe.clear();

    CustomerProfile current = repository
            .findById(saved.getId())
            .orElseThrow();

    current.rename("Binh");

    CustomerProfile renamed = repository.save(current);

    assertThat(eventProbe.snapshot()).containsExactly(
            new ProfileRenamed(saved.getId(), "Binh"));

    repository.save(renamed);

    assertThat(eventProbe.snapshot()).hasSize(1);
}
~~~

The second save in the chain verifies that already-processed events are not republished in the configured flow. It does not prove the system has exactly-once guarantees across crashes, retries, or multiple processes.

Preserve the assumed context: synchronous listener, no other operation registering extra events, and the object returned from `save` is used for the subsequent save.

When testing a delete operation, check whether the module and repository interceptor receive the aggregate to collect events. Do not assume `deleteById` automatically loads the entity and publishes its domain events.

## 11. Event Publication Does Not Mean Transaction Commit

An ordinary listener and a transactional listener have different contracts.

With synchronous configuration, an ordinary `EventListener` can run during call processing before the outer transaction commits. If the transaction later rolls back, the listener may already have executed.

Transactional listener:

~~~java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

public class CommittedProfileListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(ProfileRenamed event) {
        // Handle per post-commit contract.
    }
}
~~~

For an `AFTER_COMMIT` test to be meaningful, there must be a real transaction and it must actually reach commit.

### Timing Verification Matrix

| Scenario | Synchronous `EventListener` | Default `AFTER_COMMIT` |
| --- | --- | --- |
| Event published in transaction that commits | May run before commit | Runs after commit |
| Event published and transaction rolls back | May run before rollback | Does not run on the post-commit branch |
| Published without an active transaction | Can still receive the event | Does not run by default without a transaction |
| `fallbackExecution` enabled | Does not alter ordinary listener semantics | Adds non-transactional execution per configuration |

Do not enable `fallbackExecution` merely to make a test pass if production requires strict post-commit execution. That changes the listener contract.

### Transaction Configuration Depends on the Store

In the MongoDB example, do not assume a standalone server and an arbitrary annotation create multi-operation transactions. Configure a compatible transaction manager, topology, and supporting resources.

If the test framework automatically rolls back after each test, an `AFTER_COMMIT` listener will not run. Intentionally design commit/rollback tests and observe at the right point rather than concluding the listener was never registered.

For asynchronous listeners, await a bounded condition or completion signal. Never use a fixed sleep as proof, and do not treat a repository call returning as proof that the consumer finished processing.

### Post-Commit Is Still Not Durable Messaging

An error in a post-commit listener does not automatically roll back the original transaction. If the listener writes data, define proper transaction boundaries and error policies.

A crash after the database commits but before a message is sent can lose the dispatch if relying solely on in-memory listeners. When higher reliability is required, use mechanisms such as an outbox with retries and idempotent consumers.

## 12. Testing Write Paths That Bypass Infrastructure

Correct behavior through the repository does not prove every other write path runs callbacks, auditing, and domain events.

Classify the write paths the application actually uses:

~~~text
Repository save
Store template API
Bulk update
Native query or raw driver
Data import
Data migration job
~~~

Some template APIs may trigger part of a module's lifecycle without automatically invoking the repository's domain-event interceptor. Bulk or raw operations can also bypass entity mapping steps under test.

For each important path, ask:

1. Does the converter participate for the values being written?
2. Which callbacks are invoked and on what data shape?
3. Is auditing applied?
4. Is there an aggregate to collect domain events?
5. Which transaction wraps the operation and listeners?

Never claim a write path definitely skips or definitely triggers all mechanisms based solely on method name. Test using the module's real operations.

## 13. Isolate Tests and Observe the Right Outcomes

An integration test for these mechanisms should have:

- A clearly identified test store and database/collection.
- Real repository, mapping context, and custom conversions.
- Explicitly loaded callbacks and auditing configuration.
- Controlled time source, auditor, and event probe.
- Data cleanup and probe reset between tests.
- Transaction boundaries matching what needs to be proven.

Do not let test A switch the auditor to `bob` and have test B accidentally reuse `bob`. Do not leave fixture-save events inside the event probe and attribute them to the operation under test.

Observe across three levels when needed:

~~~text
Return value from the operation
Data read back through the repository
Actual stored representation or side effects
~~~

With JPA, the persistence context can mask database reads; use appropriate flush/clear steps when testing mapping. With other stores, use their corresponding mechanisms instead of copying `EntityManager` into every test.

If a converter or callback handles encoding, serialization, or timestamps, fixtures must include values capable of exposing format errors. Checking only that an object is non-null is usually too weak.

## 14. Recommended Test Matrix

| Group | Core test case | Evidence |
| --- | --- | --- |
| Converter unit | Normalization, invalid input, round trip | Conversion logic is right |
| Converter integration | Write/read and inspect raw representation | Real registration and mapping work |
| Callback unit | Entity transformation method | Algorithm output is right |
| Callback integration | Save via supported path and read back | Callback genuinely participates in persistence |
| Auditing create | Actor `alice`, time `T0` | Created and modified follow policy |
| Auditing update | Actor `bob`, time `T1` | Created preserved, modified updated |
| Auditing missing actor | No auditor present | Chosen policy is clearly demonstrated |
| Domain event | Mutate state then save | Right payload and event count in controlled flow |
| Event clearing | Save again with no new events | Old events are not republished under supported contract |
| Transaction listener | Real commit and rollback | Right phase and execution condition |
| Alternate write paths | Active bulk/native/template paths | Know precisely which mechanisms fire |

You do not need to verify every internal detail with spies. Assertions on persisted data, metadata, and meaningful events are usually more resilient than asserting call counts on internal helpers.

Only assert call counts when they are part of a controlled contract. Retries, multiple saves, or async setups can invalidate “always exactly once” expectations.

## 15. Diagnosing Test Failures

| Symptom | Where to check |
| --- | --- |
| Unit converter passes, raw field has wrong type | Converter not registered or not selected on that mapping path |
| Direct callback call works, saved data is wrong | Bean not loaded, write took a different path, or mapping uses a different value |
| Created metadata changes on update | Wrong `isNew` detection, entity lost version, or auditing policy differs from expectations |
| Slight time drift between runs | Using real clock or store precision incompatible with assertion |
| Empty auditor | Wrong bean, missing identity context, or unreset fixture |
| Probe receives fixture events | Probe not reset before the measured operation |
| Events published multiple times | Aggregate retained events, duplicate registration, retries, or multiple publish paths |
| `AFTER_COMMIT` does not run | No transaction, rollback only, or listener/configuration not loaded |
| Test passes yet production drops messages | Confusing in-memory application events with durable messaging |

Identify the failing layer before editing a test: pure Java logic, wiring, mapping, lifecycle, transaction, or event delivery.

## 16. Practice Exercises

1. Write converters for `CustomerCode` and test both the stored representation and round trip.
2. Save `CustomerProfile` via the real repository and read the raw field to prove `code` is stored as a string.
3. Verify `searchName` updates after changing `displayName` and saving again.
4. Use a fixed actor and timestamp to test creation and update auditing.
5. Simulate a missing auditor and express the business policy explicitly.
6. Register `ProfileRenamed`, save the aggregate, and verify both payload and non-republication of old events.
7. If your environment supports real transactions, test an `AFTER_COMMIT` listener on both commit and rollback.
8. Exercise an alternate write path used in your application and identify which hooks actually run.

Each test should state clearly the behavior proven and the execution path used. Correct converter logic, registered callbacks, accurate auditing, and phase-accurate events are related contracts that still require separate evidence.
