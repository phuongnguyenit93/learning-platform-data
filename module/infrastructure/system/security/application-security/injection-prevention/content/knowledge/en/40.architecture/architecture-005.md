# Data layer validation: designing the data layer to control validity, authorization, and injection

## Learning objectives

After this lesson, learners will be able to:

1. Explain what **data layer validation** is and why a request already validated at a controller still requires an explicit contract across the **domain, repository, database, and read-model**.
2. Distinguish **type/value validation**, **data integrity preservation**, **authorization**, **parameterized queries**, **output encoding**, and **resource limits**; never substitute one measure for another.
3. Identify **trust boundaries** as data traverses HTTP, GraphQL, queues, databases, caches, file imports, events, and internal services.
4. Design **typed data contracts**, field/operation allowlists, semantically accurate canonicalization, length bounds, and null/absent/empty handling.
5. Use **prepared statements, safe ORM/query builders**, and allowlists for dynamic structural parts that cannot pass through value binding.
6. Understand the role and limits of **database constraints**: `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, data types, and transaction isolation.
7. Place **object/tenant authorization** properly; analyze scenarios where a fully bound SQL query still leaks unauthorized data.
8. Govern **JSON/JSONB, dynamic filters, sorting, pagination, batch updates, file metadata, and second-order inputs** without letting data become query syntax.
9. Build **unit, integration, concurrency, migration, and security regression tests** for the data layer.
10. Evaluate operational consequences: **least-privilege DB roles, RLS, error mapping, logs, schema drift, query budgets, monitoring, and CI gates**.

## 1. What is data layer validation?

**Data layer validation** is verifying and enforcing the conditions under which data is **accessed, queried, transformed, stored, replayed, and published** according to contract within data-handling components.

It is more than a function checking whether an email contains `@`. At the data layer, core questions include:

- Do values passed into a repository have **valid types, sizes, and semantics**?
- Does the query use only **application-controlled structure**?
- Does the caller have permission to read/modify the requested **records and fields**?
- Does data violate **database constraints** on write?
- Does data read from a DB/cache/queue still satisfy the **current schema and trust contract**?
- Are queries/mutations bounded in **size, depth, row count, latency, and frequency**?
- Do errors and logs avoid leaking queries, sensitive values, or cross-tenant data?

Building these questions into the architecture prevents SQL injection, NoSQL operator injection, and query abuse while curbing integrity and authorization defects.

**Key point:** Validation does not replace parameterization; parameterization does not replace authorization; neither replaces database constraints.

## 2. Why controller-only validation is insufficient

A service can expose multiple entrypoints:

```text
HTTP controller ──────┐
GraphQL resolver ─────┤
Queue consumer ───────┤
Cron/ETL job ─────────┼──> Domain service
Internal RPC ─────────┤        │
Admin CLI ────────────┘        ▼
                           Repository
                               │
                               ▼
                           Database
```

If only the controller checks types and tenancy, a worker or admin script can invoke the repository with invalid data or missing access scope.

Furthermore:

- Input validation can be bypassed by a **new code path**.
- Schemas can evolve after data was persisted.
- DB records may have been written by a **legacy importer** under older standards.
- A value valid at creation time may **no longer be permitted** at read/execution time.
- Data may originate from a webhook or message queue without ever passing through the same middleware.

Good architecture places **validation at the boundaries where it is needed**, with distinct contracts. You do not copy the same regex across four layers; instead you define which layer owns each invariant.

## 3. Four groups of invariants never to conflate

| Group | Example | Typical enforcement point |
| --- | --- | --- |
| **Shape/type** | `limit` is integer 1–100, `status` is enum | API, domain DTO, repository input contract |
| **Business/integrity** | No orphan orders, valid state transitions | Domain service + DB `CHECK`/`FK`/transactions |
| **Security/authorization** | User A cannot modify tenant B's order | Service/repository scope + DB role/RLS where fitting |
| **Query/sink safety** | `status` is bound value; `ORDER BY` only from allowlist | Query builder / DB adapter |
| **Availability budget** | Max 100 IDs, max 100 rows per page | Ingress, domain, repository, DB limits |
| **Output/visibility** | Return only needed fields; HTML-encode at view | Read-model/DTO and output sink |

These are **complementary layers**, not a sequence where success in one renders the others unnecessary.

For example, a `tenant_id` that is a syntactically valid UUID **does not prove the caller may access that tenant**. Conversely, a caller allowed to view a tenant is not necessarily allowed to modify every field.

## 4. Trust boundaries model for the data layer

```mermaid
flowchart TD
    A["HTTP / GraphQL / queue / import"] --> B["Schema decode + bounded input"]
    B --> C["Authentication + authorization context"]
    C --> D["Domain command / query contract"]
    D --> E["Repository: allowed query shape + bound values"]
    E --> F["DB role / RLS / constraints / transaction"]
    F --> G["Database rows"]
    G --> H["Read-model mapping + field policy"]
    H --> I["API DTO / event / cache"]
    I --> J["Context-specific output encoding at consumer"]
    K["Audit / metrics / test enforcement"] -.-> D
    K -.-> E
    K -.-> F
    K -.-> H
```

There are **two directions**:

1. **Write/command path:** inputs are validated for shape, business rules, permissions, query binding, constraints, and atomicity.
2. **Read/query path:** callers are authorized for rows/fields, queries cannot be widened by raw input, and results become policy-checked DTOs safe for the next consumer.

**DB rows are not automatically trusted.** Markdown stored in a DB remains untrusted text if later passed into HTML, a template engine, a shell, or an LLM tool command.

## 5. Dividing responsibilities across layers

An architectural proposal:

| Layer | Primary responsibility | Must not take over from other layers |
| --- | --- | --- |
| **Transport/ingress** | Parse JSON, content type, request size, authn, input schema | Does not prove database authorization |
| **Domain/application service** | Business state transitions, action permissions, tenant/object scope | Does not concatenate raw SQL |
| **Repository/query builder** | Typed query interface, approved SQL structure, value binding, result limits | Does not trust raw caller-supplied filter fragments |
| **Database** | Data types, NOT NULL, FK, UNIQUE, CHECK, transactions, least-privilege role/RLS | Does not replace all API policies and context encoding |
| **Read model/serializer** | Field projection, DTO validation, privacy, versioned representation | Does not return intact ORM entities by default |
| **Presentation/export sink** | HTML/JSON/CSV/LDAP/shell context encoding | Does not use output escaping as SQL injection mitigation |

Exact boundaries vary by architecture (monolith, hexagonal, microservices), yet **who owns each invariant** must be explicit and tested.

If two layers enforce the same critical invariant, tests must verify they **agree** rather than silently drifting into conflicting definitions.

## 6. Questions to locate validation boundaries

When reviewing a repository method, ask:

1. Who calls this method? Are there background jobs or CLIs?
2. Is input passed through a typed command/query object?
3. Which fields are determined by the **caller**, **authenticated principal**, or **server policy**?
4. Where were values normalized/parsed, and can their representation change later?
5. Which parts of the SQL/NoSQL query are constructed from input?
6. Are sort columns, operators, table names, and limits allowlisted?
7. Does the query enforce tenant/object filtering and field-level policy?
8. What privileges does the DB role hold, and does it limit blast radius from an app bug?
9. Can results exceed budgets, expose secrets, or enter an incorrectly scoped cache?
10. Can a failure fall back to a "less-filtered" query?
11. Can it be called repeatedly in bursts or construct oversized batches?
12. Which test will FAIL if validation, binding, or tenant scope is removed?

**The goal is evidence along real code paths**, not labeling something "validated" simply because a function is named `sanitize` or `safeQuery`.

## 7. Type validation: avoid reckless implicit coercion

An HTTP JSON value can be a string, number, boolean, null, array, or object. If a repository expects an integer yet calls `Number(input)` outside policy, surprises happen:

```javascript
Number("")        // 0
Number(true)      // 1
Number("  10  ")  // 10
```

Such conversions may fit a deliberately designed API, yet **must never happen silently** at the data layer.

Example checking page size:

```typescript
function requirePageSize(input: unknown): number {
  if (typeof input !== "number" ||
      !Number.isInteger(input) ||
      input < 1 || input > 100) {
    throw new TypeError("Invalid page size");
  }
  return input;
}
```

If the API accepts query-string strings, parse at the **transport adapter**, check canonical textual form (e.g., digits only), validate the range, and convert to a domain type.

**The data layer receives canonical typed values**; it should not have to re-guess types across arbitrary JSON representations.

## 8. Null, missing, and empty are three distinct states

Example PATCH request:

```json
{
  "displayName": "",
  "phone": null
}
```

Can mean:

- `displayName: ""`: intentional empty name — the domain may reject it.
- `phone: null`: intentional removal of phone number — if the field permits clearing.
- Absent `timezone` field: keep the existing value.

**Do not use careless defaults/merges** that turn `null`, `false`, or `0` into "missing input". In JavaScript, `value || defaultValue` turns `0`, `false`, and empty strings into the default.

A contract should distinguish:

```typescript
type ProfilePatch = {
  displayName?: string; // absent = no change
  phone?: string | null; // null = clear
  marketingOptIn?: boolean; // false = explicit disable
};
```

Note that `?` in TypeScript **is not a runtime validator**; inspect actual payloads, unknown fields, nested structures, and per-field authorization.

In SQL, `column = NULL` also behaves differently from `IS NULL`. Test predicate and mutation semantics separately.

## 9. Data canonicalization: clarify semantics before validation

Canonicalization may involve:

- Trimming whitespace on permitted fields.
- Unicode NFC/NFKC per business requirements.
- Case folding for emails/domains/identifiers when specified by policy.
- Decoding URL/HTML or percent-encoding where appropriate at the transport layer.
- Parsing timestamps into timezone-aware values.
- Parsing monetary amounts into integer cents or exact decimals.
- Normalizing paths per filesystem policy, without turning a path into authorized access.

**Ordering matters greatly**:

```text
Transport bytes
  -> strict decoding
  -> chosen normalization policy
  -> type/length/schema validation
  -> authorization and domain rules
  -> value binding/storage
```

After canonicalization, validate size and characters against the **exact representation actually used**. If downstream continues decoding/normalizing, earlier validation may no longer hold.

**Do not normalize all data unconditionally.** Passwords, cryptographic tokens, case-sensitive IDs, and legal text may require preserving raw bytes; NFKC can change character meaning. Canonicalization is a **field-contract decision**, not a global sanitizer.

## 10. Length: bytes, code units, and graphemes

Length limits must specify what is measured:

- UTF-8 bytes for database field limits / network payloads.
- JavaScript UTF-16 code units via `string.length`.
- Unicode code points.
- Grapheme clusters when business rules refer to user-perceived characters.
- Database `VARCHAR(n)` semantics vary by engine/collation.

A value can satisfy a **code-point** limit yet occupy many bytes under Unicode. If protecting DB/queue/API budgets, enforce **serialized byte caps** alongside limits matching the real parser/engine.

Example:

```javascript
function validateDisplayName(value: unknown): string {
  if (typeof value !== "string") {
    throw new TypeError("Expected string");
  }
  const normalized = value.normalize("NFC");
  if (normalized.length < 1 || normalized.length > 120) {
    throw new RangeError("Invalid name length");
  }
  if (Buffer.byteLength(normalized, "utf8") > 480) {
    throw new RangeError("Name too large");
  }
  return normalized;
}
```

This is an **illustrative policy**, not a universal Unicode rule. Allowing or forbidding emojis, combining marks, or whitespace must match business requirements.

## 11. Enums and state machines: domain-meaningful validation

An `order.status` can hold `draft`, `paid`, or `cancelled`, yet not every transition is valid:

```text
draft -> paid
draft -> cancelled
paid  -> refunded (if supported by domain)
cancelled -> paid  (forbidden)
```

A database `CHECK (status IN (...))` only rejects **values outside the enum**; it does not block invalid state transitions on direct `UPDATE`.

Layer the defenses:

- Transport/schema: `status` is an enum.
- Domain: transition permitted given current state and principal/action.
- Repository: update query checks **expected current state** to defeat races.
- DB: `CHECK` guarantees the column never holds invalid strings.
- Transaction: atomic update with optimistic locking or suitable isolation.

**A valid enum value is not equivalent to a permitted action.** That is also why input validation is never authorization.

## 12. Parameterization: the core of SQL injection prevention at the data layer

Unsafe example:

```typescript
// UNSAFE: raw status forms SQL source.
const sql =
  "SELECT id FROM orders WHERE status = '" +
  requestStatus + "'";
await db.query(sql);
```

PostgreSQL `pg` example:

```typescript
const sql =
  "SELECT id FROM orders WHERE tenant_id = $1 AND status = $2";
const rows = await db.query(sql, [trustedTenantId, validatedStatus]);
```

**Parameterization separates values from syntax**; quotes, semicolons, or SQL-looking text inside `validatedStatus` remain data.

However, parts that are **not value positions** usually cannot be bound:

- Column/table identifiers.
- `ASC`/`DESC` directions.
- SQL operators and raw `WHERE` fragments.
- Table partition/schema names.
- SQL function/procedure names.
- Dynamic projection expressions.

These must be constructed from a **server-owned enum-to-SQL registry**, safe identifier-quoting APIs where genuinely needed, and matching authorization. **Never try to use `$1` as a column name.**

## 13. Avoid concatenating dynamic `ORDER BY` even with placeholders

Flawed pattern:

```typescript
// STILL DANGEROUS: sortBy is untrusted SQL syntax.
const sql = 
  "SELECT id FROM orders WHERE tenant_id=$1 ORDER BY " + sortBy;
await db.query(sql, [tenantId]);
```

Better pattern:

```typescript
const SORT_COLUMNS = Object.freeze({
  createdAt: "created_at",
  total: "total_cents",
  id: "id",
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

function buildOrderClause(
  field: string,
  direction: string
): string {
  if (!Object.hasOwn(SORT_COLUMNS, field)) {
    throw new TypeError("Unsupported sort field");
  }
  if (!Object.hasOwn(SORT_DIRECTIONS, direction)) {
    throw new TypeError("Unsupported direction");
  }
  return "ORDER BY " +
    SORT_COLUMNS[field as keyof typeof SORT_COLUMNS] + " " +
    SORT_DIRECTIONS[direction as keyof typeof SORT_DIRECTIONS] +
    ", id ASC";
}
```

Tests must prove the SQL text belongs solely to the **server-defined set of variants**; all other fields (`status`, `tenantId`, `limit`) stay bound.

**Validate and authorize before choosing a sort field**: sorting arbitrarily by an unreadable field can still leak information through result ordering.

## 14. Typed repository interfaces: narrow the query structure surface

A narrow repository API:

```typescript
type OrderStatus = "draft" | "paid" | "cancelled";
type OrderSort = "createdAt" | "total" | "id";
type SortDirection = "asc" | "desc";

type ListOrdersQuery = Readonly<{
  tenantId: string; // supplied by authorization context
  status: OrderStatus;
  sortBy: OrderSort;
  direction: SortDirection;
  limit: number;
}>;

interface OrdersRepository {
  list(query: ListOrdersQuery): Promise<ReadonlyArray<OrderSummary>>;
}
```

Compared to an overly powerful API:

```typescript
// AVOID exposing to domain/transport code:
interface DangerousRepository {
  runRawSql(sql: string, params?: unknown[]): Promise<unknown[]>;
}
```

Benefits of a typed repository:

- Callers cannot inject arbitrary SQL query fragments.
- Operation intent is explicit, aiding auditing/telemetry.
- Domain authorization attaches cleanly to accepted command/query types.
- Unit tests can assert query shapes and bound params.
- Swapping DB engines/ORMs rarely requires editing every controller.
- The data layer holds single responsibility for **query structure policy**.

**TypeScript types do not enforce anything at runtime.** Data arriving from JSON, queues, or external RPC still needs schema parsing and validation. Avoid taking raw `any` and casting it to `ListOrdersQuery`.

## 15. Node.js/pg: repository validates, binds, and enforces scope

PostgreSQL `pg` example:

```typescript
type OrderStatus = "draft" | "paid" | "cancelled";
type SortField = "createdAt" | "total";

const SORT_SQL = {
  createdAt: "created_at",
  total: "total_cents",
} as const;

const DIRECTIONS = {
  asc: "ASC",
  desc: "DESC",
} as const;

const VALID_STATUSES = new Set<OrderStatus>([
  "draft", "paid", "cancelled",
]);

function buildListOrdersQuery(input: {
  tenantId: string;
  status: OrderStatus;
  sortBy: SortField;
  direction: "asc" | "desc";
  limit: number;
}) {
  if (!input.tenantId) {
    throw new TypeError("Missing authorized tenant");
  }
  if (!VALID_STATUSES.has(input.status)) {
    throw new TypeError("Invalid status");
  }
  if (!Object.hasOwn(SORT_SQL, input.sortBy) ||
      !Object.hasOwn(DIRECTIONS, input.direction)) {
    throw new TypeError("Invalid sort");
  }
  if (!Number.isInteger(input.limit) ||
      input.limit < 1 || input.limit > 100) {
    throw new RangeError("Invalid limit");
  }

  const sortColumn = SORT_SQL[input.sortBy];
  const direction = DIRECTIONS[input.direction];
  const text =
    "SELECT id, status, total_cents, created_at " +
    "FROM sales.orders " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + sortColumn + " " + direction +
    ", id ASC LIMIT $3";

  return {
    text,
    values: [input.tenantId, input.status, input.limit],
  };
}

async function listOrders(db: {
  query: (text: string, values: unknown[]) => Promise<{ rows: unknown[] }>;
}, input: Parameters<typeof buildListOrdersQuery>[0]) {
  const { text, values } = buildListOrdersQuery(input);
  return (await db.query(text, values)).rows;
}
```

**Production contract additions needed:**

1. `tenantId` must come from an **authenticated/authorized context**; never trust a client-supplied field named `trustedTenantId`.
2. Validate UUID/ID type and length at the appropriate boundary, optionally using domain value objects.
3. Map DB rows into **typed public DTOs** rather than returning `unknown[]` directly over HTTP.
4. Check **owner/action/field authorization** for operations more granular than tenant-level.
5. Enforce query deadlines, connection pool limits, and error mapping.
6. Never log raw `values` when PII is present.
7. Test actual driver/DB semantics in an integration database.

**A repository with proper SQL binding can still violate authorization** if the caller supplies someone else's tenant or the query omits a required predicate.

## 16. Domain value objects and data contracts

A **value object** unifies semantic validation:

```typescript
type Brand<T, N extends string> = T & { readonly __brand: N };
type TenantId = Brand<string, "TenantId">;
type OrderId = Brand<string, "OrderId">;

function parseTenantId(value: unknown): TenantId {
  if (typeof value !== "string" ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value)) {
    throw new TypeError("Invalid tenant ID");
  }
  return value.toLowerCase() as TenantId;
}

function parseOrderId(value: unknown): OrderId {
  if (typeof value !== "string" ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value)) {
    throw new TypeError("Invalid order ID");
  }
  return value.toLowerCase() as OrderId;
}
```

**Brands are compile-time signals only**, providing no runtime enforcement. Every untrusted string must pass through a parser before being cast to a branded type.

Specifically:

- A properly formatted UUID **does not prove the object exists**.
- A valid UUID **does not prove the caller has permission**.
- An ID used as a lookup key may require a **canonical text form** matching the database lookup.
- Never use `parseTenantId(req.query.tenantId)` in place of resolving the active tenant from the authenticated principal.
- If a client-supplied ID is a **target resource ID**, check ownership/action prior to mutation/response.

Value objects are helpful because provenance mistakes stand out more clearly during review.

## 17. How schema validation differs at the API vs the repository

Suppose the transport schema receives:

```json
{
  "status": "paid",
  "sortBy": "createdAt",
  "direction": "desc",
  "pageSize": 20
}
```

The **API boundary** handles JSON parsing, max body bytes, unknown fields, type coercion per documented contract, and descriptive public errors.

The **repository contract** knows nothing of HTTP headers, yet ensures:

- `pageSize` stays within budget.
- `sortBy` is only an approved enum.
- `tenantId` is a scoped identity value.
- Raw SQL fragments or arbitrary JSON filter objects are rejected.
- SQL text/params conform to accepted shapes.
- Row limits/timeouts cannot be bypassed by internal callers.

Still, **do not duplicate every regex across every layer**. Share validated domain types and add repository assertions on **security-critical invariants**, backed by tests against bypasses/unsafe casts.

**Principle:** Validation is a boundary contract, not a "sanitize" function called once and forgotten.

## 18. ORMs do not replace data validation or authorization

ORMs provide safe filtering methods, yet still present risks:

- Raw SQL APIs.
- Client-supplied dynamic filter dictionaries/objects.
- Include/relationship loading omitting tenant filters.
- Dynamic sort/projection fields.
- Mass assignment when mapping full JSON into entities.
- N+1 queries and unbounded relations.
- Disabled soft-delete filters.
- Default scopes bypassed by raw queries.
- Nested writes creating/modifying unauthorized relationships.
- Stored procedures/triggers inside the DB.

An ORM query like:

```text
repository.findMany({
  where: { tenantId: authorizedTenantId, status: validatedStatus },
  take: validatedLimit
})
```

can be safe in **query structure** if the API/driver honors its contract. Yet `authorizedTenantId` must still come from authorization, and projections must honor field-level policy.

**Never return whole ORM entities by default.** An entity can contain internal notes, password hashes, secret metadata, or unauthorized relations.

## 19. SQLAlchemy: bind values and query via structured APIs

Python/SQLAlchemy 2.x example using `select` style:

```python
from sqlalchemy import select

ALLOWED_STATUSES = {"draft", "paid", "cancelled"}

def list_orders(session, tenant_id, status, limit=50):
    if not isinstance(tenant_id, str) or not tenant_id:
        raise ValueError("Invalid tenant scope")
    if status not in ALLOWED_STATUSES:
        raise ValueError("Invalid status")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid limit")

    statement = (
        select(
            Order.id,
            Order.status,
            Order.total_cents,
        )
        .where(Order.tenant_id == tenant_id)
        .where(Order.status == status)
        .limit(limit)
    )
    return session.execute(statement).all()
```

Here `Order` is a **project-defined ORM mapped class**, and `session` is an injected DB session.

Points to test:

- The `tenant_id` filter is present and comes from an authorized caller.
- `status` is a bound value, not a SQL string fragment.
- `limit` is capped.
- The query omits sensitive fields.
- No alternate `text(f"...{untrusted}...")`/raw path exists.
- Records A/B are isolated via fixtures.
- Runtime DB role holds appropriate privileges.

**Caution:** an expression query builder can still produce queries with flawed business logic. Binding safety does not prove owner/tenant policy is enforced properly.

## 20. Database constraints are the final guardrail for data validity

Illustrative PostgreSQL DDL:

```sql
CREATE TABLE sales.orders (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    customer_id uuid NOT NULL,
    status text NOT NULL,
    total_cents bigint NOT NULL,
    currency char(3) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    version integer NOT NULL DEFAULT 1,

    CONSTRAINT orders_status_allowed
      CHECK (status IN ('draft', 'paid', 'cancelled')),
    CONSTRAINT orders_total_nonnegative
      CHECK (total_cents >= 0),
    CONSTRAINT orders_version_positive
      CHECK (version >= 1),

    CONSTRAINT orders_customer_fk
      FOREIGN KEY (customer_id)
      REFERENCES sales.customers(id)
);
```

Here the database guarantees:

- No null ID/tenant/customer/status/amount per `NOT NULL`.
- `status` belongs to the accepted set across all writers.
- Amount is non-negative.
- Foreign key points to an existing customer.

However, it **does not guarantee**:

- The caller is permitted to create/modify that order.
- The customer belongs to the same tenant if the FK references only `customer_id`.
- A user is allowed to transition `cancelled → paid`.
- Data will not leak through another query.
- HTML output of `status` or `customer_name` is escaped.
- The runtime DB role is not over-privileged.

**A valid schema constraint does not replace repository dataflow validation.**

## 21. Foreign keys do not automatically protect multi-tenant ownership

An FK on `customer_id` alone can allow a tenant A order to reference a tenant B customer unless the database enforces a matching constraint.

A **composite foreign key** design:

```sql
-- customers must have a supporting key/constraint on (tenant_id, id).
ALTER TABLE sales.customers
  ADD CONSTRAINT customers_tenant_id_id_uk
  UNIQUE (tenant_id, id);

ALTER TABLE sales.orders
  ADD CONSTRAINT orders_customer_same_tenant_fk
  FOREIGN KEY (tenant_id, customer_id)
  REFERENCES sales.customers(tenant_id, id);
```

This is a **schema migration** example; evaluate legacy data, existing tables/keys, and downtime before applying.

Benefit: no writer respecting the constraint can create an order pointing to another tenant's customer.

Yet **application-level authorization** remains necessary: an order within the same tenant can still belong to a group or owner the caller may not view or modify.

## 22. `CHECK`, `UNIQUE`, `FK`, and null semantics

Details when reviewing constraints:

- `CHECK` treats `UNKNOWN` caused by NULL as non-violating; add `NOT NULL` to forbid NULLs.
- `UNIQUE` semantics for NULL vary by database/version; do not assume it enforces business uniqueness on nullable fields.
- Foreign keys prove referenced existence, not tenant/action scope unless the key includes scope.
- Collation/case/Unicode normalization can make the DB treat two values as equal/distinct under different rules than the app.
- DB enum types carry migration/versioning trade-offs.
- Applications must map constraint violations to **safe domain errors**, never exposing raw SQL/error details.

For example, if usernames must be unique per tenant, consider:

```sql
CREATE UNIQUE INDEX users_tenant_username_unique
ON app.users (tenant_id, username_normalized);
```

`username_normalized` must be derived under an explicit policy rather than assuming uppercase/lowercase behave identically across all languages.

**An application-level uniqueness check before insert does not stop races**; a database unique index provides atomic protection.

## 23. Enforcing business invariants under concurrency

Risky pattern:

```text
Request A: SELECT count(*) ... = 0
Request B: SELECT count(*) ... = 0
A inserts new row
B inserts new row
=> duplicate invariant
```

Even with parameterized SQL queries, checking "no duplicate" in the service **prior to the transaction** suffers from data races.

Use appropriate database constraints and transaction strategies:

- Unique constraints/indexes for uniqueness.
- Optimistic concurrency via version columns.
- Row locking when serializing updates to an object.
- Explicit isolation levels for multi-row invariants.
- Atomic compare-and-set updates.
- Idempotency keys and unique constraints to defeat retry duplicates.
- Conflict error mapping; do not treat every serialization failure as injection.

Optimistic update example:

```sql
UPDATE sales.orders
SET status = $1,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND version = $4
RETURNING id, version, status;
```

If zero rows return, it could be **not found / unauthorized / version conflict**; public APIs need not disclose the internal cause if that creates user enumeration.

## 24. How does authorization differ from data validation?

An input:

```json
{
  "orderId": "a57f7241-d066-4fa2-91f3-60cdb0fca62d"
}
```

may be a completely valid UUID, yet belong to tenant B while the caller belongs to A.

Data validation checks:

```text
orderId:
  string? UUID-shaped? reasonable length?
```

Authorization checks:

```text
Can principal A read/update/delete orderId in tenant B?
  -> No
```

Repository queries typically include scope:

```sql
SELECT id, status, total_cents
FROM sales.orders
WHERE id = $1 AND tenant_id = $2;
```

Yet verify `$2` comes from an **authorized context**, not a caller-supplied `req.query.tenantId`. If owner/team permissions are finer-grained, `tenant_id` alone may be insufficient.

**A query that safely binds malicious-looking input is not proof of authorization.** SQL injection and BOLA/IDOR are separate bug classes that must be tested independently.

## 25. PostgreSQL RLS: defense in depth, not magic

Row-Level Security (RLS) can enforce DB-level policies for appropriate roles, for example:

```sql
ALTER TABLE sales.orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_select
ON sales.orders
FOR SELECT
USING (
  tenant_id = NULLIF(
    current_setting('app.current_tenant_id', true),
    ''
  )::uuid
);
```

This is a **policy sketch for a specific deployment** and must not be copied to production without verification:

- `app.current_tenant_id` must be set **from a trusted authorization context** by the server, never supplied by clients.
- Runtime DB role, table ownership, superuser, or `BYPASSRLS` can bypass policy; check effective privileges.
- With connection pooling, tenant context must be **set/reset within the exact transaction/connection scope** to prevent leaking tenant A to B.
- `NULLIF(...)::uuid` can throw if the setting is not a UUID; validate first and fail closed.
- `FORCE ROW LEVEL SECURITY` and policies for `INSERT/UPDATE/DELETE` require separate consideration.
- RLS does not provide field-level authorization or stop raw SQL on unrelated tables.

**Never let requests execute arbitrary `SET app.current_tenant_id`** on a SQL endpoint. Restrict runtime roles and query execution privileges.

## 26. Connection pooling and tenant context are a critical boundary

A latent bug in multi-tenant apps:

```text
Request A:
  checkout DB connection #7
  set tenant A in session
  release #7 without reset

Request B:
  checkout same connection #7
  query assumes tenant B
  session retains A
```

When using session-variable-based RLS, test:

1. Tenant context is set by trusted middleware/service.
2. It is bound to the **active transaction/connection**.
3. No query runs outside a properly scoped transaction.
4. Reset/cleanup occurs even on exceptions.
5. Connection pool reuse never carries stale context.
6. Background jobs also set authorization scope.
7. Concurrency/cross-tenant and failure paths are tested.

On PostgreSQL, one pattern uses **transaction-scoped configuration** via an appropriate API and wraps all operations in a single transaction on the same connection. Still, verify exact driver and pooler behavior against documentation and real tests.

**Seeing `SET LOCAL` in one function does not prove every query uses the right connection.** Integration tests must exercise pool reuse and concurrent requests.

## 27. Least-privilege DB roles and scoped operations

A shared database credential granting `SELECT, UPDATE, DELETE` across all tables widens blast radius if validation/authorization fails.

Defensive layers:

- Separate migration/admin identities from runtime service roles.
- Minimal schema/table/operation grants.
- Views/stored functions only when semantics and owner security are reviewed.
- RLS/partitioned access when fitting the architecture.
- Never expose unconditional `SECURITY DEFINER` functions to user input.
- Audit database extensions/features the role may invoke.
- Never fall back to superuser on permission denied.
- Rotate credentials, restrict network access, and store secrets safely.

Tests must run under the **application runtime role**; tests running as superuser bypass RLS/ACLs and give misleading safety or permission results.

**Least privilege does not fix SQL injection**, yet it limits which tables/operations can be harmed when another defense fails.

## 28. Mass assignment: validation must isolate writable fields

A PATCH API accepts:

```json
{
  "displayName": "An",
  "role": "admin",
  "tenantId": "another-tenant"
}
```

Anti-pattern:

```typescript
// UNSAFE when patching an ORM entity directly:
await userRepository.update(id, request.body);
```

The fix is mapping strictly the **editable fields** for the operation:

```typescript
type ProfilePatch = {
  displayName?: string;
  timezone?: string;
};

function parseProfilePatch(body: unknown): ProfilePatch {
  if (body === null || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new TypeError("Invalid patch");
  }
  const o = body as Record<string, unknown>;
  const allowed = new Set(["displayName", "timezone"]);
  if (Object.keys(o).some(key => !allowed.has(key))) {
    throw new TypeError("Unknown field");
  }

  const result: ProfilePatch = {};
  if (Object.hasOwn(o, "displayName")) {
    if (typeof o.displayName !== "string" ||
        o.displayName.length < 1 ||
        o.displayName.length > 120) {
      throw new TypeError("Invalid displayName");
    }
    result.displayName = o.displayName;
  }
  if (Object.hasOwn(o, "timezone")) {
    if (typeof o.timezone !== "string" ||
        o.timezone.length > 80) {
      throw new TypeError("Invalid timezone");
    }
    result.timezone = o.timezone;
  }
  return result;
}
```

Depending on the domain, validate `timezone` against an **actually supported registry** (not just length). The example parser does not address every object prototype/serialization edge case; production should use a maintained, runtime-tested schema library.

**A field allowlist does not replace action/object authorization.** A caller allowed to update their own `displayName` is not necessarily allowed to update someone else's.

## 29. Read model validation: checking data layer outputs

Most documentation focuses only on **writing data**. Yet on reads:

- Legacy rows may hold statuses outside the new enum.
- JSONB fields may miss keys or hold wrong types.
- Usernames stored before Unicode policy may differ.
- Joins/relations can produce duplicate rows.
- ORM mappings can return unexpected `null`s.
- A query might select extra secrets/internal fields.
- Another tenant's field might be joined accidentally.
- Stale cache entries may carry an invalid schema version.

Therefore the read-model should:

1. Define **typed projections/DTOs**.
2. Select only required columns; avoid `SELECT *` by default.
3. Validate structure when crossing from DB row/cache to domain/public contracts if corruption is possible.
4. Never silently "repair" bad data in ways that hide evidence or widen access.
5. Maintain migrations/backfills for legacy data.
6. Attach explicit schema versions to persisted/queued/cached payloads where needed.
7. Fail safely when data violates critical invariants.
8. Verify object/field/tenant permissions before emitting DTOs.

**The DB is a store of persisted data, not proof that values remain valid for every future consumer.**

## 30. Avoiding double-decoding/normalization drift on re-reads

Input may be parsed/normalized at ingress and stored. On readback, another service can **decode it a second time**, shifting semantics:

```text
HTTP percent-encoded input
  -> decode once
  -> validate/normalize
  -> store value
  -> export worker decodes again
  -> value enters filename/template/URL context
```

The bug lies not in DB constraints, but in the **gap between parsers**.

Controls:

- Decode only when required by the transport protocol; avoid uncontracted multi-pass decoding.
- Define in the data model which representation a field stores (raw/decoded/canonical).
- Never store a field sometimes URL-encoded and sometimes raw in the same column.
- When passing into another sink, apply **that sink's encoding/validation**.
- Never treat DB-loaded data as safe HTML, safe shell arguments, or safe template source.
- Test end-to-end with valid strings containing percent escapes, Unicode combining marks, quotes, and path separators.

**Storing a string does not make it safe for future interpreters.** Context-appropriate protections apply at each specific sink.

## 31. JSON/JSONB: schema-on-read still needs runtime validation

A `jsonb` column offers flexible storage yet does not enforce domain schemas automatically:

```sql
CREATE TABLE app.notifications (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  payload jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
```

Both JSON values parse validly yet differ semantically:

```json
{"kind":"invoice_paid","invoiceId":"inv-101","priority":1}
```

```json
{"kind":{"unexpected":"object"},"priority":"high","extra":[1,2,3]}
```

The data layer must:

- Parse JSON against a **discriminated union** and `schemaVersion`.
- Reject unknown keys when required by contract; never silently coerce objects into strings.
- Cap array lengths, nesting depth, and serialized bytes.
- Verify ownership of referenced IDs.
- Revalidate on read if legacy/external writers exist.
- Never pass raw JSON as a SQL/NoSQL filter object.
- Use DB `CHECK` constraints for small invariants where helpful without replacing runtime parsers.
- Maintain explicit migration/backfill/version strategies.

**Syntactically valid JSON does not mean semantically valid data or safe query structure.**

## 32. JSONPath and dynamic fields: choose structure via allowlist

Query with a fixed field name:

```sql
SELECT id
FROM app.notifications
WHERE tenant_id = $1
  AND payload ->> 'kind' = $2;
```

Yet when an API accepts raw JSONPath or SQL expressions from clients, users can influence query structure and cost.

Alternative design:

```text
Client:
  field = "kind"
  operator = "eq"
  value = "invoice_paid"

Server registry:
  kind     -> payload ->> 'kind'
  priority -> (payload ->> 'priority')::integer

Query builder:
  only approved expression fragments
  + bound values
```

Also verify:

- Reject raw JSONPath/column expressions.
- Disallow selecting nested sensitive fields.
- Handle missing or type-mismatched JSON intentionally.
- Always enforce tenant scope and result/cost limits.
- Functions/casts depend on dialect and version.
- Never fall back to dropping the predicate if a JSON cast errors.

**`JSON.stringify`/`JSON.parse` is not SQL parameterization.** They handle only JSON grammar and do not protect string concatenation into SQL source.

## 33. NoSQL operator injection: query objects are also a language

MongoDB-style API example:

```javascript
// UNSAFE: client controls the query object.
const rows = await collection
  .find(request.body.filter)
  .toArray();
```

An object can contain operators/expressions instead of business field values. Better pattern:

```javascript
const ALLOWED_STATUSES = new Set(["open", "paid", "cancelled"]);

function buildOrderFilter(input, authorizedTenantId) {
  if (!input || typeof input.status !== "string" ||
      !ALLOWED_STATUSES.has(input.status)) {
    throw new TypeError("Invalid status");
  }
  if (typeof authorizedTenantId !== "string" ||
      !authorizedTenantId) {
    throw new TypeError("Missing tenant scope");
  }
  return {
    tenantId: authorizedTenantId,
    status: input.status,
  };
}
```

Test:

- `status` is an enum string, not an object/array.
- Query operators are code-constructed, never taken raw from clients.
- Sort/projection/aggregation pipelines belong to an allowlist.
- Tenant scope and field authorization operate properly.
- Limits, pagination, indexes, and query budgets are enforced.
- NoSQL driver serialization and backend behavior are integration-tested.

**Do not reuse SQL escaping for NoSQL.** The goal of separating data from query structure is shared, yet safe APIs and grammars differ.

## 34. Filter DSL: never accept raw `WHERE`

A search API may need multiple conditions. Do not accept:

```json
{"where":"status = 'paid' OR 1=1","sort":"created_at DESC"}
```

Define a typed filter DSL:

```typescript
type OrderFilter =
  | { field: "status"; op: "eq"; value: "draft" | "paid" | "cancelled" }
  | { field: "totalCents"; op: "gte"; value: number }
  | { field: "createdAt"; op: "before"; value: string };

type SearchOrders = {
  filters: ReadonlyArray<OrderFilter>;
  limit: number;
  sortBy: "createdAt" | "total";
};
```

For this DSL:

1. Validate array length, field/op pairs, and value types.
2. Each filter produces an **approved SQL expression** with bound values.
3. Combine with explicit grammar (e.g., AND); if OR/NOT are needed, enforce AST/depth caps.
4. Tenant/authorization predicates wrap **all** client-controlled filters.
5. Disallow raw SQL/JSONPath fragments.
6. Bound node count, OR branches, result rows, and query cost.
7. Add semantics tests for precedence and missing values.

**A filter DSL is a small language that still needs a parser and tests**, yet keeping it narrow limits caller control over query grammar.

## 35. `AND`/`OR` precedence bugs can leak tenants despite proper binding

Flawed query:

```sql
SELECT id
FROM sales.orders
WHERE tenant_id = $1 AND status = $2 OR total_cents >= $3;
```

Due to operator precedence, rows from other tenants can still be returned whenever `total_cents >= $3` matches.

Query matching business intent:

```sql
SELECT id
FROM sales.orders
WHERE tenant_id = $1
  AND (status = $2 OR total_cents >= $3);
```

All values are parameterized in **both** queries, yet only one preserves scope.

Tests need tenants A and B, records matching individual OR branches, and assertions of **zero tenant B rows**. Adding new OR/NOT logic requires re-testing scoped visibility.

**Authorization is not simply placing `tenant_id` somewhere in a query**; the scope predicate must govern the entire expression.

## 36. `LIKE` wildcards are a semantics issue, not only SQL syntax

A binding-safe query:

```sql
SELECT id FROM app.people
WHERE tenant_id = $1
  AND display_name LIKE $2;
```

If `$2 = "%"`, the database treats `%` as a `LIKE` wildcard. The input remains bound data, yet the search can return far more rows than intended.

When a literal substring is required:

```javascript
function literalLikePattern(text) {
  if (typeof text !== "string" || text.length > 100) {
    throw new TypeError("Invalid search text");
  }
  return "%" + text.replace(/[!%_]/g, ch => "!" + ch) + "%";
}

// Server-owned SQL:
// WHERE tenant_id=$1 AND display_name LIKE $2 ESCAPE '!'
```

**Two independent properties:** parameter binding stops SQL syntax injection; `LIKE` escaping preserves literal-search semantics. If business permits wildcards, enforce resource/cost limits and authorization instead of labeling every `%` as injection.

## 37. Arrays, `IN`, and batch queries need caps

Do not concatenate raw IDs:

```javascript
// UNSAFE:
const sql = "SELECT id FROM orders WHERE id IN (" +
  request.body.ids.join(",") + ")";
```

A PostgreSQL approach:

```sql
SELECT id, tenant_id
FROM sales.orders
WHERE tenant_id = $1
  AND id = ANY($2::uuid[]);
```

The data layer must:

- Verify `ids` is an array and cap item count (e.g., 100).
- Validate each ID's type/shape and object scope.
- Empty array returns empty / no match; never drop the filter.
- Define duplicate ID and ordering semantics intentionally.
- Budget total rows, pagination, timeouts, and memory.
- If the DB lacks array binding, generate placeholders from the bounded item count and bind **each value individually** rather than concatenating values into SQL.

**A list is a data collection, not a SQL source fragment.**

## 38. Dynamic projection and field-level visibility

A request:

```json
{"fields":["id","status","total"]}
```

Must never turn the raw list into a raw `SELECT` expression. Registry:

```typescript
const PUBLIC_COLUMNS = {
  id: "id",
  status: "status",
  total: "total_cents",
  createdAt: "created_at",
} as const;

function selectColumns(fields: string[]): string[] {
  if (!Array.isArray(fields) || fields.length < 1 ||
      fields.length > 4) {
    throw new TypeError("Invalid fields");
  }

  return fields.map(field => {
    if (!Object.hasOwn(PUBLIC_COLUMNS, field)) {
      throw new TypeError("Unsupported public field");
    }
    return PUBLIC_COLUMNS[field as keyof typeof PUBLIC_COLUMNS];
  });
}
```

This registry illustrates **one public read model**; different principals/operations may enforce different field-level authorization. Never default to `SELECT *` or return intact ORM entities when outputs could contain private fields.

**Validity of a field name does not mean the caller is allowed to read it.**

## 39. Pagination, sorting, and query-cost budgets

A syntactically safe query still causes DoS when:

- Page size is huge or `OFFSET` is deep.
- Sorting hits an unindexed field.
- Free-text search uses leading wildcards.
- Aggregations scan full tenant history.
- GraphQL resolvers trigger N+1 queries.
- JSONB filter depth or ID arrays are unbounded.
- Batch mutations/updates touch too many rows.

Enforce:

1. Maximum page size and total rows.
2. Allowed sort fields and indexing strategy.
3. Cursor/keyset pagination where appropriate.
4. Query deadlines/timeouts and cancellation.
5. Max filter nodes/depth/OR branches.
6. Max batch sizes and per-tenant rate/concurrency limits.
7. Connection pool, output byte, and memory budgets.
8. Latency/row-count/timeout distribution metrics.

**Parameterization does not make every query cheap.** Availability is an independent security property.

## 40. Stored procedures, views, and functions also need query validation

An application may invoke a stored procedure with bound values:

```sql
CALL app.export_orders($1, $2);
```

Yet inside the procedure it can still:

- Build dynamic SQL via string concatenation.
- Run under `SECURITY DEFINER` or a broad database role.
- Reference out-of-tenant objects.
- Create file/network side effects.
- Omit row limits or run full-table scans.
- Alter `search_path`/function resolution outside policy.
- Return raw diagnostics/errors carrying sensitive data.

In PostgreSQL PL/pgSQL, dynamic SQL value binding can use `EXECUTE ... USING`:

```sql
-- Illustrates only part of a PL/pgSQL function.
EXECUTE
  'SELECT id FROM sales.orders WHERE tenant_id = $1 AND status = $2'
USING trusted_tenant_id, requested_status;
```

Dynamic identifiers/function names still require allowlists and dialect-proper quoting. Review stored function sources, owner/definer privileges, grants, RLS interaction, and tests run under the application role.

**Parameter binding at the caller does not prove the stored procedure inside is free of injection or access-control bugs.**

## 41. Data layer connecting to LDAP, XPath, GraphQL, or search engines

Not every repository uses SQL:

| Data backend | Query structure to control | Required data handling |
| --- | --- | --- |
| SQL | Query operators, identifiers, raw fragments | Prepared/bound values |
| MongoDB/NoSQL | Filter object / aggregation operators | Typed query builder, reject raw client operators |
| LDAP | Filter operators, attributes, base DN, scope | Assertion-value escaping per LDAP filter grammar |
| XPath/XQuery | Expression predicates and paths | Variable binding / safe evaluator, allowlisted expressions |
| GraphQL upstream | Query document, selected fields, arguments | Static documents + typed variables, authz/cost limits |
| Search index | Query DSL, scripts, field selection | Approved query builder, result/cost quotas |
| Filesystem/object storage | Path/object key, operation | Object authorization, canonicalization + OS/storage ACLs |

**Do not reuse SQL escaping for LDAP/XPath/OS commands.** Safe APIs and grammars differ per backend. GraphQL variables separate data from query documents, yet do not replace field-level authorization or complexity limits.

The data layer architecture should let adapters apply **context-specific protections** without domain code accepting raw query strings from callers.

## 42. Second-order injection: stored data remains untrusted data

A database field may have been entered years earlier:

```text
User supplies report title / filename / search text
  -> application stores in database
  -> scheduled worker reads
  -> sends to:
      HTML/CSV/PDF renderer
      shell tool
      LDAP/XPath search
      email template
      LLM prompt/tool action
```

When data enters a new sink, apply protections matching the **next parser**:

- HTML/JS/CSS: contextual output encoding.
- CSV: spreadsheet-formula policy, not only CSV quoting.
- Shell: argv separation and option/path policies, never shell concatenation.
- LDAP/XPath: grammar-correct builders/escaping or variables.
- Template source: never compile stored user text into privileged code.
- LLM/tool: never elevate untrusted source content into trusted instructions.

**Database storage, JSON serialization, and initial input validation do not confer a "safe for every future interpreter" badge.**

## 43. Event-driven systems: consumers must still validate

An event-driven system:

```text
Order Service -> message bus -> Billing Worker -> DB
                           -> Notification Worker -> template
                           -> Analytics ETL -> warehouse
```

Example event:

```json
{
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "orderId": "123",
  "tenantId": "tenant-a",
  "totalCents": 1999
}
```

A consumer must verify:

1. Producer authenticity/integrity per messaging architecture.
2. Supported `eventType`/`schemaVersion`.
3. Field types, sizes, nullability, and nested structures.
4. Tenant/source ownership rather than relying solely on self-asserted `tenantId`.
5. Idempotency/replay/expiry policies.
6. Authorization for consumer side effects.
7. Limits on batches, attachments, row counts, and outputs.
8. SQL/NoSQL/template source separation.
9. Dead-letter queues/logs do not retain PII/secrets outside policy.
10. Schema migration when older messages are replayed.

**Internal messages are not automatically trusted.** Buggy producers, changed permissions, or replays can send contract-violating payloads into data sinks.

## 44. Job retries, idempotency, and permission changes

A queued job can execute after permissions were revoked:

```text
T0: User is permitted to export invoice 100.
T1: Job is enqueued.
T2: Access to invoice 100 is revoked.
T3: Worker retries the job.
```

Define explicitly:

- Does the worker reauthorize at T3 per business policy?
- How does the payload record requester/tenant/action/expiry?
- Is the job authorized as a T1 snapshot or must it check current permissions?
- Are idempotency keys scoped by tenant/operation?
- Do unique constraints / state machines prevent double side effects?
- Can retries bypass validation or fall back to elevated queries?
- Can cached artifacts accidentally become public links?
- Does the job payload carry a legacy schema version requiring validation/migration?

No single policy fits every product, yet **specify explicitly when permissions are evaluated** and test every retry/cancellation path.

## 45. Cache validation: keys, values, and scope

A cache can return a DTO before touching the DB:

```text
GET /orders/100
  -> cache "order:100"
  -> cached OrderDTO
  -> API
```

If cache keys omit tenant/scope, shared keys cause cross-tenant exposure even when the original SQL query used `WHERE tenant_id = $1`.

Review:

- Do cache keys include resource, tenant/authorization, and representation version where needed?
- Do cache values include schema versions and revalidation strategies?
- Are permissions checked before serving cache hits?
- Do permission/ownership changes trigger proper invalidation?
- Are private fields serialized into public DTO caches?
- Can negative caches/errors leak object existence?
- Can cache miss spikes trigger DB thundering herds?
- Are there tests with two tenants sharing colliding IDs?

**A safe query cannot compensate for a cache hit that bypasses the access-control boundary.**

## 46. Schema migrations and backward compatibility

When schemas evolve:

- Adding enum values or nullable fields.
- Moving `jsonb` to typed tables.
- Adding multi-tenant composite FKs.
- Changing ID types or normalization.
- Adding `CHECK`/`UNIQUE`/`NOT NULL`.
- Updating stored procedures/views/RLS.
- Upgrading driver/ORM/database versions.

Procedure should:

1. Check legacy rows violating the target schema.
2. Backfill/migrate with rollback and provenance audit.
3. Use expand → migrate readers/writers → contract during rolling deploys.
4. Ensure HTTP, CLI, cron, ETL, and queue consumers adopt the new contract.
5. Enable database constraints once data conforms.
6. Test permissions and RLS under the runtime role.
7. Test old and new app versions running concurrently.
8. Never disable constraints/authorization "temporarily" without a rollback gate.
9. Version event/cache schemas when representations change.
10. Monitor DB constraint violations, rollout errors, and drift.

**Completing a DDL migration does not mean every writer/reader obeys the new validation contract.**

## 47. Blocking schema drift and silent fallbacks

A common defect:

```typescript
// AVOID: query filter failure "handled" by dropping conditions.
try {
  return await db.query(scopedQuery, params);
} catch {
  return await db.query("SELECT * FROM orders");
}
```

This is a **fail-open path**: a validation/schema/query error causes the system to return more records and potentially drop authorization.

Principles:

- Invalid input → controlled reject, **never broader queries**.
- Unknown enum → never pick a high-privilege default action.
- Unknown schema version → dead-letter/quarantine or explicit migration.
- Missing RLS context → deny, never switch to an admin role.
- Cache miss → execute the properly scoped query, never a raw fallback.
- DB constraint violation → map to domain conflict, never disable constraints.
- Migration error → roll back/halt, never bypass validation permanently.
- Unknown JSON filter key → reject, never silently ignore if that alters query meaning.

**Fail-closed behavior must be tested at the data layer**, not only in HTTP middleware.

## 48. Unit test: verifying query shape and parameter binding

For the query builder in section 15, unit tests should assert both **statement text** and **values**, not merely "no SQL error".

`node:test` example:

```typescript
import test from "node:test";
import assert from "node:assert/strict";

test("repository query keeps status as a bound value", () => {
  const base = {
    tenantId: "tenant-a",
    sortBy: "createdAt" as const,
    direction: "desc" as const,
    limit: 25,
  };

  const a = buildListOrdersQuery({
    ...base,
    status: "draft",
  });
  const b = buildListOrdersQuery({
    ...base,
    status: "paid",
  });

  assert.equal(a.text, b.text);
  assert.match(a.text, /tenant_id = \$1/);
  assert.match(a.text, /status = \$2/);
  assert.match(a.text, /LIMIT \$3/);
  assert.deepEqual(a.values, ["tenant-a", "draft", 25]);
  assert.deepEqual(b.values, ["tenant-a", "paid", 25]);
});

test("bad sort is rejected by runtime guard", () => {
  assert.throws(
    () => buildListOrdersQuery({
      tenantId: "tenant-a",
      status: "paid",
      sortBy: "unsupported" as never,
      direction: "desc",
      limit: 25,
    }),
    TypeError
  );
});
```

**What unit tests prove:** changing data values does not change SQL source when structural choices stay constant. `sortBy` may alter source only within the **server-defined fixed fragments**.

**What unit tests do not prove:** the database driver executes properly, tenants are authorized, result fields do not leak, and transactions/RLS work. Those require integration and E2E tests.

## 49. Unit test: invalid inputs never touch the DB

Using a fake DB adapter verifies enforcement:

```typescript
import test from "node:test";
import assert from "node:assert/strict";

test("invalid limit never triggers a database call", async () => {
  let called = false;

  const fakeDb = {
    query: async () => {
      called = true;
      return { rows: [] };
    },
  };

  await assert.rejects(
    listOrders(fakeDb, {
      tenantId: "tenant-a",
      status: "paid",
      sortBy: "createdAt",
      direction: "desc",
      limit: -1,
    }),
    RangeError
  );

  assert.equal(called, false);
});
```

Extend to cover:

- Unknown enums/statuses.
- Empty/missing tenant scope.
- Invalid objects/arrays in string fields.
- Too many filter nodes or batch IDs.
- Unknown JSON keys.
- Unsupported projections/sorts.
- Missing authorization context.

**Validation rejection should occur before resource-expensive queries.** Yet a `400` at the API does not prove internal callers are protected; test the repository directly.

## 50. Integration test: SQLite fixture for basic principles

A self-contained Python `sqlite3` example for learning **binding + scoped results**; production systems using PostgreSQL/SQL Server/MySQL need suites on the matching DBMS.

```python
import sqlite3
import pytest


@pytest.fixture
def database():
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
          (3, 'tenant-b', 'alice'),
          (4, 'tenant-b', 'bob');
    """)
    try:
        yield conn
    finally:
        conn.close()


def find_person(conn, tenant_id, username):
    return conn.execute(
        """
        SELECT id, tenant_id, username
        FROM people
        WHERE tenant_id = ? AND username = ?
        """,
        (tenant_id, username),
    ).fetchone()


def test_literal_quote_remains_data(database):
    assert find_person(
        database, "tenant-a", "O'Reilly"
    ) == (2, "tenant-a", "O'Reilly")


def test_sql_looking_username_does_not_expand_query(database):
    assert find_person(
        database, "tenant-a", "unknown' OR 1=1 --"
    ) is None


def test_cross_tenant_results_are_scoped(database):
    assert find_person(database, "tenant-a", "bob") is None
    assert find_person(database, "tenant-b", "bob") == (
        4, "tenant-b", "bob"
    )
```

**Do not infer from this SQLite test that PostgreSQL RLS, `ANY($1::uuid[])`, or a live SQLAlchemy dialect has been tested.** The purpose is illustrating an **expected row set** on synthetic data.

Tests must assert row IDs and tenant IDs, not only "the query ran without raising an exception".

## 51. Integration tests for concurrency, constraints, and runtime privileges

An integration environment must simulate conditions beyond mocks:

**Uniqueness race:**

```text
Transaction A: create username same tenant
Transaction B: create same username concurrently
Expected:
  unique constraint prevents duplicate persisted state
  one request receives conflict/controlled error
```

**Optimistic version update:**

```text
A and B read version=1
A updates with expectedVersion=1 -> one row
B updates with expectedVersion=1 -> zero rows/conflict
No lost update
```

**Foreign-key ownership:**

```text
order tenant A references customer tenant B
Expected:
  composite FK or domain+DB ownership policy rejects
```

**Runtime DB role/RLS:**

```text
app role for tenant A:
  SELECT/UPDATE only authorized tenant A rows

app role for tenant B:
  cannot see tenant A rows

admin/migration role:
  used only for schema setup, not request-path test
```

Also test permission-denied errors, transaction rollbacks, connection pool reuse, and error mapping. Tests running under superuser do not verify effective runtime role privileges.

## 52. Security test matrix for data layer validation

| ID | Case | Expected |
| --- | --- | --- |
| D01 | Normal schema-compliant input | Accepted typed value |
| D02 | Wrong primitive type | Controlled rejection |
| D03 | Nested object instead of string | Not stringified into an expression |
| D04 | Missing field | Follows absent/null contract |
| D05 | Explicit null | Permitted only when business rules allow |
| D06 | Empty string | Distinguished from NULL and absence |
| D07 | Integer zero / boolean false | Not overwritten by careless defaults |
| D08 | Negative/fractional/non-finite number | Rejected outside range/type |
| D09 | Very long string | Byte/code-unit quotas enforced |
| D10 | Unicode normalization | Explicit, deterministic contract |
| D11 | SQL-looking value | Bound as data |
| D12 | SQL template with raw fragment | Unit test/code review fails |
| D13 | Parameter count/order | Matches query contract exactly |
| D14 | Unknown dynamic sort | Rejected before DB |
| D15 | Unknown sort direction | Rejected |
| D16 | Unknown table/column identifier | No raw interpolation |
| D17 | Allowed sort choices | Only approved SQL shapes |
| D18 | Query with OR branch | Tenant scope governs every branch |
| D19 | LIKE wildcard | Matches business semantics |
| D20 | Literal LIKE search | Dialect-correct pattern escaping |
| D21 | Empty list/IN | Never falls back to a broader query |
| D22 | Oversized batch | Rejected/capped |
| D23 | JSONB wrong schema | Controlled reject/quarantine |
| D24 | Client-supplied JSONB query path | Typed allowlist/params |
| D25 | NoSQL operator object | Rejected as value |
| D26 | NoSQL projection/aggregation | Allowlisted structure |
| D27 | Unknown field in PATCH | Rejected; no mass assignment |
| D28 | Attempt to update role/tenant | Unauthorized fields unchanged |
| D29 | Missing FK target | DB rejects |
| D30 | Cross-tenant FK reference | Composite FK/policy rejects |
| D31 | CHECK invariant violation | DB rejects |
| D32 | Concurrent UNIQUE insert | No duplicate persisted |
| D33 | Invalid state transition | Domain/atomic policy denies |
| D34 | Optimistic locking conflict | No lost update |
| D35 | Tenant A reads B object ID | Zero B rows returned |
| D36 | Tenant A updates B object ID | Zero mutations / denied |
| D37 | Field-level forbidden attribute | Neither returned nor updated |
| D38 | RLS runtime role | Policy enforced |
| D39 | Pooled tenant context reuse | No scope leak |
| D40 | Missing RLS tenant setting | Deny/error |
| D41 | Stored procedure dynamic SQL | Value binding / identifier allowlist |
| D42 | DB grant denied | No admin fallback |
| D43 | DB exception/log | No raw SQL/PII leakage |
| D44 | Query deadline/timeout | Resource budget works |
| D45 | Large OFFSET/sort/filter | Cost policy enforced |
| D46 | Cache key collision | No cross-tenant hit |
| D47 | Stale cache schema | Validated or invalidated |
| D48 | Queue old schema version | Migrated/rejected per contract |
| D49 | Permission revoked after enqueue | Worker policy enforced |
| D50 | Retry duplicate job | Idempotent effects |
| D51 | Data read from old DB row | Read-model validation |
| D52 | Second-order template/HTML output | Contextual safety |
| D53 | CSV/spreadsheet export | Formula policy |
| D54 | Downstream shell/LDAP/XPath | Context-specific safe API |
| D55 | GraphQL nested filters | Depth/field/tenant authorization |
| D56 | Migration from nullable to NOT NULL | Backfill/rollout tested |
| D57 | Multiple writers | Consistent invariants |
| D58 | Driver/ORM upgrade | Query/constraint regressions pass |
| D59 | Failure fallback | Never broadens query |
| D60 | Cache/DB unavailable | Fail-safe error mapping |
| D61 | Concurrent tenant traffic | No context race / cross-read |
| D62 | Logging/metrics cardinality | No raw user data as labels |
| D63 | Projection allowlist | No sensitive columns |
| D64 | Unauthorized export/job | Zero side effects/artifacts |
| D65 | Schema constraint disabled | Caught by release gate |
| D66 | Duplicate normalization forms | Uniqueness/identity semantics hold |
| D67 | Result count beyond cap | Bounded output |
| D68 | Wrong-tenant bulk update | Zero out-of-scope mutations |
| D69 | Unknown filter field/operator | Explicit rejection |
| D70 | Dependency/library update | Tested on actual DB engine |

A unit test **checking only binding** cannot replace tests for **authorization, database integrity, availability, and downstream output context**. Each test name should reflect the property it proves.

## 53. Property-based testing: invariants stronger than a few sample strings

Generate many values up to length caps, then assert:

- For a fixed approved structure, SQL text never varies with data.
- Values enter the bound parameter list verbatim per contract.
- Unknown fields/operators are rejected, never silently ignored.
- IDs/schemas parse or reject deterministically.
- Queries always include authorized tenant scope.
- Normalization transforms are idempotent when required by policy.
- Returned DB rows stay within expected scope.
- Bound result counts ≤ page size.

Pseudocode example:

```typescript
forAll(arbitraryAcceptedSearchText(maxLength=100), value => {
  const query = buildSearchQuery({
    authorizedTenantId: "tenant-a",
    text: value,
    limit: 20,
  });

  assert(query.sql === APPROVED_SEARCH_SQL);
  assert(query.params[1] === value);
  assert(query.params[0] === "tenant-a");
});
```

`forAll`/`arbitraryAcceptedSearchText` are **test abstractions**, not built-in TypeScript APIs. When using a library like fast-check, define explicit generators and shrinking behavior.

**Do not fuzz millions of queries against shared production/staging DBs.** Use pure unit generators for high-volume cases and small bounded integration samples on isolated test DBs.

## 54. Mutation testing: do tests catch removing a defense layer?

Test-only mutations measure the strength of security tests:

| Mutation | Which test must FAIL? |
| --- | --- |
| Remove `WHERE tenant_id = $...` | Cross-tenant read negative test |
| Change bound value to SQL interpolation | Query shape/parameter test |
| Remove sort allowlist | Invalid sort unit test |
| Remove max page size | Query budget test |
| Drop composite FK | Cross-tenant reference DB test |
| Drop unique constraint | Concurrent duplicate insert test |
| Remove state transition guard | Invalid domain transition test |
| Remove RLS tenant setting | Runtime role/tenant test |
| Drop field projection | Sensitive DTO test |
| Remove retry idempotency | Duplicate side-effect test |
| Drop cache tenant key | Cross-tenant cache test |
| Catch DB error and run `SELECT *` | Fail-closed fallback test |

**Never apply mutations to production databases/schemas.** Tests need migration/rollback isolation and outer time/resource budgets. If a dangerous mutation still passes all tests, your test oracle is too weak.

## 55. CI pipeline: multi-layer enforcement

A suitable pipeline:

```text
Pull request
  -> lint/static scan: raw SQL and dynamic filters
  -> unit: input/data contracts + query shapes
  -> property-based bounded checks
  -> integration: actual DB schema/role/RLS/constraints
  -> concurrency/transaction tests
  -> cross-tenant authorization negative tests
  -> cache/queue/read-model schema compatibility
  -> error/log/privacy tests
  -> migrations & dependency-version checks
  -> deployment gate + monitoring
```

Operational conditions:

1. DB fixtures contain synthetic records for at least two tenants.
2. Schemas come from real migrations rather than a fake schema diverging from production.
3. Runtime roles are used for request-path tests.
4. CI credentials hold zero production access.
5. Tests stay isolated with clean transaction rollbacks/cleanup.
6. Flaky tests are investigated rather than silencing assertions.
7. Query time/cost limits keep the suite bounded.
8. Schema/ORM upgrades must run integration regressions.
9. Output/exception assertions verify no PII/secrets leak.
10. Owners are assigned for security-critical invariants.

**A green CI check is evidence within the tested scope**, not a guarantee that every data sink is immune to injection.

## 56. Monitoring: safe and useful operational data

A repository-level event can record:

```json
{
  "event": "db.query.completed",
  "operationId": "orders.list",
  "queryShapeId": "orders-list-v3",
  "resultCategory": "success",
  "rowCount": 12,
  "durationMs": 18,
  "tenantScopePresent": true,
  "requestId": "req-a1b2"
}
```

Do not log by default:

```json
{
  "rawSql": "SELECT ... literal customer email ...",
  "params": ["person@example.test", "secret-token"],
  "dbConnectionString": "credentials",
  "fullRow": {"privateNote": "internal"}
}
```

Useful signals:

- Validation rejections by operation/category.
- Unexpected query shapes or raw query paths.
- Constraint violations, invalid UUID/casts, serialization conflicts.
- RLS/permission denials and missing tenant context.
- Row counts, p95/p99 latency, timeouts, and query budget violations.
- Cache hits/misses, invalidations, and cross-tenant anomalies.
- Queue schema-version rejections and dead-letter growth.
- Migration failures and application/database version drift.
- Error rate spikes after ORM/DB upgrades.
- Cost/rate anomalies by service/tenant tier.

**Never use raw user values as metric labels.** Monitoring aids triage, yet hard policies must stop malformed/unauthorized queries **right on the execution path**.

## 57. Case study: sales SaaS with a bypassed data layer

A multi-store SaaS platform stores orders in a shared PostgreSQL database. Its API lists/searches orders by status, price range, and sort order.

### 57.1. Initial design

Controller receives:

```http
GET /api/orders?tenantId=store-a&status=paid
               &sort=created_at&limit=10000
Authorization: Bearer [valid-token]
```

Repository:

```javascript
// UNSAFE: multiple independent bugs.
async function searchOrders(db, query) {
  const sql =
    "SELECT * FROM orders WHERE tenant_id = '" +
    query.tenantId +
    "' AND (status = '" + query.status + "') " +
    "ORDER BY " + query.sort +
    " LIMIT " + query.limit;

  return (await db.query(sql)).rows;
}
```

Weaknesses:

1. `tenantId`, `status`, `sort`, and `limit` are all concatenated into SQL source.
2. `tenantId` is a client claim rather than trusted authorization context.
3. Dynamic sort/limit lack allowlist/range policies.
4. `SELECT *` exposes all columns, including internal fields.
5. No query time or result size budgets.
6. Repository lacks a typed contract; background callers can bypass controller validation.
7. Database role can read every tenant.
8. Cache keys may depend solely on filter text without authorization scoping.
9. Errors can leak raw SQL.
10. No tests covering tenant A/B or near-boundary data.

**A patch that only escapes quotes** fails to fix most of these weaknesses.

### 57.2. Data and permission design

New architecture:

```text
HTTP/GraphQL/queue
  -> parse trusted schema, reject unknown keys
  -> authenticate principal and choose allowed tenant context
  -> authorize operation + field/row access
  -> typed ListOrdersQuery
  -> bounded filter AST + sort enum
  -> repository builds approved SQL + bound values
  -> PostgreSQL role/RLS/constraints/transaction
  -> scoped rows -> approved public OrderDTO
  -> cache key includes tenant + representation version
  -> serializer / output context-specific encoding
```

For simple queries:

```sql
SELECT id, status, total_cents, created_at
FROM sales.orders
WHERE tenant_id = $1
  AND status = $2
ORDER BY created_at DESC, id ASC
LIMIT $3;
```

`$1` is the authorized tenant; `$2` parsed status; `$3` bounded limit. More complex filters must preserve identical scoping.

### 57.3. Constraints and ownership

The database can apply:

- `NOT NULL` and `CHECK` for status/amount.
- `UNIQUE(tenant_id, external_order_id)` if required by business rules.
- Composite FKs keeping customers and orders within the same tenant.
- Transactional updates checking expected version.
- Least-privilege runtime app roles.
- RLS where fitting the architecture with safe tenant context handling.

**Do not offload all object authorization to the database** when permissions depend on roles, teams, ownership, contract expiry, or field-specific rules known only to the domain service.

### 57.4. Mandatory tests

**Unit:**

- SQL text stays invariant when status value changes.
- No raw sort/limit outside approved syntax.
- Invalid enums/limits reject before touching DB.
- Tenant context cannot be overridden by request bodies.
- Every update enforces an allowed field set.

**Integration:**

- SQL-syntax-like inputs remain bound values in free-text fields that legitimately allow text.
- Tenant A never sees tenant B rows even with OR filters.
- Database constraints reject invalid states/references.
- Concurrent updates cause no lost updates or duplicates.
- RLS/runtime roles/pool context keep exact scope.
- No accidental `SELECT *`/private column leaks.

**E2E/async:**

- Cache hits respect tenant scope.
- Queued exports revalidate permissions prior to creating artifacts.
- Errors and logs emit zero raw queries/params.
- Pagination/result counts stay under budget.
- Retries create zero duplicate side effects.

### 57.5. Acceptance criteria

Consider the architecture improved only when:

1. Zero caller-controlled SQL source paths exist in the operation.
2. Typed repository contracts enforce runtime validation/allowlists.
3. Scope is derived from the trusted principal and enforced in queries/DB policy.
4. Constraints protect data invariants across all writers.
5. Read DTOs restrict fields and tenancy accurately.
6. Caches, jobs, and exporters cannot bypass permissions.
7. CI regression tests cover each property individually.
8. Migrations/rollouts do not silently alter data layer contracts.

## 58. Second case study: importing webhook data into JSONB

A third-party webhook sends notification configuration data:

```json
{
  "eventType": "notification.rule.changed",
  "tenantId": "tenant-a",
  "rule": {
    "field": "status",
    "operator": "eq",
    "value": "paid"
  }
}
```

If the consumer stores raw `rule` in JSONB and a report worker later translates the whole object into a MongoDB filter or SQL JSONPath, that introduces **second-order query structure injection**.

Sound design:

1. Verify webhook signature / transport authenticity per provider contract.
2. Check event version and object schema.
3. Verify tenant/resource mapping instead of trusting raw `tenantId`.
4. Parse `rule` into a **typed, bounded DSL** with field/operator allowlists.
5. Store a **normalized domain representation**, not a raw executable expression.
6. On readback, revalidate/migrate schema versions.
7. When building queries, construct structure from a server-owned AST and bind values.
8. Reject queries exceeding size/depth/row/time budgets.
9. Guard logs/dead-letter queues holding out-of-contract data.
10. Test webhook replays and worker version updates.

**Important:** A webhook signature authenticates the sender per mechanism; it does not prove the payload holds valid data, is authorized for every operation, or is safe as query grammar.

## 59. Runbook when data layer validation fails

**Step 1 — Identify the symptom.** Unusual SQL/NoSQL query shape, constraint violation, RLS denial, cross-tenant result, timeout, legacy payload error, or corrupted output?

**Step 2 — Isolate the path.** HTTP, GraphQL resolver, queue worker, cron job, ETL, internal RPC, cache, or migration script?

**Step 3 — Trace the source.** Where did input originate, how was it parsed/normalized, and was it stored earlier?

**Step 4 — Check the contract.** Are runtime types, enums, field allowlists, null semantics, and length/cost bounds right?

**Step 5 — Inspect the query builder.** Are there raw SQL/NoSQL fragments, dynamic identifiers/operators, OR precedence bugs, or unsafe ORM raw paths?

**Step 6 — Check permissions.** Tenant/object/field/action scope, app DB role, RLS, connection context, and cache keys.

**Step 7 — Inspect DB state.** Did rows/transactions/mutations violate `CHECK`/`FK`/`UNIQUE`, create duplicates, lose data, or cause out-of-scope side effects?

**Step 8 — Assess exposure.** Did data actually leave the service via API/cache/exports/notifications? Do not assume a leak purely from a SQL syntax error.

**Step 9 — Mitigate.** Disable unsafe filters/operations, enforce allowlists, tighten scope and limits, roll back risky code paths if needed. Never escalate DB role privileges to "fix permission errors".

**Step 10 — Fix root cause.** Typed DTO/query DSL, value binding, constraints, RLS/runtime roles, transaction policies, safe read-models, and output context.

**Step 11 — Regression tests.** Tenant A/B fixtures, status transitions, concurrency, migrations, queues, caches, and error privacy.

**Step 12 — Rollout and monitor.** Constraint violation rates, unexpected query shapes, latency, access denials, job errors, ownership, and migration state.

**Step 13 — Preserve evidence.** Record request/operation IDs, sanitized query-shape IDs, schema versions, timeline, and corrective actions; never put SQL containing PII/secrets in public tickets.

If evidence indicates data exposure or unauthorized access, trigger the organization's incident response process. **Never exploit production to measure impact.**

## 60. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "Controller validated, so repository needs no checks" | Internal callers/queues/cron can bypass controllers |
| "Data layer validation = a format regex" | Also covers query shape, integrity, authorization, cost, and output |
| "DB `CHECK` protects against SQL injection" | Query construction still must be parameterized |
| "Parameterized SQL guarantees tenant isolation" | Query scope and authorization are independent properties |
| "Valid UUID format proves permission" | A UUID is only a syntax/identity candidate |
| "TypeScript interfaces validate JSON at runtime" | TypeScript types are erased at runtime |
| "An ORM automatically stops all SQL injection" | Raw queries/dynamic fragments can be unsafe |
| "Every field from the DB is trusted" | Legacy/untrusted/second-order data still needs sink protections |
| "`JSON.parse` makes NoSQL filters safe" | Raw objects can contain query operators |
| "`SELECT *` is harmless if the table is authorized" | Risks field-level privacy leaks and schema drift |
| "Letting clients sort arbitrarily is harmless" | Affects identifiers, sensitive fields, and cost policy |
| "`AND tenant_id = $1` anywhere is enough" | `OR` precedence can bypass the entire scope |
| "Bound value in LIKE means `%` is literal" | `LIKE` wildcard semantics remain active |
| "Foreign key to customer guarantees same tenant" | Needs scoped composite FK or domain rules |
| "Checking uniqueness before insert prevents duplicates" | Races require DB unique constraints/transactions |
| "`CHECK (x > 0)` automatically forbids NULL" | CHECK/NULL semantics depend on predicate; add NOT NULL |
| "DB RLS always applies to superuser/table owners" | Effective roles and bypass rules must be checked |
| "Connection pools auto-reset all tenant context" | Scope/reset needs explicit design and testing |
| "Cached results need no further permission checks" | Cache keys and authorization still matter |
| "Internal queue events are always trusted" | Producer bugs/replays/legacy versions can still break contracts |
| "Retries only improve reliability, not security" | Can cause duplicate side effects or stale-permission execution |
| "Successful schema migration means all consumers updated" | Rolling deploys/ETLs/queues may still run old versions |
| "Query succeeded means query is safe" | May return too many rows or wrong-tenant data |
| "Errors containing SQL are just debug info" | Query text/params can leak PII/secrets |
| "One passing SQLi test means the data layer is safe" | Integrity, authz, concurrency, cache, and DoS still matter |
| "Database escaping suffices for HTML/CSV/shell output" | Each output sink has its own grammar |
| "Repeating validation across more layers is always safer" | Divergent or wrong copies can cause bypasses/drift |
| "Using an admin DB role reduces errors" | Overprivilege widens blast radius |
| "Normal query-shape metrics prove safety" | Normal shapes can still violate authz or field visibility |

## 61. Data layer validation architecture checklist

1. Are all data entrypoints (APIs, queues, jobs, imports, RPCs) inventoried?
2. Is there a **typed transport schema** with runtime parsing and unknown-field policy?
3. Are missing, null, empty, false, and zero distinguished per business semantics?
4. Is normalization/parsing governed by field-specific contracts rather than arbitrary global sanitizers?
5. Do length limits measure the real representation, including UTF-8 bytes and Unicode?
6. Do domain commands/queries use value objects and approved enums?
7. Does authorization context come from a verified principal rather than raw client tenant claims?
8. Does object/action/field authorization exist independently of data validation?
9. Do repositories expose narrow APIs instead of raw query strings?
10. Are query values bound via the proper DB driver API?
11. Do dynamic identifiers/sorts/directions/operators use server allowlists?
12. Are OR/NOT precedence and tenant scope tested across the entire filter tree?
13. Do LIKE/regex/full-text semantics match business policy?
14. Are max filters/nodes/depth/OR branches/ID lists/page sizes enforced?
15. Are NoSQL query objects server-constructed rather than raw client objects?
16. Are JSONB schemas/versions and runtime validators explicitly defined?
17. Do database `NOT NULL`/`CHECK`/`UNIQUE`/`FOREIGN KEY` constraints guard core invariants?
18. Do composite FKs/uniqueness constraints include tenant identity when needed?
19. Are business state transitions enforced atomically and concurrency-safely?
20. Is there an idempotency strategy for retries/jobs/mutations?
21. Are runtime DB roles least-privileged and separated from migration/admin?
22. Is RLS (if used) tested under the effective app role, ownership, and bypass rules?
23. Does DB connection pooling protect tenant context lifetime/reset?
24. Are stored procedures/views/functions reviewed for dynamic SQL and authz?
25. Is data from DB/cache/queue checked for schema/provenance/revalidation on read?
26. Do read models use explicit projections and field-level policies?
27. Do cache keys/TTLs/invalidations isolate tenant/representation/permission scope?
28. Do scheduled jobs reauthorize per lifecycle policy on execution?
29. Do second-order output sinks use dedicated contextual encoders/safe APIs?
30. Are **fail-open fallbacks** blocked on validation/query/schema/permission errors?
31. Are resource budgets enforced for query time, result rows, bytes, and concurrency?
32. Is there a query-cost/index strategy for the maximum accepted filter?
33. Do unit tests verify SQL text + bound parameters + invalid rejections?
34. Do integration tests run on production-compatible DBMS/driver/schema versions?
35. Are tenant A/B fixtures, negative authz, and field privacy tested?
36. Are concurrency/transaction/constraint tests in place?
37. Are tests executed under runtime DB roles, RLS, and pool reuse?
38. Are queue/cache/migration backward compatibility tests running?
39. Do property/mutation tests detect dropped bindings, tenant filters, or constraints?
40. Do error/log/APM tests verify zero raw params/PII/connection secrets leak?
41. Is query-shape/cost/constraint-denial monitoring using bounded labels?
42. Are CI gates triggered on ORM/DB/schema/permission changes?
43. Are owners assigned for each invariant and schema migration/rollout policy?
44. Are unsupported legacy cases and remediations documented?
45. Do security findings distinguish SQLi, BOLA, integrity, DoS, and output injection?

## 62. Self-assessment practice exercise

A service contains this logic:

```javascript
async function updateOrder(req, db) {
  const sql =
    "UPDATE orders SET status = '" + req.body.status +
    "' WHERE id = '" + req.params.id + "'";

  return db.query(sql);
}
```

Tasks:

1. Point out source/sink boundaries and SQL injection locations.
2. Why does checking `id` is a UUID not prove the caller may update it?
3. Even if `status` is a valid enum, are business transition rules needed?
4. Write SQL using bound values with `WHERE tenant_id`, `id`, and optimistic version.
5. Propose database constraints for status, version, and tenant/customer references.
6. State how to handle the case where `UPDATE` returns zero rows.
7. Propose an API DTO and query contract preventing mass assignment.
8. Describe a concurrency test to prevent lost updates.
9. Describe two negative tests for tenant/field permissions.
10. If the request is enqueued and processed after permissions are revoked, what policy must be defined?
11. If read results enter CSV/HTML, what extra protections apply?
12. Name three monitoring signals that detect data layer drift.

Design hints:

```sql
UPDATE sales.orders
SET status = $1,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND version = $4
RETURNING id, status, version;
```

- Values `$1..$4` are bound.
- `$3` comes from a trusted, authorized tenant context.
- Transitions like `draft → paid` must be domain-checked against current state and caller action, guarding against TOCTOU with conditional updates/transactions.
- `0 rows` can mean not found, forbidden, or version conflict; error responses should avoid disclosing out-of-scope object existence.
- DB `CHECK`/composite FK/`UNIQUE` and permissions are the final layer, not replacements for API/domain checks.
- Test A/B and concurrent updates; never assert only HTTP 200.
- CSV/HTML outputs need context-specific handling even when data was stored safely.

## 63. Key takeaways

**Data layer validation** is part of **data-protection architecture**: untrusted data must be parsed per contract, query structure cannot be arbitrarily authored by callers, mutations must follow business rules, database constraints preserve invariants, and all reads/outputs must honor permissions.

Reference pipeline:

```text
Untrusted HTTP / GraphQL / queue / stored data
  -> strict schema + normalization + size limits
  -> authenticated identity + authorized tenant/object/action
  -> typed domain command/query with business invariants
  -> repository approved query AST/SQL shapes
  -> bound values; safe identifiers/operators
  -> DB role/RLS + constraints + atomic transaction
  -> scoped rows + validated read DTO / cache policy
  -> sink-specific HTML/CSV/JSON/LDAP/shell protections
  -> safe telemetry, regression and incident response
```

**Six things never to conflate:**

1. **Input validation** answers whether data conforms to accepted types and semantics.
2. **Parameterization/typed query construction** stops inputs from becoming SQL/NoSQL query syntax.
3. **Authorization** decides which actions a caller may take on which objects/fields/tenants.
4. **Database constraints/transactions** preserve integrity and atomicity across concurrent writers.
5. **Resource budgets** keep valid queries from exhausting resources.
6. **Output-context security** protects when persisted data becomes HTML, CSV, templates, shells, or other interpreters.

**A valid UUID grants no permissions; a properly bound SQL query does not guarantee tenant safety; and a safely stored row is not automatically safe for every output sink.** Combine typed contracts, approved query shapes, least privilege, scoped authorization, DB invariants, and multi-layer testing to build a data layer that prevents injection in context and stays resilient as the architecture evolves.
