# Mapping Orders with Line Items from a JOIN Result

A JOIN between orders and order lines returns flat rows: order information repeats for each child row. The goal of this exercise is to turn that row set into `List<OrderView>`, where each order appears only once and holds the correct collection of order lines.

This exercise uses plain MyBatis, in-memory H2, and Java 17. You will write SQL, resultMaps, models, and a program directly verifying common pitfalls: orders without lines, two lines with the same SKU, identical ids across two tenants, and paginating by order rather than by JOIN row.

## 1. Data Contract to Preserve

Desired result:

```text
OrderView
  tenantId
  id
  number
  customerName
  createdAt
  lines: List<OrderLineView>
```

Each `OrderLineView` has id, SKU, product name, quantity, and unit price. Two lines with the same SKU but different ids remain two independent lines.

Rules:

- Return only data belonging to the requested tenant.
- Orders without lines still appear with an empty collection.
- A page limits by number of orders, not by number of post-JOIN rows.
- Order and line ordering are deterministic.
- A single SQL JOIN performs the relationship loading; do not use nested selects per order.

Project structure:

```text
mybatis-order-join/
├── pom.xml
└── src/main/
    ├── java/com/example/orders/
    │   ├── OrderView.java
    │   ├── OrderLineView.java
    │   ├── OrderMapper.java
    │   └── Main.java
    └── resources/
        ├── mybatis-config.xml
        ├── schema.sql
        └── mappers/OrderMapper.xml
```

## 2. Preparing Maven

Minimal POM for the example set:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>mybatis-order-join</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.mybatis</groupId>
      <artifactId>mybatis</artifactId>
      <version>3.5.19</version>
    </dependency>
    <dependency>
      <groupId>com.h2database</groupId>
      <artifactId>h2</artifactId>
      <version>2.3.232</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Versions pin the example set; when changing versions or switching to another driver/server, re-test rather than assuming every JDBC behavior matches H2.

## 3. Schema and Test Data

Create `schema.sql`:

```sql
CREATE TABLE sales_order (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    order_number VARCHAR(32) NOT NULL,
    customer_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, order_number)
);

CREATE TABLE sales_order_line (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    product_name VARCHAR(120) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES sales_order (tenant_id, id)
);

INSERT INTO sales_order
    (tenant_id, id, order_number, customer_name, created_at)
VALUES
    (7, 1001, 'ORD-1001', 'An',   TIMESTAMP '2026-11-20 09:00:00'),
    (7, 1002, 'ORD-1002', 'Binh', TIMESTAMP '2026-11-20 10:00:00'),
    (7, 1003, 'ORD-1003', 'Chi',  TIMESTAMP '2026-11-20 11:00:00'),
    (9, 1001, 'PRIVATE-1001', 'Other tenant',
        TIMESTAMP '2026-11-20 12:00:00');

INSERT INTO sales_order_line
    (tenant_id, id, order_id, sku, product_name, quantity, unit_price)
VALUES
    (7, 11, 1001, 'KEYBOARD', 'Keyboard', 1, 450.00),
    (7, 12, 1001, 'MOUSE',    'Mouse',    2, 100.00),
    (7, 13, 1001, 'MOUSE',    'Mouse',    1, 100.00),
    (7, 14, 1003, 'CABLE',    'Cable',    3,  20.00),
    (9, 11, 1001, 'PRIVATE',  'Private item', 1, 999.00);
```

Data chosen to verify:

| Case | Significance |
| --- | --- |
| Tenant 7, order 1001 has 3 lines | Multiple JOIN rows must collapse into one order |
| Two lines 12 and 13 share SKU `MOUSE` | SKU must not be used as the line identifier |
| Order 1002 has no lines | `LEFT JOIN` and empty collection must work |
| Order 1003 lies past the first page | Verifies page limit is by root |
| Tenant 9 also has order 1001 and line 11 | JOIN must use both tenant and id |

The ids are fixed fixture data; generated keys are not used in this exercise. A fresh database is created in memory on each JVM run.

## 4. Creating Result Classes

### 4.1. `OrderView.java`

```java
package com.example.orders;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

public class OrderView {
    private Long tenantId;
    private Long id;
    private String number;
    private String customerName;
    private LocalDateTime createdAt;
    private List<OrderLineView> lines = new ArrayList<>();

    public OrderView() {
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getNumber() {
        return number;
    }

    public void setNumber(String number) {
        this.number = number;
    }

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }

    public List<OrderLineView> getLines() {
        return lines;
    }

    public void setLines(List<OrderLineView> lines) {
        this.lines = lines;
    }
}
```

### 4.2. `OrderLineView.java`

```java
package com.example.orders;

import java.math.BigDecimal;

public class OrderLineView {
    private Long id;
    private String sku;
    private String productName;
    private Integer quantity;
    private BigDecimal unitPrice;

    public OrderLineView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public String getProductName() {
        return productName;
    }

    public void setProductName(String productName) {
        this.productName = productName;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

These are read DTOs holding no session or `ResultSet`. The collection is initialized empty so orders without lines have a clear usage contract.

`BigDecimal` preserves monetary values in decimal form. `LocalDateTime` fits timezone-less `TIMESTAMP` columns in the example set; if using another time model, choose the corresponding type and handler.

## 5. Declaring the Mapper

Create `OrderMapper.java`:

```java
package com.example.orders;

import java.util.List;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderView findById(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId
    );

    List<OrderView> findPage(
        @Param("tenantId") long tenantId,
        @Param("afterId") long afterId,
        @Param("pageSize") int pageSize
    );
}
```

`findById` returns one root object even if the SQL produces multiple physical rows. MyBatis must aggregate the rows into a single order before returning from the method.

`findPage` uses simple keyset pagination by ascending id. Calling code must ensure page size is positive and bounded appropriately; the sample program uses a fixed 2.

## 6. Writing resultMap with Clear Identifiers and Prefix

Create `mappers/OrderMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.orders.OrderMapper">
  <resultMap id="orderLineMap"
             type="com.example.orders.OrderLineView"
             autoMapping="false">
    <id property="id" column="id"/>
    <result property="sku" column="sku"/>
    <result property="productName" column="product_name"/>
    <result property="quantity" column="quantity"/>
    <result property="unitPrice" column="unit_price"/>
  </resultMap>

  <resultMap id="orderMap"
             type="com.example.orders.OrderView"
             autoMapping="false">
    <id property="tenantId" column="order_tenant_id"/>
    <id property="id" column="order_id"/>
    <result property="number" column="order_number"/>
    <result property="customerName" column="order_customer_name"/>
    <result property="createdAt" column="order_created_at"/>

    <collection property="lines"
                resultMap="orderLineMap"
                columnPrefix="line_"
                notNullColumn="id"/>
  </resultMap>

  <sql id="orderLineColumns">
    o.tenant_id AS order_tenant_id,
    o.id AS order_id,
    o.order_number AS order_number,
    o.customer_name AS order_customer_name,
    o.created_at AS order_created_at,
    l.id AS line_id,
    l.sku AS line_sku,
    l.product_name AS line_product_name,
    l.quantity AS line_quantity,
    l.unit_price AS line_unit_price
  </sql>

  <select id="findById"
          resultMap="orderMap"
          resultOrdered="true">
    SELECT <include refid="orderLineColumns"/>
    FROM sales_order o
    LEFT JOIN sales_order_line l
           ON l.tenant_id = o.tenant_id
          AND l.order_id = o.id
    WHERE o.tenant_id = #{tenantId}
      AND o.id = #{orderId}
    ORDER BY o.tenant_id, o.id, l.id
  </select>

  <select id="findPage"
          resultMap="orderMap"
          resultOrdered="true">
    WITH page_orders AS (
      SELECT tenant_id, id, order_number, customer_name, created_at
      FROM sales_order
      WHERE tenant_id = #{tenantId}
        AND id &gt; #{afterId}
      ORDER BY id
      LIMIT #{pageSize}
    )
    SELECT <include refid="orderLineColumns"/>
    FROM page_orders o
    LEFT JOIN sales_order_line l
           ON l.tenant_id = o.tenant_id
          AND l.order_id = o.id
    ORDER BY o.tenant_id, o.id, l.id
  </select>
</mapper>
```

CTEs and `LIMIT` work in this example's H2 and several other engines. When switching databases, adjust syntax to the dialect and inspect the execution plan.

### 6.1. Why Does the Root Have Two `<id>` Elements?

An order's identity is `(tenant_id, id)`. Declaring both components enables MyBatis to identify the root by its full key rather than accidentally treating the same numeric id across two tenants as the same object in a multi-tenant result set.

A line is identified within the root context by the line's `id`. Two lines with the same SKU still have distinct ids 12 and 13, so both must be retained.

`<id>` in a resultMap is identity metadata for result aggregation. It does not create a primary key or unique constraint in the database.

### 6.2. What Does `columnPrefix` Do?

`orderLineMap` declares local columns `id`, `sku`, `product_name`, etc. When used with `columnPrefix="line_"`, the labels read are:

```text
id           -> line_id
sku          -> line_sku
product_name -> line_product_name
```

Thus the child resultMap can be reused without colliding with the order's id column.

`notNullColumn="id"` is also applied in the prefixed context, so it checks `line_id`. In this configuration we do not write `notNullColumn="line_id"`, because the prefix would make the resolved column name incorrect.

### 6.3. Why Is `notNullColumn` Needed?

An order with no lines still produces one `LEFT JOIN` row with all `line_*` columns null. We only want an order with an empty list, not an added line object whose id is null.

Checking that the child identifier column is non-null clearly expresses the presence of a line. Meanwhile, an empty collection in the model saves consumers from inferring "no order lines" from an all-null element.

### 6.4. `resultOrdered` Does Not Sort SQL Automatically

`resultOrdered="true"` promises that all rows of a root appear contiguously; once moving to a new root, an earlier root will not reappear later. The `ORDER BY` clauses in both SQL statements enforce that grouping.

This flag lets MyBatis release tracking state for already-processed groups. If SQL returns A, B, and then A again, setting this flag can cause incorrect aggregation. It is not an option to toggle arbitrarily to save memory.

The output is `List<OrderView>`, so the full graph for the page still remains in the list once assembled.

## 7. Why Must Pagination Sit Inside the Root CTE?

With the fixture data, order 1001 has 3 lines and order 1002 has no lines. A page of the first two orders requires reading 4 physical rows:

```text
1001 + line 11
1001 + line 12
1001 + line 13
1002 + null line columns
```

If `LIMIT 2` is placed after the JOIN, the database returns only the first two rows. The result could contain only order 1001 missing line 13, and order 1002 would not appear at all.

The `page_orders` CTE selects two roots first, then JOINs all lines of those two roots. `LIMIT` must not be placed outside the JOIN to truncate child rows.

If using a pagination plugin, verify the final SQL and the same contract. A physical row limit does not automatically understand a resultMap's object graph structure.

## 8. MyBatis and Datasource Configuration

Create `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:order_join;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>
  <mappers>
    <mapper resource="mappers/OrderMapper.xml"/>
  </mappers>
</configuration>
```

Mapper XML lives on the classpath at `mappers/OrderMapper.xml`. The namespace points to the exact interface name so MyBatis links methods to statements.

This exercise uses explicit mapping rather than relying on `mapUnderscoreToCamelCase` to distinguish parent/child columns. Name-conversion rules do not resolve two identically named columns coming from two tables.

## 9. Running the Verification Program

Create `Main.java`:

```java
package com.example.orders;

import java.io.Reader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.util.List;

import javax.sql.DataSource;

import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.jdbc.ScriptRunner;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws Exception {
        Resources.setCharset(StandardCharsets.UTF_8);
        SqlSessionFactory factory;
        try (Reader reader =
                Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(reader);
        }

        DataSource dataSource = factory.getConfiguration()
            .getEnvironment()
            .getDataSource();

        try {
            initializeSchema(dataSource);
            verifyMapping(factory);
            System.out.println("JOIN mapping: OK");
        } finally {
            if (dataSource instanceof PooledDataSource pooled) {
                pooled.forceCloseAll();
            }
        }
    }

    private static void initializeSchema(DataSource dataSource)
            throws Exception {
        try (Connection connection = dataSource.getConnection();
             Reader reader = Resources.getResourceAsReader("schema.sql")) {
            ScriptRunner runner = new ScriptRunner(connection);
            runner.setAutoCommit(true);
            runner.setStopOnError(true);
            runner.setLogWriter(null);
            runner.runScript(reader);
        }
    }

    private static void verifyMapping(SqlSessionFactory factory) {
        try (SqlSession session = factory.openSession()) {
            OrderMapper mapper = session.getMapper(OrderMapper.class);

            List<OrderView> page = mapper.findPage(7L, 0L, 2);
            check(page.size() == 2, "Expected two root orders");

            OrderView first = page.get(0);
            OrderView empty = page.get(1);
            check(first.getId().equals(1001L), "Wrong first order");
            check(first.getTenantId().equals(7L), "Wrong tenant");
            check("ORD-1001".equals(first.getNumber()), "Wrong order number");
            check(first.getLines().size() == 3, "Expected three lines");
            check(first.getLines().get(0).getId().equals(11L), "Wrong line order");
            check(first.getLines().get(1).getId().equals(12L), "Missing line 12");
            check(first.getLines().get(2).getId().equals(13L), "Missing line 13");
            check(
                first.getLines().get(1).getSku().equals(
                    first.getLines().get(2).getSku()
                ),
                "Fixture should contain two different lines with one SKU"
            );
            check(
                first.getLines().get(0).getUnitPrice()
                    .compareTo(new BigDecimal("450.00")) == 0,
                "Wrong decimal mapping"
            );

            check(empty.getId().equals(1002L), "Wrong second order");
            check(empty.getLines() != null, "Collection must not be null");
            check(empty.getLines().isEmpty(), "Empty order has a fake line");

            OrderView single = mapper.findById(7L, 1001L);
            check(single != null, "Missing single order");
            check(single.getLines().size() == 3, "Single lookup lost lines");
            check(mapper.findById(7L, 9999L) == null, "Missing order must be null");

            OrderView otherTenant = mapper.findById(9L, 1001L);
            check(
                "PRIVATE-1001".equals(otherTenant.getNumber()),
                "Order data crossed tenants"
            );
            check(otherTenant.getLines().size() == 1, "Line data crossed tenants");
            check(
                "PRIVATE".equals(otherTenant.getLines().get(0).getSku()),
                "Wrong item for the other tenant"
            );

            List<OrderView> next = mapper.findPage(7L, 1002L, 2);
            check(next.size() == 1, "Wrong next page size");
            check(next.get(0).getId().equals(1003L), "Wrong keyset continuation");
            check(next.get(0).getLines().size() == 1, "Missing next-page line");
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
```

Run from the POM directory, for example in PowerShell:

```powershell
mvn compile org.codehaus.mojo:exec-maven-plugin:3.3.0:java "-Dexec.mainClass=com.example.orders.Main"
```

When all checks pass, the program prints:

```text
JOIN mapping: OK
```

The program executes several Mapper calls to verify the scenarios. Each individual `findPage` or `findById` call runs a single JOIN statement; the resultMap does not trigger sub-queries per order.

## 10. How MyBatis Collapses Four Rows into Two Orders

For the first page:

| JDBC Row | Root key | Child key | Logical action |
| --- | --- | --- | --- |
| 1 | `(7,1001)` | `11` | Create order 1001 and line 11 |
| 2 | `(7,1001)` | `12` | Reuse order 1001, add line 12 |
| 3 | `(7,1001)` | `13` | Reuse order 1001, add line 13 |
| 4 | `(7,1002)` | `null` | Create order 1002, keep collection empty |

MyBatis uses mapping and identity metadata to recognize parts that have already appeared. You do not have to scan a Java list manually to group rows once nested result mapping is declared properly.

However, the database and driver still process all four rows. With many lines, payload size and mapping cost grow even when the result has only two root objects.

## 11. Filtering Child Rows Must Preserve Intended Semantics

If you want to keep all orders while including in the collection only lines matching a condition, place the child condition inside `ON`:

```sql
LEFT JOIN sales_order_line l
       ON l.tenant_id = o.tenant_id
      AND l.order_id = o.id
      AND l.quantity >= ?
```

If `l.quantity >= ?` is placed in `WHERE`, rows without matching lines may be eliminated, dropping orders you wanted to retain.

Another requirement is selecting orders that have at least one matching line while still returning all lines of those orders. In that case, the root selection condition should be expressed separately, such as using `EXISTS` in the parent-page selection, and then joining to fetch all child rows outside.

The two requirements—"filter orders by child" and "filter children included in the collection"—are not equivalent. Lock down the contract before editing SQL or adding a pagination plugin.

## 12. Common Mistakes and How to Check Them

| Mistake | Symptom | How to check |
| --- | --- | --- |
| Both tables return `id` without clear aliases | Parent/child properties mix up or are hard to trace | List column labels and match each mapping |
| Using SKU as line `<id>` | Two lines with the same SKU get merged erroneously | Verify lines 12/13 are both preserved |
| Missing tenant component in JOIN | Pulls lines from another tenant | Test tenants 7 and 9 with the same order id |
| `notNullColumn` wrong with prefix | Column error or incorrect collection handling | Trace the final column name after applying prefix |
| LIMIT placed after JOIN | Page misses roots or misses lines | Compare root count and full child completeness, not just JDBC row count |
| `resultOrdered=true` with interleaved rows | Roots/collections get merged wrongly | Inspect actual `ORDER BY` and row grouping |
| Wrong namespace/id | Mapped statement not found | Match fully qualified interface and method names |
| Relying on DISTINCT to fix row multiplication | Data remains bloated or loses information | Inspect keys and relationship shape first |

`autoMapping="false"` makes this exercise easy to verify because every property has an explicit mapping. If enabling auto-mapping in a real project, you still need aliases and explicit identities for JOIN relationships.

## 13. Performance Evaluation and Next Steps

As data grows, watch:

- Number of roots, children, and physical post-JOIN rows.
- Width of selected columns, especially large text/JSON fields.
- Access plans for roots by tenant/id and children by tenant/order id.
- Memory during collection construction and response serialization.
- Page stability when data changes between calls.

A page with few roots does not guarantee small data volume if one root has very many lines. You may need line pagination, separate projections, or batched collection loading depending on the API contract.

If adding another independent collection such as payments to the same JOIN, row counts can grow as the product of lines and payments. In that case, evaluate splitting into batched loads instead of merely expanding the resultMap.

The exercise is complete when checks distinguish roots from physical rows, retain all lines by id, protect tenant isolation, handle empty orders, and paginate accurately over the order set. That evidence matters far more than a sample JSON response looking right at a glance.
