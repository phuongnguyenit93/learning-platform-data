# Changing Business Keys, External Ingestion Data, and Duplicate Node Risks

## Lesson Objectives

After this lesson, you will be able to:

- Explain why business keys can change and the impact of changing a key used as `@Id`.
- Distinguish a node's identifier from codes sent by external systems.
- Design namespaced keys when ingesting data from multiple sources.
- Use `MERGE`, parameters, and unique constraints for repeatable data ingestion.
- Detect, evaluate, and resolve duplicate nodes without losing existing relationships.

## 1. Business Keys and Node Identity

An entity in Spring Data Neo4j needs an identifier to map the Java object to a node in Neo4j. The identifier is usually annotated with `@Id`. This value helps SDN find the right node when reading or updating data.

A business key is a code meaningful to organizational processes, such as a customer code, contract code, or account number. A business key can serve as an identifier if it is stable and unique within the application's scope. However, some business codes can change due to mergers, data standardization, system migrations, or numbering rule changes.

For example, a customer initially has code `CUS-0018`, which is later changed to `CUS-1042`. If the customer code is simultaneously `@Id`, changing the code means changing the identifier SDN uses to locate the node.

Three types of values must be distinguished:

| Type | Example | Role |
| --- | --- | --- |
| Stable technical identifier | UUID | Identifies the node throughout the data lifecycle |
| Business key | `CUS-0018` | Code visible to users or business systems |
| External source ID | `ERP-77` | Code sent by an integrated system; may only be unique within the source system |

Do not assume these three values are the same. When a code can change, using it as the node's sole identifier turns a code update into an identity change operation, impacting mapping, references, and integrations.

## 2. Choosing a Stable Identifier When Business Keys Can Change

If a business code is likely to change, a safer design is usually to use a stable technical ID as `@Id`, while storing the business key as a property with a unique constraint.

Example:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Customer")
public class Customer {

    @Id
    private String id; // Stable UUID

    @Property("customerCode")
    private String customerCode;

    @Version
    private Long version;

    private String displayName;

    protected Customer() {
    }

    public Customer(
            String id,
            String customerCode,
            String displayName) {
        this.id = id;
        this.customerCode = customerCode;
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public String getCustomerCode() {
        return customerCode;
    }
}
```

Here:

- `id` identifies the node throughout the entity's lifecycle.
- `customerCode` is a business property that can change per business workflows.
- `version` supports SDN entity state detection and optimistic locking.

Unique constraint for the customer code:

```cypher
CREATE CONSTRAINT customer_code_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerCode IS UNIQUE
```

When a customer's code changes, the application updates `customerCode` on the same node. The `id` value does not change, so relationships pointing to the node remain connected to the same entity.

If the system is required to use a business key as `@Id`, treat changing the key as a controlled identity migration workflow. Do not construct a new object carrying the new code and assume `save()` will automatically recognize it as the same customer. To SDN, a new `@Id` value can be treated as the identifier of a different entity; the result can be a new node or an error on state/version mismatch. Clearly locate the existing node, verify the target key is unused, update the identifier in a transactional workflow, and reload the entity after migration.

## 3. When Data Arrives from External Systems

Data ingested from an ERP, CRM, payment platform, or CSV files typically carries its own codes. A code unique within a source system is not necessarily unique across the entire graph.

For example:

- The ERP has a customer with code `10025`.
- The CRM also has a customer with code `10025`.
- These two records may be two distinct customers, or the same customer represented in two systems.

If you only store `externalId = "10025"` and use that property as a global key, data can be mis-ingested or overwritten.

### 3.1. Including the Data Source in the Identity Scope

An external key should include the source namespace, such as `sourceSystem` together with `externalId`. In multi-tenant systems, the scope may also require `tenantId`.

```text
sourceSystem = "ERP"
externalId   = "10025"
tenantId     = "tenant-a"
```

For SDN, the entity can still use a stable technical ID (such as a UUID) as `@Id`, while `sourceSystem` and `externalId` represent the record's identity in the source system. Create a unique constraint on the component properties so Neo4j protects the uniqueness of the source key:

```cypher
CREATE CONSTRAINT customer_external_identity IF NOT EXISTS
FOR (c:ImportedCustomer)
REQUIRE (c.sourceSystem, c.externalId) IS UNIQUE
```

If data is partitioned by tenant, include `tenantId` in the constraint:

```cypher
CREATE CONSTRAINT customer_tenant_external_identity IF NOT EXISTS
FOR (c:ImportedCustomer)
REQUIRE (c.tenantId, c.sourceSystem, c.externalId) IS UNIQUE
```

If the application needs a single composite key for easy lookups, standardize how it is constructed so the same set of values always yields the same key. If concatenating strings with a delimiter, ensure input values cannot make splitting ambiguous; you can use a structured encoding format or a hash of the normalized representation.

### 3.2. Normalizing Before Resolving Identity

Two values such as `"erp-77"` and `" ERP-77 "` might represent the same code under business rules. Before forming a key, define clear normalization rules:

- Trim leading and trailing whitespace if allowed by the source.
- Specify whether comparison is case-sensitive or case-insensitive.
- Preserve leading zeros if they are part of the code.
- Normalize Unicode if data can contain equivalent characters in multiple forms.
- Do not arbitrarily convert codes to numbers if the code format can include letters or leading zeros.
- Handle null or blank values before running queries.

Normalization must be consistent across all ingestion paths and lookup queries. Using one rule when writing and a different rule when looking up can cause the application to create a new record for an already existing entity.

## 4. Why Can External Ingestion Data Create Duplicate Nodes?

Some common causes:

1. **Using `CREATE` for every ingested row:** each run creates a new node, even when the same entity already exists.
2. **Missing unique constraints:** two concurrent operations can both check that no node exists yet and then create two nodes with the same key.
3. **Using an under-scoped key:** IDs from two different systems are treated as the same key or the same entity.
4. **Using mutable properties as keys:** changing an email, name, or customer code prevents queries from finding the old node.
5. **Putting volatile properties inside `MERGE`:** even a differing name or status causes the pattern not to match and can create a new node.
6. **Unnormalized input data:** differences in whitespace, casing, or formatting produce multiple keys.
7. **Non-idempotent re-ingestion:** re-running the same file or redelivering the same message creates extra nodes.
8. **Merging sources without reconciliation rules:** two different IDs for the same entity create two nodes without a source-identity link.

Duplicate nodes do not merely bloat data. They can skew aggregations, recommendations, path analysis, authorization checks, and relationship queries. If two duplicate nodes hold different relationships, deleting one node without merging its links can also cause business data loss.

## 5. Using MERGE for Repeatable Ingestion

In Cypher, `CREATE` always creates a new node or relationship. `MERGE` looks for a matching pattern; if none is found, it creates that pattern. Therefore, `MERGE` is generally suitable for upserting externally ingested data.

Example ingesting a customer by source and external code pair:

```cypher
MERGE (c:ImportedCustomer {
    sourceSystem: $sourceSystem,
    externalId: $externalId
})
ON CREATE SET
    c.displayName = $displayName,
    c.createdAt = datetime()
ON MATCH SET
    c.displayName = $displayName,
    c.updatedAt = datetime()
RETURN c
```

How to read this:

- `MERGE` looks for a node with label `ImportedCustomer` and matching both `sourceSystem` and `externalId`.
- If no node exists yet, `ON CREATE SET` assigns the initialization properties.
- If a node already exists, `ON MATCH SET` updates the properties allowed to synchronize.
- `RETURN c` returns the created or matched node.

Include only identity-defining properties in the `MERGE` pattern. Frequently changing properties such as display name, address, or status should go in `ON CREATE` and `ON MATCH`, or be governed by a dedicated sync policy. If `displayName` is placed in the `MERGE` map, the same customer with a changed name will form a different pattern.

`MERGE` allows a query to be re-run without intentionally creating new nodes for the same key. However, in environments with concurrent transactions, `MERGE` alone does not replace a unique constraint. The constraint is the database-level safeguard.

### 5.1. Creating Unique Constraints Before Ingesting Data

The ingestion pipeline should create constraints before running concurrent loads. If a constraint is added after data has already been ingested, check and resolve duplicate records first.

For a source-scoped external key:

```cypher
CREATE CONSTRAINT imported_customer_identity IF NOT EXISTS
FOR (c:ImportedCustomer)
REQUIRE (c.sourceSystem, c.externalId) IS UNIQUE
```

A unique constraint applies only when the properties have values; it does not force every node to possess all those properties. Thus, the application must still reject records missing `sourceSystem` or `externalId` before invoking `MERGE`.

A safe ingestion pipeline typically consists of:

1. Verifying schema and constraints.
2. Validating, normalizing, and rejecting records missing keys.
3. Deduplicating/grouping rows with the same identity within a batch.
4. Running upserts by the normalized key.
5. Recording counts of created, updated, skipped, and failed items.
6. Reconciling results after ingestion.

### 5.2. Avoiding MERGE Across Large Multi-Node Patterns

When ingesting both nodes and relationships, separate locating nodes by identity from creating relationships:

```cypher
MERGE (customer:ImportedCustomer {
    sourceSystem: $sourceSystem,
    externalId: $externalId
})
MERGE (product:Product {productCode: $productCode})
MERGE (customer)-[r:PURCHASED]->(product)
ON CREATE SET r.firstSeenAt = datetime()
SET r.lastSeenAt = datetime()
```

Nodes are resolved individually by their keys, and then the relationship is connected between the two found or newly created nodes. This clarifies each entity's identity and reduces the risk of recreating an entire long pattern when one part of the pattern fails to match.

Each node type needs an appropriate key and constraint. If `productCode` is not unique, `MERGE` on product can still match the wrong node or create extra nodes. If the business allows repeated purchases of the same product, decide whether the `PURCHASED` relationship represents an aggregated link or a separate purchase event; if individual events, each purchase should have its own identity instead of collapsing all of them into one relationship.

## 6. Using Cypher in Spring Data Neo4j

You can place upsert queries on a repository using `@Query`. Input values are passed through parameters rather than concatenated directly into the query string.

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface ImportedCustomerRepository
        extends Neo4jRepository<ImportedCustomer, String> {

    @Query("""
        MERGE (c:ImportedCustomer {
            sourceSystem: $sourceSystem,
            externalId: $externalId
        })
        ON CREATE SET
            c.id = $id,
            c.version = 0,
            c.displayName = $displayName,
            c.createdAt = datetime()
        ON MATCH SET
            c.displayName = $displayName,
            c.version = coalesce(c.version, 0) + 1,
            c.updatedAt = datetime()
        RETURN c
        """)
    ImportedCustomer upsertFromSource(
        @Param("id") String id,
        @Param("sourceSystem") String sourceSystem,
        @Param("externalId") String externalId,
        @Param("displayName") String displayName
    );
}
```

The application pre-generates a UUID as the technical ID for the upsert call, such as `UUID.randomUUID().toString()`. If the node already exists, `MERGE` keeps the old ID and ignores `$id`; if a new node is created, the initial ID and version are written with the node. Corresponding entity:

```java
@Node("ImportedCustomer")
public class ImportedCustomer {

    @Id
    private String id;

    @Version
    private Long version;

    private String sourceSystem;
    private String externalId;
    private String displayName;

    protected ImportedCustomer() {
    }
}
```

In a real system, verify the custom query's return type and the entity's required fields. This example increments `version` on update so the returned entity has the new version, but custom Cypher does not automatically apply optimistic locking like a standard `save()` operation; add a version condition or source-timestamp comparison policy if write flows can race. Legacy nodes must have ID and version backfilled before being mapped into an entity with this structure.

When ingested data is processed in large batches, you can use `Neo4jClient` or `Neo4jTemplate` to control results and batching. Regardless of the API used, the identity principles stay the same: parameterize inputs, match by stable keys, add constraints, and clearly specify which properties are allowed to update.

## 7. Changing a Business Key Currently Used as @Id

If the current system uses a business code as `@Id`, changing the code must be handled as an identity change. Do not merely edit a field on the object and call `save()` without checking the target node, version state, and systems referencing the old code.

Suppose `customerCode` is currently `@Id` and must change from `CUS-0018` to `CUS-1042`. Safe process:

1. Confirm this is the same customer, not two profiles that need merging.
2. Verify the new code does not already belong to another node.
3. Check unique constraints and external references still storing the old code.
4. Perform the migration in an appropriate transaction to update the identifier property on the exact node.
5. If the entity uses `@Version`, ensure the migration coordinates with the version; after migration, reload the entity to avoid using a stale object with an outdated version or ID.
6. Update source systems, APIs, caches, messages, and lookup tables according to the cutover plan.
7. Reconcile node and relationship counts before concluding the migration.

Example checking whether the target code already exists:

```cypher
MATCH (c:Customer {customerCode: $newCode})
RETURN c
```

If a result is returned, identify the owner of that code before changing anything. Never overwrite or merge two customers merely because they share similar names or addresses.

When updating a property currently used as `@Id` directly, coordinate with the version mechanism and entity state in the application. Depending on the implementation, migration can be carried out with a carefully managed Cypher query, followed by reloading the entity. For systems that can be redesigned, switching to a stable UUID as `@Id` and keeping the business key in a separate property makes future code changes simpler.

## 8. Detecting and Resolving Duplicate Nodes

Before merging data or creating constraints, find nodes sharing the same source key:

```cypher
MATCH (c:ImportedCustomer)
WHERE c.sourceSystem IS NOT NULL
  AND c.externalId IS NOT NULL
WITH c.sourceSystem AS source,
     c.externalId AS externalId,
     collect(c) AS nodes
WHERE size(nodes) > 1
RETURN source,
       externalId,
       size(nodes) AS duplicateCount,
       [n IN nodes | elementId(n)] AS nodeIds
ORDER BY duplicateCount DESC
```

This query groups nodes by source identity and displays groups with more than one node. It is strictly for inspection; it does not delete data automatically.

Do not handle duplicate nodes by arbitrarily deleting one node. Before merging, you must:

- Determine the canonical node based on the authoritative source and business rules.
- Compare properties, change history, and data provenance.
- Inspect all incoming and outgoing relationships of each node.
- Move relationships that should be kept onto the canonical node; check for duplicate relationships after moving.
- Record the mapping from old IDs to the canonical ID to update external references.
- Delete redundant nodes only after reconciliation and with recoverability per operational policy.

For large datasets, run the merge workflow in batches with logging, checkpoints, and resumability after failures. Avoid executing a bulk delete query solely because two nodes share the same name.

## 9. Idempotency and Repeated Synchronization

An ingestion process is idempotent when re-running the same input creates no extra entities and causes no unintended state changes outside the defined policy. Idempotency is critical because messages can be redelivered, batches can be retried after failures, or source systems can replay data. `MERGE` helps avoid creating extra nodes for the same identity, yet a statement can still produce side effects on every run if `ON MATCH` always mutates timestamps, counters, or versions.

To achieve this:

- Define stable identity and normalize before writing.
- Use `MERGE` on identity, keeping volatile properties out of the key.
- Establish corresponding unique constraints.
- Separate properties set only on creation from properties allowed to update during synchronization.
- Record source and synchronization timestamp for traceability.
- Define rules for late-arriving stale data: use source timestamps/versions to avoid overwriting newer data.
- Handle unique constraint errors by reloading the node by canonical key and deciding an appropriate retry; never automatically fall back to `CREATE`.

For example, if a source sends a record with an `updatedAt` older than existing data, `ON MATCH SET` should not overwrite the latest information. You can compare timestamps or source versions in the query, or enforce sync rules in the service before updating. If replaying the same event must be prevented, store the applied event ID or source version and update properties and version only when receiving a newer event; do not increment version for an already processed message.

## 10. Common Mistakes

| Mistake | Prevention |
| --- | --- |
| Using a mutable business code as `@Id` | Use a stable surrogate ID and keep the business code in a separate property when possible |
| Using an external ID without a namespace | Combine source, tenant, and external ID according to the actual uniqueness scope |
| Putting name or status into the `MERGE` map | Use only identity properties in the pattern; update volatile properties with `ON MATCH SET` |
| Using `CREATE` when re-ingesting the same data | Use `MERGE` by canonical key and unique constraints |
| Assuming `MERGE` alone guarantees uniqueness under concurrent writes | Create unique constraints in Neo4j |
| Allowing null or blank external IDs | Validate inputs before calling Cypher |
| Deleting duplicate nodes before migrating relationships | Plan the merge, transfer links, and reconcile first |
| Changing `@Id` and continuing to use the old entity | Reload the entity and synchronize version after migration |
| Overwriting newer data with older messages | Compare source timestamps or versions |

## 11. Self-Check Questions

1. Why can a business key be unsuitable as `@Id`?
2. When should you use a stable UUID as the identifier and keep the business key as a property?
3. Why do external IDs need a source system or tenant namespace?
4. What is the difference between `CREATE` and `MERGE` in data ingestion pipelines?
5. Why is a unique constraint still necessary even when queries already use `MERGE`?
6. Which properties belong in the `MERGE` pattern, and which belong in `ON MATCH SET`?
7. What must be done before changing a business key currently used as `@Id`?
8. Why should you not delete duplicate nodes before inspecting their relationships?
9. How does an idempotent data ingestion pipeline help a system handle message replays?

## Conclusion

Business keys and IDs from external systems are important data, yet they are not always stable node identifiers. When a business key can change, using a stable technical ID as `@Id` and storing the business code in a separate property ensures updates have minimal impact on identity and relationships.

For externally ingested data, define namespaces, normalize keys, check for missing values, use `MERGE` on identity properties, and create unique constraints in Neo4j. When duplicate nodes are found, reconcile sources and merge properties and relationships in a controlled way before deleting redundant data. These principles make synchronization pipelines repeatable and reduce the risk of duplicate records in the graph data layer.
