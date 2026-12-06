# Building Dynamic Filters with Pagination and Controlled Sort Order

This hands-on exercise builds an order search feature using MyBatis: optional filtering by status, customer name, amount range, and time range; database-side pagination; and sorting restricted to a controlled set of columns.

The goal is not merely to generate dynamic SQL. The mapper must preserve tenant scope, the count query must apply the exact same filters as the data query, pages must have deterministic ordering, and user input must never become an arbitrary SQL fragment.

This exercise belongs to the **Integrated Practice** chapter of **MYBATIS**. The example uses Java 17, MyBatis integrated with Spring Boot, and PostgreSQL. Parts using `ILIKE`, `LIMIT`, and `OFFSET` are PostgreSQL-specific dialect; when switching databases, adjust the SQL and test with the corresponding driver.

## 1. Feature Contract

The search API accepts:

| Field | Meaning |
|---|---|
| `status` | Optional status: `NEW`, `PAID`, `CANCELLED` |
| `keyword` | Substring search in customer name, not treating user `%` and `_` as wildcards |
| `minTotal`, `maxTotal` | Closed amount range on both ends, if provided |
| `createdFrom`, `createdTo` | Half-open time range: from start instant, before end instant |
| `page` | Zero-based page number |
| `size` | From 1 to 100 |
| `sortBy` | Only accepts `createdAt` or `totalAmount` |
| `direction` | Only accepts `asc` or `desc`, case-insensitive |

The tenant comes from the context authenticated by the application, not as an optional filter that could be omitted.

The result includes the item list, total matching records, page number, and page size. The example uses a single currency across the sample table, so amount-range predicates do not mix multiple currencies.

Additional rules:

- Empty filter strings after trimming are treated as not provided.
- Invalid filter values are rejected, never silently dropped.
- Default sorting is `createdAt desc`.
- `id` is always included as a tie-breaker sort key.
- The offset limit in the example is 100,000; this is an illustrative policy that can be adjusted per product.

## 2. Creating the Sample Schema

```sql
CREATE TABLE sales_order (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    total_amount NUMERIC(18, 2) NOT NULL
        CHECK (total_amount >= 0),
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX ix_order_tenant_created_id
    ON sales_order (tenant_id, created_at DESC, id DESC);
```

The application must agree on a time convention before constructing inputs. In the example, `LocalDateTime` and the `TIMESTAMP` column follow the same convention; no implicit timezone conversion is expected from the filter.

The index above is a starting point for queries by tenant and timestamp. It does not guarantee equal performance across all filters and sort orders, especially when sorting by total amount or searching substrings.

## 3. Separating External Input from Mapper Parameters

The input only represents data from the API:

```java
package example.order;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record OrderSearchInput(
        String status,
        String keyword,
        BigDecimal minTotal,
        BigDecimal maxTotal,
        LocalDateTime createdFrom,
        LocalDateTime createdTo,
        int page,
        int size,
        String sortBy,
        String direction) {
}
```

This input must not be passed raw into a `${sortBy}` in XML. The service validates, normalizes, and converts it into a parameter object with predetermined choices.

### Criteria Object for the Mapper

Use JavaBean getters so XML reads the properties clearly:

```java
package example.order;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public final class OrderSearchCriteria {

    public enum SortField {
        CREATED_AT,
        TOTAL_AMOUNT
    }

    private final long tenantId;
    private final String status;
    private final String customerPattern;
    private final BigDecimal minTotal;
    private final BigDecimal maxTotal;
    private final LocalDateTime createdFrom;
    private final LocalDateTime createdTo;
    private final SortField sortField;
    private final boolean ascending;
    private final int limit;
    private final long offset;

    public OrderSearchCriteria(
            long tenantId,
            String status,
            String customerPattern,
            BigDecimal minTotal,
            BigDecimal maxTotal,
            LocalDateTime createdFrom,
            LocalDateTime createdTo,
            SortField sortField,
            boolean ascending,
            int limit,
            long offset) {
        this.tenantId = tenantId;
        this.status = status;
        this.customerPattern = customerPattern;
        this.minTotal = minTotal;
        this.maxTotal = maxTotal;
        this.createdFrom = createdFrom;
        this.createdTo = createdTo;
        this.sortField = sortField;
        this.ascending = ascending;
        this.limit = limit;
        this.offset = offset;
    }

    public long getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public String getCustomerPattern() { return customerPattern; }
    public BigDecimal getMinTotal() { return minTotal; }
    public BigDecimal getMaxTotal() { return maxTotal; }
    public LocalDateTime getCreatedFrom() { return createdFrom; }
    public LocalDateTime getCreatedTo() { return createdTo; }
    public boolean isAscending() { return ascending; }
    public int getLimit() { return limit; }
    public long getOffset() { return offset; }

    public boolean isSortByTotal() {
        return sortField == SortField.TOTAL_AMOUNT;
    }
}
```

The XML does not need to receive arbitrary column names. It only reads `sortByTotal` and `ascending` to choose among prewritten constant SQL fragments.

Mapper calls across the application must go through the service's criteria-building step. If there are multiple call paths, place the normalization step in a shared component instead of letting each caller interpret input independently.

## 4. Creating Result Types and the Mapper

The result DTO has properties matching the projection:

```java
package example.order;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public class OrderRow {
    private Long id;
    private String customerName;
    private String status;
    private BigDecimal totalAmount;
    private LocalDateTime createdAt;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getCustomerName() { return customerName; }
    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }

    public LocalDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }
}
```

Paginated result:

```java
package example.order;

import java.util.List;

public record OrderPage(
        List<OrderRow> items,
        long total,
        int page,
        int size) {

    public OrderPage {
        items = List.copyOf(items);
    }
}
```

The mapper uses the same parameter name `q` for both statements:

```java
package example.order;

import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface OrderSearchMapper {
    long count(@Param("q") OrderSearchCriteria criteria);

    List<OrderRow> findPage(
            @Param("q") OrderSearchCriteria criteria);
}
```

Because of `@Param("q")`, every path in the XML starts from `q`, such as `q.status`, rather than `status` directly.

## 5. Writing Mapper XML with Shared Predicates

Save the XML according to your project's resource layout, such as `src/main/resources/mappers/OrderSearchMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="example.order.OrderSearchMapper">

    <resultMap id="orderRowMap"
               type="example.order.OrderRow"
               autoMapping="false">
        <id property="id" column="id"/>
        <result property="customerName" column="customer_name"/>
        <result property="status" column="status"/>
        <result property="totalAmount" column="total_amount"/>
        <result property="createdAt" column="created_at"/>
    </resultMap>

    <sql id="searchWhere">
        WHERE o.tenant_id = #{q.tenantId,jdbcType=BIGINT}

        <if test="q.status != null">
            AND o.status = #{q.status,jdbcType=VARCHAR}
        </if>

        <if test="q.customerPattern != null">
            AND o.customer_name ILIKE
                #{q.customerPattern,jdbcType=VARCHAR} ESCAPE '!'
        </if>

        <if test="q.minTotal != null">
            AND o.total_amount &gt;=
                #{q.minTotal,jdbcType=DECIMAL}
        </if>

        <if test="q.maxTotal != null">
            AND o.total_amount &lt;=
                #{q.maxTotal,jdbcType=DECIMAL}
        </if>

        <if test="q.createdFrom != null">
            AND o.created_at &gt;=
                #{q.createdFrom,jdbcType=TIMESTAMP}
        </if>

        <if test="q.createdTo != null">
            AND o.created_at &lt;
                #{q.createdTo,jdbcType=TIMESTAMP}
        </if>
    </sql>

    <select id="count" resultType="long" useCache="false">
        SELECT COUNT(*)
        FROM sales_order o
        <include refid="searchWhere"/>
    </select>

    <select id="findPage"
            resultMap="orderRowMap"
            useCache="false">
        SELECT o.id,
               o.customer_name,
               o.status,
               o.total_amount,
               o.created_at
        FROM sales_order o
        <include refid="searchWhere"/>

        ORDER BY
        <choose>
            <when test="q.sortByTotal">o.total_amount</when>
            <otherwise>o.created_at</otherwise>
        </choose>
        <choose>
            <when test="q.ascending">ASC</when>
            <otherwise>DESC</otherwise>
        </choose>,
        o.id
        <choose>
            <when test="q.ascending">ASC</when>
            <otherwise>DESC</otherwise>
        </choose>

        LIMIT #{q.limit,jdbcType=INTEGER}
        OFFSET #{q.offset,jdbcType=BIGINT}
    </select>

</mapper>
```

Resource loading configuration if the project uses the path above:

```yaml
mybatis:
  mapper-locations: classpath:/mappers/*.xml
```

The Spring Boot application must scan the package containing the mapper and service. `@Mapper` in the example matches the starter's mapper registration mechanism; if the project uses `@MapperScan`, keep scanning configuration consistent and avoid duplicate registration.

### Notable Design Points

- The tenant condition is always present, never inside an `if`.
- `count` and `findPage` use the exact same `searchWhere` fragment and the same alias `o`.
- The count query does not carry `ORDER BY`, `LIMIT`, or `OFFSET`.
- The projection selects only the columns needed by the list DTO.
- `&lt;` and `&gt;=` are how operators are represented in XML.
- Both sort columns and sort directions are constant SQL inside `choose`.
- No `${...}` contains user input.
- `useCache=false` avoids L2 cache for these two example statements; it does not turn off the session's local cache by itself.

## 6. Normalizing and Validating Input in the Service

```java
package example.order;

import java.math.BigDecimal;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderSearchService {

    private static final Set<String> STATUSES =
            Set.of("NEW", "PAID", "CANCELLED");
    private static final int MAX_SIZE = 100;
    private static final long MAX_OFFSET = 100_000L;

    private final OrderSearchMapper mapper;

    public OrderSearchService(OrderSearchMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional(
        readOnly = true,
        isolation = Isolation.REPEATABLE_READ
    )
    public OrderPage search(
            long authorizedTenantId,
            OrderSearchInput input) {
        Objects.requireNonNull(input, "input is required");

        if (authorizedTenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenant");
        }
        if (input.page() < 0) {
            throw new IllegalArgumentException("page must be non-negative");
        }
        if (input.size() < 1 || input.size() > MAX_SIZE) {
            throw new IllegalArgumentException("size must be from 1 to 100");
        }

        long offset = (long) input.page() * input.size();
        if (offset > MAX_OFFSET) {
            throw new IllegalArgumentException("Requested page is too deep");
        }

        String status = optionalText(input.status());
        if (status != null) {
            status = status.toUpperCase(Locale.ROOT);
            if (!STATUSES.contains(status)) {
                throw new IllegalArgumentException("Unsupported status");
            }
        }

        String keyword = optionalText(input.keyword());
        if (keyword != null && keyword.length() > 100) {
            throw new IllegalArgumentException("keyword is too long");
        }
        String pattern = keyword == null
                ? null
                : "%" + escapeLike(keyword) + "%";

        validateAmountRange(input.minTotal(), input.maxTotal());
        if (input.createdFrom() != null && input.createdTo() != null
                && !input.createdFrom().isBefore(input.createdTo())) {
            throw new IllegalArgumentException(
                    "createdFrom must be before createdTo");
        }

        String sortBy = optionalText(input.sortBy());
        OrderSearchCriteria.SortField sortField = switch (
                sortBy == null ? "createdAt" : sortBy) {
            case "createdAt" ->
                    OrderSearchCriteria.SortField.CREATED_AT;
            case "totalAmount" ->
                    OrderSearchCriteria.SortField.TOTAL_AMOUNT;
            default -> throw new IllegalArgumentException(
                    "Unsupported sort field");
        };

        String direction = optionalText(input.direction());
        boolean ascending = switch (direction == null
                ? "DESC"
                : direction.toUpperCase(Locale.ROOT)) {
            case "ASC" -> true;
            case "DESC" -> false;
            default -> throw new IllegalArgumentException(
                    "Unsupported sort direction");
        };

        OrderSearchCriteria criteria = new OrderSearchCriteria(
                authorizedTenantId,
                status,
                pattern,
                input.minTotal(),
                input.maxTotal(),
                input.createdFrom(),
                input.createdTo(),
                sortField,
                ascending,
                input.size(),
                offset);

        long total = mapper.count(criteria);
        List<OrderRow> items = total == 0 || offset >= total
                ? Collections.emptyList()
                : mapper.findPage(criteria);

        return new OrderPage(items, total, input.page(), input.size());
    }

    private static String optionalText(String value) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    private static String escapeLike(String value) {
        return value.replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
    }

    private static void validateAmountRange(
            BigDecimal min,
            BigDecimal max) {
        if ((min != null && min.signum() < 0)
                || (max != null && max.signum() < 0)) {
            throw new IllegalArgumentException("Amounts must be non-negative");
        }
        if (min != null && max != null && min.compareTo(max) > 0) {
            throw new IllegalArgumentException("minTotal must not exceed maxTotal");
        }
    }
}
```

The multiplication casts to `long` before computing the offset, avoiding `int` overflow in `page * size`. With `int` inputs and the bounded size in the example, this multiplication stays within `long` range.

An offset cap does not inherently make deep pages faster; it is a policy preventing this read path from exceeding the chosen range. If the product requires deep browsing, consider keyset pagination instead of simply raising the cap.

### Why Escape LIKE When Already Using #{}?

`#{...}` keeps user values in JDBC parameters rather than turning them into SQL structure. However, `%` and `_` still retain wildcard meaning for `LIKE` or `ILIKE` inside the value.

Under a literal substring contract, the input `A_100%` must be converted into an appropriately escaped pattern. The function above produces:

```text
%A!_100!%%
```

The two outer `%` signs are added by the application for substring matching; the user's `%` and `_` characters are escaped with `!`. The `!` character itself is escaped first.

If the product intentionally permits wildcards, that is a different contract and should not pretend to do literal matching. Both cases still need to bind the value via `#{...}`.

## 7. Why Not Bind Column Names with #{}?

The following SQL does not select a sort column by the user's desired name:

```xml
ORDER BY #{sortBy}
```

A JDBC placeholder represents a value, not a SQL identifier or keyword. Replacing it with `${sortBy}` using raw input lets data control the statement structure.

This exercise solves it with two layers of control:

1. The service accepts only two public sort names and two valid directions.
2. The XML emits only hardcoded column names and keywords.

For example, `sortBy="totalAmount DESC"` is rejected because it is not a valid public name. Users cannot send a SQL expression combining both column and direction.

The secondary key `id` uses the same direction as the primary column. Because `id` is unique and the sort columns in the sample schema are non-null, ordering is deterministic when primary values tie.

## 8. Count and Data Can Diverge Under Concurrent Updates

Sharing a fragment guarantees both statements have the same filter logic. It does not by itself guarantee both statements observe the same version of the data.

For example, under an isolation level that allows each statement to see a new snapshot:

```text
COUNT sees 20 rows.
Another transaction inserts or deletes a row and commits.
The page SELECT sees a different dataset.
```

The sample service requests `REPEATABLE_READ` so both queries read the same snapshot in PostgreSQL when the transaction boundary is actually created as intended.

Integration conditions must be checked:

- The method is invoked through a Spring transactional proxy.
- The mapper uses the right datasource and transaction manager.
- It does not accidentally join an outer transaction with a weaker isolation level while expecting the inner annotation to upgrade isolation.
- Second-level cache does not return results from a context different from the snapshot under inspection.

If the product accepts slight discrepancies between total and items caused by concurrent updates, a different policy can be chosen and documented clearly. If only knowing whether a next page exists is needed, querying `size + 1` rows and returning `hasNext` avoids the count query, though that is a different API.

Do not hold a read transaction open across multiple user page turns to try creating a long-lived snapshot. The sample only ensures consistency across the two statements within a single service call when the stated transaction conditions are met.

## 9. Preparing Fixtures Capable of Catching Bugs

Test data:

```sql
INSERT INTO sales_order
    (id, tenant_id, customer_name, status, total_amount, created_at)
VALUES
    (101, 7, 'Alice', 'PAID', 100.00, '2026-01-01 10:00:00'),
    (102, 7, 'Bob', 'PAID', 200.00, '2026-01-01 10:00:00'),
    (103, 7, 'A_100%', 'PAID', 300.00, '2026-01-01 11:00:00'),
    (104, 7, 'Charlie', 'NEW', 400.00, '2026-01-01 12:00:00'),
    (201, 8, 'Alice', 'PAID', 999.00, '2026-01-01 13:00:00');
```

This fixture includes:

- Data outside the target tenant.
- Non-matching status.
- Two rows with the same timestamp to test the secondary sort key.
- More rows than one page of size 2.
- A name containing wildcard characters to test literal matching.

For tenant 7, status PAID, default sorting, and size 2:

```text
Page 0: 103, 102. Total: 3.
Page 1: 101.      Total: 3.
```

Searching keyword `_` matches only ID 103 per the exercise contract, not every name with at least one character.

## 10. Writing Integration Tests Through the Real Mapper

Save the DDL and fixture above as project test resources, such as `schema-order-search.sql` and `data-order-search.sql`. The following example assumes a dedicated test PostgreSQL datasource is configured.

```java
package example.order;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.mybatis.spring.boot.test.autoconfigure.MybatisTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.jdbc.Sql;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@MybatisTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Import(OrderSearchService.class)
@Sql(scripts = {
    "/schema-order-search.sql",
    "/data-order-search.sql"
})
class OrderSearchIntegrationTest {

    @Autowired
    private OrderSearchService service;

    @Test
    void filtersPagesAndControlsSorting() {
        OrderPage first = service.search(
                7L, input(0, null, null, null));
        assertEquals(3L, first.total());
        assertEquals(List.of(103L, 102L), ids(first));

        OrderPage second = service.search(
                7L, input(1, null, null, null));
        assertEquals(3L, second.total());
        assertEquals(List.of(101L), ids(second));

        OrderPage byAmount = service.search(
                7L, input(0, null, "totalAmount", "asc"));
        assertEquals(List.of(101L, 102L), ids(byAmount));

        OrderPage literalWildcard = service.search(
                7L, input(0, "_", null, null));
        assertEquals(1L, literalWildcard.total());
        assertEquals(List.of(103L), ids(literalWildcard));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.search(
                        7L,
                        input(0, null, "totalAmount DESC", "desc")));
    }

    private static OrderSearchInput input(
            int page,
            String keyword,
            String sortBy,
            String direction) {
        return new OrderSearchInput(
                "PAID", keyword,
                null, null,
                null, null,
                page, 2,
                sortBy, direction);
    }

    private static List<Long> ids(OrderPage page) {
        return page.items().stream()
                .map(OrderRow::getId)
                .toList();
    }
}
```

The example has one test method using a clean schema. When expanding to multiple tests or using shared migrations, manage schema creation and cleanup via the project's testing mechanism to avoid recreating the same table uncontrollably.

Test slices typically open a transaction for the test. With the static fixture above, that does not affect result assertions. To specifically test count/data consistency under a concurrent writer, design the test transaction and separate threads explicitly, rather than assuming the service annotation will alter the isolation level of an existing test transaction.

Mocking the mapper cannot verify XML fragments, LIKE escaping, SQL ordering, or database-side limits. This test must go through the real mapper and matching dialect.

### Cases to Add

| Group | Cases |
|---|---|
| Validation | Negative page, size 0, size over limit, offset too deep |
| Amount range | Equal bounds, single bound only, min greater than max, negative numbers |
| Time range | From only, to only, valid both ends, row exactly at `to` must be excluded |
| Strings | Null, empty, whitespace, `!`, `%`, `_`, Unicode |
| Sorting | Both columns and both directions, tied primary values |
| Data | No results, page beyond total, different tenant |
| Integration | XML packaged properly, mapper bound to the right factory |
| Concurrency | Count and data consistent with the chosen snapshot policy |

## 11. Checking Performance of Filter Combinations

A correct filter does not mean every combination is equally fast.

Inspect execution plans for common paths:

- Tenant, sorted by timestamp, first page.
- Tenant and status.
- Selective time range.
- Total-amount range, sorted by total amount.
- Substring search via `ILIKE '%...%'`.
- Offset near the allowed limit.

A standard B-tree index should not be expected to handle leading-wildcard substring searches efficiently. If this is a high-traffic path, adopt a search and indexing strategy suited to PostgreSQL and the workload.

Do not add indexes for every filter combination by intuition. Measure selectivity, frequency, rows scanned, and write overhead before adding them.

The count query can become more expensive than the page query because it must determine the total matching count instead of stopping after one page. If `total` is not genuinely needed, revisit the API contract rather than optimizing Java code while still running an expensive count every time.

## 12. Extending to Keyset Pagination When Needed

OFFSET in this exercise is easy to use for page numbers, but the database may have to scan past many rows on deep pages. If the UI mainly moves forward, a cursor based on the sort column and `id` may be more appropriate.

With `created_at DESC, id DESC`, the next-page condition takes the form:

```sql
AND (
    created_at < ?
    OR (created_at = ? AND id < ?)
)
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

If sorting by total amount is allowed, the cursor must also include the total-amount value and corresponding ID. Do not reuse a timestamp-only cursor across all sort modes.

When filters or sort change, an old cursor must be rejected or validated against the new contract. That is why filter state and sort selection are part of pagination design, not just a few extra SQL parameters.

## 13. Mistakes to Avoid When Completing the Exercise

| Mistake | Consequence | How to uphold the contract |
|---|---|---|
| Tenant in an optional `if` | Can widen the read scope | Always require the tenant condition from an established context |
| `${sortBy}` taking raw input | Input becomes SQL structure | Service allowlist and constant SQL in `choose` |
| `ORDER BY #{sortBy}` | Binds a value instead of selecting a column name | Choose identifiers through controlled SQL structure |
| Count writes separate filters | Total and items use different conditions | Share a fragment and test both |
| Sorting only by a non-unique column | Non-deterministic order at page boundaries | Add `id` as tie-breaker key |
| Filtering/slicing after a large `selectList` | Loads excess data | Push conditions and limits into SQL |
| Not escaping wildcards despite literal requirement | Keywords with `%` or `_` change meaning | Escape with chosen character and declare `ESCAPE` |
| Computing offset as `int` first | Can overflow | Cast before multiplying and cap the range |
| Assuming shared fragment guarantees same snapshot | Total can drift under concurrent writers | Define transaction and cache policy |
| Testing only page 0 with tiny data | Misses ties, later pages, and tenant isolation | Fixture with rows distinguishing each case |

After this exercise, the expected outcome is a search path with validated inputs, explicit dynamic SQL, lean projection, matching count and data predicates, deterministic ordering, and tests through real MyBatis. When adding new filters, add input rules, SQL fragments, test cases, and measurements for the new query combination together.
