# Choosing Bulk Queries or JDBC When the Entity Lifecycle Is Unnecessary

Hibernate ORM provides many useful entity-centric behaviors: relationship mapping, persistence context, dirty checking, callbacks, cascades, optimistic locking, Bean Validation, and audit integration. Yet each behavior carries processing overhead. When a use case simply needs to update a set of rows under the same rule, or write a large volume of pre-normalized data, loading every entity into Java and mutating each object one by one creates a great deal of unnecessary work.

In those cases, **bulk HQL/JPQL or JDBC can be a better fit**, provided the business logic does not rely on entity lifecycle behaviors that those paths bypass.

For example, suppose a warehouse needs to deduct 5 units for a SKU. Rather than loading an Inventory entity, calling a domain method, and letting Hibernate dirty-check it, the database can perform the operation directly:

~~~sql
update inventory
set quantity = quantity - :amount
where tenant_id = :tenantId
  and sku = :sku
  and quantity >= :amount;
~~~

This avoids materializing entities and cuts round trips. In return, it does not invoke per-object domain methods, nor does it automatically fire per-entity callbacks, cascades, Bean Validation, or Envers events. If those behaviors are part of the business requirements, keep the managed-entity path or deliberately design an alternative mechanism.

This lesson belongs to the **Performance** chapter of the *Data Persistence Relational Access ORM Hibernate* module. It focuses on choosing between entity lifecycle, bulk HQL/JPQL, and JDBC; distinguishing set-based DML from JDBC batching; and managing the Persistence Context, versioning, transactions, tenant scope, error handling, and performance measurement. Examples use Hibernate ORM 6.x, Jakarta Persistence, and Spring JDBC.

## 1. Why Does the Entity Lifecycle Have Cost?

A managed entity is more than a Java object. Hibernate tracks its state in the Persistence Context and coordinates mechanisms to preserve mapping semantics.

General workflow when an application loads and modifies many entities:

~~~mermaid
flowchart TD
    A["SELECT entity rows"] --> B["Hydrate Java objects"]
    B --> C["Register in Persistence Context"]
    C --> D["Application changes entities"]
    D --> E["Dirty checking"]
    E --> F["Build entity actions"]
    F --> G["Callbacks / cascades / listeners"]
    G --> H["Generate SQL statements"]
    H --> I["JDBC execute / batching"]
    I --> J["Database commit"]
~~~

These steps are necessary when the application requires entity semantics, yet may be unnecessary when:

- Many rows are updated by the exact same expression.
- An imported dataset has already been validated and transformed in another pipeline.
- A staging table holds data prepared to merge into a target table.
- A report only needs projections or aggregates rather than an entity graph.
- A job deletes records according to a simple retention rule.
- A batch updates many records with individual values without needing per-entity domain methods.

### 1.1. Cost of Managed Entities

For N rows, the entity-by-entity path can incur:

- Materializing N entities plus accessed associations.
- Storing N snapshots/state entries in the Persistence Context.
- Dirty checking and action scheduling.
- N or more SQL statements.
- Per-entity callbacks, validation, and audit work.
- Growing L1 cache memory footprint.
- Longer-lived transactions and locks if batches grow too large.

Hibernate includes many optimizations and JDBC batching can cut round trips, yet the ORM still maintains per-entity semantics.

### 1.2. Cost Does Not Automatically Mean a Problem

Do not drop the entity lifecycle merely because a bulk query looks shorter. If each Order must enforce custom invariants, record an Envers revision, cascade association updates, or emit a domain event, those are part of the business requirement.

**Choose the write path by semantics first, then optimize within those semantics.**

## 2. Distinguishing Three Ways to Process Multiple Rows

The terms "batch" and "bulk" are often conflated. There are three primary approaches:

| Approach | Meaning | What does the database receive? |
| --- | --- | --- |
| Managed entity operations | Create/load entities, modify objects, and flush | ORM-generated DML driven by entity actions |
| Set-based bulk query | One JPQL/HQL/SQL mutation applied across a set of rows | One or a few SQL mutation statements |
| JDBC batching | Prepare a statement and execute it with multiple parameter sets | Multiple executions batched by the driver |

### 2.1. Set-Based UPDATE

For example, raising prices by 5% across every product in a category:

~~~sql
update products
set price = price * 1.05
where category_id = :categoryId;
~~~

The database applies the expression across matching rows without Java loading each `Product`.

### 2.2. JDBC Batch with Distinct Values

An import file may contain:

~~~text
Product 101 -> 12.50
Product 102 -> 15.00
Product 103 -> 11.75
...
~~~

You can prepare a single UPDATE:

~~~sql
update products
set price = ?
where tenant_id = ?
  and id = ?;
~~~

and execute it with multiple parameter sets. This is multiple executions of the same prepared statement grouped by the driver; it differs from a single set-based UPDATE applying one expression across all rows.

### 2.3. Hibernate JDBC Batching

Even when managed entities are needed, Hibernate can batch compatible SQL statements. Consider this optimization before discarding the entity lifecycle.

## 3. When Must You Keep the Managed Entity Lifecycle?

Choose entity operations when the use case depends on behavior attached to entities.

### 3.1. Domain Invariants via Domain Methods

~~~java
public class Inventory {

    private int available;

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive"
            );
        }

        if (available < quantity) {
            throw new InsufficientInventoryException();
        }

        available -= quantity;
    }
}
~~~

When reservation involves complex logic, the domain method guards invariants. A bulk SQL statement merely subtracting quantity does not run those extra business steps automatically.

You can push an invariant down to SQL when it can be expressed as an atomic condition. For example, `available >= :quantity` in an UPDATE prevents negative quantities, though it does not handle approvals, quotas, events, or authorization rules on its own.

### 3.2. Entity Callbacks and Listeners

`@PrePersist`, `@PreUpdate`, `@PostRemove`, or custom listeners may form part of expected behavior. Bulk DML does not invoke these callbacks for each affected entity the way the managed lifecycle does.

If a callback merely sets a timestamp, a DB default, trigger, or SQL expression can replace it. If it enforces invariants or emits audit events, you need an explicitly designed equivalent.

### 3.3. Cascades and Orphan Removal

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
~~~

When manipulating entities/associations via the JPA lifecycle, cascades and orphan removal generate child operations. Bulk-deleting parents is not equivalent to calling `entityManager.remove(order)` per parent; database FK cascades follow their own semantics.

### 3.4. Bean Validation and Envers

- Jakarta Bean Validation lifecycle checks entities on persist/update according to configured groups.
- Envers records history through the entity events it receives.
- Bulk HQL/JPQL and JDBC do not run these per-entity behaviors automatically.

If compliance requires per-entity revision history, do not switch to bulk DML and assume Envers still captures full records.

### 3.5. Optimistic Locking

Managed updates commonly use `@Version` to detect concurrent modifications. Bulk DML does not automatically perform per-entity optimistic version checks like the standard ORM path. When version checks are mandatory, design explicit version predicates/increments or stay on managed updates.

## 4. When Is Bulk HQL/JPQL a Good Choice?

Bulk queries fit when many rows change via a uniform set-based expression without per-entity lifecycle needs.

Examples:

- Expiring sessions by timestamp.
- Transitioning overdue invoice statuses.
- Scaling/incrementing numeric fields by a factor.
- Setting processing flags by predicate.
- Deleting records under a retention policy.
- Applying technical data fixes following a uniform rule.

### 4.1. Bulk UPDATE with JPQL

Suppose `Inventory` has `tenantId`, `sku`, and `quantity`:

~~~java
@Transactional
public int decrementStock(
        String tenantId,
        String sku,
        int amount
) {
    if (amount <= 0) {
        throw new IllegalArgumentException(
                "amount must be positive"
        );
    }

    int changed = entityManager.createQuery(
            """
            update Inventory i
            set i.quantity = i.quantity - :amount
            where i.tenantId = :tenantId
              and i.sku = :sku
              and i.quantity >= :amount
            """
        )
        .setParameter("amount", amount)
        .setParameter("tenantId", tenantId)
        .setParameter("sku", sku)
        .executeUpdate();

    if (changed != 1) {
        throw new InsufficientInventoryException();
    }

    return changed;
}
~~~

This example assumes each tenant has at most one `Inventory` row per SKU. If a SKU spans multiple locations, add location to the predicate or apply a business-appropriate aggregation. `tenantId` must come from a trusted context, never raw from the client.

### 4.2. Combining Check and Update in One Statement

A naive pattern SELECTs quantity, checks in Java, then UPDATEs. Between the two statements, another transaction can change quantity. Putting both `quantity >= :amount` and the subtraction inside one bulk UPDATE lets the database evaluate the condition against row state at execution time.

For multi-row or more intricate invariants, weigh transaction isolation, locking, and database constraints accordingly.

### 4.3. Affected Row Count Is Part of Business Logic

`executeUpdate()` returns the affected entity/row count per provider semantics:

- 1: one row matched and was updated.
- 0: no row matched—perhaps the SKU does not exist, does not belong to this tenant, or quantity is insufficient.
- Greater than 1: may reveal a broken uniqueness invariant if the design expects one row.

Do not return messages distinguishing "SKU exists under tenant beta" to a user in tenant alpha, as that leaks cross-tenant existence.

## 5. Bulk DELETE with JPQL

Example deleting expired tokens:

~~~java
@Transactional
public int deleteExpiredTokens(Instant now) {
    return entityManager.createQuery(
            """
            delete from ApiToken t
            where t.expiresAt < :now
            """
        )
        .setParameter("now", now)
        .executeUpdate();
}
~~~

This works well when rows can be removed directly by predicate without per-token callbacks or domain transitions.

### 5.1. Bulk Delete Does Not Trigger Entity Remove Lifecycle

Bulk delete does not load each `ApiToken` and invoke `entityManager.remove(token)`. Account for:

- `@PreRemove` and `@PostRemove`.
- Envers deletion revisions.
- JPA `CascadeType.REMOVE`.
- `orphanRemoval`.
- Application cleanup of files, messages, or caches.
- FK constraints and database cascades.
- Audit retention.

If deleting a token must revoke credentials in an external system or write an audit event, plain bulk DELETE falls short. Database cascades, triggers, or outbox patterns can help, given clear transaction semantics.

### 5.2. Retention Jobs

When data is expired, holds no live references, is audited elsewhere, and is guarded by DB constraints, bulk deletes save substantial round trips. Before deleting, clarify retention rules, backups, and recovery expectations.

## 6. HQL Bulk Mutations and `CriteriaUpdate`/`CriteriaDelete`

~~~java
int changed = entityManager.createQuery(
        """
        update Product p
        set p.status = :next
        where p.status = :previous
          and p.discontinuedAt < :cutoff
        """
    )
    .setParameter("next", ProductStatus.ARCHIVED)
    .setParameter("previous", ProductStatus.ACTIVE)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
~~~

The Criteria API fits dynamic predicates:

~~~java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaUpdate<Product> update =
        cb.createCriteriaUpdate(Product.class);

Root<Product> product = update.from(Product.class);

update.set("status", ProductStatus.ARCHIVED);
update.where(
    cb.equal(product.get("status"), ProductStatus.ACTIVE),
    cb.lessThan(product.get("discontinuedAt"), cutoff)
);

int changed = entityManager.createQuery(update).executeUpdate();
~~~

Criteria API provides typed query construction, yet **does not change lifecycle semantics**: it remains bulk DML, not a loop of managed entity updates.

### 6.1. Inheritance Mapping

An entity hierarchy may span multiple tables. A bulk mutation on an entity type may generate multiple SQL statements or provider-specific mutation strategies. Not every HQL bulk query turns into a single plain SQL UPDATE. Check the generated SQL and execution plan for your mapping and dialect.

### 6.2. JPQL vs. HQL Extensions

JPQL belongs to Jakarta Persistence; HQL adds Hibernate-specific syntax. Extensions such as `update versioned` are less portable than standard JPQL. Document provider dependencies and verify during Hibernate upgrades.

## 7. Persistence Context After Bulk DML

Bulk UPDATE/DELETE mutates the database directly and **does not automatically synchronize managed objects in the L1 cache**.

~~~java
@Transactional
public void staleStateExample(Long id) {
    Product product = entityManager.find(Product.class, id);
    BigDecimal oldPrice = product.getPrice();

    entityManager.createQuery(
            "update Product p set p.price = :price where p.id = :id"
        )
        .setParameter("price", new BigDecimal("150.00"))
        .setParameter("id", id)
        .executeUpdate();

    BigDecimal valueStillInMemory = product.getPrice();
    // May still be oldPrice.
}
~~~

The database holds 150, yet the Java object `product` may still hold the old price. Modifying and flushing that object later can overwrite the fresh value depending on update strategy.

### 7.1. Flush Before, Clear After

~~~java
@Transactional
public int bulkArchive(Instant cutoff) {
    entityManager.flush();

    int affected = entityManager.createQuery(
            """
            update Product p
            set p.status = :archived
            where p.discontinuedAt < :cutoff
            """
        )
        .setParameter("archived", ProductStatus.ARCHIVED)
        .setParameter("cutoff", cutoff)
        .executeUpdate();

    entityManager.clear();

    return affected;
}
~~~

- `flush()` writes pending managed changes before the bulk query.
- The bulk statement updates the database.
- `clear()` detaches all managed entities, avoiding stale snapshots.

`clear()` affects the entire Persistence Context, not only bulk-updated entities. Unflushed changes would be lost; flush deliberately and understand transaction boundaries.

### 7.2. Refreshing a Single Entity

~~~java
entityManager.refresh(product);
~~~

`refresh()` reloads that entity's state from the DB, though it overwrites unflushed local changes. When many objects are involved, clearing and reloading is easier to reason about.

### 7.3. Verify Results Using a Fresh Context

After a bulk operation, do not inspect a still-managed object to confirm DB state. Open a fresh `EntityManager` or clear/refresh appropriately. A test re-reading the same L1 instance can return stale values even though the database changed.

## 8. L2 Cache, Query Cache, and Application Cache

Hibernate includes cleanup/invalidation hooks for certain cache regions/query spaces on HQL/JPQL bulk mutations. Exact behavior varies with Hibernate version, mappings, and cache provider.

Native SQL gives Hibernate less metadata about affected tables. Certain APIs accept synchronization/query-space hints; without declaring affected spaces or explicitly evicting caches, cached entries can go stale.

Principles:

- L1 Persistence Context requires deliberate `flush`/`clear`/`refresh`.
- L2 entity cache and query cache must be verified against your provider/version.
- Native SQL needs declared affected spaces when supported or explicit region eviction.
- Application caches require separate invalidation.
- Never infer that "cache invalidated" means callbacks or Envers ran.

## 9. Bulk DML and Optimistic Locking

Managed updates commonly emit version predicates, conceptually like:

~~~sql
update products
set price = :price,
    version = :newVersion
where id = :id
  and version = :expectedVersion;
~~~

If the version no longer matches, the ORM detects an optimistic locking conflict.

Bulk JPQL/HQL does not automatically run this per-entity optimistic check. A multi-row UPDATE can skip concurrency protections the application expects.

### 9.1. When Version Protection Is Needed

Options include:

- Keep managed entity updates when per-entity version checks are required.
- Use Hibernate-specific `update versioned` where semantics and version mapping apply.
- Write native/JDBC SQL with `WHERE version = :expectedVersion` and atomically increment `version`.
- Join a staging table carrying expected versions into the mutation.
- Choose pessimistic locking or stricter isolation where required by business logic.

Single-row compare-and-swap example:

~~~sql
update products
set price = :newPrice,
    version = version + 1
where tenant_id = :tenantId
  and id = :id
  and version = :expectedVersion;
~~~

An affected count of 0 means the version mismatched or the row does not exist within scope. For multi-row batches, retain expected versions per ID and handle unmatched rows explicitly.

Never assume every JPQL provider handles updating `@Version` attributes identically; follow Jakarta Persistence and your Hibernate version's extensions.

## 10. When to Use JDBC?

JDBC fits when a use case requires:

- DB-specific SQL poorly expressed in JPQL.
- CTEs, window functions, upserts/merges, or `RETURNING` clauses.
- Temporary/staging tables.
- Array parameters or table-valued parameters.
- Vendor bulk-copy/import utilities.
- `PreparedStatement` batching across varied parameter sets.
- Fine-grained control over fetch size, streaming, or row mapping.
- Hand-tuned SQL plans backed by measurements.

JDBC provides no automatic dirty checking, entity callbacks, cascades, Envers, or JPA validation. The application directly owns SQL, mapping, constraints, transactions, and cache synchronization.

### 10.1. `JdbcTemplate` Batch UPDATE

Suppose an import file supplies distinct prices:

~~~java
public record PriceChange(
        String tenantId,
        Long productId,
        BigDecimal newPrice
) {}
~~~

Spring JDBC example:

~~~java
@Transactional
public int[] applyPriceChanges(List<PriceChange> changes) {
    String sql = """
        update products
        set price = ?
        where tenant_id = ?
          and id = ?
        """;

    return jdbcTemplate.batchUpdate(
        sql,
        new BatchPreparedStatementSetter() {
            @Override
            public void setValues(
                    PreparedStatement ps,
                    int index
            ) throws SQLException {
                PriceChange change = changes.get(index);
                ps.setBigDecimal(1, change.newPrice());
                ps.setString(2, change.tenantId());
                ps.setLong(3, change.productId());
            }

            @Override
            public int getBatchSize() {
                return changes.size();
            }
        }
    );
}
~~~

This requires matching Spring/JDBC imports and input validation. `tenantId` must come from or be verified against a trusted context—never allow an import file or client to dictate arbitrary tenants.

### 10.2. Set-Based SQL or JDBC Batch?

| Workload shape | Option to consider |
| --- | --- |
| Uniform transformation across predicate-matched rows | Set-based bulk UPDATE |
| Distinct parameter values per row | JDBC batch |
| Distinct per-entity domain/lifecycle logic | Managed entities + Hibernate batching |
| Massive datasets from files/streams | JDBC batch or vendor bulk loader |
| DBMS-specific complex SQL | Native SQL / JDBC |
| Read-only reports needing a few columns | DTO projection or JDBC row mapping |

### 10.3. `PreparedStatement` and Parameter Binding

~~~java
String sql =
    "update products set price = ? where id = ?";

PreparedStatement ps = connection.prepareStatement(sql);
ps.setBigDecimal(1, newPrice);
ps.setLong(2, productId);
~~~

Bind parameters prevent SQL injection on values and allow driver/database reuse of prepared statements. Table/column names or sort directions cannot be bound like ordinary values; when dynamic selection is unavoidable, enforce strict identifier whitelists.

## 11. JDBC Batching Does Not Automatically Guarantee Every Row Succeeded

`executeBatch()` or Spring `batchUpdate` can return varying update counts depending on the driver:

- Exact updated row count.
- `Statement.SUCCESS_NO_INFO` when the driver does not report per-item counts.
- `Statement.EXECUTE_FAILED` for failed commands when drivers report itemized outcomes.
- `BatchUpdateException` carrying counts for preceding commands per driver rules.

Do not assume every JDBC driver stops or continues a batch identically. When one statement fails, transaction/DB state depends on DBMS, driver, and transaction configuration.

### 11.1. Checking Affected Counts

When every Product ID must update exactly one row, inspect counts whenever the driver provides exact figures. Some drivers return `SUCCESS_NO_INFO`, preventing per-row verification from counts alone and requiring reconciliation queries or SQL returning affected rows.

A count of 0 means the row may be missing, belong to another tenant, or have mismatched version. Never expose the existence of another tenant's data in error responses.

### 11.2. Never Swallow `BatchUpdateException`

Never catch the exception and commit as if all rows succeeded. Define batch atomicity, rollback boundaries, and retry policies explicitly. Never blindly retry an entire batch inside an already-failed transaction.

## 12. Splitting Batches into Chunks

Overly large lists inflate memory, driver buffers, and transaction lifetimes. Cap records per chunk:

~~~java
@Transactional
public void importInChunks(List<PriceChange> changes) {
    int chunkSize = 500;

    for (int start = 0; start < changes.size(); start += chunkSize) {
        int end = Math.min(start + chunkSize, changes.size());

        List<PriceChange> chunk =
                changes.subList(start, end);

        applyPriceChanges(chunk);
    }
}
~~~

When the outer method is called through a Spring proxy with no nested transaction boundaries, this still runs inside **one single transaction**. It splits the JDBC batch without committing per chunk.

### 12.1. One Transaction vs. One Transaction Per Chunk

**One transaction spanning the whole job:**

- All-or-nothing DB atomicity when supported.
- Can hold locks and transaction logs for a long time.
- Rollbacks can be expensive.
- Retries typically re-run the whole job or rely on external checkpoints.

**One transaction per chunk:**

- Shorter duration and lower per-transaction resource usage.
- Can resume from the last committed chunk.
- Loses whole-job atomicity; earlier chunks stay committed if a later chunk fails.
- Requires idempotency and checkpointing for safe retries.

Never switch to chunk-level commits if business requirements demand all-or-nothing updates.

### 12.2. Idempotency

An import may be retried after a timeout. Use an import ID / operation ID and appropriate unique constraints to detect already-processed records. Never rely solely on file line offsets, as line ordering might change on retry.

## 13. Hibernate JDBC Batching When Lifecycle Remains Necessary

If callbacks, cascades, Envers, or domain methods are still needed, evaluate Hibernate batching before rewriting in raw JDBC.

~~~java
@Transactional
public void updateProducts(List<ProductInput> inputs) {
    int batchSize = 50;
    int count = 0;

    for (ProductInput input : inputs) {
        Product product = entityManager.find(
                Product.class,
                input.id()
        );

        product.changePrice(input.newPrice());

        if (++count % batchSize == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
~~~

This example assumes each entity belongs to the active tenant and exposes the domain method. After `clear()`, entities become detached; later batches load fresh instances cleanly.

Illustrative settings:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_updates=true
hibernate.order_inserts=true
~~~

In Spring Boot, pass Hibernate settings via `spring.jpa.properties.*` per project conventions.

### 13.1. Batch Size Has No Universal Magic Number

Optimal batch size depends on database, JDBC driver, column count, statement shape, network latency, lock contention, transaction logs, heap, ID generation, and driver batching support.

Start modestly, then measure throughput, heap/GC, transaction duration, lock waits, and batch executions. Never crank batch size into the thousands solely from a fast local microbenchmark.

### 13.2. `IDENTITY` Generation Can Limit Insert Batching

Under `IDENTITY` ID generation in certain Hibernate setups, the ORM must run `INSERT` immediately to obtain generated IDs, which can disable normal insert batching. Sequence-based identifiers are generally batch-friendlier, subject to DBMS and schema support. Never change ID strategies without weighing migrations, portability, and semantics.

## 14. Reading Many Rows: Use Projections When Entities Are Unneeded

A report needing only `id`, `status`, and `totalAmount` does not need to hydrate full `Order` graphs.

~~~java
public record OrderRow(
        Long id,
        OrderStatus status,
        BigDecimal totalAmount
) {}
~~~

~~~java
List<OrderRow> rows = entityManager.createQuery(
        """
        select new com.example.reporting.OrderRow(
            o.id, o.status, o.totalAmount
        )
        from Order o
        where o.tenantId = :tenantId
        order by o.id
        """,
        OrderRow.class
    )
    .setParameter("tenantId", tenantId)
    .getResultList();
~~~

Projections cut entity hydration and dirty checking on read-only paths. For large results, weigh keyset pagination, streaming/scrolling, JDBC fetch size, and connection lifetimes.

### 14.1. Avoid Returning Entities as DTOs Outside Transactions

Entities carry lazy associations and persistence-context semantics. Serializing entities post-transaction triggers lazy loading errors or N+1 queries. DTO projections cleanly separate read models from entity lifecycles.

## 15. JDBC Streaming for Large Datasets

Spring JDBC row-by-row processing example:

~~~java
jdbcTemplate.query(
    connection -> {
        PreparedStatement ps = connection.prepareStatement(
            """
            select id, order_code, total_amount
            from orders
            where tenant_id = ?
            order by id
            """
        );
        ps.setString(1, tenantId);
        ps.setFetchSize(500);
        return ps;
    },
    rs -> {
        while (rs.next()) {
            long id = rs.getLong("id");
            String code = rs.getString("order_code");
            BigDecimal amount = rs.getBigDecimal("total_amount");

            exportRow(id, code, amount);
        }
    }
);
~~~

`exportRow` stands in for output logic. Avoid making slow network calls while holding a `ResultSet`/connection open; buffer in chunks and process outside long-lived DB cursors where appropriate.

### 15.1. Fetch Size Is a Driver-Dependent Hint

`setFetchSize` does not guarantee identical streaming across drivers. PostgreSQL JDBC, MySQL Connector/J, Oracle JDBC, and SQL Server drivers impose specific cursor, transaction, and URL/connection requirements. Some drivers buffer full results unless server-side cursors are enabled.

Profile heap and confirm behavior with exact production driver versions.

### 15.2. Keyset Pagination

On large tables, deep `OFFSET` forces the DB to scan/skip rows. Keyset pagination:

~~~sql
select id, order_code
from orders
where tenant_id = :tenantId
  and id > :lastSeenId
order by id
fetch first :pageSize rows only;
~~~

Exact limit/fetch syntax depends on the DBMS. Ensure deterministic ordering with unique tie-breakers across multi-column sorts. When concurrent writes happen, define export snapshot/consistency semantics explicitly.

## 16. When to Choose Native SQL/JDBC Over Bulk JPQL?

Pick native SQL/JDBC when needing complex CTEs, window functions, upserts/merges, `RETURNING` clauses, temp/staging tables, array parameters, table-valued parameters, vendor bulk-copy loaders, or DBMS-specific locking clauses.

JPQL is generally more portable. Native SQL couples to dialects, physical table/column names, generated columns, sequences, and database behavior. Multi-DBMS products may require separate repository implementations, controlled SQL templates, database-specific migrations, and per-DB integration suites.

**JDBC is not automatically faster than Hibernate in all scenarios.** JDBC code can still suffer from N+1, over-reading rows, missing indexes, lock contention, or oversized buffers. JDBC buys direct control and avoids unneeded entity lifecycle work—not a speed guarantee.

## 17. Coordinating Transactions Between JPA and `JdbcTemplate`

A service can combine JPA and JDBC:

~~~java
@Service
public class ImportService {

    private final EntityManager entityManager;
    private final JdbcTemplate jdbcTemplate;

    @Transactional
    public void importAndFinalize(Long batchId) {
        Order order = createOrder();
        entityManager.persist(order);
        entityManager.flush();

        jdbcTemplate.update(
            "update import_batches set status = ? where id = ?",
            "DONE",
            batchId
        );
    }
}
~~~

To join the same transaction, both paths generally need the same underlying `DataSource`, a coordinating transaction manager, and `JdbcTemplate` acquiring connections through Spring's transaction-aware mechanism.

Never open standalone connections via `DriverManager.getConnection()` expecting them to join JPA transactions. Across multiple DataSources/transaction managers, design coordination explicitly; a single `@Transactional` does not make separate databases commit atomically.

### 17.1. Flush Before JDBC Reads JPA Writes

If JPA persists an `Order` without flushing, a JDBC query may not see that `INSERT` yet. Flushing pushes pending SQL into the active transaction:

~~~java
entityManager.persist(order);
entityManager.flush();

Long count = jdbcTemplate.queryForObject(
    "select count(*) from orders where id = ?",
    Long.class,
    order.getId()
);
~~~

Flushing does not commit. Provided JDBC and JPA share the same transaction, JDBC observes flushed writes under that transaction's semantics.

### 17.2. JDBC UPDATEs Can Leave Managed Entities Stale

If JDBC modifies a row currently managed by `EntityManager`, the in-memory Java object retains stale state. Clear/refresh appropriately or avoid mixing write paths against the same entities inside one Persistence Context.

## 18. Tenant Scope and Authorization Remain Mandatory

Bulk queries and JDBC are never exempt from tenant checks just because they run faster.

In a shared-table architecture:

~~~java
String tenantId =
        tenantContext.requireAuthorizedTenantId();

int changed = jdbcTemplate.update(
    """
    update inventory
    set quantity = quantity - ?
    where tenant_id = ?
      and sku = ?
      and quantity >= ?
    """,
    amount,
    tenantId,
    sku,
    amount
);
~~~

`tenantId` must originate from a trusted server context. With schema/database-per-tenant, route JDBC connections properly and reset connection/session state in pools. Under DB RLS, ensure the app role cannot bypass policies and bind tenant context on the connection running the statement.

Joins, subqueries, aggregates, exports, and cache keys must enforce identical tenant boundaries. An outer query filtering tenant while an inner subquery sums across all tenants still leaks data.

## 19. Behaviors to Preserve When Bypassing Entity Lifecycle

Before replacing a managed entity loop with bulk/JDBC, inventory required behaviors:

| Behavior | Managed entities | Bulk HQL/JPQL | JDBC |
| --- | --- | --- | --- |
| Dirty checking | Yes | Not per entity | No |
| Entity callbacks | Lifecycle-driven | Not per affected entity | No |
| JPA cascades / orphan removal | Mapping/lifecycle-driven | Not like entity ops | No |
| Bean Validation lifecycle | JPA-integrated | No per-entity validation | No |
| Envers per-entity audit | Audited event-driven | Not automatic | Not automatic |
| `@Version` optimistic checks | ORM update-driven | Not automatic like managed path | Must design explicitly |
| DB constraints | Yes | Yes | Yes |
| DB transaction | Yes | Yes | Yes if configured properly |
| SQL portability | ORM/dialect mapping | Standard-portable JPQL | SQL/driver-dependent |

### 19.1. Shifting Invariants to the Database or Operation Boundary

If a bulk path must maintain correctness:

- Enforce `NOT NULL`, `UNIQUE`, FK, and `CHECK` constraints where applicable.
- Write audit/outbox entries explicitly in the same transaction.
- Use triggers when all writers must be observed.
- Add explicit version predicates/increments.
- Validate inputs prior to batching.
- Check row counts and postconditions.
- Invoke domain services at the operation boundary rather than assuming per-entity callbacks ran.
- Avoid custom validators querying the DB row-by-row (causing N+1).

### 19.2. Domain Events Do Not Emit Automatically from Bulk SQL

If `@PostUpdate` currently emits domain events, bulk queries bypass the listener. You can write operation-level events into an outbox. However, an "archived 50,000 rows" event does not equal 50,000 per-entity state revisions if consumers expect entity-level payloads. Match the consumer contract.

## 20. Choosing a Strategy by Workload

| Workload | Usually sensible option | Why |
| --- | --- | --- |
| One entity with complex domain transitions | Managed entity | Needs invariants, callbacks, or locking |
| Many entities, distinct per-entity logic | Managed + Hibernate batching | Keeps lifecycle while reducing round trips |
| Many rows undergoing identical expression | Bulk HQL/JPQL or native set-based SQL | Database processes the set directly |
| Same statement, distinct values per row | JDBC batch | Driver batches parameter sets |
| Millions of rows from CSV | JDBC batch / vendor loader | Entity graph unnecessary |
| Complex SQL data migration | Native SQL / JDBC | Needs CTEs/temp tables/DB features |
| Few-column report | DTO projection / JDBC | Avoids entity hydration |
| Requires per-entity Envers/cascades | Managed entity path | Behavior tied to entity events |
| Needs bulk speed plus full auditing | Bulk + transactional audit strategy | Must record audit explicitly |
| Needs cross-DBMS portability | JPQL/ORM first | Reduces dialect coupling |

### 20.1. Decision Tree

~~~mermaid
flowchart TD
    A["Need to process many rows"] --> B{"Does each entity have distinct domain/lifecycle behavior?"}
    B -- Yes --> C["Managed entities"]
    C --> D{"Are round trips or memory the bottleneck?"}
    D -- Yes --> E["Hibernate JDBC batching + flush/clear"]
    D -- No --> F["Keep standard ORM path"]
    B -- No --> G{"Same transformation across the entire set?"}
    G -- Yes --> H["Set-based HQL/JPQL"]
    G -- No --> I{"Same SQL with distinct values per row?"}
    I -- Yes --> J["JDBC PreparedStatement batch"]
    I -- No --> K["Native SQL / staging / DB bulk loader"]
    H --> L["Verify tenant, version, L1, audit, and constraints"]
    J --> M["Verify transaction, row counts, idempotency"]
    K --> M
~~~

## 21. Measure Performance Before Switching

A useful benchmark captures:

- Actual rows processed.
- SQL statement and round-trip counts.
- Total transaction duration.
- DB execution time vs. application processing time.
- Heap/GC and Persistence Context size.
- Batch sizes and batch executions.
- Lock waits / deadlocks.
- Index usage and execution plans.
- Audit/validation overhead if lifecycle must remain.
- Error rates, retry rates, and rollback costs.

### 21.1. Compare Against the Same Correctness Contract

If the ORM path runs Bean Validation, Envers, and cascades while the JDBC path skips them all, the two paths no longer execute the same contract. Benchmarking speed without declaring dropped behavior is misleading.

Either compare semantically equivalent paths or explicitly list dropped behaviors and prove the use case does not need them.

### 21.2. Use a Production-Like Database

Indexes, statistics, cardinality, locks, network latency, and driver behavior alter results. In-memory H2 poorly represents PostgreSQL, Oracle, or SQL Server whenever workloads rely on dialect or JDBC driver behavior.

## 22. Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Fast bulk update yet managed entities hold stale values | L1 is not synchronized per object | Deliberate flush/clear/refresh |
| Bulk delete skips callbacks | Bypasses entity remove lifecycle | Managed path or dedicated DB/audit logic |
| Envers missing revisions | Bulk/JDBC bypassed entity events | Managed updates or alternate audit strategy |
| Negative inventory under concurrency | Check and update split into two queries | Combine predicate and mutation in one statement |
| Partially applied batch | Driver counts/error semantics or wrong tx boundary | Check counts; rollback/retry per contract |
| JDBC fails to roll back with JPA | Mismatched DataSource / tx manager | Shared tx-aware DataSource or coordination |
| Import exhausts memory | Loading all records/entities into heap | Chunking, streaming, flush/clear |
| UPDATE hits wrong tenant | Missing tenant predicate / DB policy | Trusted scope, RLS, and tests |
| Missed version conflicts | Bulk bypassed optimistic checks | Explicit version predicate or managed update |
| Report triggers N+1 | Loading entities then lazy-loading children | Projections, joins, or aggregates |
| `clear` drops pending edits | Calling `clear` before `flush` | Always flush before clear per tx contract |
| Native SQL leaves caches stale | ORM unaware of touched tables | Space sync / eviction and integration tests |
| Retries create duplicates | Missing idempotency | Operation ID / unique key / checkpoints |
| Bulk DML persists invalid state | Missing DB constraints | Enforce `UNIQUE`/`FK`/`CHECK` |
| JDBC batch sees no speedup | Driver/config/SQL shape disables batching | Measure actual execution; check vendor loader |

## 23. Safe Implementation Workflow

1. **Identify business invariants.** What must hold before and after the operation?
2. **Inventory active lifecycle behaviors.** Callbacks, validation, cascades, Envers, versioning, domain events.
3. **Classify the workload.** Uniform set mutation, varied parameter sets, read-only projection, or migration.
4. **Pick the fitting path.** Managed, set-based bulk, JDBC batch, or native bulk loader.
5. **Preserve tenant scope and authorization.** Every SELECT/UPDATE/DELETE/JOIN/subquery must respect boundaries.
6. **Design transaction boundaries.** All-or-nothing vs. chunk-level commits.
7. **Handle the Persistence Context.** Flush pending state; clear/refresh post-bulk.
8. **Protect concurrency.** Version predicates, locks, isolation, or atomic conditions.
9. **Enforce data integrity.** DB constraints and postcondition assertions.
10. **Compensate audit/domain events if required.** Record in-transaction or via outbox.
11. **Design retry/idempotency.** Can failed batches safely re-run?
12. **Check caches.** Could L1/L2/query/app caches go stale?
13. **Measure on the real DBMS/driver.** SQL, latency, memory, and lock contention.
14. **Write integration tests.** DB state, affected counts, rollbacks, and tenant boundaries.
15. **Monitor post-release.** Metrics, error rates, transaction duration, and batch lag.

## 24. Practice Exercises

### Exercise 1 — Managed or Bulk?

A job updates the status of 100,000 expired `ApiToken` rows. The entity holds only status and `expiresAt`, with no callbacks, auditing, or cascades. When is a JPQL bulk UPDATE/DELETE preferable to loading 100,000 entities?

### Exercise 2 — Inventory Atomicity

Why does SELECTing quantity, checking in Java, and then running UPDATE create a race condition? Write a single UPDATE incorporating a sufficient-quantity check.

### Exercise 3 — Stale Persistence Context

You load a `Product` into `EntityManager`, then run a bulk price UPDATE. What might reading the managed object return? Design an appropriate `flush`/`clear`/`refresh` flow.

### Exercise 4 — Bypassed Lifecycle

An entity has `@PreUpdate` setting an audit timestamp and Envers `@Audited`. A developer switches to HQL bulk UPDATE. Which behaviors are no longer guaranteed? Propose fixes if bulk execution is mandatory.

### Exercise 5 — JDBC Batch vs. Set-Based SQL

You import 50,000 products, each with a distinct price. Compare `PreparedStatement` batching, set-based SQL via a staging table, and managed entities plus Hibernate batching.

### Exercise 6 — Versioning

A JPQL bulk update modifies `@Version`-annotated entities. Why is optimistic locking not applied automatically as in managed updates? Describe an expected-version predicate in JDBC.

### Exercise 7 — `BatchUpdateException`

A driver throws `BatchUpdateException` mid-batch. What information might the update counts hold? Why must you never swallow the exception and continue committing?

### Exercise 8 — Chunked Transactions

A job processes one million rows in chunks of 500. Compare one large transaction against one transaction per chunk in terms of atomicity, locks, retries, and checkpoints.

### Exercise 9 — JPA and `JdbcTemplate`

A `@Transactional` method persists an `Order` via `EntityManager` and then queries `count(*)` via `JdbcTemplate`. When does JDBC see the new row? What is required for both to share one transaction?

### Exercise 10 — Tenant Scope

A JDBC batch UPDATE uses `WHERE id = ?` without `tenant_id` in a shared-table schema. What is the risk? Fix the SQL and identify the source of tenant identity.

### Exercise 11 — Cache

Bulk native SQL updates `Product` while the application cache still returns the old price. Why does Hibernate not necessarily know which caches to evict? Design invalidation.

### Exercise 12 — Benchmarking

Design a fair benchmark comparing managed entities + batching against bulk JPQL. List metrics and semantics that must match or be explicitly declared as dropped.

### Exercise 13 — Idempotency

A batch import times out after DB commit before the client receives the response. On retry, how do you prevent double-applying the same operation?

### Exercise 14 — Read Projections

A report needs only `id`, `status`, and `totalAmount`. Why can a DTO projection outperform loading an entity graph? When is JDBC streaming appropriate?

### Exercise 15 — Database Constraints

Bulk UPDATE can bypass Bean Validation. Which invariants belong in the DB via `NOT NULL`/`UNIQUE`/FK/`CHECK`? What are the limits of each?

**Hints:** (1) when lifecycle is unnecessary; (2) combine predicate and mutation; (3) L1 becomes stale; (4) callbacks/Envers do not fire automatically; (5) distinguish per-row values, lifecycle, and staging; (6) explicit version compare; (7) update counts are driver-dependent; (8) whole-job atomicity vs. checkpoints; (9) shared DataSource/tx manager and flush; (10) cross-tenant mutation risk; (11) native SQL space synchronization/eviction; (12) identical correctness contract; (13) operation ID / unique key; (14) avoids entity hydration; (15) DB constraints guard every writer yet cannot express all business rules.

## 25. References

- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): flushing, batching, persistence context, stateless operations, and JDBC integration.
- [Hibernate ORM 6.6 HQL Reference](https://docs.hibernate.org/orm/6.6/querylanguage/html_single/Hibernate_Query_Language.html): bulk UPDATE/DELETE and HQL mutation queries.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): JPQL bulk update/delete, persistence context, and optimistic locking semantics.
- [Spring Data JPA Reference — Modifying Queries](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html): `@Modifying`, `flushAutomatically`, and `clearAutomatically`.
- [Spring Framework Reference — JDBC](https://docs.spring.io/spring-framework/reference/data-access/jdbc.html): `JdbcTemplate`, prepared statements, and batch operations.
- [Java JDBC API — PreparedStatement](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding and batch execution.
- [Java JDBC API — BatchUpdateException](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/BatchUpdateException.html): update counts when a batch fails.

**Conclusion:** Choose bulk HQL/JPQL or JDBC when an operation can be expressed accurately as set-based SQL or batch statements and **per-entity lifecycle behavior is unnecessary**. When domain methods, callbacks, cascades, Bean Validation, Envers, or per-entity optimistic locking are required, keep managed operations and optimize with Hibernate JDBC batching, pagination, and `flush`/`clear`. Bulk DML excels at uniform transformations; JDBC batching fits per-row distinct parameters; native SQL/JDBC excels when DB-specific features or direct control are needed. Whichever path you choose, protect tenant scope, database constraints, transaction atomicity, cache consistency, error handling, and idempotency—and measure against the real database and driver before committing to an optimization.
