# Criteria API for Building Structured Queries in Java

The Java Persistence API (JPA) provides the **Criteria API** to construct queries using Java objects. Instead of concatenating JPQL or SQL strings, you describe a query through structured components: data sources, attribute paths, predicates, joins, projections, groupings, and ordering. The JPA provider translates that model into statements suited to the database management system.

The Criteria API is particularly useful when queries vary based on parameters or user selections. For example, an order search screen might allow filtering by status, date range, customer, and total amount. Each filter is a condition that can be added to the query when needed. This approach embodies declarative thinking: the program describes the data to find and the conditions that must hold; the provider decides how to generate and execute the query.

## 1. Where Does the Criteria API Fit in JPA?

JPA maps Java classes to entities, attributes to columns or relationships, and provides APIs for querying data. There are three common ways to express queries:

| Approach | Characteristics | Best Suited When |
|---|---|---|
| JPQL | Object-oriented query language, usually written as strings | Queries are stable, readable, and have few variants |
| Criteria API | Builds queries using Java objects and expressions | Conditions, projections, or query structures change dynamically |
| Native SQL | Writes SQL specific to the DBMS | DB-specific features or specialized SQL control are needed |

JPQL references entities and entity attributes instead of physical table and column names. The Criteria API also operates on that object model, but represents the query structure through an API.

JPQL example:

~~~java
TypedQuery<Order> query = em.createQuery(
    "select o from Order o where o.status = :status",
    Order.class
);
query.setParameter("status", OrderStatus.PAID);
List<Order> orders = query.getResultList();
~~~

Equivalent Criteria query:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Order> cq = cb.createQuery(Order.class);
Root<Order> order = cq.from(Order.class);

ParameterExpression<OrderStatus> status =
    cb.parameter(OrderStatus.class, "status");

cq.select(order)
  .where(cb.equal(order.get(Order_.status), status));

TypedQuery<Order> query = em.createQuery(cq);
query.setParameter("status", OrderStatus.PAID);
List<Order> orders = query.getResultList();
~~~

The example uses the static metamodel with the generated `Order_` class. The next section explains how to generate and use the metamodel.

The Criteria API is a standard JPA API. Depending on the platform version, imports may use the **jakarta.persistence** namespace or the legacy **javax.persistence** namespace. The examples in this article use `jakarta.persistence`, suitable for modern Jakarta Persistence versions. The `Join.on`, `CriteriaUpdate`, and `CriteriaDelete` APIs were introduced in JPA 2.1.

Some snippets use newer Java syntax: switch expressions from Java 14, records from Java 16, and array-creating method references in `toArray` from Java 11. If a project uses an older Java version, replace switch expressions with switch statements, records with regular DTO classes, and use `predicates.toArray(new Predicate[0])`.

## 2. Basic Components of a Criteria Query

A selection query typically consists of the following components:

- **CriteriaBuilder:** creates expressions, predicates, aggregates, and query objects.
- **CriteriaQuery<T>:** describes a select query with result type `T`.
- **Root<T>:** declares the primary source entity of the query, analogous to the `FROM` clause.
- **Path<X>:** a path to an entity attribute or association.
- **Predicate:** a boolean conditional expression, typically used in `WHERE` or `HAVING`.
- **Join<Z, X>:** describes joining an association from a source entity to a target entity.
- **Selection<X> / Expression<X>:** an expression selected or evaluated in the query.
- **TypedQuery<T>:** the executable query object created once the Criteria model has been constructed.

A complete example:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Order> cq = cb.createQuery(Order.class);

Root<Order> order = cq.from(Order.class);

Predicate paid = cb.equal(
    order.get(Order_.status),
    OrderStatus.PAID
);

cq.select(order)
  .where(paid)
  .orderBy(cb.desc(order.get(Order_.createdAt)));

List<Order> result = em.createQuery(cq).getResultList();
~~~

The structure above can be read as a specification:

1. The source is the `Order` entity.
2. Only orders with status `PAID` are taken.
3. Return the full `Order` entities.
4. Sort by creation timestamp descending.

The provider translates this structure into appropriate SQL. We do not need to specify which SQL `JOIN`, index, or execution algorithm to use.

## 3. Root, Path, and the Static Metamodel

### 3.1. Root Defines the Data Source

`Root` represents an entity in the `FROM` clause:

~~~java
Root<Order> order = cq.from(Order.class);
~~~

If a query needs two independent entities, two `Root`s can be declared. However, two `Root`s produce a Cartesian product before relational conditions are applied; when traversing a mapped association, you should normally use `JOIN`.

### 3.2. Path Accesses Attributes

`Path` allows navigating from an entity to an attribute:

~~~java
Path<OrderStatus> status = order.get(Order_.status);
Path<BigDecimal> total = order.get(Order_.total);
Path<Instant> createdAt = order.get(Order_.createdAt);
~~~

These expressions carry the Java types corresponding to the attributes. Consequently, the compiler can catch many type errors at compile time, such as passing a `String` value into a comparison against a timestamp attribute.

### 3.3. Static Metamodel Increases Type Safety

Attributes can be accessed by string name:

~~~java
Path<OrderStatus> status = order.get("status");
~~~

This approach is concise, but a misspelled attribute name is only detected when the query runs. If an attribute is renamed on the entity and you forget to update the string, errors may surface late.

The static metamodel represents attributes with typed fields:

~~~java
public class Order_ {
    public static volatile SingularAttribute<Order, Long> id;
    public static volatile SingularAttribute<Order, OrderStatus> status;
    public static volatile SingularAttribute<Order, Instant> createdAt;
    public static volatile SingularAttribute<Order, BigDecimal> total;
    public static volatile SingularAttribute<Order, Customer> customer;
    public static volatile SingularAttribute<Order, String> externalReference;
}
~~~

This is an illustrative excerpt with a shortened list of attributes; other attributes used in later examples are also declared in their corresponding metamodels. In real projects, metamodel classes are usually generated automatically by the provider's annotation processor or a JPA-compatible tool. Do not maintain generated classes manually if the project already has a code-generation setup.

When using:

~~~java
order.get(Order_.status)
~~~

the compiler knows the attribute has type `OrderStatus`. Renaming or changing the attribute type can surface errors at compile time instead of waiting until query execution.

The static metamodel is valuable for complex queries or long-lived codebases. For small, rarely changing queries, string names may be simpler, provided they are thoroughly tested.

## 4. Building Predicates with CriteriaBuilder

`CriteriaBuilder` provides methods to create `Predicate` and `Expression` objects. Common conditions include:

| Meaning | Method |
|---|---|
| Equality | `equal` |
| Inequality | `notEqual` |
| Greater than / greater than or equal | `greaterThan` / `greaterThanOrEqualTo` |
| Less than / less than or equal | `lessThan` / `lessThanOrEqualTo` |
| In a set of values | `in` |
| Is NULL / is not NULL | `isNull` / `isNotNull` |
| Pattern matching | `like` |
| Combining AND / OR | `and` / `or` |
| Negation | `not` |

Example filtering by total amount range:

~~~java
Predicate minTotal = cb.greaterThanOrEqualTo(
    order.get(Order_.total),
    new BigDecimal("500000")
);

Predicate maxTotal = cb.lessThanOrEqualTo(
    order.get(Order_.total),
    new BigDecimal("5000000")
);

cq.where(cb.and(minTotal, maxTotal));
~~~

For time conditions, a half-open interval can be used to avoid overlap between consecutive intervals:

~~~java
Predicate fromInclusive = cb.greaterThanOrEqualTo(
    order.get(Order_.createdAt),
    from
);

Predicate toExclusive = cb.lessThan(
    order.get(Order_.createdAt),
    to
);

cq.where(cb.and(fromInclusive, toExclusive));
~~~

This specification means `from` is included, while `to` is excluded. If business logic requires a closed interval at both ends, use the corresponding operators.

### 4.1. AND, OR, and NOT

~~~java
Predicate paid = cb.equal(
    order.get(Order_.status),
    OrderStatus.PAID
);
Predicate shipped = cb.equal(
    order.get(Order_.status),
    OrderStatus.SHIPPED
);
Predicate highValue = cb.greaterThan(
    order.get(Order_.total),
    new BigDecimal("1000000")
);

cq.where(cb.and(cb.or(paid, shipped), highValue));
~~~

The condition means the order is either paid or shipped, and simultaneously its total exceeds one million. When expressions grow complex, name `Predicate` variables and group them clearly so readers can verify the logic easily.

### 4.2. IN

~~~java
Predicate selectedStatuses = order.get(Order_.status)
    .in(OrderStatus.PAID, OrderStatus.SHIPPED);
~~~

If the list of values comes from the user, a `Collection` can be passed:

~~~java
Predicate selectedStatuses = order.get(Order_.status)
    .in(statuses);
~~~

Decide explicitly how to handle an empty list. An unselected filter might mean "do not apply this condition"; however, an explicitly selected empty list might mean "no values are allowed". Distinguish these two cases before constructing the `Predicate`.

### 4.3. LIKE and Case-Insensitive Search

Assuming the query already has `CriteriaBuilder cb`, `CriteriaQuery<Order> cq`, and `Root<Order> order`:

~~~java
ParameterExpression<String> pattern =
    cb.parameter(String.class, "pattern");

Join<Order, Customer> customer =
    order.join(Order_.customer, JoinType.INNER);

Predicate nameMatches = cb.like(
    cb.lower(customer.get(Customer_.name)),
    pattern
);

cq.select(order).where(nameMatches);
~~~

When binding the parameter, pass the lowercased pattern, e.g. `%an%`. Case normalization and collation depend on the DBMS; if Unicode or locale-specific searching is required, establish appropriate comparison rules.

Build the search pattern from input. `Locale.ROOT` keeps case conversion independent of the host machine's default locale:

~~~java
String normalizedPattern =
    "%" + searchText.toLowerCase(Locale.ROOT) + "%";

TypedQuery<Order> query = em.createQuery(cq);
query.setParameter("pattern", normalizedPattern);
~~~

The `%` and `_` characters have special meaning in `LIKE`. If the search string comes directly from the user and is meant as plain text, escape these characters according to the chosen escape rule rather than letting them act as wildcards inadvertently.

### 4.4. NULL

Do not compare attributes against `NULL` using `equal`:

~~~java
Predicate missingReference =
    cb.isNull(order.get(Order_.externalReference));
~~~

SQL uses three-valued logic: `TRUE`, `FALSE`, and `UNKNOWN`. Regular comparisons with `NULL` generally yield `UNKNOWN`; in `WHERE`, a row is retained only when the condition evaluates to `TRUE`. The Criteria API provides `isNull` and `isNotNull` to express intent clearly.

## 5. Building Dynamic Queries from Optional Filters

A search screen often has optional parameters. Using a large JPQL string with many conditions of the form "if parameter is null, ignore it" can make the query hard to read. The Criteria API lets you add a condition only when the parameter is actually provided.

~~~java
public List<Order> searchOrders(
        EntityManager em,
        OrderStatus status,
        Instant from,
        Instant to,
        BigDecimal minTotal) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Order> cq = cb.createQuery(Order.class);
    Root<Order> order = cq.from(Order.class);

    List<Predicate> predicates = new ArrayList<>();

    if (status != null) {
        predicates.add(cb.equal(
            order.get(Order_.status),
            status
        ));
    }

    if (from != null) {
        predicates.add(cb.greaterThanOrEqualTo(
            order.get(Order_.createdAt),
            from
        ));
    }

    if (to != null) {
        predicates.add(cb.lessThan(
            order.get(Order_.createdAt),
            to
        ));
    }

    if (minTotal != null) {
        predicates.add(cb.greaterThanOrEqualTo(
            order.get(Order_.total),
            minTotal
        ));
    }

    cq.select(order)
      .where(predicates.toArray(Predicate[]::new))
      .orderBy(cb.desc(order.get(Order_.createdAt)));

    return em.createQuery(cq).getResultList();
}
~~~

Each parameter adds at most one condition. If no filters are supplied, an empty `Predicate` array is passed to `where`, which is equivalent to having no filter condition in the query.

Before executing, the method should still validate relationships between parameters. For instance, if both `from` and `to` are present, ensure `from` is less than `to`. Otherwise, the request may be invalid or return confusingly empty results.

### 5.1. Distinguishing "Filter Not Provided" from "Empty Value Selected"

For an optional attribute, there are at least three distinct meanings:

1. Parameter not passed: do not filter on the attribute.
2. Specific value passed: return only records with the corresponding value.
3. "No value yet" state selected: return only records where the attribute is `NULL`.

Do not overload a single `null` value to represent all three meanings. Use a dedicated input type or flag to indicate explicitly whether the user asked to filter for `NULL`.

### 5.2. Combining Condition Groups

Suppose a search screen allows:

- Status must belong to a selected list.
- Customer name contains a keyword.
- Total amount falls within a range.

Each `Predicate` group can be created and then combined:

~~~java
Predicate statusGroup = order.get(Order_.status).in(statuses);
Join<Order, Customer> customer =
    order.join(Order_.customer, JoinType.INNER);
ParameterExpression<String> patternParameter =
    cb.parameter(String.class, "pattern");

Predicate nameGroup = cb.like(
    cb.lower(customer.get(Customer_.name)),
    patternParameter
);
Predicate totalGroup = cb.between(
    order.get(Order_.total),
    minTotal,
    maxTotal
);

cq.select(order)
  .where(cb.and(statusGroup, nameGroup, totalGroup));
~~~

The example assumes variables `cb`, `cq`, `order`, and `em` belong to the same query; the `statuses` list is non-empty; `minTotal` and `maxTotal` are validated; and `pattern` is bound to the normalized search pattern at execution time:

~~~java
TypedQuery<Order> query = em.createQuery(cq);
query.setParameter("pattern", normalizedPattern);
~~~

If a group has multiple choices, use `OR` inside the group and `AND` across groups. This organization mirrors the logical structure of the search form.

## 6. JOIN Across Entity Relationships

The Criteria API allows joining along relationships declared on entities:

~~~java
CriteriaQuery<Order> cq = cb.createQuery(Order.class);
Root<Order> order = cq.from(Order.class);

Join<Order, Customer> customer =
    order.join(Order_.customer, JoinType.INNER);

cq.select(order)
  .where(cb.equal(
      customer.get(Customer_.region),
      "SOUTH"
  ));
~~~

The snippet joins `Order` with `Customer` via the `customer` attribute. The condition filters by the customer's `region`. The provider determines how to express the join in SQL.

### 6.1. INNER JOIN and LEFT JOIN

`INNER JOIN` retains only orders with a matching customer. `LEFT JOIN` retains left-side orders even when the customer relationship has no value or no matching row:

~~~java
Join<Order, Customer> customer =
    order.join(Order_.customer, JoinType.LEFT);
~~~

If you need to list all orders along with customer info when available, `LEFT JOIN` reflects that intent accurately. If business rules require only orders with valid customers, `INNER JOIN` is more appropriate.

### 6.2. Conditions on LEFT JOIN

When you want to keep all orders but only match customers from a specific region, place the condition in `ON`:

~~~java
Join<Order, Customer> customer =
    order.join(Order_.customer, JoinType.LEFT);

customer.on(cb.equal(
    customer.get(Customer_.region),
    "SOUTH"
));

cq.select(order);
~~~

The `ON` condition restricts which right-side rows count as matches while still preserving the left side according to `LEFT JOIN` semantics. If the region condition is placed in `WHERE`, rows without a matching customer will be eliminated because the right-side attribute is `NULL`. The result can then lose its intended outer join behavior.

### 6.3. JOIN Across One-to-Many / Many-to-Many Relationships

Suppose `Order` has an `items` collection and each `OrderItem` references a `Product`. You can join across two relationships:

~~~java
Join<Order, OrderItem> item =
    order.join(Order_.items, JoinType.INNER);

Join<OrderItem, Product> product =
    item.join(OrderItem_.product, JoinType.INNER);

cq.select(order)
  .where(cb.equal(
      product.get(Product_.category),
      "BOOKS"
  ))
  .distinct(true);
~~~

An order can have multiple items belonging to the same category. Joining a collection can cause a single `Order` to appear multiple times in the SQL result set. If the desired output is one occurrence per `Order`, `distinct(true)` states the deduplication requirement at the entity result level.

However, `DISTINCT` cannot fix an incorrect `JOIN` condition and should not be added indiscriminately. Determine the granularity of the result: per order item, per product, or per order.

## 7. Selecting Results: Entity, Attribute, Tuple, and DTO

Not every query needs to load complete entities. If a screen only displays order ID, customer name, and total amount, consider projecting only the required fields.

### 7.1. Selecting a Single Attribute

~~~java
CriteriaQuery<BigDecimal> cq =
    cb.createQuery(BigDecimal.class);
Root<Order> order = cq.from(Order.class);

cq.select(order.get(Order_.total));
~~~

The result is a list of totals instead of a list of `Order` entities.

### 7.2. Tuple

`Tuple` allows retrieving multiple expressions by alias name or position:

~~~java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Order> order = cq.from(Order.class);
Join<Order, Customer> customer =
    order.join(Order_.customer);

cq.multiselect(
    order.get(Order_.id).alias("orderId"),
    customer.get(Customer_.name).alias("customerName"),
    order.get(Order_.total).alias("total")
);

List<Tuple> rows = em.createQuery(cq).getResultList();

for (Tuple row : rows) {
    Long orderId = row.get("orderId", Long.class);
    String customerName = row.get("customerName", String.class);
    BigDecimal total = row.get("total", BigDecimal.class);
}
~~~

`Tuple` is handy when a result contains multiple columns of differing types without needing a dedicated DTO class.

### 7.3. DTO Projection

If the result is used frequently, a DTO can be defined:

~~~java
public record OrderSummary(
    Long orderId,
    String customerName,
    BigDecimal total
) {}
~~~

The Criteria API can invoke the corresponding constructor:

~~~java
CriteriaQuery<OrderSummary> cq =
    cb.createQuery(OrderSummary.class);
Root<Order> order = cq.from(Order.class);
Join<Order, Customer> customer =
    order.join(Order_.customer);

cq.select(cb.construct(
    OrderSummary.class,
    order.get(Order_.id),
    customer.get(Customer_.name),
    order.get(Order_.total)
));
~~~

Argument order and types must match the DTO constructor. Projections reduce the amount of data loaded and avoid placing managed entities into the persistence context when only reading reports.

## 8. GROUP BY and HAVING

The Criteria API supports aggregations such as `count`, `sum`, `avg`, `min`, and `max`. Example counting orders by status:

~~~java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Order> order = cq.from(Order.class);

Path<OrderStatus> status = order.get(Order_.status);
Expression<Long> total = cb.count(order);

cq.multiselect(
    status.alias("status"),
    total.alias("orderCount")
)
 .groupBy(status)
 .having(cb.ge(total, 10L));
~~~

Meaning:

- Partition orders into groups by status.
- Count the number of orders in each group.
- Retain only groups with at least ten orders.

`WHERE` filters rows before grouping; `HAVING` filters groups after aggregation. To include only orders created since the start of the year, place the date condition in `WHERE`. To show only statuses with ten or more orders, place the count condition in `HAVING`.

### 8.1. Aggregating by Customer

~~~java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Order> order = cq.from(Order.class);
Join<Order, Customer> customer =
    order.join(Order_.customer);

Expression<BigDecimal> revenue =
    cb.sum(order.get(Order_.total));

cq.multiselect(
    customer.get(Customer_.id).alias("customerId"),
    customer.get(Customer_.name).alias("customerName"),
    revenue.alias("revenue")
)
 .groupBy(
    customer.get(Customer_.id),
    customer.get(Customer_.name)
 )
 .orderBy(cb.desc(revenue));
~~~

This query produces one row per customer with matching orders. If you also want to display customers with zero orders, start from `Customer` and `LEFT JOIN` to `Order`, while handling `NULL` in aggregations according to the desired policy.

## 9. Subqueries and Correlated Queries

A subquery is a nested query inside another query. The Criteria API represents it using `Subquery<T>`.

A clear correlated example is finding customers with at least one paid order:

~~~java
CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);
Root<Customer> customer = cq.from(Customer.class);

Subquery<Integer> paidOrderExists =
    cq.subquery(Integer.class);
Root<Order> order = paidOrderExists.from(Order.class);

paidOrderExists.select(cb.literal(1))
    .where(
        cb.equal(order.get(Order_.customer), customer),
        cb.equal(order.get(Order_.status), OrderStatus.PAID)
    );

cq.select(customer)
  .where(cb.exists(paidOrderExists));
~~~

The subquery references the outer query's `Root` through the `customer` condition. This is a correlated subquery. `EXISTS` merely checks whether at least one matching order exists, so it does not duplicate `Customer` when a customer has multiple orders.

### 9.1. NOT EXISTS

To find customers with no paid orders:

~~~java
cq.select(customer)
  .where(cb.not(cb.exists(paidOrderExists)));
~~~

`NOT EXISTS` clearly expresses the absence of related records. It is often preferable to joining and filtering for `NULL` when the goal is simply checking existence.

## 10. CASE, COALESCE, and Basic Functions

`CriteriaBuilder` supports computed expressions to produce values in `SELECT` or conditions.

### 10.1. CASE

~~~java
CriteriaBuilder.Case<String> priority = cb.selectCase();

Expression<String> priorityLabel = priority
    .when(
        cb.greaterThan(
            order.get(Order_.total),
            new BigDecimal("5000000")
        ),
        "HIGH"
    )
    .when(
        cb.greaterThan(
            order.get(Order_.total),
            new BigDecimal("1000000")
        ),
        "MEDIUM"
    )
    .otherwise("NORMAL");
~~~

`CASE` classifies values across conditional branches. Branch order matters: the first matching condition determines the result.

### 10.2. COALESCE

~~~java
Expression<BigDecimal> effectiveDiscount =
    cb.coalesce(order.get(Order_.discount))
      .value(BigDecimal.ZERO);
~~~

`COALESCE` returns the first non-NULL value. The example above treats a `NULL` discount as 0. Only do this when business logic confirms `NULL` means no discount; if `NULL` indicates unknown or uncalculated, replacing it with 0 discards information.

### 10.3. String Functions and Numeric Expressions

`CriteriaBuilder` provides functions like `lower`, `upper`, `length`, `concat`, `substring`, `abs`, and arithmetic operations. They can be used to construct typed expressions:

~~~java
Expression<String> normalizedName =
    cb.lower(customer.get(Customer_.name));

Expression<BigDecimal> gross =
    cb.sum(order.get(Order_.total), order.get(Order_.shippingFee));
~~~

Some functions behave differently depending on the DBMS or column type. When using DB-specific functions, consider `cb.function` and understand both the cost and portability across DBMSs.

## 11. Query Parameters and Input Safety

User-supplied values should be passed as parameters rather than concatenated into attribute names or query strings.

~~~java
ParameterExpression<String> emailParam =
    cb.parameter(String.class, "email");

cq.select(customer)
  .where(cb.equal(customer.get(Customer_.email), emailParam));

TypedQuery<Customer> query = em.createQuery(cq);
query.setParameter("email", inputEmail);
~~~

Parameter binding helps the provider pass values with proper types and prevents input data from being interpreted as part of the query syntax.

However, parameterization does not apply to attribute names, entity names, sort directions, or operators. If the user selects a sort field, map the selection through an allowlist:

~~~java
Path<?> sortPath = switch (sortField) {
    case "createdAt" -> order.get(Order_.createdAt);
    case "total" -> order.get(Order_.total);
    case "status" -> order.get(Order_.status);
    default -> throw new IllegalArgumentException(
        "Unsupported sort field"
    );
};
~~~

Then build the `Order` using the validated direction. Never take raw field name strings from a request and feed them directly into dynamic queries.

You can apply the validated sort path and direction as follows:

~~~java
cq.orderBy(
    ascending ? cb.asc(sortPath) : cb.desc(sortPath)
);
~~~

## 12. Sorting, Pagination, and Stable Queries

`CriteriaQuery` supports sorting via `orderBy`:

~~~java
cq.orderBy(
    cb.desc(order.get(Order_.createdAt)),
    cb.asc(order.get(Order_.id))
);
~~~

Adding a unique key as a secondary criterion makes the order deterministic when multiple rows share the same `createdAt`. This is especially important for pagination.

Results can be limited via `TypedQuery`:

~~~java
TypedQuery<Order> query = em.createQuery(cq);
query.setFirstResult(offset);
query.setMaxResults(pageSize);
List<Order> page = query.getResultList();
~~~

`CriteriaQuery` does not directly hold offset and page size values; they are set on `TypedQuery` after creating the query.

Offset-based pagination can become expensive when offsets are large. Moreover, if data changes between two page fetches, rows may be duplicated or skipped. For large or frequently changing datasets, consider keyset pagination based on stable sort keys.

### 12.1. Caution When Paginating with Collection Fetch Joins

Fetch-joining a collection can generate multiple SQL rows for the same parent entity. If result limits are applied directly to a collection fetch query, the provider may have to handle it specially; some providers emit warnings, paginate in memory, or cannot guarantee expected performance.

A common approach is:

1. Query a page of parent entity IDs with stable filtering and ordering.
2. Query detailed data or fetch associations for that list of IDs.
3. Restore the order according to the ID list if the second query does not preserve the same order.

The exact choice depends on the provider and data model. Inspect the generated SQL and actual query count.

## 13. CriteriaUpdate and CriteriaDelete

The Criteria API is not just for reading data. JPA also supports `CriteriaUpdate` and `CriteriaDelete` for bulk update or delete operations.

Example updating the status of expired orders:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaUpdate<Order> update =
    cb.createCriteriaUpdate(Order.class);
Root<Order> order = update.from(Order.class);

update.set(Order_.status, OrderStatus.EXPIRED);
update.where(
    cb.equal(order.get(Order_.status), OrderStatus.PENDING),
    cb.lessThan(order.get(Order_.expiresAt), now)
);

int affected = em.createQuery(update).executeUpdate();
~~~

`CriteriaDelete` is constructed similarly:

~~~java
CriteriaDelete<AuditRecord> delete =
    cb.createCriteriaDelete(AuditRecord.class);
Root<AuditRecord> audit = delete.from(AuditRecord.class);

delete.where(cb.lessThan(
    audit.get(AuditRecord_.createdAt),
    retentionCutoff
));

int deleted = em.createQuery(delete).executeUpdate();
~~~

Bulk update/delete operations act directly on data at the query level. They do not process individual entities as when calling setters and flushing. Therefore:

- The current persistence context does not automatically synchronize with updated or deleted rows.
- Entity lifecycle callbacks and normal cascade mechanisms do not run as they do for individual entity operations.
- Consider version checking and optimistic locking; bulk updates do not automatically perform the full version-control workflow of standard entity updates.
- After a bulk operation, you may need to flush beforehand and clear or refresh the persistence context to avoid reading stale state.

Example:

~~~java
em.flush();
int affected = em.createQuery(update).executeUpdate();
em.clear();
~~~

Use bulk operations only when you understand their impact on the persistence context, cascades, auditing, and application locking mechanisms.

## 14. Reusing and Organizing Filters

When multiple screens share conditions, `Predicate` construction logic can be extracted into methods:

~~~java
private Predicate hasStatus(
        CriteriaBuilder cb,
        Root<Order> order,
        OrderStatus status) {
    return cb.equal(order.get(Order_.status), status);
}
~~~

Or create methods for groups of conditions:

~~~java
private Predicate createdBetween(
        CriteriaBuilder cb,
        Root<Order> order,
        Instant from,
        Instant to) {
    return cb.and(
        cb.greaterThanOrEqualTo(
            order.get(Order_.createdAt), from
        ),
        cb.lessThan(
            order.get(Order_.createdAt), to
        )
    );
}
~~~

Avoid over-fragmenting to the point where every expression is buried across layers of hard-to-trace helpers. The goal is to reuse clearly named business rules and keep the main query easy to read.

For complex dynamic queries, you can create an input filter specification object and translate it into `Predicate`s. If using Spring Data JPA `Specification`, remember that it is a Spring Data abstraction built atop the Criteria API, not the JPA Criteria API itself.

## 15. Criteria API and Provider Execution

The Criteria API describes query structure. A JPA provider typically performs these steps:

1. Analyze the Criteria model and validate paths, types, and associations.
2. Convert object expressions into an internal query model.
3. Translate the query model into SQL appropriate for the DBMS dialect.
4. Bind parameters and send commands to the database.
5. Convert result rows into entities, `Tuple`s, or the selected result type.

The provider may optimize parts of query generation, but physical execution plans—such as index scans, hash joins, nested loops, or sorts—are normally decided by the DBMS optimizer.

The Criteria API does not inherently make a query faster than JPQL. If two representations have identical semantics, the provider can usually generate equivalent SQL. Performance depends on query structure, indexes, statistics, row counts, pagination strategy, and actual data.

When a query is slow:

- Enable SQL logging and inspect the generated statements.
- Verify `JOIN` conditions use the right keys and cardinalities.
- Inspect the execution plan using DBMS tools.
- Check indexes, filter predicates, and sort operations.
- Measure the number of queries issued, especially when traversing lazy associations causes N+1.
- Check row multiplication when joining collections.

Do not assume a short or type-safe Criteria query naturally has a good SQL plan.

## 16. Testing Criteria Queries

A query should be tested for semantics, not merely whether it runs without throwing errors.

**Testing optional conditions:** test with no filters, with each filter individually, and with combinations of filters. Verify `AND`/`OR` logic matches requirements.

**Testing boundary cases:** empty or inverted time ranges, empty `IN` lists, `NULL` values, strings containing wildcard characters, and numeric values exactly on boundaries.

**Testing JOINs:** create parent entities with zero children, one child, and multiple children. Verify `INNER`/`LEFT JOIN` preserves the right count and result granularity.

**Testing grouping and aggregation:** use data with empty groups, a group below the threshold, and a group equal to the `HAVING` threshold. Cross-check `COUNT`, `SUM`, and `DISTINCT` against independently computed results.

**Testing pagination:** create multiple rows with identical sort values to verify the tie-breaker yields stable ordering; check for no duplicates and no skipped items when data does not change.

**Testing bulk operations:** verify affected row counts, persistence context state before/after, callbacks, versions, and transaction rollbacks according to application policy.

Run integration tests against a real DBMS or an environment compatible with the deployment dialect. In-memory mock databases may differ in data types, collation, functions, and execution plans.

## 17. When Should You Use the Criteria API?

The Criteria API is appropriate when:

- Many filters can be toggled on or off per request.
- Combinations of `AND`/`OR` or condition groups are built from configuration.
- Selected fields, aggregations, or `JOIN`s vary based on valid user needs.
- A static metamodel is desired to improve type safety during entity refactoring.
- Structured conditions need to be reused across multiple queries.

JPQL is usually more readable when queries are stable and clearly structured. Native SQL fits when vendor-specific features or physical query control not easily expressed in JPA are needed.

Do not use the Criteria API simply because any query can be written with it. A short, fixed query can become harder to read when expressed via numerous builder objects. Choose the form that conveys business intent most clearly.

## 18. Common Mistakes

**Using string attribute names everywhere.** Wrong names are only caught at runtime. Use the static metamodel when type-safety benefits are significant.

**Adding another Root for a related entity instead of JOIN.** Two `Root`s can produce a Cartesian product and sharply inflate row counts. If the relationship is already mapped, join across it.

**Overlooking optional filter semantics.** A `null` parameter may mean ignoring the filter or searching for `NULL` values; distinguish these clearly.

**Putting LEFT JOIN conditions in WHERE.** The condition can eliminate unmatched rows and defeat left-side preservation.

**Forgetting distinct when selecting entities across a collection join.** A parent entity may appear multiple times due to multiple child rows; establish result granularity before deduplicating.

**Paginating directly with a collection fetch join.** SQL results can multiply rows and cause incorrect or expensive pagination.

**Concatenating user data strings into query structure.** Bind values using `ParameterExpression`; map sort fields and attribute names through an allowlist.

**Treating bulk update/delete like regular entity updates.** The persistence context and callbacks do not synchronize via the same flow; handle flush, clear, and locking explicitly.

**Assuming the Criteria API guarantees performance.** The API constructs query structure; SQL quality and execution plans still need measurement and inspection.

## 19. Workflow for Building a Criteria Query

You can follow this sequence for a dynamic query requirement:

1. Identify the source entity and desired return type.
2. List filters, distinguishing omitted parameters from requests to match `NULL`.
3. Identify relationships requiring `JOIN` and the join type based on row retention/exclusion rules.
4. Determine result granularity: entity, single attribute, DTO, `Tuple`, or aggregated group.
5. Create `Predicate`s for each condition and combine `AND`/`OR` intentionally.
6. Bind input values; allowlist structural choices such as sort fields.
7. Add `GROUP BY`, `HAVING`, `ORDER BY`, and pagination as needed.
8. Test empty data, `NULL`, one-to-many relationships, and condition boundaries.
9. Inspect generated SQL, query count, and execution plans on realistic data.

## 20. Conclusion

The Criteria API turns a query into a structured object model composed of `Root`, `Path`, `Predicate`, `Join`, `Selection`, and aggregate expressions. This representation is particularly well suited when queries must be built dynamically from varied filters or options. The static metamodel can improve type safety; parameterization separates input values from query structure; `JOIN`, `GROUP BY`, and subqueries allow describing complex business relationships.

The Criteria API still must be used with sound data semantics: establish row granularity, handle `NULL`, avoid duplication when joining collections, paginate with deterministic ordering, and understand the effects of bulk updates/deletes on the persistence context. When a query specification is clear, the provider can translate it into appropriate SQL, while developers can test results and evaluate execution plans independently of how the query is written.
