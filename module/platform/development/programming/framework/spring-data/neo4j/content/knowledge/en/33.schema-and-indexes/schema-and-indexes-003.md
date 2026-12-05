# Existence, Property Type, and Node Key Constraints by Edition/Version

Neo4j is a graph database with a flexible schema, yet flexibility does not mean data should lack rules. In a Spring Data Neo4j (SDN) application, nodes may be created from repositories, `Neo4jTemplate`, `Neo4jClient`, import scripts, or another service. If each write path applies its own conventions, the graph can easily end up with missing properties, wrong data types, or duplicate identifiers.

Neo4j provides **constraints** so the database validates data at write time. This lesson focuses on three types: **property existence constraints** requiring a property to be present, **property type constraints** restricting data types, and **node key constraints** combining requirement and uniqueness. These capabilities depend on Neo4j edition and version, so verify your deployment environment before writing migrations.

## What Do Constraints Protect?

Suppose a system manages employees and departments. Each `Person` node needs an employee code, email, and age:

~~~text
(:Person {
    employeeCode: "E-1042",
    email: "lan@example.test",
    age: 29
})
~~~

The data rules might include:

- Every `Person` must have an `employeeCode`.
- `employeeCode` must be unique among nodes carrying the `Person` label.
- `email`, if stored, must be a string.
- `age`, if stored, must be an integer.
- A `Person` node must not have a required property removed or its key updated to a value already used by another node.

If you only validate in Java, a Cypher script or another service can still write violating data. Constraints are enforced by the database, so they apply to every client with write access to that database.

In SDN, annotations like `@Id`, Java types like `String`, or Bean Validation checks are helpful at the application layer. They do not replace Neo4j schema constraints. `@Id` defines how SDN identifies an entity; a node key constraint defines the integrity rule that the database enforces on all write operations.

## Distinguishing Uniqueness, Existence, Type, and Node Key

Four rules are commonly confused:

| Constraint | Condition guaranteed | Is property existence required? |
|---|---|---|
| Property uniqueness | The property value or property combination is not duplicated within the specified label/type | No |
| Property existence | The property must exist on every node of the label or relationship of the type | Yes |
| Property type | If the property is present, its value must belong to the declared type | No |
| Node key | All properties in the key must exist and their value combination must be unique on the label | Yes |

The most important point is that **uniqueness does not imply existence**. With a uniqueness constraint on `Person.employeeCode`, `Person` nodes without `employeeCode` can still exist; the constraint only checks values when the property is provided. A node key constraint requires every `Person` node to have all key properties and ensures no two nodes share the same combination of values.

A property type constraint also does not force the property to appear. If a node has no `age`, it does not violate an `INTEGER` type constraint on `age`. To make `age` both required and properly typed, combine an existence constraint with a type constraint, or use a node key if the property must also be unique.

## Capabilities by Neo4j Edition and Version

Constraints do not have the same level of support across all editions. The following table summarizes key milestones in the Neo4j 5.x series:

| Capability | Community Edition | Enterprise Edition | Notable version milestone |
|---|---|---|---|
| Node property uniqueness | Yes | Yes | Available in Neo4j versions prior to 5.x |
| Relationship property uniqueness | Yes from 5.7 | Yes from 5.7 | Neo4j 5.7 added uniqueness constraints for relationships |
| Property existence | No | Yes | Available in Neo4j 3.5 Enterprise and later |
| Property type | No | Yes | Introduced in Neo4j 5.9 |
| Node key | No | Yes | Available since Neo4j 3.5 Enterprise |
| Relationship key | No | Yes | Introduced in Neo4j 5.7 |

This table describes Neo4j DBMS capabilities, not SDN annotations. Cloud offerings or managed service plans may use different tier names and entitlements; check the exact edition, license, and DBMS version of your target environment.

In Neo4j 5.x, property existence, property type, and node key are Enterprise features. Community still supports property uniqueness constraints for nodes and relationships; relationship uniqueness arrived in Neo4j 5.7. Therefore, a migration creating existence, type, or node key constraints may succeed on Enterprise and fail on Community. Neo4j 3.5 and 4.x documentation notes that databases containing existence constraints or node keys cannot be opened with Community Edition; for 5.x or managed services, confirm compatibility rules in the target version's upgrade guide.

Property type constraints were added in Neo4j 5.9; `LIST` types gained support in 5.10 and closed dynamic unions in 5.11. The `valueType()` function was added in 5.13. Relationship keys and relationship uniqueness were added in Neo4j 5.7. If a system still runs Neo4j 4.x or earlier, use the exact syntax and features of that version; do not copy Neo4j 5 `FOR ... REQUIRE` syntax into older migrations without checking.

When upgrading or switching editions:

1. Identify the running DBMS version, not just the Neo4j Java Driver dependency version.
2. Confirm the edition/license in each environment: development, test, staging, and production.
3. Inspect existing constraints with `SHOW CONSTRAINTS`.
4. Verify that the target edition can open the database and supports all created constraints.
5. Run migrations on a test database with representative data before deploying.

## Property Existence Constraint

A property existence constraint requires a property to appear on every node with the specified label or every relationship with the specified type. For example, every `Person` must have an `employeeCode`:

~~~cypher
CREATE CONSTRAINT person_employee_code_exists
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.employeeCode IS NOT NULL;
~~~

If a statement attempts to create a `Person` without `employeeCode`, the database rejects the operation. Similarly, removing this property from the node is also rejected.

An existence constraint can be placed on a relationship property:

~~~cypher
CREATE CONSTRAINT works_on_role_exists
IF NOT EXISTS
FOR ()-[r:WORKS_ON]-()
REQUIRE r.role IS NOT NULL;
~~~

Every `WORKS_ON` relationship must have a `role` property. This constraint does not require a specific node to have a `WORKS_ON` relationship; it only applies to relationships of that type when they exist.

A property existence constraint applies to only one property per constraint. To require multiple properties, create a separate constraint for each property or consider a node key if those properties must also be unique together.

### Checking Data Before Adding an Existence Constraint

Constraints do not backfill missing data automatically. Before creating one, find violating nodes:

~~~cypher
MATCH (p:Person)
WHERE p.employeeCode IS NULL
RETURN p;
~~~

Count nodes missing the property:

~~~cypher
MATCH (p:Person)
WHERE p.employeeCode IS NULL
RETURN count(p) AS missingEmployeeCode;
~~~

After finding missing data, determine the authoritative source of values. You can backfill data via a migration sourced from a trusted business system. Do not generate arbitrary dummy codes just to make the constraint statement succeed if that code will serve as a business identifier.

Once the data is cleaned, re-run the check query and only then create the constraint. This step is necessary because Neo4j validates existing data when building the constraint; if any data violates it, the constraint creation command will fail.

## Property Type Constraint

A property type constraint requires a property's value, when present, to have the specified Cypher type. For example, `Person.age`, if present, must be an integer:

~~~cypher
CREATE CONSTRAINT person_age_type
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.age IS :: INTEGER;
~~~

For example, `Person.email`, if present, must be a string:

~~~cypher
CREATE CONSTRAINT person_email_type
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS :: STRING;
~~~

The `IS :: INTEGER` syntax is the property type constraint syntax for Neo4j 5.9 and above. Cypher documentation may describe equivalent syntax variants depending on version, such as `IS TYPED`. Use the syntax supported by your target version and keep syntax consistent across migrations.

A property type constraint does not mean every `Person` must have `age` or `email`. A node without that property is not rejected by this type of constraint. If the property appears with a different type, such as `age: "29"` instead of `age: 29`, the write operation will fail.

Supported data types include Cypher property types such as `STRING`, `INTEGER`, `FLOAT`, `BOOLEAN`, temporal types, `POINT`, and supported `LIST` forms. The list of supported types and union constructs depends on version. In particular, property type constraints gained additional types and closed unions in later Neo4j 5.x releases; consult the specific version's documentation before using advanced syntax.

### Combining Existence and Type

If `Person.email` must both exist and be a string, create both constraints:

~~~cypher
CREATE CONSTRAINT person_email_exists
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS NOT NULL;

CREATE CONSTRAINT person_email_type
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS :: STRING;
~~~

Then:

- Missing `email` violates existence.
- `email: 12345` violates type.
- `email: "lan@example.test"` satisfies both conditions.

If you only need `email` to have the right type when present, do not create an existence constraint. Making a property required should stem from business rules, not simply because every Java field has a getter.

## Node Key Constraint

A node key constraint combines two conditions on a label:

1. Every node carrying that label must have all properties belonging to the key.
2. The combination of values for those properties must be unique.

For example, an employee code must exist and never duplicate:

~~~cypher
CREATE CONSTRAINT person_employee_code_key
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.employeeCode IS NODE KEY;
~~~

If two `Person` nodes share the same `employeeCode`, the database rejects writing the duplicate node. If a node lacks `employeeCode`, the database also rejects it.

A node key can consist of multiple properties. For instance, an employee code may only be unique per tenant, so the key is the combination of `tenantId` and `employeeCode`:

~~~cypher
CREATE CONSTRAINT person_tenant_employee_key
IF NOT EXISTS
FOR (p:Person)
REQUIRE (p.tenantId, p.employeeCode) IS NODE KEY;
~~~

With a composite node key, every property in the tuple is required and the value combination must be unique. Two nodes with the same `employeeCode` but different `tenantId` values can coexist; two nodes sharing both `tenantId` and `employeeCode` cannot.

Node keys are typically well suited to clearly scoped business identifiers, especially in multi-tenant systems or when a node is identified by multiple attributes. If you only need uniqueness while allowing the property to be absent, use a uniqueness constraint. If you need existence without uniqueness, use an existence constraint.

### Node Key and @Id in SDN

In an SDN entity, `@Id` marks the Java property that repositories use as the entity ID. That does not automatically create a node key constraint in Neo4j:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String employeeCode;

    private String fullName;
}
~~~

If the business requires `employeeCode` to exist and be unique in the database, create the constraint via a Cypher migration:

~~~cypher
CREATE CONSTRAINT person_employee_code_key
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.employeeCode IS NODE KEY;
~~~

The constraint is enforced by the database for both SDN operations and direct Cypher. When a repository saves an entity with a missing or duplicate `employeeCode`, the operation can fail due to a constraint violation. The service layer should translate that error into an appropriate business response, and must never assume Java-side validation is the only line of defense.

## How Does a Node Key Differ from a Uniqueness Constraint?

Example of a single-property uniqueness constraint:

~~~cypher
CREATE CONSTRAINT person_employee_code_unique
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.employeeCode IS UNIQUE;
~~~

This constraint rejects two `Person` nodes with the same `employeeCode` value. However, a `Person` node without the `employeeCode` property falls outside uniqueness checking. Therefore, uniqueness fits when a property may be absent, yet must not duplicate when present.

Consider two nodes:

~~~cypher
CREATE (:Person {fullName: "Lan Nguyen"});
CREATE (:Person {fullName: "Minh Tran"});
~~~

If only a uniqueness constraint exists on `employeeCode`, these two nodes without the property do not violate uniqueness. If a node key exists on `employeeCode`, both nodes violate it because the property is missing.

The following table summarizes:

| Scenario | Uniqueness | Node key |
|---|---|---|
| Property is missing | Can be accepted | Rejected |
| Property has duplicate value | Rejected | Rejected |
| Property has distinct value | Accepted | Accepted |
| Composite properties | Supported | Supported |
| Guarantees both existence and uniqueness together | No | Yes |

Both uniqueness and node key constraints are backed by an index. Neo4j creates the required index along with the constraint; do not create an extra duplicate range index on the same schema just because a uniqueness or key constraint exists. Property existence and property type constraints are not index-backed constraints.

## Constraints on Relationships and Nodes

Existence and type constraints can apply to both nodes and relationships. A node key identifies nodes by label and properties; Neo4j 5.7 and above also support relationship keys to identify relationships by type and properties.

Example requiring `role` on a relationship:

~~~cypher
CREATE CONSTRAINT works_on_role_exists
IF NOT EXISTS
FOR ()-[r:WORKS_ON]-()
REQUIRE r.role IS NOT NULL;
~~~

Example restricting a relationship property's type:

~~~cypher
CREATE CONSTRAINT works_on_since_type
IF NOT EXISTS
FOR ()-[r:WORKS_ON]-()
REQUIRE r.since IS :: DATE;
~~~

If the system needs to uniquely identify each `WORKS_ON` relationship by a code, consider a relationship key on Neo4j 5.7 Enterprise or higher:

~~~cypher
CREATE CONSTRAINT works_on_assignment_key
IF NOT EXISTS
FOR ()-[r:WORKS_ON]-()
REQUIRE r.assignmentId IS RELATIONSHIP KEY;
~~~

A relationship key requires `assignmentId` to exist and be unique among relationships of type `WORKS_ON`. Do not confuse a relationship key with a node key; they apply to two different types of graph elements. If the target version does not yet support relationship keys, model the identity via an intermediate node or another pattern supported by that version.

## Creating, Listing, and Dropping Constraints

Choose clear names for constraints. Names must be unique across all constraints and indexes in the database. For example, a name can include the label/type, property, and purpose:

- `person_employee_code_key`
- `person_email_exists`
- `person_age_type`
- `works_on_role_exists`

`IF NOT EXISTS` makes migrations re-runnable in certain situations:

~~~cypher
CREATE CONSTRAINT person_email_exists
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS NOT NULL;
~~~

However, `IF NOT EXISTS` does not alter an existing constraint that has a different definition. If a constraint with the same name or same type on the same schema already exists, Neo4j does not create a new one; starting in Neo4j 5.17, this no-op case may emit an informational notification. Some constraint types cannot coexist on the same schema, such as property uniqueness and key constraints; conflicts with indexes must also be handled separately. Therefore, inspect the schema before and after migration rather than treating `IF NOT EXISTS` as a definition-syncing tool.

List constraints:

~~~cypher
SHOW CONSTRAINTS;
~~~

View full result columns:

~~~cypher
SHOW CONSTRAINTS YIELD *;
~~~

You can check indexes created alongside constraints with:

~~~cypher
SHOW INDEXES;
~~~

Drop a constraint by name:

~~~cypher
DROP CONSTRAINT person_email_exists IF EXISTS;
~~~

Dropping a constraint allows the database to accept data that was previously blocked. Before dropping, clarify the reason for the schema change and ensure the application no longer depends on that rule. If a uniqueness or key constraint owns an index, the associated index is managed alongside the constraint; check query needs before replacing it with a standalone index.

## Preparing Data Before Creating Constraints

Creating a constraint on an existing graph can fail if the graph violates the new rule. Run preflight checks first.

### Finding Missing Properties

~~~cypher
MATCH (p:Person)
WHERE p.employeeCode IS NULL
RETURN p;
~~~

### Finding Duplicate Values

~~~cypher
MATCH (p:Person)
WHERE p.employeeCode IS NOT NULL
WITH p.employeeCode AS employeeCode, count(*) AS occurrences
WHERE occurrences > 1
RETURN employeeCode, occurrences
ORDER BY occurrences DESC;
~~~

### Finding Wrong Data Types

Starting in Neo4j 5.13, you can check values prior to migration using `valueType()`. The function also returns nullability information, so an integer has the type `INTEGER NOT NULL`:

~~~cypher
MATCH (p:Person)
WHERE p.age IS NOT NULL
  AND valueType(p.age) <> "INTEGER NOT NULL"
RETURN p.employeeCode, p.age, valueType(p.age);
~~~

If the target is older than Neo4j 5.13, do not use this query; check types using type predicates supported by that version or inspect data via controlled admin tools/migration scripts. For complex types such as `LIST` and unions, check element types against the exact schema contract.

### Recommended Migration Workflow

1. **Inventory:** list current constraints and indexes with `SHOW CONSTRAINTS` and `SHOW INDEXES`.
2. **Preflight:** find missing properties, duplicate values, and mistyped values.
3. **Data cleanup:** normalize or backfill data from a trusted business source.
4. **Create:** create clearly named constraints via versioned migrations.
5. **Verify:** re-run check queries and `SHOW CONSTRAINTS`.
6. **Application test:** test valid writes, missing-property writes, wrong-type writes, and duplicate writes.
7. **Deployment:** confirm that the target environment's edition and version support the constraints before deploying.
8. **Rollback plan:** prepare how to restore the schema and data if the migration needs to be reverted.

Do not automatically delete or alter violating data before knowing the true values. For example, two employees sharing a code might be a bad import or two people belonging to different tenants; the proper fix may be a composite node key rather than deleting a node.

## Interaction with MERGE and SDN Write Operations

`MERGE` matches or creates a pattern, but it does not replace constraints. In an environment with concurrent transactions, `MERGE` on a pattern without an appropriate constraint does not guarantee by itself that duplicate data cannot be created in all race conditions. A uniqueness or node key constraint lets the database guard identity and reject duplicate writes.

Example:

~~~cypher
MERGE (p:Person {employeeCode: $employeeCode})
ON CREATE SET p.fullName = $fullName
ON MATCH SET p.fullName = $fullName;
~~~

If `employeeCode` is a required and unique identifier, create the corresponding node key constraint. Then every write path, including SDN repositories and direct Cypher, must obey the exact same rule.

In SDN, an entity can be saved via a repository:

~~~java
Person saved = personRepository.save(person);
~~~

If this operation creates a node that violates a constraint, Neo4j rejects the transaction. The application must handle the database error appropriately. Do not catch the error and continue treating the entity as saved. For bulk imports, validate and clean data before sending multiple batches so a single constraint violation does not fail an entire batch or transaction.

## Choosing Constraints Based on Business Rules

| Business rule | Constraint to consider |
|---|---|
| Every Person must have `employeeCode` | Existence |
| `employeeCode` must not duplicate, though it may be absent on some node kinds | Uniqueness |
| Every Person must have `employeeCode` and the code must be unique | Node key |
| `age`, if present, must be an INTEGER | Property type |
| `email` is required and must be a STRING | Existence + property type |
| A Person is identified by `tenantId` and `employeeCode` | Composite node key |
| Every `WORKS_IN` relationship must have `role` | Relationship existence |
| `since`, if present on `WORKS_IN`, must be a DATE | Relationship property type |
| Each assignment relationship has a unique, required `assignmentId` | Relationship key if supported by Neo4j 5.7+ Enterprise |

Select constraints based on real data requirements. Do not make every property mandatory if the domain allows unknown values. For example, `middleName` may legitimately be absent; placing an existence constraint on it would force every writer to supply a meaningless placeholder value.

## Common Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Confusing uniqueness with node key | Nodes missing the property can still be created | Use a node key when both existence and uniqueness are required |
| Assuming property type forces property presence | Nodes missing the property do not violate the type constraint | Combine existence with type when needed |
| Creating existence/type/key on Community | Command is not supported | Check edition/license; these require Enterprise in Neo4j 5.x |
| Using property type constraints on Neo4j prior to 5.9 | Version does not support the syntax | Upgrade Neo4j or validate data at the application layer |
| Using relationship keys prior to Neo4j 5.7 | Corresponding constraint capability does not exist | Use an alternative model or upgrade Neo4j |
| Creating constraints while legacy data violates them | Migration fails | Run preflight checks, fix data, then create constraints |
| Using `IF NOT EXISTS` as a schema repair tool | Conflicting constraints may remain unchanged | Inspect `SHOW CONSTRAINTS` and compare definitions |
| Creating a separate index duplicating a key/uniqueness index | Redundant schema or index creation failure | Inspect indexes managed by constraints |
| Assuming `@Id` auto-creates a node key | Database is not protected as expected | Create constraints via Cypher migrations |
| Believing `MERGE` replaces uniqueness | Risk of duplicates under concurrent load | Pair `MERGE` with the appropriate constraint |
| Dropping constraints without assessing writers | Invalid data can be written back into the graph | Plan replacements and monitoring before dropping |

## Hands-on Exercise

For a graph managing `Person`, `Department`, and `WORKS_IN` relationships, perform the following:

1. Create `Person` nodes with `employeeCode`, `email`, and `age`; try writing a node missing `employeeCode`.
2. Create a property uniqueness constraint for `employeeCode` and try creating two `Person` nodes with the same code.
3. Create an existence constraint for `employeeCode`; compare its behavior with the uniqueness constraint.
4. Create a property type constraint so `age`, if present, must be `INTEGER`; try writing `age: "29"`.
5. Combine existence and type for `email`; try writing a node missing email and a node with a numeric email.
6. Create a node key constraint on `employeeCode` and confirm it guarantees both existence and uniqueness.
7. Create a composite node key on `(tenantId, employeeCode)`; test two nodes sharing `employeeCode` across different tenants.
8. Create existence/type constraints for the `role` and `since` properties of the `WORKS_IN` relationship.
9. Run `SHOW CONSTRAINTS` and `SHOW INDEXES`, and identify which constraints have backing indexes.
10. On a test database containing missing, duplicate, and mistyped data, run preflight checks and clean up the data before creating constraints.
11. Check your DBMS edition and version; note which constraints run on Community and which require Enterprise.
12. Save one `Person` via `Neo4jRepository` and another via direct Cypher; verify that the database constraints apply identically to both.

When designing a schema for an SDN application, clearly document which properties are mandatory, which must have specific types, and which form unique identifiers. Use existence, type, or node key constraints in line with business rules; check edition/version before running migrations and clean legacy data prior to enabling constraints. Rules enforced in Neo4j keep the graph consistent across repositories, templates, Cypher, and other clients.

Official references:

- [Neo4j Cypher Manual - Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/)
- [Create constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/)
- [Constraint syntax and version notes](https://neo4j.com/docs/cypher-manual/5/constraints/syntax/)
- [Neo4j 4.4 - Constraints and edition support](https://neo4j.com/docs/cypher-manual/4.4/constraints/)
- [Neo4j 3.5 - Constraints](https://neo4j.com/docs/cypher-manual/3.5/schema/constraints/)
- [Cypher scalar functions - valueType()](https://neo4j.com/docs/cypher-manual/current/functions/scalar/)
- [Neo4j MERGE and constraints](https://neo4j.com/docs/cypher-manual/5/clauses/merge/)
