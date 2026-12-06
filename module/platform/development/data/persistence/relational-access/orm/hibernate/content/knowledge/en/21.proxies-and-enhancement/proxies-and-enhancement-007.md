# Bytecode Enhancement for Lazy Attribute Loading or Change Tracking in Hibernate

## 1. Concept

Bytecode enhancement is a step that transforms compiled entity classes to add hooks serving Hibernate. It can support lazy basic attribute loading, inline dirty tracking, and bidirectional association synchronization. Typically, a build-time enhancer is configured to run after compilation and before testing/packaging.

```java
@Entity
public class Document {
    @Id
    private Long id;

    private String title;

    @Lob
    @Basic(fetch = FetchType.LAZY)
    @LazyGroup("body")
    private String body;
}
```

## 2. Lazy Basic Attributes

Proxies are typically used for to-one associations and persistent wrappers for collections. Bytecode enhancement extends deferral capabilities to basic fields such as Strings, byte arrays, or LOBs. `@Basic(fetch = LAZY)` is a fetch hint; in Hibernate, enabling lazy initialization enhancement is required for lazy basic fields to work as expected.

When the entity is loaded, Hibernate can fetch id/title first. The first time `getBody()` is called while the Session is open, it can SELECT the `body` column separately. If the field has not been loaded and the Session has closed, accessing it can still throw `LazyInitializationException`. Enhancement does not cross persistence-context boundaries.

## 3. Lazy Groups

`@LazyGroup("body")` places a field into a separate fetch group. Lazy attributes in the same group can be loaded together when one member is accessed. Separate large content from metadata if use cases typically only need metadata. Lazy groups bundle fields on a single entity; batch fetching groups multiple owners/entities and is a different mechanism.

## 4. Inline Dirty Tracking

Snapshot-based dirty checking compares the managed entity's state against a snapshot. When `enableDirtyTracking` is enabled, the enhancer instruments field writes to record which attributes changed. This can reduce comparison work in suitable workloads, though it does not eliminate all snapshots for all data types.

Mutable objects can be mutated internally without reassigning the field, such as `Date.setTime()`. An inline tracker may fail to detect that mutation via a field write. Prefer immutable value objects like `Instant` or assign a new instance. Persistent collections have their own tracking mechanism.

Dirty tracking is not optimistic locking. `@Version` is still used to detect stale updates. `@DynamicUpdate` controls columns in the SQL SET clause; it differs from identifying dirty fields.

## 5. Configuration and Testing

Enable `enableLazyInitialization`, `enableDirtyTracking`, and when needed `enableAssociationManagement` in the Maven or Gradle enhancer. Use a plugin compatible with the Hibernate runtime. Run a clean build, confirm the task runs on the module containing the entities, and ensure the runtime artifact contains the enhanced classes.

Verify lazy fields using `Hibernate.isPropertyInitialized(entity, "body")` before and after the getter, while observing SQL. Verify dirty tracking via integration tests and SQL at flush. Do not let a debugger, logger, or serializer access the field before measurement.

## 6. Limitations

Lazy fields can cause N+1 when read across multiple entities. A fetch plan can still require a field to load early. Association management enhancement does not replace cascade, `orphanRemoval`, owning-side mapping, or database foreign keys. Enhancement does not replace fetch join, EntityGraph, projection, transaction isolation, or `@Version`.

```java
Document document = entityManager.find(Document.class, 100L);
assertFalse(Hibernate.isPropertyInitialized(document, "body"));

String body = document.getBody();

assertTrue(Hibernate.isPropertyInitialized(document, "body"));
```

```java
Product product = entityManager.find(Product.class, 10L);
product.changePrice(new BigDecimal("120.00"));
entityManager.flush();
```

## 7. Principles

- Lazy basic attributes require enhancement and a Session still capable of loading.
- Lazy groups bundle fields on the same entity, not across multiple entities.
- Inline dirty tracking observes field writes; internal mutation of mutable objects requires care.
- `@DynamicUpdate`, `@Version`, and enhancement have distinct responsibilities.
- Inspect build artifacts and measure SQL in integration tests.


## 8. Maven Enhancer Configuration

For Maven, Hibernate provides `hibernate-enhance-maven-plugin`. The plugin must use a version matching the Hibernate ORM runtime.

Example configuration for Hibernate 6.x:

```xml
<properties>
    <hibernate.version>6.6.0.Final</hibernate.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.hibernate.orm.tooling</groupId>
            <artifactId>hibernate-enhance-maven-plugin</artifactId>
            <version>6.6.0.Final</version>
            <executions>
                <execution>
                    <goals>
                        <goal>enhance</goal>
                    </goals>
                    <configuration>
                        <enableLazyInitialization>true</enableLazyInitialization>
                        <enableDirtyTracking>true</enableDirtyTracking>
                        <enableAssociationManagement>true</enableAssociationManagement>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This is an illustrative configuration. When applying it, use the version managed in your project and cross-check the plugin's exact naming/configuration options. Avoid version mismatches between the enhancer and Hibernate dependencies.

The enhancement goal must run after the Java compiler produces classes and before tests/packaging consume the enhanced classes. After configuring:

- Run a clean build to avoid using stale classes.
- Check logs showing the plugin processed the entities.
- Run integration tests against the enhanced class output.
- Ensure the final artifact contains the enhanced classes.

Do not merely see the plugin in `pom.xml` and conclude the enhancer ran.

## 9. Gradle Enhancer Configuration

Hibernate has a Gradle plugin supporting enhancement. Groovy DSL example:

```groovy
plugins {
    id 'java'
    id 'org.hibernate.orm' version '6.6.0.Final'
}

dependencies {
    implementation 'org.hibernate.orm:hibernate-core:6.6.0.Final'
}

hibernate {
    enhancement {
        enableLazyInitialization = true
        enableDirtyTracking = true
        enableAssociationManagement = true
    }
}
```

If the project uses Kotlin DSL, block syntax may differ in property access, yet the corresponding options keep the same meaning. Follow the Gradle plugin documentation for your exact Hibernate version.

### 9.1. Do Not Let Plugin and Dependency Versions Drift

Risky configuration examples:

- The `hibernate-core` dependency uses one version.
- The enhancer plugin uses a different incompatible version.
- CI runs a plugin differing from local configuration.
- The runtime artifact contains classes enhanced by an older tool.

Manage versions consistently via a version catalog, property, or project dependency management. When upgrading Hibernate, verify both the enhancer plugin and integration tests.

### 9.2. Incremental Builds and Stale Classes

If the build tool fails to re-enhance classes after a configuration or entity change, stale output can make results unpredictable. When enabling enhancement for the first time, run a clean build and confirm the enhancement task actually runs.

Do not manually edit bytecode output inside the build directory. Update source/config and let the build tool regenerate artifacts.

## 10. Checking Whether a Lazy Attribute Is Initialized

Hibernate provides the API:

```java
import org.hibernate.Hibernate;

Document document = entityManager.find(Document.class, 100L);

boolean bodyLoaded =
    Hibernate.isPropertyInitialized(document, "body");
```

If the `body` field has not been loaded, the result can be `false`. After reading:

```java
String body = document.getBody();

boolean bodyLoadedAfter =
    Hibernate.isPropertyInitialized(document, "body");
```

the result usually changes to `true`.

A JPA API can check load state:

```java
import jakarta.persistence.PersistenceUnitUtil;

PersistenceUnitUtil util =
    entityManager.getEntityManagerFactory()
                 .getPersistenceUnitUtil();

boolean loaded = util.isLoaded(document, "body");
```

`Hibernate.isPropertyInitialized` is a Hibernate-specific API; `PersistenceUnitUtil.isLoaded` belongs to Jakarta Persistence. They are useful for integration tests and diagnostics, yet initialized state should not be used as a business condition.

### 10.1. Checking SQL Before and After Access

An integration test should:

1. Open a fresh persistence context.
2. Load the entity using a query that does not request the lazy attribute.
3. Verify the property is not initialized.
4. Read the lazy field.
5. Verify the property is initialized.
6. Inspect SQL to confirm the additional query selects only the needed attribute group.

Tests must run with enhanced classes and suitable fixtures. If the test framework already loaded the field before assertions or the entity resides in a reused context, the test will no longer verify lazy loading.

### 10.2. Checking Lazy Groups

If there are two groups `content` and `metadata`, check each property:

- Load entity: both groups are uninitialized if the query does not request them.
- Read `content`: the content group is loaded.
- Check metadata: still uninitialized if separated into its own group with no other fetch plan.
- Read `checksum`: the metadata group is loaded.

Inspect SQL to confirm which fields appear in each SELECT. Do not rely solely on query counts, as caches and other attributes can affect them.

## 11. Testing Inline Dirty Tracking

There is no need to directly invoke internal interfaces/hooks generated by the enhancer to prove the feature works. Observe behavior via integration tests and SQL.

You can check:

- Does the entity emit an UPDATE when a field changes?
- Does leaving the entity unchanged avoid an UPDATE?
- Which fields are marked dirty when modifying multiple attributes?
- Do mutable types have internal mutations that the tracker fails to detect?
- Does `@DynamicUpdate` restrict SQL SET to only the needed columns?
- Does `@Version` increment properly on update?

Do not infer from a single-column UPDATE that inline dirty tracking is definitely enabled; `@DynamicUpdate`, mappings, and provider behavior also affect SQL shape.

### 11.1. Benchmarking Snapshot vs. Inline Dirty Tracking

A benchmark should compare two builds on the same dataset/workload. Measure:

- Flush duration.
- CPU spent in dirty checking.
- Allocations and heap usage.
- Number of managed entities.
- Number of attributes per entity.
- Percentage of entities actually modified.
- Value types, especially mutable types.
- SQL and number of columns updated.

Inline tracking can help when the persistence context is large and entities have many attributes, though it is not always faster. Small use cases with few entities may see no significant benefit.

## 12. How Do Enhancement and @DynamicUpdate Work Together?

```java
@Entity
@DynamicUpdate
public class InventoryItem {

    @Id
    private Long id;

    private String name;

    private Integer quantity;

    private BigDecimal unitPrice;
}
```

When the application only changes `quantity`, two decisions remain separate:

1. Enhanced dirty tracking helps determine that `quantity` changed.
2. `@DynamicUpdate` allows the UPDATE statement to write only the dirty column rather than writing more columns.

Illustrative SQL:

```sql
UPDATE inventory_item
SET quantity = ?
WHERE id = ?;
```

Without `@DynamicUpdate`, Hibernate can still know which field is dirty, yet the default SQL may include more columns depending on the update strategy. Conversely, `@DynamicUpdate` does not require inline dirty tracking; Hibernate can determine dirty state via snapshots.

Many combinations of dirty fields can generate many SQL shapes. This affects statement caches and batching. Do not enable it merely to make SQL shorter; benchmark and inspect execution plans.

## 13. Enhancement Does Not Eliminate Proxies

Bytecode enhancement and proxies are often mentioned together, yet they are not one single mechanism.

- Proxies can represent unloaded entity associations.
- Persistent collection wrappers defer loading collections.
- Enhanced entities can intercept attribute access and support field-level lazy loading.
- Hibernate can combine these mechanisms depending on association type, mapping, and version.

Enabling enhancement does not mean all proxies disappear. An entity can still be referenced through a proxy; collections can still use wrappers.

### 13.1. Lazy To-One Associations

Enhancement can support lazy loading for certain to-one associations without relying entirely on traditional subclass proxies. However, exact mapping and annotation requirements have changed across Hibernate versions.

Some older projects may encounter `@LazyToOne(LazyToOneOption.NO_PROXY)` in legacy configurations. Before adding this annotation to a new project, check the documentation for your exact major version; do not copy old configurations mechanically.

### 13.2. Runtime Class Is Not a Domain Contract

An entity's runtime class can be affected by proxies, enhancement, inheritance, and classloaders. Do not write domain logic depending on generated class names or inspect runtime classes to decide whether a field is loaded.

Use supported load/initialized state APIs when testing, and normal entity APIs in business logic.

## 14. Enhancement Does Not Replace a Fetch Plan

Lazy attribute loading allows deferring a field, yet a query can still request eager fetching. If a use case needs `body`, actively fetch it via query/projection or read the field within the transaction. Enhancement does not know on its own which use case needs the content.

For associations, continue using fetch-plan tools:

- `JOIN FETCH`.
- `@EntityGraph`.
- Batch fetching.
- Subselect fetching.
- DTO projection.
- Paginated queries for large collections.

**Enhancement controls how an entity supports loading/tracking; the fetch plan decides which data must be present in the use case.**

### 14.1. Lazy Attributes Can Cause N+1

```java
List<Document> documents = entityManager.createQuery(
    "select d from Document d",
    Document.class
).getResultList();

for (Document document : documents) {
    process(document.getBody());
}
```

If `body` is unloaded and no suitable batching mechanism applies, accessing each entity can emit an extra SELECT per document. That is N+1 at the attribute level.

If all bodies are needed, consider a query fetching them per use case or suitable projection/streaming. If only a small fraction needs `body`, lazy loading can save data transfer. Measure both statement count and total bytes.

## 15. Lazy Attributes and DTO Projections

If an endpoint only needs title and creation date, there is no need to load the entity body:

```java
public record DocumentRow(Long id, String title) {}
```

JPQL projection:

```java
List<DocumentRow> rows = entityManager.createQuery(
    "select new com.example.DocumentRow(d.id, d.title) " +
    "from Document d order by d.id",
    DocumentRow.class
).getResultList();
```

The projection selects only needed values and avoids materializing full entities. It is usually a clean choice for lists/reports.

Lazy attributes are useful when a use case still needs a managed entity yet only occasionally accesses a large field. DTO projections are useful when only display data is needed and entity lifecycle is unnecessary.

Do not use lazy loading as an excuse to return entities directly over an API and let the serializer decide which fields to read.

## 16. Lazy Loading and Serialization/Logging

A serializer walking every getter can trigger lazy attributes:

```java
return objectMapper.writeValueAsString(document);
```

If the serializer reads `body`, it can trigger additional SELECTs. If the Session is closed, `LazyInitializationException` may occur.

Similarly:

```java
log.debug("Document={}", document);
```

If `toString()` prints `body`, logging will load the content. Keep `toString()` short, printing only IDs and small allowed fields.

API responses should use DTOs, with services loading the exact fields inside transactions. This keeps API data boundaries clear and prevents serializers from arbitrarily expanding entity graphs.

## 17. Build Enhancement in Multi-Module Projects

A configuration that works locally is insufficient if CI or production artifacts fail to run the enhancer.

Check the pipeline:

1. Hibernate dependency and enhancer plugin share matching compatible versions.
2. Enhancement is enabled for the exact features needed.
3. The task/plugin runs after compile and before test/package.
4. Tests use the enhanced class output.
5. The deployed artifact contains the enhanced classes.
6. No module/entity sits outside the enhancer's scope.
7. Clean builds yield results consistent with incremental builds.

If entities reside in a `domain-persistence` module while the application is in `web-app`, ensure the enhancer runs on the module producing the entity classes. Configuring the plugin only in the application module does not necessarily transform classes already packaged in another dependency JAR.

If a library containing entities is built separately, the pipeline producing that library must perform enhancement or follow a clearly designed enhancement process.

## 18. Limitations and Costs to Consider

- **Adds a build step:** plugin/version mismatches or inconsistent configs between developer machines and CI can cause hard-to-reproduce bugs.
- **Runtime depends on enhanced classes:** if entity classes are not processed by the enhancer, features needing enhancement may not behave as expected.
- **Lazy loading can generate extra queries:** reading lazy fields in a loop can produce N+1; if most use cases need the field, separate loading can cost more.
- **Mutable value limits:** internal object mutations without reassigning the reference may not be detected simply by an inline tracker.
- **Does not replace concurrency control:** dirty trackers do not create version columns, lock database rows, or prevent lost updates.
- **Does not replace association lifecycle:** association management enhancement does not automatically add cascade, orphan removal, or database FKs.
- **Hibernate dependency:** lazy group annotations and enhancer plugins are Hibernate extensions; not every JPA provider supports them identically.

## 19. Diagnosing When Enhancement Does Not Work as Expected

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `@Basic(fetch = LAZY)` still fetches the column immediately | Classes not enhanced or query requests field | Check build log, artifact, fetch plan |
| Reading lazy field throws `LazyInitializationException` | Context closed before field was loaded | Read inside transaction or query DTO |
| Reading one lazy field loads several other fields | Fields share the same lazy group | Check `@LazyGroup` and SQL |
| Lazy field emits N+1 | Accessing field sequentially across many entities | Measure SQL; use suitable query/projection |
| Mutable object changes are not persisted | Internal mutation creates no field write | Use immutable type or assign new instance |
| Entity emits no UPDATE despite field edits | Dirty tracking/build enhancement or lifecycle issue | Check managed state, flush, and class output |
| SQL UPDATE includes many columns | `@DynamicUpdate` not enabled or different update strategy | Distinguish dirty tracking from SQL shape |
| Adding child leaves inverse side out of sync | Association management disabled or wrong helper/mapping | Check enhancer and owning side |
| Changed enhancement config yet tests behave identically | Incremental build kept old classes | Clean build and inspect classpath |
| Works locally but lazy fails in CI | Plugin configured only in another module | Check module holding entities and CI tasks |
| Proxies still appear after enhancement | Enhancement does not eliminate all proxies | Inspect associations and actual fetch mechanism |

### 19.1. Investigation Order for Lazy Basic Attributes

1. Check `@Basic(fetch = LAZY)` annotation and property name.
2. Check enhancer enables `enableLazyInitialization`.
3. Run a clean build and inspect enhancement task logs.
4. Confirm runtime classes come from enhanced output/artifacts.
5. Verify queries do not have an entity graph/fetch plan requesting the field.
6. Prevent getters from being called by mappers, loggers, or debuggers.
7. Observe SQL and `Hibernate.isPropertyInitialized`.

### 19.2. Investigation Order for Dirty Tracking

1. Confirm `enableDirtyTracking` is enabled.
2. Confirm the entity is managed.
3. Confirm transaction and flush occur.
4. Check whether code reassigns the field or only mutates an object internally.
5. Distinguish marking an entity dirty from the column count in SQL UPDATE.
6. Check whether bulk DML, read-only transactions, or detached entities alter execution flow.

## 20. Hands-On Exercise A — Lazy Loading Document Content

A `document` table has 100,000 rows. Each row has a small title and a CLOB body averaging 200 KB. The list screen only needs ID and title; the detail screen needs content.

### Requirements

1. Declare `body` with `@Basic(fetch = FetchType.LAZY)`.
2. Place `body` in its own lazy group.
3. Enable lazy initialization in the enhancer.
4. Write a test confirming the field is uninitialized after `find()`.
5. Read `body` while the Session is open and verify the field becomes initialized.
6. Measure SQL count and data volume for the list screen versus the detail screen.

Suggested mapping:

```java
@Entity
@Table(name = "document")
public class Document {

    @Id
    private Long id;

    private String title;

    @Lob
    @Basic(fetch = FetchType.LAZY)
    @LazyGroup("body")
    private String body;

    public String getTitle() { return title; }
    public String getBody() { return body; }
}
```

The list screen does not access `body`, so lazy loading can avoid reading the CLOB column. The detail screen accesses the field inside the transaction, prompting Hibernate to load the body group. If the list endpoint serializes entities and inadvertently calls `getBody()`, the benefit is lost.

## 21. Hands-On Exercise B — Inline Dirty Tracking and Mutable Values

```java
@Entity
public class ScheduleEntry {

    @Id
    private Long id;

    private Date scheduledAt;

    public void postponeInPlace(long millis) {
        scheduledAt.setTime(millis);
    }

    public void reschedule(Date next) {
        scheduledAt = new Date(next.getTime());
    }
}
```

Questions:

1. Why might `postponeInPlace()` not be recognized by the inline tracker as a field assignment?
2. Why is `reschedule()` easier for the enhancer to observe?
3. Is there a data type better suited than mutable `Date` for timestamps?
4. Does enabling dirty tracking replace `@Version`?

Suggested answers:

- The `scheduledAt` reference is not reassigned; only the inner object is mutated.
- The method assigns a new instance to the field, creating an instrumentable field write.
- `Instant` is an immutable value type, better suited for points in time.
- No. Dirty tracking identifies changed fields; `@Version` detects concurrent updates.

## 22. Hands-On Exercise C — Distinguishing Enhancement, Dynamic Update, and Optimistic Locking

```java
@Entity
@DynamicUpdate
public class InventoryItem {

    @Id
    private Long id;

    @Version
    private long version;

    private String name;

    private int quantity;
}
```

Assume the enhancer enables both lazy initialization and dirty tracking.

### Requirements

1. State the responsibility of inline dirty tracking.
2. State the responsibility of `@DynamicUpdate`.
3. State the responsibility of `@Version`.
4. If only `quantity` changes, describe the SQL update that can be generated.
5. If another transaction updated the entity earlier, which mechanism detects the stale update?

Suggested answers:

- Inline dirty tracking records that `quantity` changed.
- `@DynamicUpdate` allows SQL SET to contain only columns needing updates.
- `@Version` adds a version condition to the UPDATE and detects conflicts.
- All three mechanisms cooperate without replacing one another.

## 23. Principles to Remember

- **Bytecode enhancement transforms compiled entity classes** to add persistence capabilities such as lazy attribute loading and inline dirty tracking.
- **`@Basic(fetch = LAZY)` allows deferring basic attributes**, yet requires appropriate enhancement in Hibernate to fulfill that goal.
- **`@LazyGroup` groups lazy attributes**; accessing one member can load attributes in the same group.
- **Lazy loading requires a persistence context still capable of serving queries.** Enhancement does not allow loading fields after the Session has closed.
- **Lazy attributes do not eliminate N+1.** Reading lazy fields in a loop can generate extra queries per entity.
- **Inline dirty tracking records field writes**, helping Hibernate know which attributes changed.
- **Mutations inside mutable objects may not produce field writes**; prefer immutable value objects or assign new instances.
- **`@DynamicUpdate` and inline dirty tracking have distinct responsibilities.** One tracks dirty state, the other shapes SQL SET.
- **Dirty tracking does not replace `@Version` or transaction isolation.** It does not automatically protect against concurrent updates.
- **Association management enhancement does not replace cascade, orphan removal, or foreign key constraints.**
- **The build must run the enhancer on the right module/entity classes**, and the runtime artifact must contain enhanced classes.
- **Measure SQL, property state, and performance on real workloads.** Do not conclude a feature works solely from annotations or config files.

Bytecode enhancement is useful when large fields need deferral or when reducing change-tracking overhead on entities with many attributes. Choose lazy groups based on data usage, use inline tracking with awareness of mutable values, and keep enhancement distinct from fetch plans, dynamic updates, and optimistic locking. When build pipelines and transaction boundaries are well controlled, these capabilities help Hibernate work more efficiently while maintaining predictable data behavior.
