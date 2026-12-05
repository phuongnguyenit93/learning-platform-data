# Entity Missing ID, Relationship Missing Identity, or Invalid Metadata

## Objectives

After this lesson, you will be able to:

- Recognize why a node entity requires an identifier field recognized by SDN.
- Choose appropriately between auto-generated IDs, application-generated UUIDs, and business IDs.
- Understand the role of @Version when an entity uses a pre-assigned business ID.
- Distinguish node IDs from internal relationship IDs.
- Properly declare @RelationshipProperties, @RelationshipId, and @TargetNode.
- Spot invalid mapping metadata such as importing the wrong @Id, missing target nodes, or declaring the wrong relationship direction.
- Use Cypher to find legacy data missing IDs, having duplicate keys, or missing required properties.
- Build a mapping verification checklist before saving entities and relationships.

## 1. Why Identity Matters in Spring Data Neo4j

Spring Data Neo4j (SDN) maps Java objects to nodes, relationships, and properties in Neo4j. To update the right node when the application calls repository.save(entity), SDN must know which node that object represents.

The identifier field is the bridge between the object and the node. SDN uses it to:

- Identify the corresponding node when reading data.
- Detect whether an entity is new or already exists.
- Create or update the node upon saving.
- Track optimistic locking state if the entity has @Version.
- Preserve existing relationships when writing back the mapped graph.

An entity missing an ID or having an ID that SDN does not recognize can cause save operations to fail, unexpectedly create new nodes, or update the wrong node.

Relationships add another layer of metadata. For a relationship mapped to a class with properties, SDN needs to know which relationship instance already exists so it can update safely without accidentally replacing another relationship or losing properties. Therefore, a @RelationshipProperties class has specific requirements for @RelationshipId and @TargetNode.

Distinguish three concepts:

| Concept | Meaning |
|---|---|
| Node ID | Identifies a Java entity corresponding to a node |
| Relationship ID | Internal identifier of a relationship used by SDN to track the link |
| Business ID | Stable domain key such as customer code, SKU, or team code |

A Business ID can be the node ID chosen by the application. The Relationship ID managed by SDN is not a domain business ID for the link and should not be used as a business code.

## 2. Declaring an ID for a Node Entity

A class mapped to a node must have an identifier field recognized by SDN via the @Id annotation.

Example:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.annotation.Version;

@Node("Customer")
public class Customer {

    @Id
    private String customerCode;

    @Version
    private Long version;

    private String displayName;

    protected Customer() {
    }

    public Customer(String customerCode, String displayName) {
        this.customerCode = customerCode;
        this.displayName = displayName;
    }

    public String getCustomerCode() {
        return customerCode;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

In this example, customerCode is the business ID. The application must provide a non-null value when creating a Customer. Calling save with an unassigned customerCode leaves SDN without a key to identify the node.

Do not simply name a field id and assume SDN automatically treats it as the key. Declare @Id explicitly. Use the annotation from SDN or Spring Data Commons; do not mistakenly import JPA's jakarta.persistence.Id or javax.persistence.Id.

If upgrading from Neo4j-OGM or older SDN versions, audit legacy annotations such as @GraphId, @NodeEntity, and @RelationshipEntity. Modern SDN uses @Id, @Node, @Relationship, and @RelationshipProperties; do not mix the two annotation systems in the same mapping model.

Two commonly used valid imports are:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
~~~

or:

~~~java
import org.springframework.data.annotation.Id;
~~~

SDN's @Id annotation integrates with Spring Data Commons. An annotation with the same name from another persistence framework does not automatically carry the same meaning for SDN.

## 3. Choosing the Right ID Strategy

SDN supports the following common identification strategies:

| Strategy | Declaration | Value comes from | Notes |
|---|---|---|---|
| Internal ID | @Id @GeneratedValue on Long | Neo4j | Internal ID, not a business key |
| Internal element ID | @Id @GeneratedValue on String | Neo4j | Maps Neo4j 5+ elementId |
| Application-generated UUID | @Id @GeneratedValue(UUIDStringGenerator.class) on String | Application/SDN | Suitable when a more stable surrogate key is needed |
| Business ID | @Id on an application-assigned field | Application | Must be stable, unique, and paired with @Version |

@GeneratedValue must be placed on the same field as @Id. Do not place @GeneratedValue on a different field expecting SDN to use it as the key. For custom ID types, verify that the type is directly supported by SDN or has an appropriate converter.

### Using a Neo4j-Assigned Internal ID

~~~java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    protected Product() {
    }

    public Product(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }
}
~~~

When creating a new Product, leave id null. SDN uses the default ID generator to retrieve the internal ID from Neo4j. Prefer Long over long here because null clearly indicates the entity has not been assigned an ID yet.

Do not manually assign an internal ID to this field. Also avoid using internal IDs as public codes in APIs, exported files, or external systems. Internal IDs are tied to the database lifecycle and are not durable business identifiers.

### Using an Application-Generated UUID

~~~java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.UUIDStringGenerator;

@Node("Product")
public class Product {

    @Id
    @GeneratedValue(UUIDStringGenerator.class)
    private String id;

    private String name;

    protected Product() {
    }

    public Product(String name) {
        this.name = name;
    }

    public String getId() {
        return id;
    }
}
~~~

UUIDStringGenerator generates a String UUID on the application side. This is an application-generated surrogate key, distinct from the default String ID that maps Neo4j's elementId.

When running multiple application instances, a custom generator must have a strategy to prevent ID collisions across the whole system. An in-memory AtomicInteger counter is only unique within one instance and resets on restart; do not use it for distributed IDs without a shared allocation mechanism.

### Using a Business ID

If the system already has a stable business code, it can serve as the ID:

~~~java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Team")
public class Team {

    @Id
    private String teamCode;

    @Version
    private Long version;

    private String name;

    protected Team() {
    }

    public Team(String teamCode, String name) {
        this.teamCode = teamCode;
        this.name = name;
    }

    public String getTeamCode() {
        return teamCode;
    }

    public Long getVersion() {
        return version;
    }
}
~~~

A business ID is assigned as soon as the object is constructed. Looking only at the ID, SDN cannot tell whether the object is a new entity or one already loaded from the database. Therefore, SDN requires a @Version field when using a business ID. Version distinguishes new vs. existing state and enables optimistic locking.

SDN manages the version value and increments it on updates. Do not set a new version manually in business code or custom mappings. If two transactions concurrently update the same entity starting from the same version, the later update may receive an OptimisticLockingFailureException; reload the entity with the new version and reprocess according to application rules.

### Enforcing Uniqueness in the Database

The @Id annotation describes identity to SDN. Protect business IDs with a uniqueness constraint in Neo4j so other write paths such as direct Cypher or imports cannot create duplicate keys either.

~~~cypher
CREATE CONSTRAINT team_code_unique IF NOT EXISTS
FOR (t:Team)
REQUIRE t.teamCode IS UNIQUE
~~~

Before creating a constraint on a database that already contains data, check and clean up nodes missing teamCode or having duplicate values. Constraint creation fails if existing data violates the condition.

## 4. Immutable Entities and Auto-Generated IDs

For mutable entities, SDN can write the generated ID back into the field. For immutable entities with a final ID field, the application must allow SDN to create a new instance carrying the ID after saving, typically via a wither method.

Condensed example:

~~~java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Article")
public class Article {

    @Id
    @GeneratedValue
    private final Long id;

    private final String title;

    public Article(String title) {
        this(null, title);
    }

    private Article(Long id, String title) {
        this.id = id;
        this.title = title;
    }

    public Article withId(Long newId) {
        if (newId.equals(this.id)) {
            return this;
        }

        return new Article(newId, title);
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
~~~

If an immutable entity lacks an appropriate setter or wither for an auto-generated ID, SDN has no way to return an updated instance with the new ID under that object model. When diagnosing failures, check the constructor, persistence creator, and ability to instantiate a new instance.

With an immutable business ID, the constructor must accept a valid business ID. No ID-generating wither is needed when the application already supplies the key before saving.

## 5. Plain Relationships Do Not Need a Separate ID Class

If a relationship has no domain properties, map the nodes at both ends directly:

~~~java
import java.util.List;

import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Team")
public class Team {

    @Id
    private String teamCode;

    @Version
    private Long version;

    @Relationship(
        type = "HAS_MEMBER",
        direction = Relationship.Direction.OUTGOING
    )
    private List<Person> members;
}
~~~

Here, each Person element is the node at the other end of the relationship. There is no need to create a relationship properties class just to attach an ID to the link.

Neo4j manages internal relationship identity automatically. The application does not need a separate business ID field if the relationship merely represents a simple link.

## 6. Relationships with Properties Require Dedicated Metadata

When a relationship carries data such as role, joinedAt, weight, or createdBy, use a class annotated with @RelationshipProperties.

In this class, SDN requires:

- One @RelationshipId field to track the relationship's internal ID.
- Exactly one @TargetNode field pointing to the node at the other end.
- Remaining fields representing the application's relationship properties.

The node at the other end also needs its own identity. For example, Person using an application-generated UUID:

~~~java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.UUIDStringGenerator;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue(UUIDStringGenerator.class)
    private String id;

    private String displayName;

    protected Person() {
    }

    public String getId() {
        return id;
    }
}
~~~

Example:

~~~java
import java.time.Instant;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long relationshipId;

    private String role;

    private Instant joinedAt;

    @TargetNode
    private Person person;

    protected Membership() {
    }

    public Membership(Person person, String role, Instant joinedAt) {
        this.person = person;
        this.role = role;
        this.joinedAt = joinedAt;
    }

    public Person getPerson() {
        return person;
    }

    public String getRole() {
        return role;
    }

    public Instant getJoinedAt() {
        return joinedAt;
    }
}
~~~

The Team entity declares the relationship:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Team")
public class Team {

    @Id
    private String teamCode;

    @Version
    private Long version;

    @Relationship(
        type = "HAS_MEMBER",
        direction = Relationship.Direction.OUTGOING
    )
    private List<Membership> memberships = new ArrayList<>();

    protected Team() {
    }

    public Team(String code) {
        this.teamCode = code;
    }

    public List<Membership> getMemberships() {
        return memberships;
    }
}
~~~

The relationship is modeled in the Team → Person direction. The person field has @TargetNode so SDN knows the target endpoint. The relationshipId field has @RelationshipId so SDN tracks existing links when saving the aggregate.

Do not manually assign relationshipId. It is internal metadata managed by SDN/Neo4j, not a membership code, contract code, or business key. If the application needs a business code for the link, create a separate property such as membershipCode, and design constraints suitable for your Neo4j version.

If a @RelationshipProperties class lacks a @RelationshipId field, SDN lacks the metadata required to distinguish relationships when writing and may fail immediately during mapping initialization. If @TargetNode is missing or multiple @TargetNode fields are declared, the relationship metadata violates the mapping contract.

## 7. Distinguishing @Id and @RelationshipId

These two annotations serve different purposes:

| Annotation | Placed on | Represents | Manually assigned? |
|---|---|---|---|
| @Id | Node entity | Identity of the entity/node | Depends on strategy: app-assigned or SDN/Neo4j-generated |
| @RelationshipId | @RelationshipProperties class | Internal identity of the relationship | Managed by SDN/Neo4j |
| @TargetNode | @RelationshipProperties class | Node at the other end of the relationship | Mapped from the object graph |

Do not replace @RelationshipId with @Id inside a relationship properties class. Likewise, do not use @RelationshipId on a node entity.

A plain relationship declared with @Relationship pointing directly to a node entity does not need a class with @RelationshipId. Only when using @RelationshipProperties is the corresponding relationship metadata required.

## 8. Wrong Relationship Direction or Type in Metadata

Even when classes have proper IDs, SDN may still fail to read or write relationships correctly if type and direction do not match the graph.

Actual graph example:

~~~cypher
(:Person)-[:MEMBER_OF]->(:Team)
~~~

If the field in Team uses the default OUTGOING relationship direction, SDN searches for links going out from Team to Person. However, the graph stores them as Person → Team. Declare INCOMING from Team's perspective:

~~~java
@Relationship(
    type = "MEMBER_OF",
    direction = Relationship.Direction.INCOMING
)
private List<Membership> members;
~~~

The default direction of @Relationship is OUTGOING. Always compare the direction from the perspective of the class holding the relationship field against the actual direction in the database.

Additionally, verify:

- Does the type in @Relationship match the relationship type in the graph exactly?
- Does @TargetNode point to the right node class to be mapped?
- Does the node at the other end carry the label expected by the target class?
- Does the relationship field have the right node entity or relationship properties class type?
- Does the relationship properties class have exactly one @TargetNode?
- Are two @TargetNode fields accidentally declared on the same relationship properties class?

## 9. Common Causes and Fixes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Saving a new entity fails due to missing identifier | @Id field does not exist or business ID value is null | Declare @Id and assign ID or use @GeneratedValue |
| Field named id exists but SDN reports missing ID | Wrongly imported JPA Id or annotation not recognized by SDN | Use SDN Id or Spring Data Id |
| ID is not generated | @Id present without @GeneratedValue, or invalid generator | Choose one clear ID strategy |
| Business ID assigned but save creates a new node | Missing @Version for SDN to recognize existing entity | Add a Long @Version field |
| Two nodes share the same business ID | Database lacks uniqueness constraint or legacy data has duplicates | Clean up data then create constraint |
| Immutable ID remains null after save | Missing setter, wither, or mechanism to create new instance | Add appropriate wither/constructor |
| Application fails on mapping context startup | @RelationshipProperties class missing @RelationshipId | Add a Long field with @RelationshipId |
| Relationship properties cannot locate endpoint | Missing @TargetNode or wrong class declared | Declare exactly one target node |
| Relationship is not read | Wrong relationship type or direction | Cross-check graph and @Relationship |
| Saving relationship loses properties or creates unexpected links | Missing relationship identity or inconsistent graph mapping | Add @RelationshipId and inspect aggregate graph |
| Using @RelationshipId as a business code | Confusing internal ID with business key | Create a dedicated business property |
| Custom ID class fails mapping | ID type is not a supported simple type | Use a simple type or configure an appropriate converter |

## 10. Using Cypher to Find Data with Invalid Identities

When entities are mapped from existing data, the problem may reside in the graph rather than the Java classes. Query the data before altering schemas or adding constraints.

### Finding Nodes Missing a Business ID

Example where Team uses teamCode as its business ID:

~~~cypher
MATCH (t:Team)
WHERE t.teamCode IS NULL OR trim(t.teamCode) = ''
RETURN elementId(t) AS nodeRef,
       labels(t) AS labels,
       t.teamCode AS teamCode
~~~

elementId is only for identifying the node during diagnostics. Do not store this value as a long-term business ID.

### Finding Duplicate Business IDs

~~~cypher
MATCH (t:Team)
WHERE t.teamCode IS NOT NULL
WITH t.teamCode AS teamCode,
     collect(elementId(t)) AS nodeRefs
WHERE size(nodeRefs) > 1
RETURN teamCode, nodeRefs
~~~

Decide which node is the primary record, merge relationships, and clean up duplicates before creating a uniqueness constraint.

### Finding Relationships Missing Required Properties

~~~cypher
MATCH (t:Team)-[r:HAS_MEMBER]->(p:Person)
WHERE r.role IS NULL
   OR r.joinedAt IS NULL
RETURN t.teamCode AS teamCode,
       p.id AS personId,
       elementId(r) AS relationshipRef,
       properties(r) AS relationshipProperties
~~~

This query inspects business properties on the relationship. It does not check @RelationshipId, since the internal relationship ID is not a regular Cypher property.

### Finding Relationships Pointing to Nodes with the Wrong Label

~~~cypher
MATCH (t:Team)-[r:HAS_MEMBER]->(target)
WHERE NOT target:Person
RETURN t.teamCode AS teamCode,
       elementId(r) AS relationshipRef,
       labels(target) AS targetLabels
~~~

The results reveal graph edges that have the right relationship type, but whose endpoint lacks the label expected by the target class.

### Finding Duplicate Relationships Between the Same Endpoint Pair

If business rules allow only one HAS_MEMBER relationship between a given Team and Person:

~~~cypher
MATCH (t:Team)-[r:HAS_MEMBER]->(p:Person)
WITH t, p, collect(r) AS relationships
WHERE size(relationships) > 1
RETURN t.teamCode AS teamCode,
       p.id AS personId,
       [r IN relationships | elementId(r)] AS relationshipRefs
~~~

Neo4j permits multiple relationships of the same type between the same two nodes. If business rules forbid this, the application must enforce upsert rules and appropriate concurrency control. Do not rely on @RelationshipId to prevent duplicate links automatically.

## 11. Step-by-Step Diagnostic Order

When encountering ID or relationship metadata errors, check in order:

1. **Node identity:** Does the class have an @Id recognized by SDN? Is the annotation imported from the right package?
2. **ID generation strategy:** Is the field application-assigned or auto-generated? Are business ID and generated ID being mixed?
3. **Data type:** Does the generated ID use a supported type? For internal IDs, prefer Long over long to represent unsaved state.
4. **Newness detection:** If the ID is pre-assigned, does the entity have @Version?
5. **ID update capability:** Does an immutable entity have an appropriate setter/wither or constructor?
6. **Relationship properties:** Does the class have @RelationshipProperties, exactly one @TargetNode, and a @RelationshipId field?
7. **Relationship metadata:** Do type, direction, and target node match the actual graph?
8. **Legacy data:** Are there nodes missing IDs, duplicate IDs, or relationships missing business properties?
9. **Database constraints:** Does a uniqueness constraint protect the business key?
10. **Testing:** Test creating, reading back, and updating entities with relationships on a Neo4j test database.

Read the exception's root cause and pinpoint which phase failed: Spring initializing the mapping context, SDN converting the entity to write data, Neo4j executing the query, or a database constraint rejecting the data. Different phases require different fixes.

## 12. Testing to Prevent Identity Regressions

A persistence test suite should include these scenarios:

| Test case | What to verify |
|---|---|
| Create new node with generated ID | ID is populated after save |
| Create new node with business ID | ID is saved properly and version is initialized |
| Save a previously loaded entity | Updates the existing node rather than creating a duplicate |
| Concurrent update from two transactions | Optimistic locking detects the stale version |
| Create relationship properties | Relationship is written with properties and target node |
| Save a previously loaded relationship | SDN recognizes existing relationship via @RelationshipId |
| Read relationship by direction | Results match the declared direction |
| Missing @RelationshipId | Mapping metadata issue is caught early |
| Missing or misdeclared @TargetNode | Mapping metadata issue is caught |
| Duplicate business ID | Uniqueness constraint rejects duplicate write |

Unit tests can verify ID generation logic, business key rules, and domain object mutations. However, unit tests cannot confirm SDN mapping metadata interpretation or database constraints. Use integration tests with real Neo4j or Neo4j Test Harness for those behaviors.

## 13. Things to Avoid

- Do not rely on a field simply named id without @Id.
- Do not import jakarta.persistence.Id or javax.persistence.Id instead of Spring Data annotations.
- Do not combine multiple ID strategies on the same entity.
- Do not manually assign Neo4j-managed internal IDs.
- Do not use internal node IDs or relationship IDs as business codes.
- Do not omit @Version when using pre-assigned business IDs.
- Do not manually increment or set @Version values in business code.
- Do not declare @RelationshipProperties without @RelationshipId.
- Do not omit @TargetNode or declare multiple target nodes in the same relationship properties class.
- Do not add @RelationshipId to plain relationships that do not use relationship properties.
- Do not guess direction; verify against the actual graph.
- Do not create a uniqueness constraint before checking for existing duplicate data.

## 14. Practice Exercises

Model Team and Person, where a Team has multiple Persons via the HAS_MEMBER relationship. The relationship stores role and joinedAt.

Tasks:

1. Create Person using UUIDStringGenerator.
2. Create Team using business ID teamCode and @Version.
3. Declare Membership with @RelationshipProperties.
4. Add @RelationshipId and exactly one @TargetNode.
5. Declare the HAS_MEMBER relationship from Team to Person.
6. Save a Team with two Memberships.
7. Read back the Team and verify role and joinedAt.
8. Change a role and save again to confirm the relationship updates properly.
9. Write Cypher to find Team nodes missing teamCode.
10. Write Cypher to find duplicate teamCode values.
11. Create a uniqueness constraint on Team.teamCode.
12. Try saving two Teams with the same teamCode and observe the error.
13. Try removing @RelationshipId in a test environment to observe the metadata error.
14. Flip the relationship direction in the annotation and compare read results with the actual graph.

Self-check questions:

- Why does every node entity require @Id?
- How does @GeneratedValue differ from a business ID?
- Why should Long be preferred over long for internal generated IDs?
- When using a business ID, what problem does @Version solve?
- Why does an immutable entity with a generated ID need a wither or equivalent mechanism?
- How does @RelationshipId differ from @Id?
- Why does @RelationshipProperties need exactly one @TargetNode?
- Does a plain relationship without properties need @RelationshipId?
- Why can the wrong relationship direction cause SDN to miss expected data?
- How can Cypher find nodes with null IDs or duplicate business IDs?

## Conclusion

Identity errors in Spring Data Neo4j usually stem from a missing @Id, choosing the wrong ID strategy, importing the wrong annotation, or using a business ID without @Version. For relationships with properties, SDN needs @RelationshipId to track links and exactly one @TargetNode to identify the other endpoint. The type and direction of @Relationship must also match the graph structure.

Choose one clear ID strategy per node, guard business keys with uniqueness constraints, and let SDN manage generated IDs and versions. For relationship properties, separate internal relationship IDs from business properties. Combine metadata inspection, Cypher queries on legacy data, and create/read/update integration tests to find the exact cause rather than changing annotations at random.

## References

- [Spring Data Neo4j 8.2: Metadata-based Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j 8.2: Handling and provisioning of unique IDs](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/mapping-ids.html)
- [Neo4j Cypher Manual: Create constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/)
- [Neo4j Cypher Manual: Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/)
