# Validating pagination, sort, and filter inputs

List endpoints typically accept pagination, sorting, and filtering parameters via query strings. These parameters govern how many records are read, how results are ordered, and which datasets are queried. Without validating types, bounds, and permitted choices, clients can trigger expensive queries, read out-of-scope data, or alter SQL structure.

Within API untrusted-data controls, pagination, sort, and filter inputs must be treated as a schema-backed input contract. Parse parameters with explicit types, bound sizes, reject ambiguous values, map identifiers through allowlists, and bind all query values. Then enforce server-side authorization before returning results. Never let clients dictate column names, SQL expressions, or tenant scope directly.

## 1. Three parameter groups with distinct purposes

| Group | Example | Controls needed |
|---|---|---|
| Pagination | `page=2`, `pageSize=25`, `cursor=...` | Numeric type, min/max bounds, overflow, offset cost or cursor integrity |
| Sort | `sort=createdAt`, `direction=desc` | Allow only defined fields and directions; deterministic tie-breaking |
| Filter | `status=active`, `from=...`, `q=...`, `tag=a&tag=b` | Data type, enum, length, item count, cross-field rules, access permissions |

These values commonly originate from URLs and can be freely tampered with via proxies or custom clients. Client-side UI validation improves UX, yet the server must enforce the contract.

## 2. Defining an explicit query schema

Before writing handlers, define the supported parameters and each parameter's semantics. For example, an order listing endpoint might accept:

| Parameter | Type/contract | Default | Limits |
|---|---|---|---|
| `page` | Positive integer | `1` | Capped by offset limit |
| `pageSize` | Positive integer | `25` | `1..100` |
| `sort` | Field enum | `createdAt` | Allowlisted fields only |
| `direction` | Enum | `desc` | `asc` or `desc` |
| `status` | Enum | Unfiltered | Valid business statuses |
| `from` | Contract ISO-8601 date | Unfiltered | Valid date |
| `to` | Contract ISO-8601 date | Unfiltered | Not earlier than `from` |
| `q` | Search string | Unfiltered | E.g., max 100 chars and 400 UTF-8 bytes |
| `tag` | List of enums/slugs | Empty | E.g., max 10 items |

Decide whether the endpoint rejects or ignores unknown query keys. For tightly contracted internal APIs, rejecting unknown keys catches buggy clients and stops parameters from being interpreted by other layers. If backward compatibility requires ignoring unused keys, guarantee gateways, caches, and the application do not interpret them differently.

Never let clients send arbitrary filter objects passed straight to an ORM. The schema must specify which fields can be filtered, which operators are supported, and the value type for each. For instance, `status` is an enum, `from`/`to` are timestamps, and `q` is bounded text; clients must never select SQL operators or internal property names.

## 3. Handling repeated query parameters and ambiguous types

Query strings can repeat the same key multiple times, such as `page=1&page=999` or `sort=name&sort=createdAt`. Frameworks and query parsers may return the first value, the last value, an array, or an object. If proxies, middleware, and handlers pick different values, validation can be bypassed.

For scalar parameters like `page`, `pageSize`, `sort`, and `direction`, reject repeated keys. For parameters defined as lists like `tag`, allow bounded repetition and validate each element.

Example reading query parameters explicitly in Express:

~~~js
function readQueryParams(req) {
  return new URL(req.originalUrl, 'https://internal.invalid').searchParams;
}

function getSingleParam(params, name) {
  const values = params.getAll(name);
  if (values.length > 1) {
    throw new Error(`Duplicate query parameter: ${name}`);
  }
  return values.length === 0 ? undefined : values[0];
}
~~~

If your framework provides a standard API to retrieve all values for a query key, use it. The objective is avoiding silent reliance on parser first/last resolution rules. Align query-string parsing behavior across reverse proxies, WAFs, and the application.

Never decode percent-encoding multiple times. Use a standard URL parser once and reject malformed strings per library behavior. Remember that `+` in query parsers often follows `form-urlencoded` rules and may decode as a space.

## 4. Validating pagination with bounded integers

Do not use permissive conversions like `parseInt(raw)` without validating the full string. `parseInt('25abc', 10)` still returns `25`; `Number('')` returns `0`. Such behaviors allow malformed inputs to slip through unexpectedly.

Require the string to match the chosen integer grammar, convert it, check `Number.isSafeInteger`, and verify range:

~~~js
function parseBoundedInteger(raw, name, fallback, min, max) {
  if (raw === undefined) return fallback;
  if (typeof raw !== 'string' || !/^(0|[1-9][0-9]*)$/.test(raw)) {
    throw new Error(`${name} must be a decimal integer`);
  }

  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    throw new Error(`${name} is outside the allowed range`);
  }
  return value;
}

const page = parseBoundedInteger(pageRaw, 'page', 1, 1, 10000);
const pageSize = parseBoundedInteger(pageSizeRaw, 'pageSize', 25, 1, 100);
~~~

This example rejects negative numbers, decimals, scientific notation, trailing characters, and numbers outside JavaScript's safe integer range. If the API intentionally permits leading zeros or whitespace, specify and canonicalize consistently rather than letting the parser decide.

### Computing offset safely

For offset pagination, the formula is typically `(page - 1) * pageSize`. Even when both individual inputs are valid, multiplying them can overflow safe integers or yield a massive offset.

~~~js
const MAX_OFFSET = 100_000;
const offset = (page - 1) * pageSize;
if (!Number.isSafeInteger(offset) || offset > MAX_OFFSET) {
  throw new Error('Requested page is too deep');
}
~~~

Base `MAX_OFFSET` on database performance and API SLAs, not merely numeric limits. If users need to traverse deep datasets, consider cursor/keyset pagination.

Never allow `pageSize=0` or an enormous page size to serve as a full-table dump mechanism. If bulk exports are needed, design a dedicated export endpoint with authorization, quotas, background jobs, and streaming.

## 5. Offset pagination vs. cursor pagination

### Offset pagination

Offset pagination fits numbered-page UIs: the server accepts `page` and `pageSize`, then computes `OFFSET` and `LIMIT`. However, large offsets are costly because the database must scan or skip many rows. When data mutates between requests, users may observe duplicate or skipped records.

Bound the offset, add matching indexes, and enforce a deterministic sort order. When sorting by `created_at`, multiple records can share the same timestamp; add a unique tie-breaker like `id` so ordering is deterministic.

### Cursor/keyset pagination

Cursor pagination resumes from the sort keys of the previous page's final record rather than skipping large numbers of rows. For example, with ordering `created_at DESC, id DESC`, the next-page predicate compares the `(created_at, id)` pair against the last cursor.

Cursors should be server-generated opaque tokens that may contain or reference:

- Sort key and tie-breaker values.
- Cursor structure version.
- Binding to the active filter and sort parameters.
- Tenant/user scope or query scope.
- Expiration timestamp and a signature/MAC if sent back by the client.

Never trust client-crafted or tampered cursors. If a cursor is encoded/serialized, verify its integrity before use. Cursors do not replace authorization; the server must still enforce tenant scope and permissions on every request.

Do not allow filters or sort orders to change mid-cursor chain when the cursor belongs to a different query. Store a hash of the filter/sort inside the cursor and reject mismatches on subsequent requests. Also define how deleted or updated rows behave while a user paginates.

## 6. Allowlist sorting only

Column names and sort directions are SQL syntax, not values. Bound parameters cannot turn `ORDER BY ?` into a dynamic column name in most drivers. Never concatenate `sort` or `direction` from query inputs straight into SQL.

Use fixed mappings:

~~~js
const sortColumns = new Map([
  ['createdAt', 'created_at'],
  ['name', 'display_name'],
  ['status', 'status']
]);

const sortDirections = new Map([
  ['asc', 'ASC'],
  ['desc', 'DESC']
]);

const sortColumn = sortColumns.get(sortRaw ?? 'createdAt');
const sortDirection = sortDirections.get(directionRaw ?? 'desc');

if (!sortColumn || !sortDirection) {
  throw new Error('Unsupported sort option');
}
~~~

Only fragments retrieved from application-controlled mappings may be interpolated into SQL. Do not validate sort fields solely with a regex permitting letters/numbers/underscores; a character-valid identifier can still point to sensitive columns or unintended expressions.

### Deterministic ordering and `NULL`s

Add a unique tie-breaker to `ORDER BY`, such as `id ASC`, so rows sharing identical sort keys have a deterministic order. Clarify how the database sorts `NULL`s; if the API requires identical semantics across databases, specify `NULL` ordering explicitly in the query builder or fixed mapping.

Never allow clients to supply arbitrary `ORDER BY` expressions, SQL functions, JSON paths, or ORM relation names. If multi-column sorting is needed, accept a bounded list of enums, reject duplicate fields, and always append a server-side tie-breaker.

## 7. Schema-validated filters, not arbitrary query languages

Filters are typed business predicates. A simple schema might include:

- `status`: enum such as `pending`, `active`, `closed`.
- `from` and `to`: valid dates/timestamps with defined timezone and inclusive/exclusive semantics.
- `q`: search string bounded by character length and byte size.
- `tag`: up to `N` normalized slugs.
- `minAmount` and `maxAmount`: decimals matching currency precision and permitted range.

Validate each field:

- Correct data type; reject objects/arrays on scalar parameters.
- Bounded length and byte size.
- Enums strictly within the allowlist.
- Dates parseable in the published format; avoid ambiguous locale parsers.
- Numbers finite, properly scaled, and within business bounds.
- Arrays bounded in item count and per-item length, with explicit duplicate handling.
- Cross-field invariants hold, e.g., `from <= to` and `minAmount <= maxAmount`.

Never allow clients to submit arbitrary operators like `$where`, `regex`, `contains`, `raw`, or objects forwarded directly into a query builder. Define operators per field and map them to fixed query builders.

## 8. Schema filter validation example

Using Zod to illustrate contract enforcement once query parameters have been extracted via explicit scalar/list rules:

~~~js
import { z } from 'zod';

const filterSchema = z.object({
  status: z.enum(['pending', 'active', 'closed']).optional(),
  q: z.string().trim().min(1).max(100).optional(),
  from: z.string().datetime({ offset: true }).optional(),
  to: z.string().datetime({ offset: true }).optional(),
  tag: z.array(
    z.string().regex(/^[a-z0-9-]{1,40}$/)
  ).max(10).optional()
}).strict().superRefine((value, context) => {
  if (value.from && value.to && Date.parse(value.from) > Date.parse(value.to)) {
    context.addIssue({
      code: z.ZodIssueCode.custom,
      path: ['to'],
      message: 'to must be greater than or equal to from'
    });
  }
});

const filters = filterSchema.parse(parsedFilterInput);
~~~

In practice, `tag` should come from `getAll('tag')`, while scalar fields use `getSingleParam` to reject repeated keys. Do not pass `req.query` directly into the schema if the parser can build nested objects or unexpected arrays. A dedicated schema can cover the entire query after structural normalization.

Zod `.strict()` rejects undeclared keys. If an API intentionally ignores unknown keys for compatibility, configure that explicitly and test across upstream/downstream layers to avoid parser differentials. Schema validation does not replace authorization or parameterization.

## 9. Safe database querying

After validation, every filter value must still be parameterized. Sort identifiers may only come from an allowlist. PostgreSQL example:

~~~js
const values = [tenantId];
const predicates = ['tenant_id = $1'];

if (filters.status) {
  values.push(filters.status);
  predicates.push(`status = $${values.length}`);
}

if (filters.from) {
  values.push(filters.from);
  predicates.push(`created_at >= $${values.length}`);
}

if (filters.to) {
  values.push(filters.to);
  predicates.push(`created_at <= $${values.length}`);
}

const whereSql = predicates.join(' AND ');
values.push(pageSize);
const limitPlaceholder = `$${values.length}`;
values.push(offset);
const offsetPlaceholder = `$${values.length}`;

const sql = `
  SELECT id, display_name, status, created_at
  FROM records
  WHERE ${whereSql}
  ORDER BY ${sortColumn} ${sortDirection}, id ASC
  LIMIT ${limitPlaceholder}
  OFFSET ${offsetPlaceholder}
`;

const result = await pool.query(sql, values);
~~~

In this example, `tenant_id` comes from the server-verified identity, never from a query parameter. `sortColumn` and `sortDirection` are mapped from allowlists. Status, dates, limit, and offset values are parameterized. Adapt placeholder syntax to your database driver.

For `IN` filters, generate placeholders per element or use the database's native array parameter API, and bound element count. For `LIKE`, remember `%` and `_` remain wildcards even when values are parameterized; escape wildcards per dialect when literal matching is required.

## 10. Server-determined authorization and tenant scope

Filtering is not an access control mechanism. Never let clients pass `tenantId`, `ownerId`, `isAdmin`, `includeDeleted`, or similar flags to dictate data scope when the server can derive them from the authenticated principal.

Apply mandatory server-side scoping to every query, such as `tenant_id = currentPrincipal.tenantId`. If a user is authorized to view a subset of records, obtain that scope from the verified authorization service or policy. Client filters may only narrow results within the permitted scope, never expand it.

Parameters like `includeArchived`, `withSensitiveFields`, or `expand` can leak data if decoupled from permissions. Enforce separate permission checks for each capability and never return sensitive fields merely because the client requested them.

## 11. Bounding query cost and preventing abuse

A syntactically valid query can still be prohibitively expensive. Bound:

- `pageSize`, maximum offset, and number of sort fields.
- Number of filters, tags/IDs in lists, and search text length.
- Maximum date range for historical queries when applicable.
- Number of joins/expands/includes supported by the API.
- Query execution timeouts, concurrent query counts, and per-user/tenant rate limits.
- Response payload size and total returned rows.

Create indexes matching common filters and sorts. Never allow clients to sort by unindexed columns if it risks full scans or massive sorts. Evaluate total counts separately; not every endpoint needs an exact `COUNT(*)` over huge datasets.

For exports, use background jobs, quotas, dedicated permissions, and streaming. Never raise `pageSize` indefinitely to support exports, as doing so can exhaust memory and connection pools.

## 12. Canonicalization, defaults, and error handling

Canonicalization provides a consistent representation before validation. For instance, sort enums may accept lowercase only; tag slugs may be trimmed and lowercased per contract. Do not blindly mutate every input via truncation or repeated decoding; transformations must be explicit and preserve intended meaning.

Apply defaults after validating parameters: if `page` is absent, use `1`; if `pageSize` is absent, use `25`; if `sort` is absent, use `createdAt DESC`. Reject malformed values rather than silently falling back to defaults, which hides client errors and creates inconsistent behavior.

Return `400 Bad Request` for wrongly typed query parameters, duplicate scalar keys, invalid enums, or conflicting filters. You may return `422 Unprocessable Content` if the API distinguishes post-parse schema errors. Never include stack traces, SQL statements, or internal schema details in responses.

Error messages should pinpoint the field and rule to fix, e.g., `pageSize must be between 1 and 100`. Never reflect raw sensitive values or unbounded strings into error messages or logs.

## 13. Generating pagination links safely

When returning `next`, `previous`, or next-page URLs, use a structured URL API instead of string concatenation:

~~~js
const APP_ORIGIN = 'https://app.example.com';

function buildPageUrl(requestPath, page, pageSize) {
  const url = new URL(requestPath, APP_ORIGIN);
  url.searchParams.set('page', String(page));
  url.searchParams.set('pageSize', String(pageSize));
  return url.pathname + url.search;
}
~~~

In production servers, use a trusted configured base origin if absolute URLs are required; never take arbitrary hosts from request headers. Preserve validated filters in generated links and never place tokens or sensitive data in query strings.

With cursor pagination, return server-generated opaque cursors without leaking internal data inside tokens. If tokens contain confidential fields, use authenticated encryption; if only tamper resistance is needed, use a signature/MAC and still verify expiry, tenant, filter, and sort binding.

## 14. Common implementation pitfalls

| Anti-pattern | Risk | Proper approach |
|---|---|---|
| Using `parseInt` without full-string validation | Accepts trailing characters or unexpected formats | Parse decimal integers strictly and check safe integer bounds |
| Unbounded `pageSize` | Massive queries/responses, resource exhaustion | Explicit defaults and maximums |
| Allowing arbitrarily large offsets | Slow queries and database load | Cap offset or use cursor/keyset pagination |
| Concatenating sort fields into SQL | SQL injection or unauthorized column access | Map enums to fixed identifiers |
| Binding `ORDER BY ?` assuming column selection | Placeholders typically represent values only | Allowlist identifiers; parameterize remaining values |
| Passing raw filter objects to an ORM | Clients can control operators or internal fields | Explicit schemas and fixed query builders |
| Ignoring repeated query keys | Proxy and application may select different values | Reject duplicate scalars; cap repeated lists |
| Reading `tenantId` from query parameters | Users can request another tenant's data | Derive tenant scope from verified principal |
| Unsigned or unbound cursors | Clients tamper with cursors or reuse across queries | Opaque tokens with integrity, expiry, and scope |
| Unrestricted `LIKE` filters | Broad wildcards cause costly queries or wrong semantics | Bound length, escape wildcards as needed, use appropriate indexes |
| Returning every queried field | Leaks internal or sensitive data | Select projection/DTO by authorization |

## 15. Testing pagination, sort, and filter handling

Tests should cover valid values, boundary cases, and ambiguous inputs:

- Omitted parameters, defaults, and empty values.
- `page=0`, negative numbers, decimals, scientific notation, huge numbers, and trailing characters.
- `pageSize=1`, max value, above max, and duplicate keys.
- Out-of-bounds offset, overflow, and expired/tampered cursors.
- Unknown sort fields, direction casing per policy, duplicate fields, and non-unique sort keys.
- Invalid filter enums, invalid dates, `from > to`, out-of-range numbers, and strings exceeding byte/character limits.
- Valid repeated tags, excessive tags, duplicates, and malformed elements.
- Unknown query keys, out-of-contract objects/arrays, and parameter parser mismatches.
- SQL injection strings in filters/search; verify values are bound and identifiers still resolve strictly via allowlists.
- Different tenants/users; verify clients cannot alter scope via query parameters.
- Large datasets, selective filters, unindexed sorts, and concurrent requests.
- Pagination links preserving validated filters without reflecting untrusted hosts.

During review, inspect both generated queries and execution APIs: SQL syntax parts must be constants or allowlist fragments; every value must be bound. Check response DTOs to verify the API returns no unauthorized fields. Monitor query duration, rows scanned, and validation error rates to spot abuse.

## 16. Implementation checklist

- [ ] Define a per-endpoint query schema: pagination, sort, filters, defaults, and unknown-key policy.
- [ ] Detect duplicate scalar parameters; permit repeated keys only on declared list fields.
- [ ] Parse integers strictly, verify safe integers, and bound `page`/`pageSize`.
- [ ] Guard against offset overflow and set a maximum offset; consider cursor/keyset for large datasets.
- [ ] Allowlist sort fields and directions; append a tie-breaker for deterministic order.
- [ ] Validate every filter by type, enum, length, byte limit, item count, and cross-field rules.
- [ ] Never pass arbitrary query objects straight into ORMs or database drivers.
- [ ] Bind all filter values; interpolate identifiers/SQL fragments only from fixed allowlists.
- [ ] Derive tenant/owner scope from server-side principals and policies, never from queries.
- [ ] Bound joins, expands, query duration, response size, concurrency, and request rates.
- [ ] Sign/verify cursors, bind them to filter/sort/tenant, and enforce expiry.
- [ ] Use structured URL APIs to generate pagination links; never derive absolute bases from untrusted `Host` headers.
- [ ] Return clear `400`/`422` errors without leaking SQL, stack traces, or sensitive data.
- [ ] Test boundaries, duplicate keys, parser mismatches, injection, tenant isolation, and query cost.

Pagination, sorting, and filtering are essential capabilities, yet they also let clients control query scope and cost. Define clear schemas, parse strictly, bound page sizes and offsets, allowlist sort identifiers, and bind every filter value. Tenant scope and access permissions must be decided by the server. When these controls are enforced consistently, APIs avoid SQL injection, overloaded queries, unstable results, and data leaks.
