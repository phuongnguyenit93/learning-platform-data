# Safe Re-Runnable Data Imports with MERGE and Constraints

## Lesson Objectives

A data import job can be re-run due to timeouts, network errors, worker restarts, or an operator needing to reload a file. If every run uses `CREATE`, the same source row can spawn duplicate nodes and relationships. This skews counts, increases storage costs, and causes graph queries to return unintended results.

In Neo4j, `MERGE` is the foundation for matching or creating a pattern. However, safe re-imports in an environment with concurrent transactions require combining `MERGE` with stable identity keys and uniqueness constraints. At the same time, you must normalize input data, separate node and relationship import steps, perform controlled updates, and design re-runnable batches.

This lesson shows how to build an import workflow that can be re-run multiple times without creating duplicate data, how to integrate Cypher with Spring Data Neo4j (SDN), and how to test the idempotency of the entire job.

## 1. What Is an Idempotent Import?

An import operation is considered idempotent when re-running the same source data does not alter the graph state already achieved after the first successful run. If we denote `F_D` as the operation of importing data `D` onto a graph, this property can be expressed as:

```text
F_D(F_D(G)) = F_D(G)
```

For example, a file contains a customer with key `ERP_A + C-100`. After the first run, the graph has one corresponding Customer node. When the same file is run again, the job must match that node and perform controlled updates; it must not create a second node.

Distinguish three concepts:

| Concept | Meaning |
|---|---|
| Idempotency | Re-running the same request produces no unintended additional effects |
| Upsert | Match an existing record to update, or create a new one if absent |
| Uniqueness constraint | Database rejects data violating a uniqueness rule |

`MERGE` is commonly used to implement upserts. Constraints protect identity keys across concurrent writers. Both support idempotency, though neither makes every statement in a job idempotent on its own.

For example, `SET c.lastImportedAt = datetime()` mutates the node on every re-run. `SET c.importCount = c.importCount + 1` also introduces a cumulative side effect. If identical inputs must produce the exact same state, update properties solely from source data or set creation metadata only inside `ON CREATE`.

## 2. Choosing Stable Identity Keys Before Importing

Each node type needs a key that identifies the same entity across import runs. This key is typically a business key from the source system.

Examples:

| Node | Identity Key |
|---|---|
| Customer | `sourceSystem + externalId` |
| Product | `supplierId + productCode` |
| Order | `sourceSystem + externalOrderId` |
| Account | `tenantId + accountNumber` |

Do not use display names, addresses, or statuses as keys if those attributes can change. Nor should you put all node properties into the `MERGE` pattern: a minor change in a descriptive property would stop the pattern from matching the existing node.

Example entity:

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

    private long sourceVersion;

    // Constructor, getters, and setters omitted.
}
```

In this example:

- `id` is the persistence identifier managed by SDN.
- `sourceSystem + externalId` is the business key for the imported data.
- `sourceVersion` is the update version or sequence number from the source system.

If the source system does not provide a version, you can use a reliable update timestamp or a source precedence rule. Do not use the worker's message reception time as a version if workers can process messages out of order.

## 3. Creating Uniqueness Constraints Before Importing

Create a composite uniqueness constraint on the exact business key:

```cypher
CREATE CONSTRAINT customer_source_external_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.sourceSystem, c.externalId) IS UNIQUE;
```

The constraint ensures two nodes with the `Customer` label cannot share the same `sourceSystem + externalId` combination when both properties are present. The constraint also creates a backing index so Neo4j can look up keys efficiently during `MERGE`.

If every Customer must carry both properties, you can use a node key constraint when your Neo4j edition and version support it:

```cypher
CREATE CONSTRAINT customer_business_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.sourceSystem, c.externalId) IS NODE KEY;
```

A node key constraint enforces both existence and uniqueness of the properties in the combination. This feature is edition-dependent; if unavailable, combine a uniqueness constraint with validation across all write paths.

Verify constraints after deployment:

```cypher
SHOW CONSTRAINTS;
```

Do not wait until import time to create constraints. If the graph already contains data, check for and clean duplicates before creating constraints. Use versioned migrations to manage schema instead of letting individual jobs arbitrarily create or drop constraints at runtime.

### Why Are Constraints Needed Even When Using MERGE?

`MERGE` searches for a pattern and creates it if absent. When transactions run sequentially, the same pattern usually matches on subsequent runs. However, if two concurrent transactions look up a non-existent key at the same time, `MERGE` alone does not guarantee a single node.

A constraint is the database-level guardrail: it protects identity even across concurrent requests, import workers, or other applications writing simultaneously. Therefore, the practical rule is to create constraints first, then import data using `MERGE`.

## 4. Normalizing and Validating Source Data

`MERGE` matches by actual value and data type. The following values may not be treated as the same key:

- `"C-100"` and `"C-100 "` (trailing whitespace).
- `"erp_a"` and `"ERP_A"` if key rules are case-sensitive.
- String `"00125"` and integer `125`.
- Unicode strings with different representations despite looking identical.

Normalize before building patterns:

```java
import java.util.Locale;

public String normalizeExternalId(String raw) {
    if (raw == null || raw.isBlank()) {
        throw new IllegalArgumentException(
                "externalId must not be blank");
    }

    return raw.trim().toUpperCase(Locale.ROOT);
}
```

This is an example for codes defined as case-insensitive. Do not convert every key to uppercase mechanically; follow the exact rules of the source system. If leading zeros are significant, keep the code as a string and do not coerce it to a number.

Validate mandatory identity fields before running Cypher. `MERGE` does not allow null properties inside the pattern. For composite keys, if one component is missing, do not substitute an empty string or placeholder value, because distinct records could collapse into the same identity.

Split input data into three groups:

1. Valid and ready to import.
2. Duplicate keys within the same file, requiring deduplication or a precedence rule.
3. Invalid, requiring logging for correction or routing to quarantine.

## 5. MERGE Nodes by Key, Update Properties Outside the Pattern

Example Customer import:

```cypher
MERGE (c:Customer {
    sourceSystem: $sourceSystem,
    externalId: $externalId
})
ON CREATE SET
    c.createdAt = $sourceCreatedAt,
    c.name = $name,
    c.sourceVersion = $sourceVersion
SET
    c.name = $name,
    c.updatedAt = $sourceUpdatedAt
RETURN c;
```

The `MERGE` pattern contains only the identity properties. Descriptive properties are updated in `ON CREATE` or `SET`.

However, the query above still overwrites `name` on every run. If source data can arrive out of order, an older record imported later can overwrite newer data. To prevent this, use a strictly ordered version or timestamp.

### Applying Only Newer Updates

Suppose `sourceVersion` is a monotonically increasing integer in the source system:

The convention in this example is non-negative versions; `-1` is used as a sentinel for legacy nodes lacking a version.

```cypher
MERGE (c:Customer {
    sourceSystem: $sourceSystem,
    externalId: $externalId
})
ON CREATE SET
    c.createdAt = $sourceCreatedAt,
    c.name = $name,
    c.sourceVersion = $sourceVersion
WITH c
WHERE $sourceVersion > coalesce(c.sourceVersion, -1)
SET
    c.name = $name,
    c.sourceVersion = $sourceVersion,
    c.updatedAt = $sourceUpdatedAt
RETURN c;
```

How it works:

- New nodes are created with the source row's version and data.
- Rows with a higher version update the existing node.
- Rows with an equal or lower version leave the node unchanged.
- Re-running the same row causes no state change after the first write.

If two rows have the same version but different payloads, that is a source data conflict. Detect and resolve it via business rules rather than letting the outcome depend on row order.

### Partial Property Updates Using SET +=

When input data is a map and you only want to update supplied keys:

```cypher
MATCH (c:Customer {
    sourceSystem: $sourceSystem,
    externalId: $externalId
})
SET c += $properties;
```

`SET c += map` applies only the keys present in the map; other properties are preserved. By contrast, `SET c = map` replaces the entire property map and can remove properties missing from the map. For incremental imports, `+=` is usually safer.

Do not include identity properties such as `sourceSystem` and `externalId` in the update map if they must not change. Build the map from an allowlist of writable fields to prevent an unintended payload from altering business keys.

Note: null values in the map can delete the corresponding properties. Clearly define whether null means "delete value," "do not update," or "source unknown." If null means do not update, strip those keys from the map before binding or handle them with explicit Cypher conditions.

## 6. Deduplicating Source Rows Before Writing

Even when the database has constraints, a file may contain multiple rows sharing the same business key. If those rows have differing payloads, sequential processing can cause a later row to overwrite an earlier one.

Before importing, check for duplicates in the source. For a list already bound in Cypher:

```cypher
UNWIND $rows AS row
WITH row.sourceSystem AS sourceSystem,
     row.externalId AS externalId,
     count(*) AS occurrences
WHERE occurrences > 1
RETURN sourceSystem, externalId, occurrences
ORDER BY occurrences DESC;
```

If duplicates exist, choose one of these policies:

- Deduplicate before sending to the database, keeping the row with the latest version.
- Reject the entire conflicting key group and record it in an error report.
- If multiple rows represent distinct events, model each event as a separate node with an event ID rather than merging into one Customer.

Do not carelessly use `DISTINCT` to mask duplicates. Two rows with the same key but different data require a business rule determining which row has authority to update.

## 7. Importing Nodes First, Relationships Second

For a graph with Customer, Order, and `PLACED` relationships, split the import into phases:

1. Create or update Customers.
2. Create or update Orders.
3. After both node types exist, create relationships between them.

Do not combine all nodes and relationships into one long `MERGE` pattern when each node has an independent identity. If part of the pattern fails to match, Cypher may attempt to create the entire pattern and conflict with existing nodes or create unintended nodes.

### Importing Customers and Orders

```cypher
UNWIND $customers AS row
MERGE (c:Customer {
    sourceSystem: row.sourceSystem,
    externalId: row.externalId
})
SET c.name = row.name;
```

```cypher
UNWIND $orders AS row
MERGE (o:Order {
    sourceSystem: row.sourceSystem,
    externalOrderId: row.externalOrderId
})
SET o.status = row.status,
    o.total = row.total;
```

Each node type needs a uniqueness constraint on its own key. These statements can be re-run without creating duplicate nodes for the same identity.

## 8. MERGE Relationships Between Two Existing Endpoints

After nodes are imported, use `MATCH` to locate both endpoints and then `MERGE` the relationship:

```cypher
MATCH (c:Customer {
    sourceSystem: $customerSource,
    externalId: $customerId
})
MATCH (o:Order {
    sourceSystem: $orderSource,
    externalOrderId: $orderId
})
MERGE (c)-[r:PLACED]->(o)
ON CREATE SET r.createdAt = $createdAt
SET r.channel = $channel;
```

`MATCH` explicitly confirms that Customer and Order already exist. `MERGE` creates the relationship if absent, or matches the existing edge if the corresponding pattern already exists.

If a Customer and Order pair may have at most one `PLACED` relationship, the pattern above expresses that rule. If the same two endpoints can have multiple ordering events, put a stable event identifier on the relationship:

```cypher
MATCH (c:Customer {customerId: $customerId})
MATCH (o:Order {orderId: $orderId})
MERGE (c)-[r:PLACED {eventId: $eventId}]->(o)
ON CREATE SET r.createdAt = $createdAt
SET r.channel = $channel;
```

If `eventId` must be unique across all `PLACED` relationships, use a relationship uniqueness constraint if supported by your Neo4j version and edition, or model the event as a node with a uniqueness constraint. If no suitable constraint is available, enforce uniqueness in the import layer and test all write paths.

Neo4j applies dedicated locking for `MERGE` of a relationship between two already-bound endpoints: when the pattern does not yet exist, the database locks the endpoints and re-checks to prevent two concurrent transactions from creating the same relationship for that pattern. This behavior is specific to that relationship `MERGE` pattern; it does not replace constraints for node identities.

## 9. Checking for Missing Endpoints Before Importing Relationships

A `MATCH` that fails to find an endpoint stops that row from proceeding to `MERGE`. Consequently, relationships may be skipped without the query throwing an error in the way the author might expect.

Before creating edges, check for rows whose Customer or Order does not yet exist:

```cypher
UNWIND $rows AS row
OPTIONAL MATCH (c:Customer {
    sourceSystem: row.customerSource,
    externalId: row.customerId
})
OPTIONAL MATCH (o:Order {
    sourceSystem: row.orderSource,
    externalOrderId: row.orderId
})
WITH row, c, o
WHERE c IS NULL OR o IS NULL
RETURN row, c IS NULL AS missingCustomer,
       o IS NULL AS missingOrder;
```

The import workflow should produce a count report:

- Source rows read.
- Valid rows.
- Nodes created.
- Nodes matched/updated.
- Relationships created.
- Rows skipped due to missing endpoints.
- Rows with errors or key conflicts.

Without this report, a job might finish technically successfully while the graph is still missing relationships.

## 10. Using LOAD CSV for Small and Medium Files

`LOAD CSV` is Neo4j's built-in mechanism for reading CSV from a local path or URL. Before writing, perform a dry run to verify headers, delimiters, and data types:

```cypher
LOAD CSV WITH HEADERS
FROM 'file:///customers.csv' AS row
RETURN row
LIMIT 5;
```

Count rows:

```cypher
LOAD CSV WITH HEADERS
FROM 'file:///customers.csv' AS row
RETURN count(row) AS totalRows;
```

Neo4j reads CSV values as strings. Explicitly convert numeric, date/time, and boolean fields. Example:

```cypher
LOAD CSV WITH HEADERS
FROM 'file:///customers.csv' AS row
RETURN row.externalId AS externalId,
       toIntegerOrNull(row.sourceVersion) AS sourceVersion,
       row.name AS name
LIMIT 10;
```

Use `linenumber()` to locate invalid rows:

```cypher
LOAD CSV WITH HEADERS
FROM 'file:///customers.csv' AS row
WITH row, linenumber() AS line
WHERE row.externalId IS NULL
   OR trim(row.externalId) = ''
   OR toIntegerOrNull(row.sourceVersion) IS NULL
RETURN line, row;
```

In self-managed Neo4j, local files usually must reside in the permitted import directory. Neo4j Aura does not access your local machine filesystem; place files somewhere the instance can reach via a supported URL.

### Importing Customers with MERGE

```cypher
LOAD CSV WITH HEADERS
FROM 'file:///customers.csv' AS row
WITH row,
     trim(row.sourceSystem) AS sourceSystem,
     trim(row.externalId) AS externalId,
     toIntegerOrNull(row.sourceVersion) AS sourceVersion
WHERE sourceSystem <> ''
  AND externalId <> ''
  AND sourceVersion IS NOT NULL
CALL (row, sourceSystem, externalId, sourceVersion) {
    MERGE (c:Customer {
        sourceSystem: sourceSystem,
        externalId: externalId
    })
    ON CREATE SET
        c.name = row.name,
        c.sourceVersion = sourceVersion,
        c.createdAt = datetime()
    WITH c, row, sourceVersion
    WHERE sourceVersion > coalesce(c.sourceVersion, -1)
    SET c.name = row.name,
        c.sourceVersion = sourceVersion,
        c.updatedAt = datetime()
} IN TRANSACTIONS OF 1000 ROWS;
```

This example uses `sourceVersion` to prevent older records from overwriting newer ones. Before running, inspect and report rows filtered out by the `WHERE` clause; do not silently ignore records missing keys or having wrong types.

## 11. Batching and Handling Large Imports

An excessively large `UNWIND $rows` statement can hold a lot of transaction state in memory. For large imports, split data into moderately sized batches and commit each batch.

Example:

```cypher
UNWIND $rows AS row
CALL (row) {
    MERGE (c:Customer {
        sourceSystem: row.sourceSystem,
        externalId: row.externalId
    })
    SET c.name = row.name
} IN TRANSACTIONS OF 1000 ROWS;
```

`CALL { ... } IN TRANSACTIONS` creates sub-transactions and commits in batches. The default size is 1000 rows; adjust it based on operations per row, property sizes, transaction duration, and memory limits.

The `CALL (row) { ... }` syntax is the variable scope clause introduced in newer Neo4j versions. If your deployed version does not support it yet, use an importing `WITH row` inside `CALL { ... }` per that version's Cypher documentation.

There is an important limitation: `CALL { ... } IN TRANSACTIONS` only runs in an implicit transaction. Do not wrap this statement inside an explicit transaction opened by `@Transactional` or a driver transaction. In Neo4j Browser, use `:auto` mode for the relevant query; in the Java Driver, execute via auto-commit `session.run(...)` instead of `executeWrite(...)`.

Each committed batch persists even if a subsequent batch fails. That is why jobs must be designed for safe re-runs. When re-running from the beginning, `MERGE` and constraints ensure already-completed batches match existing nodes rather than creating duplicates.

### Batching with Spring Data Neo4j

For batches sent from the application, you can use `Neo4jClient` to bind a list of maps to the `$rows` parameter:

```java
import java.util.List;
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerBatchWriter {

    private final Neo4jClient neo4jClient;

    public CustomerBatchWriter(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public void writeBatch(List<Map<String, Object>> rows) {
        neo4jClient.query("""
                UNWIND $rows AS row
                MERGE (c:Customer {
                    sourceSystem: row.sourceSystem,
                    externalId: row.externalId
                })
                SET c.name = row.name
                """)
                .bind(rows).to("rows")
                .run();
    }
}
```

A coordinator splits the list into batches, then calls `writeBatch()` through the Spring bean for each batch. Do not place an outer transaction spanning the entire loop if the goal is independent per-batch commits. To guarantee each call creates a separate transaction, invoke the method through the writer bean's proxy or use `TransactionTemplate` per batch.

`Neo4jClient` integrates with Spring transaction management and supports parameter binding. Do not concatenate CSV values directly into Cypher strings; use parameter binding to avoid quoting bugs and injection risks.

## 12. Should You Import Concurrently?

Once the sequential workflow runs reliably, you can consider `IN CONCURRENT TRANSACTIONS` to increase throughput. However, concurrent batches may update the same hot nodes or create relationships pointing to the same high-degree node simultaneously. This increases lock contention and deadlock risk.

Start with sequential batches. Enable concurrency only after measuring bottlenecks and testing on representative data. When importing concurrently:

- Pre-create reference/lookup nodes referenced by many rows, such as Country or Category.
- Partition or sort data by frequently written endpoints to reduce contention.
- Pick batch sizes based on operations per row and contention levels.
- Use a retry policy intended for transient/deadlock errors; do not retry permanent data errors such as constraint violations.
- Monitor batch status and persist per-row source errors.

Clauses such as `IN CONCURRENT TRANSACTIONS`, `ON ERROR RETRY`, and `REPORT STATUS` depend on the Neo4j version. Check the Cypher Manual for your deployed version before using them.

## 13. Error Handling and Job Re-Runs

A safe import job must classify errors:

| Error Type | Action |
|---|---|
| Missing business key | Add row to error report, do not create node |
| Duplicate key with conflicting payload | Apply precedence rule or quarantine |
| Uniqueness constraint violation | Inspect identity, normalization, and existing data |
| Data type mismatch | Fix or exclude source row per policy |
| Missing endpoint during relationship import | Queue for retry or re-run after nodes are imported |
| Deadlock/transient error | Retry batch with bounded attempts and backoff |
| Cypher syntax/authentication error | Stop job and fix configuration/query |

If a job stops after several batches, the entire file can be re-run when write steps are idempotent. For very large datasets, persist checkpoints containing file ID, checksum, batch range, status, and commit timestamp. Checkpoints allow resuming from unfinished sections; they do not replace idempotency because a batch may have committed right before the worker recorded its checkpoint.

Do not retry infinitely. Constraint errors or invalid data will not magically disappear after several retries.

## 14. Cases Where MERGE Alone Is Not Enough

`MERGE` solves finding or creating a pattern by identity. It does not automatically handle every synchronization requirement:

- **Deleting data that disappeared from the source:** MERGE does not delete nodes that no longer appear. You need tombstones, an inactive status, or a separate snapshot reconciliation process.
- **Applying updates in event order:** requires a reliable source version or timestamp.
- **Multiple events for one key:** model separate event nodes instead of collapsing into one node.
- **Side effects outside Neo4j:** sending emails or calling payment APIs will not roll back with a graph transaction. Use an outbox and idempotent consumers.
- **Payload variations sharing one identity:** requires rules defining which source has write authority and how version conflicts are resolved.

If the source is a full snapshot, you can use an `importRunId` to mark nodes seen during the run. After the import finishes and data completeness is verified, the job processes unmarked nodes. Do not delete immediately as each batch finishes, because subsequent batches may not have been processed yet.

## 15. Testing Idempotency

A test that only verifies nodes are created on the first run is not enough. Re-run the exact same data and compare graph states.

### Testing Nodes

1. Create the uniqueness constraint.
2. Import a Customer batch.
3. Count nodes by business key.
4. Re-run the exact same batch.
5. Re-count nodes and compare properties.
6. Confirm no duplicate nodes exist and creation metadata did not change.

Verification query:

```cypher
MATCH (c:Customer {
    sourceSystem: $sourceSystem,
    externalId: $externalId
})
RETURN count(c) AS count;
```

Expect `count = 1` after both the initial run and the re-run.

### Testing Relationships

1. Pre-create both endpoints.
2. Import relationships using a stable pattern.
3. Re-run the same batch.
4. Count relationships by both endpoints and event ID.
5. Confirm no duplicate edges were created.

### Testing Out-of-Order Updates

1. Import Customer with `sourceVersion = 5`.
2. Re-import version 5 with the same payload.
3. Import version 4 afterward.
4. Confirm the node retains version 5.
5. Import version 6 and confirm the node updates.

### Testing Concurrent Imports

Use two independent transactions importing the same business key concurrently. After both finish, confirm the constraint prevents duplicate nodes. Verify the application handles conflicts or reads back the node by business key properly.

Integration tests should run against a real Neo4j instance or a compatible Testcontainers/Test Harness setup. Mocked repository tests do not prove constraints and transaction locking actually work.

## 16. Practical Implementation Workflow

A safely re-runnable import pipeline typically follows this sequence:

1. Define business keys for each node type and relationship/event.
2. Normalize casing, whitespace, Unicode, and data types.
3. Check for rows missing keys, wrong types, and duplicates in the file.
4. Clean legacy data and create uniqueness constraints.
5. Inspect indexes and run `EXPLAIN` on `MERGE` patterns.
6. Import nodes by type first.
7. Verify node counts and skipped keys.
8. Import relationships by MATCHing endpoints and MERGEing edges.
9. Batch and record checkpoints if scale demands it.
10. Enable concurrent imports only after measuring throughput and lock contention.
11. Re-run the exact same data to confirm zero duplicates are created.
12. Save import reports, error logs, and source versions for traceability.

Store the checksum or version of the source file. That helps distinguish "re-running the same snapshot" from "importing a new snapshot with changes." When the source changes, the job needs explicit update and delete policies; do not treat every re-run as identical data.

## 17. Common Mistakes

| Mistake | Cause | Resolution |
|---|---|---|
| Using `CREATE` for a re-runnable job | Each run creates extra nodes/edges | Use `MERGE` on a stable key |
| Using `MERGE` without constraints | Concurrent transactions can create duplicates | Create uniqueness/key constraints before importing |
| Putting all properties in the `MERGE` pattern | Property changes prevent the pattern from matching | Merge strictly by identity |
| Not normalizing keys | Differences in casing, whitespace, or data types | Canonicalize and validate before binding |
| Running `datetime()` or counters on every execution | Creates side effects on replay | Use `ON CREATE` or source timestamps/versions |
| Duplicate rows in the same file with different payloads | Result depends on processing order | Deduplicate or define precedence |
| Creating endpoints and relationships together in one full pattern | May create unintended nodes | Import nodes first, MATCH endpoints, then MERGE relationships |
| Silently ignoring non-existent endpoints | `MATCH` returns no rows so edges are skipped | Check for missing endpoints and report them |
| Using `SET n = map` for incremental imports | Properties absent from the map are deleted | Use `SET n += map` for partial updates |
| Using `CALL IN TRANSACTIONS` inside `@Transactional` | Subquery requires an implicit transaction | Run in auto-commit/implicit transaction |
| Wrapping an entire large file in one transaction | Transaction state can consume huge memory | Batch and commit incrementally |
| Enabling concurrent imports too early | Lock contention and deadlocks | Measure first, partition, and use bounded retries |
| Retrying constraint errors as transient | Data error fails repeatedly forever | Classify errors before retrying |
| Deleting nodes absent from a single batch | One batch does not represent the complete snapshot | Reconcile deletions only after the full snapshot completes |

## 18. Self-Check

1. How does an idempotent import differ from an upsert?
2. Why must `MERGE` be paired with a uniqueness constraint?
3. Why must business keys be stable and normalized?
4. Why should `name` or `status` not be included in a `MERGE` pattern?
5. How do `ON CREATE` and `ON MATCH` help control re-runs?
6. How do you prevent older source records from overwriting newer data?
7. Why should source rows be deduplicated before writing?
8. Why are nodes imported before relationships?
9. Why must endpoints be MATCHed before MERGEing relationships?
10. How does `SET +=` differ from `SET =`?
11. What transaction limitation does `CALL { ... } IN TRANSACTIONS` have?
12. Why must committed batches still be designed to be re-runnable?
13. When should concurrent transactions be enabled?
14. How do you test running the same file twice without increasing duplicate nodes/edges in the graph?

Create a Customer with key `sourceSystem + externalId`, create a composite uniqueness constraint, and import data with `MERGE`. Run the same batch twice and confirm only one node exists per key. Next, import Orders, then create `PLACED` relationships by MATCHing both endpoints and MERGEing the edge. Try introducing duplicate rows, keys with whitespace, stale versions, and non-existent endpoints; observe how the job handles each case.

## References

- [Neo4j Data Ingestion Guide — Optimized Cypher patterns for ingestion](https://neo4j.com/docs/data-ingestion-guide/best-practices/optimized-cypher/)
- [Neo4j Data Ingestion Guide — Schema and indexes](https://neo4j.com/docs/data-ingestion-guide/best-practices/schema-and-indexes/)
- [Neo4j Data Ingestion Guide — LOAD CSV](https://neo4j.com/docs/data-ingestion-guide/ingestion-methods/load-csv/)
- [Neo4j Cypher Manual — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Cypher Manual — CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/)
- [Spring Data Neo4j — Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Spring Data Neo4j — FAQ](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
