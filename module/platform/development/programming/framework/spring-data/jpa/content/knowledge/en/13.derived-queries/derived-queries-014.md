# Recognizing overly long method names and switching query mechanisms

Spring Data JPA derived queries can express a short query in a single declaration such as `findByStatus(...)`. When requirements grow to include tenant scope, time intervals, OR conditions, multiple optional filters, and sorting, the method name can become an expression harder to read than JPQL or the Criteria API itself.

When to switch query mechanisms is not decided solely by character count. A more important question is: can a reader correctly understand the result set, logical grouping, null contract, and mandatory conditions without manually decoding a long name? This lesson presents how to recognize that limit and choose the right transition in Spring Data JPA.

The examples take the Spring Data JPA 3.5 API as reference. Types like `PurchaseOrder` and `OrderStatus` represent the model described in the lesson; when applying, use your project's actual entity names and property paths.

## 1. When derived queries remain a good choice

These methods are usually easy to understand when they fit the use case:

```java
Optional<PurchaseOrder> findByOrderNumber(String orderNumber);

List<PurchaseOrder> findByStatus(OrderStatus status);

boolean existsByTenantIdAndOrderNumber(Long tenantId, String orderNumber);

Page<PurchaseOrder> findByTenantIdAndStatus(
        Long tenantId,
        OrderStatus status,
        Pageable pageable);
```

They have several favorable traits:

- Few and stable conditions.
- Short property paths without multiple ambiguous split points.
- Simple logical grouping.
- Parameter count and meaning are easy to recognize.
- Return type, pagination, or existence check matches the need.

You do not need to convert every derived method into `@Query` just for stylistic uniformity. A clear single-line method can carry lower maintenance cost than a hand-written JPQL string.

Spring Data JPA documentation also notes that declared queries fit when the parser does not support what you want to express or method names become unnecessarily complex. [Spring Data JPA 3.5: Declared Queries](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.declared-queries).

## 2. What is a long name telling you?

Suppose entity `PurchaseOrder` has attributes:

| Attribute | Illustrative type | Meaning |
|---|---|---|
| `id` | Long | Order identifier. |
| `tenantId` | Long | Organization scope. |
| `status` | OrderStatus | Order status. |
| `priority` | int | Priority level. |
| `createdAt` | Instant | Creation timestamp. |
| `totalAmount` | BigDecimal | Order total. |
| `customer.email` | String via Customer association | Customer email. |

A declaration can grow into:

```java
Page<PurchaseOrder> findByTenantIdAndStatusInAndCreatedAtGreaterThanEqualAndCreatedAtLessThanAndTotalAmountGreaterThanEqualAndCustomer_EmailContainingIgnoreCaseOrderByCreatedAtDescIdDesc(
        Long tenantId,
        Collection<OrderStatus> statuses,
        Instant fromInclusive,
        Instant untilExclusive,
        BigDecimal minimumTotal,
        String customerEmail,
        Pageable pageable);
```

Each piece may have a valid meaning, yet readers must continually assemble:

```text
tenantId
AND status IN ...
AND createdAt >= ...
AND createdAt < ...
AND totalAmount >= ...
AND customer.email chứa chuỗi, không phân biệt hoa/thường
ORDER BY createdAt DESC, id DESC
```

Length is a signal of many decisions compressed into one name. You cannot truly fix it merely by wrapping parameters across lines or abbreviating properties into cryptic words.

The underscore in `Customer_Email` helps disambiguate property traversal boundaries per the relevant convention. It is neither a condition grouping separator nor an SQL column name.

## 3. Signals to reconsider the expression

| Signal | Why it is worth reconsidering |
|---|---|
| Reviewers must dissect every keyword to understand it | Reading cost now exceeds the benefit of a short declaration. |
| Multiple `And` and `Or` mixed together | Easy to misread logical grouping. |
| Many parameters of the same type | Easy to swap positions without the compiler catching it. |
| Every new filter adds multiple similar methods | The repository is bearing the combinatorial explosion of a search screen. |
| Many optional parameters | A fixed name does not clearly express toggling each predicate on/off. |
| Deep association paths or repeated words | Property paths are hard to spot and fragile during model refactoring. |
| Need aggregates, grouping, or special reporting results | The query shape has likely outgrown the goal of derived methods. |
| Need control over fetch, count queries, or specific SQL | A method name cannot express enough of the execution contract to manage. |

A team may have a lint rule on length, yet that is a maintenance convention. It is not a universal semantic line where methods under a character count are always good and over it are always bad.

Short names can also be dangerous if they hide wrong conditions. A long name may still be acceptable if conditions rarely change and everyone understands it clearly, though you should judge by the use case and real change cost.

## 4. AND/OR is a stronger signal than character count

Consider the method:

```java
List<PurchaseOrder> findByTenantIdAndStatusOrPriority(
        Long tenantId,
        OrderStatus status,
        int priority);
```

The intended business reading might be:

```text
tenantId = T AND (status = S OR priority = P)
```

However, the parser splits on OR parts, with AND conditions inside each part. The method above expresses:

```text
(tenantId = T AND status = S) OR priority = P
```

`PartTree.OrPart` describes the structure of parts separated by OR with sub-parts joined by AND. [Spring Data Commons: PartTree.OrPart](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/parser/PartTree.OrPart.html).

Example data:

| Order | Tenant | Status | Priority |
|---|---|---|---:|
| A | 10 | PENDING | 1 |
| B | 20 | CLOSED | 9 |

When called with tenant 10, PENDING, and priority 9, an improperly grouped expression can include B in the results as well. The tenant condition no longer wraps every branch.

Do not insert the word `OpenBracket` or a made-up descriptor into the name assuming the parser understands parentheses. When explicit logical grouping is needed, switching to an approach with explicit expressions is usually far easier to review than repeating conditions to algebraically expand a method name.

This is the time to switch even if the method name is not yet overly long.

## 5. Switch to @Query when the query shape is fixed

If the use case always needs the same set of conditions, multi-line JPQL can express it directly:

```java
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
            select o
            from PurchaseOrder o
            where o.tenantId = :tenantId
              and (o.status = :status or o.priority = :priority)
            order by o.createdAt desc, o.id desc
            """)
    List<PurchaseOrder> findAttentionCandidates(
            @Param("tenantId") Long tenantId,
            @Param("status") OrderStatus status,
            @Param("priority") int priority);
}
```

The name `findAttentionCandidates` describes intent; the query expresses conditions. `@Query` frees the method from relying on decoding the whole name as a derived query. Named parameters also reduce the risk of mismatching argument positions. [Spring Data JPA: Using Query and Named Parameters](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.at-query).

Short names must not be too vague. `findData`, `getEverything`, or `search2` do not help understand the use case. Choose names tied to intent or meaningful result sets in the project.

If the result count can be large, also choose `Page`, `Slice`, or an appropriate limit. The `List` example above illustrates only logical grouping, not a recommendation to return unbounded data for every screen.

## 6. Switch to Specification when predicates vary with input

A search screen with many optional filters usually needs to build predicates from the inputs actually provided, instead of declaring a method for every combination.

With six present/absent filters, the theoretical number of combinations can reach 64. Not every app needs every combination, yet continually adding methods differing only by one `And...` segment is a sign to switch how queries are built.

Spring Data JPA provides `Specification` together with `JpaSpecificationExecutor` to construct and compose predicates over the Criteria API. [Spring Data JPA 3.5: Specifications](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/specifications.html).

### Illustrative repository and filter

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>,
                JpaSpecificationExecutor<PurchaseOrder> {
}
```

```java
import java.math.BigDecimal;
import java.time.Instant;

public record OrderFilter(
        OrderStatus status,
        Instant fromInclusive,
        Instant untilExclusive,
        BigDecimal minimumTotal) {
}
```

In this illustrative contract, null fields mean omitting the corresponding filter. Tenant scope is not part of the optional group; it is supplied separately from authenticated context or appropriate authorization checks.

### Composable predicates

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import jakarta.persistence.criteria.Predicate;
import org.springframework.data.jpa.domain.Specification;

public final class OrderSpecifications {

    private OrderSpecifications() {
    }

    public static Specification<PurchaseOrder> inTenant(Long tenantId) {
        Objects.requireNonNull(tenantId, "tenantId is required");
        return (root, query, cb) ->
                cb.equal(root.get("tenantId"), tenantId);
    }

    public static Specification<PurchaseOrder> matches(OrderFilter filter) {
        Objects.requireNonNull(filter, "filter is required");
        if (filter.fromInclusive() != null
                && filter.untilExclusive() != null
                && !filter.fromInclusive().isBefore(filter.untilExclusive())) {
            throw new IllegalArgumentException("Invalid time interval");
        }

        return (root, query, cb) -> {
            List<Predicate> predicates = new ArrayList<>();

            if (filter.status() != null) {
                predicates.add(cb.equal(root.get("status"), filter.status()));
            }
            if (filter.fromInclusive() != null) {
                predicates.add(cb.greaterThanOrEqualTo(
                        root.<Instant>get("createdAt"),
                        filter.fromInclusive()));
            }
            if (filter.untilExclusive() != null) {
                predicates.add(cb.lessThan(
                        root.<Instant>get("createdAt"),
                        filter.untilExclusive()));
            }
            if (filter.minimumTotal() != null) {
                predicates.add(cb.ge(
                        root.get("totalAmount"),
                        filter.minimumTotal()));
            }

            return cb.and(predicates.toArray(new Predicate[0]));
        };
    }
}
```

The snippet assumes properties match the types in the model table at the start of the lesson. If a compatible generated static metamodel is used, you can replace string property names for stronger type-level refactoring support.

Calling with pagination and stable sorting:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.desc("createdAt"), Sort.Order.desc("id")));

Page<PurchaseOrder> result = repository.findAll(
        OrderSpecifications.inTenant(authenticatedTenantId)
                .and(OrderSpecifications.matches(filter)),
        pageable);
```

Requires `Page`, `Pageable`, `PageRequest`, and `Sort` imports from Spring Data. `authenticatedTenantId` illustrates a scope determined by the application, not an optional field allowed to be blank in HTTP input.

Separating tenant scope does not automatically make every caller in the application safe. Entry points must still ensure mandatory predicates are not skipped and use the authorized value.

## 7. Null and optional filters do not share the same default meaning

A derived query checking equality with a null parameter, if null is permitted by the call contract, can be translated into `IS NULL`. It does not automatically mean "omit this condition." [Spring Data JPA: Supported Query Keywords](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.query-creation).

Therefore, switching from:

```java
findByStatus(status)
```

to a Specification that omits the predicate when status is null can change the result set:

```text
Cũ: tìm những đơn có status IS NULL
Mới: không lọc status
```

That is a behavioral change, not merely a syntactic refactor.

A filter design should explicitly document:

| Input | Possible differing interpretations |
|---|---|
| null | Omit filter, search IS NULL, or reject request. |
| Empty string | Search empty, omit filter, or validation error. |
| Empty collection | No results, no filter, or invalid input. |
| Interval missing one bound | Half-bounded search or reject per business rules. |
| Date-time without clear timezone | Normalize according to data contract. |

Do not let the provider or a new `if` statement accidentally choose on behalf of business rules. When switching query mechanisms, preserve or deliberately change the contract with corresponding test evidence.

## 8. When not to turn @Query into a giant optional-condition string

A query can use the pattern:

```text
(:status is null or o.status = :status)
```

for an optional condition. With many fields, the query string can again become a long expression that is hard to review, carries unnecessary joins, and has many OR branches.

This is not wrong by default. If conditions are few, stable, and the database produces good plans, it may be clear enough. Still, check:

- Is the logical grouping easy to read?
- Does every null follow the same convention?
- Are query plans for important input combinations sound?
- Do unnecessary joins remain even when the corresponding filter is unused?
- Does the count query carry the same semantics?

Do not assume Specifications are always faster than JPQL strings with optional predicates. The first goal is expressing the logic accurately; performance requires inspecting SQL and execution plans on representative data.

If a Specification itself turns into a hundred-line Criteria method, continue splitting meaningful predicates or switch to a suitable fragment/query builder. Merely switching expression languages does not automatically make a design simpler.

## 9. Other options and when to use them

| Query approach | Best fit | Considerations |
|---|---|---|
| Derived query | Short, stable conditions with clear property paths. | Limited expressiveness and length. |
| JPQL via @Query | Fixed queries needing clear logical grouping or joins/aggregates. | Keep query string, parameters, and entity model in sync. |
| Specification / Criteria API | Dynamic predicates composed from filters. | Control joins, distinct, count, and Criteria complexity. |
| Querydsl | Want type-safe query expressions via generated metamodel. | Dependencies, annotation processors, and integration versions. |
| Custom repository fragment | Need custom query flows or execution mechanisms. | Responsibility for mapping, transactions, and resources. |
| Native SQL | Need database-specific features or optimizations. | Dialect, result mapping, count, and migrations. |
| Query by Example | Simple searches fitting the example/matcher model. | Does not replace all OR, range, or complex query needs. |

Spring Data JPA documentation allows moving to custom implementations when declarative techniques fall short, enabling direct work with EntityManager or other query tools. [Spring Data JPA: Other Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html#jpa.query-methods.at-query.other).

Do not pick native SQL solely because a method name got long. If the problem is simply expressing parentheses for three predicates, JPQL is usually enough. Native queries need a reason tied to data shape, database features, or execution control.

## 10. Projections and result shapes can be a reason to switch

A list screen may only need ID, created date, and total amount. If it loads whole entities and accesses multiple associations to build the response, shortening the query name has not solved the real read problem.

You may need a query returning a projection or DTO with only the needed columns and aggregates. Spring Data JPA supports projection models, though mapping and query rewriting have their own rules. [Spring Data JPA 3.5: Projections](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html).

Requirements like the following should usually be expressed with explicit queries or specialized mechanisms:

- Total revenue by month and status.
- Selecting orders whose line count exceeds a threshold.
- Fetching the latest record per group.
- Returning a multi-aggregate report.
- Using subqueries or database-specific SQL features.

Do not force every kind of report into a method name simply because the repository interface allows declaring another method. First decide whether the result should be a managed entity, DTO, or scalar.

## 11. Sorting, pagination, and count are also part of the contract

A long name might contain `OrderByCreatedAtDescIdDesc`. When sorting is a caller choice, you can move that part into `Sort` or `Pageable` instead of creating multiple methods differing only by ordering suffix.

However:

- Business-mandatory ordering must be preserved intentionally.
- When paginating, include a stable tie-breaker if the primary field can have ties.
- Do not let external input freely pick arbitrary sensitive properties or expensive join paths.
- Do not change `Page` to `List` and slice pages in memory just to shorten the signature.

A `Page` may require an additional total-count operation. With complex joins or native queries, the count query must reflect the exact same result set. A query returning the right content with a wrong `totalElements` is still a pagination contract bug.

Do not add collection fetch joins to every new query to "optimize" without checking cardinality and pagination. Row multiplication from joins, distinct, and count must be handled together in query design.

## 12. Changing syntax does not automatically make queries faster

A short derived query and a hand-written JPQL query can produce equivalent SQL. Proxy overhead or a long method name is not by default why the database is slow.

Factors usually far more worth measuring:

- Do conditions leverage appropriate indexes?
- Are functions applied to columns or leading wildcards used?
- Do joins multiply row counts?
- Is a larger graph loaded than needed?
- Are count queries and pagination suited to data size?
- Is there an N+1 problem when the service processes results?

Switching to an explicit query helps you see and control the expression, yet does not replace evaluating SQL and execution plans on representative data. Conversely, keeping a derived query does not mean giving up optimization if the query remains clear and the SQL meets needs.

Do not choose syntax via a blanket ranking such as "native is always fastest" or "Specifications are always slow." Compare actual queries against relevant data and deployment conditions.

## 13. Refactoring workflow without unintended semantic changes

### Step 1: rewrite the contract as an explicit expression

Before changing code, write down:

```text
Phạm vi bắt buộc
AND (nhóm lựa chọn)
AND khoảng thời gian [from, until)
AND những filter được bật
ORDER BY ...
```

Document null handling, empty collections, string matching, and result types. If people interpret the current method differently, resolve that ambiguity before changing forms.

### Step 2: pick the tool matching the query shape

Fixed query mainly needing clear logic: consider JPQL. Dynamic filters needing composable predicates: consider Specifications or an appropriate builder. Custom execution control and mapping: consider fragments. Do not switch to a heavier mechanism than the problem requires.

### Step 3: migrate one bounded use case

Keep clear business names and a defined call site. If a parallel phase is needed for comparison, control data and cost; do not keep two nearly identical query sets indefinitely without knowing which is authoritative.

### Step 4: verify data at the boundaries

Pay special attention to:

- AND/OR and mandatory scope conditions.
- Included vs. excluded interval endpoints.
- Nullable associations and join types.
- Null, empty strings, and empty collections.
- Sorting when multiple records share the leading sort field.
- Element counts, totals, and projections.

### Step 5: inspect SQL and operational impact

Review actual queries, query counts, and plans when needed. Confirm transactions, fetches, and result mappings remain suitable. Only update assertions to make tests pass if the new contract was deliberately accepted, never to mask an accidental change.

## 14. Semantic changes that are easily overlooked

| When refactoring | Risk |
|---|---|
| Changing `Between` to `>=` and `<` | `Between` is typically inclusive at both ends, while the new interval excludes the upper bound. |
| Changing null equality to omitting predicate | Result set may expand significantly. |
| Changing property traversal to explicit join | Inner/left join may alter whether records without associations are kept. |
| Changing `Containing` to hand-written LIKE | Escaping rules for `%`, `_`, and wildcards may differ. |
| Changing `IgnoreCase` to Java string handling | Database collation, locale, or expressions may not be equivalent. |
| Dropping `Distinct` or adding it arbitrarily | Row counts, duplicate entities, projections, and totals may differ. |
| Dropping fixed sorting | Paginated results may become unstable or change order. |
| Merging all methods into one `search` | Mandatory business conditions may become optional. |

Spring Data sanitizes arguments for some string contains/starts/ends derived predicates. Therefore, a hand-written JPQL LIKE needs evaluation with inputs containing wildcard characters, not just ordinary words. [Spring Data JPA: Query Lookup and LIKE Handling](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html).

If a change is intentional, document it as a behavior change. If purely refactoring, preserve these rules equivalently within the committed use-case boundaries.

## 15. Test data should expose logic errors

A dataset where every record has the same tenant, same status, and mid-range dates will miss many bugs.

Include control groups:

| Data group | Bug it can catch |
|---|---|
| Record of another tenant matching OR branch | Missing scope on one branch. |
| Dates equal to `from` and `until` | Wrong boundary inclusion/exclusion. |
| Two records with same `createdAt`, different ID | Sort missing tie-breaker. |
| Record without customer | Change caused by join type. |
| Strings containing `%` or `_` | LIKE wildcard/escape behavior changed. |
| Null and non-null status | Null contract changed when switching query style. |
| Empty filter collection | Undefined empty-collection policy. |
| Multiple child rows for one parent | Join row multiplication, distinct, and count. |

These tests must execute the real query mechanism with proper persistence tests. Mocking a repository to return a canned list cannot test the parser, JPQL, Criteria, or SQL you just changed.

You do not need tests locking every literal character of generated SQL unless the contract demands it. Verify result sets and semantic boundaries first, then use SQL/plan observation for separate performance goals.

## 16. A short decision tree

```text
Điều kiện ít, ổn định và tên rõ?
    |
    +-- Có -> giữ derived query
    |
    +-- Không
          |
          +-- Query cố định cần rõ nhóm logic/join?
          |       -> JPQL @Query
          |
          +-- Filter thay đổi theo input?
          |       -> Specification hoặc builder phù hợp
          |
          +-- Kết quả báo cáo hoặc projection riêng?
          |       -> Query tường minh theo hình dạng kết quả
          |
          +-- Cần tính năng database/luồng thực thi đặc biệt?
                  -> Fragment và công cụ truy vấn phù hợp
```

Branches can be combined within one project. You do not have to choose a single approach for all repositories. What needs consistency are the criteria, where mandatory conditions live, and how contracts are tested.

## 17. Check your understanding

**Is a method exceeding a character count wrong by default?**

No. Length is a maintenance signal; weigh readability, logical grouping, stability, and rate of change.

**Are short names always clearer?**

No. A short name with wrong AND/OR grouping or missing mandatory scope is still dangerous. A short business name is only good when the underlying expression is clear.

**Should a screen with many optional filters keep adding methods for every combination?**

As combinations and maintenance cost grow, evaluate predicate composition mechanisms. Do not wait until every combination has a method before switching.

**Does switching to @Query automatically make a query faster?**

No. Performance depends on SQL, plan, data, fetching, and result usage; declaration syntax alone gives no speed guarantee.

**If null meant IS NULL in the old query, is switching to omitting the filter a pure refactor?**

No. It can change the result set and must be decided and tested as a behavior change.

**Why is data from another tenant needed when testing OR expressions?**

To catch scope conditions that do not enclose every branch. Single-tenant data can hide this bug completely.

**Should one very short search method be used for every business flow?**

Not by default. An overly general API can make mandatory conditions optional and obscure each use case's intent.

Derived method names should help readers understand the query with minimal decoding. When conditions and contracts require a clearer expression, switching the query mechanism is a persistence-layer design step: choose a tool that fits, preserve semantic boundaries, and verify results on data capable of exposing bugs.
