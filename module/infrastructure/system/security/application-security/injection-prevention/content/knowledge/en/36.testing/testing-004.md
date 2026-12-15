# Parameterized query test: testing separation of SQL syntax and input data

## Learning objectives

After this lesson, learners can:

1. Explain what a **parameterized query test** is: verifying that the application actually passes a **fixed query structure** and **separate bound values** to the database driver, rather than concatenating untrusted input into SQL syntax.
2. Distinguish **SQL parameter binding**, **prepared statements**, **server-side named preparation**, **ORM query parameterization**, and manual escaping.
3. Build **unit tests** at the repository/DB adapter layer to assert SQL text, placeholders, argument lists, types, and parameter order simultaneously.
4. Write **integration tests** on a test database with controlled data to prove special characters are processed as **values**, without altering query structure or result scope.
5. Cover input classes: quotes, backslashes, newlines, Unicode, wildcards, empty strings, NULL, numbers/booleans/dates, arrays/batches, and large sizes per schema.
6. Detect cases where **parameterization is bypassed**: raw SQL fragments, dynamic identifiers, `ORDER BY`, poorly built `IN (...)`, `LIKE` wildcards, ORM `raw/unsafe` APIs, and SQL generated inside stored procedures.
7. Separate **SQL injection prevention tests** from **authorization tests**: a properly bound query can still read wrong-tenant data or unauthorized objects.
8. Identify differences among **mock-only tests**, **database integration tests**, **end-to-end API tests**, **property-based tests**, and **static analysis**.
9. Set up safe test environments, fixtures, cleanup, CI, and telemetry: never corrupting real data, logging sensitive data, or turning tests into load-generation tools.
10. Build a test matrix and checklist for changes to repositories/query builders, drivers, ORMs, schemas, database versions, or filter/search APIs.

## 1. What is a parameterized query test?

In application programming, a SQL query typically consists of two parts with distinct meanings:

- **SQL structure** controlled by developers: `SELECT`, `WHERE`, table/column names, operators, ordering, and approved expressions.
- **Data values** that may arrive from clients, databases, imported files, job queues, or other APIs: `orderId`, `email`, `status`, `minPrice`, `tenantId`.

**Parameterized queries** use the database driver's binding mechanism to pass values into designated **data positions** inside a statement, such as:

```sql
SELECT id, status, total_cents
FROM sales.orders
WHERE tenant_id = $1 AND status = $2
ORDER BY created_at DESC
LIMIT $3;
```

Values—such as a tenant UUID, `"paid"`, and the number `20`—travel through a **separate parameter channel** in the driver API rather than being concatenated into the SQL source string.

A **parameterized query test** systematically verifies that this boundary is preserved: an input containing SQL-like characters **never becomes an operator, comment, new SQL string, or object name**.

It is not merely "sending a payload and checking the API does not error"; reliable verification requires checking **query structure**, **parameter values**, **database results**, and **policies beyond SQL syntax**.

## 2. Why is testing this topic critical in injection prevention?

SQL injection occurs when untrusted data is interpreted as **part of SQL source/grammar**. It belongs to a broader injection family: NoSQL, LDAP, OS command, XPath, template, XSS, and prompt injection all share the mistake of confusing data with directives/syntax.

Vulnerable code pattern:

```javascript
// UNSAFE: untrusted data flows directly into SQL text.
const sql =
  "SELECT id FROM sales.orders WHERE status = '" +
  req.query.status + "'";

const rows = await db.query(sql);
```

Safer code for **SQL value binding**:

```javascript
const sql =
  "SELECT id FROM sales.orders WHERE status = $1";
const rows = await db.query(sql, [req.query.status]);
```

However, code reviews easily miss a **fallback path**, an ORM raw API, or dynamic SQL on another endpoint. Tests convert the rule "do not concatenate input into queries" into a **verifiable contract that re-runs whenever code changes**.

**The goal of testing is not to craft dangerous SQL payloads**; the goal is to confirm dataflow: **untrusted value → argument binding**, with only server-owned constants forming SQL syntax.

## 3. How does parameterization differ from manual escaping?

Some code constructs SQL by escaping quotes:

```javascript
// DO NOT rely on manual escaping.
const value = userInput.replaceAll("'", "''");
const sql = "SELECT id FROM users WHERE name = '" + value + "'";
```

Problems:

- Escaping rules vary by **SQL dialect, string mode, encoding, and query context**.
- Escaping valid for string literals does not apply to table/column names, numbers, `ORDER BY`, or SQL fragments.
- Any code path missing `replace` drops data straight back into syntax.
- Double escaping and client/server mismatches can corrupt values.
- Testing with a few ordinary inputs may miss the gap.

With **driver parameter binding**, the driver/database itself handles representing data as values per contract. Developers do not need to manually "insert quote characters" into SQL.

```text
UNSAFE:
  SQL source = "... WHERE name = '" + rawValue + "'"

EXPECTED:
  SQL source = "... WHERE name = $1"
  params     = [rawValue]
```

**This is the crux of the test:** assert the input stays inside `params` and the statement text **never varies with the value**.

## 4. Prepared statements have multiple execution mechanisms

Related terms that are not strictly synonymous:

| Term | What to verify |
| --- | --- |
| **Parameterized API** | Driver accepts query template + values as separate arguments |
| **Prepared statement** | SQL is prepared/executed per library/DB semantics |
| **Named server-side prepared statement** | Statement is cached/named by the database for reuse, if supported by engine/driver |
| **Driver-side binding/emulated preparation** | Driver may transform/escape before sending to DB; guarantees depend on implementation |
| **ORM query API** | ORM can generate parameterized queries, yet raw SQL/unsafe APIs remain risky |
| **Stored procedure** | Caller may bind parameters to the procedure, yet inside the procedure it may still build **dynamic SQL** |

Do not write tests requiring **every driver to emit a server-side `PREPARE` statement**: wire protocols, prepared statement caching, and logging vary across drivers, versions, and dialects.

The general goal in this lesson is proving **data cannot influence SQL syntax anywhere along the execution path**, while verifying APIs use binding correctly.

**A database log line showing rendered values** does not by itself prove the app concatenated strings; the logger may interpolate params for display. Conversely, seeing `?` or `$1` in source is insufficient if developers still concatenate raw input elsewhere in the SQL.

## 5. Layered testing workflow

```mermaid
flowchart TD
    A["Untrusted input / API request"] --> B["Validation + authorization"]
    B --> C["Repository / ORM query builder"]
    C --> D["Database adapter: SQL text + bound params"]
    D --> E["Database SQL parser / planner"]
    E --> F["Rows / mutation / errors"]
    F --> G["DTO + response"]
    H["Unit tests: SQL shape + parameters"] -.-> C
    I["Integration tests: DB semantics"] -.-> E
    J["E2E tests: API + policy"] -.-> G
    K["Static review, CI, mutation/property tests"] -.-> C
```

Each layer catches different defects:

- **Repository unit tests:** catch SQL text built from raw input, missing or misordered placeholders, and out-of-allowlist dynamic identifiers.
- **Database integration tests:** catch dialect differences, type casting, driver binding, `LIKE`/`IN`/NULL behavior, and semantic errors.
- **E2E/API tests:** catch endpoints/call paths skipping the right repository, missing tenant policies, mapping bugs, and fallback paths.
- **Static analysis/code review:** find raw SQL construction paths not yet exercised by tests.
- **Property-based/fuzz tests:** generate diverse values and assert invariants on query shape, row scope, and value round-trips.

**No single test layer replaces the others.** A mock can prove code calls `db.query(text, params)` without proving the database handles data types right; an integration test on one happy path may miss a debug branch using raw interpolation.

## 6. Establishing an explicit query contract

Example order-listing service with input:

```json
{
  "status": "paid",
  "sortBy": "createdAt",
  "direction": "desc",
  "limit": 20
}
```

An appropriate contract:

- `status` is an enum `open`, `paid`, `cancelled`.
- `tenantId` comes from the authenticated principal/authorized tenant context, never trusting `req.query.tenantId`.
- `sortBy` is an enum mapped to a **server-owned column identifier**.
- `direction` is an enum mapped to literal `ASC` or `DESC`.
- `limit` is an integer from 1 to 100, passed via binding.
- Repository queries only `sales.orders` within the tenant scope.
- Response includes only approved fields; never return `internal_note` or entire ORM entities.

**Tests must cover both fixed query structure and permitted enum-driven structural variations.** The goal is not a single static SQL string for every request if business rules permit two sort directions; the goal is a **server-defined set of variants**, never client-written SQL source.

## 7. Node.js/pg: repository with prepared value binding

JavaScript example using PostgreSQL's `pg` driver:

```javascript
const ORDER_COLUMNS = Object.freeze({
  createdAt: "created_at",
  total: "total_cents",
  id: "id",
});

const DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

const STATUSES = new Set(["open", "paid", "cancelled"]);

function buildListOrdersQuery(input, trustedTenantId) {
  if (typeof trustedTenantId !== "string" ||
      trustedTenantId.length === 0) {
    throw new TypeError("Missing authorized tenant");
  }

  if (!STATUSES.has(input.status)) {
    throw new TypeError("Invalid status");
  }
  if (typeof input.sortBy !== "string" ||
      !Object.hasOwn(ORDER_COLUMNS, input.sortBy)) {
    throw new TypeError("Invalid sort field");
  }
  if (typeof input.direction !== "string" ||
      !Object.hasOwn(DIRECTIONS, input.direction)) {
    throw new TypeError("Invalid sort direction");
  }
  if (!Number.isInteger(input.limit) ||
      input.limit < 1 || input.limit > 100) {
    throw new TypeError("Invalid limit");
  }

  const column = ORDER_COLUMNS[input.sortBy];
  const direction = DIRECTIONS[input.direction];
  const text =
    `SELECT id, tenant_id, status, total_cents, created_at
      FROM sales.orders
      WHERE tenant_id = $1 AND status = $2
      ORDER BY ` + column + " " + direction +
    `, id ASC
      LIMIT $3`;

  return {
    text,
    values: [trustedTenantId, input.status, input.limit],
  };
}

async function listOrders(db, input, trustedTenantId) {
  const query = buildListOrdersQuery(input, trustedTenantId);
  return (await db.query(query.text, query.values)).rows;
}
```

Safety points:

1. `text` interpolates **only choices mapped from enums to code-owned literals**.
2. `status`, `tenantId`, and `limit` are bound as data.
3. Validation runs **before** `db.query` is called.
4. `Object.hasOwn` prevents inherited object properties from being mistaken for allowlisted keys.
5. `ORDER BY` includes secondary stable sort `id ASC` so pagination is testable.
6. `trustedTenantId` is not proven authorized just by its variable name; callers must verify it.

**In production:** Use typed DTOs (TypeScript/Zod/Ajv...) and an explicit authorization service rather than passing raw `req.query` into repositories; this query is simply a clean testable example.

## 8. Unit test 1: assert SQL text and parameter positions

With `node:test` and `node:assert`, use a fake database that only records queries:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("listOrders binds values in the expected order", async () => {
  const calls = [];
  const fakeDb = {
    query: async (text, values) => {
      calls.push({ text, values });
      return { rows: [] };
    },
  };

  const input = {
    status: "paid",
    sortBy: "createdAt",
    direction: "desc",
    limit: 20,
  };

  await listOrders(fakeDb, input, "tenant-a");

  assert.equal(calls.length, 1);
  assert.match(calls[0].text,
    /WHERE tenant_id = \$1 AND status = \$2/);
  assert.match(calls[0].text,
    /ORDER BY created_at DESC, id ASC/);
  assert.match(calls[0].text, /LIMIT \$3/);
  assert.deepEqual(calls[0].values,
    ["tenant-a", "paid", 20]);
});
```

Because fake `db.query` only records calls, the test **does not execute SQL**. It verifies the application passes a **parameterized template** and the **values array in exact order**.

For tighter checks, replace `assert.match` regexes with whitespace-normalized `assert.equal(text, expectedSQL)` if your codebase controls formatting; avoid overly broad regexes that could pass even if a developer appended a raw fragment elsewhere.

**Do not test placeholders alone.** A statement might contain both `$1` and `"... " + req.query.sort`; assert every dynamic structural region comes from a trusted allowlist.

## 9. Unit test 2: SQL-syntax-like values remain in params

Create **harmless test-fixture strings** without attempting to affect real data:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("untrusted values never enter SQL text", () => {
  const values = [
    "O'Reilly",
    'quoted "value"',
    "backslash \\ value",
    "line 1\nline 2",
    "paren()",
    "dash--marker",
    "semicolon;marker",
    "unicode: Nguyễn / 漢字",
  ];

  for (const value of values) {
    // Use a repository/query helper accepting a free-text filter
    // instead of status enum, so unusual data remains contract-valid.
    const q = buildSearchByDisplayNameQuery(
      "tenant-a", value
    );

    assert.equal(q.text,
      `SELECT id FROM app.people
       WHERE tenant_id = $1 AND display_name = $2`);
    assert.deepEqual(q.values, ["tenant-a", value]);
    assert.equal(q.text.includes(value), false);
  }
});
```

`buildSearchByDisplayNameQuery` is a **target function the application must implement**, not a built-in. Its expected contract is fixed SQL and `values=[tenantId, displayName]`.

**Why not use the `status` enum in this example?** A proper status validator rejects `"O'Reilly"` before reaching the database. To test "special characters remain data," you need a **field that legitimately accepts free text** per contract, while keeping enum validation tests separate.

Note `assert.equal(q.text.includes(value), false)` is a helpful signal, yet insufficient for very short values that coincidentally appear in fixed SQL. **More important is comparing the entire statement against the approved template and params array.**

## 10. Unit test 3: query does not execute when validation fails

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("invalid sort is rejected before database call", async () => {
  let called = false;
  const fakeDb = {
    query: async () => {
      called = true;
      return { rows: [] };
    },
  };

  await assert.rejects(
    listOrders(
      fakeDb,
      {
        status: "paid",
        sortBy: "unapproved",
        direction: "desc",
        limit: 20,
      },
      "tenant-a"
    ),
    TypeError
  );

  assert.equal(called, false);
});

test("non-integer limit is rejected", () => {
  assert.throws(
    () => buildListOrdersQuery({
      status: "open",
      sortBy: "id",
      direction: "asc",
      limit: "20",
    }, "tenant-a"),
    TypeError
  );
});
```

This test matters because **parts of the query shape cannot be bound** (such as column identifiers and sort directions). Those parts must come from approved enums. Out-of-contract inputs must be rejected **before** sending SQL.

Beyond unusual strings, test **array/object/null/undefined** from HTTP parsers: `sortBy=["id"]` must not be string-coerced into an identifier, and `limit={...}` must not enter the SQL builder.

## 11. Unit test 4: query shape invariant across all inputs

A strong principle:

> Given the same allowlisted structural choices, changing data values **must never change the SQL text**.

Model:

```text
Fixed structural options:
  sortBy = createdAt
  direction = desc

Data values:
  tenantId = A/B
  status = open/paid
  limit = 1..100

Invariant:
  queryText(A, open, 1) == queryText(B, paid, 100)
  queryValues      may differ
```

Example:

```javascript
test("SQL shape does not change with bound values", () => {
  const a = buildListOrdersQuery(
    { status: "open", sortBy: "createdAt",
      direction: "desc", limit: 1 },
    "tenant-a"
  );

  const b = buildListOrdersQuery(
    { status: "paid", sortBy: "createdAt",
      direction: "desc", limit: 100 },
    "tenant-b"
  );

  assert.equal(a.text, b.text);
  assert.notDeepEqual(a.values, b.values);
  assert.deepEqual(a.values, ["tenant-a", "open", 1]);
  assert.deepEqual(b.values, ["tenant-b", "paid", 100]);
});
```

When switching `sortBy` from `createdAt` to `total`, the SQL text is allowed to vary within the **set of server-owned fragments**. Tests should assert the approved set of query shapes rather than demanding a single invariant text across all parameters, including validated structure-controlling parameters.

## 12. When is an integration test with a real database needed?

Mocks only observe calls; they cannot catch:

- Drivers failing to support binding in a specific SQL position.
- Database type casting bugs across text/UUID/integer/date.
- ORM dialects generating unexpected SQL.
- `LIKE` and wildcard semantics.
- `IN`/array binding differences across engines.
- NULL using `= NULL` instead of `IS NULL`.
- Transaction/locking/constraint behavior during mutations.
- Dynamic SQL inside stored procedures.
- Privileges, RLS, and query scoping on the real schema.
- Unicode/control characters encoded/round-tripped by the driver.
- Legacy drivers or wrappers silently falling back to emulated escaping.

Therefore, an essential suite must run against a **DBMS, driver version, and SQL dialect compatible with production**, in an **isolated test database** with synthetic data.

**Never run injection-looking test payloads against production data.** The goal is testing value handling and permissions in an authorized environment, not executing destructive queries.

## 13. Building isolated database fixtures for tests

A fixture should be **small, deterministic, and free of real data**:

```text
Tenant A:
  id=1, username=alice, status=active
  id=2, username=O'Reilly, status=active
  id=3, username=star*name, status=inactive

Tenant B:
  id=4, username=alice, status=active
  id=5, username=bob, status=active
```

This fixture lets you verify two properties:

1. **SQL value semantics**: usernames with quotes/asterisks still match as data.
2. **Authorization/scope semantics**: the same `alice` username in tenant A and B never leaks cross-tenant records.

For stronger coverage, add values with spaces, newlines, Unicode, semicolons, and comment-like text, while **never expecting the server to execute commands outside the controlled query set**.

Isolate the test database:

- Dedicated CI instance/schema, never using production secrets.
- Test role credentials with only required privileges, not superuser for every test.
- Transaction rollbacks or data created/deleted by reliable setup/teardown.
- No reliance on leftover IDs or state from prior test runs.
- Prevent test suites from writing to production schemas.
- Cap statement timeouts, row counts, and cost.
- Keep DB/driver/dialect versions aligned with deployed code.
- Verify actual returned results, not just printed SQL text.

**Test files must never act as scripts attacking real systems.** SQL-syntax-like strings here are solely fixture text in an isolated DB.

## 14. Complete example: Python `sqlite3` testing binding

Python's `sqlite3` supports parameter binding with `?`. This is a self-contained example for learning **testing principles**, not a substitute for PostgreSQL/MySQL integration tests if production runs those engines.

```python
import sqlite3
import pytest


@pytest.fixture
def db():
    conn = sqlite3.connect(":memory:")
    conn.executescript("""
        CREATE TABLE people (
          id INTEGER PRIMARY KEY,
          tenant_id TEXT NOT NULL,
          username TEXT NOT NULL,
          UNIQUE(tenant_id, username)
        );

        INSERT INTO people(id, tenant_id, username)
        VALUES
          (1, 'tenant-a', 'alice'),
          (2, 'tenant-a', 'O''Reilly'),
          (3, 'tenant-a', 'star*name'),
          (4, 'tenant-b', 'alice'),
          (5, 'tenant-b', 'bob');
    """)
    try:
        yield conn
    finally:
        conn.close()


def get_person(conn, tenant_id: str, username: str):
    cursor = conn.execute(
        """
        SELECT id, tenant_id, username
        FROM people
        WHERE tenant_id = ? AND username = ?
        """,
        (tenant_id, username),
    )
    return cursor.fetchone()


def test_regular_value(db):
    assert get_person(db, "tenant-a", "alice") == (
        1, "tenant-a", "alice"
    )


def test_quote_is_data(db):
    assert get_person(db, "tenant-a", "O'Reilly") == (
        2, "tenant-a", "O'Reilly"
    )


def test_sql_looking_value_is_not_sql_syntax(db):
    sql_looking = "unknown' OR 1=1 --"
    assert get_person(db, "tenant-a", sql_looking) is None


def test_same_username_other_tenant_is_not_returned(db):
    assert get_person(db, "tenant-a", "bob") is None
    assert get_person(db, "tenant-b", "bob") == (
        5, "tenant-b", "bob"
    )
```

**Core proof:** if `"unknown' OR 1=1 --"` is bound through `?`, it acts as **a single username string**. The test expects zero matches instead of unexpectedly returning the user list.

**Careful evaluation:** A flawed query can still return 0 rows due to fixture data or other logic; therefore combine **unit-level binding path checks** with **integration-level result checks**. This test does not prove other endpoints are parameterized.

## 15. Python `psycopg`: PostgreSQL placeholders differ from `sqlite3`

With **psycopg version 3**, value placeholders typically use `%s`, passing params as a separate argument:

```python
def find_customer(conn, tenant_id: str, email: str):
    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, tenant_id, email
            FROM app.customers
            WHERE tenant_id = %s AND email = %s
            """,
            (tenant_id, email),
        )
        return cursor.fetchone()
```

Points to test:

- `%s` here is a psycopg placeholder, **not Python's `%` string-formatting operator**.
- Avoid `f"...{email}..."`, `"... % email"`, or `"...".format(email)` to build SQL directly from input.
- Psycopg binds **values**, not SQL identifiers.
- When building dynamic table/column identifiers, use a safe composition API like `psycopg.sql.Identifier` **combined with an allowlist and authorization** per contract.
- Test against a **PostgreSQL test database** to verify types, nulls, encodings, and RLS.

Wrong pattern:

```python
# UNSAFE: f-string builds SQL from raw email.
cursor.execute(
    f"SELECT id FROM app.customers WHERE email = '{email}'"
)
```

Audits and tests should check every code path calling `cursor.execute` with formatted raw-input SQL strings, not just `find_customer`.

## 16. PostgreSQL integration test: verifying against a real server

For Node.js `pg`, a test can use a dedicated **test connection string**, create a temporary table, and roll back. Illustrative example:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import pg from "pg";

const { Client } = pg;

test("PostgreSQL binds a SQL-looking value as data", async () => {
  if (!process.env.TEST_DATABASE_URL) {
    throw new Error("Require dedicated TEST_DATABASE_URL");
  }

  const client = new Client({
    connectionString: process.env.TEST_DATABASE_URL,
  });
  await client.connect();

  try {
    await client.query("BEGIN");
    await client.query(
      `CREATE TEMP TABLE people_test (
        tenant_id text NOT NULL,
        username text NOT NULL
      )`
    );

    await client.query(
      "INSERT INTO people_test(tenant_id, username) VALUES ($1,$2)",
      ["tenant-a", "alice"]
    );
    await client.query(
      "INSERT INTO people_test(tenant_id, username) VALUES ($1,$2)",
      ["tenant-b", "bob"]
    );

    const sql =
      `SELECT username FROM people_test
       WHERE tenant_id = $1 AND username = $2`;

    const trickyValue = "unknown' OR 1=1 --";
    const unexpected = await client.query(sql, [
      "tenant-a", trickyValue,
    ]);
    assert.deepEqual(unexpected.rows, []);

    const expected = await client.query(sql, [
      "tenant-a", "alice",
    ]);
    assert.deepEqual(expected.rows, [{ username: "alice" }]);
  } finally {
    try {
      await client.query("ROLLBACK");
    } finally {
      await client.end();
    }
  }
});
```

Notes:

- Never run this test if `TEST_DATABASE_URL` points to production. Pipelines must **enforce test-environment isolation** via credentials/network/CI configuration, not solely variable names.
- `TEMP` tables are connection-scoped, so the example uses **the same client** instead of pool queries that could switch connections.
- `ROLLBACK`/`end` clean up afterward; the test environment should still enforce job timeouts.
- `"unknown' OR 1=1 --"` remains data and cannot alter the `WHERE` clause.
- This test does not check permissions on the application's `sales.orders` table; a separate suite is needed for repository/role/tenant rules.

If production uses a different driver, test against that driver; **a SQLite smoke test does not prove PostgreSQL-specific behavior**.

## 17. Testing Unicode and control characters

A good test covers more than ASCII quotes:

| Value type | Example | Goal |
| --- | --- | --- |
| Single quote | `O'Reilly` | Does not terminate SQL literal |
| Double quote | `say "hi"` | Does not affect quoting |
| Backslash | `path\folder` | Driver/DB does not alter value |
| Newline | `first\nsecond` | Does not spawn a new SQL statement |
| CR | `first\rsecond` | Does not break query/log formatting |
| Unicode | `Nguyễn, 東京, 😊` | Accurate UTF-8 encode/decode |
| SQL-looking tokens | `--marker`, `;` | Preserved intact as data value |
| Wildcards | `%`, `_`, `*` | Distinguish SQL `LIKE` from exact match |
| NUL | U+0000 | Driver/schema may reject; no bypass |
| Empty input | `""` | Handled per business schema |
| Very long | Controlled 4K/64K chars | Length quotas/driver behavior |
| Mixed normalization | NFC/NFD | Explicit schema/collation semantics |

**Special note on NUL:** some DBs/drivers/text types reject NUL characters or handle them differently. Tests should expect **controlled rejection** if disallowed by contract, rather than forcing every database to store it.

**Unicode normalization and collation** affect equality/sorting, distinct from injection. If users A and B have similar names under collation, test uniqueness/identity business policies separately.

## 18. NULL and missing values: safe binding does not imply right logic

In SQL, `column = NULL` usually fails the intent of checking NULL due to three-valued logic.

For example, if an API has an optional `deletedAt` filter:

```sql
-- Do not use this to find rows where deleted_at IS NULL:
WHERE deleted_at = $1
```

With `$1 = NULL`, the predicate evaluates to **UNKNOWN** on many DBMSs, not true. The right approach depends on business rules:

```sql
-- Static condition when finding non-deleted rows:
WHERE deleted_at IS NULL
```

Or select from **allowlisted SQL variants**:

```javascript
const QUERY_ACTIVE =
  "SELECT id FROM records WHERE tenant_id = $1 AND deleted_at IS NULL";

const QUERY_DELETED =
  "SELECT id FROM records WHERE tenant_id = $1 AND deleted_at IS NOT NULL";
```

Test these cases:

1. Parameter omitted completely.
2. `null` sent intentionally.
3. Empty string vs. NULL.
4. Runtime `undefined` and driver serialization.
5. Boolean/numeric `0` as valid values, not confused with "no input."
6. Proper collation/type casting.

**Parameterized queries only guarantee data/syntax separation; they do not fix broken predicate logic.**

## 19. Testing `LIKE`: binding does not disable wildcard semantics

This bug is frequently mistaken for SQL injection:

```sql
SELECT id
FROM app.people
WHERE display_name LIKE $1;
```

If a caller passes `"%"` as the parameter, the database still treats `%` as a **LIKE wildcard**, even though the input did not alter **statement syntax**. The query prevents SQL injection yet can **match far more rows than intended**.

If the application intends a **literal substring** search while wrapping wildcards outside user data, escape wildcard characters per dialect:

```javascript
function escapeLikeValue(value) {
  if (typeof value !== "string" || value.length > 100) {
    throw new TypeError("Invalid search text");
  }
  return value.replace(/[!%_]/g, (char) => "!" + char);
}

function buildLiteralContainsQuery(tenantId, searchTerm) {
  const pattern = "%" + escapeLikeValue(searchTerm) + "%";

  return {
    text:
      `SELECT id FROM app.people
       WHERE tenant_id = $1
         AND display_name LIKE $2 ESCAPE '!'`,
    values: [tenantId, pattern],
  };
}
```

Meaning:

- `ESCAPE '!'` is a fixed literal in SQL source.
- `%` and `_` inside the user value are converted into **literal matches**.
- The outer two `%` signs are added by the server to support "contains."
- The query still binds `pattern`.
- Tests must run on the target DB dialect because collation/case sensitivity/LIKE behavior varies.
- If business logic intentionally lets users supply wildcards, design a **query DSL/contract** with resource quotas rather than mislabeling every wildcard input as injection.

**Distinguish the two bugs clearly:** `LIKE` wildcard broadening is a **query semantics/authorization/resource-policy issue**; SQL injection is input becoming source syntax.

## 20. Testing dynamic `ORDER BY` and identifiers

A SQL parameter normally **cannot replace a column identifier or keyword**. A query like:

```sql
ORDER BY $1
```

cannot serve as a general mechanism to pick column `created_at` when `$1` holds `"created_at"`; in many DBMSs, that is a constant expression or produces unexpected semantics.

Proper approach: map enums to **trusted SQL fragments**:

```javascript
const SORT_FIELDS = {
  newest: "created_at",
  price: "total_cents",
};

function makeSortClause(field, direction) {
  if (typeof field !== "string" ||
      !Object.hasOwn(SORT_FIELDS, field)) {
    throw new TypeError("Invalid sort");
  }
  if (direction !== "asc" && direction !== "desc") {
    throw new TypeError("Invalid direction");
  }

  return "ORDER BY " + SORT_FIELDS[field] + " " +
    (direction === "asc" ? "ASC" : "DESC");
}
```

Tests should assert:

- Only the two columns are supported.
- `asc`/`desc` become code-owned literals.
- Arrays/objects/nulls or arbitrary strings are rejected.
- No DB query runs when input is rejected.
- Every generated SQL statement shape belongs to a **finite approved set**.
- Value parameters in `WHERE`/`LIMIT` remain separately bound.

**Do not try to bind table/column names by quoting them as string literals.** When a dynamic identifier is genuinely required, use the driver's identifier-quoting API **after authorization and allowlisting**.

## 21. Testing `IN` and array/batch queries

Common mistake when filtering by multiple IDs:

```javascript
// UNSAFE: concatenating client strings into a SQL list.
const sql =
  "SELECT id FROM orders WHERE id IN (" +
  req.query.ids.join(",") + ")";
```

A PostgreSQL approach:

```sql
SELECT id, tenant_id
FROM sales.orders
WHERE tenant_id = $1
  AND id = ANY($2::bigint[]);
```

`$2` is an **array bound by the driver per PostgreSQL's contract**. Conditions to test:

- Arrays with 0, 1, or many IDs.
- Each element matches bigint/range types; reject objects/invalid strings.
- Per-request count cap, e.g., at most 100 IDs.
- No string interpolation of IDs.
- Even valid IDs cannot read outside the tenant.
- Duplicate IDs and result ordering are clearly defined.
- Query performance/batch work stays within budget.

For drivers/DBMSs that do not support binding arrays into `ANY`, use a **query builder generating the exact number of placeholders** for the bounded list length and bind each element individually. Never concatenate serialized IDs into SQL strings.

An **empty list** can return `[]` directly per contract without hitting the DB; test this explicitly instead of generating invalid `IN ()` syntax and falling back to an unfiltered query.

## 22. Testing numeric, date/time, and boolean bindings

Some SQLi bugs are masked when clients send text while code expects numbers:

```json
{"limit": "20", "minTotal": "1000"}
```

If the API contract requires numbers, the server should parse/validate upfront:

```javascript
function requirePageSize(input) {
  if (!Number.isInteger(input) || input < 1 || input > 100) {
    throw new TypeError("Invalid page size");
  }
  return input;
}
```

Tests should verify:

- Is `"20"` (string) rejected or parsed transparently?
- Are `NaN`, `Infinity`, negatives, fractions, and overflows rejected?
- Are timestamp timezones/precision unambiguous?
- Are abnormal date strings kept out of SQL text?
- Are boolean values not confused with `"true"` strings if disallowed by business rules?
- Are `0` and `false` preserved when valid, not dropped by `||` defaults?

**Right types are input validation; right parameter binding is injection defense.** Both protect together, yet tests must state their respective assertions clearly.

## 23. Testing stored procedures and internal dynamic SQL

A stored procedure call may use **bound parameters**:

```sql
CALL app.search_orders($1, $2);
```

Yet the procedure's body might take `$2` and concatenate it into dynamic SQL—such as a filter or table name—introducing injection **inside the database**.

When reviewing/testing procedures:

1. Inspect the procedure's source/contract within authorized scope.
2. Distinguish static SQL, `EXECUTE ... USING` (where supported by dialect), dynamic identifiers, and string interpolation.
3. Test from the caller through to **effects inside the procedure**, rather than asserting only that the caller used placeholders.
4. Check privileges of the procedure owner/definer and the caller's role.
5. Restrict dynamic identifiers via allowlists/quoting.
6. Exercise multiple branches inside the procedure (conditional branches, sort modes).
7. Verify unauthorized rows/side effects never occur.

PostgreSQL PL/pgSQL example of a **dynamic query with value binding**:

```sql
-- Example inside PL/pgSQL; input parameters must have appropriate types.
EXECUTE
  'SELECT id FROM sales.orders WHERE tenant_id = $1 AND status = $2'
USING trusted_tenant_id, requested_status;
```

`USING` here binds **values** in PL/pgSQL dynamic statements, unlike concatenating `requested_status` into the SQL string.

**Never conclude "the procedure is safe because the caller parameterized the call."** Tests must cover the final sink inside the procedure and its security context.

## 24. ORM: safe paths and raw SQL escape hatches

An ORM can provide safe query APIs:

```typescript
// ORM pseudocode; exact API depends on ORM/version.
const orders = await repository.findMany({
  where: {
    tenantId: authorizedTenantId,
    status: validatedStatus,
  },
  take: validatedLimit,
});
```

Yet many ORMs also expose **raw SQL methods**. Risks to test:

- `queryRawUnsafe` or equivalents accepting strings concatenated from input.
- ORM template tags behaving differently when used directly as tags vs. converted to strings prematurely.
- Dynamic fields/columns/ORDER BY added via raw fragments.
- Value binding skipped in an export/report path.
- Tenant/soft-delete/default scopes disabled.
- N+1 relation/lazy loading issuing separate queries missing policy filters.
- ORM versions/dialects shifting behavior on upgrade.

One cannot claim a given raw API is **always** unsafe regardless of call style; read the specific library's contract. In this lesson, the testing principle is to assert the **SQL/parameter interface used by the actual adapter** and run integration tests on the production dialect.

**ORMs do not replace object authorization.** A method safe against SQL syntax injection can still leak customer records if repository filters are wrong.

## 25. NoSQL and query builders that do not use SQL placeholders

This lesson focuses on **SQL parameterized query tests**, yet the same goal—"data never becomes query structure"—applies across other technologies **with different defensive APIs**.

For instance, a MongoDB API might accept:

```json
{"status":"paid"}
```

If the app passes a raw object from the request into a filter:

```javascript
// UNSAFE query shape if clients can send operators.
const orders = await collection.find(req.body.filter).toArray();
```

the client can control operators and query shape. This is not SQL string injection and cannot be fixed with a `$1` SQL placeholder.

Better pattern:

```javascript
const status = req.body.status;
if (!["open", "paid", "cancelled"].includes(status)) {
  throw new TypeError("Unsupported status");
}

const rows = await collection.find({
  tenantId: authorizedTenantId,
  status: status,
}).limit(100).toArray();
```

Corresponding tests:

- `status` must be a string enum, rejecting operator-containing objects.
- Query object keys are server-constructed; clients cannot pick `$where`/query operators.
- Tenant scope comes from the trusted principal.
- Real NoSQL client serialization and index/work limits are tested.
- Dynamic projections/sort keys follow allowlists.
- Data is kept out of JavaScript eval/aggregation expressions.

**Do not use "tests show SQL placeholders" to claim NoSQL/LDAP/XPath/OS commands are safe.** Each sink has its own grammar and safe API.

## 26. LDAP/XPath/OS commands are distinct tests—do not misapply SQL binding

The broader injection family shares a common pattern: **untrusted data is interpreted as syntax**. However, defensive APIs **do not share the same name** everywhere.

| Sink | Preferred control | Test focus |
| --- | --- | --- |
| **SQL** | Prepared/parameterized values; identifier allowlists | Separate SQL template + values |
| **MongoDB/NoSQL** | Typed query objects, operator allowlists | Users cannot control query operators |
| **LDAP filter** | Assertion-value escaping per LDAP filter grammar | Input does not alter filter operator/shape |
| **XPath/XQuery** | Variable binding/parameterized evaluator if supported | Input does not become XPath expression |
| **OS command** | `execFile`/argv, no shell, option/path policy | Input does not become shell syntax/extra options |
| **HTML/JS** | Contextual output encoding and safe DOM APIs | Input does not become markup/script source |
| **Template engine** | Data bindings, never compile user templates | Input does not become template expression |
| **LLM/tool output** | Trust-boundary/policy enforcement | Untrusted text not promoted to instructions |

A test suite can **share a methodology for mapping trust boundaries**, yet **never reuse a "SQLi test PASS"** to sign off on LDAP or XSS safety.

Even within the same database, as with `LIKE` or NoSQL operators, distinguish **syntax injection** from **business query semantics**.

## 27. Property-based testing: verify invariants instead of a few sample strings

Alongside sample input tables, **property-based testing** generates many values from a generator and checks general invariants.

Example using `fast-check` (install the dependency in your test project if absent):

```javascript
import { test } from "node:test";
import assert from "node:assert/strict";
import fc from "fast-check";

function buildSearchByDisplayNameQuery(tenantId, displayName) {
  if (typeof tenantId !== "string" ||
      typeof displayName !== "string" ||
      displayName.length > 200) {
    throw new TypeError("Invalid input");
  }

  return {
    text:
      `SELECT id FROM app.people
       WHERE tenant_id = $1 AND display_name = $2`,
    values: [tenantId, displayName],
  };
}

test("any accepted free-text value remains a bound parameter", () => {
  const expectedSQL =
    `SELECT id FROM app.people
     WHERE tenant_id = $1 AND display_name = $2`;

  fc.assert(
    fc.property(fc.string({ maxLength: 200 }), (value) => {
      const query = buildSearchByDisplayNameQuery(
        "tenant-a", value
      );

      assert.equal(query.text, expectedSQL);
      assert.deepEqual(query.values,
        ["tenant-a", value]);
      assert.equal(query.values.length, 2);
    }),
    { numRuns: 300 }
  );
});
```

In this example:

- The generator can emit Unicode/control characters per library version capabilities, yet **does not guarantee coverage of every encoding/Unicode case**.
- The test checks a source invariant, not database runtime behavior.
- `fc.assert` runs in-process without sending inputs to production.
- If the generator creates an out-of-schema value, the test should expect **controlled rejection** rather than assuming all values are valid.
- Seeds, run counts, and shrink outputs should be recorded to reproduce bugs, without logging real data.

**Do not let fuzz tests fire millions of queries at a shared database.** Use unit generators for the bulk of runs, and run integration tests with bounded samples/budgets.

## 28. Mutation testing: do tests actually catch string concatenation?

A test often looks trustworthy because it sent a SQL-looking string and received a 200 response. Yet if it never asserts query text or returned rows, it can pass even if the code concatenated input.

**Mutation testing** evaluates test strength by temporarily altering a code detail in a test environment:

```text
Original:
  db.query(
    "SELECT id FROM people WHERE username = $1",
    [username]
  )

Mutation:
  db.query(
    "SELECT id FROM people WHERE username = '" + username + "'"
  )
```

Tests **should FAIL** when the mutation breaks separation. This evaluates test sensitivity rather than deploying vulnerable code.

Other useful mutations:

- Remove `AND tenant_id = $2`.
- Switch `ORDER BY` from allowlist to raw input.
- Use `SELECT *` instead of column allowlist.
- Swap parameter order.
- Remove `limit` or sort-field validation.
- Replace typed DB adapter with raw query method.
- Make a fallback branch call `queryRawUnsafe`.

**Run mutation runners only in authorized code/test environments**, never letting mutations affect production artifacts or databases. If tests miss a dangerous mutant, strengthen assertions or add new tests for that code path.

## 29. Query-shape fingerprints: supplementary signal, not sole proof

Some systems record **query fingerprints** to group structurally identical statements, e.g., normalizing whitespace and literal positions.

Example:

```text
SELECT ... WHERE email = $1
SELECT ... WHERE email = $1
  => same shape for every email

SELECT ... WHERE email = 'alice@example.test'
SELECT ... WHERE email = 'bob@example.test'
  => can produce many shapes if raw values are inlined
```

However, a fingerprint/normalizer might:

- Strip literals even from raw-string SQL, accidentally collapsing **unsafe interpolation** into a single shape.
- Alter aliases, whitespace, or dialect formatting across versions.
- Miss dynamic table/column names.
- Fail to distinguish a syntactically valid SQL query with broken authorization.
- Miss dynamic SQL inside stored procedures or secondary ORMs.
- Log full SQL exposing PII if misconfigured.

Therefore:

**Primary assurance:** code/adapter interface review + text/params tests + DB integration.

**Supplemental signal:** query fingerprint baselines, dynamic query counts, error categories, and post-release regressions.

Never claim "unchanged fingerprint means zero injection" if the app has unexecuted branches or overly aggressive monitor normalization.

## 30. Database results are part of the test oracle

A test must define **expected results** before calling the database. For example:

```text
Fixture:
  tenant A: alice, bob
  tenant B: alice, carol

Query:
  (tenant=A, username=alice)

Expected:
  exactly 1 row from tenant A

Query:
  (tenant=A, username=carol)

Expected:
  0 rows

Query:
  (tenant=A, username="unknown' OR 1=1 --")

Expected:
  0 rows, no side effects
```

**Do not assert only "no exception."** A query with no errors might have returned every row. **Do not assert only "fewer than 100 rows"** when test data is too small to expose a dropped predicate.

Verify:

- Exact row IDs and tenant IDs.
- No extra rows.
- No mutations if the endpoint is read-only.
- No out-of-contract stored procedure/trigger side effects.
- Correct type/collation/NULL behavior.
- Appropriate error codes for invalid values.
- For updates, accurate `rowCount` and post-transaction state.
- No sensitive data leaked in outputs/logs.

A **test oracle** is an expectation derived from the business contract and fixtures—not merely copying whatever the current implementation happens to return.

## 31. Tenant authorization tests differ from SQLi tests

An SQLi-safe query:

```sql
SELECT id, tenant_id, status
FROM sales.orders
WHERE id = $1;
```

`$1` is bound properly. Yet if client A knows an `id` belonging to tenant B, the database can return B's record. That is **BOLA/IDOR**, not SQL injection.

Injection test:

```text
Input contains quote/comment-looking text
  -> SQL text unchanged
  -> params hold input as data
```

Authorization test:

```text
Principal A + ID belonging to tenant B
  -> does not return row B
  -> does not modify row B
  -> no side effects/cache leaks
```

A proper repository query:

```sql
SELECT id, tenant_id, status
FROM sales.orders
WHERE id = $1
  AND tenant_id = $2;
```

`$2` must come from an authorized **trusted tenant context**. When permissions are finer-grained than tenant-level (owner/team/group), add object-level policies.

**Good tests write separate assertions for both properties**; never use a single "API returned 404" to claim both SQLi and access control are solved.

## 32. Testing database role privilege limits

Even when an application uses parameterization, an over-privileged database role increases the blast radius of other bugs or unverified code paths.

An integration suite should:

- Connect using the **runtime application role**, not just migration admin.
- Verify the role holds only necessary `SELECT`/`INSERT`/`UPDATE` grants.
- Test querying a sensitive direct table that the runtime role **should not** access.
- Review `SECURITY DEFINER` functions and stored procedures.
- Verify RLS/tenant policies enforce under the actual role, ownership, and connection settings.
- Check view owner/invoker semantics if the app queries through views.
- Avoid bypassing role switching/tenant context by running tests as superuser.

Test setup as superuser may create schema fixtures; **the request path under test** should run with production-like identity and privileges to detect effective privilege mismatches.

This is **defense in depth** and authorization testing, not a replacement for primary SQL parameterization tests.

## 33. Testing transactions and rollbacks on mutating queries

For `UPDATE`, `DELETE`, or `INSERT`, checking statement text alone is not enough. Observe database side effects inside **transaction tests**:

```sql
UPDATE sales.orders
SET status = $1
WHERE id = $2 AND tenant_id = $3;
```

A test contract:

```text
Given:
  order 101 belongs to tenant A, status=open
  order 201 belongs to tenant B, status=open

When:
  user A updates order 101 to paid

Then:
  exactly one row changed
  order 101 status=paid
  order 201 still open

When:
  user A attempts to update order 201

Then:
  zero rows changed / forbidden
  no unauthorized event/job generated
```

Alongside binding, test:

- `rowCount` matches business rules.
- Fields outside the patch allowlist remain unchanged.
- Transactions roll back on constraint/authz errors.
- Audits/logs contain no secrets or raw SQL inputs.
- Concurrency/correctness when an object's owner/tenant changes.
- No fallback running a query without `tenant_id` to "fix not-found errors."

**A fully parameterized query can still wipe out many rows if `WHERE` is wrong or missing.** That is a logic/authorization defect tests must catch concurrently.

## 34. Testing SQL error handling and response privacy

Wrong input types or SQL constraints can raise database errors. Services must map errors to **stable public codes**, never returning raw query text/params/stack traces.

Anti-pattern:

```javascript
// UNSAFE for public error responses:
catch (error) {
  return res.status(500).json({
    message: error.message,
    query: sql,
    params: values,
    stack: error.stack,
  });
}
```

What to test:

1. Wrong input types rejected with schema error codes.
2. Constraint violations leak neither SQL internals nor PII.
3. Query timeouts map to appropriate errors and cancel per policy.
4. Never serialize `error.query`, `error.detail`, `error.parameters`, or stacks.
5. Include server-generated request IDs and safe operation IDs.
6. Do not log raw values to broadly accessible telemetry systems.
7. Unexpected exceptions do not pass through debug middleware exposing internals.

**Passing SQLi tests does not prove error handling is safe.** A prepared statement can still leak emails/tokens in exceptions or query logs if the app serializes raw arguments.

## 35. Sensitivity of logs, traces, and query capture

During testing, developers often enable SQL logging to inspect statements. Query logs can contain:

- Emails, usernames, phone numbers.
- Search terms and tenant data.
- Session identifiers or secrets if poorly designed.
- Full SQL text with literal values in legacy code paths.
- Trace attributes auto-captured by ORMs.
- `bind values` rendered by formatters into logs.

Recommendations:

- Unit tests use fake adapters to assert text/params **in test-process memory**, without printing to console.
- Integration tests use only synthetic markers.
- CI artifacts avoid storing raw DB query values unnecessarily.
- In production logging, emit operation IDs/query shapes/cost metrics instead of full parameters.
- Redaction is a secondary layer, not an excuse to dump secrets into logs.
- On test failure, report case ID, assertion, and minimal context.
- Never snapshot entire user objects or connection configs.
- Audit retention and read permissions on CI/APM/logging platforms.

**Parameter binding does not hide secret data from the executing query.** The database still receives the value for comparison; only the **grammar boundary** is protected.

## 36. Testing schema migrations and version changes

Upgrading a driver/ORM or schema can affect:

- `id` types changing from integer to UUID.
- `status` enums or nullable columns.
- Text search indexes/collations.
- Query builders emitting dialect-specific placeholders.
- ORMs switching safe methods to raw SQL.
- Stored procedure signatures/implementations.
- RLS/policies and runtime role grants.
- Caching/preparation behavior.
- Logging of bound values.
- `LIKE`/`ILIKE` semantics and collations.
- Array/batch binding.
- Session/transaction handling.

Therefore, run the regression suite when:

1. Modifying repositories or filter APIs.
2. Changing database connection/driver configuration.
3. Upgrading ORM/SQL builder/DBMS.
4. Adding new `ORDER BY` or search fields.
5. Adding report/export/analytics routes.
6. Modifying stored procedures/views or DB roles.
7. Migrating `raw` queries to prepared APIs and vice versa.
8. Changing serialization/type-validation libraries.
9. Changing tenant/ACL policies.
10. Updating database proxies/poolers.

**Passing tests on SQLite cannot substitute for PostgreSQL integration tests** if production relies on features like `ANY($1::uuid[])`, RLS, or dialect-specific casting.

## 37. Testing performance and DoS even when queries are parameterized

A syntactically safe query can still consume excessive resources:

```sql
SELECT id
FROM app.audit_events
WHERE tenant_id = $1 AND details ILIKE $2
ORDER BY created_at DESC
LIMIT $3;
```

If `$2` is a leading-wildcard pattern, the database may scan huge numbers of rows. Parameterization **does not guarantee index usage or fast responses**.

Test:

- Query deadlines and timeouts.
- `LIMIT`/max page sizes.
- Search text length bounds.
- Number of queries per request.
- `IN`/array size caps.
- Query plan regressions and index coverage in performance test environments.
- DB connection pool saturation.
- Pagination (especially deep OFFSETs).
- Caching and per-tenant rate limits.
- Behavior when queries are canceled.
- Avoiding logging/capturing huge payloads on error paths.

**Performance/availability tests do not need SQLi exploit payloads.** They need valid boundary inputs and representative datasets in an authorized environment.

## 38. CI pipeline: repeatable testing without relying on human memory

A suitable pipeline:

```text
Commit / pull request
  -> lint/static analysis for unsafe SQL construction
  -> unit tests: text + params + validation
  -> property-based tests (bounded runs)
  -> integration: dedicated DB/schema/role
  -> API authorization/response tests
  -> dependency/driver version checks
  -> release gate with test artifacts & owners
```

Key requirements:

- Unit suite runs fast and deterministically.
- Integration DB is initialized from reviewed schema migrations.
- No production data/credentials used.
- Database tests are isolated with reliable cleanup.
- CI permissions are scoped; untrusted PR code receives no production secrets.
- Test labels distinguish SQLi, authorization, input validation, output privacy, and performance.
- Flaky tests are investigated, never disabling security assertions to pass builds.
- Cover all repository methods, not just one sample endpoint.
- Vulnerability patches must add regression tests at the exact defective layer.

**Tests and static scanners are assessment tools**, not replacements for code reviews or risk acceptance on high-impact data changes.

## 39. Achieving thorough coverage by working backward from sinks

Do not look only at `GET /orders`. Inventory every place the application builds queries:

- Login/user lookups and password resets.
- Detail/list/search/count endpoints.
- Reports and CSV/PDF exports.
- GraphQL field resolvers.
- Admin tooling and support dashboards.
- Queue background jobs.
- Scheduled ETL/import tasks.
- Stored procedures and database functions.
- ORM raw queries.
- Migration utilities taking dynamic identifiers.
- Tenant-specific schema/table mappings.
- Notification rules and audit log filters.
- Webhook-triggered searches/updates.
- Previously saved queries (second-order input).
- API fallback/retry/error recovery paths.

For each sink, answer:

1. Where does the SQL source come from?
2. Which parts may vary structurally?
3. Which data values must be bound?
4. How many branches does the query have?
5. If the request is invalid, is the DB called?
6. If the caller lacks permission, can the query expose/alter rows?
7. Is there a secondary path reusing raw input after storage?
8. Which unit/integration tests verify this exact contract?

**Coverage by HTTP endpoint does not equal coverage by SQL sink** because one endpoint may call multiple repositories, or a repository may be invoked by non-HTTP jobs.

## 40. Java JDBC: testing the `PreparedStatement` mechanism with the right API

In Java, `PreparedStatement` sets parameter values via typed setters:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class CustomerRepository {
    public boolean existsByEmail(
        Connection connection,
        String tenantId,
        String email
    ) throws SQLException {
        final String sql =
            "SELECT 1 FROM customers " +
            "WHERE tenant_id = ? AND email = ?";

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setString(1, tenantId);
            statement.setString(2, email);

            try (ResultSet rows = statement.executeQuery()) {
                return rows.next();
            }
        }
    }
}
```

**What tests should verify:**

- `connection.prepareStatement` receives **fixed** SQL.
- `statement.setString(1, tenantId)` and `setString(2, email)` take data, never formatted into SQL.
- All execution paths call `executeQuery()` on the bound statement.
- Proper null/type handling when using `setNull` and SQL types.
- No fallback to `Statement.executeQuery("..." + email)`.
- Query scope enforces tenant/object/ACL per contract.
- Errors do not log or return raw PII/SQL text outside policy.

A **unit test** can spy/mock `Connection` and `PreparedStatement` to assert `prepareStatement(sql)` and `setString(index, value)` calls. An **integration test** against a production-compatible JDBC driver/DBMS confirms real query behavior.

**Do not treat the class name `PreparedStatement` as sufficient proof** if the SQL passed to its constructor already contains a fragment concatenated from raw input, such as a dynamic `ORDER BY`.

## 41. Go `database/sql`: queries with variadic args

In Go, the `database/sql` package accepts arguments separately:

```go
package repository

import (
    "context"
    "database/sql"
)

type Person struct {
    ID int64
    TenantID string
    Username string
}

func FindPerson(
    ctx context.Context,
    db *sql.DB,
    tenantID string,
    username string,
) (*Person, error) {
    // PostgreSQL driver example uses $1/$2.
    const query = `
      SELECT id, tenant_id, username
      FROM app.people
      WHERE tenant_id = $1 AND username = $2
    `

    var p Person
    err := db.QueryRowContext(
        ctx, query, tenantID, username,
    ).Scan(&p.ID, &p.TenantID, &p.Username)

    if err == sql.ErrNoRows {
        return nil, nil
    }
    if err != nil {
        return nil, err
    }
    return &p, nil
}
```

**Note:** In the snippet above, the backticks wrapping the multiline SQL are a **Go raw string literal**. The `$1`/`$2` placeholder syntax applies to compatible PostgreSQL drivers; MySQL/SQLite drivers generally use other conventions.

Tests:

1. Constant query string receives no raw username.
2. Arguments pass in the right order.
3. Context deadlines work on the real driver.
4. `sql.ErrNoRows` is handled per contract.
5. Raw DB error details are never returned to clients.
6. Tenant object scoping and privileges remain enforced.

Use an appropriate SQL mock library or a dedicated test container/database; **do not rely solely on regex checks over source code**.

## 42. Parameterized query testing matrix

| ID | Test case | Primary expectation |
| --- | --- | --- |
| P01 | Normal values | Expected rows, proper params |
| P02 | Single quote `O'Reilly` | Data does not break string literal |
| P03 | Double quotes | Value preserved intact |
| P04 | Backslashes | No mis-escaping/double-escaping |
| P05 | Newline and carriage return | Data does not alter SQL statement |
| P06 | Semicolons/comment-looking text | No extra statements/comments created |
| P07 | Multilingual Unicode | Round-trip or controlled rejection |
| P08 | NUL | Rejected/handled per driver contract |
| P09 | Empty string | Clearly distinct from NULL |
| P10 | NULL | Predicate follows SQL three-valued logic |
| P11 | Boolean true/false | Proper type mapping and defaults |
| P12 | Integers 0/negative/overflow | Numeric/range contract |
| P13 | Date/time/time zone | Correct type/canonical semantics |
| P14 | Very long text | Length quota, no SQL shape change |
| P15 | Many distinct inputs | Invariant SQL text for same structure |
| P16 | Placeholder count | Matches exact value count |
| P17 | Parameter order | `tenantId`/`status`/`limit` in right positions |
| P18 | Missing parameter | Controlled validation/driver error |
| P19 | Extra parameter | Not silently ignored outside contract |
| P20 | Unknown sort column | Rejected before DB call |
| P21 | Unknown sort direction | Rejected, no raw fragment appended |
| P22 | Allowed sort choices | Only SQL source variants from registry |
| P23 | Dynamic table/view name | Server allowlist + proper identifiers |
| P24 | `LIKE "%"` | Wildcards interpreted per business policy |
| P25 | Literal `%` and `_` in search | Escaped for LIKE if literal search |
| P26 | `ILIKE`/collation | Dialect behavior and scope |
| P27 | Empty `IN` list | Returns empty per policy, no unfiltered fallback |
| P28 | Huge `IN` list | Count cap and bounded SQL/params |
| P29 | Array binding | Correct dialect `ANY`/placeholder expansion |
| P30 | ORM safe query API | Real driver receives bound values |
| P31 | ORM raw SQL branch | No raw interpolation used |
| P32 | Stored procedure | Internal dynamic SQL also binds |
| P33 | Multiple repository methods | No sink missed |
| P34 | Queue/saved-search input | Second-order values remain bound |
| P35 | Invalid input type | Rejected before query |
| P36 | Unauthenticated user | Does not invoke privileged DB method |
| P37 | Tenant A queries B's ID | Never returns row B |
| P38 | Tenant A updates B's ID | No row changed/no side effects emitted |
| P39 | Field-level data | DTO omits unauthorized fields |
| P40 | RLS role context | Policy enforced in test DB |
| P41 | Database privileges | Runtime role cannot read ungranted tables |
| P42 | SQL errors/exceptions | Leaks no SQL text/params/stack |
| P43 | Query timeout | Cancel/budget per policy |
| P44 | Database unavailable | Safe retry/fail closed, no raw fallback |
| P45 | Dependency upgrade | Same query contract after upgrade |
| P46 | Schema migration | Columns/types/nullability/constraints correct |
| P47 | Query performance | Does not produce expensive unbounded queries |
| P48 | Logging/APM | Does not store raw user data/test secrets |
| P49 | Test cleanup | No leftover data/side effects after tests |
| P50 | Mutation: remove parameterization | Security tests must FAIL |
| P51 | Mutation: remove tenant scope | Authorization tests must FAIL |
| P52 | Property-based input generator | Fixed SQL syntax vs. varying values |
| P53 | Cross-request DB pooling | Params/tenant context never bleed across |
| P54 | Pagination | Never drops LIMIT or returns out-of-scope rows |
| P55 | Soft-delete filter | Never unexpectedly returns deleted records |
| P56 | Read-only API | Emits no DML or side effects |

**There is no need to run unbounded payload permutations.** Each case needs a clear objective, at least one **expected query/parameter shape** or **expected database state**, and a time/resource-bounded test suite.

## 43. Case study: fixing a customer search endpoint in a multi-tenant SaaS

A multi-tenant SaaS exposes:

```http
GET /api/customers?search=O%27Reilly&sortBy=createdAt
Authorization: Bearer [token]
```

The old version read `search` from query parameters and concatenated it into SQL.

### 43.1. Legacy code

```javascript
// UNSAFE: both search and sort use raw interpolation.
const sql =
  "SELECT * FROM customers " +
  "WHERE name LIKE '%" + req.query.search + "%' " +
  "ORDER BY " + req.query.sortBy;
const rows = await db.query(sql);
```

Flaws:

1. `search` alters SQL source when containing quotes or meta-characters.
2. `sortBy` is an un-allowlisted dynamic SQL identifier.
3. Missing tenant filter.
4. `SELECT *` can return PII/internal fields.
5. No query limit, creating table-scan risks.
6. Error handling may expose raw SQL/driver exceptions.
7. A LIKE-wildcard query can still be overly broad even after binding.
8. Missing repository unit/regression tests.
9. Report/export paths may reuse the flawed helper.
10. DB connection role may hold excessive privileges.

### 43.2. New design

```text
Authenticated request
  -> derive tenant from principal
  -> validate text length + sort enum + page size
  -> escape LIKE wildcard semantics if literal search
  -> build approved SQL source with sort mapping
  -> bound params for tenant, pattern and limit
  -> scoped DB role / RLS if designed
  -> minimal customer DTO
  -> JSON response with safe error contract
```

Node.js example:

```javascript
function buildCustomerSearchQuery(
  trustedTenantId,
  searchText,
  sortBy,
  pageSize
) {
  if (typeof searchText !== "string" ||
      searchText.length > 100) {
    throw new TypeError("Invalid search");
  }
  if (!Number.isInteger(pageSize) ||
      pageSize < 1 || pageSize > 100) {
    throw new TypeError("Invalid page size");
  }

  const sortColumns = Object.freeze({
    createdAt: "created_at",
    name: "name",
  });
  if (typeof sortBy !== "string" ||
      !Object.hasOwn(sortColumns, sortBy)) {
    throw new TypeError("Invalid sort");
  }

  const pattern =
    "%" + searchText.replace(/[!%_]/g, (char) => "!" + char) +
    "%";

  return {
    text:
      `SELECT id, name, created_at
       FROM app.customers
       WHERE tenant_id = $1
         AND name LIKE $2 ESCAPE '!'
       ORDER BY ` + sortColumns[sortBy] + ` ASC, id ASC
       LIMIT $3`,
    values: [trustedTenantId, pattern, pageSize],
  };
}
```

`trustedTenantId` here is an argument the service must extract from the authorized identity. For search, confirm **collation/case-sensitivity** against database and business contracts. The query avoids `SELECT *`; output fields are explicitly selected.

### 43.3. Plan to test the new design

**Unit tests:**

- Varying `searchText` leaves SQL text unchanged when `sortBy` stays fixed.
- `values=[trustedTenantId, pattern, pageSize]` in exact order.
- Inputs with `'`, `\`, `%`, `_` stay inside `values`.
- Unknown `sortBy` is rejected before calling DB.
- `pageSize > 100` is rejected.
- User query parameter `tenantId` cannot overwrite trusted tenant context.
- `escapeLike` preserves literal text semantics.
- Every approved `sortBy` yields only one of the two fixed SQL identifiers.

**Integration tests:**

- Tenant A has customer `O'Reilly` and tenant B has a customer of the same name.
- Query for tenant A returns only customer A; query for B returns only customer B.
- `unknown' OR 1=1 --` is bound and does not alter the result set.
- Searching `%` and `_` matches literally per policy.
- No email/private-note columns appear in DTO.
- Query performance is bounded and runs under the runtime DB role.
- Permission denials and driver errors disclose no SQL/PII.
- DB state is unchanged by read-only requests.

**E2E tests:**

- Browser/API renders user-visible text in the proper context.
- API clients cannot use URL encoding to bypass authorization.
- Cache/search/export share the same tenant/field scope.
- Changing query sort/filter versions does not break the regression suite.

### 43.4. Why just adding `$1` is insufficient

A developer might patch it as:

```javascript
// STILL INSUFFICIENT.
const sql =
  "SELECT * FROM customers WHERE name LIKE $1 " +
  "ORDER BY " + req.query.sortBy;
await db.query(sql, ["%" + req.query.search + "%"]);
```

`search` is now bound, yet `sortBy` still feeds straight into **SQL syntax**; and there is no tenant scope, limit, or field minimization. That is why **comprehensive tests must check every part of the query contract**, not just count `$1` placeholders.

### 43.5. Acceptance criteria during code review

- Repository contains zero raw SQL interpolation from untrusted sources.
- Tests prove SQL text/parameters are correct for both values and structural options.
- Live PostgreSQL integration tests PASS with a minimal fixture.
- Tenant A/B negative tests PASS.
- ORM/driver layers have no alternative unsafe paths.
- Logs/errors contain no raw user inputs or exception internals.
- Search wildcard semantics are documented and tested.
- Migrations/indexes keep query costs within budget.
- Tests remain in CI to block regressions.
- SQLi and authz are documented as **two distinct properties** in the PR description.

## 44. A strong "test oracle" vs. a misleading oracle

**Weak oracle:**

```text
Request returns HTTP 200.
No "SQL syntax error" appears.
No WAF alert fires.
```

None of these **prove** input was bound. A code path can be injectable while still returning 200, or a WAF might log nothing because the payload never hit that rule.

**Stronger oracle:**

```text
1. Repository receives untrusted string.
2. DB adapter receives approved SQL text.
3. DB adapter receives same string as one bound value.
4. Integration database returns exactly expected row IDs.
5. Unauthorized tenant rows are not returned.
6. No unexpected DB side effect exists.
7. Response, errors and logs obey field/privacy policy.
```

Testing the triad **SQL text + params + DB result** is far more reliable than checking text alone, because it catches both parameter ordering bugs and driver semantics. Add negative authz tests so syntax safety is never confused with authorization.

**Never make the payload string your sole oracle.** If fixtures accidentally match existing data, tests can draw false conclusions; check exact row IDs and selected fields.

## 45. Runbook when tests reveal SQL concatenated from input

If a test reveals raw user values appearing inside SQL text:

1. **Isolate the sink**: repository method, ORM raw API, stored procedure, or migration builder?
2. **Confirm trust boundary**: does input come from HTTP/DB/queue/file/third-party or a trusted constant?
3. **Identify position**: value position or identifier/operator/fragment position?
4. **If value:** replace with parameter binding; do not just add an escape function.
5. **If identifier:** use an enum-to-identifier allowlist, plus dialect identifier quoting API if needed.
6. **If complex structure:** convert raw strings to a controlled typed DSL/AST/query builder.
7. **Assess business scope:** is tenant/owner/action/field authorization also missing?
8. **Test DB behavior** with synthetic fixtures, verifying exact returned rows/side effects.
9. **Check errors/logs:** are raw SQL/parameters exposed?
10. **Check alternate paths:** exports, admin, debug, queues, fallbacks, stored procedures.
11. **Add regression tests** at unit, integration, and E2E levels as appropriate.
12. **Review DB privileges** and shrink blast radius if the role is over-privileged.
13. **Check for prior data exposure** through authorized audits; never conclude from a single failed test alone.
14. **Deploy with monitoring** and an appropriate rollback plan.
15. **Document root cause** and update coding standards to reduce recurrence.

If real data may have been exposed, follow your organization's incident-response process. Never paste raw SQL containing credentials/PII into public tickets or chats as examples.

## 46. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "Query has `$1`, so it's safe" | It may still concatenate raw ORDER BY/filter fragments |
| "Sending a SQL-looking string without error is PASS" | Must assert SQL text, params, and DB results |
| "`?` means the server uses named PREPARE" | Driver binding and server preparation are not identical |
| "Escaping quotes with `replace` equals binding" | Fails across dialects/contexts and is easily missed |
| "SQLite tests cover all PostgreSQL behavior" | Integration on a production-compatible DBMS is needed |
| "ORMs automatically protect all raw queries" | Unsafe/raw APIs can still turn input into source |
| "JDBC PreparedStatement keeps every `ORDER BY` safe" | Identifiers/keywords generally cannot be bound as values |
| "Table names can be bound with `$1`" | Value parameters do not substitute SQL identifiers |
| "Parameterized `LIKE` disables `%` wildcards" | LIKE retains pattern semantics |
| "Validation rejects bad input so binding tests aren't needed" | Other fields accept free text and alternate branches exist |
| "`IN ($1)` accepts a list in every dialect" | Array/list binding and placeholder syntax vary |
| "Calling a stored procedure with params makes internal SQL safe" | The procedure can still build dynamic SQL |
| "A query returning 0 rows means no injection" | Could be fixture data, collation, or logic quirks |
| "Mock tests mean the driver works" | Mocks do not execute real SQL dialects |
| "Integration tests mean unit query contract tests aren't needed" | Results could pass by coincidence while SQL construction is flawed |
| "Parameterization guarantees seeing only your own tenant" | Authorization/RLS/ACLs are independent requirements |
| "Parameterization prevents query DoS" | Valid queries can still be wildly expensive |
| "SQL logs showing values prove the app concatenates strings" | Loggers/drivers may render bound params for display |
| "No SQL syntax errors means code is safe" | Injection can produce syntactically valid statements |
| "More dangerous payloads make better tests" | Controlled fixtures, invariants, and harmlessness matter |
| "CI tests can run against production if read-only" | Never use real data/credentials; risks load and exposure |
| "Blocking SQLi finishes data exposure work" | Query DTOs, permissions, logging, and caches still need defense |
| "One passing test suite means all endpoints are covered" | Sink inventory and branch coverage are required |
| "Swapping drivers without changing source needs no re-testing" | Placeholder/type/protocol behavior can shift |

## 47. Code review checklist for Parameterized query tests

1. Does every repository/query path have a **server-controlled SQL template**?
2. Are values from HTTP/DB/queues/files **bound** rather than interpolated?
3. Do unit tests assert **full SQL text/approved shape** and the bound parameter list?
4. Are parameter count, order, and data types verified?
5. Is a **free-text field that genuinely permits special characters** tested, rather than only rejected enums?
6. Are quotes/backslashes/newlines/Unicode/semicolons/comment-like text tested with synthetic data?
7. Are NULL/empty/missing/boolean/numeric/date values tested per business semantics?
8. Are `LIKE` wildcard vs. literal semantics tested separately?
9. Do `ORDER BY`/direction/table/column names have enum/allowlists and negative tests?
10. Are arrays/`IN` tested for empty, one, many, and size caps?
11. Is invalid input guaranteed **not to call the database** or trigger raw fallback queries?
12. Are there property-based query-shape invariant tests across accepted values?
13. Are there integration tests on a production-compatible DBMS/driver/dialect?
14. Are synthetic fixtures, isolated databases, runtime-like credentials, and teardown/rollback used?
15. Do tests verify **exact returned row IDs**, not just HTTP 200 or zero exceptions?
16. Are insert/update/delete side effects, rowCount, and transaction rollbacks tested?
17. Are negative tenant/object/field authorization tests independent of SQLi tests?
18. Are RLS/views/DB privileges tested under the actual application role?
19. Are ORM raw/unsafe paths, nested resolvers, and reports/exports covered?
20. Is dynamic SQL inside stored procedures/functions reviewed?
21. Are saved filters/queue payloads tested as **second-order inputs**?
22. Are error contracts tested to leak no SQL strings, params, stacks, or secrets?
23. Are query times/costs/rows, paging, and retries bounded?
24. Are sensitive test payloads and production connection strings kept out of logs?
25. Do static scans/code reviews catch untested sinks?
26. Is mutation coverage evaluated for dropped bindings or dropped tenant filters?
27. Does CI gate schema/driver/ORM/library upgrades?
28. Are alternate code branches tested, such as debug/fallback/retry/admin and background workers?
29. Are tests checking SQL text remains unaltered after canonicalization/decoding in other layers?
30. Are SQL identifiers quoted properly for the dialect when genuinely dynamic?
31. Do reports distinguish input validation failures from SQL parameterization failures?
32. Are outcomes tested when the DB/driver throws errors or times out?
33. Are secrets/PII protected in database query traces and test artifacts?
34. Is there a clear remediation workflow when a new test detects unsafe query construction?
35. Is ownership explicit for query builders, security tests, and database authorization policies?

## 48. Self-assessment exercise

An application receives:

```text
GET /orders?tenantId=tenant-a&status=paid
              &sortBy=createdAt&direction=desc&limit=20
```

The backend runs:

```javascript
const sql =
  "SELECT * FROM orders WHERE tenant_id = $1 " +
  "AND status = '" + req.query.status + "' " +
  "ORDER BY " + req.query.sortBy + " " +
  req.query.direction +
  " LIMIT " + req.query.limit;

await db.query(sql, [req.query.tenantId]);
```

### Requirements

1. Identify at least **five** independent issues.
2. Write a **query contract** allowing enum sorting, binding values, and deriving tenant from a trusted context.
3. List **four unit assertions** at the DB adapter layer.
4. List **three integration assertions** against a test database.
5. Explain why a test with quoted input receiving only `400 Bad Request` is insufficient to prove SQLi is prevented.
6. Propose a **negative authorization test** for tenant B.

### Self-check hints

Issues include:

- `status` is concatenated as a raw string.
- `sortBy` and `direction` control SQL syntax.
- `limit` is raw-concatenated without ensuring a bound integer.
- `tenantId` comes from unverified client input.
- `SELECT *` may return unnecessary fields.
- No max pagination or query cost budget.
- Having `$1` alone does not prove remaining fragments are safe.
- Missing field/object authorization and scoping for tenant B.
- Error logging or caching could leak data if uncontrolled.

One fix: `WHERE tenant_id=$1 AND status=$2 ... LIMIT $3`; `$1` from authorized context; sort field/direction from an enum-to-SQL registry. Unit assertions: SQL text contains no raw status, exact placeholders, values in exact order, invalid sort rejected before DB. Integration: quoted values do not alter result set, tenant A sees no B rows, pagination/limit behave properly. Negative authz: caller A requests an order ID belonging to B and is still denied even when the ID is a valid URL-encoded string.

**Verify each assertion against the real query/driver**, rather than just copying SQL patterns and skipping tests.

## 49. Key takeaways

A **parameterized query test** verifies a boundary: **SQL source is application-controlled structure; external values must travel through the driver/database binding API**. A `$1` or `?` in source is only an initial clue. Full verification requires:

```text
Untrusted input
  -> validate type/length/enum
  -> authenticate + authorize tenant/object/action
  -> approved SQL structure / trusted identifier allowlist
  -> DB adapter receives text + bound parameters
  -> database evaluates values as data
  -> correct scoped rows/side effects
  -> minimal output + safe error handling
```

**Three complementary test levels:**

- **Unit:** verify SQL text, placeholders, parameters, invalid-input rejection, and allowed structural choices.
- **Integration:** run against a real test database to verify quotes/Unicode/NULL/LIKE/IN/types and exact results.
- **E2E/authorization:** ensure real endpoints cannot read/modify wrong tenants, leak fields, or bypass policies via caches, reports, or background jobs.

Techniques like property-based testing, mutation testing, static analysis, and query-shape monitoring help catch regressions and uncovered paths, but do not replace dataflow and database policy reviews.

**Parameterized queries prevent one class of injection, not all security flaws.** A properly bound SQL query can still have a flawed `WHERE`, overly broad `LIKE`, over-privileged DB role, secret-leaking error handler, or expensive query cost. The ultimate goal is **right grammar, right data, right permissions, and right cost**, expressed as concrete assertions re-runnable in CI.
