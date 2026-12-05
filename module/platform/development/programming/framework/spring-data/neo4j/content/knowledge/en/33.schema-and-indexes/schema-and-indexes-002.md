# Uniqueness Constraints for Business Keys

## Lesson Objectives

In a Spring Data Neo4j (SDN) application, each node usually has an identifier for the framework to manage the entity lifecycle. However, business requirements often demand that another property be unique: a customer code from an ERP system, an external order ID, a company registration number, or a supplier-specific product code.

That is a **business key**. If you only check in Java before creating a node, two concurrent requests can still both observe that the record does not exist yet and create two duplicate nodes. Neo4j needs a uniqueness constraint to protect this rule right in the database.

This lesson shows how to choose a business key, create single-property and composite uniqueness constraints, distinguish constraints from `@Id` and indexes, prepare data before deploying constraints, combine `MERGE` with constraints, and test concurrent write scenarios in an SDN application.

## 1. What Is a Business Key?

A business key is one or more properties that identify an object according to domain rules. For example:

| Object | Possible business key |
|---|---|
| Customer in a single system | `customerCode` |
| Product per supplier | `supplierId + supplierProductCode` |
| Customer synced from multiple sources | `sourceSystem + externalId` |
| Account within a tenant | `tenantId + accountNumber` |
| Order from an e-commerce system | `sourceSystem + externalOrderId` |

A good business key needs clear rules:

- Define the exact uniqueness scope: system-wide, per tenant, or per data source.
- Have a value when the node is created and never be blank.
- Remain stable throughout the object's lifecycle.
- Follow consistent normalization rules before saving.
- Be respected by every write path, including imports, batch jobs, and custom Cypher.

Do not pick display names, addresses, or statuses as keys if they can change or collide. If codes from two source systems can overlap, include the source in a composite key rather than assuming the code is globally unique across the graph.

## 2. Distinguishing @Id, Business Keys, and Uniqueness Constraints

These three concepts are related but do not replace one another:

| Component | Role |
|---|---|
| SDN `@Id` | Identifies the property SDN uses as the entity's persistence identity |
| Business key | Identifies the object by business rules, such as a customer code |
| Neo4j uniqueness constraint | Enforces that a value or combination of values is non-duplicate within the declared label/type scope |

Example of an entity with a Neo4j-generated internal ID and an external code provided by an ERP system:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Customer")
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String sourceSystem;

    private String externalId;

    private String name;

    // Constructors, getters, and setters omitted.
}
```

Here:

- `id` is the entity's persistence identity in SDN.
- `sourceSystem + externalId` is the business key.
- A uniqueness constraint will protect the `sourceSystem + externalId` combination in Neo4j.

Annotating a field with `@Id` does not automatically create a uniqueness constraint in the database. Likewise, declaring a field named `externalId` does not make its values unique automatically. The constraint must be created in the Neo4j schema.

If an application uses the business key itself as `@Id`, you still need to create the corresponding constraint in the database to protect data from other write paths and concurrent transactions.

## 3. Creating a Single-Property Uniqueness Constraint

Suppose every `Customer` node must have a unique `customerCode`. Create the constraint:

```cypher
CREATE CONSTRAINT customer_code_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerCode IS UNIQUE;
```

Explanation:

- `customer_code_unique` is the constraint name.
- `FOR (c:Customer)` limits the scope to nodes carrying the `Customer` label.
- `REQUIRE c.customerCode IS UNIQUE` requires `customerCode` values present on nodes in that scope to be non-duplicate.

Once the constraint exists, any create or update operation that violates uniqueness will fail. The database enforces the rule across all write paths, not just operations going through repositories.

You can inspect constraints:

```cypher
SHOW CONSTRAINTS;
```

Use meaningful, stable constraint names so migrations are easy to audit, deploy, and roll back. Constraint names must be unique among schema objects in the database.

### Scope of a Uniqueness Constraint

A constraint on `Customer.customerCode` only applies to nodes with the `Customer` label. A node carrying only the `Supplier` label can have the same value in its `customerCode` property without violating that constraint.

If a node carries both `Customer` and another label, it still falls under the constraint scope because it has the `Customer` label.

A uniqueness constraint also does not imply that the property is required to exist. This deserves special attention when a business key must never be null or empty.

## 4. Creating a Composite Uniqueness Constraint

Some keys are only unique when multiple properties are combined. For instance, customer codes from source systems are only unique per system, requiring the `sourceSystem + externalId` pair.

```cypher
CREATE CONSTRAINT customer_source_external_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.sourceSystem, c.externalId) IS UNIQUE;
```

This constraint allows:

| sourceSystem | externalId | Result |
|---|---|---|
| `ERP_A` | `C-100` | Valid |
| `ERP_A` | `C-101` | Valid |
| `ERP_B` | `C-100` | Valid |
| `ERP_A` | `C-100` again | Uniqueness violation |

The combination of properties forms the key. Each individual property can still repeat.

Composite constraints are useful in multi-tenant models, multi-source data synchronization, or whenever a code is only unique within a business scope.

### When to Use a Single Constraint vs. a Composite Constraint?

- Use a single constraint if one property is already unique within the label's scope.
- Use a composite constraint if the business rule defines uniqueness by a combination of multiple properties.
- Do not create multiple single constraints when the real requirement is a unique combination; two single constraints forbid duplicates on each individual property and alter the business rule.
- Do not add descriptive or mutable properties to a composite key just to avoid temporary collisions.

For example, if two tenants can have the same `accountNumber`, a single constraint on `accountNumber` is too strict. The right constraint is `(tenantId, accountNumber)`.

## 5. Uniqueness Does Not Mean a Property Is Required

A Neo4j property uniqueness constraint only checks nodes that have all declared properties. With a composite constraint, a node must possess every property in the combination to fall under uniqueness checking.

For example:

```cypher
CREATE CONSTRAINT customer_source_external_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.sourceSystem, c.externalId) IS UNIQUE;
```

The following nodes may escape constraint checking because one or both properties are missing:

```cypher
CREATE (:Customer {sourceSystem: 'ERP_A'});
CREATE (:Customer {externalId: 'C-100'});
CREATE (:Customer {name: 'Unsynchronized customer'});
```

If the business requires every Customer to have both `sourceSystem` and `externalId`, there are two approaches:

1. Use a node key constraint if your Neo4j edition and version support it. A node key guarantees both property existence and uniqueness of the value combination.
2. If using a property uniqueness constraint, validate both required properties across all write paths; you can supplement with property existence constraints when your edition supports them.

Node key constraint:

```cypher
CREATE CONSTRAINT customer_business_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.sourceSystem, c.externalId) IS NODE KEY;
```

Node key constraints are an Enterprise feature. Property existence constraints also depend on edition. Check your Neo4j edition before using them.

On Neo4j Community without node key constraints, a property uniqueness constraint still protects the values that are present. However, the application must ensure every Customer node has both business key properties. Validation in the service layer must be applied consistently across repositories, import jobs, and custom Cypher.

## 6. Normalizing Keys Before Saving

A uniqueness constraint compares the exact values stored in Neo4j. It does not automatically know that two strings differing in letter case or whitespace represent the same identifier under your application's business rules.

For example, if your application treats `ab-100` and `AB-100` as the same code, normalize before writing:

```java
import java.util.Locale;

public String normalizeExternalId(String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException(
                "externalId must not be blank");
    }

    return value.trim().toUpperCase(Locale.ROOT);
}
```

This is only an example for an identifier defined as case-insensitive. Use a normalization rule suited to the actual key type; do not mechanically uppercase every string.

For email addresses, if business policy treats emails as case-insensitive, you can store an additional canonical property such as `emailCanonical` and place a uniqueness constraint on it. Whitespace, Unicode, and casing rules must be aligned across all services.

For example:

```cypher
CREATE CONSTRAINT customer_email_canonical_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.emailCanonical IS UNIQUE;
```

You can keep the original email for display and use `emailCanonical` for identity lookups. What matters is that every write path computes the canonical value using the exact same rule.

## 7. Uniqueness Constraints Are Backed by Indexes

A property uniqueness constraint in Neo4j is backed by a range index. This index lets the database quickly locate values to check and supports queries looking up records by the key.

This has two implications:

- The constraint protects data integrity.
- The backing index makes uniqueness checks and property lookups more efficient.

There is no need to create an additional range index on the exact same label and property already covered by a unique constraint. Creating an index of the same type and schema can conflict with the constraint's backing index.

You can inspect existing indexes:

```cypher
SHOW INDEXES;
```

If a query looks up nodes by business key, the planner can use the corresponding index. Use `EXPLAIN` to view the plan without running the query, or `PROFILE` to measure execution on representative data:

```cypher
EXPLAIN
MATCH (c:Customer {
    sourceSystem: $sourceSystem,
    externalId: $externalId
})
RETURN c;
```

Indexes speed up lookups, while constraints are what enforce uniqueness. A regular index does not stop two nodes from having the same value.

## 8. Preparing Data Before Creating Constraints

If the graph already contains duplicate data, creating a uniqueness constraint will fail. Before deploying, inspect the existing data.

Find duplicate single keys:

```cypher
MATCH (c:Customer)
WHERE c.customerCode IS NOT NULL
WITH c.customerCode AS customerCode,
     count(*) AS occurrences
WHERE occurrences > 1
RETURN customerCode, occurrences
ORDER BY occurrences DESC;
```

Find duplicate composite combinations:

```cypher
MATCH (c:Customer)
WHERE c.sourceSystem IS NOT NULL
  AND c.externalId IS NOT NULL
WITH c.sourceSystem AS sourceSystem,
     c.externalId AS externalId,
     count(*) AS occurrences
WHERE occurrences > 1
RETURN sourceSystem, externalId, occurrences
ORDER BY occurrences DESC;
```

Find nodes missing key properties:

```cypher
MATCH (c:Customer)
WHERE c.sourceSystem IS NULL
   OR c.externalId IS NULL
RETURN c;
```

Once violating data is found, do not delete duplicate nodes automatically. Those nodes may carry different relationships. The cleanup workflow should:

1. Identify the canonical node to keep.
2. Compare properties and data sources.
3. Move or merge relationships onto the canonical node if needed.
4. Resolve data differences according to business rules.
5. Delete the redundant nodes after relationships are preserved.
6. Re-run the duplicate and missing-property checks.
7. Create the constraint and verify it is active.

Creating a constraint may need to scan existing data and can take time depending on graph size. Run it via a controlled migration, assess the impact on a live environment, and prepare a recovery plan if the migration fails.

## 9. Managing Constraints with Migrations

With modern Spring Data Neo4j, the database schema should be managed separately via migrations. `@Index`, `@CompositeIndex`, and `@Required` belong to the legacy Neo4j-OGM mechanism and were removed from modern SDN; do not rely on them expecting the framework to auto-create uniqueness constraints.

A migration can contain:

```cypher
CREATE CONSTRAINT customer_source_external_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.sourceSystem, c.externalId) IS UNIQUE;
```

You can use a Neo4j migration tool such as Neo4j Migrations or Liquigraph to version schema changes. The deployment flow usually consists of:

- Migrations that inspect and clean up data.
- Migrations that create constraints.
- Deploying application code that relies on the business key.
- Checking constraint status after deployment.

Do not let every application startup infer and alter the production schema from entity models. Explicit migrations allow changes to be reviewed, deployment order to be controlled, and multiple application versions to coordinate safely.

If you need to drop a constraint in a rollback migration:

```cypher
DROP CONSTRAINT customer_source_external_unique IF EXISTS;
```

Only drop a constraint when you understand the impact. While the constraint is absent, write paths can introduce duplicate data. If a migration needs to change a business key, design a transition phase so both old and new constraints protect the data whenever possible.

## 10. Combining MERGE with Uniqueness Constraints

`MERGE` matches an existing pattern or creates it if absent. For a business-key node, use the exact properties protected by the constraint:

```cypher
MERGE (c:Customer {
    sourceSystem: $sourceSystem,
    externalId: $externalId
})
ON CREATE SET
    c.createdAt = datetime()
SET
    c.name = $name,
    c.updatedAt = datetime()
RETURN c;
```

In this example:

- `sourceSystem + externalId` is the identity.
- `createdAt` is only set when a new node is created.
- `name` and `updatedAt` are updated for both newly created and existing nodes.

Do not put mutable properties such as `name`, `status`, or `updatedAt` into the identity pattern. If the pattern includes both the business key and mutable attributes, a later call may fail to match the existing node once those attributes change, causing the query to attempt creating another pattern and potentially violating the constraint.

### MERGE Alone Does Not Guarantee Uniqueness Under Concurrent Writes

A `MATCH`-then-`CREATE` sequence has a race condition: two transactions can both fail to find the node and both create a new one. `MERGE` expresses match-or-create, yet to guarantee that a business-key node is not duplicated under concurrent writes, you need a uniqueness constraint on the exact property or property combination in the pattern.

When the constraint exists, Neo4j uses its backing index to guard node creation on that key. If a write violates another constraint or the input data breaks the contract, the query can still fail. The application must handle errors according to business logic and not assume every write failure is transient.

## 11. Integrating Business Keys into SDN Repositories

The entity and repository can be declared as follows:

```java
import java.util.Optional;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.repository.Neo4jRepository;

@Node("Customer")
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String sourceSystem;

    private String externalId;

    private String name;

    // Constructors, getters, and setters omitted.
}

public interface CustomerRepository
        extends Neo4jRepository<Customer, Long> {

    Optional<Customer> findBySourceSystemAndExternalId(
            String sourceSystem,
            String externalId);

    boolean existsBySourceSystemAndExternalId(
            String sourceSystem,
            String externalId);
}
```

Derived queries use the entity's Java property names. Uniqueness constraints in Neo4j use the property names stored in the graph; if an entity maps a property with `@Property`, ensure your migrations use that exact stored name.

Because the business key is protected by a composite constraint, repository methods can represent the result as `Optional<Customer>` under an at-most-one-node contract. If legacy data or another write path created duplicates before the constraint existed, the method can fail with a cardinality error when multiple nodes are returned. Do not use a single-result return type to mask duplicate data.

### Custom Query Using MERGE

You can declare an upsert with `@Query`:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface CustomerRepository
        extends Neo4jRepository<Customer, Long> {

    @Query("MERGE (c:Customer {sourceSystem: $sourceSystem, " +
           "externalId: $externalId}) " +
           "ON CREATE SET c.createdAt = datetime() " +
           "SET c.name = $name, c.updatedAt = datetime() " +
           "RETURN c")
    Customer upsert(
            @Param("sourceSystem") String sourceSystem,
            @Param("externalId") String externalId,
            @Param("name") String name);
}
```

This query requires a uniqueness constraint on the exact `sourceSystem + externalId` combination. You must also validate the key parameters before calling the query because `MERGE` does not accept null properties in a pattern.

If a business operation spans multiple graph operations that must succeed or roll back together, place a transaction boundary on the service using `@Transactional`. Transactions group changes together, while uniqueness constraints protect the business key; the two mechanisms solve different problems.

## 12. Handling Concurrent Requests Writing the Same Business Key

Suppose two requests send the same key at the same time:

```text
sourceSystem = ERP_A
externalId   = C-100
```

If both invoke an upsert with the same pattern and the composite uniqueness constraint exists, the database prevents creating two Customer nodes with the same key combination.

The application should clearly define how to handle this:

- If both requests carry the same business key and equivalent payloads, it can return the same upserted node.
- If the payloads differ, specify which data source has authority to update or which request is newer.
- If a write violates a constraint, re-read the node by business key to inspect the current state or return an appropriate conflict response.
- If an error is identified as transient, only retry under a bounded policy and ensure the operation is idempotent.

Do not use an existence check in the service as the sole safeguard:

```java
if (!customerRepository
        .existsBySourceSystemAndExternalId(source, externalId)) {
    customerRepository.save(customer);
}
```

The snippet above may work under sequential load, but it is unsafe against two concurrent requests. Both can receive `false` and then both save. A database-level constraint is the final line of defense.

## 13. Uniqueness Constraints vs. Regular Indexes

| Characteristic | Regular index | Uniqueness constraint |
|---|---|---|
| Speeds up property lookups | Yes | Yes, via its backing index |
| Prevents duplicate values | No | Yes |
| Acts as a guard for concurrent writes | No | Yes |
| Can create an identical schema index alongside a unique constraint | Should not | The constraint already has a backing index |
| Best suited for | Searching/filtering on non-unique properties | Business keys that must be unique |

Do not create a unique constraint just because a property is frequently searched. If duplicate values are allowed, use an index suited to the queries. Conversely, if the business requires uniqueness, a regular index is not enough.

## 14. Testing Uniqueness Constraints

You should test at two levels: database schema constraints and repository behavior.

### Testing Constraints in the Database

After creating the constraint, try creating two nodes with the same business key:

```cypher
CREATE (:Customer {
    sourceSystem: 'ERP_A',
    externalId: 'C-100'
});

CREATE (:Customer {
    sourceSystem: 'ERP_A',
    externalId: 'C-100'
});
```

The second statement must fail because it violates the composite uniqueness constraint.

Try the same `externalId` with a different `sourceSystem`:

```cypher
CREATE (:Customer {
    sourceSystem: 'ERP_B',
    externalId: 'C-100'
});
```

This statement is valid because the combination of the two properties differs.

### Testing the Repository

With SDN, integration tests should verify:

1. Saving a Customer with a valid business key succeeds.
2. Looking it up via the derived query returns the right node.
3. Upserting the same business key does not create a second node.
4. Changing `name` does not create a new node since name is not in the identity pattern.
5. Different tenants or data sources are allowed to share the same external ID when permitted by the composite key.
6. Missing key properties are rejected by validation or key/existence constraints.
7. Two independent transactions writing the same business key do not create duplicates.
8. Existing duplicate data causes the constraint migration to fail until resolved.

Repository test skeleton:

```java
@DataNeo4jTest
class CustomerBusinessKeyTest {

    @Autowired
    private CustomerRepository customerRepository;

    @Test
    void shouldFindCustomerByCompositeBusinessKey() {
        // Save Customer with sourceSystem = ERP_A, externalId = C-100.
        // Call findBySourceSystemAndExternalId("ERP_A", "C-100").
        // Verify the expected Customer is returned.
    }

    @Test
    void shouldUpsertWithoutCreatingDuplicate() {
        // Call upsert twice with the same business key.
        // Use a Cypher count to verify only one Customer node exists.
    }
}
```

For concurrency tests, use two independent transactions or appropriate separate connections/subscriptions. Do not wrap the entire test in a single transaction and execute two calls sequentially, as that does not simulate a race condition.

## 15. Common Mistakes

| Mistake | Cause | How to fix |
|---|---|---|
| Thinking `@Id` creates business uniqueness | Confusing mapping identity with database constraints | Create a separate uniqueness constraint |
| Using a regular index for a business key | Indexes do not prevent duplicate values | Use a property uniqueness constraint |
| Using a single constraint when keys are tenant-scoped | Uniqueness scope is too broad | Use a composite constraint |
| Using a composite constraint while ignoring null properties | Nodes missing a property may fall outside uniqueness checks | Validation or node key/existence constraint |
| Putting name or status in a `MERGE` pattern | Mutable properties alter identity | Only use stable keys in the pattern |
| Relying solely on `existsBy...` before saving | Race condition between check and create | Use `MERGE` together with a uniqueness constraint |
| Creating constraints while the graph has duplicates | Migration fails | Detect, merge, and clean up data first |
| Creating an extra index matching the backing index | The constraint already creates the corresponding index | Check `SHOW INDEXES` first |
| Using `@Index(unique = true)` in modern SDN | Legacy Neo4j-OGM annotation | Manage schema via Cypher migrations |
| Not normalizing keys | Values differing in casing/whitespace may be treated as distinct | Apply canonicalization per business rules |
| Catching all write errors and retrying | Permanent constraint violations do not self-heal | Classify errors and only retry transient failures |

## 16. Self-Check

1. How does a business key differ from SDN's `@Id`?
2. Why does a business key need a database-level uniqueness constraint?
3. When should you use a single-property uniqueness constraint vs. a composite one?
4. Does a composite uniqueness constraint check nodes missing one of the properties?
5. How does a node key constraint differ from a property uniqueness constraint?
6. Why does a uniqueness constraint both protect data and have a backing index?
7. Why shouldn't you create a regular index duplicating a constraint's backing index?
8. Why does `MERGE` need to be paired with a uniqueness constraint under concurrent writes?
9. Why shouldn't mutable properties appear in the identity pattern?
10. What data checks are needed before creating a constraint on an active graph?
11. Why does modern SDN recommend managing constraints via migrations instead of entity annotations?
12. How do you test two transactions writing the same business key concurrently?

Create a `Customer` entity with an internal ID and the `sourceSystem + externalId` business key. Create a composite uniqueness constraint, write a repository finder, and implement an upsert using `MERGE`. Try creating two customers with the same key in the same source system, then try the same external ID from two different sources. Next, test missing one property, normalize the key per business rules, and run two independent transactions to confirm the graph contains no duplicate nodes.

## References

- [Neo4j Cypher Manual — Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/)
- [Neo4j Cypher Manual — Create constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/)
- [Neo4j Cypher Manual — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Cypher Manual — Constraint syntax](https://neo4j.com/docs/cypher-manual/current/schema/syntax/)
- [Spring Data Neo4j — Migrating from SDN+OGM](https://docs.spring.io/spring-data/neo4j/reference/appendix/migrating.html)
