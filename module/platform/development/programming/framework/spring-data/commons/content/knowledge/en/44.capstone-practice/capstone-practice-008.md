# Designing Immutable Entities, Converters, and Newness Detection

## 1. Practice Objectives

An immutable domain object has no setters for the framework to assign an ID, version, or metadata after saving. If an application also uses value objects and pre-assigned IDs, three things must be designed clearly:

1. Through which constructor or mechanism does the framework reconstitute the object?
2. How are value objects converted into a storage representation and read back?
3. From which information does the repository detect whether an object is new or already exists?

In Spring Data Commons, mapping metadata, persistence constructors, converters, `Persistable`, and entity information help structure the problem. The exact semantics of `save`, versioning, and data representations still depend on the Spring Data module.

This lesson chooses **Spring Data MongoDB** for its primary implementation path. The model uses a Java `record`, a course code value object, an application-assigned string ID, and a nullable framework-managed version. The final part analyzes choosing `Persistable` when an explicit new-state policy is needed.

The code snippets are practice samples for versions supporting record mapping and the corresponding APIs. Do not treat this record model as a portable JPA entity merely by swapping annotations.

## 2. Finalizing the Data Contract Before Writing the Model

A learning card management system with these requirements:

| Component | Rule |
| --- | --- |
| ID | Application assigns a string UUID when creating a card |
| Version | Uses `Long`, left `null` on creation and managed by the MongoDB module on save |
| Course code | Immutable value object, uppercased per business rule |
| Title | Non-blank; renaming creates a new object |
| Status | `DRAFT` or `ARCHIVED` |
| Concurrent updates | Detected via `version` on supported write paths |
| Code representation in document | Scalar string, not a nested object containing a `value` field |

The course code is distinct from the card's ID. Two cards can reference the same course code in this lesson; do not add a unique index to the `code` field just because it is named "code". If the business requires a separate unique key, determine the exact scope and create the corresponding constraint in the store.

Having a non-null ID does not mean data has been saved. An object freshly created by a factory has an ID, but has no version yet and no document in the collection.

## 3. Creating an Immutable Value Object

```java
import java.util.Locale;
import java.util.regex.Pattern;

public record CourseCode(String value) {

    private static final Pattern FORMAT =
        Pattern.compile("[A-Z0-9][A-Z0-9-]{2,39}");

    public CourseCode {
        if (value == null) {
            throw new IllegalArgumentException("Missing course code");
        }

        value = value.strip().toUpperCase(Locale.ROOT);

        if (!FORMAT.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid course code");
        }
    }
}
```

By this lesson's rules, the input ` sdc-101 ` becomes `SDC-101`. Using `Locale.ROOT` prevents uppercasing rules from depending on the host's default locale.

This is a policy specific to course codes, not a normalization formula for every string. Do not apply it blindly to person names, free text, or identifiers with different rules.

The `Pattern` is compiled once; each validation creates its own matcher. The value object holds no request, tenant, or shared mutable state.

### The Constructor Also Runs When Reading Data

When a converter reads an old string to instantiate `CourseCode`, the validation and normalization above still execute. If legacy data fails the new rules, read operations can fail.

Thus, changing the constructor does not affect only creation APIs. You need a policy for historical data: maintain backward-compatible reads, migrate data, or report diagnosable errors. Never silently turn every invalid code into a default value.

## 4. Immutable Model with ID and Version

```java
public enum CardStatus {
    DRAFT,
    ARCHIVED
}
```

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

import java.util.Objects;
import java.util.UUID;

@Document("learning_cards")
public record LearningCard(
    @Id String id,
    @Version Long version,
    CourseCode code,
    String title,
    CardStatus status
) {

    public LearningCard {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing card ID");
        }
        Objects.requireNonNull(code, "Missing course code");
        Objects.requireNonNull(status, "Missing status");

        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        title = title.strip();
    }

    public static LearningCard draft(CourseCode code, String title) {
        return new LearningCard(
            UUID.randomUUID().toString(),
            null,
            code,
            title,
            CardStatus.DRAFT
        );
    }

    public LearningCard rename(String newTitle) {
        if (status == CardStatus.ARCHIVED) {
            throw new IllegalStateException("Card is already archived");
        }
        return new LearningCard(id, version, code, newTitle, status);
    }

    public LearningCard archive() {
        return new LearningCard(
            id, version, code, title, CardStatus.ARCHIVED
        );
    }
}
```

A `record` has `final` fields and yields a new instance on state changes. In mapping stacks supporting records, the canonical constructor is key metadata for instantiating or reconstituting objects.

`rename()` and `archive()` preserve the read ID and version. They do not increment the version themselves; that belongs to the module's write path.

A nullable `version` is intentional. Do not assign `0L` to every new object just to avoid `null`: in non-primitive version-based detection, `null` and a numeric value carry different meanings.

Records provide only shallow immutability. If you add a mutable collection or object, protect those components with proper design such as defensive copying. A `final` field reference does not make the referenced object immutable.

## 5. Bidirectional Converters for Scalar Representation

### 5.1. Reading a String into a Value Object

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public class CourseCodeReadConverter
        implements Converter<String, CourseCode> {

    @Override
    public CourseCode convert(String source) {
        return new CourseCode(source);
    }
}
```

### 5.2. Writing a Value Object as a String

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class CourseCodeWriteConverter
        implements Converter<CourseCode, String> {

    @Override
    public String convert(CourseCode source) {
        return source.value();
    }
}
```

Inputs and outputs are narrowly scoped. Converters do not call repositories to look up courses and do not alter the card's ID or version.

If you need to check whether a code exists in a catalog, orchestrate that query in a service or a clearly bounded workflow. Putting lookups inside a converter can trigger extra queries per mapped field or element.

### 5.3. Registering with MongoDB Mapping

An illustrative configuration using `MongoCustomConversions.create`:

```java
@Configuration(proxyBeanMethods = false)
class CardConversionsConfiguration {

    @Bean
    MongoCustomConversions mongoCustomConversions() {
        return MongoCustomConversions.create(adapter -> {
            adapter.registerConverter(new CourseCodeReadConverter());
            adapter.registerConverter(new CourseCodeWriteConverter());
        });
    }
}
```

This snippet omits configuration imports and uses Spring Data MongoDB's `MongoCustomConversions`. The configuration class must be loaded; the active mapping converter must use this custom conversions bean.

If the application already configures conversions or constructs its own mapping converter, merge them according to your existing setup. Do not replace the entire existing configuration with just these two converters and drop other domain converters.

`@ReadingConverter` and `@WritingConverter` indicate conversion direction. They do not automatically register both classes across all Spring Data modules, nor do they substitute for JPA's `AttributeConverter`.

## 6. Repository and Save Lifecycle for Immutable Objects

```java
public interface LearningCardRepository
        extends MongoRepository<LearningCard, String> {

    List<LearningCard> findByCode(CourseCode code);

    Slice<LearningCard> findByStatus(
        CardStatus status,
        Pageable pageable
    );
}
```

Common imports are omitted. Queries by `CourseCode` must be verified with the registered mapping/conversions; do not test converters solely by calling them directly.

A proper usage flow always retains the returned instance:

```java
LearningCard fresh = LearningCard.draft(
    new CourseCode(" sdc-101 "),
    "Repository abstractions"
);

LearningCard stored = repository.save(fresh);
LearningCard renamed = stored.rename("Repositories and selective CRUD");
LearningCard updated = repository.save(renamed);
```

`fresh` is the pre-save snapshot. `stored` carries the post-save state returned by the framework, including the version assigned by the module. `updated` is the snapshot to carry forward.

Do not assume the framework can mutate metadata on the original record in place. The `save` return contract must be honored, especially with immutable models or mapping paths returning a replacement instance.

### Error-Prone Pattern

```java
LearningCard fresh = LearningCard.draft(code, title);
repository.save(fresh);
repository.save(fresh.rename("Another title"));
```

The second call still carries the `null` version from the initial fresh snapshot. On a MongoDB repository path that detects it as a new entity, the operation may take the insert branch again and fail with a duplicate ID error.

That is not a reason to remove `version` or generate a new ID on every update. The fix is to use the snapshot returned by `save`, or read the current version and execute the business command on it.

## 7. Newness Detection Is Not an Existence Query

### 7.1. Metadata as the Write-Path Signal

Under default entity-metadata detection, Spring Data may inspect a suitable version property before the ID. Exact behavior must be confirmed for your module and property type.

In this lesson's MongoDB model, `Long version` represents newness via `null`:

| Snapshot | ID | Version | Meaning in design |
| --- | --- | --- | --- |
| Right after `draft()` | Has UUID | `null` | Detected as new |
| Result after successful insert | Keeps ID | Non-null | No longer a new snapshot |
| Result of `stored.rename()` | Keeps ID | Keeps read version | Conditional update by version |
| Reconstructed with old ID and `null` version | Used ID | `null` | Treated as a new entity, even if document may already exist |

The initial version value and increment step depend on the module and property type. Tests should assert essential properties—such as version being populated and advancing after update—rather than hardcoding one number as a universal rule across all stores.

### 7.2. Having an ID Does Not Prove Persistence

A pre-assigned UUID provides a stable identifier for an unsaved object. It cannot answer on its own whether a document exists in the store.

Conversely, a non-null version is also just metadata carried by a snapshot, not a real-time existence check. The document could have been deleted or modified by another process.

Newness detection selects the operation path. ID constraints, version conditions, and responses from the store are what verify actual write effects.

### 7.3. `save` Does Not Have Uniform Semantics Across All Stores

Do not assume every module using pre-assigned IDs performs the exact same kind of upsert. JPA has persist/merge concepts; JDBC and MongoDB have distinct write paths based on state and their respective implementations.

Separate the decision "considered new" from the conclusion "guaranteed newly created". Duplicate-key errors, version conflicts, or transaction failures can still happen.

## 8. Immutability and Optimistic Locking Must Work Together

Immutability protects a Java snapshot from in-place mutation. It does not prevent two processes from reading the same version and producing two conflicting updates.

```text
A reads card version V
B reads card version V
A creates snapshot changing title and saves -> new version
B creates snapshot from V and saves -> conflict must be detected
```

In MongoDB, you must use a version-aware operation path and an appropriately acknowledged write concern to observe failures reliably. Do not assume bulk operations or raw driver calls automatically apply the same lifecycle/versioning as repositories.

After a conflict, never manually increment the version on snapshot B to force a write. If business rules allow retrying, re-read the current state and re-validate the command. For edits coming from a stale form, you may need to report the conflict to the user instead of silently overwriting.

A snapshot with populated audit or version fields does not prove an outer transaction committed. With transactions, consume results at the appropriate completion boundary and handle rollback cases.

## 9. When Is `Persistable` Needed?

If the default mechanism cannot express newness, the application can implement `Persistable<ID>`. When a module uses this mechanism, `isNew()` supplied by the object can override the default ID/version-based check.

This adds responsibility: the application must manage state for newly created objects, objects read from the store, and objects returned after saving.

Do not add `Persistable` just to paper over a duplicate-key error caused by reusing a stale snapshot. In this lesson's primary model, a nullable version already supplies the needed signal.

### Separate Illustration: Unpersisted Newness Flag

The example below uses a separate collection and illustrates explicit newness management only; it does not yet include a version mechanism to guard concurrent updates:

```java
@Document("manual_state_cards")
public final class ManualStateCard implements Persistable<String> {

    @Id
    private final String id;

    private final String title;

    @Transient
    private final boolean newEntity;

    @PersistenceCreator
    public ManualStateCard(String id, String title) {
        this(id, title, false);
    }

    private ManualStateCard(String id, String title, boolean newEntity) {
        if (id == null || id.isBlank()
                || title == null || title.isBlank()) {
            throw new IllegalArgumentException("Invalid ID or title");
        }
        this.id = id;
        this.title = title;
        this.newEntity = newEntity;
    }

    public static ManualStateCard fresh(String id, String title) {
        return new ManualStateCard(id, title, true);
    }

    public ManualStateCard asExisting() {
        return new ManualStateCard(id, title, false);
    }

    @Override
    public String getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    @Override
    @Transient
    public boolean isNew() {
        return newEntity;
    }
}
```

This example uses `Persistable` from `org.springframework.data.domain` alongside `Id`, `Transient`, and `PersistenceCreator` from `org.springframework.data.annotation`. Preserve constructor parameter name metadata as required by your mapping stack.

The constructor designated for reading accepts only stored fields and sets the newness flag to `false`. The `fresh()` factory sets newness to `true`. The internal flag never becomes business data in the document.

Do not put a required transient flag into the persistence constructor assuming the store will supply a value for it. Especially with Java records, every component belongs to the canonical constructor; adding a transient component may require redesigning the instantiation path rather than merely adding an annotation.

### Post-Save State Needs an Explicit Policy

For an immutable object using an explicit flag, saving does not automatically mutate the flag on the original instance to `false`. If the write path does not return a transitioned snapshot, the application needs a step like `asExisting()` after success at the chosen boundary, or an appropriately verified lifecycle mechanism.

Do not mark an instance "existing" before the write operation and keep using it if the write fails. Nor should you treat `isNew() == false` as an existence check or an optimistic locking mechanism.

When receiving DTOs from clients, never trust a client-sent `newEntity` flag to arbitrarily select insert vs. update paths. That decision must belong to business workflows and application-managed state.

## 10. Constructors, Callbacks, and Auditing on Immutable Objects

### 10.1. Constructors Must Serve Both New and Reconstituted Data

The canonical/persistence constructor needs enough parameters to restore a valid snapshot. A creation-only factory may generate new default IDs/versions differing from stored data, so it must not be picked mistakenly for reading.

If a class has multiple constructors or candidate factories, use the persistence-creator designation supported by the module. Do not scatter creator annotations across multiple constructors and rely on framework trial order.

### 10.2. Callbacks Returning a New Instance Must Have Their Return Value Used

In modules supporting entity callbacks, a callback may return a transformed object. With immutable models, returning a modified copy makes more sense than looking for non-existent setters.

Verify that the write path uses the newly returned instance while preserving ID, version, and unchanged fields. A callback normalizing the title that accidentally calls the `draft()` factory would mint a new ID and `null` version, corrupting the operation's semantics.

### 10.3. Auditing Also Imposes Mapping Metadata Requirements

If you add creation/modification timestamps or actor fields to an immutable model, the framework needs a module-supported path to populate that metadata—such as re-instantiation via the corresponding constructor or property accessor.

The application must still use the object returned after saving. Do not inspect metadata on the stale pre-save snapshot and conclude auditing did not run. Likewise, auditing must be enabled with an appropriate actor/time provider; immutability does not configure those automatically.

## 11. Testing Layer by Layer

### 11.1. Unit Testing Value Objects and Immutable Behavior

```java
@Test
void normalizesCourseCode() {
    assertThat(new CourseCode(" sdc-101 ").value())
        .isEqualTo("SDC-101");
}
```

```java
@Test
void renameCreatesSnapshotAndPreservesIdentityMetadata() {
    LearningCard original = new LearningCard(
        "card-a", 5L, new CourseCode("SDC-101"),
        "Old title", CardStatus.DRAFT
    );

    LearningCard renamed = original.rename("New title");

    assertThat(original.title()).isEqualTo("Old title");
    assertThat(renamed.title()).isEqualTo("New title");
    assertThat(renamed.id()).isEqualTo(original.id());
    assertThat(renamed.version()).isEqualTo(original.version());
}
```

These snippets use JUnit Jupiter and AssertJ, with imports omitted. The value `5L` is simply a fixture for an already-versioned snapshot, not a rule for initial versions.

Add cases for invalid codes, blank titles, and renaming an `ARCHIVED` card. Tests must prove business rules and preservation of the old snapshot, not merely that record accessors exist.

### 11.2. Unit Testing Bidirectional Converters

```java
@Test
void convertsCodeToAndFromScalarValue() {
    var writer = new CourseCodeWriteConverter();
    var reader = new CourseCodeReadConverter();
    CourseCode code = new CourseCode("SDC-101");

    String storedValue = writer.convert(code);
    CourseCode restored = reader.convert(storedValue);

    assertThat(storedValue).isEqualTo("SDC-101");
    assertThat(restored).isEqualTo(code);
}
```

This test does not prove the mapping converter registered both converters. It only checks direct conversion logic.

If legacy representations differ from scalar strings, write dedicated migration or backward-compatibility read tests. Do not expect a `String -> CourseCode` converter to understand a differently structured nested document automatically.

## 12. Integration Testing Mapping and Newness on MongoDB

Tests require a real repository, loaded conversions configuration, and a suitable MongoDB test instance. When using a test slice like `@DataMongoTest`, import the converter configuration if it is not already within the test scan scope.

### 12.1. Creating and Updating Using the Returned Snapshot

```java
@Test
void savesImmutableCardAndUsesReturnedVersion() {
    LearningCard fresh = LearningCard.draft(
        new CourseCode("sdc-101"), "Draft"
    );

    LearningCard stored = cards.save(fresh);

    assertThat(fresh.version()).isNull();
    assertThat(stored.id()).isEqualTo(fresh.id());
    assertThat(stored.version()).isNotNull();

    LearningCard updated = cards.save(stored.rename("Renamed"));

    assertThat(updated.id()).isEqualTo(stored.id());
    assertThat(updated.version()).isGreaterThan(stored.version());
    assertThat(cards.findById(updated.id()))
        .contains(updated);
}
```

This test expresses expectations for the immutable model and selected repository path. Do not hardcode the first version value.

### 12.2. Observing the Actual Stored Representation

You can read the raw document with the driver to confirm the `code` field is a string:

```java
Document raw = mongoTemplate.getCollection("learning_cards")
    .find(Filters.eq("_id", stored.id()))
    .first();

assertThat(raw).isNotNull();
assertThat(raw.get("code")).isEqualTo("SDC-101");
```

This snippet uses `org.bson.Document` and `com.mongodb.client.model.Filters`, assuming `stored` came from saving the corresponding fixture. At the same time, reading back via the repository must restore the `CourseCode` accurately.

Testing `findByCode(new CourseCode("sdc-101"))` confirms query parameters are mapped properly as well, rather than testing only document writes.

### 12.3. Conflict Between Two Stale Snapshots

```java
LearningCard left = cards.findById(id).orElseThrow();
LearningCard right = cards.findById(id).orElseThrow();

cards.save(left.rename("Title from A"));

assertThrows(
    OptimisticLockingFailureException.class,
    () -> cards.save(right.rename("Title from B"))
);
```

This example assumes `id` is already seeded, the write path supports versioning, and write concern has appropriate acknowledgment. This is a stale-snapshot check; you do not need random threads just to prove version enforcement.

For the `Persistable` flag, add tests for new objects, reconstituted objects, post-save state, and failed-save state. Verify the raw document contains no internal flag. Those states cannot be inferred solely from tests of the primary versioned model.

MongoDB tests do not automatically roll back like typical JPA tests. Isolate test databases/collections or clean up test data explicitly according to your configuration.

## 13. Common Design Mistakes

| Mistake | Consequence or symptom |
| --- | --- |
| Discarding the `save()` return value | Continues using stale ID, version, or audit metadata |
| Creating an update via the creation factory | Resets ID or newness state |
| Assigning `0L` to `version` on every new instance | May prevent detection as new under nullable-version strategy |
| Converter writes whole root document and drops `version` | Breaks mapping or concurrency mechanisms the design depends on |
| Adding `Persistable` flag without transitioning state after save | Subsequent saves may still be treated as inserts |
| Using a reading constructor that generates a new ID | Reconstituted snapshot loses its stored identity |
| Record holding an unprotected mutable collection | Immutability applies only to the outer reference |
| Catching legacy-data read errors and returning a default object | Masks incompatible data and risks writing bad state back to store |
| Testing converters only directly | Misses custom conversions registration and real mapping/queries |

Do not use a "saved" boolean as proof of commit or current existence. It is application-model state that must be managed alongside store results.

## 14. Orchestrating Services Should Keep Snapshot Contracts Clear

A rename command can follow these steps:

```text
Receive authorized ID and content
    -> read current snapshot
    -> validate business state
    -> create renamed snapshot keeping ID/version
    -> save via repository
    -> use returned snapshot to build response
```

You do not need to manually read and write through converters when mapping is properly registered. Nor should you accept a full entity from a client and trust client-supplied `version` or newness as reflecting store state.

If an API allows clients to supply a `version` to detect edits from a stale screen, enforce an explicit comparison contract. Having a service load the latest record and ignore the client's seen `version` defeats API-boundary conflict detection.

When multiple operations require a transaction, use a transaction manager and a MongoDB deployment capable of supporting that scope. An immutable model and a single `save()` call do not automatically create transactions across multiple documents or datastores.

## 15. Practice Completion Criteria

The practice meets its goals when you can demonstrate:

1. The primary model is immutable, and mutating commands produce new snapshots.
2. IDs remain stable across rename/archive operations; versions are managed by the module.
3. Converters write `CourseCode` as a string and read it back under the defined rules.
4. Mapping actually invokes the converters, including for required query parameters.
5. Objects with pre-assigned IDs are still recognized as new under the chosen policy.
6. Consumers use the returned post-save result rather than reusing the initial fresh snapshot for updates.
7. Version conflicts are detected on the store with appropriate write acknowledgment.
8. If `Persistable` is used, internal flags are not persisted and post-read/post-save/failure states follow clear rules.
9. Constructors and converters have an explicit policy for legacy or invalid data.

These criteria are implementation benchmarks for the practitioner. They cannot be replaced by merely checking that code compiles or that records lack setters.

## 16. Extension Exercise

Add auditing and a multilingual description map to the learning card while keeping the model immutable.

Clarify:

- How the descriptions collection is protected from unintended mutation.
- Through which mapping/callback path audit metadata is populated into the snapshot.
- Whether converters are needed per value or for the whole structure.
- How documents saved before the new field existed will be read.
- Whether `version` and newness state risk being reset when creating copies.

Then compare migrating the aggregate to Spring Data JDBC or an appropriate JPA model. Keep the business requirements, but re-evaluate constructors, annotations, conversions, and save semantics per module. Do not treat the MongoDB example's annotations as a portable contract across all stores.

## 17. Key Takeaways

Immutable design connects constructors, converters, and state metadata into one cohesive contract. A pre-assigned ID does not prove persistence; nullable versions or `Persistable` must be chosen intentionally and verified against the store.

Always retain the snapshot returned after writes, preserve ID/version during business commands, and inspect the actual stored representation. Commons abstractions organize the design, while correctness of mapping, newness, optimistic locking, and auditing must be verified on the specific module's execution path.
