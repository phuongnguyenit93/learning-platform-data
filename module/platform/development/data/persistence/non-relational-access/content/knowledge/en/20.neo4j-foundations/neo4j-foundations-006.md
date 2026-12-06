# Parameterizing Values and Controlling Dynamic Query Parts

A Java API accepts a customer name and queries Neo4j. With the name **O'Reilly**, direct string concatenation into Cypher breaks syntax because of the single quote. More dangerously, if the service inserts raw user input into **query structure**, it can alter the intended Cypher statement. Meanwhile, the product also wants users to pick **sort order**, **relationship type**, and **node label**. Not every part of Cypher can be handled like an ordinary value.

This lesson addresses two related yet distinct questions:

1. **Parameterizing values:** how to pass IDs, names, numbers, timestamps, lists, and maps from Java to Neo4j without manually assembling query syntax?
2. **Controlling dynamic query parts:** when choosing labels, relationship types, property keys, sort directions, or query branches, how do you ensure users pick strictly from system-approved options?

This lesson belongs to the **Neo4j Foundations** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. Within the track where Java applications work with document, key-value, wide-column, and graph NoSQL stores via MongoDB, Redis, Cassandra, and Neo4j, this lesson focuses on **Cypher and the Neo4j Java Driver**. It connects directly to read/write query design, indexes, consistency, transactions, scaling, access control, and error handling.

After this lesson, you will be able to:

- Write Cypher using **$parameter** instead of concatenating values into query strings.
- Bind parameters with the **Neo4j Java Driver**, keeping query text separate from passed data.
- Explain why **labels**, **relationship types**, **property keys**, **ORDER BY**, and graph patterns cannot always be swapped for parameters across all Cypher versions and contexts.
- Choose among **static query templates**, **enums/allowlists**, and Neo4j-supported dynamic structural syntax when genuinely needed.
- Constrain dynamic queries using authorization, tenant scoping, page sizes, traversal depth, time budgets, and schemas.
- Design partial updates via **SET n += $patch** without letting clients alter identifiers or security attributes.
- Test inputs containing quotes, Cypher-like strings, mistyped data, and varying query shapes.

## 1. Three Concepts That Must Stay Separate

**Cypher** is Neo4j's graph query language. Every Cypher statement contains both **structure** and **values**:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
WHERE c.status = $status
RETURN c.customerId AS id, c.displayName AS name
ORDER BY c.createdAt DESC, c.customerId ASC
LIMIT $limit
~~~

In this statement:

| Component | Example | Nature |
| --- | --- | --- |
| **MATCH, WHERE, RETURN, ORDER BY, LIMIT** | Cypher keywords | Query **structure** |
| **Customer** | Node label | Graph identifier element |
| **tenantId, status, createdAt** | Property keys | Expression/property-access element |
| **DESC, ASC** | Sort direction | Syntax |
| **$tenantId, $status, $limit** | Parameters | **Values** bound separately at runtime |
| **c, id, name** | Variables and aliases | In-query identifiers |

**Not everything carrying business meaning is a value that can be bound anywhere.** If a client sends **"DESC"**, that remains a data string; you cannot expect **ORDER BY c.createdAt $direction** to interpret `$direction` as the keyword **DESC**.

### 1.1. Query Text and Parameters Are Two Separate Inputs

~~~mermaid
flowchart LR
    H["Validated HTTP request"] --> V["Java values: tenantId, id, limit"]
    Q["Approved Cypher query text"] --> D["Neo4j Java Driver"]
    V --> D
    D --> S["Neo4j: parse/plan query + bind values"]
    S --> R["Graph result"]
~~~

When bound properly, the value **"O'Reilly"** is interpreted strictly as a string to match against—never as a closing quote followed by extra Cypher syntax. This prevents injection and keeps query text stable for plan compilation and caching when other conditions align.

**Parameterization does not perform authorization**: a valid `$customerId` might still belong to another tenant. Security requires binding, validation, authorization, and proper query scoping together.

## 2. Basic Mistake: Concatenating Values Directly into Cypher

Never use the following pattern:

~~~java
// WRONG: input values enter Cypher syntax.
String unsafeName = requestDisplayName;
String cypher =
    "MATCH (c:Customer) "
  + "WHERE c.displayName = '" + unsafeName + "' "
  + "RETURN c";
~~~

If **requestDisplayName** is **O'Reilly**, the assembled query fails due to the apostrophe. If input contains Cypher-like syntax, the risk is far greater. Manual string escaping is not an acceptable fix: it easily misses literal variants, Unicode forms, or other concatenation sites.

**The right way** keeps query text constant and passes values via parameters:

~~~cypher
MATCH (c:Customer)
WHERE c.displayName = $displayName
RETURN c.customerId AS id, c.displayName AS name
~~~

~~~java
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

public final class CustomerFinder {
    private final Driver driver;

    public CustomerFinder(Driver driver) {
        this.driver = driver;
    }

    public List<String> findIdsByDisplayName(String displayName) {
        if (displayName == null || displayName.length() > 150) {
            throw new IllegalArgumentException("Invalid name");
        }
        String query = """
            MATCH (c:Customer)
            WHERE c.displayName = $displayName
            RETURN c.customerId AS id
            """;

        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run(query, Values.parameters(
                    "displayName", displayName))
                .list(record -> record.get("id").asString())
            );
        }
    }
}
~~~

This snippet uses the **Neo4j Java Driver** and a **managed read transaction**. It focuses on parameter binding; multi-tenant deployments must add **tenantId** filtering and authorization checks. **Driver** is injected and shared across the application lifecycle; short-lived **Session** instances close when the method ends.

### 2.1. Quotes in Data Are No Longer a Syntax Problem

With the input:

~~~text
displayName = O'Reilly
~~~

the Cypher text stays identical:

~~~cypher
MATCH (c:Customer)
WHERE c.displayName = $displayName
RETURN c.customerId AS id
~~~

Only the bound value of **$displayName** changes. Never wrap **$displayName** in single quotes, and never escape it to turn data into a Cypher fragment.

## 3. Value Types Supported as Parameters

Cypher parameters support Neo4j-compatible types including strings, numbers, booleans, nulls, lists, maps, and driver-supported temporal/spatial types. Do not assume arbitrary Java classes convert automatically into nodes/relationships; map them to driver-supported types.

| Business Value | Java Example | Cypher Expression |
| --- | --- | --- |
| Customer ID | String `"cust-42"` | **c.customerId = $customerId** |
| Tenant ID | String `"org-7"` | **c.tenantId = $tenantId** |
| Status | String `"ACTIVE"` | **c.status = $status** |
| Point threshold | long `100L` | **c.points >= $minPoints** |
| Page size | int `50` | **LIMIT $limit** |
| Category list | `List<String>` | **c.status IN $statuses** |
| Timestamp | `OffsetDateTime` or explicitly parsed ISO string | **c.updatedAt >= $from**, or **datetime($fromIso)** |
| Permitted property set | `Map<String,Object>` | **SET c += $patch** |

Multi-predicate query example:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
WHERE c.status IN $statuses
  AND c.points >= $minPoints
RETURN c.customerId AS id, c.displayName AS name
ORDER BY c.customerId ASC
SKIP $skip
LIMIT $limit
~~~

~~~java
import java.util.List;
import org.neo4j.driver.Values;

var parameters = Values.parameters(
    "tenantId", "org-7",
    "statuses", List.of("ACTIVE", "PENDING"),
    "minPoints", 100L,
    "skip", 0L,
    "limit", 50L
);

// Use tx.run(query, parameters) inside executeRead(...).
~~~

**SKIP and LIMIT accept non-negative integer expressions per Cypher rules**, making numeric parameters appropriate. Still, the service must cap **limit** and **skip** at the boundary. Passing one million for `LIMIT` is valid syntax yet overloads network and heap; deep `SKIP` wastes work scanning and discarding rows.

### 3.1. A Map Is Not Automatically a Graph Object

When passing:

~~~java
import java.util.Map;

Map<String, Object> props = Map.of(
    "displayName", "Mai Tran",
    "status", "ACTIVE"
);
~~~

Cypher can use **$props** to set or create properties via the right clause. However, a **Map** is not a node and carries no labels, indexes, relationships, or constraints. The query must still identify **the target node** and **write scope**.

### 3.2. Nulls and Missing Parameters Differ

| Situation | Consequence |
| --- | --- |
| **$name** not bound | Query fails due to missing parameter |
| Bind **name = null** | Treated as null under Cypher three-valued logic |
| **WHERE c.name = null** | Not the right way to test for null |
| **WHERE c.name IS NULL** | Checks absent property / null value in Cypher |
| **SET c.name = null** | Removes the property from the node |
| **SET c += $patch** with a null entry | Deletes the corresponding property—risky on unchecked patches |

Do not treat omitted fields and explicit null fields in HTTP payloads identically when business rules distinguish **"leave unchanged"** from **"clear value"**. Validators and adapters must resolve that before constructing parameters.

## 4. Java Driver: Tenant-Scoped Reads with Separate Query and Parameters

Suppose customer profiles store **tenantId**, **customerId**, **displayName**, **status**, and **createdAt**. The service must read only profiles within the authorized tenant.

~~~cypher
CREATE CONSTRAINT customer_tenant_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE
~~~

Composite constraints guard business keys within an organization per Neo4j schema semantics; they do not authenticate API callers. Deploy DDL separately with proper privileges and Neo4j version compatibility.

~~~java
import java.util.Optional;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;

public final class CustomerLookup {
    private static final String QUERY = """
        MATCH (c:Customer {
            tenantId: $tenantId,
            customerId: $customerId
        })
        RETURN c.customerId AS id,
               c.displayName AS name,
               c.status AS status
        LIMIT 1
        """;

    public record CustomerView(
        String id, String displayName, String status
    ) {}

    private final Driver driver;

    public CustomerLookup(Driver driver) {
        this.driver = driver;
    }

    public Optional<CustomerView> find(
            String tenantId, String customerId) {
        if (tenantId == null || tenantId.isBlank()
                || customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Missing ID");
        }

        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx -> {
                var result = tx.run(
                    QUERY, Values.parameters(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )
                );
                return result.hasNext()
                    ? Optional.of(map(result.next()))
                    : Optional.<CustomerView>empty();
            });
        }
    }

    private static CustomerView map(
            org.neo4j.driver.Record record) {
        return new CustomerView(
            record.get("id").asString(),
            record.get("name").asString(),
            record.get("status").asString()
        );
    }
}
~~~

**Limitations of this example:**

- Assumes `displayName` and `status` are Strings. If properties can be missing or mistyped, the adapter needs proper mapping-error handling.
- `find` must be called only after **authorization** verifies caller access to `tenantId`. A tenant filter in the query does not perform authorization.
- Database **"neo4j"** is illustrative; in multi-database deployments, select via configuration/allowlist rather than taking raw request strings.
- **executeRead** can retry the callback on transient errors. Never place side effects outside Neo4j in the callback.
- **LIMIT 1** reflects business-key uniqueness; constraints matter—never use `LIMIT 1` to hide duplicates.

## 5. Parameters for ID Lists and Batched UNWIND

To fetch multiple customers, **never** concatenate IDs into query literals:

~~~java
// WRONG: input injected into syntax, also missing string quotes.
String query =
    "MATCH (c:Customer) WHERE c.customerId IN ["
        + String.join(",", ids) + "] RETURN c";
~~~

**Bind the list instead:**

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
WHERE c.customerId IN $customerIds
RETURN c.customerId AS id, c.displayName AS name
~~~

~~~java
import java.util.List;
import org.neo4j.driver.Values;

List<String> ids = List.of("cust-01", "cust-02", "cust-03");
if (ids.size() > 100) {
    throw new IllegalArgumentException("List too long");
}

var params = Values.parameters(
    "tenantId", "org-7",
    "customerIds", ids
);
~~~

**Bound list lengths**: a parameter holding hundreds of thousands of IDs strains query planning, network transfer, heap, and operators.

### 5.1. UNWIND for Batched Writes

~~~cypher
UNWIND $customers AS input
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: input.customerId
})
ON CREATE SET
    c.displayName = input.displayName,
    c.status = 'ACTIVE'
RETURN count(c) AS processed
~~~

~~~java
import java.util.List;
import java.util.Map;

List<Map<String, Object>> customers = List.of(
    Map.of("customerId", "cust-01", "displayName", "Mai"),
    Map.of("customerId", "cust-02", "displayName", "An")
);

// Bind tenantId from authenticated context; customers already validated.
~~~

Property keys in the query are **constants**; only data values vary. A `(tenantId, customerId)` constraint is required to prevent duplicates across concurrent writers. **ON CREATE SET** applies only to new nodes; if existing nodes must update, define **ON MATCH SET** per business contract.

**UNWIND is not free:** oversized batches increase memory pressure, transaction duration, and write contention. For millions of records, split into bounded batches with checkpoints and idempotency.

## 6. What Counts as a "Dynamic Query Part"?

An application might let users:

- Choose between **Customer** and **Course** to search.
- Choose relationship **ENROLLED_IN**, **OWNS**, or **FOLLOWS**.
- Choose field **displayName**, **status**, or **createdAt**.
- Choose **sort field/direction**.
- Choose maximum traversal hops or toggle optional filters.
- Choose graph patterns according to features and permissions.

These choices alter **how Cypher executes**, not merely values. Never accept raw `MATCH`/`WHERE`/`ORDER BY` clauses from clients and concatenate them into queries.

| Element | Preferred Safe Approach | Avoid |
| --- | --- | --- |
| Comparison value | **$parameter** | Concatenating request literals |
| List of IDs/statuses | **IN $values**, **UNWIND $values** | Building comma-joined Cypher text |
| Page size/offset | **SKIP $skip LIMIT $limit** after validation | Splicing raw numeric expressions |
| Sort direction | **enum/switch** selecting query text | Splicing raw `ASC`/`DESC` from client |
| Sort property | **allowlist/static query shape** | Splicing raw field paths |
| Node label | Query template; controlled dynamic label if version supports | Arbitrary label concatenation |
| Relationship type | Query template; controlled dynamic type where supported | Injecting arbitrary relationship patterns |
| Property key | **n[$key]** with allowlist; static template for critical indexes | Concatenating **n.** with raw key |
| Path depth | Capped query shapes | Splicing unbounded client depths |
| Procedure/function name | Audited statements | Letting clients pick arbitrary procedures |

### "Binding Query Text as a Parameter" Does Not Make It Safe

If an application passes client query text into a procedure/extension that **executes that string as Cypher**, that string remains **executable code**. Passing it through a parameter of an outer call does not neutralize injection.

## 7. Dynamic Node Labels: Select Approved Query Templates

Suppose an API accepts entity kind **CUSTOMER** or **COURSE**. This pattern is unsafe:

~~~java
// WRONG: client-controlled label enters query text.
String query =
    "MATCH (n:" + requestLabel + " {tenantId:$tenantId}) "
        + "RETURN n";
~~~

**The right first step** parses input into a constrained choice:

~~~java
public enum EntityKind {
    CUSTOMER,
    COURSE
}
~~~

Then selects **fixed query text**:

~~~java
public final class GraphQueryCatalog {
    private static final String CUSTOMER_QUERY = """
        MATCH (n:Customer {
            tenantId: $tenantId,
            customerId: $entityId
        })
        RETURN n.customerId AS id, n.displayName AS name
        """;

    private static final String COURSE_QUERY = """
        MATCH (n:Course {
            tenantId: $tenantId,
            courseId: $entityId
        })
        RETURN n.courseId AS id, n.title AS name
        """;

    public static String lookup(EntityKind kind) {
        return switch (kind) {
            case CUSTOMER -> CUSTOMER_QUERY;
            case COURSE -> COURSE_QUERY;
        };
    }
}
~~~

**Safety comes from the allowlist and pre-written templates**, not from uppercasing raw labels. The Java enum parses only permitted HTTP inputs; unrecognized values are rejected.

### 7.1. Supported Dynamic Label Syntax in Neo4j

Recent Cypher/Neo4j versions support **dynamic labels and relationship types** via expressions, with exact syntax and optimizer capabilities depending on version. For instance, Neo4j 5.26+ supports syntax similar to:

~~~cypher
MATCH (n:$($label))
WHERE n.tenantId = $tenantId
RETURN n
LIMIT $limit
~~~

**`$label` must still be restricted** to an approved set of business labels. Engine support for dynamic labels neither grants authorization nor guarantees identical index/plan performance as static labels across all versions. Verify exact syntax and measure **EXPLAIN/PROFILE** in your deployment before adopting it.

When only a few node types exist, static templates are usually easier to audit, tune, and operate.

## 8. Dynamic Relationship Types and Traversal Bounds

Neo4j models relationships by type:

~~~cypher
MATCH (u:User)-[:ENROLLED_IN]->(c:Course)
RETURN u.userId, c.courseId
~~~

Letting callers pick **ENROLLED_IN** vs. **FOLLOWS** alters **the graph pattern**, not just a string property. Two explicit query shapes:

~~~java
public enum GraphRelation {
    ENROLLED_IN, FOLLOWS
}

public final class RelationQueries {
    public static String forRelation(GraphRelation relation) {
        return switch (relation) {
            case ENROLLED_IN -> """
                MATCH (u:User {
                    tenantId: $tenantId, userId: $userId
                })-[:ENROLLED_IN]->(c:Course {
                    tenantId: $tenantId
                })
                RETURN c.courseId AS id
                LIMIT $limit
                """;
            case FOLLOWS -> """
                MATCH (u:User {
                    tenantId: $tenantId, userId: $userId
                })-[:FOLLOWS]->(v:User {
                    tenantId: $tenantId
                })
                RETURN v.userId AS id
                LIMIT $limit
                """;
        };
    }
}
~~~

Choosing a relationship affects **target node labels**, **returned fields**, **permission scopes**, and **business semantics**; thus an enum and dedicated templates are far clearer than splicing raw types into one pattern.

### 8.1. Blocking Unbounded Graph Traversals

~~~cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
      -[:FOLLOWS*1..3]->(other:User)
WHERE other.tenantId = $tenantId
RETURN DISTINCT other.userId AS id
LIMIT $limit
~~~

This pattern caps depth at **1..3**. Never splice arbitrary client-supplied depths. If UI supports depths 1, 2, or 3, select from server-controlled query templates or bounded constructs.

**`LIMIT` bounds returned rows, not intermediate explored paths.** On variable-length paths, path counts expand rapidly with edges. Inspect with `PROFILE`, bound concurrency, and protect intermediate nodes/relationships under tenant isolation; filtering only the final node does not prove the entire path stayed inside the tenant.

## 9. Dynamic Property Names: n[$key] and Allowlists

Neo4j supports dynamic property lookup:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
WHERE c[$propertyKey] = $expectedValue
RETURN c.customerId AS id
LIMIT $limit
~~~

Here **$propertyKey** is a string used as a property key lookup, not raw Cypher. Keep two caveats in mind:

1. **Do not expose every property to clients:** internal fields such as `credentialHash`, `tenantId`, `internalSecret`, or `billingState` may be off-limits for filtering or reading.
2. **Query plans/indexes:** dynamic property access may not leverage indexes as cleanly as static **WHERE c.status = $status**, depending on version and planner.

An allowlist:

~~~java
public enum CustomerFilterField {
    STATUS,
    DISPLAY_NAME
}
~~~

With only two fields, static queries are easy to govern:

~~~java
public final class CustomerFilterQueries {
    public static String forField(CustomerFilterField field) {
        return switch (field) {
            case STATUS -> """
                MATCH (c:Customer {tenantId: $tenantId})
                WHERE c.status = $value
                RETURN c.customerId AS id
                ORDER BY c.customerId ASC
                LIMIT $limit
                """;
            case DISPLAY_NAME -> """
                MATCH (c:Customer {tenantId: $tenantId})
                WHERE c.displayName = $value
                RETURN c.customerId AS id
                ORDER BY c.customerId ASC
                LIMIT $limit
                """;
        };
    }
}
~~~

**The query text switches on the enum**, while the value binds to **$value**. The planner can evaluate dedicated indexes for each static property.

### 9.1. Escaping Property Names Does Not Replace Allowlists

Some codebases concatenate **c.** with a raw field and wrap identifiers in backticks to avoid syntax injection. Even when syntactically escaped, forbidden fields remain readable if callers are allowed to select them. Prefer **server enums/property mappings** or pre-written templates. If dynamic identifiers are genuinely needed, generate them only from an approved set and test on your exact Cypher version.

## 10. Dynamic ORDER BY: Values Do Not Become ASC or DESC

Suppose an API lets callers choose:

~~~text
sort = CREATED_DESC
sort = NAME_ASC
~~~

**Never** splice raw request strings into `ORDER BY`:

~~~java
// WRONG: raw input dictates query structure.
String query =
    "MATCH (c:Customer {tenantId:$tenantId}) "
        + "RETURN c ORDER BY " + requestSort
        + " LIMIT $limit";
~~~

Beyond injection, clients could trigger CPU-heavy expressions, read restricted fields, or cause non-deterministic ordering. **You cannot bind `"ASC"`/`"DESC"`** as a parameter in keyword position expecting the engine to treat it as syntax.

### 10.1. Query Templates with Approved Sort Orders

~~~java
public enum CustomerSort {
    CREATED_DESC,
    NAME_ASC
}

public final class CustomerSortQueries {
    private static final String BY_CREATED = """
        MATCH (c:Customer {tenantId: $tenantId})
        RETURN c.customerId AS id,
               c.displayName AS name,
               c.createdAt AS createdAt
        ORDER BY c.createdAt DESC, c.customerId ASC
        SKIP $skip LIMIT $limit
        """;

    private static final String BY_NAME = """
        MATCH (c:Customer {tenantId: $tenantId})
        RETURN c.customerId AS id,
               c.displayName AS name,
               c.createdAt AS createdAt
        ORDER BY c.displayName ASC, c.customerId ASC
        SKIP $skip LIMIT $limit
        """;

    public static String forSort(CustomerSort sort) {
        return switch (sort) {
            case CREATED_DESC -> BY_CREATED;
            case NAME_ASC -> BY_NAME;
        };
    }
}
~~~

This produces a **finite number of query shapes**, easy to review, inspect with `EXPLAIN`, and measure latency per shape. **customerId** acts as a tie-breaker so equal timestamps or names still sort deterministically.

### 10.2. Is a Dynamic Sort Property Expression Enough?

Where Cypher supports it, **ORDER BY c[$sortKey]** can sort by a parameter-selected property. However:

- **$sortKey** must still pass an allowlist.
- The planner may not exploit indexes like static queries; benchmark it.
- **ASC/DESC** still cannot be supplied by a String parameter.
- Mixed-type or null field values complicate sort semantics.
- Unbounded sort combinations inflate query shapes, costs, and potential data leakage.

When UI needs only a handful of sort options, static query templates remain much easier to audit.

## 11. LIMIT/SKIP: Parameterization Does Not Replace Resource Budgets

An API receives **pageSize=50, offset=100**, yet must still validate numbers before binding. A query returning one million records can exhaust heap and network without any injection vulnerability.

~~~java
public final class GraphPage {
    public static final int DEFAULT_SIZE = 25;
    public static final int MAX_SIZE = 100;
    public static final long MAX_SKIP = 10_000;

    public record Page(long skip, int limit) {}

    public static Page validate(long skip, int limit) {
        if (skip < 0 || skip > MAX_SKIP) {
            throw new IllegalArgumentException("skip out of bounds");
        }
        if (limit < 1 || limit > MAX_SIZE) {
            throw new IllegalArgumentException("limit out of bounds");
        }
        return new Page(skip, limit);
    }
}
~~~

Binding:

~~~java
GraphPage.Page page = GraphPage.validate(0, 50);
var params = org.neo4j.driver.Values.parameters(
    "tenantId", "org-7",
    "skip", page.skip(),
    "limit", page.limit()
);
~~~

**Deep SKIP** forces the database to examine and discard many rows. For large lists with supporting indexes, consider **keyset pagination** using the last sort key:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
WHERE c.createdAt < $lastCreatedAt
   OR (c.createdAt = $lastCreatedAt
       AND c.customerId > $lastCustomerId)
RETURN c.customerId AS id,
       c.createdAt AS createdAt
ORDER BY c.createdAt DESC, c.customerId ASC
LIMIT $limit
~~~

This assumes **createdAt** has uniform type and **customerId** is stable. The first page needs a separate query without after-key predicates or explicit null handling. If `createdAt` changes between reads, records can shift across checkpoints; keysets do not freeze an immutable snapshot or guarantee exactly-once pagination.

### 11.1. Limit Does Not Cap All Costs

In graph traversals:

~~~cypher
MATCH p = (u:User {userId: $userId})-[:FOLLOWS*1..3]->(v:User)
RETURN p LIMIT 50
~~~

Neo4j may expand vast numbers of paths before emitting 50 rows. On high-degree cyclic graphs, path counts explode. Depth, relationship types, direction, and starting anchors must all be bounded, not just output row counts.

## 12. SET n += $patch: Parameterized Maps Still Need Allowlists

A **PATCH /customers/{id}** API allows editing only **displayName** and **status**, while the node also carries **tenantId**, **customerId**, **roles**, and **isAdmin**. Never accept an arbitrary client map and run:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
SET c += $untrustedProperties
RETURN c
~~~

**SET c += $map** adds or updates properties by map key; null values delete properties. If the map contains **tenantId** or **roles**, parameterization blocks syntax tampering yet **does not protect business semantics**.

### 12.1. Construct the Allowed Map in Java

~~~java
import java.util.HashMap;
import java.util.Map;

public record CustomerPatch(
    String displayName,
    String status
) {}

public final class CustomerPatchMapper {
    public static Map<String, Object> allowedChanges(
            CustomerPatch patch) {
        if (patch == null) {
            throw new IllegalArgumentException("Missing patch");
        }
        Map<String, Object> allowed = new HashMap<>();

        if (patch.displayName() != null) {
            String name = patch.displayName().trim();
            if (name.isBlank() || name.length() > 150) {
                throw new IllegalArgumentException("Invalid name");
            }
            allowed.put("displayName", name);
        }

        if (patch.status() != null) {
            String status = patch.status();
            if (!status.equals("ACTIVE")
                    && !status.equals("INACTIVE")) {
                throw new IllegalArgumentException("Invalid status");
            }
            allowed.put("status", status);
        }

        if (allowed.isEmpty()) {
            throw new IllegalArgumentException("No fields to update");
        }
        return Map.copyOf(allowed);
    }
}
~~~

This example treats null as **no change**. If an API must clear properties, add an explicit removal flow with authorization checks. The illustrative Java record does not distinguish "field omitted in JSON" from "field explicitly sent as null"; a real PATCH API needs DTO presence tracking per contract.

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
SET c += $patch
RETURN c.customerId AS id,
       c.displayName AS name,
       c.status AS status
~~~

### 12.2. Managed Write Transaction via Java Driver

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

public final class CustomerPatchWriter {
    private static final String QUERY = """
        MATCH (c:Customer {
            tenantId: $tenantId,
            customerId: $customerId
        })
        SET c += $patch
        RETURN c.customerId AS id
        """;

    private final Driver driver;

    public CustomerPatchWriter(Driver driver) {
        this.driver = driver;
    }

    public boolean patch(
            String tenantId, String customerId,
            CustomerPatch request) {

        Map<String, Object> patch =
            CustomerPatchMapper.allowedChanges(request);

        try (Session session = driver.session()) {
            return session.executeWrite(tx -> {
                var result = tx.run(
                    QUERY,
                    Values.parameters(
                        "tenantId", tenantId,
                        "customerId", customerId,
                        "patch", patch
                    )
                );
                return result.hasNext();
            });
        }
    }
}
~~~

**Limitations of this example:**

- The query scopes by **tenant and business ID**, yet upstream authorization remains mandatory.
- **SET c += $patch** leaves other properties intact, unlike **SET c = $patch**, which carries far riskier full-replacement semantics.
- The returned boolean indicates only whether a row came back, not whether any property actually changed or replicated across all cluster followers.
- **executeWrite** may retry the callback on transient errors; never send emails, bill customers, or increment external stores inside the callback.
- If `status` follows workflow transitions, enforce state/version guards to avoid lost updates.

### 12.3. Property Ownership Must Be Explicit

| Property | Who Can Write? | Allow in Generic PATCH? |
| --- | --- | --- |
| **tenantId** | Identity/tenant boundary at creation | No |
| **customerId** | Business-ID issuer | No |
| **displayName** | User authorized to edit profile | Yes, after validation |
| **status** | Workflow / business role | Conditionally |
| **roles/isAdmin** | Authorization service | No |
| **createdAt** | Server at creation | No |
| **updatedAt** | Server on write | Never accept arbitrarily from client |
| **lastPaymentStatus** | Billing workflow | No |

One static allowlist for all users may still be overly permissive. Combine role permissions and business state—for example, allowing only administrators to deactivate an account. Use conditional transactions and versions under concurrent writers.

## 13. Safe Query Builder: Finite Structure, Always-Bound Values

Suppose the UI filters by **status** or **displayName** and sorts by **createdAt DESC** or **displayName ASC**. You can assemble queries strictly from **server-owned constant fragments**:

~~~java
public enum SearchField {
    STATUS,
    DISPLAY_NAME
}

public enum SortChoice {
    RECENT_FIRST,
    NAME_A_TO_Z
}

public final class SafeCustomerCypher {
    public static String query(
            SearchField field, SortChoice sort) {

        String predicate = switch (field) {
            case STATUS -> "c.status = $value";
            case DISPLAY_NAME -> "c.displayName = $value";
        };
        String ordering = switch (sort) {
            case RECENT_FIRST ->
                "c.createdAt DESC, c.customerId ASC";
            case NAME_A_TO_Z ->
                "c.displayName ASC, c.customerId ASC";
        };

        return "MATCH (c:Customer {tenantId: $tenantId}) "
             + "WHERE " + predicate + " "
             + "RETURN c.customerId AS id, c.displayName AS name "
             + "ORDER BY " + ordering + " "
             + "LIMIT $limit";
    }
}
~~~

**Why this differs from unsafe concatenation:** predicates and orderings can only come from hardcoded literals in `switch` branches; zero raw `requestFieldName`, raw sort expression, or HTTP relation names ever enter query text. All values bind through **$value/$tenantId/$limit**.

Still review every combination and supporting index. When only two or three query shapes exist, complete static templates are even easier to audit.

### 13.1. Request Contracts Should Be Strongly Typed

~~~text
CustomerSearchRequest
  filterField   = STATUS | DISPLAY_NAME
  filterValue   = String validated per field
  sort          = RECENT_FIRST | NAME_A_TO_Z
  pageSize      = 1..100
  tenantId      = derived from security context
~~~

This contract **never** accepts arbitrary `RETURN` clauses, `WHERE` expressions, relationship patterns, procedure names, or raw Cypher text. Unknown enum inputs fail validation immediately.

## 14. Never Turn a Parameter into Executed Cypher

Some extensions/procedures execute Cypher passed as a string. A dangerous flow:

~~~text
HTTP client sends queryText
    -> Java binds queryText as a parameter
    -> Procedure/extension executes queryText as new Cypher
~~~

**Binding `queryText` does not make client queries safe** if a procedure parses and runs that string as commands. That crosses the boundary between **data** and **executable code**.

Principles:

- Never expose an endpoint accepting raw Cypher from end users except dedicated admin consoles with strict sandboxing, privileges, quotas, and audits.
- Never let clients freely choose procedures, functions, database names, or file/network targets.
- If customizable reporting is needed, build a **constrained DSL** using filter enums, operator enums, sort enums, page sizes, and permitted graph patterns.
- Never pull query strings from untrusted Redis/documents and execute them under a write-capable Neo4j account.
- Combine only server-owned fragments; keep data bound as parameters.

## 15. Indexes, Constraints, and Query Plans: Safe Does Not Automatically Mean Fast

Parameterization preserves query structure, yet creates no indexes. Neo4j may still scan many nodes or traverse huge relationship sets.

This query:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
RETURN c
~~~

is backed well by:

~~~cypher
CREATE CONSTRAINT customer_tenant_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE
~~~

For status and creation-time searches, add indexes matched to real workloads:

~~~cypher
CREATE INDEX customer_tenant_status IF NOT EXISTS
FOR (c:Customer)
ON (c.tenantId, c.status)
~~~

~~~cypher
CREATE INDEX customer_tenant_created IF NOT EXISTS
FOR (c:Customer)
ON (c.tenantId, c.createdAt)
~~~

**Indexes cost** storage and write/update overhead; never index every property merely because the UI allows filtering on it. Support approved access patterns.

### 15.1. EXPLAIN and PROFILE on Query Shapes

~~~cypher
EXPLAIN
MATCH (c:Customer {tenantId: $tenantId})
WHERE c.status = $status
RETURN c.customerId AS id
ORDER BY c.customerId ASC
LIMIT $limit
~~~

**EXPLAIN** shows the plan without executing the query like `PROFILE`; **PROFILE** executes the query and reports actual counts. Inspect index seeks/scans, row cardinality, sorts, expansions, memory, and latency on datasets reflecting production distributions.

To run parameterized queries in Neo4j Browser or testing tools, declare parameter values per the tool's syntax. Never treat a plan on an empty graph as proof of speed across millions of nodes.

### 15.2. Excessive Query Shape Variants Affect Plan Caching

When Java concatenates values into query text, each distinct value generates a separate Cypher string, complicating parsing, plan caching, and observability. With static queries using **$tenantId/$id/$status**, the text remains stable across inputs.

Still, **stable query text does not guarantee identical plans/indexes forever**: schema changes, statistics, server versions, and runtime parameters all influence planning. Never abandon allowlists just to reduce template count by injecting raw expressions.

## 16. Transactions, Retries, and Unknown Write Outcomes

The Neo4j Java Driver provides managed transactions via **Session.executeRead/executeWrite**. The driver may retry callbacks on transient errors per configuration.

This matters especially for:

- **MERGE** creating nodes/relationships by business key.
- **SET += $patch** updating properties.
- **SET n.counter = n.counter + 1** or other non-idempotent side effects.
- Calling external systems like Redis, payment gateways, email, or message brokers inside the callback.

~~~java
// UNSAFE: callback may run more than once.
session.executeWrite(tx -> {
    tx.run(
        "MERGE (c:Customer {tenantId:$tenantId, customerId:$id})",
        org.neo4j.driver.Values.parameters(
            "tenantId", tenantId, "id", id
        )
    ).consume();
    sendWelcomeEmail(); // Does not roll back with the Neo4j transaction.
    return null;
});
~~~

Never send emails inside a retryable callback. Emit events after transaction completion; when DB commits and publishing must not drift apart, use an idempotent outbox workflow.

### 16.1. MERGE Does Not Replace Uniqueness Constraints

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
ON CREATE SET c.displayName = $displayName
RETURN c.customerId AS id
~~~

Under concurrent writers, **a unique constraint on `(tenantId, customerId)`** guards the business key. Specify how to handle already-existing nodes, data written by prior attempts, and uncertain commit outcomes.

**After a write timeout**, the client may not know whether the transaction committed. Retrying with a fresh generated ID on every attempt creates business duplicates. Keep **operationId/business key** stable and reconcile state before repeating non-idempotent operations.

### 16.2. Do Not Retry Syntax or Authorization Errors

| Error Category | Handling |
| --- | --- |
| Invalid Cypher syntax or missing parameter | Fix code/validation; never retry infinitely |
| Constraint violation | Handle duplicate/conflict or reconcile prior attempt |
| DB authentication/authorization failure | Fix credentials/privileges/config |
| Policy-eligible transient failure | Bounded driver retry when callback is retry-safe |
| Timeout with unknown commit outcome | Reconcile via business ID / `operationId` |
| Slow query from exploding traversal | Fix data model, indexes, depth/cardinality bounds |

Never wrap driver retries inside multiple outer retry loops across Spring, services, and gateways without bounding total attempts, deadlines, and Neo4j load.

## 17. Tenant Isolation Is an Access Boundary, Not a Self-Enforcing Parameter

A single graph can hold multiple organizations in one database. Filtering the starting node by tenant does not prove an entire traversal stayed inside that tenant.

~~~cypher
MATCH (u:User {
    tenantId: $tenantId,
    userId: $userId
})-[:ENROLLED_IN]->(c:Course {
    tenantId: $tenantId
})
RETURN c.courseId AS id
LIMIT $limit
~~~

Here both **User** and **Course** filter by tenant. On variable-length paths, you must also guard intermediate nodes/relationships or enforce topology invariants on writes.

### 17.1. A Parameter Does Not Verify the HTTP User's Permissions

~~~text
GET /orgs/org-B/customers/cust-42
Authenticated user: belongs to org-A
~~~

The app could syntactically bind **tenantId = org-B**. Without membership/authorization checks, the query returns org-B data. Safe flow:

~~~mermaid
flowchart TD
    A["Request with user and route orgId"] --> B["Authentication"]
    B --> C{"Authorization: allowed in orgId?"}
    C -- "No" --> F["Reject before querying"]
    C -- "Yes" --> D["Validate filter/sort/size"]
    D --> E["Pick template or allowlisted shape"]
    E --> G["Bind $tenantId and values"]
    G --> H["Neo4j executeRead/executeWrite"]
~~~

**Labels are not tenant boundaries.** Creating per-tenant labels complicates schemas, indexes, tokens, and permissions. For strong isolation, consider separate databases/deployments and edition-appropriate privileges rather than relying on hard-to-guess IDs.

## 18. End-to-End API: Searching Customers by Status and Sort

Suppose a request arrives:

~~~text
GET /customers?status=ACTIVE&sort=RECENT_FIRST&limit=25
~~~

Processing contract:

1. Authenticate user and resolve `tenantId` from the security context.
2. Validate `status`, `sort` enum, and `limit` between 1 and 100.
3. Select static query text based on `sort`.
4. Bind `tenantId`, `status`, and `limit`.
5. Run **executeRead** inside a session closed after mapping results.
6. Return minimal DTOs without exposing raw nodes holding internal fields.

~~~java
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

public final class CustomerSearchService {
    private static final String RECENT = """
        MATCH (c:Customer {tenantId: $tenantId})
        WHERE c.status = $status
        RETURN c.customerId AS id, c.displayName AS name
        ORDER BY c.createdAt DESC, c.customerId ASC
        LIMIT $limit
        """;

    private static final String BY_NAME = """
        MATCH (c:Customer {tenantId: $tenantId})
        WHERE c.status = $status
        RETURN c.customerId AS id, c.displayName AS name
        ORDER BY c.displayName ASC, c.customerId ASC
        LIMIT $limit
        """;

    public enum Sort {
        RECENT_FIRST,
        NAME_ASC
    }

    public record CustomerItem(String id, String name) {}

    private final Driver driver;

    public CustomerSearchService(Driver driver) {
        this.driver = driver;
    }

    public List<CustomerItem> search(
            String authorizedTenantId, String status,
            Sort sort, int limit) {

        if (authorizedTenantId == null
                || authorizedTenantId.isBlank()) {
            throw new IllegalArgumentException("Unauthenticated tenant");
        }
        if (!"ACTIVE".equals(status)
                && !"INACTIVE".equals(status)) {
            throw new IllegalArgumentException("Invalid status");
        }
        if (sort == null || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid sort/limit");
        }

        String query = switch (sort) {
            case RECENT_FIRST -> RECENT;
            case NAME_ASC -> BY_NAME;
        };

        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run(query, Values.parameters(
                    "tenantId", authorizedTenantId,
                    "status", status,
                    "limit", limit
                )).list(record ->
                    new CustomerItem(
                        record.get("id").asString(),
                        record.get("name").asString()
                    )
                )
            );
        }
    }
}
~~~

**Surrounding layers must implement:** tenant authorization, database/session configuration, deadlines/timeouts, metrics, and HTTP DTO mapping. Accepting **authorizedTenantId** as a parameter does not prove the caller was verified; enforce and test that at the entrypoint.

Strengths of this example:

- Two **static query shapes**; zero concatenation of raw inputs.
- **status and tenantId** are always parameters.
- **limit** has a hard upper bound.
- Returns a two-field DTO rather than raw nodes with sensitive properties.
- Uses `customerId` as a tie-breaker for deterministic sorting.
- Consumes results inside the callback before closing `Session`.

## 19. Observability: Dynamic Queries Must Not Be a "Black Box"

| Metric / Log Field | Question |
| --- | --- |
| **query_shape** | Template `CUSTOMER_BY_STATUS_RECENT` or `NAME_ASC`? |
| **result_count** | Respecting row caps? |
| **query_latency p50/p95/p99** | Which filter/sort/traversal drives tail latency? |
| **db_error_code/category** | Syntax, constraint, timeout, or transient? |
| **retry_attempts** | Are driver/service retries storming? |
| **db_hits/rows/expand** during profiling | Unexpected scans or traversals? |
| **page_size** | Are API callers requesting excessive limits? |
| **validation_rejection** | Are requests picking disallowed fields/labels/relations? |
| **tenant_scope_violation** | Is authorization blocking cross-tenant attempts? |
| **plan/cache behavior** | Too many query shapes from dynamic text? |

**Never log raw queries alongside sensitive parameter values**. Parameters can contain emails, names, and identifiers. Log low-cardinality **queryShape IDs**, `traceId`, duration, result counts, and error categories. When diagnostic values must be logged, mask them and restrict access and retention.

Never attach `customerId`, `tenantId`, raw Cypher, or arbitrary payloads as unbounded metric labels, which cause cardinality explosions.

## 20. Testing Parameterization and Allowlists

Unit tests confirm the query catalog returns only approved templates; real Neo4j integration tests verify Cypher syntax, constraints, indexes, permissions, and graph state.

### 20.1. Minimum Test Cases

| Input / Condition | Expected Behavior |
| --- | --- |
| `displayName = O'Reilly` | No syntax failure from single quote |
| Input containing braces or Cypher-like tokens | Treated strictly as **value**, never changes query structure |
| Customer ID exceeding length policy | Rejected by validator |
| `entity kind = CUSTOMER` | Picks reviewed Customer template |
| `entity kind` outside enum | Rejected before hitting Neo4j |
| `relation type` outside enum | No arbitrary dynamic query built |
| `sort = RECENT_FIRST` | Picks approved `ORDER BY` template |
| `sort = raw expression` | No API accepts raw expressions |
| `pageSize = 0, -1, 100000` | Rejected |
| `tenantId` belonging to another user | Authorization blocks before DB |
| `$statuses` valid list | Bound with proper list type |
| PATCH containing `isAdmin`/`tenantId` | Protected properties stay untouched |
| PATCH containing null | Skip/delete behavior matches contract |
| Unique constraint | Concurrent create behavior verified |
| Commit timeout / driver retry | External side effects not fired twice on callback retry |
| Version-specific dynamic label/type syntax | Parser, index plan, and permissions verified |
| Deep graph traversal | Bounded by depth, deadline, and concurrency |
| Complex regex/filter | Bounded length/cost |

### 20.2. Unit Testing a Catalog That Rejects Raw Strings

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class GraphQueryCatalogTest {
    @Test
    void allowsOnlyDefinedEntityKinds() {
        String customer =
            GraphQueryCatalog.lookup(EntityKind.CUSTOMER);
        String course =
            GraphQueryCatalog.lookup(EntityKind.COURSE);

        assertTrue(customer.contains("MATCH (n:Customer"));
        assertTrue(course.contains("MATCH (n:Course"));
        assertNotEquals(customer, course);
    }

    @Test
    void sortIsSelectedFromEnum() {
        String q = CustomerSortQueries.forSort(
            CustomerSort.CREATED_DESC);
        assertTrue(q.contains(
            "ORDER BY c.createdAt DESC, c.customerId ASC"));
    }

    @Test
    void rejectsOversizedPages() {
        assertThrows(
            IllegalArgumentException.class,
            () -> GraphPage.validate(0, 1000));
    }
}
~~~

This unit test **does not execute Cypher** and does not prove tenant isolation or index efficiency. Still, it catches regressions such as replacing an enum/template lookup with raw HTTP strings.

### 20.3. Integration Testing Against Neo4j

A test suite should:

1. Use a version-matched Neo4j test instance/cluster with required constraints and indexes deployed.
2. Seed a Customer in **org-A** with **displayName = "O'Reilly"** and a Customer in **org-B** with the same `customerId` and another name.
3. Call parameterized queries via the Java Driver, verifying exact ID and tenant matching.
4. Bind Cypher-like strings as input data; assert the graph **was not altered unexpectedly**.
5. Verify sort enums produce deterministic ordering even on tied sort values.
6. Pass unknown labels/relations/sorts and confirm rejection before hitting the DB.
7. Call PATCH allowing only `displayName`/`status`; verify `tenantId`, `customerId`, and internal fields remain unchanged.
8. Run queries on a sufficiently large graph to verify `LIMIT`, depth, index/plans, and latency.
9. Race two writers doing `MERGE`/create with a constraint to observe conflict semantics.
10. Simulate network/timeout faults in test environments to confirm stable `operationId`s and callback side-effect safety.

Never run injection or destructive fault tests against production graphs. Isolate test data, credentials, and scoped cleanup.

### 20.4. Testing Values Containing Apostrophes

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CustomerLookupIntegrationTest {
    // Driver and seed data initialized by test fixture.
    CustomerLookup lookup;

    @Test
    void apostropheRemainsAValue() {
        // Fixture creates cust-01 in org-A named O'Reilly.
        var found = lookup.find("org-A", "cust-01");
        assertTrue(found.isPresent());
        assertEquals("O'Reilly", found.orElseThrow().displayName());
    }
}
~~~

This is a **test-oriented fragment** requiring fixture/injection to run standalone. In real suites, use Testcontainers Neo4j or your project's Neo4j harness. It verifies round-tripping apostrophe data; add tests querying directly by name with apostrophes and rejecting cross-tenant lookups.

### 20.5. How to Verify "The Graph Did Not Change"

For adversarial inputs, do not merely assert query return counts. Verify **before and after**:

- `Customer`/`Course` node counts did not grow outside allowed operations.
- No unexpected relationships were created or deleted.
- Properties such as **tenantId**, **roles**, and **isAdmin** stayed intact.
- Other tenants' data remained untouched.
- Logs/audits recorded only query shapes and safe metadata without leaking sensitive strings.

Run tests using credentials matching production service privileges, **not solely admin accounts**. Admin credentials can mask permission gaps and magnify the blast radius of bad queries.

## 21. Code Review Checklist for Dynamic Cypher Queries

Before merging an API backed by Neo4j, check:

- Have **all user-supplied values** been bound via parameters?
- Is any query text assembled from HTTP-supplied field names, labels, types, sorts, or procedures?
- When query shapes vary, do fragments come strictly from **enums/allowlists**?
- Are unsupported enum inputs explicitly rejected?
- Are lists and maps bounded by size, nulls, and expected types?
- With **SET n += $patch**, is the map reconstructed strictly from **writable allowlisted properties**?
- Does PATCH clearly distinguish omitted fields, nulls, and property removal?
- Does **tenantId** come from an authenticated/authorized security context?
- Do graph patterns enforce tenant checks on target nodes and needed intermediate nodes?
- Are `LIMIT`, `SKIP`, path depth, fan-out, deadlines, and concurrency capped?
- Do sorts/filters have acceptable indexes or execution plans?
- Are business keys backed by unique constraints and write operations idempotent?
- Are **executeWrite** callbacks free of external non-Neo4j side effects?
- Are syntax, validation, constraint, transient, and unknown-outcome errors classified cleanly?
- Are integration tests run with adversarial inputs on the target Neo4j version?
- Do logs capture query shape IDs rather than full raw parameters or personal data?

## 22. Common Misconceptions

**"Cypher parameters are just shorthand for string concatenation."** False. Parameters separate data from query structure and let the driver/database handle typed binding.

**"Escaping quotes is safe enough."** Insufficient. Always bind values as parameters; govern structure and authorization separately.

**"Every part of Cypher can be replaced with `$parameter`."** False. Values differ from syntax and query structure. Certain Neo4j versions support dynamic labels/types under dedicated syntax, versions, and policies.

**"ORDER BY c.createdAt `$direction` understands `DESC`."** False. Select sort direction from enums/templates or valid server structures.

**"SET c += `$patch` cannot touch sensitive fields because `$patch` is parameterized."** False. The map can still contain unauthorized keys.

**"Letting users pick any label is safe as long as there is no `DELETE`."** False. Labels widen read scope, leak data, and change query plans.

**"Having `tenantId` in `WHERE` protects every traversal."** Insufficient. You need authorization and path-wide control over involved nodes and relationships.

**"`LIMIT 50` means the graph traverses at most 50 edges."** False. The engine may expand vast numbers of paths before emitting 50 results.

**"Binding `SKIP` makes deep offsets fast."** False. Deep offsets remain costly.

**"Static queries always use indexes."** False. Schema, indexes, planner statistics, and filter shapes govern plan selection.

**"Managed transaction retries mean the callback runs once."** The opposite: callbacks may run multiple times; external side effects do not roll back.

**"Unique constraints verify caller permissions."** False. Constraints enforce uniqueness, not read/write authorization.

**"Parameterized regexes cannot overload the server."** False. Complex patterns can burn CPU; bound length/complexity or use alternative indexes/search strategies.

## 23. Scenario Exercises

**Q1 — Apostrophe.** The name `O'Reilly` breaks syntax because it is concatenated directly into Cypher. Rewrite it using parameters.

**Q2 — Tenant.** A user in `org-A` submits a `customerId` belonging to `org-B`. The service already uses **$customerId**, yet lacks tenant filtering/authorization. Is it safe?

**Q3 — List.** An API searches customers matching three statuses. Should Java build **IN ['...']** via `String.join`? What is the alternative?

**Q4 — Label.** A client sends **label=Customer** and the backend splices it into **MATCH (n:... )**. What are the risks and how do enums/templates help?

**Q5 — Neo4j version.** A team wants to adopt **MATCH (n:$($label))**. What must they verify before production?

**Q6 — Relationship type.** An API lets callers pick **ENROLLED_IN** or **FOLLOWS**, which target different node labels. Why not swap only the type name?

**Q7 — Property.** A client selects `propertyKey = isAdmin` on a search screen. Even though **c[$propertyKey]** is syntactically valid, where must it be blocked?

**Q8 — Sort.** The frontend sends free-form `sortField` and `sortDirection` strings to build `ORDER BY`. What API design satisfies the UI without permitting raw expressions?

**Q9 — Paging.** An API binds **LIMIT $limit** with `limit=1,000,000`. What problems remain beyond injection?

**Q10 — Patch.** An API receives a JSON map and runs **SET c += $patch**. A user adds **roles** and **tenantId**. Does parameterization block modifying those fields?

**Q11 — Null.** A client sends `displayName=null` in PATCH. What can happen and why must patch semantics be explicit?

**Q12 — MERGE.** Two workers `MERGE` Customer by `tenantId+customerId` without a uniqueness constraint. What risks arise under concurrency?

**Q13 — Managed transaction.** An `executeWrite` callback sends an email after `MERGE`. A transient error triggers a retry. What goes wrong?

**Q14 — Query plan.** A team changes **c.status = $status** to **c[$field] = $status**. What must be re-benchmarked and re-tested?

**Q15 — Regex.** A user submits a huge regex for **c.name =~ $pattern**. Does parameterization eliminate all risks?

**Q16 — Graph traversal.** A query traverses three hops with `RETURN DISTINCT ... LIMIT 50`. Why can it still be slow?

**Q17 — Dynamic procedure.** A service accepts raw Cypher from clients and binds it as a parameter into a Cypher-executing procedure. Why does injection risk remain?

**Q18 — Tests.** A unit test mocks the driver and returns a valid customer. What remains unverified about parameterization, authorization, constraints, and query plans?

### Suggested Answers

1. Use **WHERE c.displayName = $displayName**, binding **"O'Reilly"** via **Values.parameters**.
2. No. Verify membership/roles and filter by an authorized **tenantId**, also guarding traversed nodes/relationships.
3. No. Use **WHERE c.status IN $statuses**, binding a size- and value-validated `List<String>`.
4. Raw labels control structure and graph scope. Use an `EntityKind` enum selecting pre-reviewed templates.
5. Verify Neo4j/Cypher version, exact syntax, index/plan optimization, label allowlisting, and authorization.
6. Because each relation has distinct target nodes, return shapes, and permission rules; use separate query shapes.
7. Block at the DTO/parser/allowlist and authorization layers, not solely via parameter binding.
8. Use a `CustomerSort` enum switching among static query texts while binding sort/filter values separately.
9. Can return huge row sets, exhausting CPU/memory/network; enforce hard caps, deadlines, and rate limits.
10. No. `SET c += $patch` writes any key present in the map. Rebuild a fresh map containing only allowed properties.
11. It can delete the property or produce unintended behavior. Distinguish omitted fields, explicit nulls, and valid values.
12. Concurrent `MERGE` requires unique constraints/clear business keys; never assume `MERGE` alone ensures uniqueness.
13. Emails can be sent multiple times on callback retries. Move side effects outside callbacks, using outbox/idempotency.
14. Re-check indexes/plans, cardinality, latency, null/type semantics, allowlisting, and information disclosure.
15. No. Binding prevents syntax alteration, yet regex evaluation can exhaust CPU; bound pattern length/complexity and query budgets.
16. `LIMIT` bounds final output rows, not necessarily the number of intermediate paths expanded.
17. `queryText` is still parsed and executed as code; never run user-controlled raw Cypher.
18. Mocks do not execute Cypher. Write integration tests on real Neo4j covering adversarial inputs, tenant scope, constraints/indexes, and `EXPLAIN`/`PROFILE`.

## Takeaways

**Parameterizing with `$parameter` is the foundation of safe Neo4j queries, yet does not replace controlling Cypher structure.** Bind IDs, names, lists, maps, and page limits as parameters; never splice user data into queries. For labels, relationship types, property keys, `ORDER BY`, and graph patterns, prefer **allowlists/enums and reviewed query templates**; use Neo4j dynamic syntax only when version-supported and plan-verified. **SET n += $patch** still needs property allowlisting; **tenantId** still needs authorization; **LIMIT** never replaces deadlines, depth bounds, and concurrency budgets. Finally, test binding, uniqueness, transaction retries, indexes, traversals, and adversarial inputs against a real Neo4j instance before deploying.
