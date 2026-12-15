# Integration query test

## Learning objectives

After this lesson, you will be able to:

- Explain that an **integration query test** tests the real path from repository/query builder through **driver/ORM → database/search engine → result or error**, rather than merely inspecting a mocked SQL string.
- Design tests proving **untrusted data remains a data value** when executing queries; quotes, delimiters, Unicode characters, whitespace, operators, or JSON objects must never become executable syntax.
- Test **parameter binding**, list/sort/filter/identifier mappings, **NoSQL operator allowlists**, SQL transactions, stored procedures, ORM raw queries, and paths through API/GraphQL.
- Verify **authorization in queries** across tenants, owners, ACLs, field projections, actions, nested relations, bulk updates/deletes, cursor pagination, and caches.
- Build isolated fixtures, test databases with production-like versions/schemas, least-privilege roles, transaction setup/rollback, and verify **database state after negative tests**.
- Distinguish **unit, integration, end-to-end (E2E), property-based, and fuzz testing**, and know what each catches as well as its limits.
- Measure **semantic correctness** (right rows, right fields, right side effects) alongside **security invariants** (no data leaks, no query syntax changes, no out-of-scope writes).
- Design regression tests for query failures, SQLSTATE, timeouts, serialization/deadlocks, and public error mapping without attempting to exploit production systems.
- Organize test suites in CI with synthetic data, bounded resources, cleanup, secret-free logging, and context-complete test matrices.

This lesson belongs to the **Testing** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection when untrusted data is interpreted as commands/queries/syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; defenses include parameterization, contextual output encoding, testing, and per-sink protections. This lesson focuses on **backend query integration testing**, while making clear that a query safe against injection **does not by itself prove authorization or output handling is safe**. The `SPECIAL_NOTE` for this lesson is empty.

## 1. Opening scenario: the SQL looks right, but what are we testing?

An API receives:

~~~http
GET /api/orders?orderId=o_105&sort=NEWEST
Authorization: Bearer [fake-token]
~~~

The repository might execute:

~~~js
const result = await db.query(
  `SELECT id, tenant_id, owner_id, total_cents
     FROM orders
    WHERE id = $1 AND tenant_id = $2 AND owner_id = $3
    ORDER BY created_at DESC`,
  [orderId, principal.tenantId, principal.userId]
);
~~~

A unit test using a fake driver can confirm the SQL string contains `$1`, `$2`, `$3` and the parameter array in the right order. However, that unit test **does not yet prove**:

- The real driver binds and handles values according to the expected data types.
- Database schema/indexes/collations cause the query to return the right record.
- Tenant/owner scoping actually excludes out-of-scope rows.
- `ORDER BY` in other code paths does not take raw input.
- `NULL`, Unicode, escaped strings, and invalid IDs are handled properly.
- Writes/rollbacks behave properly when a mutation fails.
- Errors from the database are not returned verbatim to HTTP/GraphQL.

**Integration query tests** tie these pieces together by running a real slice of the system against an **isolated test database**.

## 2. Definition and scope

An integration query test executes **a query through the real components that matter to the outcome**: repository, query builder/ORM, driver, connection, database engine, schema, constraints, indexes, or transaction manager.

A common boundary:

~~~mermaid
flowchart LR
  T["Test runner"] --> C["Repository / service"]
  C --> Q["Query builder or ORM"]
  Q --> D["Driver/connection pool"]
  D --> DB["Real test database"]
  DB --> R["Rows / affected count / SQLSTATE"]
  R --> A["Assertions: rows + scope + state + error"]
~~~

It may also include authentication context, caches, or API serializers if a test intentionally widens scope. Every test must document **which layers are real and which are faked**.

Integration query tests **do not have to** run through a browser UI. To prove HTTP bodies and headers are safe, separate API-boundary integration or E2E tests are needed.

## 3. Comparing unit, integration, and E2E

| Test level | Real components | Good at catching | Limitations |
| --- | --- | --- | --- |
| Unit query-builder | SQL/filter construction functions | Placeholders, allowlists, type guards | Does not test DB engine/driver |
| Repository integration | Repo + driver + real DB | Bind semantics, scopes, constraints, transactions | May bypass auth/HTTP |
| Service integration | Service + repo + DB | Authz/business flow, mutation state | May mock identity/cache |
| API integration | Routing/auth/serialization + DB | Actual HTTP errors/status/headers | May bypass gateway |
| E2E/deployment | Gateway + API + DB + UI/client | Cross-layer, proxy/cache/rendering | Slow, hard to isolate root cause |
| SAST/static review | Source code | Detecting risky concatenation | Does not verify runtime behavior |
| Dynamic/fuzz tests | Varied input shapes | Edge cases and parser differences | Does not guarantee exhaustive coverage |

**Do not replace all integration tests with mocks**, and do not force every edge case through E2E. Use multiple test levels to stay fast while retaining real evidence at the query boundary.

## 4. Two invariants to test: injection and authorization

**Invariant A — data does not turn into syntax.** For the same query template, changing data values must never turn them into SQL keywords, operators, identifiers, new statements, or unintended NoSQL operators.

**Invariant B — touch only the authorized scope.** Even when a query is properly bound, the caller must not read or write outside their granted tenant, owner, role, or action.

For example, this query has no dangerous interpolation into a SQL value:

~~~sql
SELECT id, total_cents FROM orders WHERE id = $1;
~~~

Yet it can still cause **BOLA/IDOR** when `id` belongs to a different tenant.

A better query in a model where users may only view their own orders:

~~~sql
SELECT id, total_cents
FROM orders
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3;
~~~

Integration tests need both **positive cases** (owner can read) and **negative cases** (same tenant/different owner, different tenant cannot read).

## 5. Setting up the right test environment

An integration query test environment should have:

- A **dedicated database**, never pointing at production or a shared development database.
- The same DB vendor and compatible version as production, if tests aim to catch SQL dialect, RLS, indexing, and transaction behavior.
- A schema built from known migrations/DDL; **do not extrapolate results from an in-memory mock database** if production runs a different engine.
- A connection role with production-like grants; test DB role privileges separately from the migration/admin role.
- Synthetic seed data with tenant A/B, users A1/A2/B1, authorized/unauthorized records, and null/empty/extreme cases.
- Repeatable transaction/fixture cleanup; no order-dependent tests.
- Dedicated test environment secrets with least privilege; never use real customer data.
- Timeouts, connection limits, and resource budgets for the test runner.
- Logs that do not automatically dump raw SQL params/PII when a negative assertion fails.

Never use a production endpoint as a place to "test SQL injection." This lesson teaches **authorized verification** using controlled fixtures.

## 6. Boundary between fixture schemas and production schemas

A test suite can pass on in-memory SQLite yet fail on PostgreSQL because:

- Placeholder syntax differs (`?`, `$1`, `%s`).
- Collation/case sensitivity and Unicode comparisons differ.
- JSON/array operators and type casting differ.
- Transactions, isolation, sequences, and locks differ.
- `RETURNING`, `ON CONFLICT`, RLS, extensions, and time zones differ.
- Foreign keys and SQL constraint semantics do not align.

If production uses PostgreSQL, **critical integration suites should use PostgreSQL**. SQLite tests remain useful for local speed when engine differences do not affect the test, but they are insufficient to verify PostgreSQL-specific controls.

Prefer managing the test schema using the application's actual migrations or a minimal fixture schema accurately reflecting the tested queries. Do not arbitrarily alter column/constraint names so tests pass on a schema different from the real design.

## 7. Fixture data model for multi-tenant query tests

Suppose an order service has:

~~~sql
CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    status TEXT NOT NULL,
    note TEXT NOT NULL,
    total_cents BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

**Synthetic** seed data in a dedicated test database:

~~~sql
INSERT INTO orders
  (id, tenant_id, owner_id, status, note, total_cents)
VALUES
  ('o_A1', 'tenant_A', 'user_A1', 'DRAFT', 'Shirts & books', 10000),
  ('o_A2', 'tenant_A', 'user_A2', 'PAID', 'Different owner order', 20000),
  ('o_B1', 'tenant_B', 'user_B1', 'DRAFT', 'Different tenant', 30000);
~~~

This fixture establishes at least three authorization scenarios:

| Principal | Resource | Expectation under owner-only model |
| --- | --- | --- |
| `user_A1` at `tenant_A` | `o_A1` | Readable |
| `user_A1` at `tenant_A` | `o_A2` | Not readable without share/role |
| `user_A1` at `tenant_A` | `o_B1` | Not readable |
| `user_B1` at `tenant_B` | `o_B1` | Readable |

Another product's authorization might allow every member in a tenant to view orders; in that case, adjust expectations to the **actual policy**. What matters is testing both **tenant permissions** and **owner/ACL permissions**, rather than assuming being logged in grants access to every row.

## 8. Test isolation: prevent fixtures from one test from affecting another

Common strategies:

1. **Create a fresh database/schema per test run**, tearing it down afterward.
2. **Transaction per test with rollback** when tests do not manage transactions themselves and components share a connection.
3. Seed fixtures with run-specific IDs and perform scoped deletes; avoid running `DELETE`/`TRUNCATE` against a database not verified as a test DB.
4. Use test containers or CI services matching the DB vendor/version.
5. For integration tests that must commit, use a dedicated ephemeral DB/schema and reset via migrations/fixtures.

**Do not assume an outer `ROLLBACK` undoes every query's effects**: if the application grabs other pool connections, commits internally, emits queue events, or calls external services, the test transaction may not control those side effects.

With parallel tests, use separate database/schema namespaces, unique keys, or transaction isolation; never let two tests mutate the same fixture row and create flaky tests.

## 9. Putting a real connection/query API into tests

Node.js example with PostgreSQL `pg`:

~~~js
const {Pool} = require("pg");

const testUrl = process.env.TEST_DATABASE_URL;
if (!testUrl || process.env.ALLOW_QUERY_TEST_DB !== "yes") {
  throw new Error(
    "Require TEST_DATABASE_URL and ALLOW_QUERY_TEST_DB=yes"
  );
}

const pool = new Pool({
  connectionString: testUrl,
  max: 4,
  connectionTimeoutMillis: 3000,
  idleTimeoutMillis: 5000
});
~~~

This is merely an **intent guard**; in real CI, provision an isolated database with least-privilege credentials, enforce organizational environment target checks, and guard against accidentally targeting production. Do not assume any connection string containing the word "test" is guaranteed safe.

For transaction tests, use the **same `PoolClient`**:

~~~js
const client = await pool.connect();

try {
  await client.query("BEGIN");
  const rows = await client.query(
    "SELECT id FROM orders WHERE tenant_id = $1",
    ["tenant_A"]
  );
  // Assert rows here.
  await client.query("ROLLBACK");
} catch (error) {
  await client.query("ROLLBACK");
  throw error;
} finally {
  client.release();
}
~~~

Never call `pool.query()` for a statement between `BEGIN` and `ROLLBACK` on `client` because the pool might pick a different connection.

## 10. Illustrative repository query: bound values + scope

Target repository under test:

~~~js
async function findVisibleOrder(client, principal, orderId) {
  if (!principal || !principal.tenantId || !principal.userId) {
    throw new Error("Authentication context missing");
  }

  const result = await client.query(
    `SELECT id, status, note, total_cents
       FROM orders
      WHERE id = $1
        AND tenant_id = $2
        AND owner_id = $3`,
    [orderId, principal.tenantId, principal.userId]
  );

  return result.rows[0] ?? null;
}
~~~

Points to verify:

- `orderId` from the caller goes only into `$1`.
- Tenant/owner are taken from the trusted authentication context.
- No raw interpolation for ID, tenant, or owner.
- Projection returns only allowed fields; do not use `SELECT *` out of habit.
- Query executes through the real driver; the database returns one or zero rows.
- A syntactically valid ID format is not treated as access permission.

Tests still need a separate layer verifying `principal` truly comes from middleware/auth provider, rather than letting the client send `ownerId` as authority.

## 11. Testing safety for quotes and special characters

A key integration goal: inputs containing quotes or characters used as delimiters by the SQL parser **must not alter query structure**.

Test data:

~~~text
o_A1
O'Reilly
a"b
value -- note
value; extra
Shirts <Test> & Friends
string with underscore _ and percent %
~~~

These are **synthetic data values**, not an invitation to exploit a live system. When the query tests equality on `id`, values other than fixture IDs must return `null` without causing syntax errors or returning wrong rows.

Example:

~~~js
const principalA = {
  tenantId: "tenant_A",
  userId: "user_A1"
};

for (const candidate of [
  "O'Reilly",
  'a"b',
  "value -- note",
  "value; extra",
  "Shirts <Test> & Friends"
]) {
  const row = await findVisibleOrder(client, principalA, candidate);
  assert.equal(row, null);
}
~~~

A test like this **does not prove every injection payload is blocked**. It provides regression evidence for how data flows through the driver and catches common interpolation bugs.

## 12. Positive/negative scope tests must check the same data

An example with `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("principal reads only orders within own scope", async () => {
  const client = await pool.connect();
  try {
    const a = {tenantId: "tenant_A", userId: "user_A1"};

    const own = await findVisibleOrder(client, a, "o_A1");
    assert.equal(own.id, "o_A1");
    assert.equal(own.note, "Shirts & books");

    const otherOwner = await findVisibleOrder(client, a, "o_A2");
    assert.equal(otherOwner, null);

    const otherTenant = await findVisibleOrder(client, a, "o_B1");
    assert.equal(otherTenant, null);
  } finally {
    client.release();
  }
});
~~~

Conditions for the example:

- Table/seed fixture from section 7 has been created in an **isolated test DB**.
- `pool` and `findVisibleOrder` are components of the same test project.
- Avoid running tests in parallel if they mutate the same rows without isolation.
- If production uses RLS or complex RBAC, test with the actual role/DB credentials/policy; this `principal` fixture does not replace authentication integration tests.

A **negative test** must prove **zero unauthorized rows**, not just that code flagged a string as "invalid."

## 13. Do not check only row count: check projection and data

If SQL executes `SELECT * FROM orders` while the API should only expose `id`, `status`, `note`, `total_cents`, tests should verify fields like `internal_note`, `risk_score`, `payment_token` are absent.

Example:

~~~js
const row = await findVisibleOrder(
  client,
  {tenantId: "tenant_A", userId: "user_A1"},
  "o_A1"
);

assert.deepEqual(
  Object.keys(row).sort(),
  ["id", "note", "status", "total_cents"].sort()
);
~~~

A query may return the right row yet get **field-level authorization** wrong. When visibility varies by role, assert projections or response DTOs at the appropriate layer.

Also verify:

- Returned data has the expected types (`total_cents` might be returned as a string by the driver for `BIGINT` depending on config).
- Valid Unicode/whitespace is preserved.
- Raw `tenant_id`/`owner_id` are not leaked if excluded from the API contract.
- Aggregates/counts are scoped to the same principal; do not assume they are safe merely because raw rows are not returned.

## 14. UPDATE: negative tests must confirm the database was not modified

An `UPDATE` statement that binds values yet filters only by `id` can modify out-of-scope rows. For example, in a model where users may only edit notes on **their own DRAFT orders**:

~~~js
async function updateOwnDraftNote(
  client, principal, orderId, newNote
) {
  const result = await client.query(
    `UPDATE orders
        SET note = $1
      WHERE id = $2
        AND tenant_id = $3
        AND owner_id = $4
        AND status = 'DRAFT'
    RETURNING id, note`,
    [
      newNote,
      orderId,
      principal.tenantId,
      principal.userId
    ]
  );

  return result.rows[0] ?? null;
}
~~~

Tests must **not only** `assert.equal(response.status, 403)`. Re-read the data after the mutation to ensure unauthorized data remains untouched:

~~~js
const a = {tenantId: "tenant_A", userId: "user_A1"};

const before = await client.query(
  "SELECT note FROM orders WHERE id = $1",
  ["o_B1"]
);

const result = await updateOwnDraftNote(
  client, a, "o_B1", "Unauthorized note must not persist"
);

const after = await client.query(
  "SELECT note FROM orders WHERE id = $1",
  ["o_B1"]
);

assert.equal(result, null);
assert.equal(
  after.rows[0].note,
  before.rows[0].note
);
~~~

The verification `SELECT` is performed by the test harness against a **test database with appropriate permissions**; it should not be exposed as a user API. For integration tests using RLS, reading cross-tenant rows requires a **separate test fixture/admin inspection connection**, distinct from the runtime role.

## 15. Transaction-per-test to roll back mutations

If a test needs to exercise real mutations without leaving data behind:

~~~js
test("update with valid owner, wrong tenant does not touch row", async () => {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");

    const a = {tenantId: "tenant_A", userId: "user_A1"};

    const updated = await updateOwnDraftNote(
      client, a, "o_A1", "Test note"
    );
    assert.equal(updated.note, "Test note");

    const denied = await updateOwnDraftNote(
      client, a, "o_B1", "Must not write"
    );
    assert.equal(denied, null);

    const checked = await client.query(
      "SELECT note FROM orders WHERE id = $1",
      ["o_B1"]
    );
    assert.equal(checked.rows[0].note, "Different tenant");
  } finally {
    try {
      await client.query("ROLLBACK");
    } finally {
      client.release();
    }
  }
});
~~~

This structure only isolates mutations using **the same client/transaction**. If the repository calls `pool.query` internally, opens a new transaction, or emits messages/HTTP calls, the test's rollback will not undo all side effects. Real suites can provision ephemeral databases/schemas and reset outside transactions for such flows.

If a statement triggers a SQL error, the transaction may enter an aborted state; roll back before running another query. Add timeouts and test-runner cleanup to avoid holding locks.

## 16. DELETE and bulk mutations

For DELETE:

~~~sql
DELETE FROM orders
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3
  AND status = 'DRAFT'
RETURNING id;
~~~

Integration tests need to confirm:

- Deleting a record with valid permissions and valid status → `RETURNING` exactly one ID.
- ID in the same tenant but different owner → zero rows.
- ID in a different tenant → zero rows.
- ID in a status disallowing deletion → zero rows.
- After a rejected request, the row and related records/side effects remain intact.

Bulk APIs often accept `ids`:

~~~json
{
  "ids": ["o_A1", "o_A2", "o_B1"]
}
~~~

If code binds an array of IDs yet forgets tenant/owner scoping, out-of-scope rows still get modified/deleted. Test mixing **authorized + unauthorized IDs in a single call**.

Determine whether the business contract is:

- **All-or-nothing:** the request fails and the transaction rolls back if any ID is unauthorized.
- **Partial success:** only authorized IDs are processed, returning lists/counts per privacy policy.

If all-or-nothing, counting rows or checking permissions prior to mutation must occur within the **same transaction** under concurrency; do not verify first and then operate over a broader scope.

## 17. Insert: tenant/owner of new records must come from the server

A parameterized `INSERT` can still be insecure if the client is allowed to set arbitrary `tenantId`/`ownerId`.

Test two requests:

~~~json
{
  "title": "Report A",
  "tenantId": "tenant_B",
  "ownerId": "user_B1"
}
~~~

And a request without those two fields.

Required assertions:

1. Even if the client sends self-asserted tenant/owner fields, the repository does not use them as authority.
2. The new record receives tenant and owner from the **trusted principal** or verified policy.
3. Server-managed fields like `approvedBy`, `isAdmin`, `status` cannot be written via arbitrary object spreading.
4. Never use `INSERT INTO ... VALUES ($1, $2)` with `$1/$2` pulled directly from raw body for authority fields.
5. The created row satisfies integrity constraints and does not leak sensitive columns in `RETURNING`.

If the API intentionally supports creating on behalf of others, test that action's permissions separately; do not accidentally let any user "impersonate" via a valid JSON field.

## 18. Dynamic ORDER BY: test controlled syntax

`$1` can bind a **value**, but cannot substitute an entire SQL keyword or identifier. A sort selection must pass through a registry:

~~~js
const SORT_SQL = Object.freeze({
  NEWEST: "created_at DESC, id DESC",
  TOTAL_ASC: "total_cents ASC, id ASC",
  TOTAL_DESC: "total_cents DESC, id DESC"
});

function orderByClause(key) {
  if (!Object.hasOwn(SORT_SQL, key)) {
    throw new Error("Unsupported sort");
  }
  return SORT_SQL[key];
}

async function listVisibleOrders(client, principal, sortKey, limit) {
  if (!Number.isSafeInteger(limit) || limit < 1 || limit > 100) {
    throw new Error("Invalid limit");
  }

  const sql =
    `SELECT id, status, total_cents
       FROM orders
      WHERE tenant_id = $1 AND owner_id = $2
      ORDER BY ${orderByClause(sortKey)}
      LIMIT $3`;

  const {rows} = await client.query(sql, [
    principal.tenantId, principal.userId, limit
  ]);
  return rows;
}
~~~

**Only** code-authored SQL fragments appear in interpolation. Test both expected sort results against a real database and negative inputs:

~~~js
for (const sort of [
  "",
  "created_at",
  "NEWEST DESC",
  "UNKNOWN",
  null,
  {}
]) {
  await assert.rejects(() =>
    listVisibleOrders(client, principalA, sort, 10)
  );
}
~~~

Do not use `orderByClause()` to let the client pick an arbitrary field. If the system allows sorting on sensitive fields, also verify **sort/filter permissions**, not just SQL structure.

## 19. SQL LIKE: bound values do not ensure literal search

An easily missed detail: in SQL `LIKE`/`ILIKE`, `%` and `_` are wildcards **inside the pattern**, even when the pattern is safely bound.

For example:

~~~sql
SELECT id FROM products
WHERE tenant_id = $1 AND title ILIKE $2;
~~~

If the API means "find the literal `%` character" yet passes `$2 = '%'`, it may match far too many rows. This is a **semantic filtering issue**, not SQL injection.

Tests must distinguish:

- Designed **substring/pattern search** mode, with escaping/limits.
- **Literal substring** search mode, requiring SQL dialect wildcard escaping or an appropriate API.
- Values `%`, `_`, `\`, Unicode, and empty string producing results per contract.
- Tenant scope still applied when patterns contain wildcards.
- Limit/pagination and query cost cannot be driven out of bounds by the client.

Write fixture tests with titles `100% cotton`, `a_b`, and `axb`, and assert literal/pattern behavior per business requirements instead of assuming parameter binding solves every search concern.

## 20. Pagination, cursors, OFFSET, and deterministic ordering

An integration suite should check:

- Sorting includes a **unique tie-breaker** (`id`) so pagination is deterministic.
- `LIMIT` and `OFFSET` are parsed as typed integers and bounded.
- Cursors carry tenant/owner/resource scoping per policy or are verified rather than blindly trusted raw.
- Over the same data, paging does not leak records from other tenants.
- Total counts/aggregates are not exposed from out-of-scope rows.
- Concurrent inserts/deletes can shift pagination; use keyset pagination/snapshots if stability is required.

Keyset SQL example ordered by `created_at DESC, id DESC`:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = $1
  AND owner_id = $2
  AND (
    created_at < $3
    OR (created_at = $3 AND id < $4)
  )
ORDER BY created_at DESC, id DESC
LIMIT $5;
~~~

Cursor values remain bound data. For the first page without a cursor, use a separate statically structured branch instead of building SQL with raw string concatenation. Test keysets with multiple rows sharing the same timestamp and distinct IDs.

## 21. Dynamic column, schema, and table names

Some products allow selecting one of several views:

~~~text
VIEW_ORDERS
VIEW_SUMMARY
~~~

Do not place raw `viewName` into `FROM ${viewName}`. An adapter must map an enum solely to **developer-authored literal identifiers**:

~~~js
const VIEW_SQL = Object.freeze({
  ORDERS: "orders",
  // Other views must be reviewed for permissions and schema.
});

function trustedViewIdentifier(viewCode) {
  if (!Object.hasOwn(VIEW_SQL, viewCode)) {
    throw new Error("Unsupported view");
  }
  return VIEW_SQL[viewCode];
}
~~~

Test:

- All permitted codes select the right table/view.
- Unknown codes are rejected **before hitting the database**.
- There is no fallback path to raw view names.
- Views have the intended table/row/field permissions.
- Dynamic schema selection in multi-tenant setups never takes tenant ID directly from the client.
- The DB role has no privileges on out-of-scope tables.

Identifiers may need SQL dialect quoting to handle special names, yet **quoting identifiers does not govern which tables a user is allowed to read**. Allowlists and authz must remain independent.

## 22. NoSQL integration tests: structured queries and operator keys

The MongoDB driver accepts query objects as structured data, so an arbitrary JSON object sent by a client can carry **operators** that alter query semantics.

Unsafe:

~~~js
const filter = {...req.body.filter};
return collection.find(filter).toArray();
~~~

Server-controlled approach:

~~~js
function buildOrderFilter(principal, input) {
  if (typeof input !== "object" || input === null ||
      Array.isArray(input)) {
    throw new Error("Invalid search input");
  }

  const allowedStatus = new Set(["DRAFT", "PAID"]);

  const filter = {
    tenantId: principal.tenantId,
    ownerId: principal.userId
  };

  if (input.status !== undefined) {
    if (typeof input.status !== "string" ||
        !allowedStatus.has(input.status)) {
      throw new Error("Unsupported status");
    }
    filter.status = input.status;
  }

  return filter;
}
~~~

Test against a **real MongoDB instance in the test environment**:

- `status: "DRAFT"` filters the expected rows.
- `status` as an object, list, or operator-looking document → rejected.
- Unknown keys like `ownerId` are not spread and cannot overwrite scope.
- Tenant A cannot read tenant B's documents.
- Projection does not return `internalNote`/secret fields.
- Aggregation pipelines are built server-side, never copying raw client stages.
- If the NoSQL backend has an expression language, verify parser/driver behavior per version.

**Mock object comparison does not prove how real MongoDB interprets a filter.** At least one integration path through the driver and test collection is required.

## 23. MongoDB integration read and isolation example

Simple pattern:

~~~js
const principalA = {
  tenantId: "tenant_A",
  userId: "user_A1"
};

async function findOwnOrders(collection, principal, input) {
  const filter = buildOrderFilter(principal, input);
  return collection
    .find(filter, {
      projection: {
        _id: 1,
        status: 1,
        totalCents: 1
      }
    })
    .limit(100)
    .toArray();
}
~~~

**Note:** MongoDB projections **cannot arbitrarily mix include/exclude fields** (with a special exception for `_id`). The example uses **include allowed fields only**; do not combine `_id: 1` with an exclusion list and assume the projection is valid. Check actual results:

~~~js
const results = await findOwnOrders(
  collection, principalA, {status: "DRAFT"}
);

for (const doc of results) {
  assert.deepEqual(
    Object.keys(doc).sort(),
    ["_id", "status", "totalCents"].sort()
  );
}
~~~

Tests must check the **exact projection** on the real DB driver: if an ORM/client ignores projection or changes behavior on upgrade, the test catches extra sensitive fields being returned. Fixtures need all three fields so expected keys are meaningful. A `find()` with `limit()` that omits tenant scope remains insecure.

## 24. ORM integration: verifying SQL/behavior beneath ORM abstractions

ORMs generally bind values for standard query APIs, but risk paths remain:

- Raw SQL/`queryRawUnsafe`/string interpolation.
- Dynamic `orderBy`/filter fields taken from raw client objects.
- Global filters or scopes disabled on `unscoped`/admin paths.
- Eager-loading relations without checking tenant/parent.
- Mass assignment of `tenantId`, `role`, `isAdmin`.
- Bulk updates/deletes lacking `WHERE`/row scoping.
- Pagination and `count` returning out-of-scope rows.

Prisma-style example:

~~~ts
const order = await prisma.order.findFirst({
  where: {
    id: input.id,
    tenantId: principal.tenantId,
    ownerId: principal.userId
  },
  select: {
    id: true,
    status: true,
    totalCents: true
  }
});
~~~

Test this logic against a real database to verify the generated query on the real schema. **Do not equate an ORM safe query API with automatically correct authorization**.

When using raw SQL, prefer the library's official tagged-template parameterization API; avoid methods with `Unsafe` in their name unless strict contract-based structural controls are in place.

## 25. PostgreSQL Row-Level Security in integration tests

If production uses PostgreSQL **RLS**, test with the **runtime application DB role**. With a privileged role, table owner, or `BYPASSRLS` role, results may differ.

An illustrative policy (effective only for roles subject to RLS):

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_scope
ON orders
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

Inside a test transaction:

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', 'tenant_A', true);
SELECT id FROM orders ORDER BY id;
ROLLBACK;
~~~

Expectation: only tenant A rows for an **RLS-enforced role**. Also test with missing context: no out-of-policy rows may be returned. Never use an admin connection to claim RLS is effective.

Important:

- `set_config(..., true)` is transaction-local.
- Queries must run within **the same transaction/connection**.
- Tenant context must originate from a trusted authentication/authorization context.
- RLS does not authenticate principals itself and does not hide sensitive columns within a permitted row.
- Superusers and roles with `BYPASSRLS` are not restricted like normal app roles; table owners also bypass unless `FORCE ROW LEVEL SECURITY` is set.
- Pooled connections must never retain a previous request's tenant context.

## 26. RLS tests with connection pools and missing context

Multiple scenarios must be tested, not just a single SELECT:

~~~text
Session/test A:
  BEGIN
  SET LOCAL tenant = A (via set_config)
  SELECT/UPDATE only A rows
  ROLLBACK

Session/test B:
  BEGIN
  No tenant set
  SELECT sees neither A nor B rows per fail-closed policy
  ROLLBACK

Session/test C:
  BEGIN
  SET LOCAL tenant = B
  SELECT/UPDATE only B rows
  ROLLBACK
~~~

Additional tests:

- `INSERT` for another tenant's record is blocked by `WITH CHECK`.
- `UPDATE` changing `tenant_id` to another tenant is blocked.
- `DELETE` affects only permitted rows.
- Views/`SECURITY DEFINER` functions do not inadvertently bypass RLS.
- Migrations creating new tables include appropriate policies/grants.
- Business owner/role authorization is still tested, since tenant-only policies **do not replace** owner/ACL checks.

If an RLS policy relies on a custom setting that the app connection can arbitrarily set, SQL injection/connection hijacking remains a concern. RLS is **defense in depth**, not automatic authorization over client-sent values.

## 27. Nested relations and joins

An `order_line` might not store a tenant ID directly, instead belonging to an `order` with tenant/owner. Incorrect detail query:

~~~sql
SELECT id, sku FROM order_lines WHERE id = $1;
~~~

Parent-scoped approach:

~~~sql
SELECT l.id, l.sku
FROM order_lines AS l
JOIN orders AS o ON o.id = l.order_id
WHERE l.id = $1
  AND o.tenant_id = $2
  AND o.owner_id = $3;
~~~

Integration tests:

- Line belonging to owner A in order A → visible.
- Line belonging to owner A2 in same tenant → not visible.
- Line belonging to tenant B → not visible.
- URL `orders/o_A1/lines/line_B1` cannot access a line ID from a different parent.
- Relations/eager loading do not return internal fields or cross-tenant counts.
- Query performance remains bounded when joining permission predicates; inspect query plans and indexes as needed.

Do not test only the parent endpoint and assume nested children inherit the same enforcement.

## 28. Cache and DataLoader can let query tests pass while API leaks

Suppose the repository query is properly scoped, yet the cache uses:

~~~text
cache key = "order:" + orderId
~~~

Without tenant/permission scoping, user B could receive an entry warmed by user A.

How to test:

1. User A calls the API to cache their authorized data.
2. User B calls the same ID (unauthorized).
3. User B's response must contain none of A's content, even when the database is not hit.
4. Reverse A/B order to catch cache key collisions.
5. Admin warms cache with broader fields, then an ordinary user queries afterward.
6. After revoking share permissions, cached results must not be returned if policy demands immediate revocation.
7. GraphQL DataLoaders should be request-scoped or keyed by trusted context whenever data depends on permissions.

**Repository integration tests cannot prove cache authorization.** Add service/API integration tests with a real cache or controlled adapter matching your architecture.

## 29. GraphQL integration query tests

GraphQL lets clients choose **selection sets**, aliases, fragments, variables, and nested fields; a single HTTP test query may need to exercise multiple resolver/repository paths.

Illustrative schema:

~~~graphql
type Query {
  order(id: ID!): Order
  orders(status: String, limit: Int): [Order!]!
}

type Order {
  id: ID!
  status: String!
  totalCents: Int!
  lines: [OrderLine!]!
}
~~~

An authorization-unsafe resolver:

~~~js
const resolvers = {
  Query: {
    order: (_, {id}, context) =>
      context.db.order.findUnique({where: {id}})
  }
};
~~~

Integration tests should send GraphQL documents with variables and verify:

1. Resolvers query only orders permitted for the principal/tenant/owner/ACL.
2. Nested `lines` cannot access an object from another parent via direct ID.
3. Aliases/fragments do not bypass field authorization.
4. Filters/sorts/limits come from allowlists/typed values, not raw query source.
5. Partial `data` does not expose sensitive fields.
6. `errors[].message`/`extensions` do not contain SQL/ORM queries or stack traces.
7. Batching, federation, persisted operations, or DataLoaders preserve the same scope.
8. A field authorization denial does not leave prior mutation side effects committed.

A GraphQL response with HTTP status `200` can still contain `errors`. Therefore tests must inspect the **JSON body**, not just the status code.

## 30. Testing the API boundary on query failures

Repository integration tests see what the DB returns, but do not prove the API performs **safe error mapping**.

Model:

~~~mermaid
flowchart TD
  I["HTTP request"] --> A["Authentication / validation"]
  A --> S["Service / repository"]
  S --> DB["Test database"]
  DB --> ERR["Known/unknown DB error"]
  ERR --> M["Exception mapper"]
  M --> JSON["Public error DTO"]
  ERR --> LOG["Restricted structured telemetry"]
  JSON --> TEST["Assert body/status/headers/no secrets"]
~~~

Given an exception with a fake canary:

~~~text
message: relation private_table does not exist
query: SELECT * FROM private_table WHERE api_key=$1
parameters: [SECRET-TEST-TOKEN]
cause: db-internal-host:5432
~~~

HTTP integration assertions:

- Includes appropriate `code` and `requestId`.
- Unknown driver error → generic error, no raw SQL.
- Does not leak table/index/constraint names, bind params, internal hostnames, or stack traces.
- Appropriate `Content-Type` for JSON/Problem Details.
- Cache directives suitable for sensitive data.
- Known domain conflicts preserve the right status/code **per operation**.
- Does not copy raw bodies/upstream errors via proxies or GraphQL extensions.

**Never use real credentials as canaries.** The test framework/app handler should construct new public DTOs from allowlisted fields.

Example testing **HTTP error serialization** via `supertest` with a repository test double:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const request = require("supertest");

test("DB failure does not leak query over HTTP", async () => {
  const failure = Object.assign(
    new Error("relation private_table does not exist"),
    {
      sql: "SELECT * FROM private_table",
      parameters: ["SECRET-TEST-TOKEN"],
      cause: new Error("db-internal-host:5432")
    }
  );

  const app = createTestApp({
    repository: {
      findVisibleOrder: async () => {throw failure;}
    }
  });

  const response = await request(app)
    .get("/api/orders/o_A1")
    .set("Authorization", "Bearer test-principal-A1");

  assert.equal(response.status, 500);
  assert.equal(response.body.code, "INTERNAL_ERROR");
  assert.ok(response.body.requestId);

  const publicOutput = JSON.stringify(response.body) +
    JSON.stringify(response.headers);

  for (const secret of [
    "private_table", "SECRET-TEST-TOKEN", "db-internal-host",
    "SELECT *", "stack", "cause"
  ]) {
    assert.equal(publicOutput.includes(secret), false);
  }
});
~~~

`createTestApp` and the test token are **hypothetical fixtures/adapters** to be implemented and properly authorized in your project. This test executes the **HTTP handler + serializer** while deliberately mocking the repository to inject a failure; it complements, and **does not replace**, real-DB repository integration tests. In staging, add a test traversing the real gateway/driver with safely induced errors.

## 31. Constraints, type errors, and SQLSTATE integration

DB signals to test in authorized environments:

| PostgreSQL error | Triggered in test | What to assert |
| --- | --- | --- |
| `23505` unique | Two rows colliding on known unique key | Only known business operations map to `409` |
| `23503` FK | Fake reference to nonexistent parent | Do not leak relation/owner names |
| `23502` not null | Missing server-managed value in test path | Generic server error if unexpected |
| `23514` CHECK | Value outside check constraint | Validate early or safe mapper |
| `22P02` typed syntax | Unparseable typed ID | Error without raw SQL |
| `40001` serialization | Controlled transaction concurrency | Rollback, bounded retry |
| `40P01` deadlock | Controlled concurrent transactions | No infinite retries |
| `57014` canceled query | Timeout configured in test | Safe response, no raw query |
| `42501` insufficient DB privilege | App role tries forbidden table | Does not masquerade as user `403` |

It is not necessary to force **every** SQLSTATE in frequent CI runs. For expensive or hard-to-reproduce errors like deadlocks, split into:

- Integration tests verifying **driver error shape/version** in a dedicated environment.
- Unit tests for retry/classifier logic using fake errors with structured codes.
- Periodic load/concurrency tests to verify transaction behavior as needed.

Never attempt to trigger deadlocks or heavy queries on production. **Reproducibility, resource limits, and rollback** are part of test design.

## 32. Transactions + concurrency: testing under real isolation

An application might do:

~~~text
T1 reads record status DRAFT
T2 transitions record to PAID
T1 UPDATEs by ID, omitting status condition
~~~

This is a race/TOCTOU affecting state-dependent authorization. Check:

- UPDATE includes `WHERE id = ... AND tenant = ... AND status = 'DRAFT'`.
- `rowCount` reflects zero rows when state changes.
- Transaction/isolation/locking match policy.
- No side effects occur before commit.
- If retrying deadlocks/serialization failures, retries on the unit of work are bounded.
- Client does not receive success when the DB rolls back.

If a test needs to reproduce a race, use **controlled barriers/hooks in test code** rather than sleeping a fixed duration and hoping timings overlap. Run two separate connections with explicit isolation, timeouts, and cleanup in the test database.

**Passing on one machine does not prove all races are absent.** Exercise multiple deliberate interleavings and rely on DB constraints/atomic predicates as the strongest defense.

## 33. Stored procedures, functions, and DB privileges

A stored procedure is not automatically safe merely because it has a fixed procedure name. Test:

- Application passes arguments as bound values.
- Procedure does not concatenate dynamic SQL from raw input.
- `SECURITY DEFINER` vs. `SECURITY INVOKER` and grants match the runtime role.
- Procedure does not access out-of-scope tables/tenants.
- `search_path` and identifier resolution cannot be controlled by the client.
- Exceptions from `RAISE` do not leak SQL/queries/secrets in public responses.
- Transaction state/rollback behaves properly when the procedure fails.

Caller example:

~~~js
await client.query(
  "SELECT reserve_order($1, $2)",
  [principal.tenantId, orderId]
);
~~~

Parameterized invocation is good at the value boundary, yet `EXECUTE` permissions, internal procedure logic, session identity, and security-definer semantics **must still be tested**. Test with the runtime role, not just the migration owner.

## 34. Second-order injection: stored data does not become trusted

A test can:

1. Submit a string with quotes/Unicode in a name field through a safe endpoint.
2. Store it via a parameterized query.
3. Have a worker read it back hours later from the database.
4. Have the worker use that name in a search/export/report query.
5. Verify the second query still binds values and does not build raw SQL/DSL.
6. Verify output is HTML/CSV/header encoded for the target sink.

Example stored value:

~~~text
Company: O'Reilly & Partners
~~~

A common bug is a safe `INSERT` followed by a reporting job using:

~~~js
// WRONG: stored data becomes SQL source in a later step.
const query =
  "SELECT id FROM customers WHERE name = '" + storedName + "'";
~~~

Integration tests must cover **readback + transformation + later sink**, not just the initial request. This tests values that were once untrusted passing through multiple layers.

## 35. Timezone, Unicode, numeric, and NULL semantics

Injection testing is not just about quotes. Queries can misbehave when:

- Unicode NFC/NFD and collation/casefolding differ.
- `NULL` does not compare like an empty string.
- `BIGINT` is returned as a string by drivers because JavaScript cannot safely represent all numbers.
- Decimal/monetary values get rounded if parsed through floating-point.
- Datetime/timezones shift during query/range filtering.
- Booleans parsed from raw text diverge from policy.
- Arrays/JSON/UUID have differing cast behavior.
- Overlong data causes constraint errors that must not reflect the query.

Tests can use fixtures:

~~~text
O'Reilly
Café
Cafe + combining accent
100% cotton
a_b
empty string
NULL
boundary integer / decimal
timestamps around DST (if applicable to business logic)
~~~

Each test must verify **application semantics** as well as query safety. When an input is rejected by a validator, that may be the correct behavior; do not assume every special character must be accepted if the business contract forbids it.

## 36. Performance, query budgets, and resource limits

A parameterized query can still be abused if the caller is permitted to send:

- Overly large limits.
- Overly broad filters or thousands of conditions.
- CPU-heavy regex/search queries.
- Excessive GraphQL query depth/complexity.
- Unbounded joins/aggregations.
- Large `IN` lists or too many parameters.
- Sorting by unindexed fields.
- Exporting an entire tenant's massive dataset.

Integration tests should check:

- Validation/range limits, pagination caps, and timeouts.
- Query plan/index behavior for critical paths.
- DB-level statement timeouts in tests where appropriate.
- API rate/cost limits, GraphQL depth/complexity, and queue workers.
- Avoiding timeouts that exceed CI resource budgets.
- Safe mapping of query failures without exposing SQL or internal topology.

**Injection prevention does not equal denial-of-service prevention.** Query tests need both **correctness** and **bounded resource consumption**, without turning CI into an unstable heavy benchmark.

## 37. Property-based and fuzz testing for query inputs

Rather than only five static values, generators can produce:

- Strings with Unicode, whitespace, punctuation, and quotes.
- JSON values of varying types (string, number, array, object, null).
- Valid/invalid sort/filter enums.
- Boundary lengths: 0, 1, max, max+1.
- Extreme numbers, time ranges, and duplicate IDs.
- Combinations of tenant/resource/action.

Invariants can be expressed as:

~~~text
If input passed validation:
  query does not throw syntax error merely due to valid punctuation;
  results belong to principal scope;
  output fields belong to allowed projection.

If input is rejected:
  database is not mutated;
  public error contains no raw query/secret;
  request produces no unintended side effects.
~~~

**Shrink/replay seeds** are critical: when a fuzz test finds a failure, save the minimal seed/test case to reproduce it. Never print raw sensitive inputs or credentials to logs/CI artifacts. Fuzz test against a test DB with time, case-count, and connection caps.

## 38. Checking query arguments and real results side by side

Two complementary kinds of evidence:

**White-box assertions** at the repository boundary:

~~~js
const recorded = [];
const fakeDb = {
  async query(sql, params) {
    recorded.push({sql, params});
    return {rows: []};
  }
};
~~~

Checks static SQL strings and parameter arrays. This is a fast driver-boundary unit/contract test that catches string interpolation easily.

**Black-box/integration assertions** against a real DB:

~~~text
Given fixtures:
  tenant_A / tenant_B, own / other records

When:
  repository looks up by ID and trusted principal

Then:
  own ID → expected row
  other tenant/owner → no row
  special-character ID → no SQL parse error
  missing ID → no row
  protected fields absent
~~~

Have **both** when logic is complex: a SQL string test alone does not prove database behavior, while checking only current outputs does not guarantee every query path avoids unsafe construction.

## 39. CI strategy: fast, repeatable, never touching real data

A practical workflow:

~~~mermaid
flowchart TD
  A["Code change / PR"] --> B["Static/unit tests"]
  B --> C["Provision isolated database + migrations"]
  C --> D["Seed synthetic fixtures"]
  D --> E["Repository integration tests"]
  E --> F["API/GraphQL security integration"]
  F --> G["Review failed assertions/log artifacts"]
  G --> H["Tear down ephemeral test resources"]
~~~

Recommendations:

- Run **unit tests** on every commit/PR because they are fast.
- Run **repository integration** on PR/CI when schemas/queries change.
- Run **API/GraphQL E2E** on PR/staging for critical paths.
- Run broad **concurrency/load/fuzz** periodically or in jobs with resource budgets.
- Pin the DB major version matching production and update deliberately.
- Do not expose test DB ports publicly unnecessarily.
- Test accounts/credentials only have privileges on the test database.
- Clean up on job failure and keep secrets out of artifacts.
- Keep contract tests for API errors after ORM/driver upgrades.

CI success is not absolute proof of safety; complement it with code reviews, threat modeling, and safe production monitoring.

## 40. What a test cannot prove

**Passing integration tests cannot prove:**

- Zero SQL injection across untested routes.
- Complete coverage of every role/tenant/field permission.
- Absence of races under every interleaving.
- Absence of second-order injection in other workers/paths.
- Absence of cache/gateway bugs when production config differs.
- Resistance to query cost abuse on large datasets.
- Absence of data leaks in logging/traces not yet tested.
- Safety of browser/CSV/OS shell sinks when only testing SQL repositories.

Security assurance comes from **multiple layers of evidence**: schema/query reviews, targeted integration tests, API/error boundary testing, authorization tests, static analysis, configuration checks, and bounded observability.

## 41. Minimum testing matrix

| Item | Fixture/input | Primary assertion |
| --- | --- | --- |
| Bound SQL value | Quotes, punctuation, Unicode | No SQL syntax change |
| Equality filter | Valid/nonexistent ID | Exact one/zero rows |
| SQL sort | Valid/unknown enum | Exact order/reject |
| LIKE | `%`, `_`, backslash | Literal/pattern per contract |
| List pagination | Multiple same timestamps | Stable order/scope |
| Tenant scope | Tenant A/B | No cross-tenant access |
| Owner scope | A1/A2 same tenant | No cross-owner access |
| Field projection | Internal/private fields | Not leaked |
| INSERT | Client sends other owner/tenant | Server-managed authority |
| UPDATE | Owner vs. non-owner | Correct affected rows |
| DELETE | Valid/invalid state | No unauthorized delete |
| Bulk | Mixed authorized/unauthorized IDs | All-or-nothing/partial per policy |
| Nested join | Child of another parent | No child leak |
| ORM raw query | Quote/identifier input | Bind/allowlist |
| RLS | Runtime role + trusted context | Deny cross-tenant/absent scope |
| MongoDB | Operator-like filter object | Reject/typed filters |
| GraphQL | Aliases/fragments/nested | Resolver auth + safe errors |
| Cache | A warms, B reads | No cross-principal leak |
| Stored value | Re-read after save | Safe second sink |
| SQLSTATE | Known/unknown exceptions | Context-appropriate mapping |
| Timeout | Controlled cancel | Safe error response |
| Concurrency | Interleavings | No invalid mutation |
| JSON parse | Malformed/type mismatch | Safe validation response |
| Query cost | Oversized limits/filters | Reject/bounded resources |
| Logging | Canary secrets | Not logged publicly/by default |

The matrix can expand by business logic and database engine. Each row must map to a **concrete test case**, not merely a checklist checkmark.

## 42. Extensible PostgreSQL integration test harness

An illustrative file using `node:test`, `pg`, and fixtures created **beforehand in an isolated test database**:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const {Pool} = require("pg");

if (
  !process.env.TEST_DATABASE_URL ||
  process.env.ALLOW_QUERY_TEST_DB !== "yes"
) {
  throw new Error("Refusing to run without verified test DB");
}

const pool = new Pool({
  connectionString: process.env.TEST_DATABASE_URL,
  max: 2,
  connectionTimeoutMillis: 3000
});

test.after(async () => {
  await pool.end();
});

const principalA = {
  tenantId: "tenant_A",
  userId: "user_A1"
};

async function withinRollback(callback) {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    return await callback(client);
  } finally {
    try {
      await client.query("ROLLBACK");
    } finally {
      client.release();
    }
  }
}

test("owner can read, different owner/tenant cannot", async () => {
  await withinRollback(async (client) => {
    const own = await findVisibleOrder(
      client, principalA, "o_A1"
    );
    assert.equal(own.id, "o_A1");

    const otherOwner = await findVisibleOrder(
      client, principalA, "o_A2"
    );
    const otherTenant = await findVisibleOrder(
      client, principalA, "o_B1"
    );

    assert.equal(otherOwner, null);
    assert.equal(otherTenant, null);
  });
});

test("special characters remain values", async () => {
  await withinRollback(async (client) => {
    for (const value of [
      "O'Reilly",
      'a"b',
      "value; extra",
      "value -- note",
      "Shirts & <Books>"
    ]) {
      assert.equal(
        await findVisibleOrder(client, principalA, value),
        null
      );
    }
  });
});

test("unauthorized mutation does not change data", async () => {
  await withinRollback(async (client) => {
    const before = await client.query(
      "SELECT note FROM orders WHERE id = $1",
      ["o_B1"]
    );

    const updated = await updateOwnDraftNote(
      client,
      principalA,
      "o_B1",
      "Note must not be saved"
    );

    const after = await client.query(
      "SELECT note FROM orders WHERE id = $1",
      ["o_B1"]
    );

    assert.equal(updated, null);
    assert.equal(after.rows[0].note, before.rows[0].note);
  });
});
~~~

Conditions to apply:

- Run **migrations/schema and seeds from section 7 before the suite** in a test-only database.
- `findVisibleOrder` and `updateOwnDraftNote` are repository functions from sections 10/14 that must be imported, not built-in globals.
- `withinRollback` isolates only operations sharing **the same client**.
- Never use this test pool on real data; `ALLOW_QUERY_TEST_DB` is only an auxiliary guard.
- If production uses RLS and the runtime role cannot see tenant B, negative state tests must use a **separate admin inspection connection in the test environment**, rather than assuming the runtime role can SELECT that row.
- Do not run destructive suites in parallel over the same fixture namespace.

A good test suite combines **benign punctuation-rich inputs**, negative authorization checks, and real side-effect verification; there is no need to throw exploit payloads at production.

## 43. Verifying data integrity after errors: atomicity matters

An endpoint transferring funds between two accounts must update two rows in a single transaction. If the second update fails:

- Are both updates rolled back?
- Was an event/notification emitted before commit?
- Does the API mistakenly return `200` or `409` even though part of the data changed?
- Does a retry create two transfers?
- Do error details leak account numbers or SQL params?

Test design:

~~~text
Given:
  Balance A = 1000
  Balance B = 500

When:
  Transfer 100 from A to B
  Deliberately fail the second step inside the test transaction

Then:
  Balance A = 1000
  Balance B = 500
  No payment event published
  Response is a safe error with requestId
  Retry creates no duplicate side effects
~~~

**Transaction rollbacks and idempotency are invariants verifiable through integration**, rather than merely asserting "an exception occurred."

If the DB commits successfully while the HTTP response times out, that is an **unknown outcome on the client**; test status lookup/reconciliation rather than asserting every timeout implies rollback.

## 44. Common anti-patterns that create false assurance

| Anti-pattern | Problem |
| --- | --- |
| Asserting only SQL string contains `$1` | Does not verify real DB or how the driver binds |
| Testing only one alphanumeric input | Misses quotes/Unicode/NULL |
| In-memory SQLite replacing all PostgreSQL tests | Misses RLS/dialect/isolation differences |
| Testing as superuser while app uses another role | Misses real grants/RLS |
| Every test uses one tenant | Fails to catch BOLA/cross-tenant |
| Asserting only HTTP `403` | DB may have mutated before returning the error |
| `SELECT *` and asserting only row count | Fails to catch leaked internal fields |
| Bulk test using only authorized IDs | Misses mixed-scope requests |
| Mocking MongoDB filter object | Misses real parser/operator behavior |
| Query builder test replacing authentication test | Does not prove principal scope is trustworthy |
| Negative testing only nonexistent IDs | Misses an **existing out-of-scope ID** |
| Checking only GraphQL HTTP status `200` | Errors and partial data may still be present |
| Shared fixtures with parallel mutations | Prone to flakiness/false passes |
| Test connection `ROLLBACK` while code uses another pool | Side effects are not rolled back |
| Blacklisting strings in `error.message` | Misses nested causes/query params |
| Running injection probes against production | Data/safety risk and out of scope |
| Testing only raw SQL, ignoring cache/workers | Second-order/cache leaks go undetected |
| Order-dependent tests | Failures hard to reproduce and audit |
| Disabling query logs is enough | Does not fix unsafe query construction |
| "All tests green means no injection" | Coverage is always finite |

## 45. Practice exercises

**A — Repo with parameter binding but missing tenant scope.**

~~~sql
SELECT id, total_cents FROM orders WHERE id = $1;
~~~

*Requirement:* Design a negative test using a **real** ID from tenant B, executed as user A. Then add tenant/owner constraints sourced from the trusted principal.

**B — API receiving `sort=TOTAL_DESC`.**

*Requirement:* Test valid enums produce the right order; unknown sort keys must never enter SQL source. Do not test merely by verifying "query did not throw."

**C — Searching titles containing `%` and `_`.**

*Requirement:* Determine whether the API intends literal or wildcard behavior, seed diverse titles, and test the exact semantics. Bound values do not automatically escape LIKE wildcards.

**D — MongoDB filter receiving raw JSON.**

*Requirement:* Test object/operator-looking status and self-declared tenant ID, confirming code rejects or ignores out-of-schema keys; real MongoDB does not query across tenants.

**E — GraphQL nested `order.lines`.**

*Requirement:* Test parent ID/child ID across tenants, aliases, and fragments. Results contain no unauthorized children and errors leak no SQL.

**F — PostgreSQL RLS enabled, yet tests run as table owner.**

*Requirement:* Re-run tests using the restricted application role, setting backend-verified context within the same transaction; missing context must fail closed.

**G — Reporting job reading stored data.**

*Requirement:* Test both saving text and subsequent reuse in queries/searches/reports, not just the initial INSERT.

**H — Unauthorized UPDATE returning 404.**

*Requirement:* Re-read database state via a trusted test inspection connection, ensuring the row and side effects remain unchanged.

**I — Driver upgrade changing error shapes.**

*Requirement:* Run integration tests for known constraints and generic unknown-error responses; never fall back to public raw messages.

**J — Concurrency changing order status from DRAFT to PAID.**

*Requirement:* Test atomic `UPDATE WHERE status='DRAFT'`, affected rows, and rollback. Do not rely solely on random delays to induce races.

## 46. Integration query test implementation checklist

- [ ] Defined query/repository paths and security invariants to verify.
- [ ] Isolated test database, least-privilege credentials, and guard against targeting production.
- [ ] Test vendor/version/schema/migrations closely match production.
- [ ] Fixtures include multiple tenants/owners/roles, valid and unauthorized IDs.
- [ ] Positive tests verify query correctness, not just error cases.
- [ ] Negative tests use real existing out-of-scope IDs.
- [ ] Quotes, Unicode, whitespace, `%`, `_`, and NULL are handled per contract.
- [ ] Parameter values are bound; raw input never enters SQL source.
- [ ] Dynamic SQL identifiers/sorts/fields have allowlisted mappings.
- [ ] NoSQL operators/aggregation stages never come from raw client filter objects.
- [ ] Queries enforce tenant/owner/ACL scopes when required by policy.
- [ ] Projections return only public fields per role.
- [ ] JOINs/nested relations check parent and child access.
- [ ] Pagination/counts/aggregates/exports do not leak cross-tenant data.
- [ ] INSERTs do not trust client-supplied owner/tenant/privileged fields.
- [ ] UPDATE/DELETE check action/state/affected rows.
- [ ] Bulk mutations test mixed authorized/unauthorized IDs.
- [ ] DB state is verified after denied mutations, not just response status.
- [ ] Test isolation/rollback uses the proper connection; cleanup runs on job failure.
- [ ] Parallel tests do not share uncontrolled mutable fixtures.
- [ ] PostgreSQL RLS tested with runtime role, transaction-local context, and missing-context case.
- [ ] Stored procedure functions/grants/definer rights tested when used.
- [ ] ORM raw queries/global scopes are covered.
- [ ] GraphQL resolvers/variables/fragments/aliases and partial data tested where applicable.
- [ ] Cache/DataLoader/workers preserve tenant/principal scope.
- [ ] Second-order data flows tested when stored values feed subsequent queries.
- [ ] Known/unknown SQLSTATE/driver errors map safely to public responses.
- [ ] No raw SQL/params/schema/host/stack leaked in HTTP/GraphQL/gRPC errors.
- [ ] Retries/rollbacks/idempotency and unknown outcomes have dedicated tests for critical workflows.
- [ ] Query limits, timeouts, cost budgets, and CI resource usage are bounded.
- [ ] Both query construction unit tests and DB semantics integration tests exist.
- [ ] Synthetic canary tests for logs/traces exist, without production data.
- [ ] CI runs migrations, seeding, tests, and controlled teardown.
- [ ] Regression tests exist for database/ORM/driver/schema/authz policy upgrades.

## 47. Key takeaways

- **Integration query tests** verify the real path **repository → driver/ORM → database → results/errors**, rather than trusting mocked SQL strings.
- **Data/syntax separation** and **authorization** must be tested independently: prepared queries can still suffer BOLA if tenant/owner scoping is missing.
- **Verify both results and real side effects**: rows, fields, affected counts, database state, transactions, and side effects—not just HTTP status.
- **Test databases must be isolated and have matching versions/privileges**: RLS, isolation, SQL dialects, and driver behavior can differ from mocks/in-memory DBs.
- **Dynamic query structures, NoSQL operators, GraphQL nested fields, caches, and background jobs** are easy to miss when testing only one sample query.
- **Special characters are test data**, not a license to probe production; use synthetic fixtures, bounded resources, and authorized scopes.
- **Error mapping still requires end-to-end testing**: never leak SQLSTATE/queries/parameters/stacks in public responses or uncontrolled observability.
- **Unit + integration + API/E2E + code review + monitoring** provide complementary evidence; no single test proves absolute immunity to injection.
- A durable suite verifies **correct query semantics, principal/resource/action authorization, separation of data from syntax, safe rollback/cleanup, and stable repeatability in CI**.
