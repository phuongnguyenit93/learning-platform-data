# Choosing Data as a Property vs. an Independent Node

When designing a graph for a Spring Data Neo4j application, a key decision is determining which data should live directly on a node as a property and which data needs to become its own node. This decision affects how the domain is represented, traversal depth, update patterns, queryability, and how data lifecycles are managed.

You should neither create a node for every value nor cram everything into properties on a giant node. Start from business semantics: does the data have its own identity, is it shared across multiple entities, does it have its own relationships with the rest of the graph, and does it need to be managed independently?

## Distinguishing a property from a node

In Neo4j, a node represents an entity in the business domain or a concept that needs to be connected within the graph. A node can carry one or more labels and properties. A relationship connects two nodes, has a type, and can carry properties describing that connection itself.

For example, a customer can be represented as follows:

~~~cypher
CREATE (c:Customer {
    customerCode: "CUS-1042",
    fullName: "Lan Nguyen",
    email: "lan@example.test",
    city: "Da Nang",
    status: "ACTIVE"
});
~~~

In this example, fullName, email, city, and status are properties of the Customer node. They describe the customer and are typically read or updated together with the customer.

If an address needs to be shared, looked up, linked to multiple entities, or have its own lifecycle, you can model the address as a node:

~~~cypher
CREATE (c:Customer {customerCode: "CUS-1042"})
CREATE (a:Address {
    addressKey: "VN-DN-HC-001",
    city: "Da Nang",
    district: "Hai Chau"
})
CREATE (c)-[:LIVES_AT]->(a);
~~~

Then Address has an identity and can participate in additional relationships with Building, DeliveryPoint, or other customers. Both models are valid in different contexts; the one to choose is the model that accurately reflects how the domain operates.

## Criteria for choosing a property vs. a node

| Criterion | Prefer a property | Prefer an independent node |
|---|---|---|
| Identity | Value only describes the parent node, no separate ID needed | Concept has its own identity or distinct code |
| Lifecycle | Created, read, updated, and deleted with the parent node | Can exist or change independently |
| Reuse | Belongs to a single node or is intentionally copied | Multiple other nodes can reference the same instance |
| Relationships | Does not need connections to other entities | Has its own relationships needed for traversal |
| Querying | Usually filtered or displayed alongside the parent node | Needs direct search, analysis, or graph traversal |
| Data rules | Only needs simple rules on the parent node | Has its own uniqueness, index, validation, or ownership rules |
| History | Only the current value is needed | Needs to track separate versions, events, or history |

These criteria guide the decision rather than acting as absolute laws. For example, an address belonging to only one customer can be properties on Customer. However, if an address is a delivery location reused and linked across multiple orders, it may warrant becoming its own node.

## When data is suited to be a property

Properties fit data that describes a node, whose meaning depends on that node, and that does not need to be managed as an independent entity.

Common examples include:

- A customer's name, email, date of birth, and current status.
- A product's SKU, display name, weight, and list price.
- An entity's creation timestamp, update timestamp, or active flag.
- A list of tags or simple bounded values, such as a list of skills as strings.

Neo4j stores properties using supported data types such as strings, numbers, booleans, temporal types, spatial types, and homogeneous arrays of values. A property is not an arbitrary object that can hold nested structures like a JSON document. If a Java object consists of several simple fields used solely to describe a node, you can map each field to its own property or use an appropriate SDN mapping mechanism. If that object needs its own identity, relationships, or lifecycle, consider a node model.

A few points to remember when using properties:

- Every property has a name and a value supported by Neo4j; Neo4j does not store null values as a property. Setting null in Cypher removes that property.
- Property lists must follow Neo4j's type constraints; you cannot use an arbitrary list containing mixed-type objects.
- Properties are typically read together with the owning node, making them suitable for dependent-lifecycle data.
- If a property is frequently used for searching or sorting, you can create an appropriate index on that label and property.

### Example: customer contact details and status

If email and status are simply customer details, you can declare them directly on the entity:

~~~java
import java.util.List;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Customer")
public class Customer {

    @Id
    private String customerCode;

    private String fullName;
    private String email;
    private String city;
    private String postalCode;
    private String status;
    private List<String> interests;

    protected Customer() {
    }

    public Customer(
            String customerCode,
            String fullName,
            String email,
            String city,
            String postalCode,
            String status,
            List<String> interests) {
        this.customerCode = customerCode;
        this.fullName = fullName;
        this.email = email;
        this.city = city;
        this.postalCode = postalCode;
        this.status = status;
        this.interests = interests;
    }

    public String getCustomerCode() {
        return customerCode;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }
}
~~~

The example uses customerCode as @Id because that code is assumed to be stable and unique under business rules. If the code can change or is only unique within a tenant, choose another stable technical key and store customerCode as a separate property.

Create a uniqueness constraint so the database enforces the customer code rule:

~~~cypher
CREATE CONSTRAINT customer_code_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerCode IS UNIQUE;
~~~

The fields city, postalCode, status, and interests here merely describe the customer. If the customer moves, the application updates the corresponding properties. If you need to retain past address history, consider a dedicated history model rather than overwriting and losing previous data.

A status such as ACTIVE, SUSPENDED, or CLOSED can usually be a property or enum, since it only represents the customer's current state. If you need to record who changed the status, when, and why, you can add a StatusChange event node to store history. Do not create a Status node merely because the list of statuses has many values; create a node when the status concept itself needs to be connected or managed as an entity.

## When data should become an independent node

A concept should become a node when its meaning goes beyond describing a parent node. Strong signals include:

1. **Has its own identity.** The concept has a stable code or key and is referenced independently in APIs or business workflows.
2. **Shared by multiple entities.** Multiple nodes need to point to the same concept instead of duplicating descriptive data.
3. **Has its own relationships.** The concept needs to connect to other nodes, and those connections are meaningful in queries.
4. **Has an independent lifecycle.** It can be created, updated, deactivated, or deleted without depending completely on a parent node.
5. **Needs to be queried as an object.** The application frequently searches from, filters related entities by, or traverses through this concept itself.
6. **Has its own data or rules.** It needs its own index, uniqueness constraint, state, permissions, or independent history.

Examples that usually fit well as nodes:

- Product and Category when a product can belong to multiple categories and categories form a hierarchy.
- Person and Company when a person can work for multiple companies and a company has many employees.
- Order and Payment when a payment has its own transaction code, status, and lifecycle.
- Address or Location when many orders, stores, or customers reference the same location.
- Employment or Contract when each engagement or contract has its own dates, terms, and status.

### Example: shared address

Suppose a delivery system has multiple customers sharing the same delivery address. The address is also linked to drop-off points and service zones. In that case, modeling the address as a node makes reuse and graph traversal easier.

The Address entity has its own ID:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Address")
public class Address {

    @Id
    private String addressKey;

    private String street;
    private String ward;
    private String district;
    private String city;
    private String postalCode;

    protected Address() {
    }

    public Address(
            String addressKey,
            String street,
            String ward,
            String district,
            String city,
            String postalCode) {
        this.addressKey = addressKey;
        this.street = street;
        this.ward = ward;
        this.district = district;
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getAddressKey() {
        return addressKey;
    }
}
~~~

addressKey is a business key normalized at the application layer, containing enough information to distinguish addresses according to system rules. Do not arbitrarily concatenate street name and city and assume the result is always unique; consider house number, apartment, ward/commune, postal code, and country if those elements are within the scope of identification.

In the Customer entity, map the relationship to Address:

~~~java
import org.springframework.data.neo4j.core.schema.Relationship;

@Relationship(type = "LIVES_AT")
private Address address;
~~~

Create a constraint for the address key:

~~~cypher
CREATE CONSTRAINT address_key_unique IF NOT EXISTS
FOR (a:Address)
REQUIRE a.addressKey IS UNIQUE;
~~~

Then create or match the address by its stable key and link it to the customer:

~~~cypher
MATCH (c:Customer {customerCode: $customerCode})
MERGE (a:Address {addressKey: $addressKey})
ON CREATE SET
    a.street = $street,
    a.ward = $ward,
    a.district = $district,
    a.city = $city,
    a.postalCode = $postalCode
MERGE (c)-[:LIVES_AT]->(a)
RETURN c, a;
~~~

MERGE finds or creates an Address node by addressKey; the subsequent MERGE ensures the LIVES_AT relationship is created if it does not yet exist. The uniqueness constraint on addressKey protects the rule under concurrent transactions. If existing address details change, the application needs clear update rules, because a shared address should not be arbitrarily overwritten by a single customer.

If an address belongs to only one customer, does not need independent lookup, and has no other relationships, storing the address fields as properties on Customer is usually simpler. Creating an Address node in that case can complicate the graph without providing commensurate query benefits.

## Distinguishing node properties, relationship properties, and intermediate nodes

Not all data that does not belong solely to the starting node needs to become a node. There are three common modeling places:

- **Node property:** describes an entity, such as Customer.email or Product.weight.
- **Relationship property:** describes the connection between two entities, such as employment start date, role, or score within a relationship.
- **Intermediate node:** describes an event or concept that has its own identity, lifecycle, and relationships.

For example, an employee works in a department with a role and start date:

~~~cypher
MATCH (p:Person {personCode: $personCode})
MATCH (d:Department {departmentCode: $departmentCode})
MERGE (p)-[r:WORKS_IN]->(d)
SET r.role = $role,
    r.startedOn = date($startedOn)
RETURN p, r, d;
~~~

role and startedOn describe the working relationship between the person and the department, so they can be placed on the relationship. If an employee can be transferred to the same department multiple times, or each assignment needs its own contract code, status, approver, and history, model an Employment or Assignment node:

~~~cypher
MATCH (p:Person {personCode: $personCode})
MATCH (d:Department {departmentCode: $departmentCode})
CREATE (e:Employment {
    employmentCode: $employmentCode,
    role: $role,
    startedOn: date($startedOn)
})
CREATE (p)-[:HAS_EMPLOYMENT]->(e)
CREATE (e)-[:IN_DEPARTMENT]->(d)
RETURN p, e, d;
~~~

Then Employment is a business concept that can be queried, updated, and managed independently. It also allows multiple assignments to be stored as separate nodes without overwriting information from previous ones.

With Spring Data Neo4j, relationships can be mapped with @Relationship; attributes on a relationship can use the @RelationshipProperties and @TargetNode model. When the relationship itself needs its own ID or multiple relationships of the same type between a pair of nodes have independent lifecycles, an intermediate node usually expresses the domain more clearly. Choose based on semantics and required query capabilities, not just field count.

## How to decide in a real-world model

You can apply the following process to each concept in the domain:

1. **Write down the business meaning.** Describe the concept in one sentence, such as "email is the customer's current contact detail" or "a payment is a separate transaction."
2. **Determine identity.** Do users or other systems need to reference this concept directly? Does it have its own code or need to be identified across multiple operations?
3. **Determine relationships.** Does the concept need to connect to other nodes? Do those connections carry business meaning or support important queries?
4. **Determine lifecycle.** When the parent node is deleted, does the concept need to continue existing? Can it be updated or keep history independently?
5. **Determine query patterns.** Does the application frequently search from this concept, filter related entities, or traverse its relationships?
6. **Choose the least complex model that still meets requirements.** If a property satisfies all requirements, keep it on the parent node. If you need identity, reuse, or dedicated relationships, create a node and relationship.
7. **Verify with representative queries.** Draft key Cypher queries to check whether the model supports realistic query paths with reasonable traversal steps and indexes.

A model should be evaluated across its main use cases: creation, update, lookup, linking, history tracking, and deletion or deactivation. Do not look only at the initial diagram; test how data changes over time.

## Impact on queries and performance

Properties keep queries simple when filter conditions sit directly on the node:

~~~cypher
MATCH (c:Customer)
WHERE c.city = $city
  AND c.status = "ACTIVE"
RETURN c.customerCode, c.fullName
ORDER BY c.fullName;
~~~

If city and status are frequently used for filtering, consider an appropriate index. For example:

~~~cypher
CREATE INDEX customer_city_status IF NOT EXISTS
FOR (c:Customer)
ON (c.city, c.status);
~~~

Only create indexes based on actual queries and verify execution plans with EXPLAIN or PROFILE; indexes also consume memory and add update overhead.

When data is separated into a node, queries must traverse a relationship:

~~~cypher
MATCH (c:Customer)-[:LIVES_AT]->(a:Address)
WHERE a.city = $city
RETURN c.customerCode, c.fullName, a.city;
~~~

In return, one Address can be shared and connected to many entity types. An index on Address.addressKey or Address.city makes address-lookup queries more effective as data grows. Performance depends on index selectivity, the number of matching nodes, traversal breadth, and how the query is written; adding more nodes does not automatically make queries faster.

With properties, queries are generally shorter and require fewer traversals. With nodes, the graph gains connection points for reuse and relationship expansion. Choose the structure based on real query paths rather than over-optimizing a single query in a way that makes the model hard to maintain.

## Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Creating a node for every string or number | Graph has too many tiny nodes, long traversals, and poor readability | Keep simple descriptive data as properties |
| Storing a shared entity as duplicated properties across many nodes | Data easily drifts out of sync on updates | Create a shared node and relationships when a single source of truth is needed |
| Creating a node just because a Java object has many fields | Adds complexity with no business benefit | Treat the object as a value object; map fields as properties if appropriate |
| Storing nested objects or arbitrary JSON as a Neo4j property | Incompatible with native property types or hard to query individual fields | Split into supported properties, nodes, or design intentional serialization |
| Putting relationship data on one endpoint node | Data semantics are attached to the wrong subject | Place it on the relationship or create an intermediate node |
| Using category nodes for every simple enum | Creates unnecessary traversals | Use a property when only a status or type value is needed |
| Collapsing history into a single current property | Loses information about past changes | Create event/history nodes or a versioning model |
| Creating a shared node but updating properties arbitrarily | One operation can affect every referencing node | Define clear ownership, update rules, and lifecycles |

One important note: if data is shared among multiple nodes, define who has authority to update it. For example, a shared address might be updated by an address normalization process; a single customer should not unilaterally overwrite all details of an address that other customers also reference.

## Practice exercise

For an e-commerce system, decide between property or node for each concept and explain why:

1. Product.name, Product.weight, and Product.price.
2. Category referenced by multiple products and having a parent category.
3. Order.status needing only the current state.
4. Payment having a transaction code, amount, status, and confirmation timestamp.
5. Customer.email that can change.
6. Address shared by multiple orders and customers.
7. Employment storing each time an employee is assigned to a department, including role, start date, and end date.

Then write two Cypher queries for a key use case: one filtering by property and one traversing through a related node. Compare clarity, number of traversal steps, and required indexes. If using Spring Data Neo4j, map nodes with @Node, connections with @Relationship, and add entity or relationship properties only when they accurately reflect domain concepts.

Good design keeps descriptive data close to the owning node while elevating concepts with their own identity, lifecycle, or relationships into independent nodes. Every decision should stem from business rules and the queries the application needs to run.
