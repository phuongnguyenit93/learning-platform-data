# Testing ORM injection — from HQL/JPQL queries to executed SQL

> **Chapter:** ORM and HQL  
> **Topic:** Testing ORM injection  
> **Scope:** Application Security — Injection Prevention

## Learning objectives

After this lesson, you will be able to:

1. Identify **untrusted data sources** and **syntax-interpretation points** in ORMs, HQL/JPQL, the Criteria API, and native SQL.
2. Distinguish scenarios where **values are bound as parameters** from scenarios where input is concatenated into query expressions.
3. Design test cases for **filter values, sorting, projections, property names, bulk updates, native queries, and stored-and-reused data**.
4. Test via **code analysis**, **unit tests**, **integration tests against a real database**, and query/parameter inspection when needed.
5. Verify ORM injection cannot widen result sets, bypass tenant authorization, modify out-of-scope data, or leak errors/schema.
6. Understand testing limits: a syntactically safe query **does not equate** to proper authorization, resource safety, or safety when data moves onward to HTML, shells, or AI tools.

## 1. What is ORM injection?

An **ORM (Object–Relational Mapping)** lets applications work with relational data through entities, models, and query APIs. Some ORMs expose dedicated query languages, such as Hibernate's **HQL** or Jakarta Persistence (JPA)'s **JPQL**. These languages reference **entities and properties** rather than physical SQL tables and columns directly.

ORMs reduce manual SQL concatenation, yet injection can still arise when:

- Applications concatenate user data into **HQL/JPQL strings**.
- Using **native SQL / raw query** APIs while concatenating untrusted values into SQL.
- Passing external field names, paths, operators, sort expressions, or fragments into query-building interfaces **without an allowlist**.
- Data is stored safely at one step, yet when retrieved later is used to build a command or query string at another step (**second-order injection**).
- A query builder or library exposes **literal SQL / raw expressions** that are misused.

**Simply using an ORM does not imply a vulnerability.** Most normal operations—like `session.get(Model, id)`, comparing against model properties using library-supported operators, or `setParameter`—keep data and query structure separate. The goal of testing is tracing **the real path from input to query syntax**, rather than guessing based on the presence of an ORM.

### An ORM injection bug differs from an authorization bug

Suppose the following query is properly parameterized:

```sql
SELECT id, email FROM users WHERE id = ?
```

It may have **no SQL injection** yet still expose someone else's record if not constrained by the authenticated user or tenant. Security testing must verify **both syntactic safety and proper data scope**. Both findings should be classified separately so each root cause is fixed properly.

## 2. Source → ORM API → parser → database

The same input can traverse multiple layers:

```mermaid
flowchart TD
    A[HTTP / GraphQL / queue / file / DB / config] --> B[Controller and schema validation]
    B --> C{Query construction approach}
    C -->|Raw string-concatenated HQL/SQL| D[Query parser interprets input as syntax]
    C -->|Criteria / typed ORM / parameter binding| E[Server decides structure, values are bound]
    D --> F[Injection risk]
    E --> G[Database]
    F --> G
    G --> H[Authorization, results, and impact to test]
```

During a test cycle, answer four questions:

1. **Source:** Who controls the data? It could come from a request, a queue message, a database record, or a previously imported file.
2. **Query construction:** Is the input passed as a **value**, or used to **construct column/property names, operators, or fragments**?
3. **Sink:** What does the HQL/JPQL parser, SQL engine, JSON query DSL, or other interpreter actually receive?
4. **Outcome:** Does the query return extra rows, update wrong records, throw schema-leaking errors, consume unusual resources, or read unauthorized data?

Test conclusions must rest on **observable behavior**, not merely whether special characters appear in a log.

## 3. Map of points to test

| ORM surface | Risky usage pattern | Primary defense | Testing method |
| --- | --- | --- | --- |
| `WHERE` with filter values | Concatenating values into HQL/JPQL/SQL | Named/positional parameters or typed predicates | Compare results using strings containing syntax characters |
| `ORDER BY` | Taking raw sort string from client | Map selection keys to fixed fields/expressions | Reject unknown fields, directions, and fragments |
| Projection / `SELECT` | Client picks raw column expressions | Approved projection list | Never return sensitive fields even if syntactically valid |
| Entity, table, alias, join path | Interpolating names from requests | Static query/entity mapping, allowlists | Out-of-list inputs rejected before querying |
| Native SQL | `text(...)`, `createNativeQuery(...)` with concatenation | Parameter binding and static fragments | Inspect final SQL and bound parameters |
| Multi-value `IN` | Assembling a literal sequence into a string | Appropriate list parameters/expanding binds | Items with special chars remain strictly values |
| `LIKE` / pattern search | Input affects wildcards | Defined search semantics, binding, and proper wildcard handling | Test `%`, `_` against business requirements |
| Bulk update/delete | Input-controlled `WHERE` conditions | Bound values, tenant scope, transactions | Assert exact modified/deleted record counts |
| Saved filters / report definitions | User-saved query configurations | Schema/allowlist DSL instead of raw HQL | Test second-order flows |
| Errors/observability | Returning or logging raw ORM errors | Error boundaries, controlled logging | Never leak schema, bind values, or secrets |

**Note:** An ORM may raise an error on invalid field names instead of running raw SQL. That **does not replace** verifying which fields are authorized for access, nor remove risks across raw/native APIs.

## 4. Layered testing workflow

### 4.1. Define the contract and threat model

Before testing, document permitted behaviors:

- Who may call the API, and within which tenant scope?
- Which fields may clients filter by, which sort orders may they choose, and which columns may they view?
- Are raw filters, HQL/JPQL fragments, or native SQL permitted?
- Are ID arrays, search strings, and condition counts bounded?
- Which privileges are granted to the database account?
- If a query fails, what error messages are allowed in HTTP/GraphQL/UI/logs?

A search API allowing only email filtering has a very different valid input set than an admin tool with an approved query language. **Test cases must derive from the contract**, never assuming every apostrophe in a name is malicious.

### 4.2. Static review — locate query construction sites

Audit the ORM or framework APIs in use, for example:

- Java/Hibernate: `EntityManager.createQuery`, `createNativeQuery`, `Session.createQuery`, `@Query`, `CriteriaBuilder`, internal query builders.
- Python/SQLAlchemy: `text`, `Session.execute`, `Connection.execute`, `where`, `order_by`, literal/raw fragment APIs.
- Django ORM: `raw`, `extra` (in legacy systems), `RawSQL`, manually assembled expression APIs.
- Functions named like `buildWhere`, `buildSort`, `queryFromFilter`, `reportSql`, `dynamicPredicate`.

**Never conclude an API is dangerous from its name alone.** Trace dataflow to see whether values are bound or become syntax, and whether the ORM/framework provides specific safeguards.

### 4.3. Unit tests — verify selection policies

Test allowlists, schemas, length limits, type checks, duplicate parameters, and assembly of fixed fragments. These tests run fast, though they do not yet prove queries execute cleanly against a database.

### 4.4. Integration tests — verify real behavior

Use an authorized test database, multi-tenant fixtures, and drivers/versions matching production. Include valid cases, inputs with apostrophes, out-of-policy structural choices, and error paths. Observe results, affected row counts, and data permissions.

### 4.5. Regression and monitoring

Convert every discovered bug into an automated test. Watch changes introducing raw queries, literal expressions, new endpoints, or expanded projections. Never enable raw SQL logging with secrets in production solely for testing.

## 5. HQL/JPQL: dangerous examples and fixes

### 5.1. HQL/JPQL concatenated from user data

Java example (illustrating strictly what **not** to do):

```java
String email = request.getParameter("email");

// Unsafe: email is concatenated into JPQL/HQL syntax.
String jpql = "select u from AppUser u where u.email = '" + email + "'";
List<AppUser> users = entityManager
    .createQuery(jpql, AppUser.class)
    .getResultList();
```

The string passed to `createQuery` is **query language**, not a data value. If input contains quotes or operators, the HQL/JPQL parser can interpret unintended structure.

### 5.2. Parameter binding

```java
String email = request.getParameter("email");

List<AppUser> users = entityManager.createQuery(
        "select u from AppUser u where u.email = :email",
        AppUser.class
    )
    .setParameter("email", email)
    .getResultList();
```

Entity name `AppUser` and property `email` are **fixed syntax** defined by code; `email` from the request is bound as a **value**.

Core testing steps:

1. Seed valid test records with unusual emails, both with and without apostrophes.
2. Search for the exact email, comparing against an equivalent parameterized query.
3. Submit a test string resembling SQL/HQL syntax; results must match only as a **literal value**, without widening the query.
4. Ensure bad requests never expose HQL text, entity names, table names, or stack traces.

**Do not rely on the engine returning a syntax error** to prove safety. A query failing with a parser error does not by itself prove SQLi presence or exploitability; use behavioral tests and query-construction review.

## 6. Dynamic HQL: map sort keys to constants

In HQL/JPQL, placeholders do not substitute property names, entity names, or sort keywords in the normal way. Never do:

```java
// Unsafe: client can inject arbitrary HQL expressions.
String sort = request.getParameter("sort");
String hql = "select u from AppUser u order by " + sort;
```

Replace with a fixed lookup table:

```java
import jakarta.persistence.EntityManager;
import java.util.List;
import java.util.Map;

public final class UserQueryService {
    private static final Map<String, String> SORTS = Map.of(
        "name", "u.displayName",
        "created", "u.createdAt"
    );

    private final EntityManager em;

    public UserQueryService(EntityManager em) {
        this.em = em;
    }

    public List<AppUser> search(long tenantId, String email, String sortKey) {
        if (tenantId <= 0 || email == null || email.length() > 254) {
            throw new IllegalArgumentException("Invalid search parameters");
        }

        // sortKey is the client's choice; map value is code-approved HQL.
        String sort = SORTS.get(sortKey);
        if (sort == null) {
            throw new IllegalArgumentException("Invalid sort option");
        }

        String hql =
            "select u from AppUser u " +
            "where u.tenantId = :tenantId and u.email = :email " +
            "order by " + sort + " asc, u.id asc";

        return em.createQuery(hql, AppUser.class)
            .setParameter("tenantId", tenantId)
            .setParameter("email", email)
            .setMaxResults(100)
            .getResultList();
    }
}
```

Here the variable syntax comes solely from two controlled constants. Input cannot pass raw `u.passwordHash` or arbitrary expressions as a sort key.

**Preconditions:** `tenantId` must be derived from the authenticated login context, never taken arbitrarily from client parameters. `AppUser` is an illustrative entity with `tenantId`, `email`, `displayName`, `createdAt`, and `id` properties. A contract allowing user search by email and returning entities must also be reviewed for data authorization.

### A frequent mistake

```java
// Not a valid way to parameterize property names.
"select u from AppUser u order by :sort"
```

A bind parameter here represents a **value**, not an instruction to "use the string contents as a property path." The right way to support dynamic sorting is mapping to predefined paths or using the Criteria API with approved properties.

## 7. JPA Criteria API: typed predicates and remaining risks

The Criteria API builds queries via objects instead of concatenating JPQL strings. Comparing values with structured predicates is generally safer than assembling HQL manually:

```java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.ParameterExpression;
import jakarta.persistence.criteria.Root;

CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<AppUser> query = cb.createQuery(AppUser.class);
Root<AppUser> root = query.from(AppUser.class);

ParameterExpression<String> emailParam =
    cb.parameter(String.class, "email");

query.select(root).where(
    cb.and(
        cb.equal(root.get("tenantId"), tenantIdFromPrincipal),
        cb.equal(root.get("email"), emailParam)
    )
);

List<AppUser> result = entityManager.createQuery(query)
    .setParameter("email", emailFromRequest)
    .setMaxResults(100)
    .getResultList();
```

Predicates are constructed by code; `emailFromRequest` does not become an HQL string. The property name inside `root.get("email")` is a **code constant**.

Yet the Criteria API **does not automatically enforce client field authorization**. If code calls `root.get(userSuppliedField)` unchecked, even if the ORM rejects non-existent names, a user can still filter/sort by an existing but unauthorized property.

### Map selections before building Criteria

```java
String selected = switch (sortKey) {
    case "name" -> "displayName";
    case "created" -> "createdAt";
    default -> throw new IllegalArgumentException("Invalid sort");
};

// selected is strictly a code-supplied property name.
query.orderBy(cb.asc(root.get(selected)), cb.asc(root.get("id")));
```

In projects supporting the static metamodel, metamodel attributes can replace string names for compile-time checks. Even then, **authorization**, type checks, and data limits must be designed independently.

## 8. ORMs still have "raw" escape hatches: native SQL and literal fragments

An ORM-backed application can still invoke native SQL:

```java
// Unsafe: raw SQL built by string concatenation.
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
var rows = entityManager.createNativeQuery(sql).getResultList();
```

Better:

```java
var rows = entityManager.createNativeQuery(
        "SELECT id FROM users WHERE email = :email"
    )
    .setParameter("email", email)
    .getResultList();
```

**Binding syntax for native queries** can vary across providers and drivers; for example, named parameters must be verified on your active provider. Real tests must run on a production-compatible stack.

In SQLAlchemy, the same anti-pattern arises when applications build raw SQL via string interpolation before wrapping it in `text`:

```python
# Unsafe: external string becomes raw SQL syntax.
stmt = text("SELECT id FROM users WHERE email = '" + email + "'")
session.execute(stmt)
```

Prefer:

```python
from sqlalchemy import text

stmt = text("SELECT id FROM users WHERE email = :email")
rows = session.execute(stmt, {"email": email}).all()
```

**The `text` helper does not make a query automatically safe**: it simply wraps a SQL text object. Use bind parameters for values, and keep structural parts in code or chosen from allowlists.

Beyond raw queries, APIs such as SQL literal expressions, text clauses in `order_by`, or custom query generators need separate review. Never infer safety merely because code goes through `Session` or `EntityManager`.

## 9. SQLAlchemy 2.x: self-contained integration test example with SQLite

The example below illustrates a self-contained model/repository test suite. Queries use the **SQLAlchemy expression API**, never concatenating input into SQL strings. This is a test pattern for SQLAlchemy 2.x, not a copy-paste suite for every ORM.

### 9.1. Safe model and repository

```python
from sqlalchemy import Integer, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

class Base(DeclarativeBase):
    pass

class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)

SORT_FIELDS = {
    "name": Customer.display_name,
    "id": Customer.id,
}

def find_customers(
    session: Session,
    *,
    tenant_id: int,
    email: str | None = None,
    sort: str = "name",
) -> list[Customer]:
    if type(tenant_id) is not int or tenant_id <= 0:
        raise ValueError("Invalid tenant_id")
    if email is not None and (
        not isinstance(email, str) or len(email) > 254
    ):
        raise ValueError("Invalid email")
    if not isinstance(sort, str) or sort not in SORT_FIELDS:
        raise ValueError("Invalid sort")

    statement = select(Customer).where(Customer.tenant_id == tenant_id)
    if email is not None:
        statement = statement.where(Customer.email == email)

    statement = statement.order_by(SORT_FIELDS[sort].asc(), Customer.id.asc())
    return list(session.scalars(statement))
```

In SQLAlchemy, `Customer.email == email` produces a SQL expression and a bound value; `SORT_FIELDS` holds **code-managed column expressions**, never raw SQL from callers.

**Simulation assumption:** `tenant_id` comes from the authenticated identity in production. In this test snippet, we pass it directly to measure tenant isolation. A real endpoint must also verify customer read permissions and cap result counts.

### 9.2. Fixtures and behavioral tests

```python
# Pytest example reusing the model/repository above.
import pytest
from sqlalchemy.orm import Session

@pytest.fixture
def engine():
    db_engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(db_engine)
    with Session(db_engine) as session:
        session.add_all([
            Customer(
                id=1, tenant_id=10,
                email="alice@example.test", display_name="Alice"
            ),
            Customer(
                id=2, tenant_id=10,
                email="bob@example.test", display_name="Bob"
            ),
            Customer(
                id=3, tenant_id=20,
                email="alice@example.test", display_name="Other tenant"
            ),
        ])
        session.commit()

    yield db_engine
    db_engine.dispose()

def test_input_resembling_sql_is_literal_data(engine):
    candidate = "' OR '1'='1"
    with Session(engine) as session:
        rows = find_customers(session, tenant_id=10, email=candidate)
        assert rows == []

def test_tenant_scope_is_preserved(engine):
    with Session(engine) as session:
        rows = find_customers(
            session, tenant_id=10, email="alice@example.test"
        )
        assert [row.id for row in rows] == [1]

def test_sort_must_be_in_allowlist(engine):
    with Session(engine) as session:
        with pytest.raises(ValueError):
            find_customers(
                session, tenant_id=10, sort="name desc, secret"
            )

def test_valid_sort_returns_expected_order(engine):
    with Session(engine) as session:
        rows = find_customers(session, tenant_id=10, sort="name")
        assert [row.display_name for row in rows] == ["Alice", "Bob"]
```

The objective is not proving every ORM is free of SQLi, but proving **a concrete repository** upholds its invariants: input is treated as data, sort comes solely from the allowlist, and tenant scope is never bypassed.

### 9.3. Inspecting final SQL and bound parameters

When deeper verification is needed, SQLAlchemy exposes driver-level events. Use **only in tests**, with synthetic data and short-lived listeners:

```python
from sqlalchemy import event
from sqlalchemy.orm import Session

def test_email_is_bound_not_interpolated(engine):
    candidate = "' OR '1'='1"
    observed = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        observed.append((statement, parameters))

    event.listen(engine, "before_cursor_execute", capture)
    try:
        with Session(engine) as session:
            find_customers(session, tenant_id=10, email=candidate)
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    assert observed, "A query must have executed"
    # With the SQLite dialect, email is a parameter, absent from SQL text.
    assert all(candidate not in sql for sql, _ in observed)
    assert any(
        candidate in params
        for _, params in observed
        if isinstance(params, (tuple, list))
    )
```

Do not rely on **literal-rendered SQL strings** in debug documentation to verify binding: many ORMs have a debug display mode that substitutes parameter values into the SQL text for logging, which differs from how values actually reach the driver. Prefer inspecting **statements and parameters at the driver boundary** alongside behavioral results.

**Warning:** Listeners/SQL logs can observe sensitive data. In production, never enable broad bind-value capture; use synthetic fixtures, restrict logs, and detach listeners after testing.

## 10. HQL `IN` and collection parameters

Batch queries easily introduce flaws if code concatenates an ID list into an HQL/SQL string:

```java
// Unsafe if the client ID string flows straight into HQL.
String idsCsv = request.getParameter("ids");
String hql = "select u from AppUser u where u.id in (" + idsCsv + ")";
```

Instead, parse IDs into a typed, bounded collection:

```java
List<Long> ids = validatedIds; // Type-checked, non-empty, max size enforced.

List<AppUser> users = entityManager.createQuery(
        "select u from AppUser u " +
        "where u.tenantId = :tenantId and u.id in :ids",
        AppUser.class
    )
    .setParameter("tenantId", tenantIdFromPrincipal)
    .setParameter("ids", ids)
    .setMaxResults(100)
    .getResultList();
```

Collection-valued parameter support depends on provider and query type; in common Hibernate/JPA setups, verify behavior on your deployed version. The Criteria API `path.in(collection)` can be used in matching cases.

**Empty arrays** are an important test case: if business logic allows an empty list, usually return an empty result or reject explicitly—**never drop `WHERE` and query the entire table**. Bound element count, element length, and the number of queries emitted during ORM batch execution.

## 11. `LIKE`: parameterization does not automatically disable wildcards

A value bound to `LIKE` retains **pattern** semantics. For instance, `%` and `_` act as wildcards under database rules.

```java
var query = entityManager.createQuery(
    "select u from AppUser u where u.displayName like :pattern",
    AppUser.class
);
query.setParameter("pattern", userSearch);
```

This prevents `userSearch` from altering **HQL syntax**, yet if business logic wants **literal substring matching**, wildcards must be handled per contract and active DB/provider semantics.

Test cases should distinguish:

- **Exact match:** use `=`/`equal` when appropriate, not `LIKE`.
- **Prefix/contains search:** the application constructs the pattern from processed input using the DB-appropriate wildcard escaping mechanism.
- **Performance bounds:** leading-wildcard patterns can make queries very expensive; enforce limits and indexes.

Do not confuse **wildcard semantics** with SQL injection: a bound value containing wildcards is still not arbitrary SQL.

## 12. Dynamic fields/operators/projections: test allowlists instead of "escaping names"

When clients pick filter criteria:

```json
{"field":"email","operator":"eq","value":"alice@example.test"}
```

The server should map `(field, operator)` pairs to fixed ORM expressions:

```python
FIELD_OPERATORS = {
    ("email", "eq"): lambda value: Customer.email == value,
    ("id", "eq"): lambda value: Customer.id == value,
}

def build_filter(field, operator, value):
    if not isinstance(field, str) or not isinstance(operator, str):
        raise ValueError("Invalid criterion name")
    build_predicate = FIELD_OPERATORS.get((field, operator))
    if build_predicate is None:
        raise ValueError("Unsupported filter")
    return build_predicate(value)
```

The snippet above only illustrates the mapping; the caller must validate **`value` type per field** (integer ID, string email), tenant scope, and query limits. Never pass raw fields into `text` or take arbitrary operators from JSON directly into HQL.

Projections work the same way: pick an **approved** set of return fields; never let requests enumerate arbitrary entity properties, especially password hashes, tokens, private metadata, or admin-only fields.

### Example test for field selection

```python
import pytest

@pytest.mark.parametrize("field,operator", [
    ("secret", "eq"),
    ("email DESC", "eq"),
    ("email", "unknown"),
    ("id", "between"),
])
def test_unapproved_field_operator_is_rejected(field, operator):
    with pytest.raises(ValueError):
        build_filter(field, operator, "value")
```

Integration tests must also prove queries **never expose sensitive fields** even if an ORM API technically recognizes those attribute names.

## 13. Bulk updates/deletes: test real side effects, not just responses

ORMs typically support bulk updates/deletes, which can bypass per-entity lifecycle hooks depending on the framework. Tests must verify **affected record counts** and **authorization scope**, not merely HTTP 200.

```java
int updated = entityManager.createQuery(
        "update AppUser u " +
        "set u.status = :newStatus " +
        "where u.tenantId = :tenantId and u.id = :userId"
    )
    .setParameter("newStatus", newStatus)
    .setParameter("tenantId", tenantIdFromPrincipal)
    .setParameter("userId", userId)
    .executeUpdate();
```

Here the HQL structure is fixed and values are bound, yet the application must still verify the caller is authorized to edit `userId`. Before declaring it safe, seed records for the current tenant and another tenant, execute valid operations, and assert **out-of-scope records remain unchanged**.

Required tests:

1. Only intended records are updated/deleted.
2. Parameters with unusual characters do not alter `WHERE` conditions.
3. Non-existent or out-of-scope IDs modify no other data.
4. No "unfiltered fallback" occurs on empty lists or invalid conditions.
5. Transaction rollback, concurrency, and idempotency adhere to the business contract.

Never run destructive tests against real databases outside authorized environments.

## 14. Second-order ORM injection: stored data is not inherently trusted

A search field or sort rule can be **safely saved** into the database and later used by a background task to construct queries:

```text
User creates saved filter
    ↓
ORM INSERT uses parameter binding (safe at write time)
    ↓
Database stores filter/sort value
    ↓
Worker loads configuration
    ↓
Concatenates filter directly into HQL/raw SQL (dangerous)
```

The flaw happens **at reuse time**, not necessarily in the initial INSERT.

How to test:

- Create a saved filter via valid APIs using sample data containing special characters.
- Trigger the report/background task that consumes the saved filter.
- Confirm the consumer uses **typed schemas, allowlists, and bound values**.
- Verify results match the tenant, modify/export no out-of-scope data, and never surface raw HQL/SQL in job status.

If an application genuinely allows saving **arbitrary HQL fragments** for deferred execution, that is a query-execution capability requiring dedicated authorization, language sandboxing, resource budgets, and security review. It can never be treated as ordinary "sanitized" string data.

## 15. Observability channels that can leak ORM injection

ORM errors often propagate through multiple layers:

| Channel | Risk | Check required |
| --- | --- | --- |
| HTTP/REST | Raw `QuerySyntaxException`, SQL text, or stack trace | Public responses return only stable error codes |
| GraphQL | `errors[].message` or `extensions` containing query/exception | Framework-level error masking |
| ORM logs | SQL statements and bind values | Redact sensitive data; control debug configs |
| Tracing/APM | `db.statement` and exception attributes | Telemetry permissions and retention policies |
| Background tasks | Error strings saved in job status | Job UI never displays internal queries/schemas |
| Exports/reports | Writing exceptions into CSV/PDF/HTML reports | Never output stack traces or tokens |
| Application UI | Rendering ORM errors without HTML escaping | Appropriate error messages and output encoding |

With synthetic test data, harmless marker strings can check whether values leak to unintended destinations. Still, **never enable raw bind-value logging in production** and call it a security test.

**Error hiding is a separate layer:** an application returning a generic HTTP 500 can still harbor ORM injection via **returned results, timing, row counts, or update side effects**. Testing must never stop simply because stack traces are hidden.

## 16. Test data: representative, controlled, and non-destructive

An input suite should include both **tricky valid cases** and **out-of-contract inputs**.

| Input group | Illustrative value | Testing objective |
| --- | --- | --- |
| Normal value | `alice@example.test` | Functional correctness |
| Apostrophe in value | `O'Neil` | Does not break HQL/SQL syntax when treated as data |
| SQL-syntax-like string | `' OR '1'='1` | Does not expand `WHERE` or row counts |
| Unicode characters | `Nguyễn Thị A`, combining marks | Preserves data and compares per contract |
| Empty/`null` input | `""`, `null` | Min/type constraints and no full-table fallback |
| Oversized string | Exceeds search length limit | Rejected before costly queries |
| Non-allowlisted sort | `name desc, secret` | Never creates new HQL fragments |
| Real but unauthorized field | `passwordHash` | Disallowed in filter/sort/projection if unpermitted |
| Wildcard pattern | `%` and `_` | `LIKE` semantics match contract |
| Long ID sequence | Exceeds batch limit | Prevents excessive parameters/queries |
| Mistyped array | Object instead of ID list | Never reaches raw queries |
| Previously stored data | Saved filter with special chars | Never becomes HQL inside workers |

SQL-like payloads in the table exist to **confirm data remains strictly literal** in authorized test environments. You do not need payloads that exfiltrate secrets, alter schemas, or impact external systems to prove a baseline test fails.

## 17. Testing matrix across levels

### Unit tests

- Out-of-allowlist sort/field/operator values are rejected.
- Schemas reject mistyped, oversized, or over-limit arrays.
- Map values are server-defined ORM expressions/constants, never loaded from requests.
- No dangerous defaults when filters are empty or `null`.
- Permitted cases follow explicit contracts without unexpectedly changing meaning due to normalization.

### Integration tests

- Special characters in values are bound and do not alter result sets unexpectedly.
- Tenant A cannot read/update/delete tenant B's data.
- Valid sort choices yield accurate ordering; invalid choices generate no query.
- Bulk update/delete queries affect only authorized records.
- Saved filters processed in background flows never turn into HQL syntax.
- Database errors never leak schema names, queries, or bind values in responses.

### End-to-end / API tests

- Unauthenticated or wrong-role actors are blocked before sensitive queries.
- Duplicate parameters or malformed JSON objects cause no discrepancy between gateway and backend.
- GraphQL errors/REST errors/UI/job statuses adhere consistently to error-masking policy.
- Report/export actions enforce authorization over the final dataset.
- Rate limits, query timeouts, page sizes, and concurrency limits hold for valid yet expensive filters.

### Production-like environment tests

- Verify the **real database dialect** (e.g., PostgreSQL, MySQL, or Oracle) for parser-dependent behavior, `LIKE`, quoting, and collection binding.
- Test the deployed ORM/provider version, as HQL/JPQL and generated SQL can vary across versions.
- Verify entity mappings, migrations, indexes, and multi-tenant filters under real configuration.
- Use only **synthetic data** and authorized accounts; keep test spaces isolated from real user data.

## 18. Common faulty conclusions

| Faulty conclusion | Accurate understanding |
| --- | --- |
| "We use Hibernate/ORM, so injection is impossible." | Raw HQL, JPQL, native SQL, or literal fragments can still concatenate input. |
| "`setParameter` is used somewhere, so the whole query is safe." | Only bound values are separated from syntax; field/sort names may still be concatenated. |
| "`ORDER BY :sort` will sort by the user's column." | Bind parameters are values, never turning strings into property names. |
| "Criteria API checks field permissions automatically." | Criteria preserves structure, yet still needs separate allowlists and authorization. |
| "The query ran without errors, so there's no SQLi." | A logically altered query can succeed cleanly and leak data. |
| "No SQL errors leak, so the vulnerability is gone." | Blind/logic/time-based inference may still exist; test behavior. |
| "Data read from the database is safe." | Saved filters or second-order data still require assessment. |
| "Testing one apostrophe string proved all queries safe." | Audit every sink: raw queries, sorts, projections, bulk actions, jobs. |
| "No injection means no data leaks." | Missing tenant scopes or field authorization remain vulnerabilities. |
| "Reading a rendered SQL string proves parameter binding." | Debug modes can inline values for display; inspect bind APIs/driver behavior. |
| "In-memory SQLite represents all databases." | Dialects/drivers differ; production-like testing is essential. |
| "Adding a denylist for `'`/`;` is the right fix." | Prefer parameter binding and structural allowlists instead of blocking valid characters arbitrarily. |

## 19. Capstone scenario: multi-tenant order management system

A service exposes APIs to filter orders, paginate, and generate reports:

1. **Input:** `status`, `sort`, `direction`, `customerIds`, and `fromDate` arrive via HTTP; saved reports can come from the database or a queue.
2. **Validation:** verify types, enums, array bounds, date ranges, and filter counts before querying.
3. **HQL/Criteria:** use fixed entities/properties; bind `status`, IDs, and timestamps; map sort keys to approved properties.
4. **Authorization:** derive `tenantId` from the authenticated principal; results and projections include only permitted fields.
5. **Bulk actions:** when updating multiple order statuses, test before/after states in tenant A and tenant B, checking affected row counts.
6. **Native queries:** high-performance screens using raw SQL still parameterize values and undergo reviewer checks on dynamic fragments.
7. **Second-order:** workers load saved reports but decode them solely against permitted DSL schemas, never evaluating raw HQL strings.
8. **Output:** APIs never expose ORM exceptions; UIs use output encoding; AI tools receive authorized records and never treat report text as privileged directives.
9. **Observability:** traces/query logs omit secrets/bind values; correlation IDs and metrics catch regressions.
10. **CI:** allowlist unit tests, real-database integration tests, end-to-end report-flow tests; add test cases for every new query or discovered defect.

Each layer mitigates a distinct risk. **ORM injection testing** must trace end-to-end from **source → query construction → parser → database → permissions and outputs**, rather than merely checking what error an endpoint returns on a single quote.

## 20. Checklist for reviewing an ORM/HQL change

Before approving a code change, ask:

- [ ] Does any place take request/config/DB values and concatenate them into HQL/JPQL/native SQL?
- [ ] Are all **data values** bound or passed through typed ORM expressions?
- [ ] Are field names, entities, sorts, operators, projections, and joins **server-controlled constants/allowlists**?
- [ ] Does the query check **tenant/owner/role** from the authenticated principal instead of trusting client input?
- [ ] Are page size, ID count, filter depth, and query execution time/cost bounded?
- [ ] Do bulk updates/deletes have tests checking **affected row counts** and transaction/rollback behavior?
- [ ] Could saved filters, workers, jobs, or reports reuse data as **HQL syntax** later?
- [ ] Do tests include at least one **unusual yet valid** data case and one **out-of-allowlist** structure case?
- [ ] Are there tests on a production-like database and matching driver/provider for dialect-dependent features?
- [ ] Do responses, logs, APM, and job statuses omit/redact SQL/HQL/schema/parameters?
- [ ] When a test fails, are regression tests added and the fix applied at **query construction**, not just the error message?

## 21. Key takeaways

**ORM injection testing** does not mean "throwing a few malicious strings at a form." It requires tracing **untrusted data paths through ORM/HQL/JPQL/native SQL**, distinguishing **bound values** from **query syntax**, and verifying results and action scope against a test database.

Prioritize **parameter binding**, **Criteria/typed query APIs**, **allowlists for dynamic structures**, **tenant/field authorization**, and **multi-layered testing**. Combine code inspection, unit tests, integration tests, and regression tests covering special values, dynamic sorts/filters, bulk actions, saved queries, error handling, and resource limits.

An ORM is a tool that can reduce injection bugs, yet **it is safe only when the application refuses to grant syntax-authoring authority to untrusted data sources**.
