# Module Boundaries Do Not Replace Database Boundaries

Spring Modulith helps divide a Spring Boot application into modules with clear boundaries at the package, API, and source-code dependency levels. However, a module boundary does not automatically create a database boundary. Modules in a modular monolith typically still run in the same process, share a single database, use the same connection credentials, and can participate in the same transaction. Therefore, good package organization alone is not enough to guarantee that one module's data is isolated from another module.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, you need to separate two questions: which module is allowed to call another module's API, and which component is allowed to read or write data in the database. `ApplicationModules.verify()` supports checking architectural dependencies in source code. Database permissions, table ownership, schemas, transactions, and migrations must be designed and enforced using appropriate data-layer mechanisms.

## 1. Module boundaries and database boundaries solve two different problems

Suppose an e-commerce application has the modules `orders`, `inventory`, and `customers`:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── InventoryOperations.java
│   └── internal
│       └── InventoryRepository.java
└── customers
    ├── CustomerManagement.java
    └── internal
        └── CustomerRepository.java
```

Spring Modulith can model these business packages as application modules and check dependencies between them. For instance, `orders` is allowed to call `inventory`'s public API but must not directly reference `inventory`'s internal package.

At the database tier, all three modules may still share a single database:

```text
                         shop_db
                 ┌─────────────────────┐
                 │ orders               │
                 │ inventory            │
                 │ customers            │
                 └─────────────────────┘
                    ▲       ▲       ▲
                    │       │       │
                  orders inventory customers
                  module  module   module
```

Placing tables in the same database does not erase module boundaries at the source-code level. Conversely, splitting packages into multiple modules does not automatically create separate schemas, separate database users, or separate access privileges.

| Boundary | What it controls | Typical mechanisms |
|---|---|---|
| Application module | Which module may depend on which package/API | Package structure, `NamedInterface`, `allowedDependencies`, `ApplicationModules.verify()` |
| Data ownership | Which module is responsible for which data and write rules | Table ownership conventions, internal repositories, business APIs, migration workflows |
| Database access | Which account or app may read/write which schema, table, or column | Database users, roles, grants, schemas, and database-level permissions |
| Transaction boundary | Which data changes must commit or roll back together | Transaction manager, `@Transactional`, use-case design, and consistency mechanisms |

These boundaries are related but do not replace one another. A dependency can be valid under package architecture while still violating data ownership if it executes SQL directly against a table owned by another module.

## 2. Why don't package boundaries isolate data?

Suppose `inventory` owns the `inventory_stock` table. Its repository sits in an internal package:

```java
package com.acme.shop.inventory.internal;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class InventoryRepository {

    private final JdbcTemplate jdbc;

    InventoryRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    int availableQuantity(String sku) {
        return jdbc.queryForObject(
            "select available_quantity from inventory_stock where sku = ?",
            Integer.class,
            sku
        );
    }
}
```

If `orders` directly references this class, Spring Modulith can detect a dependency on an internal package. But if `orders` has access to the same `DataSource`, it can still write its own SQL:

```java
package com.acme.shop.orders;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class OrderStockLookup {

    private final JdbcTemplate jdbc;

    OrderStockLookup(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Integer availableQuantity(String sku) {
        return jdbc.queryForObject(
            "select available_quantity from inventory_stock where sku = ?",
            Integer.class,
            sku
        );
    }
}
```

In the second example, `orders` does not import any class from `inventory.internal`. Package dependency checks cannot see the intent to access a table hidden inside a SQL string. If the shared database account has read permission on `inventory_stock`, the query can still run. This shows that source-code boundaries and data permissions are two independent layers of control.

The problem goes beyond read queries. Another module could directly update or delete data, bypassing business rules, validation, auditing, events, and invariants that the data-owning module must uphold.

## 3. Defining data ownership for each module

Each module should have clear responsibility over a set of data and the rules for modifying that data. For example:

| Owning module | Example owned data | Responsibilities |
|---|---|---|
| `orders` | `orders`, `order_items`, `order_status_history` | Create orders, transition states, calculate order totals |
| `inventory` | `inventory_stock`, `stock_reservations` | Track quantities, reserve stock, release stock |
| `customers` | `customers`, `customer_addresses` | Manage customer profiles and addresses |

Data ownership means the owning module defines business rules and is responsible for those data write operations. Other modules should request actions through public APIs or event notifications rather than modifying the owner's tables directly.

For example, when placing an order, `orders` can ask `inventory` to reserve stock:

```java
package com.acme.shop.inventory;

public interface InventoryOperations {

    ReservationResult reserve(String orderId, String sku, int quantity);
}
```

The internal implementation inside `inventory` is responsible for updating `inventory_stock` and `stock_reservations`, checking remaining quantities, and applying reservation rules. `orders` receives a business outcome without needing to know table names or SQL statements.

A helpful rule is: a module can store an ID referencing an entity belonging to another module, but should not treat knowing that ID as ownership or permission to mutate the source data. For example, `orders` can store `customerId` and `sku`; customer details and inventory stock remain managed by their respective modules.

## 4. Using APIs and events to communicate across data boundaries

### Public APIs for requests needing an outcome

When the calling module needs an outcome to decide the next step, use a public API. For example, a stock reservation operation needs to know whether it succeeded:

```java
ReservationResult result = inventoryOperations.reserve(
    orderId,
    sku,
    quantity
);

if (!result.isAccepted()) {
    throw new OrderCannotBePlacedException(result.reason());
}
```

The `inventory` module performs its own data changes and returns the outcome via the contract. The API should describe business actions or queries rather than exposing repositories, persistence entities, or table structures.

### Events for independent downstream handlers

When something has occurred and other modules need to react, you can publish a business event. For example, after an order is confirmed, the `orders` module publishes `OrderConfirmed`; `inventory` or a notification module can handle it according to their own responsibilities.

```java
public record OrderConfirmed(String orderId) {}
```

With asynchronous event processing, you need to design error handling, retries, deduplication, and tracking of incomplete events. If you need to ensure an event is recorded in the same transaction as the source data, consider transaction-bound event publishing or a transactional outbox suited to your deployment requirements.

Do not turn an operation requiring an immediate result into an event solely to avoid table access. Choose communication style based on business semantics and consistency requirements.

## 5. A single shared database can still have clear ownership

A modular monolith often starts with a single shared database to simplify deployment and transactions. Sharing a database does not require every module to freely read/write every table.

You can partition ownership by schema:

```text
shop_db
├── orders_schema
│   ├── orders
│   └── order_items
├── inventory_schema
│   ├── inventory_stock
│   └── stock_reservations
└── customers_schema
    ├── customers
    └── customer_addresses
```

Or use module-based table naming conventions if the database does not use separate schemas. What matters is that ownership is explicitly documented and all write paths go through the owning module.

Separate schemas make organization and permission management more convenient, but on their own they are not security isolation. If all modules use the same database user with `SELECT`, `INSERT`, `UPDATE`, and `DELETE` privileges on every schema, code can still cross-access tables. For the database to actually deny access, you must configure roles/grants or equivalent database permissions.

Conceptual example with PostgreSQL:

```sql
CREATE ROLE orders_app LOGIN;
CREATE ROLE inventory_owner LOGIN;

GRANT USAGE ON SCHEMA orders_schema TO orders_app;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON ALL TABLES IN SCHEMA orders_schema TO orders_app;

REVOKE ALL ON SCHEMA inventory_schema FROM orders_app;
```

This merely illustrates the principle of least privilege. Real-world configurations must also consider default privileges for future objects, sequence/function/view permissions, migration owners, and how the application provisions credentials. If the entire modular monolith uses a single datasource and a single shared database role, the database cannot distinguish requests coming from the `orders` module vs. `inventory` based solely on Java packages.

## 6. Schemas, databases, and isolation levels

There are multiple levels of data organization. Each level carries different benefits and costs:

| Organization style | Benefits | Costs or limitations |
|---|---|---|
| Shared database, shared schema | Simple, easy joins and transactions, minimal setup | Ownership relies primarily on conventions and tests; permissions are often broad if sharing credentials |
| Shared database, schema per module | Clear table partitioning, convenient for granting permissions and managing per-schema migrations | Still shares infrastructure; joins, transactions, and permissions can still create cross-schema coupling |
| Separate database per module | Stronger data and permission isolation, enables independent lifecycle management | Operations, backups, monitoring, migrations, communication, and distributed consistency are more complex |

You do not need a separate database for every application module just to call an architecture modular. Module boundaries can be enforced at the package and data ownership levels while still sharing a single database. Only split databases when requirements for security, scaling, ownership, data lifecycle, or independent deployment are large enough to justify operational overhead.

## 7. Transactions are not synonymous with module boundaries

Modules in the same application can use the same transaction manager and participate in a single database transaction. That can be useful when a use case requires an atomic change across multiple tables. However, the technical ability to share a transaction does not mean modules should directly mutate each other's data.

For example, an order placement workflow can call `inventory`'s API to reserve stock and then persist the order in the same transaction, if the application's transaction architecture is designed that way. `inventory` must still perform operations on the tables it owns; `orders` orchestrates the use case through the public contract.

When a use case needs to modify data belonging to multiple modules, clarify:

- Which module orchestrates the use case and which module owns each change?
- Must the operations commit/roll back together, or are intermediate states acceptable?
- Can synchronous APIs be called within the same transaction, or is an event-driven workflow needed?
- If a step fails, how should rollback, compensation, or retries work?
- Is there a risk of long-held locks or coupling between modules?

If all operations must be atomic on the same database, a single transaction can work well. When data is split across multiple databases or asynchronous steps, a local ACID transaction no longer covers the entire flow; consider sagas, outboxes, idempotency, and compensating actions. These are consistency and operational decisions, not something solved by `ApplicationModule` alone.

## 8. Migrations and schema changes need an owner

An often-overlooked source of coupling is database migrations. If any team can alter any table in the same database, a migration from one module can break queries in another module without triggering a package dependency error.

Identify the module owning each schema or table and clearly establish:

1. Which migrations are allowed to create, rename, alter, or drop tables belonging to that module.
2. Which changes affect data contracts currently relied upon by other modules.
3. How to roll out backward-compatible changes, such as adding a column first, updating consumers, and only then dropping the old column.
4. How permissions for migration accounts are managed compared to runtime accounts.
5. How to test migrations alongside queries of dependent modules.

Other modules should not rely on internal table structures as if they were stable APIs. If cross-module data queries are needed for reporting, build a read model or reporting projection with a clear contract updated through a controlled mechanism.

## 9. Architectural verification and database testing complement each other

Spring Modulith can verify package boundaries and the dependencies it detects in the application model:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check helps catch dependencies on internal packages, dependency cycles, and architectural violations supported by Spring Modulith. It does not replace the following tests:

- Database integration tests to confirm queries and updates handle data correctly.
- Database permission tests to verify roles cannot access schemas or tables outside their scope.
- Migration tests to detect schema changes that break consumers.
- Transaction tests to verify rollback, commit, and error handling behave as required.
- Event flow, retry, and deduplication tests when communicating asynchronously.

A comprehensive test suite must protect both source-code dependencies and data access behavior. For instance, `ApplicationModules.verify()` can pass while a native SQL snippet still reads another module's table. Therefore, data-tier controls and tests aligned with how the application connects to data are essential.

## 10. Module and database boundary design checklist

When designing a modular monolith, verify:

1. Each module clearly owns a specific dataset and its write rules.
2. Other modules access data through public APIs or appropriate event mechanisms.
3. Internal repositories and persistence entities do not accidentally become cross-module contracts.
4. Schemas or tables are partitioned by ownership with clear migration responsibility.
5. Database credentials have only necessary privileges; when real isolation is required, enforce permissions at the database level.
6. Transaction boundaries reflect use-case consistency requirements, not merely package placement.
7. Cross-module reporting uses managed read models or query contracts.
8. `ApplicationModules.verify()` is run alongside appropriate database integration, permission, and migration tests.

## Conclusion

Application module boundaries protect source-code structure and dependencies; they do not automatically isolate tables, schemas, database credentials, or transactions. A modular monolith can share a database while maintaining clear data ownership: each module owns writes to its own data, exposes business contracts to other modules, and manages schema changes intentionally. When stronger isolation is needed, add separate schemas, roles/grants, or separate databases according to real requirements. Combine `ApplicationModules.verify()` with data-layer tests and permissions to protect both source-code boundaries and data boundaries.
