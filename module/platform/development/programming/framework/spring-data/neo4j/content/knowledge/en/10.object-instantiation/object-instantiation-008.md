# How Lombok and Collections Affect Object Identity

Lombok helps reduce boilerplate for getters, setters, constructors, builders, and `equals`/`hashCode` methods. Collections such as `List` and `Set` represent multi-valued properties or relationships between nodes. However, when combining these two mechanisms in Spring Data Neo4j entities, how constructors are generated and how equality is defined can directly affect how the framework instantiates objects, tracks entities, and retains elements in collections.

With `SPRING_DATA_NEO4J`, you must distinguish persistence identity managed by `@Id` from Java object equality. An entity can be identified in Neo4j by its ID yet still have `equals`/`hashCode` implementations unsuitable for `HashSet`. This lesson uses a `Student` with a set of `Course`s to explain the risks and safe design practices.

## 1. Three Mechanisms to Distinguish

When an entity is saved or loaded, three mechanisms participate together while solving different problems:

| Mechanism | Role | Example |
|---|---|---|
| Persistence identity | Identifies a node or relationship in Neo4j and maps it to an entity | `@Id`, `@GeneratedValue` |
| Object equality | Determines whether two Java objects are considered equal | `equals()` and `hashCode()` |
| Collection semantics | Determines how a collection stores, searches, and deduplicates elements | `List`, `Set`, `HashSet` |

`@Id` does not automatically dictate how `equals()` works. Likewise, declaring a field as `Set<Course>` does not make Neo4j create a uniqueness constraint on `Course` nodes. Spring Data Neo4j uses annotations and data types for graph mapping; Java collections use their own rules to manage objects in memory.

For example, a `Student` enrolled in multiple courses:

```mermaid
flowchart LR
    S[Student\nid, name] -->|ENROLLED_IN| C1[Course A]
    S -->|ENROLLED_IN| C2[Course B]
```

The `courses` collection in the entity can be `Set<Course>`. When adding a course, `HashSet` calls `hashCode()` to determine the storage bucket and uses `equals()` to check for duplicates. If the values participating in these two methods change after an element has been added to the Set, the collection may no longer locate the element at its original position.

## 2. How Does Lombok Generate equals and hashCode?

Lombok's `@Data` annotation bundles several features: getters for fields, setters for non-`final` fields, `toString()`, `equals()`, `hashCode()`, and a constructor for required fields. By default, `equals()` and `hashCode()` are generated from all eligible instance fields of the class, including mutable ones like names or relationship collections.

The following example looks concise:

```java
import lombok.Data;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.HashSet;
import java.util.Set;

@Data
@Node("Student")
public class Student {

    @Id
    private String id;

    private String name;

    @Relationship(type = "ENROLLED_IN")
    private Set<Course> courses = new HashSet<>();
}
```

However, `@Data` can introduce several problems:

1. **Mutating hash codes:** if `name`, `id`, or `courses` changes, the hash code can change too. If the object is already in a `HashSet`, it remains stuck in the old bucket.
2. **Relationships participating in equality:** two `Student`s are compared using their entire course collection. Any relationship change can alter `equals()` outcomes.
3. **Recursion across bidirectional relations:** if `Student` holds `Course` and `Course` holds `students`, `equals()`, `hashCode()`, or `toString()` can bounce back and forth between the two objects, causing deep recursion or a `StackOverflowError`.
4. **Overly broad setters:** `@Data` generates setters for `id` and collections. Application code can accidentally overwrite the identifier or replace the collection outside controlled business methods.

Therefore, do not use `@Data` as the default choice for node entities with relationships. Choose individual annotations tailored to the entity's needs.

## 3. Why Changing Identity Breaks a Set

`HashSet` relies on `hashCode()` to place elements into buckets. When calling `contains()` or `remove()`, it computes the current hash code to locate the corresponding bucket.

Consider this example:

```java
Set<Student> students = new HashSet<>();

Student student = new Student();
student.setName("An");
students.add(student);

student.setName("An Nguyen");

boolean found = students.contains(student);
```

If Lombok included `name` in `hashCode()`, changing the name after adding the object can cause `contains()` to return `false`, even though the exact same object is still inside the Set. Calling `remove()` can also fail because the current hash code points to a different bucket.

Another case arises with database-generated IDs. A new entity may have `id == null`; after `save()`, Spring Data Neo4j assigns the internal ID or `elementId` as configured. If `hashCode()` depends on this ID field, the hash code changes after saving. Adding the entity to a `HashSet` before saving and then updating the ID can break collection lookups.

```java
Set<Student> students = new HashSet<>();

Student student = new Student(); // id is still null
students.add(student);

studentRepository.save(student); // ID is assigned to the entity
students.contains(student); // May not be found if hashCode depends on ID
```

Not every entity hits this bug; it happens when fields participating in `hashCode()` change while the object sits inside a hash-based collection. Therefore, equality must be designed alongside the ID assignment lifecycle and how collections are updated.

## 4. Designing Stable Equality for Entities

A solid practice when the application assigns a business ID upfront is to include only that stable ID in `equals()` and `hashCode()`. Exclude relationships and mutable fields from equality.

```java
import lombok.EqualsAndHashCode;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.AccessLevel;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.HashSet;
import java.util.Set;

@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
@EqualsAndHashCode(onlyExplicitlyIncluded = true)
@Node("Student")
public class Student {

    @Id
    @EqualsAndHashCode.Include
    private String id;

    private String name;

    @Relationship(type = "ENROLLED_IN")
    @EqualsAndHashCode.Exclude
    private Set<Course> courses = new HashSet<>();

    @PersistenceCreator
    public Student(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public void enroll(Course course) {
        courses.add(course);
    }
}
```

This example assumes `id` is application-assigned and immutable after creating the entity. `onlyExplicitlyIncluded = true` tells Lombok to include only fields marked with `@EqualsAndHashCode.Include` in equality; `courses` is excluded from equality. The business constructor requires the caller to provide the ID upfront, while the `protected` no-arg constructor supports mapping mechanisms when needed.

If using a Neo4j-assigned internal ID available only after saving, do not blindly copy the example above. While `id` is `null`, multiple new entities could be treated as equal if equality only checks ID; once the ID is assigned, the hash code mutates. You can keep Java's default identity-based equality if domain equality is not required, or use an immutable application-assigned key before placing objects into a Set.

If ID-based equality is needed for entities loaded at different times, clearly define behavior when the ID is not yet assigned. Do not treat two new entities with `null` IDs as the same entity just because neither has been saved yet.

## 5. Relationship Collections and Choosing List vs. Set

In Spring Data Neo4j, relationship collections are typically declared with `@Relationship` on a field holding entities or relationship properties:

```java
@Relationship(type = "ENROLLED_IN")
private Set<Course> courses = new HashSet<>();
```

Choosing the collection depends on semantics:

| Collection | Characteristics | When to Use |
|---|---|---|
| `Set<Course>` | Does not retain elements considered equal by `equals()`/`hashCode()` | When the domain treats each course as appearing at most once in a student's relationships |
| `List<Course>` | Preserves order and allows duplicate elements | When order matters or multiple occurrences need representation |
| `Collection<Course>` | Abstracts the collection type, though an implementation must be chosen at initialization | When the entity API prefers minimal coupling to a concrete collection type |

`Set` does not create a unique constraint in Neo4j. It only deduplicates by Java object equality in JVM memory. If data uniqueness needs to be enforced in the database, design appropriate IDs, constraints, or query patterns.

An important point: if the same two nodes can be connected by multiple relationships of the same type with different contexts, `Set<Course>` can lose information about individual relations at the Java layer. When each relationship carries its own properties, consider `Set<EnrollmentDetails>` or `List<EnrollmentDetails>` with `@RelationshipProperties`; if each enrollment has its own ID and independent business lifecycle, model an intermediate `Enrollment` node.

## 6. Initializing Collections with Lombok Builder

An entity holding a collection should start in a well-defined initial state. If a field is initialized with `new HashSet<>()` while `@Builder` is placed at the class level, the generated builder defaults to `null` when callers omit that field. Lombok provides `@Builder.Default` to preserve the initializer when the builder does not set the field:

```java
@Builder
@Getter
@Node("Student")
public class Student {

    @Id
    private String id;

    private String name;

    @Builder.Default
    private Set<Course> courses = new HashSet<>();
}
```

In real projects, when you need to designate a constructor for Spring Data Neo4j, combine the builder with an explicit constructor mapping rather than relying on constructors synthesized by multiple annotations. The snippet above solely illustrates `@Builder.Default`; do not stack multiple constructor-generating annotations without checking what constructors Lombok actually emits.

If `@Builder` is placed on a constructor instead of the class, that constructor takes responsibility for normalizing the collection:

```java
@Builder
public Student(String id, String name, Set<Course> courses) {
    this.id = id;
    this.name = name;
    this.courses = courses == null
        ? new HashSet<>()
        : new HashSet<>(courses);
}
```

Copying the input collection gives the entity a mutable collection it owns and manages, preventing a builder or caller from passing an unmodifiable collection that blocks the entity from adding relationships later.

`@Singular` can generate convenient builder methods such as `course(course)` and `courses(...)`. However, the collection built by such a builder may be unmodifiable. If the entity needs to add or remove relationships after building, create a mutable copy in the constructor or factory method.

## 7. Lombok Constructors and Entity Instantiation

Spring Data Neo4j must instantiate Java objects when reading nodes and relationships from the database. The framework uses constructor mapping and metadata to pass property values into a constructor or instantiate an object and populate fields/properties afterward depending on the model.

Lombok annotations can alter which constructors exist in bytecode:

| Lombok Annotation | Effect |
|---|---|
| `@NoArgsConstructor` | Generates a no-arg constructor; useful for mutable entities where the framework creates the instance then populates properties |
| `@RequiredArgsConstructor` | Generates a constructor for `final` fields and uninitialized `@NonNull` fields |
| `@AllArgsConstructor` | Generates a constructor accepting all fields; can become a constructor mapping candidate |
| `@Builder` on class | Generates a builder based on fields and may generate a corresponding all-args constructor |
| `@Builder` on constructor | Generates a builder targeting the annotated constructor |

If an entity has multiple constructors, explicitly designate the persistence constructor using Spring Data's `@PersistenceCreator`. Constructor parameters must match mapped properties; parameter names must be retained so the framework identifies each property accurately. When using Lombok, inspect the actual constructors emitted by annotations rather than reading only the concise source code.

Example specifying the persistence constructor:

```java
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.AccessLevel;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

import java.util.HashSet;
import java.util.Set;

@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
@Node("Student")
public class Student {

    @Id
    private String id;

    private String name;

    private Set<Course> courses = new HashSet<>();

    @PersistenceCreator
    public Student(String id, String name, Set<Course> courses) {
        this.id = id;
        this.name = name;
        this.courses = courses == null
            ? new HashSet<>()
            : new HashSet<>(courses);
    }
}
```

This example shows how constructor mapping can normalize collections as the framework builds the entity. When choosing an immutable model, the constructor can receive all properties and return new objects on change; when choosing a mutable model, a no-arg constructor with setters or field access may fit better. Choose one strategy consistent with how entities are constructed across the application.

## 8. toString and Bidirectional Relationships

Lombok `@Data` or default `@ToString` can include relationship collections in the object's string description. If entities reference each other—such as `Student.courses` and `Course.students`—string generation can loop endlessly between the two objects.

You can exclude collections from `toString()`:

```java
@Getter
@ToString(onlyExplicitlyIncluded = true)
public class Student {

    @ToString.Include
    private String id;

    @ToString.Include
    private String name;

    @ToString.Exclude
    private Set<Course> courses;
}
```

Include only short, stable, log-safe fields. Avoid printing the entire graph or sensitive data just for debugging. On entities with bidirectional relationships, excluding collections from `toString()` as well as from `equals()`/`hashCode()` reduces recursion risks and keeps equality independent of the whole graph.

## 9. Best Practices

1. **Avoid default `@Data` on complex graph entities.** Prefer `@Getter`, selective setters, and `@EqualsAndHashCode` with explicitly specified fields.
2. **Exclude relationship collections from `equals()`/`hashCode()`.** Relationships can change after an object has been added to a Set.
3. **Choose a stable ID if equality depends on ID.** The ID must exist before adding the object to hash-based collections and must not change during the object's lifecycle.
4. **Do not treat all new entities with `null` IDs as equal.** If IDs are assigned only on save, define a separate equality strategy or preserve Java's default identity.
5. **Initialize collections explicitly.** Use constructors, factories, or `@Builder.Default` within the proper scope so collections do not unexpectedly become `null`.
6. **Copy input collections when mutable state is needed.** This lets the entity control adding and removing relationships.
7. **Pick `List` or `Set` according to domain rules.** Sets deduplicate via Java equality; Lists preserve order and allow duplicates.
8. **Control constructor mapping.** When Lombok generates multiple constructors, mark the persistence constructor with `@PersistenceCreator`.
9. **Exclude relationships from `toString()`.** Avoid recursion when the graph has bidirectional references.
10. **Use Neo4j constraints for database-level uniqueness.** `Set` is strictly a collection rule inside the JVM.

## 10. Self-Check

1. Why can `@Data` cause an entity's `hashCode()` to change when a relationship collection is updated?
2. What can happen if an entity with a `null` ID is added to a `HashSet` and only later receives an ID from Spring Data Neo4j?
3. When should `@EqualsAndHashCode(onlyExplicitlyIncluded = true)` be used?
4. Does `Set<Course>` create a uniqueness constraint on relationships in Neo4j?
5. What is the difference between `@Builder.Default` and initializing a collection inside a constructor?
6. When an entity has multiple constructors generated by Lombok, what problem does `@PersistenceCreator` solve?
7. Why should relationship collections be excluded from `toString()` and equality when the model has bidirectional relationships?

Lombok and collections make Spring Data Neo4j entities concise and convenient to work with, but they do not replace careful identity and lifecycle design. Let `@Id` manage persistence identity, base equality on an appropriate stable key, and use `Set` only when Java's deduplication rules align with business semantics. Constructors and builders should also initialize collections in a valid state so mapping and relationship updates behave consistently.
