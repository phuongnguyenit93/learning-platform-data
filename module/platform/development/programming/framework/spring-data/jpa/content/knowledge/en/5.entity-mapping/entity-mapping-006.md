# Excluding fields with @Transient and the transient keyword

An entity may need data for in-memory processing that does not need to be stored in the database: a display label, temporary state of an import run, or a computed result that can be regenerated. Jakarta Persistence provides `@Transient` to exclude an attribute from the persistent model. Java also has the `transient` keyword, though its scope is not completely identical to the annotation.

In the **Entity Mapping** chapter of Spring Data JPA, this lesson explains how to use both mechanisms, the effect of field/property access, and how to verify via a save and fresh load. Examples use Java 17 and `jakarta.persistence` imports from Spring Boot 3.

## 1. "Do not store in the database" is a separate decision

A value can pass through multiple mechanisms:

```mermaid
flowchart LR
    E[Thuộc tính của object] --> P[JPA mapping]
    E --> S[Java Object Serialization]
    E --> J[JSON API]
    E --> L[Log và mã ứng dụng]
```

Excluding it from one mechanism does not automatically exclude it from every other mechanism.

For example, `displayLabel` has no database column yet still has a getter, is still used by `toString`, and can be included in JSON by an API. Conversely, a field omitted from JSON can still be a persistent column.

Before adding an annotation, define the goal:

| Goal | Suitable mechanism |
|---|---|
| Not part of the JPA model | `jakarta.persistence.Transient` at the right access position |
| Excluded from default Java serialization | `transient` keyword on the field |
| Not emitted in JSON | DTO or JSON serializer configuration/annotations |
| Not updated via provider SQL yet still read from a column | Column mapping with appropriate write policy |
| Value computed from SQL | Projection, query expression, or specialized mapping |

Do not treat `@Transient` as a general-purpose security annotation.

## 2. @Transient from Jakarta Persistence

Correct import for projects using Jakarta:

```java
import jakarta.persistence.Transient;
```

The annotation marks a field or property as non-persistent. It can be used in entities, mapped superclasses, or embeddables according to the corresponding access model. See [Jakarta Persistence: Transient](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/Transient.html).

Field access example:

```java
@Transient
private String displayLabel;
```

JPA does not treat `displayLabel` as a persistent attribute to read/write as a column or association.

No special data type is needed. A normal `String` can still be `@Transient`, and a complex object is not automatically excluded simply because the provider does not yet know how to map it. If a complex object actually needs to be saved, choose an appropriate mapping instead of marking it `@Transient` to hide an error.

### Easily confused imports

- `jakarta.persistence.Transient`: JPA annotation for Jakarta projects.
- `javax.persistence.Transient`: namespace of older JPA generations.
- `org.springframework.data.annotation.Transient`: Spring Data annotation, which should not be used in place of the JPA annotation read by the provider.
- `java.beans.Transient`: belongs to JavaBeans, not JPA mapping annotations.

An IDE auto-importing a `Transient` name does not prove the right one was chosen.

## 3. Java's transient keyword

The Java keyword placed on a field:

```java
private transient String importSource;
```

In default Java Object Serialization of a `Serializable` class, a `transient` field is not included in the normal state set of the object stream. It is not a command to erase the value from the running object. See [Java Language Specification: transient fields](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.3.1.3).

JPA also excludes Java `transient` fields when the entity uses field access. However, if the entity uses property access, JPA looks at properties via getters; a modifier on the backing field is not a safe substitute for `@Transient` on the property.

The keyword applies only to fields and cannot be placed on a getter as a method modifier.

If the application does not use Java serialization, `transient` can still have meaning for JPA field access, but do not infer that every JSON library or cache follows the same rules as `ObjectOutputStream`.

## 4. Comparison table under field access

| Characteristic | `@Transient` on field | `transient` on field |
|---|---|---|
| What is it? | JPA annotation | Java keyword |
| Excluded from JPA field mapping? | Yes | Yes |
| Automatically excluded from default Java serialization? | No | Yes |
| Can be used on a JPA getter? | Yes | No |
| Automatically hidden from JSON? | Not guaranteed | Not guaranteed |
| Value still exists in current object? | Yes | Yes |
| Automatically recomputed when loading from database? | No | No |

The serialization row assumes the default mechanism without custom `writeObject`/`readObject` or other custom mechanisms. A custom serializer may explicitly write data according to its own rules.

You do not need to add both just to exclude a field from JPA field access. Both `@Transient` and `transient` can be used when you want to clearly express both requirements, provided the team understands they guard different boundaries.

## 5. Access type determines annotation placement

When `Access` is not explicitly declared, the placement of mappings such as `@Id` typically determines the default access strategy in a consistent model:

- Mapping on fields: field access.
- Mapping on getters: property access.

You can declare `@Access` to make the strategy explicit. See [Jakarta Persistence: Access](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/access).

### Field access

```java
@Entity
@Access(AccessType.FIELD)
public class Course {
    @Id
    private Long id;

    @Transient
    private String displayLabel;
}
```

In this example, the provider reads persistent state from fields. A convenience getter does not automatically become a persistent property simply because it is named `getSomething`.

### Property access

```java
@Entity
@Access(AccessType.PROPERTY)
public class Article {

    private Long id;
    private String title;

    protected Article() {
    }

    @Id
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    public String getTitle() {
        return title;
    }

    protected void setTitle(String title) {
        this.title = title;
    }

    @Transient
    public String getDisplayTitle() {
        return "Bài học: " + title;
    }
}
```

The snippet above requires the corresponding `jakarta.persistence` imports. `@Transient` is on the getter because that is where JPA reads properties in the example.

Do not put `@Transient` on the backing field and assume it excludes the getter when using property access. Mixing annotations arbitrarily between fields and getters can lead to undefined or provider-dependent mappings. When you genuinely need to change access for an attribute, use `@Access` per standard rules and verify it.

An overview of the two strategies is in [Hibernate ORM: Access strategies](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#access).

## 6. Complete entity using both mechanisms

File `Course.java`:

```java
package com.example.course;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import java.io.Serializable;

@Entity
@Table(name = "courses")
@Access(AccessType.FIELD)
public class Course implements Serializable {

    private static final long serialVersionUID = 1L;

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @Transient
    private String displayLabel;

    private transient String importSource;

    protected Course() {
    }

    public Course(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void rename(String title) {
        this.title = title;
    }

    public String getDisplayLabel() {
        return displayLabel;
    }

    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }

    public String getImportSource() {
        return importSource;
    }

    public void setImportSource(String importSource) {
        this.importSource = importSource;
    }
}
```

Assume the database supports the `IDENTITY` strategy in the example. A system using sequences or application-assigned IDs can choose another strategy without changing the meaning of the two excluded attributes.

In the JPA model:

- `id` and `title` are persistent.
- `displayLabel` is non-persistent due to `@Transient`.
- `importSource` is non-persistent due to Java `transient` under field access.
- `serialVersionUID` is `static`, so it is not per-instance persistent state.

`Serializable` is added to illustrate the difference with Java serialization later. It does not mandate that every simple entity must use Java object streams in the application.

## 7. Observing a save and fresh load

Suppose:

```java
Course course = new Course("Spring Data JPA");
course.setDisplayLabel("Khóa học nổi bật");
course.setImportSource("demo-import.csv");

entityManager.persist(course);
entityManager.flush();
```

The entity's SQL needs only the corresponding persistent columns. The two non-persistent fields are not turned into columns simply because they hold values in the object.

After flush, the `course` object in memory still retains `displayLabel` and `importSource`. Persist does not clear those fields.

To verify the data actually reloaded:

```java
Long id = course.getId();

entityManager.clear();

Course reloaded = entityManager.find(Course.class, id);
```

With the entity exactly as in the example, the constructor does not assign the two temporary fields and there is no callback regenerating them:

- `reloaded.title` is read from the database.
- `reloaded.displayLabel` is null.
- `reloaded.importSource` is null.

The null values come from creating a new instance without a source restoring those two fields, not a guarantee that every `@Transient` field in every application is always null. Field initializers, constructors, callbacks, or service code may populate them.

## 8. Avoid mischecking the persistence context

A test that easily produces a false conclusion:

```java
entityManager.persist(course);
entityManager.flush();

Course found = entityManager.find(Course.class, course.getId());
```

If the entity is still managed in the same persistence context, `find` can return the very same held instance. Seeing `displayLabel` still populated does not prove it was saved.

Also understand:

- `clear` detaches managed entities from the context; it does not null fields on the original object.
- `detach` preserves the current Java state of the detached object.
- `refresh` updates persistent state, and is not an API guaranteed to reset every temporary field.
- `merge` handles persistent state according to the JPA contract; do not use it as a mechanism to copy all temporary data between objects.
- A `@Transient` cache may retain stale values if application code does not manage its lifecycle properly.

Entity lifecycle and persistent state are specified in the [Jakarta Persistence specification](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1).

## 9. Testing mapping with flush, clear, and metamodel

The example below assumes:

- The project has main configuration and entity scanning covering package `com.example.course`.
- `spring-boot-starter-data-jpa`, `spring-boot-starter-test`, and an appropriate test database are present.
- If using H2 for a practice lab, H2 is on the test classpath.

File `CourseTransientMappingTest.java`:

```java
package com.example.course;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import jakarta.persistence.metamodel.Attribute;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;

@DataJpaTest
class CourseTransientMappingTest {

    @Autowired
    TestEntityManager entityManager;

    @Test
    void reloadsOnlyPersistentState() {
        Course original = new Course("Spring Data JPA");
        original.setDisplayLabel("Khóa học nổi bật");
        original.setImportSource("demo-import.csv");

        entityManager.persistAndFlush(original);
        Long id = original.getId();
        entityManager.clear();

        Course reloaded = entityManager.find(Course.class, id);

        assertNotNull(reloaded);
        assertAll(
                () -> assertNotSame(original, reloaded),
                () -> assertEquals("Spring Data JPA", reloaded.getTitle()),
                () -> assertNull(reloaded.getDisplayLabel()),
                () -> assertNull(reloaded.getImportSource()),
                () -> assertEquals(
                        "Khóa học nổi bật",
                        original.getDisplayLabel())
        );
    }

    @Test
    void excludesTemporaryAttributesFromJpaMetamodel() {
        Set<String> attributes = entityManager.getEntityManager()
                .getMetamodel()
                .entity(Course.class)
                .getAttributes()
                .stream()
                .map(Attribute::getName)
                .collect(Collectors.toSet());

        assertAll(
                () -> assertTrue(attributes.contains("id")),
                () -> assertTrue(attributes.contains("title")),
                () -> assertFalse(attributes.contains("displayLabel")),
                () -> assertFalse(attributes.contains("importSource"))
        );
    }
}
```

The first test avoids re-reading the same managed object. The second test inspects the JPA model instead of inferring solely from whether a column happens to exist in an old schema.

`ManagedType` exposes persistent attributes through the metamodel; see [ManagedType API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/metamodel/ManagedType.html).

@DataJpaTest supports JPA-focused tests with its own test transaction/database setup. When verifying dialect-dependent mappings, also run against the target database; do not use H2 results to conclude every detail of a production schema. See [DataJpaTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/orm/jpa/DataJpaTest.html).

## 10. @Transient does not exclude from default Java serialization

With `Course` in section 6:

- `displayLabel` has JPA `@Transient` but is a regular Java field.
- `importSource` has the `transient` modifier.

A standalone test without starting JPA:

```java
package com.example.course;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import org.junit.jupiter.api.Test;

class CourseSerializationTest {

    @Test
    void distinguishesJpaTransientFromJavaTransient() throws Exception {
        Course original = new Course("Spring Data JPA");
        original.setDisplayLabel("Khóa học nổi bật");
        original.setImportSource("demo-import.csv");

        byte[] bytes;
        try (ByteArrayOutputStream buffer = new ByteArrayOutputStream();
                ObjectOutputStream output =
                        new ObjectOutputStream(buffer)) {
            output.writeObject(original);
            output.flush();
            bytes = buffer.toByteArray();
        }

        Course copy;
        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            copy = (Course) input.readObject();
        }

        assertEquals("Spring Data JPA", copy.getTitle());
        assertEquals("Khóa học nổi bật", copy.getDisplayLabel());
        assertNull(copy.getImportSource());
    }
}
```

The test uses a simple object and self-created data. It does not encourage accepting Java serialization streams from users or serializing entire complex entity graphs over an API.

Default rules for non-static, non-transient fields belong to Java Object Serialization; custom mechanisms can alter the set of written data. See [Java Object Serialization specification](https://docs.oracle.com/en/java/javase/17/docs/specs/serialization/serial-arch.html#serializable-fields).

## 11. JSON is a different contract

A public getter for a `@Transient` field can still be discovered by a JSON serializer. Java `transient` is also not a uniform guarantee across all libraries, visibility configurations, and Hibernate support modules.

If the API must not expose `importSource` or a sensitive temporary value:

- Design a DTO containing only the permitted fields.
- Or use the JSON library's own configuration/annotations and test the response.
- Do not rely solely on JPA `@Transient`.

For example, Jackson has `@JsonIgnore` for rules excluding a property; that is a feature independent of database mapping. See [Jackson property inclusion annotations](https://github.com/FasterXML/jackson-annotations/wiki/Jackson-Annotations#property-inclusion).

Similarly, `@Transient` does not prevent Lombok or `toString` code, logs, debuggers, or a reflection mapper from reading the value. "Non-persistent" does not mean "invisible."

## 12. Do not query JPA using an excluded attribute

If `displayLabel` is not in the JPA metamodel, you cannot write JPQL as if it were a column:

```java
@Query("select c from Course c where c.displayLabel = :label")
List<Course> findByDisplayLabel(@Param("label") String label);
```

This is an invalid example for the presented entity.

A derived query named `findByDisplayLabel` also does not create a column or execute the Java getter to filter in the database. Depending on bootstrap mode and provider, an error may appear during query creation or at execution time. Do not rely solely on Java having a getter with that name.

Sort or Criteria paths to a non-persistent field encounter the same boundary. Query methods operate on the persistent model, not every Java property of the object. See [Spring Data JPA: Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html).

If you need to filter/sort by a derived value:

- Write a query expression from persistent attributes.
- Use a DTO/projection for read results.
- Map a column or generated value when appropriate for the data design.
- Consider provider-specific features and accept their limitations.

Filtering after loading all data may be correct in Java but wrong for pagination, memory, and performance if used as a default substitute.

## 13. Distinguish from read-only columns and SQL formulas

The following configurations are not synonymous with `@Transient`:

```java
@Column(insertable = false, updatable = false)
private String databaseLabel;
```

`databaseLabel` is still a persistent attribute mapped to a column and can be read. The two flags only control whether the provider includes the column in INSERT/UPDATE per mapping. See [Column API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/Column.html).

Hibernate `@Formula` is also a different option: the value is read from a SQL expression specified by the mapping. It is not a field completely omitted from the persistence model. See [Hibernate Formula](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/Formula.html).

Comparison:

| Approach | Source of value | Part of JPA/provider mapping? |
|---|---|---|
| `@Transient` | Assigned or computed by Java code | Not a persistent attribute |
| `transient` + field access | Java code | Not a persistent field |
| Column `insertable/updatable=false` | Database column | Yes |
| `@Formula` | SQL expression | Yes, per Hibernate |
| DTO/projection | Query or mapper | Separate result model |

Do not add `@Transient` just to prevent updating a column that the application still needs to read via JPA.

## 14. Derived values and temporary caches can become stale

Suppose `displayLabel` is computed once from `title`. When `rename` is called, the old label may no longer be accurate. JPA does not track dependency relationships between two fields to automatically recompute a `@Transient` field.

Three design options:

1. Compute in a getter or method on demand if the computation is cheap.
2. Invalidate/recompute the cache in operations that change the related data.
3. Construct DTOs in the service/query layer for each display need.

If using `@PostLoad` to build a cache, remember that data can continue changing after load. The load callback does not replace update logic or per-current-user data.

A "display-only" getter that accesses lazy relationships can also trigger queries or errors when the entity is detached. `@Transient` does not ensure the inputs to a computation are fully fetched and does not solve N+1.

For flags depending on the request or user permissions, a DTO/service context is usually clearer than storing temporary state in an entity shared across a persistence context.

## 15. Changing annotations does not perform migrations

Adding `@Transient` changes the mapping, not a schema modification plan.

If the database already has a `display_label` column:

- The column may still remain in the schema.
- Old data does not disappear with any portable guarantee.
- Other applications or queries might still use the column.
- If the old column is NOT NULL without a suitable default, new INSERTs omitting the column may fail.
- Dropping the column must be decided and executed via an appropriate migration.

Do not use "not seeing the column in a fresh schema" as the sole proof of mapping. For existing schemas, check the JPA metamodel and SQL behavior.

Nor should you re-add a mapping just to work around a constraint error without understanding the migration process.

## 16. Common mistakes

| Mistake | Consequence or how to identify |
|---|---|
| Thinking a field is not saved because `@Column` is absent | Basic attributes can still be mapped by default |
| Wrong `Transient` import | Provider does not recognize the mapping intent |
| Placing annotation on the wrong access side | Provider-dependent mapping or configuration error |
| `transient` backing field under property access | The getter can still belong to the persistent model |
| Save then find in the same context | Reads the same object, mistakenly thinking temporary fields were saved |
| Seeing temporary fields still populated after clear | `clear` does not erase state on the original object |
| Using `@Transient` to hide from JSON | Data can still be exposed via getters |
| Querying/sorting on `displayLabel` | No corresponding persistent path exists |
| Using it in `equals`/`hashCode` | Identity/equality may change after reload or per request |
| Temporary cache not invalidated | Stale derived values |
| Adding `@Transient` and forgetting migration | Constraints or other applications become incompatible |
| Using it to mask mapping of data that should be saved | Data loss upon fresh load |

Not every convenience field belongs in an entity. If it causes the entity to mix request state, API results, and persistence state, consider separating models.

## 17. Selection workflow

1. Does the data need to survive restarts or be queried by the database?
2. If yes, choose the appropriate mapping/schema.
3. If no, does the data genuinely belong to entity behavior or is it only a presentation/request need?
4. Determine field access vs. property access.
5. Use `@Transient` in the right place to express JPA intent.
6. Add `transient` only when there is a corresponding Java serialization requirement or an explicit field-access choice.
7. Verify JSON/logging/mappers as separate contracts.
8. Verify with flush-clear-fresh-load and the metamodel.
9. Review affected queries, sorts, equality, and schema migrations.

Do not infer "no impact" from "no column." A temporary field can still alter application logic, caching, responses, or how objects are compared.

## 18. Practice exercise

1. Create `Course` per the example and save both `title` and the two temporary values on the object.
2. Flush then `find` before `clear`, checking whether the same instance is returned.
3. Clear then reload, comparing persistent state and the two temporary fields.
4. Verify the JPA metamodel does not contain the excluded fields.
5. Run the Java serialization test to distinguish the annotation from the keyword.
6. Write a property-access entity with a derived getter marked `@Transient`.
7. Try writing JPQL targeting a non-persistent field and explain the error.
8. Design a DTO containing only data permitted in the API response.
9. If an old column already exists in the schema, plan a migration rather than assuming the annotation drops the column.

The test snippets in this lesson are instructions for implementation in a learning project, not claims that they have been executed on the reader's environment.

You should be able to answer:

- Why are `@Transient` and `transient` not synonymous across all mechanisms?
- Why does access type determine annotation placement?
- Why do temporary values remain in the object after persist?
- Why is `clear` needed when proving data is not stored?
- Why does `@Transient` not protect JSON or logs?
- Why can a derived query not call a Java getter in the database?
- Why is a read-only column still different from a non-persistent field?
- When should a DTO be used instead of adding temporary state to an entity?

Properly excluding attributes requires defining clear boundaries between JPA, Java serialization, and the API model. With Spring Data JPA, `@Transient` expresses persistence intent while the `transient` keyword carries additional Java semantics; access type and fresh-load verification determine whether their use works as expected.
