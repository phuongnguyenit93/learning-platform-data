# Isolating Data by Access Permissions and Tenant

In the **Security** chapter of the **DATA_PROCESSING** module, we design pipelines for normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections, the Stream API, SQL, or batch, streaming, and distributed tools. A pipeline can be arithmetically accurate and still cause a serious incident if it mixes data between two enterprise customers, returns records the caller is not permitted to see, or outputs reports containing sensitive information beyond the authorized scope.

A **tenant** is a boundary of data ownership and isolation—for example, a company using a SaaS platform. **Authorization** determines which principal may perform which operation on which resource within that tenant. The two mechanisms must work together: a user authorized to view Company A's reports is not automatically allowed to view Company B's reports, and even within A, permission to view aggregated reports does not necessarily permit reading detailed records or modifying transactions.

The goal of this lesson is to preserve this boundary **end-to-end**, from source queries, join/dedup/grouping steps, queues, and asynchronous workers to caches, writers, reports, and audit logs. This is also a prerequisite for verifying results without leaking data through statistics.

After this lesson, you will be able to:

- Distinguish identity authentication, operation permissions, tenant scope, and row/column-level access control.
- Design keys and query predicates so Tenant A's data is never joined, aggregated, or deduplicated with Tenant B's data.
- Write a Java 17 example that filters using a trusted access context before transforming or aggregating.
- Understand how to use SQL privileges and PostgreSQL Row-Level Security (RLS) as an additional defense layer.
- Preserve tenant context across batch workers, events, caches, exported files, and distributed pipelines.
- Test data isolation, authorization, fail-closed behavior, and per-tenant reconciliation.

## 1. Clarifying the Concepts

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Authentication** | Who is making the request? | Logged-in user, service with a trusted identity |
| **Authorization** | What is the principal allowed to do? | `orders:read`, `report:read`, `orders:write` |
| **Tenant isolation** | Which organization's data may be referenced? | A user belonging to A may only read A's data |
| **Row-level access** | Which records may be viewed? | Only orders belonging to branches assigned to the user |
| **Column/field-level access** | Which fields may be viewed? | May view total revenue, may not view phone numbers |
| **Data lineage / audit** | Where did access decisions and results come from? | `tenantId`, `runId`, source, rule version, check result |

**Authentication does not replace authorization.** A validly logged-in user can still send a URL or `orderId` belonging to another tenant. Even when a request carries a valid token, the service must verify the **action**, **tenant**, **specific resource**, and any other business conditions before reading or modifying data.

**A tenant ID is not a secret.** Guessing or knowing another company's `tenantId` must never grant access. Conversely, never trust a `tenantId` from a query parameter, request body, or filename merely because it looks well-formed.

## 2. Permission Model: Who, What Action, on Which Data?

An access decision can be expressed as:

```text
allow(subject, action, resource, context)
  = valid identity
    AND subject has action permission
    AND resource belongs to an authorized tenant
    AND all additional conditions hold
```

Examples:

- Finance staff at A with `report:read` in Tenant A: permitted to view A's summary tables.
- Data-entry staff at A with only `orders:write`: permitted to write orders within their assigned scope, not necessarily permitted to view financial reports.
- Administrator B with `ADMIN` role in Tenant B: still **not** permitted to view A's data merely by being an admin of B.
- A batch service runs with its own identity and source-read/sink-write permissions scoped to its purpose; it should not use database superuser credentials.

Two models are commonly combined:

**RBAC (Role-Based Access Control)** binds permissions to roles such as `VIEWER`, `ANALYST`, `EDITOR`. **ABAC (Attribute-Based Access Control)** also inspects attributes: tenant, branch, data classification, sensitivity level, or processing purpose. RBAC is straightforward to operate when roles are clear; ABAC expresses finer-grained constraints.

For example, an `ANALYST` role may view Tenant A's total revenue, while exporting a transaction list containing phone numbers also depends on `pii:export` permission and an approved purpose. Treat access policy as part of the **pipeline contract**, not a decorative check in the UI.

### Where Must the Access Context Come From?

```mermaid
flowchart LR
    U["User / service"] --> I["Authenticate + resolve allowed tenant"]
    I --> P["Check action permissions"]
    P --> Q["Query source scoped by tenant"]
    Q --> T["Normalize / filter / join / dedup"]
    T --> W["Tenant-scoped writer"]
    W --> O["Protected output / report"]
```

A trusted context is normally supplied by the authentication layer and organization membership mechanism after verifying the token/session, membership, and permissions. If an application allows switching between tenants, the selected tenant value is only a **scope selection request**: the user's permission for that tenant must be verified before issuing the context.

Background workers have no direct HTTP request. A worker must receive an **explicitly authorized job context** containing tenant, purpose, service permissions, and data scope; when messages arrive from an untrusted queue, verify the source, signature/authorization, or look up the authorized job record. Do not extract a tenant from a customer-submitted payload and blindly trust it.

## 3. Choosing a Multi-Tenant Storage Model

| Organization Strategy | Advantages | Risks and Costs |
| --- | --- | --- |
| **Shared tables with `tenant_id`** | Low cost, centralized schema and query management | Scope must always be enforced; missing filter/join predicates can leak other tenants |
| **Dedicated schema per tenant** | Easier structural and DB privilege separation in some systems | Migration/schema drift, schema mapping, complex privilege management |
| **Dedicated database per tenant** | Clearer operational, backup, and quota boundaries | High connection/metadata/operational cost; hard to aggregate cross-tenant |
| **Tenant-partitioned storage** | Can isolate load, storage, permissions, and retention per tenant | Must protect routing, prefix/object ACLs, partitions, and intermediate data |

No single model fits every service. With shared tables, **application authorization**, **SQL tenant predicates**, **database privileges/RLS**, and **isolation testing** should work together. With dedicated databases, picking the wrong connection or store can still leak data; verify the tenant-to-connection mapping.

**Identifiers and keys should reflect tenant boundaries.** If order IDs are only unique within a tenant, an appropriate primary key is `(tenant_id, order_id)`; the foreign key to customers also needs `(tenant_id, customer_id)`. That way, the DB forbids an order of A from mistakenly referencing a customer of B simply due to a colliding `customer_id`.

## 4. Sample Data: One Missing Join Predicate Can Mix Two Companies

Suppose there are two tenants, **A** and **B**. Both have customer ID `C01` and order ID `O-001`:

**Orders table**

| tenant_id | order_id | customer_id | amount_vnd | status |
| --- | --- | --- | ---: | --- |
| A | O-001 | C01 | 120000 | PAID |
| A | O-002 | C02 | 30000 | PAID |
| B | O-001 | C01 | 900000 | PAID |

**Customers table**

| tenant_id | customer_id | customer_name | segment |
| --- | --- | --- | --- |
| A | C01 | Customer A1 | RETAIL |
| A | C02 | Customer A2 | VIP |
| B | C01 | Customer B1 | ENTERPRISE |

Expected report for Tenant A: **2 orders, 150,000 VND**, consisting of `RETAIL = 120000` and `VIP = 30000`. Tenant B has **1 order, 900,000 VND** in `ENTERPRISE`.

A join missing the tenant predicate:

```sql
-- WRONG if customer_id is only unique within a single tenant:
SELECT o.tenant_id, o.order_id, c.customer_name, o.amount_vnd
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id;
```

Order `A/O-001` will match both `A/C01` and `B/C01`, potentially exposing Customer B's name and doubling A's revenue. If the query also failed to filter by tenant up front, the result would include B's orders as well.

The correct join for shared tables:

```sql
SELECT
    o.tenant_id, o.order_id, c.customer_name,
    o.amount_vnd
FROM orders o
JOIN customers c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id
WHERE o.tenant_id = :authorizedTenantId;
```

`:authorizedTenantId` is a placeholder for a library supporting named parameters (e.g., Spring JDBC). With plain JDBC `PreparedStatement`, use `?` and bind by parameter; **never concatenate a client-supplied tenant ID directly into SQL**. The value must come from a verified access context.

When tables live in a DB, **filter data in the source query** rather than running `SELECT *` across all tenants and applying Java `filter` afterward. This reduces the amount of sensitive data passing through memory, networks, caches, or logs of stages not authorized to view it.

## 5. Data Transformations Must Preserve Tenant Boundaries

### 5.1. Filter and Projection

At the read step, apply tenant predicates and row-level permissions. At the projection step, select only needed fields such as `order_id`, `amount_vnd`, `segment`; do not load `phone`, `address`, or identifying details into a report when unneeded.

When using the Java Stream API, ensure downstream transformations receive only **authorized subsets**. In internal processing code, validate `tenantId` both on read and before writing results to catch misrouted inputs.

### 5.2. Join

The join key in a multi-tenant environment is normally **(tenantId, businessKey)**, not `businessKey` alone. Building a `Map<String, Customer>` keyed by `customerId` over a multi-tenant dataset lets one record overwrite another tenant's record. Use a composite key or ensure the dataset is isolated before building the map.

```java
record CustomerKey(String tenantId, String customerId) {}

Map<CustomerKey, Customer> customersByKey = new HashMap<>();
// When building the map, verify there are no duplicate keys violating the contract.
```

This short snippet illustrates the key type; `Customer` is assumed to be an existing domain model. If the customer relationship is one-to-many over history, include version/validity range in the join rule rather than forcing `put` and silently dropping data.

### 5.3. Dedup

Deduplicating solely by `orderId` across multiple tenants can **accidentally drop valid orders** since both A and B have `O-001`. The deduplication key must include the tenant and a deterministic version-selection rule:

```sql
ROW_NUMBER() OVER (
    PARTITION BY tenant_id, order_id
    ORDER BY version_no DESC, ingest_seq DESC
)
```

`ingest_seq` works as a tie-breaker only if it is truly stable and unique. When processing rules rely on event time or source sequences, define precedence accordingly; "arrived later" does not necessarily mean "newer version."

### 5.4. Grouping and Aggregation

When results are processed for multiple tenants in a single authorized job, group by `tenantId` **first**, then by business dimensions:

```sql
SELECT tenant_id, segment,
       COUNT(*) AS order_count,
       SUM(amount_vnd) AS revenue_vnd
FROM authorized_report_rows
GROUP BY tenant_id, segment;
```

Here `authorized_report_rows` is a dataset whose job access scope has already been verified (e.g., a protected staging table or view). Putting `tenant_id` in `GROUP BY` must not be mistaken for granting permission to read all tenants. If an API returns only Tenant A's report, the source must be filtered/controlled for A and return only A's groups.

**Leakage through aggregated metrics:** Even a summary-only report can reveal sensitive details if a user lacks permission to view that group or if a group contains only one individual. Minimum group size thresholds, field suppression, rounding, or drill-down restrictions may be needed depending on business rules and data permissions.

## 6. Standalone Java 17 Example: Preserving Tenant Across Dedup and Aggregation

The following example intentionally mixes records from two tenants with identical order IDs to verify that sequential or parallel Stream API execution **never alters the authorized scope**. In a real system, protection should occur at the read layer; the mixed input here is solely for testing the model.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.UUID;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class TenantScopedPipelineExample {
    record AccessContext(UUID tenantId, Set<String> permissions) {}

    record Payment(
        UUID tenantId,
        String orderId,
        String region,
        long amountVnd,
        long versionNo,
        long ingestSeq
    ) {}

    record PaymentKey(UUID tenantId, String orderId) {}

    private static final String REPORT_READ = "report:read";

    static Map<String, Long> revenueByRegion(
            AccessContext actor,
            List<Payment> source,
            boolean parallel) {

        Objects.requireNonNull(actor, "actor");
        Objects.requireNonNull(actor.tenantId(), "tenantId");
        Objects.requireNonNull(actor.permissions(), "permissions");
        Objects.requireNonNull(source, "source");

        // Permissions must be checked before querying/reporting.
        if (!actor.permissions().contains(REPORT_READ)) {
            throw new SecurityException("Missing report read permission");
        }

        Comparator<Payment> byVersion = Comparator
            .comparingLong(Payment::versionNo)
            .thenComparingLong(Payment::ingestSeq);

        Stream<Payment> stream =
            parallel ? source.parallelStream() : source.stream();

        // First restrict to the authenticated/authorized tenant.
        // Then deduplicate using the composite key (tenantId, orderId).
        Map<PaymentKey, Payment> latest = stream
            .filter(p -> actor.tenantId().equals(p.tenantId()))
            .peek(p -> {
                if (p.orderId() == null || p.orderId().isBlank()
                        || p.region() == null || p.region().isBlank()
                        || p.amountVnd() < 0L) {
                    throw new IllegalArgumentException(
                        "Invalid payment record"
                    );
                }
            })
            .collect(Collectors.toMap(
                p -> new PaymentKey(p.tenantId(), p.orderId()),
                p -> p,
                (a, b) -> {
                    int compared = byVersion.compare(a, b);
                    if (compared == 0 && !a.equals(b)) {
                        throw new IllegalStateException(
                            "Two versions have no deterministic tie-breaker"
                        );
                    }
                    return compared >= 0 ? a : b;
                }
            ));

        // With non-negative values in the long range,
        // Math.addExact detects overflow when summing.
        return latest.values().stream()
            .collect(Collectors.groupingBy(
                Payment::region,
                TreeMap::new,
                Collectors.reducing(
                    0L,
                    Payment::amountVnd,
                    Math::addExact
                )
            ));
    }

    static void requireEqual(Object expected, Object actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Expected=" + expected + ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        UUID tenantA = UUID.fromString(
            "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa");
        UUID tenantB = UUID.fromString(
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb");

        List<Payment> payments = List.of(
            new Payment(tenantA, "O-001", "HN", 100_000, 1, 1),
            new Payment(tenantA, "O-001", "HN", 120_000, 2, 2),
            new Payment(tenantA, "O-002", "HN",  30_000, 1, 3),
            new Payment(tenantB, "O-001", "HCM", 900_000, 1, 4)
        );

        AccessContext analystA = new AccessContext(
            tenantA, Set.of(REPORT_READ));
        AccessContext analystB = new AccessContext(
            tenantB, Set.of(REPORT_READ));

        requireEqual(Map.of("HN", 150_000L),
            revenueByRegion(analystA, payments, false));
        requireEqual(Map.of("HN", 150_000L),
            revenueByRegion(analystA, payments, true));

        requireEqual(Map.of("HCM", 900_000L),
            revenueByRegion(analystB, payments, false));
        requireEqual(Map.of("HCM", 900_000L),
            revenueByRegion(analystB, payments, true));

        try {
            revenueByRegion(
                new AccessContext(tenantA, Set.of()),
                payments,
                false
            );
            throw new AssertionError("Should reject actor lacking permission");
        } catch (SecurityException expected) {
            System.out.println("PASS: rejected missing permission");
        }

        System.out.println("PASS: tenant isolation in sequential/parallel execution");
    }
}
```

Expected output:

```text
PASS: rejected missing permission
PASS: tenant isolation in sequential/parallel execution
```

Explanation:

1. `AccessContext` acts as an **already-authorized** context. In a real application, the authentication/authorization layer creates this context; **never** allow callers to construct an arbitrary tenant ID and treat it as proof of access.
2. `PaymentKey` includes `tenantId` and `orderId`. Thus `A/O-001` and `B/O-001` are distinct orders despite sharing the same business ID.
3. `Collectors.toMap` merges by version order rather than depending on which worker finishes first. If two records share identical precedence with conflicting contents, the example fails explicitly.
4. `parallelStream()` may schedule transformations in varying time orders, but tenant filtering and winner selection must yield identical results.
5. `TreeMap` keeps regions ordered in the output for readability; `Map.equals` does not depend on iteration order. `Math.addExact` prevents silent `long` overflow during summation.
6. In-memory filtering of mixed inputs **does not replace DB/API source protection**. For real requests, verify permissions first and query only the target tenant so unauthorized records never enter the service.

This is an example of **filtering and aggregation**; it does not by itself provide transactions, database policies, token verification, or per-resource permissions. Those must be enforced at the calling and storage layers.

## 7. PostgreSQL Row-Level Security: A Database Defense Layer

In multi-tenant models sharing PostgreSQL tables, **Row-Level Security (RLS)** restricts which rows a database role can read or write. RLS provides **defense in depth** alongside application authorization and schema constraints; it cannot replace verifying identity and tenant.

### 7.1. Using Composite Keys to Prevent Cross-Tenant References

```sql
CREATE TABLE customers (
    tenant_id   UUID NOT NULL,
    customer_id UUID NOT NULL,
    display_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE orders (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    amount_vnd NUMERIC(18, 0) NOT NULL CHECK (amount_vnd >= 0),
    status TEXT NOT NULL,
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id)
);
```

The composite foreign key guarantees an order shares the same `tenant_id` as the referenced customer. A foreign key on `customer_id` alone might fail to block cross-tenant mistakes if IDs are reused.

### 7.2. Configuring Policies for the Runtime Role

Assume the database has created a least-privilege application role `app_runtime`, separate from the schema/migration owner role:

```sql
ALTER TABLE customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE customers FORCE ROW LEVEL SECURITY;
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY customers_tenant_policy
ON customers
FOR ALL
TO app_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);

CREATE POLICY orders_tenant_policy
ON orders
FOR ALL
TO app_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);

GRANT SELECT ON customers TO app_runtime;
GRANT SELECT, INSERT, UPDATE ON orders TO app_runtime;
```

**Key conditions:**

- `current_setting('app.tenant_id', true)` retrieves the tenant context that the application must set from an **authenticated context**. If unset, comparing against `NULL` allows zero rows through the policy; an invalid UUID raises an error instead of defaulting to another tenant.
- `USING` controls which rows are visible/modifiable for relevant operations; `WITH CHECK` validates new or updated rows, blocking writes to another tenant.
- `ENABLE ROW LEVEL SECURITY` enables RLS; `FORCE ROW LEVEL SECURITY` also enforces RLS on normal **table owners**. A **superuser** or role with `BYPASSRLS` still bypasses policies; the runtime role must never have those privileges.
- Policies only help when base privileges and `GRANT` statements are properly configured. The example above does not grant `DELETE` to the runtime role; a `FOR ALL` policy does not itself grant table access.
- Views, functions (especially `SECURITY DEFINER`), owner roles, connection pooling, and privilege-escalation logic can affect how policies execute. Review all such paths for your actual architecture.

**Trust limitation:** Custom configuration settings like `app.tenant_id` can be modified by SQL statements executing under the same DB role. If customers are allowed to submit arbitrary SQL directly using `app_runtime`, they could change the tenant context themselves; this style of RLS is **not** a complete boundary against clients able to execute arbitrary SQL. The application must retain exclusive control over setting the context, prevent SQL injection, and permit only controlled queries; where stronger boundaries are required, consider separate DB credentials/privileges per tenant or a trusted gateway design.

### 7.3. Setting Transaction-Scoped Context with JDBC

When using a connection pool, **never** set tenant context at session scope and forget to clear it: connections can be reused by other requests. A suitable PostgreSQL approach is setting tenant context **locally for the transaction** using `set_config(..., true)`, then running queries before committing or rolling back.

Java 17 example, assuming a `DataSource` and an `AccessContext` issued by the authentication/authorization layer:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import javax.sql.DataSource;

public class TenantOrderRepository {
    public record AccessContext(
        UUID authorizedTenantId,
        Set<String> permissions
    ) {}

    public record OrderSummary(UUID orderId, BigDecimal amountVnd) {}

    private final DataSource dataSource;

    public TenantOrderRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<OrderSummary> listPaidOrders(AccessContext actor)
            throws SQLException {

        Objects.requireNonNull(actor, "actor");
        UUID tenantId = Objects.requireNonNull(
            actor.authorizedTenantId(), "tenantId");

        if (actor.permissions() == null
                || !actor.permissions().contains("orders:read")) {
            throw new SecurityException("Missing orders read permission");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean oldAutoCommit = connection.getAutoCommit();
            connection.setAutoCommit(false);
            try {
                // Valid only within the current transaction.
                try (PreparedStatement setContext =
                        connection.prepareStatement(
                            "SELECT set_config('app.tenant_id', ?, true)"
                        )) {
                    setContext.setString(1, tenantId.toString());
                    try (ResultSet rs = setContext.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                "Failed to set tenant context"
                            );
                        }
                    }
                }

                List<OrderSummary> result = new ArrayList<>();
                try (PreparedStatement query =
                        connection.prepareStatement("""
                            SELECT order_id, amount_vnd
                            FROM orders
                            WHERE tenant_id = ?
                              AND status = 'PAID'
                            ORDER BY order_id
                            """)) {
                    query.setObject(1, tenantId);
                    try (ResultSet rs = query.executeQuery()) {
                        while (rs.next()) {
                            result.add(new OrderSummary(
                                rs.getObject("order_id", UUID.class),
                                rs.getBigDecimal("amount_vnd")
                            ));
                        }
                    }
                }

                connection.commit();
                return List.copyOf(result);
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                connection.setAutoCommit(oldAutoCommit);
            }
        }
    }
}
```

In this example:

1. The caller has already verified that the actor has permission for that tenant. `tenantId` comes from that context—never bound directly from a request body or query parameter.
2. `setAutoCommit(false)` starts explicit transaction mode; `set_config('app.tenant_id', ?, true)` sets the configuration **locally to the transaction**. The subsequent `SELECT` runs within the same transaction and connection.
3. The query also keeps `WHERE tenant_id = ?` as an explicit restriction alongside RLS, using parameter binding to avoid string concatenation in SQL.
4. `commit` or `rollback` ends the transaction; the local setting does not persist to the next transaction. `finally` restores the original auto-commit mode before returning the connection to the pool.
5. Connection state and transaction restoration rules also depend on the pooling/framework layer; in Spring, use the transaction manager and a tenant-context hook compatible with transaction lifecycles rather than toggling auto-commit manually on framework-managed connections.

**Optimization caution:** Never issue the tenant-setting statement and the query on two different connections. Never use session-wide `SET app.tenant_id` without a reliable reset mechanism. If an application uses multiple connections or separate reader/writer connections in one pipeline, every transaction must receive the appropriate scope.

## 8. Batch, Streaming, and Asynchronous Work

### 8.1. Background Workers Must Carry an Explicit Tenant Context

A job does not always execute on the thread that received the request. `CompletableFuture`, `ExecutorService`, and event consumers can run on different threads where `ThreadLocal`, MDC, or request-scoped variables do not propagate automatically.

Example of an explicit job command:

```java
record ProcessCommand(
    UUID tenantId,
    UUID jobId,
    String sourceSnapshot,
    String ruleVersion
) {}
```

`ProcessCommand` is only job-description data; before executing, the worker must verify that the job is authorized for the corresponding tenant, source, destination, and operation. Do not treat a tenant string inside an event payload as proof of authorization. In multi-component systems, bind service identity and job scope via a verifiable authorization mechanism.

Checks at boundaries:

- **Read:** the job reads only sources, snapshots, prefixes, or partitions of the authorized tenant.
- **Process:** dedup/join/aggregation keys include the tenant; reference datasets share the same scope.
- **Write:** writers target only the authorized tenant and resource, re-checking tenant on each batch.
- **Retry/restart:** original context is preserved or re-verified; never reuse leftover tenant context from a prior task.
- **Verification:** count inputs/outputs per tenant, detect items whose `tenantId` differs from the context, and block publishing on mismatch.

### 8.2. Do Not Share State Across Tenants by Mistake

Components shared across workers include thread pools, connection pools, caches, lookup tables, and retry queues. **Sharing compute resources** does not mean sharing **data scope**.

A cache key needs enough dimensions to identify results by permission and tenant, for example:

```text
tenant_id + resource_type + resource_id + policy_version
```

If a response also depends on user, branch, or permission level, the cache key and invalidation logic must reflect those factors; `tenant_id` alone can still leak data between two roles within the same tenant. In many systems, the safest pattern is storing permission-isolated raw data and caching results only after scope is clearly separated.

### 8.3. An Event Topic May Contain Multiple Tenants

If a message broker holds events from multiple tenants:

- Use `tenantId` from verified/authenticated metadata or an authorized job context; do not trust self-asserted payloads.
- When partitioning, consider `(tenantId, businessKey)` if per-entity ordering within a tenant is needed.
- Consumers must verify permissions for the processing step, sink scope, and retention/storage policies.
- Dead-letter queues and retry queues also hold protected data; do not let unrelated operators inspect payloads arbitrarily.
- With stateful windows/aggregations, state keys should include the tenant before the group/window key.

For streaming, late events, replays, and checkpoints can update results; never allow another tenant's data into the same state/window simply because a business key matches.

## 9. Resource Limits So Tenants Do Not Impact Each Other

Data isolation also involves **availability**. A tenant generating excessive batches or API calls can exhaust worker threads, connections, memory, or quotas for other tenants (*noisy neighbor*).

| Resource | Risk | Control Strategy |
| --- | --- | --- |
| Executor queue | One tenant floods tasks | Per-tenant queues/worker pools or fair-share scheduler |
| DB connections | One batch exhausts the pool | Per-tenant and global pool limits, connection acquisition timeouts |
| HTTP API quota | Tenant A consumes system-wide request quota | Per-tenant rate/concurrency limits plus cluster-wide caps |
| Memory/cache | A large tenant's cache evicts other tenants | Per-tenant quotas/eviction/namespaces, usage tracking |
| Storage/exports | A tenant retains huge files or exports excessively | Storage quotas, retention, and operation limits |
| Distributed workers | One huge tenant partition causes load skew | Monitor skew, partition allocation, and per-tenant quotas |

Systems often need **two-tier limits**: a budget per tenant and a global budget for shared resources. For example, at most 3 concurrent DB calls per tenant, and at most 20 across the whole service; either limit alone is insufficient.

Measure `queue_wait`, p95/p99 latency, rejections, active connections, and throughput **by tenant or tenant group** with proper access controls. Operational metrics should avoid labels containing record/personal IDs that create high cardinality; Tenant A users must never view Tenant B's internal metrics via metrics endpoints.

## 10. Protecting Data in Caches, Files, Logs, and Intermediate Outputs

A pipeline protected at the DB can still leak data at later steps. Inspect the entire data path:

```mermaid
flowchart TD
    DB["Tenant-scoped DB / object storage"] --> J["Reader / job"]
    J --> C["Cache / staging table"]
    J --> L["Log / tracing / audit"]
    C --> W["Writer / export"]
    W --> D["Download / API / dashboard"]
    J -. "Tenant + permissions" .-> C
    C -. "Tenant + permissions" .-> W
    W -. "Check on access" .-> D
```

**Caches and staging tables:** use tenant-scoped keys/partitions; set retention; allow only authorized users or services to read. Temporary table names, temporary files, and object keys should also follow safe namespacing.

**Exported report files:** download URLs do not automatically protect data. Check permissions both when generating an export and when downloading; use short-lived signed URLs where appropriate, scoped by tenant, and enforce expiration/revocation. Do not treat a filename like `tenant-a.csv` as an ACL.

**Logs and traces:** log access decisions, error codes, and `runId`/`tenantId` references when needed for investigation. Avoid logging full payloads, tokens, passwords, personal IDs, or detailed financial figures; configure log access controls, retention, and sensitive-data masking/encryption.

**Copies and backups:** tenant policies must extend to snapshots, read replicas, data lakes, test environments, and recovery tools. When copying real data to test environments, apply policy-compliant masking/anonymization rather than relying on production application filters.

**Encryption:** TLS protects data in transit; storage encryption and key management reduce impact if physical media control is lost. Encryption does not replace authorization: a service holding decryption keys still needs controls over which records it may access.

## 11. Cross-Tenant Access Must Be a Controlled Exception

Tasks such as platform billing, support operations, or auditing may require processing data across multiple tenants. Do not solve this by unconditionally removing tenant predicates on ordinary endpoints.

A sound privilege-escalation workflow requires:

1. A dedicated service identity or special role granted permissions solely for that task.
2. Explicitly documented purpose and scope: only the required tenants, columns, and time windows.
3. Approval or governance rules based on data type, especially personal and financial data.
4. Time-bound execution with full audit logging traceable to who ran it.
5. Aggregated outputs still inspected before sharing; strip unnecessary detailed data.

If platform-wide aggregation is needed, consider a separate system pipeline reading de-identified data or approved metrics, complete with quality gates and access governance. Avoid letting ordinary API requests pass an arbitrary `includeAllTenants=true` flag.

## 12. Security Testing and Data Reconciliation

Run the following tests with at least two tenants sharing **identical business IDs**, multiple roles, and sensitive records:

| Case | Expectation |
| --- | --- |
| User A with `report:read` views A | Receives only A's report; no rows/groups from B |
| User A requests URL/ID belonging to B | Denied or returns response not revealing resource existence per policy |
| User A sends `tenantId=B` in request | Does not grant B access; membership/scope always verified |
| User A lacks report permission | Denied **before** querying or generating export |
| Two tenants share `orderId` | Dedup preserves two independent entities |
| Two tenants share `customerId` | Join does not cross-match or multiply rows |
| Worker reuses thread/connection | Tenant context never leaks to next job |
| RLS missing `app.tenant_id` | Zero rows readable/writable under policy scope |
| Insert/update targeting another tenant | Blocked by app check, RLS/constraints, or both |
| Cache holds identical resource ID for A and B | Never serves another tenant's response |
| Job retry/restart across tenants | Scope unchanged; outputs never merged/duplicated |
| Export/download belonging to Tenant B | User A cannot download even if URL is known |
| Summary table for one tenant | Count/sum contains zero cross-tenant data |
| Access revoked | Tokens/sessions/caches/jobs enforce revocation policy |

### 12.1. Reconciling Data After Processing Steps

Using the sample data from Section 4, the invariants for Tenant A's report are:

```text
tenant=A:
    source_paid_orders = 2
    revenue_vnd        = 150000
    joined_orders      = 2
    output_segments    = {RETAIL: 120000, VIP: 30000}

tenant=B:
    source_paid_orders = 1
    revenue_vnd        = 900000
    output_segments    = {ENTERPRISE: 900000}
```

After joins, deduplication, or aggregation, verify:

- **No foreign-tenant records:** every output matches the job's `tenantId` scope; if a job validly processes multiple tenants, each output group must be checked per tenant.
- **Per-tenant count/sum:** post-transform totals per tenant match authorized inputs after accounting for filtered, rejected, superseded, and unmatched records.
- **Uniqueness:** no duplicate keys per `(tenantId, businessId)` when the contract requires one record per key.
- **Lineage:** each output record or aggregate traces back to sources of the same tenant, snapshot, and rule version.
- **Publish gate:** if cross-tenant mixing is detected, block publishing of all affected outputs and raise an error for investigation; never patch around it by hiding the tenant column on bad output.

### 12.2. Failure Testing by Defense Layer

For database RLS, test using the actual runtime account (not superuser or bypassing owner):

1. Missing tenant context: queries return no rows under the policy; invalid inserts/updates are blocked.
2. Set Tenant A in transaction, query: only A is visible.
3. End transaction and reuse connection for Tenant B: old context is gone; setting B returns only B.
4. Attempt inserting a row with `tenant_id=B` while context is A: `WITH CHECK` must reject it.
5. Check views, stored procedures, reporting users, exports, and connection pools for unintended bypass paths.

Note: these steps only verify **policy configuration and application flow** for the chosen role. For a security boundary against clients able to run arbitrary SQL, design independent DB privileges rather than relying solely on the `app.tenant_id` session variable.

### 12.3. Concurrency and Distributed Testing

Run two concurrent jobs A and B with identical `orderId`, identical `customerId`, and different amounts. Vary completion order, worker count, chunk sizes, and retry timing; each tenant's result must remain **unchanged**. For multi-node systems, verify partition keys include the tenant, distributed cache consistency, and cluster-wide quotas.

Do not test only platform-wide total revenue because a two-tenant swap bug might leave the grand total unchanged. Compare counts, ID sets, and values per tenant, and verify actual caller access permissions.

## 13. Common Mistakes

1. **Trusting client-supplied `tenantId`:** A user can alter parameters to view other data. Always validate against verified identity and memberships.
2. **Checking permissions only in the UI:** APIs, batch workers, exports, or internal queries can be invoked directly.
3. **Joining solely on `customerId`:** Can match another tenant's user if IDs are reused; include tenant in the join key.
4. **Deduplicating solely on `orderId`:** Can drop valid records of another tenant; use a composite key.
5. **Grouping by `region` and forgetting tenant:** Can aggregate multiple companies' data into one bucket.
6. **Caching solely by business ID:** Risks returning another tenant's or role's response; cache scope must reflect permissions.
7. **Failing to reset transaction/session context on connection reuse:** Can cause Request B to execute under A's context.
8. **Running batch jobs as DB superuser:** Disables RLS policies; use a least-privilege runtime role.
9. **Relying on RLS GUCs when clients run arbitrary SQL:** Clients can change tenant settings if they can execute SQL; use a stronger trust boundary.
10. **Logging sensitive payloads on errors:** Leaks data into observability systems even when APIs are protected.
11. **Exporting CSVs and assuming the URL is secret enough:** Download permissions must be checked and URLs can leak or be shared.
12. **Verifying isolation only by cluster-wide counts:** Grand totals can look right while one tenant loses rows and another gains them.
13. **Ignoring retry/quarantine/DLQ paths:** Records in error queues still require access controls, retention, and tenant checks.
14. **Overusing multi-tenant accounts for every job:** Expands blast radius if any single processing step has a bug or is compromised.

## 14. Practice Exercises

**Exercise 1 — Protecting joins:** Create data for two tenants sharing `customerId=C01`. Run a `JOIN` on customer ID alone and record the extra rows and leaked values. Fix it with the `tenant_id` predicate and verify counts and sums per tenant.

**Exercise 2 — Stream API testing:** Run `TenantScopedPipelineExample`, add an order in Tenant B with the same `orderId=O-002` and a large amount. Verify Tenant A's result is unchanged in both sequential and parallel runs. Then test an actor lacking `report:read`.

**Exercise 3 — PostgreSQL RLS:** In a lab environment, create the schema, roles, and policies from Section 7. Test queries with missing context, context A/B, wrong-tenant inserts, and connection reuse across two transactions. Observe behavior when the role is table owner vs. when `FORCE ROW LEVEL SECURITY` is enabled.

**Exercise 4 — Permission-scoped caching:** Design a cache for `GET /reports/{reportId}` with two roles `REPORT_VIEWER` and `PII_VIEWER` in the same tenant. Describe cache keys, read-time checks, TTL, and invalidation upon permission revocation.

**Exercise 5 — Multi-tenant batch:** Given 1 million transactions from 50 tenants, run normalization, dedup, join, and daily aggregation. Choose partition keys, dedup keys, snapshots, per-tenant resource limits, and pre-publish verification policies. Explain how a worker is prevented from writing results to another tenant.

**Exercise 6 — Streaming and retries:** Events for A and B share the same `eventId` and `orderId` with different amounts. Design keyed state, windows, and tenant-scoped sink upserts. Verify retried events, late events, and job restarts never mix state.

**Exercise 7 — Audit and lineage:** Define an audit schema with `runId`, `actorId`, `tenantId`, `action`, `decision`, `sourceSnapshot`, `ruleVersion`, and processed record count. Specify which fields must be omitted from general logs, and design per-tenant count/sum reconciliation.

## Summary

**Tenant isolation** means preserving ownership boundaries across data keys, queries, joins, deduplication, grouping, outputs, caches, logs, and compute resources. **Authorization** adds who is allowed to read or modify that data, at what granularity, and for what purpose. In Java, enforce permissions from a trusted context and include the tenant in business keys; in SQL, use tenant predicates, composite foreign keys, least-privilege roles, and RLS where appropriate.

In **DATA_PROCESSING**, security must accompany normalization, filtering, aggregation, load throttling, recovery, and result verification. A pipeline is trustworthy only when it both computes accurate results **and proves that no other tenant's data or access leaks outside its authorized scope**.
