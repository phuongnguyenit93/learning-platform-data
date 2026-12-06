# Validation, Parameterized Queries, and Preventing Injection

## 1. Problem: Valid Input Does Not Guarantee a Safe Query

An API `GET /api/orders?status=CREATED&q=...&sort=createdAt` concatenates **q** directly into WHERE and **sort** into ORDER BY. If user data is interpreted as **SQL syntax**, it can lead to out-of-scope queries, altered statements, or data corruption.

Blocking quotes is insufficient and can reject legitimate names. **PreparedStatement** binds values, **not column names or ORDER BY directions**. You need **validation, binding, and allowlisting for dynamic syntax**.

This lesson belongs to the **Authorization and Security** chapter of the **INTEGRATION_API_REST** module, connecting resources/URIs, HTTP methods/status codes, data, pagination, caching, idempotency, OpenAPI, security, errors, and Java/Spring. The focus is **from HTTP input safely to the DB**.

**Objectives:**

- Distinguish **input validation**, **query parameterization**, **dynamic syntax allowlisting**, and **output-context encoding**.
- Design validation for path/query/body, business rules, and DB constraints with consistent HTTP errors.
- Write Java/Spring queries using **PreparedStatement, NamedParameterJdbcTemplate, and JPA parameters** without concatenating user input into SQL.
- Safely handle **LIKE**, **ORDER BY**, **IN** lists, tenant scope, and DB errors.
- Test injection, access control, and resource limits against a real stack.

## 2. Threat Model and Three Trust Boundaries

~~~mermaid
flowchart LR
    C["Client: path/query/header/JSON"] --> H["HTTP parser + DTO validation"]
    H --> S["Service: business rules + authorization"]
    S --> R["Repository: fixed SQL structure + bound values"]
    R --> D[("Database: least-privilege account")]
    H --> E["Problem Details"]
    S --> E
    R --> E
~~~

**All data outside a trust boundary is untrusted**: URLs, JSON, headers, webhooks, CSVs, and even previously stored data. Authentication **does not** turn input into trusted SQL syntax.

| Layer | What to control | If skipped |
| --- | --- | --- |
| **HTTP parsing / DTO** | Type, length, range, format, request size. | Malformed input causes errors, wastes resources, or breaks contract. |
| **Service / domain** | Cross-field rules, state, actor, tenant, quotas, ownership. | BOLA, mass assignment, rule violations despite safe SQL. |
| **Repository / DB** | Bound values, allowlisted identifiers, transactions, DB privileges, constraints. | SQL injection, cross-tenant queries, races/invariant violations. |

**Validation does not replace binding**, even for already-validated data. **Binding does not replace authorization**: omitting a tenant filter still leaks data. **HTML escaping does not replace SQL binding**.

### 2.1. Injection Is Mixing Data and Syntax

Unsafe example:

~~~java
String sql = "SELECT id FROM orders WHERE note = '"
        + requestNote + "'";
~~~

With **x' OR '1'='1**, data is injected as query syntax.

Replace with placeholders and binding:

~~~java
String sql = "SELECT id FROM orders WHERE note = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, requestNote);
~~~

The driver binds requestNote as a **value**, including quotes/Unicode; never hand-escape SQL via string manipulation.

## 3. Input Validation per the REST Contract

### 3.1. Check the Right Thing

| Input | Example constraint | Layer |
| --- | --- | --- |
| **Path ID** | Valid UUID, resource exists/accessible. | MVC binder + service. |
| **status** | Only CREATED, PAID, CANCELLED. | Enum/DTO allowlist. |
| **q** | Non-null if required; max 80 chars; valid name/note characters allowed. | DTO validation; separate SQL LIKE binding. |
| **limit** | Integer 1–100. | DTO/Bean Validation + bound LIMIT query. |
| **sort/direction** | Public column and ASC/DESC defined by server. | Enum allowlist before building ORDER BY. |
| **totalMinorUnit** | >= 0, within numeric range and business rules. | Bean Validation + service + DB CHECK. |
| **tenant/order owner** | Matches verified identity and real permissions. | Security + service/repository. |

**Three layers:** syntactic (JSON, UUID, enum, length), semantic (state, currency, ownership), and invariants/concurrency (unique, CHECK, transactions, optimistic locking).

Do not apply alphanumeric-only regexes to every field; Unicode, apostrophes, and hyphens can be valid. **Validate by business rules, not character blacklists**.

### 3.2. Bean Validation for JSON Bodies

~~~java
import java.util.UUID;
import jakarta.validation.constraints.*;

record CreateOrderRequest(
        @NotNull UUID customerId,
        @NotNull @PositiveOrZero Long totalMinorUnit,
        @Size(max = 200) String note) {}

record OrderDto(UUID id, String status, long totalMinorUnit) {}
~~~

**Long** distinguishes a missing field from 0; @NotNull, @PositiveOrZero, and @Size validate shape but **do not check permissions for customerId**.

### 3.3. Spring MVC Controller Handling Query + Body

~~~java
import java.net.URI;
import java.util.UUID;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

enum OrderStatus { CREATED, PAID, CANCELLED }
enum SortField { createdAt, totalMinorUnit }
enum SortDirection { asc, desc }

record OrderSearch(
        @NotNull OrderStatus status,
        @Size(max = 80) String q,
        @NotNull SortField sort,
        @NotNull SortDirection direction,
        @Min(1) @Max(100) int limit) {}

interface OrdersService {
    java.util.List<OrderDto> searchAuthorized(
            String actor, OrderSearch search);
    OrderDto createAuthorized(String actor, CreateOrderRequest command);
}

@RestController
@RequestMapping("/api/orders")
class OrdersController {
    private final OrdersService orders;
    OrdersController(OrdersService orders) { this.orders = orders; }

    @GetMapping
    java.util.List<OrderDto> list(
            @Valid @ModelAttribute OrderSearch search,
            java.security.Principal principal) {
        return orders.searchAuthorized(principal.getName(), search);
    }

    @PostMapping
    ResponseEntity<OrderDto> create(
            @Valid @RequestBody CreateOrderRequest input,
            java.security.Principal principal) {
        OrderDto result = orders.createAuthorized(
                principal.getName(), input);
        return ResponseEntity.created(
                URI.create("/api/orders/" + result.id())).body(result);
    }
}
~~~

**Spring Boot 3/Spring MVC pattern** requiring starter-validation, service/repository, advice, and Security. @ModelAttribute binds enums to reject invalid sorts; @Valid validates command objects.

**@Valid is not authorization**: the service must take actor/tenant from authentication and verify permissions on customerId/resource.

### 3.4. Where Does Validation End?

Also cap **body size, multipart parts, JSON depth, timeouts, and media types**; at the DB use **NOT NULL, CHECK, UNIQUE, and foreign keys** to enforce invariants.

## 4. HTTP Responses When Input or Permissions Are Invalid

| Case | Common status | Responsibility |
| --- | --- | --- |
| Invalid path UUID, invalid query enum, unparseable JSON | **400 Bad Request** | MVC binding/message converter. |
| Unsupported JSON media type | **415 Unsupported Media Type** | HTTP content negotiation. |
| Body exceeds limit | **413 Content Too Large** | Server/gateway upload limits. |
| Syntactically valid DTO violating input rules | **400 or 422** per API contract | Domain validation. |
| Missing valid credentials | **401 Unauthorized** | Spring Security authentication. |
| Authenticated but unauthorized | **403 Forbidden**; optionally 404 to hide existence | Security/domain authorization. |
| Unique/state/version violation or conflict | **409 Conflict / 412 Precondition Failed** per contract | Transaction/optimistic concurrency. |
| SQL syntax/DB failure due to bug | Appropriate **5xx**, safe logging | Server, do not blindly map to 400. |

Validation errors should expose safe fields/codes, **never leaking SQL, stack traces, tokens, or tenant data**; standardize 400/422 in OpenAPI.

**Problem Details (RFC 9457)** example:

~~~http
POST /api/orders HTTP/1.1
Authorization: Bearer <redacted>
Content-Type: application/json

{"customerId":"22222222-2222-4222-8222-222222222222","totalMinorUnit":-1}

HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.com/problems/validation-failed",
  "title":"Validation failed",
  "status":400,
  "detail":"Request contains invalid input.",
  "errors":[{"field":"totalMinorUnit","code":"PositiveOrZero"}]
}
~~~

**errors is an application extension**, not a mandatory RFC 9457 field; 422 must be explicitly defined in the contract.

### 4.1. Spring @RestControllerAdvice for DTO Errors

~~~java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
class InputProblemAdvice {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidBody(
            MethodArgumentNotValidException ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST, "Request contains invalid input.");
        problem.setTitle("Validation failed");
        problem.setType(URI.create(
                "https://api.example.com/problems/validation-failed"));
        return ResponseEntity.badRequest()
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
~~~

This snippet catches only **@RequestBody @Valid** errors; query/type mismatches and domain errors require separate handlers/ResponseEntityExceptionHandler. **Never echo sensitive rejectedValue values**.

## 5. Parameterized Queries: Data Must Never Become SQL

### 5.1. Unsafe vs. Safe Queries

**Wrong:**

~~~java
String sql = "SELECT id FROM orders WHERE tenant_id = '"
        + tenantId + "' AND status = '" + status + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);
~~~

**Right:**

~~~java
String sql = """
        SELECT id, status, total_minor_unit
        FROM orders
        WHERE tenant_id = ? AND status = ?
        """;
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setObject(1, trustedTenantId);
    statement.setString(2, requestedStatus);
    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            // Map columns to DTO; do not log sensitive values.
        }
    }
}
~~~

Bind both the authorized trustedTenantId and validated requestedStatus. **? represents a value, not a column/table name or WHERE clause**.

Avoid custom helpers that substitute placeholders via string concatenation; keep SQL structure fixed and avoid hand-escaping per dialect.

### 5.2. A PreparedStatement Cannot Rescue Earlier SQL Concatenation

~~~java
// Dangerous: orderBy comes from a query parameter and is concatenated directly.
String sql = "SELECT id FROM orders WHERE tenant_id = ? ORDER BY "
        + orderBy;
PreparedStatement ps = connection.prepareStatement(sql);
ps.setObject(1, trustedTenantId);
~~~

**Binding tenant does not save ORDER BY**. ? represents a value, not an identifier; use a **server-side allowlist** (Section 6).

### 5.3. JPA/Hibernate Does Not Automatically Make Concatenated Native SQL Safe

**Correct with bound parameters:**

~~~java
TypedQuery<OrderEntity> query = entityManager.createQuery(
        "select o from OrderEntity o " +
        "where o.tenantId = :tenant AND o.status = :status",
        OrderEntity.class);
query.setParameter("tenant", trustedTenantId);
query.setParameter("status", status);
~~~

**Wrong when concatenating raw JPQL/native queries:**

~~~java
String jpql = "select o from OrderEntity o where o.note = '"
        + noteFromRequest + "'";
entityManager.createQuery(jpql, OrderEntity.class);
~~~

**ORMs do not eliminate injection** when concatenating raw JPQL/native SQL/ORDER BY. Use named parameters, Criteria/Querydsl with binding, and allowlisted sorting; **@Query** must also bind values.

## 6. Safe Dynamic Queries with Spring NamedParameterJdbcTemplate

Example: search orders by tenant, status, and note; sort by **createdAt/totalMinorUnit**, asc/desc, limit 100. **ORDER BY is dynamic syntax**, not bindable as a value.

Proper strategy:

1. **Values** such as tenantId, status, pattern, and limit are **bound**.
2. **Identifiers / SQL keywords** such as column names and ASC/DESC are chosen from a **constant allowlist**.
3. **Conditional clauses** are toggled by server-controlled code branches; never insert caller-supplied WHERE fragments directly.
4. Results must include a **unique sort tie-breaker** such as id so ordering stays deterministic when multiple records share created_at.

### 6.1. Complete Illustrative Repository

~~~java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class OrderSearchRepository {
    private final NamedParameterJdbcTemplate jdbc;

    OrderSearchRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    List<OrderDto> findForTenant(UUID tenantId, OrderSearch filter) {
        // These are server-defined strings, never raw input.
        String sortColumn = switch (filter.sort()) {
            case createdAt -> "created_at";
            case totalMinorUnit -> "total_minor_unit";
        };
        String direction = switch (filter.direction()) {
            case asc -> "ASC";
            case desc -> "DESC";
        };

        StringBuilder sql = new StringBuilder("""
                SELECT id, status, total_minor_unit
                FROM orders
                WHERE tenant_id = :tenantId
                  AND status = :status
                """);

        var args = new MapSqlParameterSource()
                .addValue("tenantId", tenantId)
                .addValue("status", filter.status().name())
                .addValue("limit", filter.limit());

        if (filter.q() != null && !filter.q().isBlank()) {
            sql.append("""
                     AND LOWER(note) LIKE LOWER(:pattern) ESCAPE '!'
                    """);
            args.addValue(
                    "pattern", "%" + escapeLike(filter.q()) + "%");
        }
        sql.append(" ORDER BY ")
                .append(sortColumn).append(" ")
                .append(direction)
                .append(", id ").append(direction)
                .append(" LIMIT :limit");

        return jdbc.query(sql.toString(), args,
                (rs, rowNumber) -> new OrderDto(
                        rs.getObject("id", UUID.class),
                        rs.getString("status"),
                        rs.getLong("total_minor_unit")));
    }

    private static String escapeLike(String raw) {
        return raw.replace("!", "!!")
                  .replace("%", "!%")
                  .replace("_", "!_");
    }
}
~~~

**Assumptions:** PostgreSQL with UUID id/tenant_id, status, note, total_minor_unit, created_at. **LIMIT :limit** and **ESCAPE '!'** depend on the dialect. Requires Section 3 DTOs, datasource/transactions; production adds pagination and EXPLAIN.

**Characteristics:** ORDER BY concatenates only switch literals, while all request values are bound. LIKE **escapeLike** turns %, _, and ! into literals; separate binding prevents SQL injection. **LOWER(note)** and leading-% patterns can incur high query cost, requiring suitable indexes/trigrams/full-text search plus time/size caps.

### 6.2. Why Not Use Regex to "Filter SQL"?

**O'Connor** or **' OR 1=1 --** can still be valid pattern data. There is no need to forbid quotes as long as SQL **never interprets data as code**.

### 6.3. ORDER BY, Tables, Columns, and Directions Cannot Be Bound

~~~java
// Unsafe:
String sql = "SELECT * FROM orders ORDER BY " + sortFromRequest;

// Also does not work as expected: ? is a value, not a column name.
String sql2 = "SELECT * FROM orders ORDER BY ?";
~~~

Table names, columns, operators, JSON paths, or sort directions use **enums/allowlists**; out-of-list inputs return **400**. Limit sort keys and add a unique tie-breaker.

### 6.4. IN Lists, Optional Queries, and Batches

**status IN (...)** lists require one placeholder per value depending on the library, or collection binding support. With Spring **NamedParameterJdbcTemplate**:

~~~java
String sql = "SELECT id FROM orders "
        + "WHERE tenant_id = :tenantId AND status IN (:statuses)";
var params = new MapSqlParameterSource()
        .addValue("tenantId", trustedTenantId)
        .addValue("statuses", List.of("CREATED", "PAID"));
var ids = jdbc.queryForList(sql, params, UUID.class);
~~~

NamedParameterJdbcTemplate **expands the list into placeholders** and binds each value. Check for empty lists/parameter limits; never concatenate elements into SQL.

## 7. Validation Does Not Replace Resource/Tenant Authorization

Even if the repository query always includes **tenant_id = :tenantId**, if tenantId comes directly from the caller's query, BOLA remains:

~~~java
// Wrong: caller chooses tenant without server authorization check.
UUID tenantId = UUID.fromString(request.getParameter("tenantId"));
return repository.findForTenant(tenantId, filter);
~~~

**Right:** the service obtains identity from **Spring Security**, maps it, and verifies tenant membership before calling the repository. Postgres RLS can add defense-in-depth, without replacing application-level authorization.

### 7.1. Syntactically Valid Queries Can Still Leak Data

PreparedStatement **does not stop** missing tenant filters, DTO field leaks, mass assignment, race conditions, or overly privileged DB accounts.

Apply **DB least privilege**, separate DTOs, transactions/constraints, and authorization; unauthorized access returns **403/404**, not 200.

## 8. Injection Beyond SQL: Same Principle, Different Mechanisms

**Parameterization must match the target context.** A PreparedStatement protects only SQL queries, not HTML, shells, logs, or template expressions.

| Risk type | Dangerous pattern | Prevention |
| --- | --- | --- |
| **SQL/JPQL injection** | Concatenating q into WHERE, sort into ORDER BY. | Bind values + allowlist identifiers. |
| **NoSQL injection** | Accepting raw Mongo query JSON from clients and executing it. | Build typed DSL/schema, fix operators, bind data; restrict filters. |
| **OS command injection** | Concatenating filenames/input into a shell command. | Avoid shells; use library APIs and ProcessBuilder with separate argv, allowlist executables/options. |
| **Template/expression injection** | Evaluating client-supplied Thymeleaf/SpEL expressions. | Never evaluate templates/expressions from input; use trusted templates, pass data only as variables. |
| **Cross-site scripting (XSS)** | Rendering order notes into HTML unescaped. | Output encoding **matching HTML/JS/URL context**, sanitizer if rich HTML is intentional, CSP as defense-in-depth. |
| **CRLF/log/header injection** | Writing raw newlines/tokens into logs or HTTP headers. | Validate header structure, enforce limits, structured logging/redaction, safe HTTP libraries. |
| **Path traversal** | Concatenating client filenames into storage paths. | Server-generated storage keys, canonical path confinement, allowlisted file types. |
| **SSRF** | API accepts URLs and server makes direct HTTP requests. | Allowlist origins, block private/link-local targets, guard redirects and DNS rebinding per threat model. |

**Injection prevention is not a single shared sanitize function.** For instance, HTML-escaping quotes before storing in the DB corrupts data; SQL binding is what belongs at query time. Data is stored with **intact valid semantics** and encoded **when placed into each output context**. If users can submit rich-text HTML, policy-based HTML sanitization is a separate concern.

### 8.1. Canonicalization and Multi-Layer Decoding

Gateways may URL-decode, and frameworks process paths/queries again; if code explicitly decodes once more, a percent-encoded character can change meaning after validation. **Choose one canonical representation**, decode only at a defined layer, and validate the exact value actually used. Avoid blacklisting URL patterns before decoding and then decoding again downstream.

Unicode normalization and case matching must follow per-field policies; never blindly strip inputs to ASCII or remove Vietnamese diacritics. For filenames, paths, and URLs, canonicalization also involves filesystem/network boundaries beyond length checks.

### 8.2. Output Formatting and Security Headers

JSON APIs must return proper **Content-Type: application/json** or **application/problem+json** and never render arbitrary data as HTML. If the frontend embeds notes into the DOM, context-appropriate output encoding or HTML sanitization is still needed. **CORS, Content-Security-Policy, and X-Content-Type-Options** are supporting layers, not replacements for parameterized queries or authorization.

## 9. Testing Across HTTP, Repository, and Real DB

### 9.1. Test Matrix

| ID | Input/scenario | Outcome to prove |
| --- | --- | --- |
| V01 | POST missing totalMinorUnit or customerId | **400**, no order created. |
| V02 | POST negative/oversized totalMinorUnit | **400/422** per contract, no numeric overflow/write. |
| V03 | GET status outside enum or sort outside allowlist | **400**, no SQL built from raw input. |
| V04 | GET limit=0/101 or non-numeric | **400**, no full-DB scan. |
| V05 | q contains quotes and **' OR 1=1 --** | Treated strictly as search literal; does not expand WHERE. |
| V06 | q contains **%**, **_**, **!** | Matches literal characters per contract, not wildcards. |
| V07 | Same actor, two different tenants with matching data | API returns only orders of the authorized tenant. |
| V08 | Actor alters tenantId in query/header | Cannot bypass authorization even with safe query binding. |
| V09 | Note containing quotes saved and later reused in dynamic query | No **second-order SQL injection**. |
| V10 | SQL syntax error or DB connection loss | Safe server error; never leaks SQL, stack trace, or tokens. |
| V11 | 100 requests concurrently creating duplicate unique keys | DB constraints/transactions resolve races. |
| V12 | Very long input, large body, broad LIKE pattern | Size, time, query cost, and quota limits hold. |
| V13 | Path traversal/CRLF/non-allowlisted URL in other features | Rejected at each trust boundary, no generic SQL sanitizer used. |

### 9.2. MockMvc: Validation and Invalid Sort

Example test with **Spring Boot + Spring Security Test**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersInputIT {
    @Autowired MockMvc mvc;

    @Test
    void unknownSortIsBadRequest() throws Exception {
        mvc.perform(get("/api/orders")
                .param("status", "CREATED")
                .param("sort", "createdAt;DROP TABLE orders")
                .param("direction", "desc")
                .param("limit", "20")
                .with(jwt().authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.read"))))
            .andExpect(status().isBadRequest());
    }

    @Test
    void outOfRangeLimitIsBadRequest() throws Exception {
        mvc.perform(get("/api/orders")
                .param("status", "CREATED")
                .param("sort", "createdAt")
                .param("direction", "desc")
                .param("limit", "101")
                .with(jwt().authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.read"))))
            .andExpect(status().isBadRequest());
    }
}
~~~

**Prerequisites:** requires an application configured with SecurityFilterChain, service/repository, datasource fixtures, **spring-security-test**, and a validation provider. **jwt() creates a mock Authentication** and does not verify JWT signatures/issuer/audience; those checks need separate security integration tests. If the API does not use JWT or lacks the orders.read scope, adjust fixtures to match the real contract. Validation tests **do not prove SQL parameterization**, since an endpoint returning 400 for bad sort could still concatenate q into SQL on another branch.

### 9.3. Repository Tests for SQL Injection and Tenant Leaks

An integration test using **real PostgreSQL or Testcontainers PostgreSQL** should prepare:

~~~text
tenant A:
  id=A1, status=CREATED, note="O'Connor"
  id=A2, status=CREATED, note="100% done"
tenant B:
  id=B1, status=CREATED, note="tenant-secret"
~~~

Then execute repository/API calls for tenant A:

1. **q = "O'Connor"** → finds A1, no SQL error.
2. **q = "' OR 1=1 --"** → does not return B1 or all orders; if fixtures have no such literal note, result is empty.
3. **q = "%"** → finds A2 matching literal percent character, does not match A1.
4. **q = "_"** → matches only notes containing a literal underscore, not acting as a single-character wildcard.
5. **sort=totalMinorUnit, direction=asc** → proper ordering, tie-broken by id; query remains scoped by tenant and limit.
6. **Wrong tenant** or unauthorized actor → 403/404 before query or repository sees only permitted tenant data; never rely on q/SQL binding as authorization.

Do not check only HTTP status 200: verify **the IDs and tenants of returned rows**, row counts, and unchanged DB contents. This lesson does not require running Gradle/Testcontainers in STEP 4; this list describes scenarios to implement when project testing is permitted.

### 9.4. Performance and Cost-Limit Testing

Parameterized queries can still be abused: broad search patterns with leading wildcards, large limits, deeply nested JSON, high concurrency, or slow queries. Use **query timeouts, connection pool limits, rate limiting, proper indexes, pagination, and EXPLAIN** on representative datasets. Never put sensitive input, tokens, or raw SQL containing sensitive data into logs/metrics; log **query templates**, route templates, duration, status/error codes, and request IDs.

## 10. Exercise: Multi-Tenant Order Search API

**Scenario:** endpoint GET /api/orders accepts q, sort, direction, and limit; previously the team wrote:

~~~java
String sql = "SELECT id FROM orders WHERE tenant_id = '"
    + request.getParameter("tenantId")
    + "' AND note LIKE '%" + request.getParameter("q")
    + "%' ORDER BY " + request.getParameter("sort");
~~~

One reviewer suggested stripping all quotes from q and checking that q does not contain **DROP**. Another claimed replacing tenantId and q with ? is sufficient, even though **sort** remains concatenated. Both proposals are incomplete.

**Requirements:** (1) Identify the distinct vulnerabilities in the snippet. (2) Propose DTO validation for q/sort/limit. (3) Design SQL using value binding and allowlisted ORDER BY. (4) Handle LIKE so % and _ act as literals when exact matching is required. (5) Explain how to obtain a trusted tenantId. (6) Write four tests proving WHERE cannot be expanded, tenants cannot leak, quotes cause no error, and limit is bounded.

**Solution guide:** tenantId is never taken directly from the query; obtain it from principal and authorization policy. q is length-bounded, **without forbidding quotes if business rules allow them**; bind inside LIKE while escaping %, _, and the escape character. sort/direction use enums mapped to constant SQL literals. limit is an integer 1–100 and bound. Test fixtures have at least two tenants, notes containing quotes/wildcards, a SQL-like payload, and a non-allowlisted sort input. Add DB least privilege and runtime timeouts to limit impact if any bug remains.

## 11. Pre-Release Checklist

- [ ] Every path/query/body/header has an appropriate **type, range, length, and resource-limit contract**.
- [ ] Bean Validation handles only shape/simple constraints; services enforce **business rules, ownership, and tenant**.
- [ ] Values in SQL/JPQL/native queries **are bound**, never concatenated even after validation.
- [ ] Dynamic ORDER BY, column names, tables, operators, and query structures come from a **server-side allowlist**.
- [ ] LIKE searches combine parameter binding with **wildcard character escaping** per DB dialect.
- [ ] IN/list filters cap element counts; transactions/DB constraints protect concurrent writes.
- [ ] DB account has **least privilege**; tenant query scoping and field exposure are verified.
- [ ] No tokens, raw sensitive values, SQL errors, or stack traces logged or returned to clients.
- [ ] 400/415/422, 401/403/404, and 409/412 map cleanly to the contract/Problem Details.
- [ ] HTTP + repository tests against a real DB cover injection-like payloads, stored data, other tenants, and performance.

**Conclusion:** protection against injection comes from **separating syntax from data at execution time**, not banning a handful of characters. **Validation** enforces contract inputs, **parameterized queries** keep values as values, **allowlists** protect unbindable SQL positions, and **domain authorization + least privilege + DB testing** prevent a syntactically valid query from exposing or modifying unauthorized resources.
