# Designing Immutable Entities and Wither Methods

In Spring Data Neo4j (SDN), entities are Java models representing nodes and relationships in the graph. Conventionally, an entity has a no-arg constructor along with setters so the framework can populate data after creating the object. However, this design allows entity state to be modified from many places and can sometimes leave objects in an incomplete state.

An alternative is designing **immutable entities**: fields are declared **final**, objects are fully initialized via constructor, and no setters are exposed. When an attribute needs to change, the application creates a new instance. Spring Data supports this design through **constructor materialization** and **wither methods**. In SDN, withers are especially useful when Neo4j generates an ID or updates a property after the entity was initially created.

After this lesson, you will be able to:

- Explain how Spring Data creates immutable entities from retrieved data.
- Select appropriate constructors and use **@PersistenceCreator**.
- Write withers following the **with<Property>** convention to update properties without mutating the current instance.
- Map Neo4j-generated IDs and recognize why you must use the entity returned by the repository.
- Design collections and relationships without breaking the immutability of the object graph.

## 1. What Is an Immutable Entity?

An immutable object has state that does not change after the constructor completes. In Java, the common implementation approach is:

- Declare the class **final** if inheritance is not needed.
- Declare state fields as **private final**.
- Initialize all fields in the constructor.
- Do not provide setters that can mutate state.
- When a new state is needed, return a new object containing the updated values.

For example, an immutable **Person** can have an ID and a name:

~~~java
public final class Person {

    private final Long id;
    private final String name;

    public Person(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

Once **Person** is created, external code can only read the ID and name. It cannot call **setName()** to mutate that instance directly. This makes object state more predictable, especially when the same instance is passed across multiple layers of the application.

Immutability also clearly separates two states: the original object and the new object after a change. In return, the application must use the new instance after each update. If a field holds a collection, merely declaring the field **final** is not enough; you need to copy the collection and avoid exposing a modifiable reference.

## 2. How Does Spring Data Create Immutable Entities?

When SDN reads a node from Neo4j, Spring Data must convert property and relationship data into a Java object graph. For immutable entities, the framework cannot instantiate an empty object and call setters. Instead, it selects a **persistence constructor** and passes the mapped values into that constructor.

This process typically involves the following steps:

1. Read the entity's metadata, including labels, properties, ID, and relationships.
2. Select the constructor used to materialize the object.
3. Match values from the Neo4j result to the corresponding constructor parameters.
4. Create a new instance using the constructor.
5. If remaining properties need to be populated after creation, Spring Data attempts to update them via withers or an appropriate property access mechanism.

For a class with only a single constructor, Spring Data can usually select that constructor. If the class has multiple constructors, mark the constructor used for reading data with **@PersistenceCreator**:

~~~java
import org.springframework.data.annotation.PersistenceCreator;

public final class Person {

    private final Long id;
    private final String name;

    public Person(String name) {
        this(null, name);
    }

    @PersistenceCreator
    public Person(Long id, String name) {
        this.id = id;
        this.name = name;
    }
}
~~~

In the example, the one-argument constructor is convenient for business code creating a new person; the constructor annotated with **@PersistenceCreator** is used by Spring Data to materialize stored data, including the ID. Constructor parameters must match the property names and data types mapped by the framework. Keep parameter names identical to property names and enable the compiler option that preserves parameter name metadata (**-parameters**) when needed so Spring Data can discover those names accurately.

**@PersistenceCreator** does not substitute for proper constructor design. If the constructor omits a required property and the class also lacks a setter, wither, or suitable access mechanism to populate it, mapping may fail or produce an incomplete state.

## 3. Wither Methods: Changing State by Creating a New Instance

A **wither** is a method named according to the **with<Property>** convention that accepts a new value and returns a new instance of the same type. The method does not mutate the current instance. Example:

~~~java
public Person withName(String newName) {
    return new Person(this.id, newName);
}
~~~

If you call:

~~~java
Person original = new Person(10L, "An");
Person renamed = original.withName("Bình");
~~~

**original** still has the name **An**; **renamed** is a new instance with the name **Bình**. The two objects can share immutable values, yet no operation modifies the state of **original**.

The naming convention is crucial. For an **id** property, Spring Data can recognize **withId(Long id)** as the wither for that property. For a **version** property, the corresponding method would be **withVersion(...)**. The parameter type must match the property type, and the method must return a new object of the same entity type.

A typical wither:

~~~java
public Person withId(Long newId) {
    return new Person(newId, this.name);
}
~~~

When a property is generated after the original object already exists, Spring Data invokes the wither and continues working with the instance returned by that method. Therefore, a wither must preserve all other fields; if a property is omitted, that data will be lost in the new instance.

## 4. Neo4j-Generated IDs and the withId Wither

A common scenario in SDN is a new node having no ID before being saved. When declaring **@Id** together with **@GeneratedValue**, SDN asks Neo4j to supply the node's identifier. For an immutable entity, the framework cannot assign the ID via a setter. Provide a **withId** wither to receive the generated ID:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public final class Person {

    @Id
    @GeneratedValue
    private final Long id;

    private final String name;

    @PersistenceCreator
    public Person(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Person withId(Long newId) {
        return new Person(newId, this.name);
    }

    public Person withName(String newName) {
        return new Person(this.id, newName);
    }
}
~~~

When creating a new node, the application can initialize the entity with **id == null**. After saving, SDN receives the ID generated by Neo4j and uses **withId** to create an instance carrying that ID. Consequently, always keep the return value from **save()**:

~~~java
Person candidate = new Person(null, "An");
Person saved = personRepository.save(candidate);

Long generatedId = saved.getId();
~~~

**candidate** remains the original instance with a **null** ID; **saved** is the instance representing the persisted state with an ID. If the return value is ignored, calling code may continue using the instance without an identifier and make wrong decisions in subsequent operations.

**@GeneratedValue** in the example uses SDN's default ID generation mechanism. If the system needs a stable business key for exchanging data with other services, store that key as a separate property and add an appropriate uniqueness constraint. Do not treat database-generated internal IDs as public business keys.

## 5. Immutable Entities with Relationships

Entities in SDN often contain relationship fields to represent the object graph. These fields can also be **final**. Accept the collection via constructor, copy it into an unmodifiable collection, and use withers or domain methods to build a new graph when needed.

For example, a person may act in multiple movies:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public final class Person {

    @Id
    @GeneratedValue
    private final Long id;

    private final String name;

    @Relationship(
        type = "ACTED_IN",
        direction = Relationship.Direction.OUTGOING
    )
    private final List<Movie> actedIn;

    @PersistenceCreator
    public Person(Long id, String name, List<Movie> actedIn) {
        this.id = id;
        this.name = Objects.requireNonNull(name);
        this.actedIn = actedIn == null
            ? List.of()
            : List.copyOf(actedIn);
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public List<Movie> getActedIn() {
        return actedIn;
    }

    public Person withId(Long newId) {
        return new Person(newId, name, actedIn);
    }

    public Person withMovie(Movie movie) {
        List<Movie> updated = new ArrayList<>(actedIn);
        updated.add(Objects.requireNonNull(movie));
        return new Person(id, name, updated);
    }
}
~~~

**List.copyOf** creates an unmodifiable copy of the input collection. The **withMovie** method creates a new list, appends the movie, and returns a new **Person**. No changes affect the original list or original entity.

The target node also needs to be modeled as an SDN entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public final class Movie {

    @Id
    @GeneratedValue
    private final Long id;

    private final String title;

    @PersistenceCreator
    public Movie(Long id, String title) {
        this.id = id;
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Movie withId(Long newId) {
        return new Movie(newId, title);
    }
}
~~~

When SDN materializes **Person**, the constructor receives the mapped **actedIn** list. When saving the graph, new node IDs may be generated during the write; each immutable entity with a generated ID needs a way to create a corresponding new instance, such as **withId**. For relationships with their own properties, apply the same principle: the constructor accepts the necessary properties and a wither handles the relationship identifier if mapping requires the framework to assign that identifier.

## 6. Combining Constructors and Withers

Constructors and withers address two different points in an object's lifecycle:

| Mechanism | Role |
|---|---|
| Constructor chosen for persistence | Instantiates the entity from read properties and relationships |
| **@PersistenceCreator** | Explicitly indicates the constructor used to materialize when multiple constructors exist |
| **withId(...)** | Creates a new instance after Neo4j generates an ID |
| **withVersion(...)** | Creates a new instance when the framework updates the version property, if the entity uses optimistic locking |
| **withName(...)** or other domain withers | Creates a new state according to business requirements |

Include known properties in the persistence constructor. Rely on withers only for properties that must be populated or updated after the constructor has run. This clarifies the data source for each field and reduces unnecessary object allocations.

If an entity has **@Version**, the version property must also be mapped with a data type compatible with SDN. For immutable entities, provide a corresponding wither if the version is updated by the framework after instantiation. Do not increment the version manually in business code; version is used to control optimistic locking and detect concurrent updates.

An important note is that a wither is not a setter. The **withId** method must return a new instance; if it mutates fields via reflection or returns **this** when the value should change, the immutable design breaks down and the framework does not receive the new object as expected.

## 7. Common Pitfalls

**Missing a suitable constructor.** Spring Data cannot find a constructor capable of receiving the mapped properties. Check parameter names, data types, and **@PersistenceCreator** when multiple constructors exist.

**No wither for a generated ID.** The entity has **@Id @GeneratedValue** but only **final** fields and no **withId**. SDN cannot update the identifier on an immutable instance. Add a wither following the convention.

**Wither drops other properties.** **withId** only passes the new ID and forgets **name** or relationships. Every wither must reconstruct the object with all state that needs to be preserved.

**Continuing to use the pre-save instance.** Calling code ignores the object returned by **repository.save()**. With immutable entities, assign the returned result to a new variable or replace the managed reference.

**Collections remain modifiable.** A **final List<Movie>** field only prevents reassigning the reference; it does not prevent adding or removing elements. Use an unmodifiable copy such as **List.copyOf** and never return a mutable collection.

**Using a wither like a setter.** Do not place in-place state-mutation logic inside a wither. Create a new instance and leave the original object untouched.

**Forgetting to save the new entity after updating.** Domain methods like **withMovie** return a new object. If you do not capture the result, the changes will not appear in the graph sent to the repository.

## 8. Self-Check

1. Why does constructor materialization fit entities with **final** fields?
2. When should a constructor be annotated with **@PersistenceCreator**?
3. Why should an entity with **@Id @GeneratedValue** provide **withId** if the ID is an immutable field?
4. After calling **repository.save(candidate)**, why do you need to use the returned instance?
5. Why is declaring a collection as **final** insufficient to guarantee immutability?

**Practice Exercise:** Design an immutable **Author** entity with a Neo4j-generated ID, the author's name, and a list of **Book** entities written by the author. Create a persistence constructor accepting all properties, add **withId** to receive the generated ID, and add **withBook** to return a new **Author** with the updated book list. Write a repository to save a new author, then use the returned instance to read the ID. Verify that the original entity still has a **null** ID and its old book list remains unchanged.
