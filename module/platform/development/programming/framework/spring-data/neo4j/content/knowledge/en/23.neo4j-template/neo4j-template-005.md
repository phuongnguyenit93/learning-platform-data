# saveAs and Fluent Save to Limit Written Data

In Spring Data Neo4j (SDN), the **save(entity)** command saves the entity along with its related entities according to the mapping. This works well when the application wants to synchronize the entire graph segment represented by the entity. However, some operations only need to write a few properties or a single relationship branch. If you still use **save(entity)** with an object holding only partial data, the application may inadvertently write an incomplete graph state.

**Neo4jTemplate** provides two ways to restrict the write scope: **saveAs(...)** uses a static projection or a dynamic predicate to select properties and relationships; fluent save starts with **save(DomainType.class)** and accepts an entity or projection via **one(...)** or **all(...)**. These APIs clearly describe which part of the graph is written in each use case.

## Example model

Suppose the application manages employees. A person has an identifier code, full name, email, active status, department, and a set of skills:

~~~java
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String employeeCode;

    private String fullName;
    private String email;
    private Boolean active;

    @Relationship(type = "WORKS_IN")
    private Department department;

    @Relationship(type = "HAS_SKILL")
    private Set<Skill> skills = new LinkedHashSet<>();

    protected Person() {
    }

    public Person(String employeeCode, String fullName, String email) {
        this.employeeCode = employeeCode;
        this.fullName = fullName;
        this.email = email;
    }

    public String getEmployeeCode() {
        return employeeCode;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }

    public Boolean getActive() {
        return active;
    }

    public Department getDepartment() {
        return department;
    }

    public Set<Skill> getSkills() {
        return skills;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }

    public void setDepartment(Department department) {
        this.department = department;
    }

    public void setSkills(Set<Skill> skills) {
        this.skills = skills;
    }
}
~~~

The two referenced entities:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Department")
public class Department {

    @Id
    private String code;

    private String name;

    protected Department() {
    }

    public String getCode() {
        return code;
    }

    public String getName() {
        return name;
    }
}
~~~

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Skill")
public class Skill {

    @Id
    private String code;

    private String name;

    protected Skill() {
    }
}
~~~

With this entity, **neo4jTemplate.save(person)** can save Person's properties and related entities through **department** and **skills**. If a use case only changes the email, writing the entire graph may be unnecessary. If a use case only updates Person and Department, the Skill list may fall outside the change scope.

## save(entity) and saveAs(entity, projectionType)

**save(entity)** saves an instance together with its mapped related entities. This API expresses the intent to save the entity graph according to the full model:

~~~java
Person saved = neo4jTemplate.save(person);
~~~

**saveAs(entity, projectionType)** takes the source entity and a projection type. The projection defines which properties and relationships SDN includes in the save operation. Example of a projection containing only code, full name, and email:

~~~java
public record PersonContactProjection(
    String employeeCode,
    String fullName,
    String email
) {
}
~~~

Calling **saveAs**:

~~~java
PersonContactProjection savedProjection =
    neo4jTemplate.saveAs(person, PersonContactProjection.class);
~~~

Property names in the projection must match the source entity's properties. In the example, the projection includes **employeeCode**, **fullName**, and **email**; **active**, **department**, and **skills** do not belong to this projection. Therefore, the operation is scoped to the data declared in the projection.

A projection can be an interface or a DTO. An interface projection declares getters for the properties to include:

~~~java
public interface PersonContactView {

    String getEmployeeCode();

    String getFullName();

    String getEmail();
}
~~~

Then use the interface type itself as the projection:

~~~java
PersonContactView savedView =
    neo4jTemplate.saveAs(person, PersonContactView.class);
~~~

With class-based projections, the DTO or record needs properties named to match the entity. With interface projections, getter names must map accurately to the source properties. Do not add computed properties that do not exist on the entity if the purpose is to use the projection as a write template.

## Multi-level projections for writing relationships

Projections do not only select properties on the root node. They can describe relationships and properties of related nodes. Suppose an operation needs to update Person together with their department, without writing the Skill list:

~~~java
public interface PersonWithDepartmentProjection {

    String getEmployeeCode();

    String getFullName();

    DepartmentProjection getDepartment();

    interface DepartmentProjection {
        String getCode();
        String getName();
    }
}
~~~

Using this projection when saving:

~~~java
PersonWithDepartmentProjection saved =
    neo4jTemplate.saveAs(
        person,
        PersonWithDepartmentProjection.class
    );
~~~

Because the projection includes **department**, SDN can process the **WORKS_IN** relationship and Department's **code** and **name** properties according to the mapping. **skills** does not appear in the projection, so it stays outside the update scope of this operation.

If you want to update properties of a related entity, you must include that relationship property in the projection. Including only Person fields without a **getDepartment()** getter does not describe the Department branch to be saved. For relationships with **@RelationshipProperties**, you must also account for the relationship-properties entity in the projection structure if you want to write properties on the relationship itself.

Multi-level projections can also represent collections:

~~~java
import java.util.Set;

public interface PersonWithSkillsProjection {

    String getEmployeeCode();

    Set<SkillProjection> getSkills();

    interface SkillProjection {
        String getCode();
        String getName();
    }
}
~~~

The projection above describes Person and the **skills** branch. When using it, ensure the source object holds the complete list of Skills to retain. If the collection was only partially loaded, synchronizing that branch may remove relationships absent from the object. Projections limit write scope, but they do not automatically know what data was omitted from a collection you chose to include in the projection.

## saveAs with a dynamic predicate

When the fields to write vary by use case, you can use the **saveAs(entity, includeProperty)** overload. The second parameter is a predicate receiving **PropertyPath** and **Neo4jPersistentProperty**; the predicate decides which property paths are included in the saved graph. This acts like a dynamic projection.

Example of writing only employee code, full name, and email:

~~~java
import java.util.Set;

Set<String> allowedPaths = Set.of(
    "employeeCode",
    "fullName",
    "email"
);

Person saved = neo4jTemplate.saveAs(
    person,
    (path, property) -> allowedPaths.contains(path.toDotPath())
);
~~~

**path.toDotPath()** represents the property path in dot notation. Thus you can also select nested properties:

~~~java
import java.util.Set;

Set<String> allowedPaths = Set.of(
    "employeeCode",
    "fullName",
    "department",
    "department.code",
    "department.name"
);

Person saved = neo4jTemplate.saveAs(
    person,
    (path, property) -> allowedPaths.contains(path.toDotPath())
);
~~~

In the second example, the predicate includes the root **department** property and Department's properties. When you want to write an association, you must allow the association property itself, not just the properties inside the related node. This lets SDN know that the relationship branch falls within the write scope.

You can check by metadata instead of strings alone:

~~~java
import java.util.Set;

Person saved = neo4jTemplate.saveAs(
    person,
    (path, property) ->
        property.isIdProperty()
            || Set.of("fullName", "email").contains(property.getName())
);
~~~

This example always includes the ID in scope and additionally selects the two properties **fullName** and **email**. When writing predicates by property name, note that nested entities may have properties with the same name. If you need to distinguish paths, check **path.toDotPath()** instead of only **property.getName()**.

**saveAs** with a dynamic predicate is suitable when property selection rules depend on the operation type or update permissions. However, whitelists should be managed centrally and tested. An overly permissive predicate can bring back relationships that the use case intended to exclude.

## Fluent save with domain type and projection

The fluent save API lets you specify the domain type first, then execute saving a projection or an entity:

~~~java
PersonContactProjection contact = new PersonContactProjection(
    "E-01",
    "Lan Nguyen",
    "lan@example.test"
);

PersonContactProjection saved =
    neo4jTemplate.save(Person.class).one(contact);
~~~

**save(Person.class)** specifies the domain type to which the projection belongs. **one(contact)** saves a single instance. The projection type must have a valid relationship to the domain type—meaning a projection of Person or Person itself; passing an unrelated type can lead to undefined results.

Fluent save also supports saving a collection of instances:

~~~java
import java.util.List;

List<PersonContactProjection> contacts = List.of(
    new PersonContactProjection("E-01", "Lan Nguyen", "lan@example.test"),
    new PersonContactProjection("E-02", "Minh Tran", "minh@example.test")
);

List<PersonContactProjection> savedContacts =
    neo4jTemplate.save(Person.class).all(contacts);
~~~

In both examples, the projection contains three properties, so the save operation follows that projection. Fluent save does not automatically infer a restricted field list if you pass a full entity. To restrict written data, pass an appropriate projection.

Note that the result of **one(...)** or **all(...)** may be a new object created during mapping. Use the returned instance after saving, especially when SDN updates generated IDs or builds a result projection.

## Choosing between saveAs and fluent save

| Need | Suitable API | Meaning |
|---|---|---|
| Save an entity with its full mapped graph | **save(entity)** | Uses the entire entity graph |
| Save an entity with a static projection | **saveAs(entity, Projection.class)** | Projection defines properties and relationships |
| Select properties with a dynamic condition | **saveAs(entity, predicate)** | Predicate decides which property paths are included |
| Save a single projection for a known domain type | **save(Domain.class).one(projection)** | Fluent save for one instance |
| Save multiple projections of the same domain type | **save(Domain.class).all(projections)** | Batch fluent save |
| Save multiple entities with a static projection | **saveAllAs(entities, Projection.class)** | Saves a collection of entities per projection |
| Save multiple entities with a dynamic predicate | **saveAllAs(entities, predicate)** | Saves a collection of entities with the same property selection rule |

The **saveAs** overloads and fluent save both use projections to shape the graph being written, but their API entry points differ. **saveAs** takes the source entity and then chooses a projection type or predicate. Fluent save starts with the domain type and then accepts projections/entities via **one** or **all**.

## Partial data loading and the risk of relationship deletion

Projections restrict which properties and relationships are included in a write operation. However, they do not replace managing complete data for the branches you choose to update.

Suppose the database currently contains:

~~~text
(Person E-01)
  ├──[:HAS_SKILL]──> (Java)
  ├──[:HAS_SKILL]──> (Cypher)
  └──[:HAS_SKILL]──> (Spring Data Neo4j)
~~~

If the application loads Person and only two of the three Skills, yet uses a projection containing **getSkills()** to save, SDN treats the collection in the projection as the state of the managed branch. The relationship to the unloaded Skill may be removed from the graph after synchronization.

Therefore, follow these principles:

1. Only include a relationship in a projection when the use case truly intends to manage that branch.
2. If a projection includes a relationship collection, load all elements that must be kept before saving.
3. If only changing a property on the root node, choose a projection without relationships or use a predicate allowing only that property.
4. If you need to update a related node, include the association and the properties to write in the projection.
5. Do not use a restricted projection object as a full entity for a subsequent **save()** call.

The returned projection is generally not as fully hydrated as the source entity. Do not hold onto a projection object and reuse it as the complete data source for another write operation. If the business flow needs to transition to a broader write operation, reload the aggregate with all necessary relationships or construct the source object from complete data.

## Transactions and update boundaries

**Neo4jTemplate** participates in Spring-managed transactions when called inside an appropriate **@Transactional** method. You can combine multiple related operations in one transaction:

~~~java
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonUpdateService {

    private final Neo4jTemplate neo4jTemplate;

    public PersonUpdateService(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    @Transactional
    public PersonContactProjection updateContact(Person person) {
        return neo4jTemplate.saveAs(
            person,
            PersonContactProjection.class
        );
    }
}
~~~

Transactions ensure statements within the same transaction commit or roll back together. They do not automatically determine which properties to write, nor do they load missing relationships. Selecting projections and ensuring sufficient source data remain the responsibility of the use case.

For concurrent modifications, narrow projections can reduce the scope of affected data, but they do not replace conflict handling mechanisms. If multiple requests update the same node or relationship, consider optimistic locking, version checks, or synchronization rules suited to the model.

## API versions to know

Projection-based save APIs were introduced across multiple SDN versions:

| API | Starting version |
|---|---|
| **saveAs(entity, Projection.class)** | SDN 6.1 |
| Fluent save **save(Domain.class).one(...)** and **.all(...)** | SDN 6.1.3 |
| **saveAllAs(entities, Projection.class)** | SDN 6.1 |
| **saveAs(entity, predicate)** | SDN 6.3 |
| **saveAllAs(entities, predicate)** | SDN 6.3 |

When a project uses an older version, check the resolved **Neo4jTemplate** and **Neo4jOperations** APIs before using these overloads. Do not upgrade a single Spring Data module on your own without verifying compatibility with Spring Boot and other Spring Data modules.

Official API documentation:

- [Neo4jTemplate API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
- [Neo4jOperations API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jOperations.html)
- [Spring Data Neo4j Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)

## Common pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Calling **save(entity)** when only writing a few properties | The entire mapped graph may participate in synchronization | Use **saveAs** or fluent save with a narrow projection |
| Projection uses getter names not matching entity properties | SDN fails to map the desired properties | Name getters to match the exact source properties |
| Wanting to write Department while projection only has Person properties | Related relationship and node fall outside projection scope | Add association getter and nested projection |
| Predicate allows only child properties and omits root association | Relationship branch is not included in write scope as intended | Allow the association property as well |
| Using a partially loaded relationship collection in a write projection | May lose unloaded links | Load the full branch before saving or exclude the branch from the projection |
| Using a returned projection as a full entity | Subsequent save may overwrite with missing data | Reload the full aggregate before a broader write operation |
| Fluent save passed a type not belonging to the domain | Mapping outcome may be undefined | Use a domain type and projection with a valid relationship |
| Ignoring the object returned from save | Missing IDs or data updated by SDN in the result | Continue using the returned instance |
| Using an overly broad predicate | Unexpected properties/relationships get written | Use a path whitelist and test each use case |

## Practice exercises

With a Person entity having **employeeCode**, **fullName**, **email**, **department**, and **skills**, perform the following:

1. Save a full Person using **neo4jTemplate.save(person)** and identify the nodes and relationships written.
2. Create a projection containing only **employeeCode**, **fullName**, **email**.
3. Use **saveAs(person, PersonContactProjection.class)** and explain which part of the graph falls within the projection scope.
4. Create a multi-level projection including **department.code** and **department.name**.
5. Use a dynamic predicate to allow only **employeeCode**, **fullName**, and **email**.
6. Use fluent save with **neo4jTemplate.save(Person.class).one(projection)**.
7. Save a collection of projections using **.all(...)** and compare with **saveAllAs(...)**.
8. Create a Person with three Skills but load only two Skills; try saving a projection with **skills** on a test database and observe the impact.
9. Write a test verifying that a projection without **skills** does not include that branch in the write operation.
10. Write a test verifying that a projection with **skills** must receive all links that should be retained.

**saveAs** and fluent save help define the graph write boundary using static projections or dynamic predicates. Choose properties and relationships to match each use case, ensure complete data is loaded for every branch included in the projection, and use the object returned after saving. This approach keeps write operations clearly scoped and reduces transferring and synchronizing unnecessary parts of the graph.
