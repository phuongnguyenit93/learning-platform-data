# Cassandra Query Binding: Separating CQL from Data to Prevent NoSQL Injection

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why **Cassandra Query Language (CQL)** still has a boundary between query syntax and data, even though Apache Cassandra belongs to the NoSQL database family.
2. Use **prepared statements** and **bind markers** to pass values from HTTP, mobile apps, jobs, or files into queries without concatenating CQL strings.
3. Write proper examples with **DataStax/Apache Cassandra Java Driver 4.x** and **Python `cassandra-driver`**, understanding how to prepare, bind, execute, and reuse statements.
4. Handle keyspace, table, and column names, query selections, and dynamic predicates using **allowlists** and server-chosen CQL statements, without treating value markers as identifier placeholders.
5. Combine type validation, **tenant/row-level business authorization**, partition-key data modeling, query bounds, batches, TTLs, and least privilege.
6. Design test cases demonstrating that inputs with quotes or CQL-like syntax do not alter query structure and callers cannot access data outside their permitted scope.

## 1. Cassandra Is NoSQL, Yet CQL Remains a Syntax-Bearing Language

Apache Cassandra stores data in a wide-column model and is typically designed around access patterns rather than relational joins like traditional SQL. Applications interact with Cassandra via **CQL**, which uses SQL-like statements such as `SELECT`, `INSERT`, `UPDATE`, and `DELETE`. However, CQL does not support all relational SQL features or operators; do not copy relational database syntax and exploitation assumptions verbatim onto Cassandra.

Example of a valid query against a Cassandra table:

```sql
SELECT order_id, status, total_cents
FROM app.orders_by_tenant
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

In this CQL statement, `SELECT`, `FROM`, `WHERE`, keyspace, table, and column names are **control syntax**; the two UUIDs for `tenant_id` and `order_id` are **values**. When an application concatenates untrusted values directly into CQL text, data can distort syntax or alter how the query is parsed.

Vulnerable example:

```java
// UNSAFE: client-sent username is concatenated into CQL text.
String username = request.getParameter("username");
String cql = "SELECT user_id FROM app.users_by_name " +
             "WHERE username = '" + username + "'";
session.execute(cql);
```

Even a legitimate name containing an apostrophe like `O'Brien` breaks the concatenated query's syntax. Malicious input can leverage CQL's specific grammar and handling to influence the query. **Never assume classic SQL payloads like `OR 1=1` always work identically in CQL**: actual injection surfaces depend on the language, driver, version, and statement.

**NoSQL injection** in this lesson is primarily **CQL injection via string concatenation**. It differs from MongoDB NoSQL operator injection, where JSON objects containing operators like `$ne` can enter filters directly. Cassandra still requires runtime validation, while the primary defense keeping CQL syntax unaltered by input is **query binding**.

## 2. Trust Boundary: Data Source → Parser → Driver → CQL

Untrusted input can arrive from query/path parameters, JSON bodies, headers, mobile apps, webhooks, CSVs, logs, or values already stored in a database. Even when transported over TLS or read from an internal queue, that data **does not automatically become trusted syntax**.

```mermaid
flowchart TD
    A["HTTP / mobile / file / message: external data"] --> B["Parse + validate types and ranges"]
    B --> C["Verify principal and permitted tenant"]
    C --> D["Select fixed CQL template"]
    D --> E["PreparedStatement: bind typed values"]
    E --> F["Cassandra driver / CQL engine"]
    F --> G["Table within proper partition and permissions"]
    G --> H["Bounded results, no out-of-scope data leaked"]
```

In a safe flow, application code decides **what the statement does**. Clients supply only permitted values for slots the driver designates as data. A CQL statement `SELECT ... WHERE username = ?` has one placeholder for binding a username string; string content cannot introduce extra columns, operations, or clauses.

| Component | Example | Who Has Authority to Decide? |
| --- | --- | --- |
| Keyspace and table | `app.orders_by_tenant` | Trusted app/configuration; never accepted directly from requests |
| Column names and query shape | `tenant_id`, `order_id`, `SELECT` | Server code and data model |
| Filter values | `tenant_id = ?`, `order_id = ?` | Validated request or context, passed via bind |
| Authorized principal/tenant | Session identity, tenant membership | Server-side authentication and authorization |
| Query limits | Item count, paging, TTL, timeout | Application policy, never delegated wholly to client |

Mandatory rule: authorization checks **differ from** injection checks. A query using placeholders can still return tenant B's data if user A is allowed to pick B's `tenant_id` without backend permission checks.

## 3. Prepared Statements and Bind Markers in CQL

A **prepared statement** represents a CQL query with a fixed structure and positions marked by bind markers, typically `?` or named markers depending on driver support. The application **prepares** the statement, creates a **bound statement** with typed values, and **executes** it.

```text
Unsafe:
  "SELECT ... WHERE username = '" + input + "'"

Safe:
  CQL template: "SELECT ... WHERE username = ?"
  Bound value:  input
```

The driver handles encoding values over the Cassandra wire protocol rather than requiring developers to insert quotes and escape strings manually. Design rules:

1. **CQL text** must be owned by the application; never concatenate raw input before calling `prepare`.
2. **Values** are bound with the exact order and type expected by each placeholder.
3. **Identifiers and dynamic syntax** are chosen from an approved set; never treat value markers as arbitrary substitutions.
4. Prepared statements do not prove authorization, result bounds, or query efficiency.

Drivers typically cache prepared-statement metadata and can re-prepare statements when a node no longer holds cached state. Reusing fixed CQL statements avoids redundant preparation, yet **prepared does not guarantee fast queries**. Cassandra performance also depends on partition keys, clustering columns, replication, paging, and result size.

## 4. Sample Table Model: One Partition per Tenant

To illustrate code examples, assume keyspace `app` was created by trusted provisioning and has the table:

```sql
CREATE TABLE app.orders_by_tenant (
    tenant_id uuid,
    order_id uuid,
    status text,
    total_cents bigint,
    note text,
    PRIMARY KEY ((tenant_id), order_id)
);
```

In this model, `tenant_id` is the **partition key** and `order_id` is the **clustering column**. The condition `WHERE tenant_id = ? AND order_id = ?` selects one row within a partition, matching the example lookup pattern.

This is solely a **training model**, not automatically optimal for production. Partitioning solely by `tenant_id` can grow too large if one tenant holds millions of orders; real systems must evaluate time-bucketed keys, tenant distribution, partition size limits, and actual access patterns. **Partition design is a data-modeling problem, not solved by query binding.**

A system may add tables like `orders_by_status` or materialized views for other access patterns; those tables require matching authorization and binding as well.

## 5. Java Driver 4.x: Prepare Once, Bind Many Times

The following example uses the Cassandra Java Driver 4.x API. `CqlSession` is assumed to be managed over the application lifecycle; never open a new session per request.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;
import java.util.UUID;

record OrderSummary(UUID id, String status, long totalCents) {}

public final class OrderRepository {
    private final CqlSession session;
    private final PreparedStatement findByTenantAndId;

    public OrderRepository(CqlSession session) {
        this.session = session;
        this.findByTenantAndId = session.prepare(
            "SELECT order_id, status, total_cents " +
            "FROM app.orders_by_tenant " +
            "WHERE tenant_id = ? AND order_id = ?"
        );
    }

    public Optional<OrderSummary> findOne(
            UUID authorizedTenantId, UUID orderId) {
        BoundStatement bound =
            findByTenantAndId.bind(authorizedTenantId, orderId);
        Row row = session.execute(bound).one();
        if (row == null) {
            return Optional.empty();
        }
        return Optional.of(new OrderSummary(
            row.getUuid("order_id"),
            row.getString("status"),
            row.getLong("total_cents")
        ));
    }
}
```

`findByTenantAndId.bind(...)` passes **typed UUIDs** matching the marker order in CQL. If external input contains CQL-like syntax, the boundary UUID parser rejects it; if a table uses text keys, `setString` or string binding still keeps contents as data rather than concatenating text.

At the service layer, `authorizedTenantId` may enter the repository **only after verifying identity and tenant permissions**. Variable names are not proof: the API must genuinely guarantee the value's trusted provenance.

### Positional vs. Named Binding

Depending on driver and CQL, named markers can reduce positional errors:

```java
PreparedStatement ps = session.prepare(
    "SELECT order_id FROM app.orders_by_tenant " +
    "WHERE tenant_id = :tenant_id AND order_id = :order_id"
);

BoundStatement bound = ps.boundStatementBuilder()
    .setUuid("tenant_id", authorizedTenantId)
    .setUuid("order_id", orderId)
    .build();
session.execute(bound);
```

When a named marker appears multiple times or different bind APIs are used, verify your specific driver's behavior. Prefer one consistent convention across the codebase with tests verifying parameter order and types.

## 6. Python `cassandra-driver`: Prepare and Pass a Parameter Tuple

Python example using the same table model. Sessions and prepared statements are initialized in the repository at startup:

```python
from uuid import UUID

class OrderRepository:
    def __init__(self, session):
        self.session = session
        self.find_one_stmt = session.prepare(
            "SELECT order_id, status, total_cents "
            "FROM app.orders_by_tenant "
            "WHERE tenant_id = ? AND order_id = ?"
        )

    def find_one(self, authorized_tenant_id: UUID, order_id: UUID):
        bound = self.find_one_stmt.bind((
            authorized_tenant_id,
            order_id,
        ))
        return self.session.execute(bound).one()
```

For HTTP requests, parse UUID text into `UUID` in an input-handling layer with error handling, length bounds, and tenant policy checks. Never put `f"...{request.args['orderId']}..."` into a CQL template.

**Note when comparing language examples:** APIs like `session.prepare`, `bind`, and `setUuid` differ in naming across libraries; `?` / named markers and value encoding must follow the specific driver. Use the real bind API—never substitute `?` manually with request content.

## 7. Query Binding Does Not Replace Authorization and Tenant Isolation

Suppose user A belongs to tenant A, yet the client sends:

```json
{
  "tenantId": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
  "orderId": "22222222-2222-2222-2222-222222222222"
}
```

Both IDs are valid UUIDs. If the service passes `tenantId` directly to `findOne(tenantId, orderId)`, the CQL statement has **no injection**, yet **BOLA/IDOR** still occurs if the user can read another tenant's order.

A secure design must enforce:

- **Principal** identity comes from a verified session/token; never trust self-declared `X-User-Id`, `X-Role`, or `X-Tenant-Id`.
- If a user can select a tenant, verify **membership and permissions for the current action**. An admin role in tenant A never grants access to tenant B.
- Queries use the **permission-verified** tenant ID as the partition key, never relying solely on a client-supplied order ID.
- Check permissions on specific objects and related data (attachments, invoices, owners) where required by policy.
- For writes, verify modification permissions and business state, not merely read access.

```text
Controller:
  requestedTenantId, requestedOrderId <- parsed request
  principal <- verified authentication context

Service:
  authorizedTenantId <- membershipPolicy.require(principal, requestedTenantId, "orders.read")
  order <- repository.findOne(authorizedTenantId, requestedOrderId)

Response:
  only permitted fields; never expose other tenants' data
```

This is architectural pseudocode; `membershipPolicy.require` must perform a **real permission check** rather than echoing the parameter. Cassandra CQL does not enforce row-level policies per HTTP principal like an owner-checked service; database table/keyspace grants are a complementary defense layer.

## 8. Dynamic CQL: Value Binding Does Not Apply to Keyspaces, Tables, or Columns

A common mistake is thinking bind markers work anywhere:

```java
// WRONG: markers cannot represent table names.
session.prepare("SELECT * FROM ? WHERE tenant_id = ?");
```

**Keyspace names, table names, column names, query choices, and CQL syntax fragments** are not ordinary value parameters. Letting clients choose these components via string concatenation breaks the injection boundary.

Pattern to use when a feature selects among a few resources:

```java
// Server-owned constant CQL statements only.
final String ordersCql =
    "SELECT order_id FROM app.orders_by_tenant WHERE tenant_id = ?";
final String invoicesCql =
    "SELECT invoice_id FROM app.invoices_by_tenant WHERE tenant_id = ?";

String cql = switch (validatedResourceKind) {
    case "orders" -> ordersCql;
    case "invoices" -> invoicesCql;
    default -> throw new IllegalArgumentException("Invalid resource");
};

PreparedStatement ps = session.prepare(cql);
session.execute(ps.bind(authorizedTenantId));
```

Both tables above are assumed to exist and have partition key `tenant_id`. In production, **prepare and cache statements during component initialization**, rather than preparing per request as in this short snippet. Crucially, `validatedResourceKind` picks solely from fixed CQL templates rather than supplying free-form CQL text.

If a keyspace-per-tenant architecture genuinely requires dynamic keyspaces, the server must map an authorized tenant to a provisioning-managed identifier. Use your driver version's identifier-quoting or query-builder API, quote **each name component** per CQL syntax, and avoid manual character concatenation. **Identifier quoting is not authorization**: a valid table/keyspace name can still belong to another organization. Also verify DB role privileges, registry integrity, and connection/session behavior.

## 9. CQL Data Modeling, `ORDER BY`, `IN`, and `ALLOW FILTERING`

Prepared statements separate data from syntax, yet **do not make every CQL query valid or efficient**. Cassandra designs queries around partition keys and clustering columns; it does not support relational joins or arbitrary filtering/sorting like SQL.

Common situations:

| Client Request | Risk If Handled Arbitrarily | Better Design |
| --- | --- | --- |
| Filter by status outside key/index | Query may fail or require expensive scan/filter | Table per access pattern, suitable index, bounded |
| Sort by any column | CQL `ORDER BY` is constrained by clustering order and schema | Support only options backed by data model |
| `IN` with thousands of items | Huge query, elevated resources and latency | Cap item count; design partition/read pattern |
| Adding `ALLOW FILTERING` when query fails | Can scan/filter far more data than expected | Model tables/indexes for queries; never enable casually |
| Letting clients send raw `WHERE` clauses | Client-controlled CQL syntax → injection | Very narrow filter DSL; server builds templates |
| Client choosing huge `LIMIT` | Resource exhaustion, broad data exposure | Validate bounds; use proper paging/tokens |

Never turn on `ALLOW FILTERING` as an automatic fix whenever Cassandra rejects a query. It **is not an injection defense** and can spike cluster load. Likewise, `IN` and query features carry restrictions depending on schema and Cassandra version. Write queries that execute efficiently by partition key, binding only values permitted by CQL/driver.

For `IN` lists, drivers and CQL versions support different binding forms such as multiple markers or binding a collection where permitted. Verify the exact declaration and types in your stack; **never** concatenate a client-supplied list of IDs into `IN (...)`. If generating dynamic marker counts, generate markers strictly from a **validated element count** and bind each value, capping list size.

## 10. Writing Data: `INSERT`, `UPDATE`, TTL, and Batch

Binding matters equally for write operations:

```java
PreparedStatement updateNote = session.prepare(
    "UPDATE app.orders_by_tenant SET note = ? " +
    "WHERE tenant_id = ? AND order_id = ?"
);

BoundStatement bound = updateNote.bind(
    validatedNote, authorizedTenantId, validatedOrderId
);
session.execute(bound);
```

`validatedNote` is a type- and length-checked string. Quotes or CQL-like strings inside the note **remain strictly data**.

**Critical Cassandra detail:** a plain `UPDATE` carries *upsert* semantics when the row does not exist yet; do not assume like some relational databases that it modifies only an existing row. When updates must touch only existing records or check state, enforce appropriate application conditions, consider **lightweight transactions (LWTs)**, and inspect `[applied]` when using conditional mutations.

### TTL and Write Timestamp

Cassandra supports TTL on written data under specific rules. If business logic lets clients pick TTL, validate **value and retention limits** before passing it to the command; overly short TTLs drop data prematurely, while huge TTLs can violate retention policies.

```java
// Example CQL with TTL marker; exact support depends on CQL/driver version.
PreparedStatement updateWithTtl = session.prepare(
    "UPDATE app.orders_by_tenant USING TTL ? SET note = ? " +
    "WHERE tenant_id = ? AND order_id = ?"
);
int validatedTtlSeconds = 3600; // Validate bounds per policy.
session.execute(updateWithTtl.bind(
    validatedTtlSeconds, validatedNote,
    authorizedTenantId, validatedOrderId
));
```

TTL must never let clients inject arbitrary `USING` syntax. Avoid letting clients set write timestamps outside policy; timestamps determine winning values under last-write-wins. Time and retention limits belong in the domain service.

### Batches and Conditional Updates

Cassandra `BATCH` **should not be used by default to speed up arbitrary writes**. Large batches or cross-partition batches increase load and create bottlenecks. Use batches only where semantics and data modeling require them; cap mutation count, size, and partition count per deployment reality. Bind parameters for every statement inside the batch rather than concatenating multiple client payloads into one CQL string.

Conditional updates using CQL syntax like `IF status = ?` can require LWTs with higher consensus overhead than ordinary writes. When used, verify the applied result rather than assuming success, and ensure tenant/object permissions before writing. LWTs solve concurrency races—**they do not replace authorization**.

## 11. Database Roles, Least Privilege, and Complementary Defenses

A properly bound query can still read or modify unauthorized data if the service uses overly broad credentials and lacks authorization. Depending on Cassandra version, roles govern authentication and permissions across keyspaces, tables, and other resources.

Operational principles:

1. Use a dedicated database identity per service; never execute normal requests with an admin account holding `CREATE`, `ALTER`, or `DROP` rights.
2. Grant `SELECT`, `MODIFY`, and strictly required permissions per your Cassandra version/model without over-provisioning. Business-level tenant policy must still be checked in the application.
3. Restrict endpoints or paths allowed to run DDL or role changes, separating provisioning/migrations from runtime APIs.
4. Protect credentials/secrets and connections properly; never log passwords, tokens, or sensitive bound values.
5. Configure timeouts, paging, retry policies, rate limiting, and response caps. Beware retries repeating non-idempotent mutations.
6. Assess blast radius: one shared database account with rights across all tenants increases impact if the app misses an authorization check.

**Cassandra `GRANT` on a table/keyspace does not turn into per-row owner checks.** When using a shared table partitioned by `tenant_id`, the service must still verify tenant rights before every read or write. Never infer row-level authorization from parameterized CQL.

## 12. Second-Order Injection and Data from Configuration Tables

Not every dangerous input arrives from the current HTTP request. Suppose an application saves a report table name via a bound query, and a background job later reads and concatenates that value into CQL:

```text
On save:
  INSERT INTO app.report_config (...) VALUES (?, ...)
  (table name stored as data)

During job execution:
  "SELECT ... FROM " + savedTableName + " WHERE tenant_id = ?"
  (table name used as syntax)
```

The bug strikes on **second use**. Being stored inside Cassandra does not make data trusted. When configs pick tables or keyspaces, store validated **business IDs** and map them to server-controlled table/query templates; never interpolate user-saved CQL fragments.

Other sources to review: export column names, saved search conditions, tenant-admin configs, imported metadata, scheduler-built queries, message queue payloads, and JSON fields sent by clients. Whenever a string becomes an identifier, review **who had authority to set that value**.

## 13. Logging, Error Handling, and Query Observability

Prepared statements clarify data flow, yet logging and tracing also need secure design:

- Log **query template/operation ID**, latency, outcome, request correlation ID, and verified tenant; avoid logging all bound values by default.
- Mask sensitive data and keep raw CQL/stack traces out of client responses. Map parser failures, invalid types, unauthorized tenants, and timeouts to appropriate error codes.
- When diagnosing failed queries, distinguish **invalid query from CQL schema**, **authentication/authorization**, **unavailable/timeout**, and resource limits; avoid fixing errors by blindly enabling `ALLOW FILTERING`.
- Sanitize/encode reflected data on dashboards: strings fetched from Cassandra must still be output-encoded when rendered as HTML to prevent XSS.
- When using execution profiles, consistency levels, or speculative execution, evaluate their impact on latency, retries, and correctness; none of them replace parameter binding.

In particular, **never construct CQL strings containing secrets just for "easier debugging."** Driver logs may capture statements, and tracing modes may record metadata. Use synthetic test data when inspecting statements.

## 14. Cassandra Query Binding Test Suite

Run tests only in authorized environments, on dedicated test clusters/keyspaces, with non-sensitive data. Verify both the **dispatched CQL structure** and **actual accessed objects**, not merely HTTP status codes.

| Test Case | Input / Behavior Tested | Expected Result |
| --- | --- | --- |
| Valid UUIDs | Well-formed `tenant_id` and `order_id` | Returns matching row or empty result |
| Malformed UUID | `orderId="abc"` | Rejected at parser/validation; never concatenated into CQL |
| Name with apostrophe | `username="O'Brien"` | When string is allowed, bound and matched literally; no syntax error |
| Query-like syntax | Strings with quotes, comments, semicolons | Creates no new CQL clauses or operations |
| Dynamic column/filter | Column name outside allowlist | Rejected before building query |
| Dynamic keyspace/table | Client sends another table/keyspace | Cannot alter server-selected template |
| JSON object instead of string | `username={"$ne":null}` | Rejected for type mismatch; never passed blindly to driver |
| Different tenant | A sends tenant B's UUID | Service rejects per policy despite valid UUID |
| Different owner's order | A sends unauthorized `orderId` | Cannot read or modify outside permissions |
| UPDATE non-existent row | Key for nonexistent row | Does not accidentally upsert outside business rules |
| Invalid TTL | Negative, too short, or too long TTL | Rejected; no policy-violating mutation executes |
| Large list | `IN` with many elements | Capped count; values never concatenated into CQL |
| Full scan | Filter requiring `ALLOW FILTERING` | Not enabled arbitrarily; queries match data model |
| Retry/timeout | Network failure during write | Does not repeat non-idempotent side effects; consistent errors |
| Background job | Table/query from stored config | Picks only allowlisted templates; no second-order injection |
| Web output | Note containing HTML | Rendered as text or output-encoded per sink |

### Testing via Code

With the Java Driver, repository tests can spy/mock the execution layer or run against a Cassandra test cluster to verify:

```text
CQL template:
  SELECT order_id, status FROM app.orders_by_tenant
  WHERE tenant_id = ? AND order_id = ?

Bound values:
  tenant_id = UUID verified by service for permissions
  order_id  = parsed UUID from request
```

Authorization tests must include **two real tenants with distinct data**. If A requesting B's order gets `404` solely because the order does not exist, that test fails to prove authorization. Seed a real order under B, verify rejection per policy, and confirm zero data changes. For writes, check both conditional-mutation outcomes and final row state.

Contract tests should confirm no code path runs `session.execute("..." + input)` or `session.prepare("..." + input)` with input in syntax positions. Static analysis can flag candidates, yet data provenance and authorization still need human review.

## 15. Misconceptions to Avoid

| Misconception | Why It Is Incorrect | Correct Approach |
| --- | --- | --- |
| "NoSQL doesn't use SQL, so no injection" | CQL is still a syntax-bearing control language | Bind values via prepared statements |
| "CQL supports all SQL syntax" | Cassandra's query model differs from relational SQL | Follow CQL/driver docs and real data modeling |
| "Preparing a concatenated string is safe" | Input already became CQL text prior to `prepare` | Prepare fixed templates; bind afterward |
| "Markers can replace table/keyspace names" | Markers bind values, not identifiers | Use allowlists, identifier APIs, or constant queries |
| "A valid UUID grants permission to view the order" | Format validity does not prove membership/ownership | Enforce authentication and object-level authorization |
| "Once bound, queries are fast" | Cassandra performance depends on partitions and access patterns | Design tables for access patterns, paging, timeouts |
| "`ALLOW FILTERING` makes queries flexible and safe" | Can trigger expensive scans; does not prevent injection | Proper data modeling and query bounds |
| "`UPDATE` only edits existing rows" | Cassandra `UPDATE` can carry upsert semantics | Define contracts; use conditions/LWTs when needed |
| "Batches are always fast and globally atomic" | Multi-partition batches carry distinct cost and semantics | Use only when needed, bounded and tested |
| "If the DB role has access, every web user has access" | DB roles differ from business permissions | Enforce tenant/action policies in services |
| "Data fetched from Cassandra is trusted" | Data may have originated from an earlier user | Maintain data/code boundaries on every reuse |

## 16. Case Study Exercise: Multi-Tenant Order Lookup API

A Cassandra-backed application receives the request:

```http
GET /orders?tenantId=bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb&orderId=22222222-2222-2222-2222-222222222222&sort=created_at
Authorization: Bearer <token-of-tenant-a-user>
X-Cassandra-Table: app.orders_by_tenant
```

Backend code:

```java
// UNSAFE: trusts every client-supplied component.
String table = request.getHeader("X-Cassandra-Table");
String tenant = request.getParameter("tenantId");
String order = request.getParameter("orderId");
String cql = "SELECT * FROM " + table +
    " WHERE tenant_id = " + tenant +
    " AND order_id = " + order;
session.execute(cql);
```

A developer proposes adding `session.prepare(cql)` while keeping the string concatenation.

**Question:** Is that fix sufficient? Redesign the read/write flow and tests proving both injection prevention and cross-tenant isolation.

**Suggested answer:**

1. **Insufficient.** Concatenating raw input before calling `prepare` builds CQL from untrusted data with no value placeholders.
2. `X-Cassandra-Table` is a client-controlled header and must never choose tables. Use a fixed query template or select from a server-controlled allowlist.
3. Parse `orderId` and `tenantId` as UUIDs with bounds/validation; reject invalid formats at the boundary.
4. Authenticate the token to obtain the principal; verify the principal holds `orders.read` in the requested tenant. Pass only the **policy-verified** tenant ID down to the repository.
5. Prepare `SELECT order_id, status, total_cents FROM app.orders_by_tenant WHERE tenant_id = ? AND order_id = ?`, and bind both UUIDs in order.
6. Reject arbitrary `sort`. Single-order lookups have no meaningful sort; for sorted lists, model clustering order and expose only CQL-supported options.
7. For updates, verify `orders.write`, editable fields, and business state; if upsert is disallowed, use conditional mutations and check `[applied]`.
8. Test with two tenants and real existing orders: A cannot read/modify B, the table header is ignored, CQL text stays fixed when input contains quotes/syntax, invalid UUIDs are rejected, and out-of-policy TTLs or result counts are blocked.

Sketch of the safe call:

```java
// membershipPolicy.require() must enforce real authorization.
UUID authorizedTenantId = membershipPolicy.require(
    principal, requestedTenantId, "orders.read"
);
UUID orderId = validatedOrderId;

PreparedStatement ps = session.prepare(
    "SELECT order_id, status, total_cents " +
    "FROM app.orders_by_tenant WHERE tenant_id = ? AND order_id = ?"
);
Row row = session.execute(ps.bind(authorizedTenantId, orderId)).one();
```

In real applications, prepare and cache statements during service startup rather than per request. Implement proper error handling, tracing, session controls, and response DTOs, and never treat client-supplied details as authorization proof.

## Key Takeaways

**Cassandra query binding is the defensive boundary between untrusted data and CQL syntax.** Prepare application-controlled query templates, bind typed values through the driver, and never concatenate raw input into CQL prior to preparing. Keyspaces, tables, columns, and query structure must be chosen from trusted options; markers do not replace identifiers. At the same time, Cassandra does not know which HTTP user is permitted on which tenant or row: pair binding with validation, authentication, object/tenant authorization, least-privilege DB roles, effective partition modeling, limits on TTL/batch/scan, and tests against real test-environment data. SQL/NoSQL injection, XSS, OS command injection, and prompt injection have distinct sinks; always apply context-appropriate defenses wherever data moves next.
