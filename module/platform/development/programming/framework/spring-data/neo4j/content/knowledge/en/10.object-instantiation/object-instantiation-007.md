# equals, hashCode, toString, and Relationship Recursion Risks

Entities in Spring Data Neo4j typically hold both node properties and relationships to other entities. When Java generates `equals()`, `hashCode()`, or `toString()` by inspecting every field, seemingly simple methods can end up traversing the entire object graph. If relationships form cycles, calls can loop infinitely, causing a `StackOverflowError` or making `HashSet` and `HashMap` operations behave unpredictably.

In a graph model, a `Person` can act in many `Movie`s, while each `Movie` references many `Person`s. Consequently, you must clearly define entity identity and control which fields participate in these Java methods. This lesson explains how to design `equals`, `hashCode`, and `toString`, how to use Lombok safely, and how to test for relationship cycles.

## 1. Why Are Graph Entities Prone to Problems?

Suppose a Java model has two classes referencing each other:

```java
public class Person {
    private String code;
    private Set<Movie> movies;
}

public class Movie {
    private String code;
    private Set<Person> cast;
}
```

A `Person` object holds a set of `Movie`s; each `Movie` in that set holds that same `Person` in `cast`. This forms a cycle:

```text
Person -> Movie -> Person -> Movie -> ...
```

If `Person.toString()` prints all `movies`, and `Movie.toString()` prints the entire `cast`, calling `toString()` loops back to the starting object and keeps going indefinitely. Automatically generated `equals()` or `hashCode()` using all fields can follow the same cycle.

Graphs in Neo4j naturally contain cycles; that is completely normal. The problem occurs when the Java model recursively traverses all relationships without bounding scope. An entity usually only needs to represent node identity and state; not every relationship has to participate in equality comparison or string representation.

## 2. Roles of the Three Methods

| Method | Purpose | Risk of Including All Relationships |
|---|---|---|
| `equals(Object)` | Determines whether two objects are considered equal | Deep graph traversal, recursion, or comparing too much data |
| `hashCode()` | Produces a hash code for `HashSet`, `HashMap`, and similar structures | Recursion; hash code mutates when properties or relationships change |
| `toString()` | Generates a string for logging, debugging, and display | Prints the entire graph, causing recursion, oversized logs, or leaking unneeded data |

Because these three methods serve different purposes, they should not mechanically share the exact same field list. `equals` and `hashCode` must adhere to Java's contracts. `toString` should stay concise, focusing on attributes useful for debugging.

## 3. Java's equals and hashCode Contract

If two objects are equal according to `equals`, they must have the same `hashCode`. The converse is not required: two unequal objects may still share the same hash code.

Key rules of `equals`:

- Reflexive: `x.equals(x)` must return `true`.
- Symmetric: if `x.equals(y)` is `true`, `y.equals(x)` must also be `true`.
- Transitive: if `x.equals(y)` and `y.equals(z)` are `true`, `x.equals(z)` must be `true`.
- Consistent: results do not change across invocations as long as the compared data does not change.
- Comparing with `null` must return `false`.

`hashCode()` must also remain consistent while data used to compute the hash code does not change. In particular, once an object has been added to a `HashSet` or used as a key in a `HashMap`, `hashCode()` must never change while it resides in that structure. If the hash code changes, the collection may fail to locate the element in its original bucket.

## 4. Choosing Entity Identity Before Writing equals

Before implementing `equals` and `hashCode`, decide what makes a node represent the same entity.

### Using an Immutable Business Key

If the domain has a unique code that stays constant throughout the entity's lifecycle, you can use it as the comparison key. For example, an application-assigned `personCode` that never changes after creation and has a unique constraint in Neo4j.

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

@Node("Person")
public class Person {
    @Id
    @GeneratedValue
    private Long id;

    private final String personCode;
    private String name;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
    private Set<ActingCredit> actingCredits = new HashSet<>();

    public Person(String personCode) {
        this.personCode = Objects.requireNonNull(personCode);
    }

    // equals and hashCode based on personCode.
}
```

With this approach, two `Person` objects with the same `personCode` are considered to represent the same person, even when loaded in two separate queries. `personCode` must be genuinely unique within its scope. If the code is only unique per tenant or source system, the comparison key must include the corresponding namespace.

Do not use `name`, `email`, or mutable attributes as the comparison key. When that attribute changes, two objects can change equality status and `hashCode` can change while the object sits inside a `HashSet`.

### Using a Neo4j-Generated ID

Another option is comparing by the ID generated when the entity is saved. However, a new entity's ID is typically `null` before persistence completes. If two new entities both have `id == null`, a naive `Objects.equals(id, other.id)` treats them as equal even though they are two distinct unsaved entities.

Furthermore, if `hashCode()` is based on ID, the hash value changes after Neo4j assigns the ID. An object added to a `HashSet` prior to saving may no longer be found after saving.

Therefore, an immutable business key is usually easier to manage if the domain provides one. If you must rely on auto-generated IDs, design entity behavior clearly before and after saving, and avoid placing unsaved entities into hash-based collections while their ID can still change.

## 5. Implementing equals and hashCode with an Immutable Key

The example below uses `personCode` as identity. Relationships are excluded from both methods:

```java
import java.util.Objects;
import java.util.Set;
import java.util.HashSet;

public class Person {
    private final String personCode;
    private String name;
    private Set<ActingCredit> actingCredits = new HashSet<>();

    public Person(String personCode, String name) {
        this.personCode = Objects.requireNonNull(personCode);
        this.name = name;
    }

    public String getPersonCode() {
        return personCode;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (other == null || getClass() != other.getClass()) return false;
        Person person = (Person) other;
        return personCode.equals(person.personCode);
    }

    @Override
    public int hashCode() {
        return personCode.hashCode();
    }
}
```

This illustrates the core of an example entity; when using SDN, add `@Node`, `@Id`, constructors, and accessors per your project's mapping. The example checks exact class equality before casting to avoid asymmetric comparisons if subclasses define their own identity.

`personCode` is `final`, so it cannot change after object creation. Both `equals` and `hashCode` rely solely on the same key. Adding or removing relationships or changing `name` does not alter the identity or hash code of `Person`.

If using Lombok, you can explicitly declare which fields participate in comparison:

```java
import lombok.EqualsAndHashCode;
import lombok.Getter;
import lombok.Setter;

import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

@Getter
@Setter
@EqualsAndHashCode(onlyExplicitlyIncluded = true)
public class Person {
    @EqualsAndHashCode.Include
    private final String personCode;

    private String name;

    private Set<ActingCredit> actingCredits = new HashSet<>();

    public Person(String personCode) {
        this.personCode = Objects.requireNonNull(personCode);
    }
}
```

With `onlyExplicitlyIncluded = true`, only fields marked with `@EqualsAndHashCode.Include` participate. This reduces the risk of relationships or mutable fields accidentally entering the comparison. Confirm that the selected key is truly immutable and unique.

## 6. When Using Auto-Generated IDs: Handling Unsaved Entities

If no suitable business key exists and entities must be compared by Neo4j-assigned ID, you must handle the unassigned-ID case. A common pattern is treating two distinct instances as equal only when IDs are non-null, while keeping `hashCode` constant per class:

```java
@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (other == null || getClass() != other.getClass()) return false;

    Person person = (Person) other;
    return id != null && id.equals(person.id);
}

@Override
public int hashCode() {
    return getClass().hashCode();
}
```

With this approach, two unsaved entities with `null` IDs are not considered equal unless they are the exact same instance. Once IDs are assigned, entities with the same ID are equal. `hashCode` does not change during save, though multiple instances of the same class share the same hash code, increasing collisions in hash collections. This is a trade-off to understand clearly, not a universal default for every model.

Additionally, `equals` results can change when ID transitions from `null` to a generated value. Thus, avoid putting unsaved entities into a `HashSet` or using them as `HashMap` keys before persistence completes. If collections must hold entities prior to saving, an immutable business key is usually more suitable.

## 7. Do Not Include Relationships in equals and hashCode

Consider a `Person` with `actingCredits`, where each `ActingCredit` points to a `Movie`, and `Movie` may contain a list of `Person`s or relationships leading back to the original person. If `equals` or `hashCode` traverses these fields, comparing a single person could traverse nearly the entire graph.

Potential issues:

- `StackOverflowError` due to reference cycles.
- Slow equality checks or hashing when the graph is large.
- Equality results changing when relationships are added or removed.
- `HashSet` failing to locate an element after fields participating in the hash change.
- Two entities representing the same node being treated as unequal simply because different subsets of relationships were loaded.

Keep `equals` and `hashCode` focused on node identity. If a business operation needs to compare two sets of relationships, write a dedicated method for that logic, explicitly bounding the relationship types and attributes to compare. Never turn entity identity comparison into a whole-graph comparison.

## 8. Designing toString Without Traversing the Graph

`toString()` is primarily meant for debugging and logging. A short string containing the ID, business key, and a few descriptive properties is usually enough.

```java
@Override
public String toString() {
    return "Person{" +
        "personCode='" + personCode + '\'' +
        ", name='" + name + '\'' +
        '}';
}
```

Do not print `actingCredits`, `movies`, or nested relationship objects. If you need the relationship count for debugging, you can print the size instead of printing the entire graph:

```java
@Override
public String toString() {
    return "Person{" +
        "personCode='" + personCode + '\'' +
        ", name='" + name + '\'' +
        ", actingCreditCount=" + actingCredits.size() +
        '}';
}
```

Even calling `actingCredits.size()` should only be done when the collection is initialized and accessing it is safe in the current context. For entities with large graphs, omit the count altogether to keep `toString` cheap and predictable.

Include in `toString` only properties permitted to appear in logs. Do not print passwords, tokens, sensitive personal data, or information log readers do not need for diagnostics.

## 9. Using Lombok Safely with SDN Entities

Lombok's `@Data` synthesizes getters, setters, `equals`, `hashCode`, and `toString`. By default, `equals`, `hashCode`, and `toString` include many fields of the class, including relationships. On graph entities, this easily leads to recursion and unintended graph comparisons.

Example to avoid:

```java
@Data
@Node("Person")
public class Person {
    @Id
    @GeneratedValue
    private Long id;

    private final String personCode;

    @Relationship(type = "ACTED_IN")
    private Set<ActingCredit> actingCredits = new HashSet<>();
}
```

Instead, declare the generated behaviors explicitly:

```java
import lombok.EqualsAndHashCode;
import lombok.Getter;
import lombok.Setter;
import lombok.ToString;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

@Getter
@Setter
@ToString(onlyExplicitlyIncluded = true)
@EqualsAndHashCode(onlyExplicitlyIncluded = true)
@Node("Person")
public class Person {
    @Id
    @GeneratedValue
    private Long id;

    @EqualsAndHashCode.Include
    @ToString.Include
    private final String personCode;

    @ToString.Include
    private String name;

    @Relationship(type = "ACTED_IN")
    private Set<ActingCredit> actingCredits = new HashSet<>();

    public Person(String personCode) {
        this.personCode = Objects.requireNonNull(personCode);
    }
}
```

This example assumes `personCode` is an immutable, unique key assigned upon entity creation. Relationships have neither `@EqualsAndHashCode.Include` nor `@ToString.Include`, so they are excluded from Lombok-generated methods. If the entity's key is an ID generated after saving, apply the dedicated strategy from the previous section instead of naively including an ID that might be `null`.

Another approach is keeping `@Data` while adding `@EqualsAndHashCode.Exclude` and `@ToString.Exclude` to every relationship. However, explicitly declaring getters/setters and including only needed fields is usually easier to control when an entity has many relations.

## 10. Testing Recursion Risks and Hash Collections

Create a small graph in memory or from test data:

The snippet assumes the test classes have `addMovie` and `addActor` methods connecting the two objects; these methods merely illustrate creating an in-memory reference cycle.

```java
Person person = new Person("PER-001", "An");
Movie movie = new Movie("MOV-001", "Example");

person.addMovie(movie);
movie.addActor(person);

System.out.println(person);
System.out.println(person.hashCode());
```

If `toString` or `hashCode` traverses relationships in both directions, the call can loop back to the original object. After fixing the methods to use only the node key, these calls no longer depend on graph structure.

Verify hash stability when adding relationships:

```java
Set<Person> people = new HashSet<>();
Person person = new Person("PER-001", "An");

people.add(person);
int hashBefore = person.hashCode();

person.addMovie(new Movie("MOV-001", "Example"));

int hashAfter = person.hashCode();
boolean stillFound = people.contains(person);
```

With an immutable key, `hashBefore` and `hashAfter` are equal, and `stillFound` is `true`. This test helps catch accidentally including relationships or mutable fields in `hashCode`.

## 11. Best Practices

1. Define entity identity before writing `equals` and `hashCode`.
2. Prefer an immutable, unique business key assigned upon creation if the domain offers a suitable key.
3. If using auto-generated IDs, handle unsaved entities explicitly and keep `hashCode` stable across collection lifecycles.
4. Do not include relationships or mutable collections in `equals` and `hashCode`.
5. Print only IDs, business keys, and a few concise properties in `toString`.
6. Avoid `@Data` on SDN entities unless you control all generated methods.
7. With Lombok, use `onlyExplicitlyIncluded = true` and explicitly mark required fields.
8. Test `HashSet`/`HashMap` behavior after saving entities and after mutating relationships.

## 12. Self-Check

1. Why can two `Person` entities with the same relationship data loaded in two different queries still represent the same node?
2. Which contract requires two equal objects to have the same `hashCode`?
3. Why can using an auto-generated ID in `hashCode` cause a `HashSet` to lose an entity after saving?
4. How does a `Person -> Movie -> Person` cycle affect an automatically generated `toString()`?
5. Why can `@Data` be unsuitable for SDN entities with many relationships?
6. Which fields does `@EqualsAndHashCode(onlyExplicitlyIncluded = true)` restrict?
7. When debugging relationship counts, why is printing `actingCredits.size()` safer than printing the whole collection, and when should even the count be omitted?
