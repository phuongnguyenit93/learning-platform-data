# Organizing Mappers and SQL by Business Domain

When an application is small, a single `mapper` package and a single `sql` directory can be enough to locate every query. As the number of features grows, this organization easily produces classes such as `CommonMapper`, `SystemMapper`, or an `OrderMapper` that contains orders, inventory, reporting, and payments all together. Anyone modifying a feature has to search across multiple places and struggles to tell who owns a SQL statement.

With MyBatis, SQL is an important part of application code. Organizing Mappers and XML by business domain helps readers trace from a feature to its interface, SQL statements, parameters, `resultMap`, and related tests. The goal is to establish boundaries that are easy to understand and change, not to create an excessive number of packages or force every table to have its own Mapper.

## 1. Start from business capabilities

A business domain is a group of closely related concepts and behaviors, for example:

- **Orders:** creating orders, viewing details, transitioning statuses, saving order items.
- **Catalog:** managing products and descriptive information.
- **Inventory:** available quantities, reservations, and releasing reservations.
- **Payments:** recording payment transactions and processing statuses.
- **Reporting:** aggregating metrics for specific analytical goals.

These names come from what the system does. They can differ across projects; you should not force a fixed package list onto every application.

A domain can work with multiple tables. For instance, `orders` and `order_item` together serve the persistence of an order; forcing them into two separate Mappers just because there are two tables does not necessarily make the code clearer.

Conversely, a single table may be read by multiple queries from different perspectives. The fact that a query JOINs a table belonging to another domain does not automatically make it a "shared" query. You need to determine which feature is responsible for the meaning and output of that query.

## 2. Directory structure can start small

The example below is a Spring Boot application using MyBatis. Packages are grouped by feature, while data access code lives inside each feature's persistence area.

```text
src/main/java/com/example/shop/
├── order/
│   ├── application/
│   │   └── OrderService.java
│   ├── domain/
│   │   └── Order.java
│   └── persistence/
│       └── mybatis/
│           ├── OrderMapper.java
│           ├── OrderSearchCriteria.java
│           └── OrderSummaryRow.java
├── inventory/
│   ├── application/
│   │   └── InventoryService.java
│   └── persistence/
│       └── mybatis/
│           └── InventoryMapper.java
├── catalog/
│   └── persistence/
│       └── mybatis/
│           └── ProductMapper.java
├── reporting/
│   └── sales/
│       └── persistence/
│           └── mybatis/
│               └── SalesReportMapper.java
└── configuration/
    └── MyBatisConfiguration.java

src/main/resources/
└── mybatis/
    ├── order/
    │   └── OrderMapper.xml
    ├── inventory/
    │   └── InventoryMapper.xml
    ├── catalog/
    │   └── ProductMapper.xml
    └── reporting/
        └── sales/
            └── SalesReportMapper.xml
```

This structure shows which domain both the Java interface and the XML belong to. The resource tree is not required to mirror the Java package tree identically. What is technically required lies in how MyBatis loads resources and links the namespace to the interface.

Directories such as `domain` or `application` should exist only when they carry real responsibility. A simple feature does not need multiple empty layers created upfront. Conversely, if a domain model has significant business behavior, do not turn it into a place holding all JDBC details just to reduce the number of classes.

### Domain-based and layer-based organization can be combined

This organization still has services, mappers, and data objects. The difference is that the components of a single feature live close to each other:

```text
order/application
order/domain
order/persistence/mybatis
```

When modifying how orders are searched, readers start in the `order` domain rather than traversing three global `service`, `mapper`, and `dto` directories containing code for the entire application.

## 3. Contract between the Mapper interface and XML

Suppose we have this interface:

```java
package com.example.shop.order.persistence.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderSummaryRow> search(
        @Param("criteria") OrderSearchCriteria criteria
    );

    int changeStatus(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId,
        @Param("expectedStatus") String expectedStatus,
        @Param("newStatus") String newStatus
    );
}
```

The XML must have a namespace matching the fully qualified name of the interface:

```xml
<mapper namespace="com.example.shop.order.persistence.mybatis.OrderMapper">
  <!-- OrderMapper statements -->
</mapper>
```

With standard Mapper interface usage, the points to keep consistent are:

| Component | Example | Rule |
|---|---|---|
| Interface | `com.example.shop.order.persistence.mybatis.OrderMapper` | Registered with MyBatis |
| XML Namespace | Same as the interface's fully qualified name | Do not rely on the filename to substitute for the namespace |
| Method | `search` | Corresponds to statement ID `search` |
| Fully qualified statement ID | `com.example.shop.order.persistence.mybatis.OrderMapper.search` | Identifies the statement in configuration |
| Named parameter | `@Param("criteria")` | SQL accesses properties via `criteria.*` |
| Result type | `OrderSummaryRow` | Matches the columns and result mapping |

The filename `OrderMapper.xml` is a useful convention for searching. MyBatis does not use the filename alone to infer the namespace or automatically update the namespace when packages move.

Do not overload multiple Mapper methods with the same name and expect them to automatically select different SQL statements based on parameter types. In standard statement mapping, the ID is based on the method name, not a full Java overloaded signature. Use different names when query meanings differ.

## 4. SQL reflects the feature, not just table names

Example XML for the Mapper above:

```xml
<mapper namespace="com.example.shop.order.persistence.mybatis.OrderMapper">
  <resultMap id="orderSummary"
             type="com.example.shop.order.persistence.mybatis.OrderSummaryRow">
    <id property="id" column="id"/>
    <result property="orderNumber" column="order_number"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
    <result property="createdAt" column="created_at"/>
  </resultMap>

  <sql id="summaryColumns">
    id, order_number, status, total_amount, created_at
  </sql>

  <select id="search" resultMap="orderSummary">
    SELECT <include refid="summaryColumns"/>
    FROM orders
    WHERE tenant_id = #{criteria.tenantId}
    <if test="criteria.status != null">
      AND status = #{criteria.status}
    </if>
    ORDER BY created_at DESC, id DESC
    LIMIT #{criteria.limit} OFFSET #{criteria.offset}
  </select>

  <update id="changeStatus">
    UPDATE orders
    SET status = #{newStatus}
    WHERE tenant_id = #{tenantId}
      AND id = #{orderId}
      AND status = #{expectedStatus}
  </update>
</mapper>
```

The pagination example uses `LIMIT ... OFFSET ...` syntax for databases that support it, such as PostgreSQL. Projects using other databases must choose the appropriate syntax. `OrderSearchCriteria` provides the properties readable by MyBatis: `tenantId`, `status`, `limit`, `offset`; `OrderSummaryRow` provides the properties according to `resultMap`.

The request-handling layer or service needs to validate `limit`, `offset`, status, and tenant before calling the Mapper. The tenant must come from an authenticated context or be authorization-checked, not merely trusted because it appears in a DTO.

### 4.1. Why use a separate criteria object?

A search object represents the input of a query. It can hold filters and pagination that the domain object `Order` has no reason to carry.

Do not reuse an order object to receive order-creation data, act as a search filter, and hold JOIN results all at once just because the fields look similar. These purposes have different validation rules.

When there are only one or two values, direct `@Param` annotations can be clearer than a criteria class. Only extract a class when it groups a meaningful contract.

### 4.2. Why do search results have a dedicated Row or projection?

An order list typically needs a subset of data: order number, total amount, status, creation time. It does not necessarily need a full domain object with all order items and behaviors.

`OrderSummaryRow` represents the shape of the queried data. The service can convert it into an API DTO if application boundaries require it. You do not have to create an extra DTO copy for every layer if there is no real difference in contract.

### 4.3. SQL holds concurrency conditions; the service holds business decisions

The condition `status = #{expectedStatus}` helps detect whether the status changed before updating. The service still needs to decide which status transitions are allowed and handle the case where no rows are updated.

With a standard immediate executor, the returned row count can assist in checking conditional updates. When using `BATCH`, you must not assume the immediate return value from the Mapper is the final executed row count; results must be handled according to the appropriate batch lifecycle.

Placing SQL inside the `order` domain does not automatically turn every status decision into the Mapper's responsibility. A Mapper deals with persistence; status transition rules need a clear owner in business code.

## 5. Which domain should hold a JOIN query?

A JOIN query does not necessarily have to live in a `common` or `join` package. Start from the purpose of the query and the owner of the returned contract.

| Query | Reasonable starting location |
|---|---|
| Order details including order items | Order domain's Mapper or query component |
| Available inventory by product and warehouse | Inventory domain |
| Total daily revenue | Sales reporting feature |
| Product list for catalog display | Catalog domain |
| Payment processing history of an order | Payment domain or a clearly defined query feature |

For example, a sales report might read `orders`, `order_item`, and product information. If the output serves reporting, placing it in `SalesReportMapper` keeps the contract, ownership, and testing clearer than adding a method to `OrderMapper` simply because `orders` appears first in the SQL.

### Distinguish current data from historical data

Order details may require the product name at the time of purchase. Joining to the current product name in the catalog may return data with a different meaning, even if the foreign-key JOIN is valid.

Business boundaries help ask the right question: should the displayed name be the snapshot stored on the order line or the current name? The owner of the order feature must decide that contract before choosing tables and SQL placement.

### Read and write boundaries do not have to be identical

A query serving a UI screen may read data from multiple areas. That does not mean the screen's Mapper should be allowed to write to every table it reads.

For writes, you need to identify which domain is responsible for invariants and update operations. A `ReportMapper` may JOIN the inventory table, but that does not make it the place to update inventory quantities.

If the system enforces strict module boundaries, reading another module's tables directly must also follow architectural contracts. Directory organization does not replace that decision.

## 6. When to split one Mapper into multiple Mappers?

Starting with `OrderMapper` makes sense while it stays concise and serves a cohesive set of features. As it grows, you can split it by responsibility:

```text
order/persistence/mybatis/
├── OrderCommandMapper.java
├── OrderQueryMapper.java
├── OrderItemMapper.java
└── OrderExportMapper.java
```

You do not necessarily need all four classes. Signs worth considering a split include:

- Groups of methods change for different reasons.
- A single Mapper accumulates too many result shapes and hard-to-follow dependencies.
- Data export or reporting queries have different performance characteristics from transactional queries.
- Multiple teams frequently conflict on the same XML file.
- Business ownership of different SQL groups is no longer the same.

Splitting `CommandMapper` and `QueryMapper` is a code-organization technique; it does not automatically imply that the system must implement a full CQRS architecture or two separate data stores.

Conversely, splitting every single method into its own Mapper increases the file count without necessarily improving clarity. Keep a unit cohesive enough for readers to understand why it exists.

### Splitting XML also changes namespaces

When moving a method from `OrderMapper` to `OrderQueryMapper`, the fully qualified statement ID changes to match the new interface. You must update the XML, any string-based ID callers, fragment references, or caches if present.

Moving only the XML file to a new directory usually does not change statement IDs if the namespace stays the same and the resource is still loaded. These two kinds of changes need to be distinguished during refactoring.

## 7. Registering Mappers and loading XML are two separate steps

Example Spring configuration:

```java
package com.example.shop.configuration;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScan(basePackages = {
    "com.example.shop.order.persistence.mybatis",
    "com.example.shop.inventory.persistence.mybatis",
    "com.example.shop.catalog.persistence.mybatis",
    "com.example.shop.reporting.sales.persistence.mybatis"
})
public class MyBatisConfiguration {
}
```

Scanned packages should contain only the interfaces meant to be registered as Mappers. If a package also contains non-Mapper interfaces, reorganize it or add an appropriate filter criterion instead of registering every interface inadvertently.

Resource configuration for MyBatis Spring Boot might look like:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/**/*.xml
```

In this example:

- `@MapperScan` registers the Mapper interfaces.
- `mapper-locations` lets the factory load XML files located in the chosen resource tree.
- Namespace and statement ID link interface calls to SQL.

You cannot fix a missing-SQL error simply by widening the interface scan scope if the XML has not been loaded. Nor can you invoke an unregistered interface just because its XML sits in the right directory.

### Some common errors

| Symptom | What to check |
|---|---|
| Cannot create Mapper bean | Package scan, factory configuration, filter criteria |
| `Invalid bound statement` | Namespace, method/ID, whether the XML was loaded |
| Duplicate statement ID | Resource loaded multiple times or duplicate namespace/ID declaration |
| Fails only after packaging | Whether the XML is on the artifact classpath or only in the source tree |
| Mapper hits the wrong datasource | Which `SqlSessionFactory` the Mapper scan is bound to |

With multiple datasources or multiple `SqlSessionFactory` instances, each group of Mappers must be bound to the appropriate factory, for example via `@MapperScan`'s `sqlSessionFactoryRef` configuration. Business domain boundaries and database boundaries may be related, though they do not necessarily coincide.

## 8. Transactions are organized around use cases

A workflow like placing an order may need:

```text
Start transaction
    → reserve inventory
    → create order
    → save order items
    → complete transaction
```

Having `OrderMapper.xml` and `InventoryMapper.xml` in two directories does not create two transactions. With Spring and MyBatis-Spring, the transaction boundary typically sits on a service method or a use-case orchestrator class.

One way to organize when module boundaries must be preserved is:

```text
checkout/application/CheckoutService
    → inventory/application/InventoryService
        → InventoryMapper
    → order/application/OrderService
        → OrderMapper
```

The orchestrating service calls each domain's application API; Mappers can be treated as implementation details of their owning domain. When an application is simpler, having a service call multiple Mappers directly can still be a reasonable choice if dependencies and responsibilities are clearly agreed upon.

For operations to participate in the same local transaction, the datasource, transaction manager, factory, and propagation settings must be compatible. A `@Transactional` annotation does not automatically combine two independent databases into a single atomic transaction.

A Mapper should not open its own `SqlSession` and commit in the middle of a Spring-managed use case. Doing so obscures transaction boundaries and can cause operations to commit even when the overall business workflow fails.

## 9. Sharing SQL while preserving ownership

### Fragments within the same domain

A fragment like `summaryColumns` in the example belongs to the order-reading contract. Placing it near the queries that use it makes changes and testing convenient.

You can use `<sql>` and `<include>` to reduce duplication of SQL parts with unified meaning. However, you do not need to extract every string appearing twice into a shared fragment. A small change for one screen should not accidentally alter multiple features just because they share an overly generic fragment.

### Fragments across namespaces

MyBatis allows referencing a fragment by its fully qualified ID. When using fragments across namespaces, be aware that you have created a dependency between Mappers. Moving or renaming the fragment can break another domain.

Share only when all sides genuinely want to share a change contract. If two SQL statements look identical today for different business reasons, keeping them separate can be easier to maintain.

### Shared technical configuration

Components such as MyBatis configuration, tracing interceptors, and certain `TypeHandler` implementations that follow application-wide conventions can live in shared configuration or infrastructure areas.

A `TypeHandler` encoding an order-specific enum, by contrast, may belong in the order domain. Do not put every class with `Handler` in its name or every DTO into a `common` folder simply because it looks technical.

### Namespace-related caching

MyBatis second-level cache is tied to namespace configuration and can be shared intentionally via `cache-ref`. Splitting a Mapper into multiple namespaces does not automatically make cache invalidation between them complete.

For example, `OrderQueryMapper` caches a read from `orders`, while `OrderCommandMapper` updates the same table without sharing an appropriate invalidation mechanism. The query mapper's cache may not be refreshed merely because the underlying physical table is the same.

When splitting Mappers, review cache policies based on read/write flows. Do not assume MyBatis tracks every joined table to invalidate all related caches automatically.

## 10. Migration path from a global mapper package

You do not need to change the entire system at once. You can migrate feature by feature in small increments:

1. **Pick a clear domain.** For instance, queries serving order search and status updates.
2. **Identify ownership.** Clarify which queries belong to orders and which belong to reporting or inventory.
3. **Move Java and XML.** Choose the target structure and update packages, namespaces, and loading configuration accordingly.
4. **Update dependencies.** Fix imports, injections, string statement IDs, fragments, and cache references if any.
5. **Verify behavior.** Ensure the factory loads the mappers and queries still return accurate data.
6. **Repeat by feature.** Follow the established conventions, avoiding two organization styles coexisting indefinitely without intention.

File-location refactoring should preserve SQL semantics if the goal is solely code organization. If you need to modify both the SQL and the package structure, make the changes clear enough for reviewers to distinguish the two kinds of impact.

One case to watch closely is XML placed alongside Java code instead of in the standard resource tree. When moving files, verify whether the build configuration includes XML in the artifact; seeing the file in an IDE is not enough to prove the packaged application will find it.

## 11. Verifying organizational conventions

Useful checks are those that prove the system still wires together and executes properly:

- The context or factory can instantiate the moved Mappers.
- XML files are loaded in the runtime environment and packaged artifact.
- Every method maps to the right statement with no duplicate IDs.
- Named parameters and `resultMap` definitions still match after package changes.
- Representative domain queries and updates run properly against a suitable test database.
- Rollback flows across related operations still work as expected.
- Cache policies remain appropriate when namespaces change.

You do not need to write tests merely to assert that a file sits in a given directory if that convention has no meaningful enforcement mechanism. If a project has multiple teams and requires strict module boundaries, you can add architectural dependency checks, such as preventing the reporting domain from writing directly through inventory's internal Mapper.

## 12. Criteria to keep the structure useful

A good structure allows a newcomer to quickly answer:

1. Which domain does this feature belong to?
2. Which Mapper is responsible for reading or writing that data?
3. Where does the SQL live and under which namespace is it linked?
4. Who owns the parameters, result shape, and related business rules?
5. Where are the transaction and cache boundaries?

Placing Mappers and SQL by business domain keeps these answers close together. Keep Mappers cohesive, SQL explicit, and dependencies clear; split additional classes or namespaces when real reasons for change arise, while maintaining technical links across interfaces, XML, factories, transactions, and caches.