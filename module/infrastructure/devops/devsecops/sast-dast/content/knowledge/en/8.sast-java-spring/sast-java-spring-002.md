# Detecting Insecurely Constructed SQL, JPQL, and Dynamic Queries

## 1. Why Are Dynamic Queries a Critical SAST Checkpoint?

In **Java and Spring** applications, data from HTTP requests, message queues, input files, or external services is frequently used to search and update databases. If developers **concatenate untrusted data into query syntax** instead of passing it as parameter values, the application may suffer from **SQL Injection** or similar injection flaws in ORM query languages.

Three common cases:

- **Raw SQL via JDBC/JdbcTemplate:** building an SQL string and passing it to `Statement` or SQL execution APIs.
- **JPQL/HQL via JPA/Hibernate:** constructing queries over entities with `EntityManager.createQuery(...)` or Hibernate APIs.
- **Native SQL via JPA/Spring Data:** using `createNativeQuery(...)`, `@Query(nativeQuery = true)`, or custom repositories.

Using an ORM **does not automatically grant immunity to injection**. A JPQL/HQL query built via string concatenation can still alter query semantics. Conversely, a query with dynamic parts is not necessarily vulnerable if the dynamic part is selected strictly from a **trusted structural allowlist** and untrusted values are properly bound.

In the **DEVSECOPS_SAST_DAST** module, SAST tools like **Semgrep** and **CodeQL** help inspect paths from inputs to queries before deployment; API testing and DAST such as **OWASP ZAP** add evidence from the running application. The goal is not to count every occurrence of `createQuery`, but to **distinguish controllable query construction from safe value passing**.

**Learning objectives:**

1. Recognize untrusted data sources, string-building operations, and SQL/JPQL execution points in Java/Spring.
2. Explain the differences between `Statement`, `PreparedStatement`, `JdbcTemplate`, `EntityManager`, Spring Data repositories, and the Criteria API.
3. Rewrite queries using bound parameters while safely handling elements that **cannot be bound, such as column names, sort direction, or table names**.
4. Read and verify Semgrep/CodeQL alerts, identifying false positives and false negatives.
5. Design regression tests and CI/CD controls with clear scope, evidence, and decisions.

## 2. Sources, Sinks, and Trust Boundaries

In SAST, we typically use the **source → propagation → sink** model:

| Component | Role | Example in Spring |
|---|---|---|
| **Source** | Value controllable by a user or external system | `@RequestParam`, `@PathVariable`, `@RequestBody`, headers, message payloads |
| **Propagation** | Data transmission and transformation path | Variable assignment, string concatenation, service/repository calls, return values |
| **Sink** | Location of sensitive operation | `Statement.executeQuery(sql)`, `EntityManager.createQuery(jpql)`, `createNativeQuery(sql)` |
| **Appropriate barrier/sanitizer** | Handling that prevents data from affecting syntax at a specific sink | Parameter binding via `PreparedStatement` or `Query.setParameter` |
| **Additional conditions** | Security controls not replaced by parameter binding | Authentication, authorization, tenant scoping, result limits, and query timeouts |

Processing flow example:

```mermaid
flowchart LR
    A["HTTP GET /orders?owner=..."] --> B["@RequestParam owner"]
    B --> C["OrderController"]
    C --> D["OrderService"]
    D --> E["OrderRepository"]
    E --> F{"How is the query constructed?"}
    F -- "Concatenate input into SQL/JPQL" --> G["Sink: execute/createQuery"]
    F -- "Fixed statement + bind value" --> H["Execute parameterized query"]
    G --> I["Injection risk requiring verification"]
    H --> J["Reduced value-injection risk"]
```

**Note:** This graph represents sources and sinks worth inspecting; it does not assert that all requests take the dangerous branch. A static finding still needs cross-checking against call paths, conditions, and actual library behavior.

## 3. Raw SQL with JDBC: Basic Flaws and Remediation

### 3.1. Unsafe Example: `Statement` and String Concatenation

Suppose an internal endpoint takes `ownerId` to fetch orders:

```java
// Intentionally unsafe example; dataSource is configured by the application.
public List<Long> findOrderIds(String ownerId) throws SQLException {
    String sql = "SELECT id FROM orders WHERE owner_id = '" + ownerId + "'";

    try (Connection connection = dataSource.getConnection();
         Statement statement = connection.createStatement();
         ResultSet result = statement.executeQuery(sql)) {
        List<Long> ids = new ArrayList<>();
        while (result.next()) {
            ids.add(result.getLong("id"));
        }
        return ids;
    }
}
```

The value `ownerId` becomes **part of the SQL syntax**. If it comes from a request without safe constraints, a user can alter the query condition instead of merely providing an ID. This is a key indicator SAST should detect.

Similarly, APIs like `Statement.execute(...)` and `executeUpdate(...)` can be sinks when given dynamically built SQL. Do not scan only `executeQuery(...)`, because write statements can also be affected.

### 3.2. Remediation: `PreparedStatement`

```java
public List<Long> findOrderIds(String ownerId) throws SQLException {
    String sql = "SELECT id FROM orders WHERE owner_id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, ownerId);

        try (ResultSet result = statement.executeQuery()) {
            List<Long> ids = new ArrayList<>();
            while (result.next()) {
                ids.add(result.getLong("id"));
            }
            return ids;
        }
    }
}
```

The `?` placeholder marks a **value** position. `setString(1, ownerId)` passes the value as a parameter rather than concatenating it into the statement string. Use the appropriate setter type (`setLong`, `setInt`, etc.) and handle errors/limits according to the API contract.

Crucial point during SAST review: `PreparedStatement` **does not guarantee safety** if untrusted data is concatenated into the SQL string **before** calling `prepareStatement`:

```java
// Still problematic: SQL structure was already controlled before preparing.
String sql = "SELECT * FROM orders WHERE status = '" + inputStatus + "'";
PreparedStatement statement = connection.prepareStatement(sql);
```

Therefore, a rule that merely checks whether `prepareStatement` is called is too weak. You must inspect **how the SQL string passed into the function was constructed**.

### 3.3. Using `JdbcTemplate` Properly

With Spring JDBC, pass fixed SQL and separate arguments:

```java
public List<Long> findOrderIds(String ownerId) {
    return jdbcTemplate.query(
        "SELECT id FROM orders WHERE owner_id = ?",
        (rs, rowNum) -> rs.getLong("id"),
        ownerId
    );
}
```

Unsafe patterns can still happen with `JdbcTemplate`:

```java
// Unsafe: query string depends on input before calling template.
String sql = "SELECT id FROM orders WHERE owner_id = '" + ownerId + "'";
return jdbcTemplate.queryForList(sql, Long.class);
```

**Do not classify sinks solely by class name.** A Spring API has multiple overloads; safety depends on whether the SQL is static or built from input, and whether arguments are genuinely bound.

## 4. JPQL/HQL Is Not Automatically Immune to Injection

**JPQL (Jakarta Persistence Query Language)** queries over **entities and attributes** rather than table and column names directly. **HQL (Hibernate Query Language)** is Hibernate's query language with additional capabilities. Both have query syntax and filter clauses; concatenating data into their syntax still introduces risk.

**Convention in examples:** Java class `Order` is assumed to be mapped with `@Entity(name = "PurchaseOrder")`; JPQL queries use entity name `PurchaseOrder` to avoid confusion with the `ORDER` keyword. This is only an illustrative mapping name, not a general requirement of Spring Data JPA.

### 4.1. Unsafe: Concatenating into `EntityManager.createQuery`

```java
public List<Order> findByOwner(String ownerId) {
    String jpql =
        "SELECT o FROM PurchaseOrder o WHERE o.ownerId = '" + ownerId + "'";

    return entityManager.createQuery(jpql, Order.class)
        .getResultList();
}
```

If `ownerId` comes from `@RequestParam` or an external source, it is placed between quotes in the JPQL string; this warrants injection review even though the final API is `createQuery` rather than JDBC `Statement`.

### 4.2. Safer: Named Parameters and `setParameter`

```java
public List<Order> findByOwner(String ownerId) {
    return entityManager.createQuery(
            "SELECT o FROM PurchaseOrder o WHERE o.ownerId = :ownerId",
            Order.class
        )
        .setParameter("ownerId", ownerId)
        .getResultList();
}
```

This **binds the value** to the `:ownerId` placeholder. The JPQL structure cannot be altered by the input value. You still need to authenticate the caller and filter by tenant/ownership rather than relying solely on parameterization.

When using Hibernate session APIs, the same principle applies: the HQL statement uses placeholders, and values are bound with the appropriate API. Always verify the actual Hibernate/JPA version and overload before drawing automatic conclusions from method names.

### 4.3. Native Queries: Back to Raw SQL Rules

```java
// Unsafe: SQL is constructed via string concatenation.
String sql = "SELECT * FROM orders WHERE owner_id = '" + ownerId + "'";
List<?> rows = entityManager.createNativeQuery(sql).getResultList();
```

You can switch to positional parameter binding with the appropriate JPA API:

```java
Query query = entityManager.createNativeQuery(
    "SELECT * FROM orders WHERE owner_id = ?"
);
query.setParameter(1, ownerId);
List<?> rows = query.getResultList();
```

Placeholder syntax for native queries can vary by **JPA provider, driver, and database**; verify against your project's exact stack. `createNativeQuery` does not automatically render an already-concatenated string safe.

| API | Case Flagged for Review | Safer Example |
|---|---|---|
| JDBC `Statement` | Receives SQL concatenated with input | `PreparedStatement` with placeholders and setters |
| `JdbcTemplate` | SQL concatenated from variables then passed straight to `query`/`update` | Fixed SQL + separate arguments |
| `EntityManager.createQuery` | JPQL/HQL built via string concatenation | `:name` + `setParameter` |
| `EntityManager.createNativeQuery` | Native SQL built via string concatenation | Bind values supported by the provider |
| Hibernate session query APIs | HQL with input concatenated into syntax | Bind parameters and accurate library models |

## 5. Spring Data JPA: What Is Generally Safe and What Must Be Reviewed

### 5.1. Derived Query Methods

With Spring Data JPA, a repository can define:

```java
public interface OrderRepository extends JpaRepository<Order, Long> {
    List<Order> findByOwnerId(String ownerId);
    List<Order> findByStatusAndTenantId(String status, String tenantId);
}
```

**Derived query** methods, where the framework builds conditions from the method name and passes values as parameters, generally help avoid manual SQL/JPQL string concatenation. However, that **does not guarantee proper access control**: `findByOwnerId` is only safe regarding value construction; who is authorized to call it and view which orders remains an authorization concern.

### 5.2. `@Query` with Explicit Parameters

```java
public interface OrderRepository extends JpaRepository<Order, Long> {
    @Query("SELECT o FROM PurchaseOrder o WHERE o.ownerId = :ownerId " +
           "AND o.status = :status")
    List<Order> findMatching(
        @Param("ownerId") String ownerId,
        @Param("status") String status
    );
}
```

This is a **statically defined JPQL query in an annotation**, with values bound to named parameters. Concatenating **constant strings** inside an annotation to wrap a long statement across multiple lines is not equivalent to concatenating runtime input. During SAST triage, distinguish these two cases to avoid false positives.

With `@Query(nativeQuery = true)`, the query is database SQL rather than JPQL; appropriate binding and dialect verification are still required.

### 5.3. Custom Repositories Can Reintroduce Vulnerabilities

A project using Spring Data is not immune if developers write:

```java
@Repository
public class OrderSearchRepository {
    @PersistenceContext
    private EntityManager entityManager;

    public List<Order> findByStatus(String status) {
        String jpql = "SELECT o FROM PurchaseOrder o WHERE o.status = '" + status + "'";
        return entityManager.createQuery(jpql, Order.class).getResultList();
    }
}
```

SAST must scan **custom repositories, services, query-building utilities, and adapters**—not only `JpaRepository` interfaces. Pay special attention to methods accepting `String query`, `String whereClause`, or `String orderBy` from other layers.

## 6. Dynamic Queries: Distinguishing *Values* from *Structure*

**Parameter binding** protects the **value** portions of an SQL/JPQL statement. It generally **cannot substitute table names, column names, entity properties, operators, sort directions, or an entire `ORDER BY` clause**. Therefore, "dynamic queries" should be split into two categories:

1. **Dynamic in values:** e.g., `status = :status`, `owner_id = ?`. Use parameter binding.
2. **Dynamic in structure:** e.g., choosing a sort property, data table, or operator. Use a **trusted structural allowlist**, mapping external selections to developer-defined constants, or use an appropriate structured query builder.

### 6.1. Unsafe: Putting Input Directly into `ORDER BY`

```java
// Unsafe example, even though status is bound.
String jpql = "SELECT o FROM PurchaseOrder o WHERE o.status = :status " +
              "ORDER BY " + sortBy;

return entityManager.createQuery(jpql, Order.class)
    .setParameter("status", status)
    .getResultList();
```

`sortBy` has become **query syntax**, not a value. Calling `setParameter("status", ...)` does not address this part.

### 6.2. Using an Allowlist with Fixed Values

```java
private static final Map<String, String> SORT_FIELDS = Map.of(
    "created", "o.createdAt",
    "total", "o.totalAmount",
    "id", "o.id"
);

public List<Order> search(String status, String requestedSort) {
    String sortExpression = SORT_FIELDS.get(requestedSort);
    if (sortExpression == null) {
        throw new IllegalArgumentException("Unsupported sort field");
    }

    String jpql = "SELECT o FROM PurchaseOrder o WHERE o.status = :status " +
                  "ORDER BY " + sortExpression + " ASC";

    return entityManager.createQuery(jpql, Order.class)
        .setParameter("status", status)
        .getResultList();
}
```

Input is only used to **select a trusted constant**. If descending sort is required, separately map a valid `ASC/DESC` choice; never append raw request text to the end of the query. Allowlists must be reviewed when entities/schemas change. Do not rely on "stripping a few special characters" to make arbitrary column names safe.

### 6.3. Criteria API: Building Structure via API Instead of String Concatenation

The JPA Criteria API can construct dynamic predicates while keeping values as expressions/parameters:

```java
public List<Order> findOrders(String status, String ownerId) {
    CriteriaBuilder cb = entityManager.getCriteriaBuilder();
    CriteriaQuery<Order> cq = cb.createQuery(Order.class);
    Root<Order> order = cq.from(Order.class);

    Predicate byStatus = cb.equal(order.get("status"), status);
    Predicate byOwner = cb.equal(order.get("ownerId"), ownerId);
    cq.select(order).where(cb.and(byStatus, byOwner));

    return entityManager.createQuery(cq).getResultList();
}
```

Here, `status` and `ownerId` are used as **values** in criteria expressions. Projects can use the **JPA metamodel** to avoid hardcoded property name strings; if users can supply a property name passed to `root.get(userField)`, you must still enforce an allowlist, assess business impact, and limit query complexity. The Criteria API **does not automatically solve every authorization or performance flaw**.

### 6.4. `IN`, `LIKE`, and Pagination

- **`IN`:** do not concatenate ID lists into `"IN (" + ids + ")"`. Use JPA/driver collection binding or a query builder supporting collections. Check element-count limits and empty-list edge cases.
- **`LIKE`:** bind the search keyword as a parameter; if `%` and `_` must be treated as literal characters, apply wildcard escaping appropriate for the database. **Parameter binding prevents injection**, whereas wildcard escaping controls **search semantics**—they are two distinct tasks.
- **LIMIT/OFFSET/pagination:** use pagination APIs such as `setMaxResults`, `setFirstResult`, or Spring Data `Pageable`; enforce maximum limits and deterministic ordering for sensitive data.
- **Table/column names and specialized SQL clauses:** if they must be dynamic, select from permitted internal structures; never accept raw SQL fragments over HTTP.

String concatenation **is not always dangerous**: joining two **application-controlled constant** SQL/JPQL fragments can be a valid way to assemble a query. SAST should trace the **source of the dynamic part**, not treat every `+` operator as injection.

## 7. Cross-Layer Path of a SAST Alert

A typical Spring application has multiple layers:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/search")
    List<Order> search(@RequestParam String status) {
        return service.searchByStatus(status);
    }
}
```

Suppose the service calls a custom repository that builds JPQL:

```java
@Service
class OrderService {
    private final OrderSearchRepository repository;

    OrderService(OrderSearchRepository repository) {
        this.repository = repository;
    }

    List<Order> searchByStatus(String status) {
        return repository.search(status);
    }
}

@Repository
class OrderSearchRepository {
    @PersistenceContext
    private EntityManager em;

    List<Order> search(String status) {
        String jpql = "SELECT o FROM PurchaseOrder o WHERE o.status = '" + status + "'";
        return em.createQuery(jpql, Order.class).getResultList();
    }
}
```

A tool capable of interprocedural analysis needs to recognize:

```mermaid
flowchart LR
    A["@RequestParam status<br/>source"] --> B["Controller.search"]
    B --> C["Service.searchByStatus"]
    C --> D["Repository.search"]
    D --> E["Concatenate status into JPQL"]
    E --> F["EntityManager.createQuery<br/>sink"]
```

Note that `<br/>` in the diagram is merely Mermaid line-break syntax, not Java syntax. Depending on the rule and version, a tool might not trace every call. The **call graph** connects methods, **data flow/taint** tracks values through parameters and variables, and **control-flow analysis** checks whether validation branches or early returns affect the path.

### 7.1. Signals to Prioritize When Reading Alerts

| Signal | Verification Question |
|---|---|
| `@RequestParam` / `@RequestBody` | Can the input be controlled by the caller? |
| `StringBuilder`, `String.format`, `+` concatenation | Is there an untrusted variable in the query syntax portion? |
| Custom repository/query builder | Which function actually constructs the final string? |
| `createQuery` or `createNativeQuery` | Does it take JPQL or SQL? Is the argument content constant? |
| `setParameter` or `PreparedStatement` | Which values are bound? Was any syntax already concatenated beforehand? |
| Dynamic `ORDER BY`/`WHERE` | Does input select from an allowlist or supply a structural fragment directly? |
| Role/tenant guard | Is the authorization check accurate and executed before the sink? |

## 8. Writing Semgrep Rules to Identify Locations for Review

**Semgrep** supports syntactic patterns and, depending on rulesets/modes/languages, can analyze **taint**. The rule below intentionally only **locates query creation or execution APIs**, useful for manual review without distinguishing constants from dangerous strings on its own:

```yaml
rules:
  - id: java-review-dynamic-query-entrypoints
    languages: [java]
    severity: WARNING
    message: Inspect the origin of SQL/JPQL and how parameters are bound.
    pattern-either:
      - pattern: $EM.createQuery($QUERY)
      - pattern: $EM.createQuery($QUERY, $TYPE)
      - pattern: $EM.createNativeQuery($QUERY)
      - pattern: $EM.createNativeQuery($QUERY, $TYPE)
      - pattern: $ST.executeQuery($QUERY)
```

Assuming the rule is saved in `rules/java-query-review.yml`, you can scan from the repository root:

```bash
semgrep scan --config rules/java-query-review.yml --json --output semgrep-java-queries.json .
```

**Interpret results accurately:** a pattern-based rule like this matches fixed queries, already-parameterized queries, and code within configured scope. It is a **"review entry point"** rather than a claim that "all matches are SQL Injection." It may also miss other overloads, Hibernate-specific APIs, `JdbcTemplate`, `Statement.executeUpdate`, or custom wrappers. In real projects, manage Semgrep/rule versions, test rules against positive and negative samples, and add relevant overloads.

### 8.1. Taint Rule: Finding Source–Sink Paths

A step forward is declaring HTTP input as a **source** and query creation as a **sink**. An **illustrative example, not yet a complete detector**:

```yaml
rules:
  - id: java-request-to-jpa-query-review
    languages: [java]
    mode: taint
    severity: ERROR
    message: Request data may influence the JPQL/SQL string; verification required.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: $EM.createQuery($QUERY)
      - pattern: $EM.createNativeQuery($QUERY)
```

This sample rule has notable limitations: it does not recognize `@RequestParam` via Spring MVC binding, ignores other overloads, does not distinguish a parameter passed into a **constant JPQL statement** from dynamic JPQL construction, and does not understand custom sanitizers/wrappers or multi-method paths. It only presents **a data-flow hypothesis to review**. Where needed, supplement *source/sink models, propagation, focus metavariables, and framework constraints* according to your tool version's capabilities; never arbitrarily treat any function named `sanitize` as safe for all sinks.

### 8.2. Rule Test Suite

| Case | Expected Output of an SQLi-Focused Rule | Reason |
|---|---|---|
| `Statement.executeQuery("..." + httpInput)` | Alert | Input directly affects SQL |
| `createQuery("... '" + status + "'")` | Alert | Input affects JPQL syntax |
| `createNativeQuery(sqlFromRequest)` | Alert/needs review | Depends on data flow to the string |
| `createQuery("... :status").setParameter("status", status)` | Do not conclude injection from this input | Value is bound |
| `@Query("... :status")` + `@Param` | Do not conclude injection from value parameter | Query is statically defined |
| `ORDER BY` concatenating a constant allowlist value | May need review, do not automatically flag as vulnerable | Structure is selected from a trusted set |
| Fixed query with no input | May appear in review-entrypoint rule, not an SQLi finding | No untrusted source |

Do not force a single rule to be perfect across every project. You can separate **risky-API review rules**, **taint injection rules**, and **codebase-specific dynamic query rules** to keep confidence levels clear.

## 9. CodeQL: Analyzing Paths Across Spring Controller, Service, and Repository

**CodeQL** supports querying syntactic/semantic relationships and data paths in Java/Kotlin according to provided models. For SQL/JPQL cases, analysis typically requires identifying input sources, propagation through intermediate functions, query construction sites, and relevant sinks.

Conceptual workflow:

```text
Checkout the commit under review
  -> Create CodeQL database with the right build/language configuration
  -> Run the approved security query suite
  -> Collect SARIF or reports with locations and data-flow paths (if available)
  -> Verify source -> service -> repository -> sink
  -> Inspect guards, parameterization, driver/provider, and reachability
  -> Record conclusions and add regression tests
```

When reading results:

- **Source:** Is it genuinely a `@RequestParam`, JSON body, or external source controlled by the caller?
- **Path:** Does the path pass through wrappers, `whereClause` helpers, `StringBuilder`, builders, or callbacks?
- **Sink:** Is the query execution API JDBC, JPQL/HQL, or native SQL? Does the model match the exact overload?
- **Sanitizer/barrier:** Where is parameter binding applied? Does the string passed to `prepareStatement`/`createQuery` already contain dangerous dynamic parts?
- **Feasibility:** Is the route registered, what access conditions apply, and which accounts/tenants can invoke it?
- **Impact:** What data can be exposed or altered? Are access permissions checked after binding parameters?

CodeQL does not automatically know every internal library or custom query builder. If models are missing, data-flow paths can **break**; if models are overly broad, it may report infeasible paths. Having no alerts does not mean all SQL/JPQL is protected.

For GitHub code scanning or the CodeQL CLI, choose the **action/CLI version and query pack matching the active environment**, rather than assuming one fixed command or query set for every repository. Store the tool version, language, build config, and scope alongside the report.

## 10. Distinguishing False Positives, False Negatives, and Real Issues

| Observation | Possible Interpretation | Evidence to Verify |
|---|---|---|
| Pattern rule flags `createQuery("SELECT ...")` | Overly broad alert | Query is constant; is data bound? |
| Flags `@Query` with multi-line concatenated constants | Possible false positive | Compile-time literal concatenation only, or runtime input? |
| `createQuery` uses `:status` and `setParameter` | Likely safe regarding value injection | Are there any other dynamic syntax fragments? Does provider bind properly? |
| `PreparedStatement` receives a string already containing input | **Still risky** | How was the SQL built before `prepareStatement`? |
| Query built from an `ORDER BY` allowlist | Possible false positive of an overly broad rule | Is the allowlist fixed, and are out-of-set inputs rejected? |
| No alert in custom repository | Possible false negative | Is the sink API modeled? Are call edges missing? |
| API returns an error without leaking SQL | Does not prove safety | Inspect code paths, parameterization, permissions, and data state |
| SAST finds a source–sink path | Risk hypothesis worth examining | Which input, runtime condition, actual query, and impact scope |

### 10.1. Practical Triage Workflow

1. **Read the full alert:** rule/query ID, commit, file/line, code snippet, source/sink, and framework/model.
2. **Trace the data:** from Controller/consumer to Service then Repository; mark where concatenation, formatting, or SQL assembly occurs.
3. **Classify dynamic parts:** is a value bound, or is query structure concatenated from input? If it is a column/table/sort name, is there a strict allowlist?
4. **Check all relevant branches:** does the guard execute before the sink, and does it return/throw to halt dangerous paths?
5. **Assess risk:** assets, required privileges, exposed endpoints, read/write operation type, and compensating controls.
6. **Verify in an authorized environment:** code review, unit/integration tests; DAST or API tests if applicable, with synthetic data.
7. **Close the loop:** fix the root cause, add regression tests, re-scan the exact commit; narrow suppressions require justification, owner, and expiration date.

**Tool-assigned severity** does not equate to **business risk level** or **an exploited vulnerability**. For unverified vulnerabilities, use `NEEDS_REVIEW`; for tests that cannot run due to missing environment/data, use `BLOCKED`, never record `PASS`.

## 11. Risks SAST Easily Misses When Looking Only for `+`

### 11.1. Query Generated in a Helper, Concatenated Late in Repository

```java
String filter = buildFilter(request.getParameter("status"));
String query = BASE_QUERY + filter;
entityManager.createNativeQuery(query).getResultList();
```

You must check whether `buildFilter` returns an **SQL fragment built from input** or only selects a reviewed constant clause. A rule detecting only direct string concatenation inside `createNativeQuery(...)` can miss this.

### 11.2. Data Stored in the Database and Reused Later

Initial data may arrive via a request, get saved as a report/filter name, and then in another flow get inserted into dynamic SQL. This is **second-order injection**, which can be hard to spot if SAST only taints request variables within a single method. Values read back from a database **are not automatically trusted** merely because they reside in the database. Trace their lifecycle and origin.

### 11.3. `String.format`, `StringBuilder`, and Custom Query DSLs

Concatenation does not necessarily use the `+` operator:

```java
String sql = String.format(
    "SELECT * FROM orders WHERE owner_id = '%s'", ownerId);
entityManager.createNativeQuery(sql).getResultList();
```

`StringBuilder.append`, template engines, and internal wrappers can also build queries; a rule matching literal `+` will miss them. Conversely, joining **internal constant fragments** can be completely normal. SAST needs data flow and query-builder models, not just keyword matching.

### 11.4. Injection Does Not Equal Authorization

A parameterized query can be **completely syntactically safe** yet still return every order if a `tenantId` or `ownerId` condition is missing:

```java
// Parameters are bound, but permission to view this order must still be checked.
Order order = entityManager.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.id = :id", Order.class
).setParameter("id", requestedOrderId).getSingleResult();
```

Never conclude "secure" solely because there is no SQL Injection. IDOR/BOLA testing must verify that customer A cannot read/modify customer B's orders and that tenant boundaries are enforced.

## 12. Verifying with DAST and Staging API Tests

**DAST** observes the running application and can help detect certain injection patterns, error responses, or data leaks. However, **ZAP Baseline** primarily crawls and performs passive analysis; it does not guarantee coverage of all inputs, authenticated flows, or dynamic query flaws. Active testing must be restricted to **authorized** environments with synthetic data and reset mechanisms.

### 12.1. Creating Test Data Without Real Customers

For example, a staging environment contains:

- `customer-a` in `tenant-blue`, owning `order-a`.
- `customer-b` in the same tenant, owning `order-b`.
- `customer-c` in `tenant-red`, owning `order-c`.
- Status strings `created`, `paid`, `cancelled`, and an invalid value for testing validation.

All IDs and tokens are **test environment fixtures**, never copied from production. Do not put real session cookies, tokens, or PII into logs or scan reports.

### 12.2. Test Scenarios with Concrete Oracles

```gherkin
Feature: Safe order search

  Scenario: Search by valid status
    Given account A is logged in on staging
    When A requests the list of orders with status "created"
    Then the API returns valid results within the scope A is allowed to view

  Scenario: Invalid status input
    Given account A is logged in
    When A sends a status violating the API contract
    Then the API rejects or handles it per published validation rules
    And the response contains no SQL, JPQL, stack trace, or internal secrets
    And no data changes occur outside the contract

  Scenario: Cannot access another user's order
    Given order order-b belongs to account B
    When A requests details for order-b
    Then the API denies access per authorization policy
    And returns no private information of order-b
```

These cases should be implemented as HTTP tests checking database state before/after for write-capable operations. Checking only status codes or merely observing **no SQL error messages** is **insufficient to prove injection does not exist**.

### 12.3. Using OWASP ZAP in Its Proper Role

Against an authorized staging environment:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test -r zap-report.html
```

The URL is only an example. Baseline does not replace API/JPA testing with appropriate data and roles. If running a ZAP active scan, obtain approved test authorization, time/rate limits, test credentials, and allowed endpoint scope; some active checks can generate load or alter state. After scanning, protect requests/responses, scrub tokens, and restrict artifact access.

## 13. Integrating into CI/CD and Designing Blocking Conditions

Teams can combine fast pull-request checks with deep analysis and dynamic tests:

```mermaid
flowchart TD
    A["Java/Spring pull request"] --> B["Compile, unit tests, and Semgrep"]
    B --> C["Triage new query findings"]
    C --> D{"Confirmed blocking flaw?"}
    D -- Yes --> E["Fix code: bind/allowlist + regression test"]
    E --> A
    D -- No --> F["CodeQL or deep analysis per policy"]
    F --> G["Deploy staging with synthetic fixtures"]
    G --> H["API security tests and scoped ZAP"]
    H --> I{"Meets security criteria?"}
    I -- No --> E
    I -- Yes --> J["Collect evidence and approve release"]
```

| Job | Scope and Objective | Evidence to Record | Failure Conditions |
|---|---|---|---|
| `sast-pr` | Java/Spring source, version-pinned rules/queries | Rule ID, file, commit, source–sink path if available | Tool error or finding matching blocking policy |
| `deep-analysis` | CodeQL/data flow for JDBC, JPQL, query builders | SARIF/analysis path, query and build versions | Database creation fails or mandatory scope missing |
| `security-tests` | Unit/integration tests for binding, allowlists, and authorization | Test results, fixture version, assertions | Test fails or did not run |
| `dast-staging` | Deployed app, authorized endpoints, synthetic accounts | Redacted HTTP report, URL, build, scenarios | Cannot reach environment or test auth missing |
| `release-gate` | Triaged findings, exceptions, mandatory tests | `PASS/FAIL/BLOCKED/NEEDS_REVIEW` per policy | Missing evidence, unresolved flaws, expired exceptions |

**Do not enforce a rule that "every `createQuery` fails the build"**: this causes noisy false alerts and encourages turning rules off. Instead, maintain **review rules** for sensitive APIs, **source–sink/taint rules** for risk detection, and **gates** based on risk, confidence, verification status, and defined acceptance criteria.

### 13.1. Baselines and Controlled Exceptions

Long-lived repositories may contain many legacy dynamic query locations. Record a baseline tied to commit and ruleset to identify **new findings**; do not treat legacy flaws as automatically risk-accepted. High-priority legacy issues need owners and dedicated remediation plans. If a rule misfires because a query comes from a constant set, suppression should record **rule ID, location, rationale, allowlist evidence, approver, and review date**. Avoid disabling entire rules just to manufacture a green pipeline.

### 13.2. Attributes That Must Be Stored for Reproducibility

At minimum record: `commit SHA`, JDK/Spring/Hibernate/JPA provider versions, Semgrep/CodeQL/query pack versions, rule configuration, scanned modules, staging environment, test fixtures, in-scope URLs/APIs, and triage status. If a job skips a module or fails to build a CodeQL database, clearly report the **coverage gap**, never turn it into "0 findings."

## 14. Practical Exercise: Assessing a Repository with Dynamic Queries

A team builds a Spring API to search orders by status and sort order. A reviewer observes:

```java
public List<Order> search(String status, String sortField) {
    String jpql = "SELECT o FROM PurchaseOrder o " +
                  "WHERE o.status = '" + status + "' " +
                  "ORDER BY o." + sortField;

    return entityManager.createQuery(jpql, Order.class).getResultList();
}
```

**Tasks:**

1. Point out **two distinct places** where request data can alter the JPQL statement.
2. Explain why `setParameter("status", status)` **only fixes the status part** if `"ORDER BY o." + sortField` remains.
3. Fix the code using a **named parameter** for `status` and a **fixed allowlist** for the sort attribute; if using the Criteria API instead, explain the role of each component.
4. Design at least four test cases: valid status, invalid status, out-of-allowlist sort field, and an account attempting to view another user's orders.
5. Choose a Semgrep rule to locate APIs needing review and describe how to verify a CodeQL alert if it reports a source–sink path.
6. Specify the evidence to store in CI to distinguish `PASS`, `FAIL`, and `BLOCKED`.

### 14.1. Solution Guide

`status` is concatenated into a **value position in JPQL syntax**; `sortField` is concatenated directly into an **attribute name in `ORDER BY`**. Both must be controlled appropriately:

```java
private static final Map<String, String> ALLOWED_SORT = Map.of(
    "created", "o.createdAt",
    "total", "o.totalAmount"
);

public List<Order> search(String status, String requestedSort) {
    String sortField = ALLOWED_SORT.get(requestedSort);
    if (sortField == null) {
        throw new IllegalArgumentException("Unsupported sort field");
    }

    String jpql = "SELECT o FROM PurchaseOrder o " +
                  "WHERE o.status = :status ORDER BY " + sortField;

    return entityManager.createQuery(jpql, Order.class)
        .setParameter("status", status)
        .getResultList();
}
```

To make this production-ready, you also need **role/tenant/ownership checks, valid status validation, pagination, and HTTP error handling**. Constructing a syntactically safe query does not replace other security and business controls.

## 15. Triage Checklist for SQL/JPQL Queries in Java/Spring

- [ ] Is the query **JDBC SQL**, **JPQL/HQL**, or **native SQL**? Identify the exact provider and overload.
- [ ] Which sources are untrusted: `@RequestParam`, body, headers, messages, or data read back from storage?
- [ ] How does data travel Controller → Service → Repository? Are there wrappers/aliases/query builders?
- [ ] Is SQL/JPQL built with `+`, `String.format`, `StringBuilder`, templates, or dynamic fragments?
- [ ] Are input values bound via `PreparedStatement`, `JdbcTemplate` args, `setParameter`, or an equivalent API?
- [ ] Are **values** concatenated into the query **before** `prepareStatement` or `createQuery`?
- [ ] Are dynamic elements **column/table names, `ORDER BY`, or clauses**? Is there a trusted structural mapping/allowlist?
- [ ] Do rules distinguish constant queries from runtime input, JPQL from native SQL, and specialized Spring/Hibernate APIs?
- [ ] Have false positives/negatives been checked based on source–sink, runtime conditions, and framework models?
- [ ] Do staging tests use synthetic data/accounts, with oracles for invalid values and cross-user authorization?
- [ ] Do SAST/DAST reports include commit, tool/rule version, scope, retest results, and redacted secrets/PII?
- [ ] Does CI report `BLOCKED` when scanning fails to execute, rather than treating it as `PASS` or `0 findings`?

## 16. Summary

**Detecting insecure SQL, JPQL, and dynamic queries** requires understanding both **how the query is built** and **where the data originates**. JDBC `Statement`, Spring `JdbcTemplate`, JPA `EntityManager`, and Spring Data repositories all have proper usage patterns; risk emerges when untrusted input is concatenated into **executable syntax**, including prior to calling APIs labeled "prepared" or "ORM."

In **DEVSECOPS_SAST_DAST**, use **Semgrep** to find patterns and paths requiring review, **CodeQL** to analyze data-flow relationships within supported models, and then verify through code review and **DAST/API tests** on staging with appropriate authorization. Remediate using **parameter binding for values**, **allowlists for dynamic structure**, **authorization checks**, and **regression tests**; store evidence in CI/CD, handle false positives transparently, and never equate an alert-free scan with a secure application.
