# Query input

Query input is data sent by a client to select, filter, search, sort, paginate, or identify resources in a request. This data commonly appears in URL query strings, but can also reside in path parameters, request bodies, headers, cookies, or messages forwarded between services. Because inputs may be client-controlled, every value must be parsed, validated, and used in its proper context before affecting data or system behavior.

A parameter like `id` can select a record; `sort` can select a sort column; `redirect` can decide where a browser navigates; `url` can trigger the backend to call a network address; `filter` can become a database query condition. If an application concatenates these values directly into SQL statements, NoSQL expressions, OS commands, file paths, or templates, input data can alter the structure of the operation instead of merely supplying values.

Reviewing query input requires examining data sources, parsing behavior, normalization rules, type and domain checks, consumption points, trust boundaries, and responses when data is invalid. This lesson focuses on inventorying inputs, designing schemas and validation, preventing injection and parameter pollution, handling encoding consistently, safe testing, and tracking changes to the input surface.

## 1. Query input in the attack surface

In HTTP, the query string typically follows `?` in the URL and contains name-value pairs. For example:

~~~http
GET /api/orders?status=pending&page=2&limit=25 HTTP/1.1
Host: app.example.org
Accept: application/json
~~~

In this example, `status`, `page`, and `limit` are client-supplied inputs. The server must decide which parameter names are supported, what type each has, what valid values look like, and which queries they are permitted to influence.

Not all inputs are query strings. The input surface can include:

| Source | Example | Risks to consider |
|---|---|---|
| Query string | `?id=42&sort=createdAt` | SQL/NoSQL injection, duplicate params, data leakage via URL |
| Path parameter | `/users/{id}` | Out-of-scope object access, path confusion |
| Request body | JSON, form, XML | Mass assignment, parser ambiguity, injection |
| Header | `X-Tenant-ID`, `X-Filter` | Context spoofing, divergent parsers |
| Cookie | Session state, preferences | Session tampering, untrusted data |
| File metadata | File name, content type | Path traversal, parser abuse |
| Message / event | Queue payload, webhook | Untrusted data processed asynchronously |
| Search expression | Filter, query language | Overly broad expressions, injection, or resource consumption |

An input can pass through many components: CDN, WAF, reverse proxy, API gateway, framework, middleware, service, and database. If layers interpret the same string differently, an application may validate one value yet act upon another.

## 2. Inventorying inputs

Start by listing every external data ingestion point and every parameter that influences business or technical decisions.

### 2.1. Collection sources

Combine authoritative sources:

- OpenAPI or API specifications.
- Routes, controllers, resolvers, and DTOs in source code.
- API gateway, ingress, and reverse proxy configurations.
- Forms, searches, filters, and URLs in the frontend.
- GraphQL schemas and resolvers.
- Webhooks, queue consumers, and scheduled jobs.
- Request logs with sensitive data masked.
- Partner integration documentation.
- Existing test cases and contract tests.

API documentation can omit legacy endpoints or implicitly supported parameters. Reconcile specifications against actual routes and where parameters are read in code.

### 2.2. Information fields for each parameter

| Field | Purpose |
|---|---|
| Input ID | Parameter identifier |
| Endpoint / operation | API or function receiving the data |
| Name and source | Parameter name and transmission location |
| Data type | String, integer, boolean, enum, array, object |
| Cardinality | Single-valued or multi-valued |
| Required / optional | Whether mandatory |
| Default | Default value when omitted |
| Allowed domain | Value domain, range, or enum |
| Max size | Length, element count, or size |
| Normalization | Decoding and normalization rules |
| Consumer | Component consuming the data |
| Security impact | Whether it affects queries, permissions, URLs, files, or commands |
| Owner | Accountable team |
| Evidence | Schema, code path, tests, and verification timestamp |

Never record real tokens, passwords, or personal data in the inventory. If a parameter can hold sensitive data, record only name, type, rules, and synthetic examples.

### 2.3. Impact classification

Parameters can be grouped into categories:

- **Presentation:** language, theme, display formatting.
- **Selection:** ID, status, category, date range.
- **Query control:** filter, search, sort, page, limit.
- **Routing:** redirect, return URL, callback.
- **Network target:** URL, hostname, IP, port.
- **File selection:** filename, path, object key.
- **Identity context:** tenant, account, user, organization.
- **Security control:** role, permission, `includeHidden`, `debug`.
- **Expression:** query language, filter expression, template, or rule.

Groups controlling queries, routing, networks, files, identity, and permissions require close scrutiny because they can alter data scope or system actions.

## 3. Trust boundaries and processing flow

Client data must always be treated as untrusted, even when the UI offers only a dropdown or date picker. Callers can craft requests directly and supply values absent from the UI.

~~~mermaid
flowchart LR
    C[Client input] --> E[CDN / WAF]
    E --> G[API gateway]
    G --> P[Parser]
    P --> V[Schema and validation]
    V --> A[Authorization and business rules]
    A --> Q[Safe query or operation]
    Q --> D[(Database / service)]
    P --> L[Sanitized security log]
    V --> L
    A --> L
~~~

At each stage, answer:

1. Where is the data parsed?
2. How many times is it decoded or normalized?
3. Which schema defines types and value counts?
4. Does validation run before or after authorization?
5. Which queries, paths, or network targets can the parameter influence?
6. Do downstream components re-parse the data?
7. How are validation failures handled consistently?
8. Do logs record raw or sensitive data?

Frontend validation improves user experience only. Security rules must be enforced server-side and at every service receiving data directly.

## 4. Parsing, decoding, and canonicalization

A string can have multiple equivalent or near-equivalent representations due to percent-encoding, Unicode, separators, whitespace, and framework rules. If WAF, gateway, and application normalize differently, a value can pass an upstream check yet mean something else downstream.

### 4.1. Handling rules

- Choose one standard parser per format.
- Explicitly define whether query strings permit repeated parameters.
- Decode per protocol rules and the exact required number of times.
- Never re-decode already decoded data.
- Normalize Unicode when business logic requires string comparison.
- Preserve case sensitivity if the target system is case-sensitive.
- Define how `+`, `%20`, `&`, and `=` are handled.
- Reject malformed encoding or invalid characters.
- Never auto-fix ambiguous data and continue using it for security decisions.

### 4.2. Raw value vs. canonical value

In some systems, it may be necessary to keep metadata about the original value for investigation alongside a parsed value for processing. Keep the two strictly separate:

- `raw_input`: string received in the request, used solely under evidence preservation policy.
- `parsed_value`: value produced by the standard parser.
- `validated_value`: value that passed schema and business validation.

Never revert to `raw_input` after making decisions based on `validated_value`. Never create a canonical value by arbitrarily stripping characters that could alter the data's meaning.

### 4.3. Percent-encoding and Unicode

A character can appear literally or percent-encoded in a URL. Some Unicode characters have multiple representations. Specify the parser and normalization rules before performing comparisons or allowlist checks.

For account names, hostnames, identifiers, and paths, apply canonicalization rules matching the standards of each data type. Do not apply the same transformation to every string.

## 5. Schema and validation design

Validation confirms input adheres to the contract supported by the application. A solid schema defines types, value domains, cardinality, size bounds, and cross-field relationships.

### 5.1. Validation layers

| Layer | Check | Example |
|---|---|---|
| Presence | Is it required? | `page` must exist or use default |
| Type | Correct data type? | `limit` is an integer |
| Syntax | Correct format? | UUID, ISO 8601 date, email |
| Range | Within allowed bounds? | `limit` from 1 to 100 |
| Length | Too long? | `q` max 200 characters |
| Cardinality | How many values? | `sort` may appear only once |
| Enum / allowlist | Within allowed set? | `status` is `pending`, `paid`, or `cancelled` |
| Relationship | Are fields consistent? | `startDate` is not after `endDate` |
| Business rule | Valid per business state? | Cancel order only before shipment |

Validation must execute server-side. Schema validation libraries or framework binding can help, provided you understand parser behavior and how undeclared fields are handled.

### 5.2. Allowlist over denylist

Prefer defining valid values:

- Enums for statuses.
- Bounded integers for `page` and `limit`.
- UUIDs or identifiers matching exact formats.
- Hostnames from configured lists.
- Sort keys mapped to permitted column names.
- Languages or locales within supported sets.

Denylists routinely miss encoding variants, syntax forms, or contexts. Removing a few dangerous characters does not guarantee the remaining data is safe across every sink.

### 5.3. Validation does not replace authorization

A `tenantId` in valid UUID format can still belong to another tenant. A valid `orderId` can still belong to someone else. After validation, the server must verify the principal holds permission for that specific resource and action.

## 6. Repeated parameters and HTTP Parameter Pollution

HTTP Parameter Pollution (HPP) occurs when the same parameter name appears multiple times and different components handle it differently. For example:

~~~http
GET /search?role=user&role=admin HTTP/1.1
Host: app.example.org
~~~

One parser might take the first value, another the last value, a framework might build an array, and middleware might join them into a string. If the gateway inspects one value while the application uses another, security decisions can diverge.

Determine for each parameter:

- Can it appear multiple times?
- If so, is ordering significant?
- Does the parser return a scalar or an array?
- Do the gateway and application follow the same rule?
- Are repeated parameters rejected at the edge?
- Are parameters ever merged across query and body?

For sensitive parameters such as `role`, `tenant`, `redirect`, `sort`, or `limit`, reject duplicates when business logic expects a single value. If a parameter is legitimately a list, define an explicit array schema and cap element count.

Never assume every framework handles duplicate parameters identically. Test end-to-end from edge to application.

## 7. SQL injection and data queries

SQL injection can happen when input data is concatenated directly into SQL statements, altering query structure.

### 7.1. Use parameterized queries

Unsafe illustration:

~~~text
sql = "SELECT * FROM users WHERE email = '" + input + "'"
~~~

A safer approach binds values via parameters:

~~~sql
SELECT id, display_name
FROM users
WHERE email = :email
~~~

The application passes the `email` value separately via the driver or ORM parameter-binding API. The database treats the value as data rather than SQL syntax.

### 7.2. Dynamic identifiers

Parameter binding typically applies to values, not table names, column names, or SQL keywords. If users choose a sort field, map from an enum to predefined identifiers:

~~~text
allowedSort = {
  "created": "created_at",
  "name": "display_name"
}

column = allowedSort.get(request.sort)
if column is absent:
    reject request

query = buildQueryUsingTrustedIdentifier(column)
~~~

Never concatenate client-supplied `sort` or `order` directly into SQL. For `ASC`/`DESC`, use an enum or validated boolean choice.

### 7.3. Search and wildcards

Search parameters may contain wildcards such as `%` or `_`. If business logic requires literal matching, escape wildcards per database rules. Also limit length, result counts, timeouts, and query complexity.

## 8. NoSQL, search engines, and query languages

NoSQL databases and search engines also use structured expressions. If an application passes incoming JSON directly as a query object, clients can inject unexpected operators or structures.

Risks:

- Receiving an object instead of a scalar when the schema expects only a string.
- Allowing client-sent operators instead of data values.
- Using raw JSON filters directly as database conditions.
- Failing to limit query depth or element counts.
- Allowing expensive wildcards or regular expressions.
- Using arbitrary field names as query paths.

Controls:

- Define schemas for every filter.
- Allow only allowlisted fields and operators.
- Translate client data into server-constructed query objects.
- Bound depth, condition counts, element counts, and execution time.
- Reject operators or control fields outside the contract.
- Enforce authorization per record and tenant.
- Apply timeouts, quotas, and bounded pagination.

For search engines, control query syntax, analyzers, wildcards, regexes, aggregations, and index permissions. A syntactically valid query can still generate heavy load or return out-of-scope data.

## 9. Command injection and OS arguments

Command injection risk occurs when an application passes input into shell commands or OS programs in ways that can alter command structure.

Prefer avoiding shells when dedicated libraries or APIs exist. When spawning a process is necessary:

- Use APIs passing the executable and each argument separately rather than concatenating a command string.
- Never let clients choose the executable or program path.
- Use allowlists for arguments and constrain data types.
- Run with least-privilege user and OS permissions.
- Restrict environment variables, working directory, file, and network access.
- Enforce timeouts and output limits.
- Never feed input data into shell expansion or scripts.
- Log metadata without logging secrets.

Shell escaping is not a universal solution because syntax varies across shells, operating systems, and process APIs. The best design avoids interpreting data as command syntax.

## 10. LDAP, templates, and other expression contexts

Inputs may enter LDAP filters, template engines, expression languages, regular expressions, or rule engines. Each context has its own syntax and escaping rules.

### 10.1. LDAP

Use filter-building APIs and standard LDAP escaping per value type. Never concatenate input strings directly into filters. Restrict base DN, searchable attributes, and result scope; enforce directory access permissions.

### 10.2. Templates

Never treat user data as a template. Use fixed application-controlled templates, pass data through variables, and enable auto-escaping suited to HTML, attribute, JavaScript, or URL context.

### 10.3. Regular expressions

If users provide patterns, cap length and complexity, and use engines with timeouts or resource limits where supported. Avoid expressions prone to catastrophic backtracking. If literal substring matching suffices, escape via the regex engine API or use plain string search.

### 10.4. Expression and rule engines

Never evaluate arbitrary client expressions with application privileges. Define a narrow DSL, safe parser, operator allowlist, depth limits, and permitted function set.

## 11. SSRF and URL inputs

URL parameters can cause the backend to connect to client-chosen addresses. This is a common surface for Server-Side Request Forgery (SSRF), particularly in URL import, link preview, webhook testing, or image fetching features.

Do not rely solely on URL regex checks. Apply:

- Allow only necessary schemes, typically HTTPS.
- Use a hostname or destination allowlist per business logic.
- Parse URLs using standard libraries and inspect every component.
- Verify DNS resolution and destination IP addresses per policy.
- Block loopback, link-local, private networks, and metadata endpoints when disallowed.
- Handle DNS rebinding and destination changes across redirects.
- Disable redirects or re-verify every hop.
- Cap ports, response sizes, timeouts, and redirect counts.
- Enforce egress firewalls or controlled proxies.
- Never send internal credentials to client-chosen destinations.

If business logic needs to fetch external resources, use an isolated proxy fetcher restricting domains, content types, sizes, timeouts, and protocols. Never allow URLs to become arbitrary paths into internal networks.

## 12. Open redirects and callback URLs

`redirect`, `returnUrl`, or `next` parameters can control where browsers navigate after login or an action. Accepting arbitrary URLs turns the application into an intermediary redirecting to phishing sites or leaking data in certain flows.

Controls:

- Prefer relative in-app routes over absolute URLs.
- Use an allowlist of origins or registered callback URIs.
- Parse URLs with standard libraries; never match via naive string prefixes.
- Verify scheme, hostname, port, and path.
- Normalize before comparing and re-check after redirects if any.
- Avoid broad domain wildcards unless necessary.
- For OAuth, enforce exact redirect URI matching per client configuration.
- Avoid placing tokens or verification codes inside redirect URLs.

A URL starting with a valid domain can still hide a different hostname after `@` or encoding variants. Use standard parsers and compare the actual parsed hostname component.

## 13. Paths, filenames, and file selection

`file`, `path`, `name`, or object key parameters can cause path traversal if used to access the filesystem directly.

Controls:

- Prefer accepting object IDs or logical keys, then map server-side to file locations.
- Never concatenate client-supplied paths onto root directories.
- Normalize paths using platform filesystem APIs.
- Verify canonical paths remain inside permitted directories.
- Handle separators, symlinks, and case sensitivity per operating system.
- Do not rely on simple `../` removal.
- Restrict extensions, MIME types, sizes, and file contents per requirements.
- Separate upload directories from execution directories.
- Use server-generated file names when storing.
- Enforce authorization on objects and downloads.

Never let users pick arbitrary system paths. For object storage, check bucket, prefix, tenant, and object permissions rather than validating only key strings.

## 14. JSON input, mass assignment, and prototype pollution

JSON can carry nested objects, arrays, and client-chosen properties. If the server maps the entire JSON payload onto internal models, disallowed fields can be modified.

For example, a profile update API needs only `displayName` and `phone`, yet the client adds `role`, `tenantId`, or `isAdmin`. Type validation is insufficient; input DTOs or field allowlists are required.

Controls:

- Define schemas for objects and nested objects.
- Reject or ignore out-of-contract fields per explicit policy.
- Use separate DTOs for requests vs. internal entities.
- Never bind JSON directly onto models carrying permission or status properties.
- Check permissions per property.
- Limit depth, element count, and JSON size.
- Handle duplicate keys using parsers with deterministic rules.
- Keep parsers and libraries patched to handle prototype-related keys safely.
- Never merge untrusted objects into shared configuration or prototype objects.

Prototype pollution primarily affects JavaScript environments and libraries when untrusted objects are merged or manipulated unsafely. Audit dependencies and use safe data structures; never assume every JSON parser behaves identically.

## 15. GraphQL and query complexity

GraphQL lets clients select fields, nested relations, aliases, and fragments. A query can be schema-valid yet overly deep or broad, generating heavy load or exposing out-of-scope data if resolvers lack authorization.

Requirements:

- Authenticate and authorize at resolvers or service layers.
- Enforce permissions per object and sensitive field.
- Cap query depth, complexity, and alias count.
- Cap pagination and batch sizes.
- Use operation allowlists or persisted queries when appropriate.
- Protect introspection per environment policy.
- Enforce timeouts and resource limits.
- Partition caches by principal and tenant.
- Monitor anomalous queries and expensive resolvers.

Do not underestimate inventories simply because GraphQL exposes a single endpoint. Inventory queries, mutations, fields, and resolvers as operations capable of affecting data.

## 16. Pagination, filtering, sorting, and searching

Query parameters often control data volume. They can cause data leakage or resource exhaustion without limits.

### 16.1. Pagination

- Cap maximum `limit` or page size.
- Validate `page`, `offset`, or cursor.
- Disallow negative numbers or integer overflows.
- Prefer cursor pagination for large datasets when appropriate.
- Enforce permissions across the entire result set.
- Ensure cursors cannot access another tenant or filter.
- Cap query duration and total exported records.

### 16.2. Filtering

- Define supported fields and operators.
- Validate data types for each field.
- Never pass arbitrary JSON filters directly into database queries.
- Cap condition count and nesting depth.
- Apply tenant and authorization filters server-side.
- Define handling for null, empty, and duplicate values.

### 16.3. Sorting

- Use a field-name allowlist.
- Allow only `ASC` or `DESC` per enum.
- Never concatenate client column names directly into SQL.
- Specify deterministic tie-breakers so pagination neither drops nor duplicates records.
- Restrict sorting on expensive fields when unnecessary.

### 16.4. Searching

- Limit search length and token count.
- Limit wildcards, regexes, and operators.
- Enforce timeouts and quotas.
- Enforce permissions on results, snippets, and suggestions.
- Ensure autocomplete does not leak data from other tenants.

## 17. Validation errors and responses

Responses to invalid input must be consistent and avoid disclosing internal details. Return `400` for syntax/schema errors and `422` for syntactically valid but semantically invalid data, depending on the API contract.

Principles:

- Use consistent error codes and response structures.
- State field names and rules sufficiently to help clients fix requests.
- Never return stack traces, SQL statements, filesystem paths, or internal config.
- Never return details exposing out-of-scope objects or tenants.
- Never silently coerce invalid input into another action.
- Log reason codes and request IDs server-side.
- Never log raw payloads holding secrets or personal data.
- Never reflect raw dangerous values in HTML without encoding.

Validation failures should fail closed: never proceed with partial actions unless an explicit atomic or partial-success policy exists.

## 18. Logging and monitoring query input

Logs help detect abuse patterns and aid investigation, yet should not retain every input value.

Useful signals:

- Undeclared or repeated parameters.
- Values exceeding size or cardinality bounds.
- Data types failing schema checks.
- Invalid encodings or parser errors.
- High-complexity search requests.
- Sort, filter, or operator values outside allowlists.
- Destination URLs outside allowlists.
- Path or file parameters showing traversal patterns.
- Spikes in validation failure rates.
- A principal querying abnormally many objects or tenants.

Log fields may include:

| Field | Recording approach |
|---|---|
| Request ID | Correlation identifier |
| Endpoint / operation | Route or operation |
| Input name | Parameter name |
| Input source | Query, path, body, header, or message |
| Validation rule | Violated rule |
| Error code | Standardized error code |
| Principal / tenant | Verified identity, per policy |
| Timestamp | Event time |
| Outcome | Reject, allow, or rate-limited |

Mask or strip sensitive values. Never log tokens, passwords, reset codes, or unnecessary personal data. When investigation requires samples, use sanitized samples or purpose-built fingerprints.

## 19. Input review and testing workflow

### Step 1: Define scope

Record hostnames, APIs, versions, environments, test principals, request sources, and constraints. Test only endpoints and data within the approved scope.

### Step 2: Build inventory

List query, path, body, header, and message inputs. Link each parameter to its schema, consumer, owner, and security impact.

### Step 3: Trace usage flows

Identify where data flows into database queries, search engines, commands, file paths, URL fetchers, redirects, templates, or policies. Identify where data might be re-interpreted.

### Step 4: Compare parsers and validation

Compare rules at CDN/WAF, gateway, framework, and service. Check decoding, duplicate parameters, Unicode, content types, nested JSON, and size limits.

### Step 5: Positive and negative testing

Use synthetic data to verify:

- Valid values process correctly.
- Wrong types, out-of-range values, or unknown fields are rejected.
- Repeated parameters follow the contract.
- Sort/filter accept only permitted fields and operators.
- Inputs cannot alter query structure.
- URLs and redirects are bounded by allowlists.
- File selection cannot escape permitted zones.
- Tenant and authorization checks run after validation.
- Query complexity limits and rate limits operate properly.

### Step 6: Record results

Each finding must include endpoint, parameter, source, consuming component, safe reproduction steps, impact, owner, and recommendations. Mask sensitive data and retain request IDs for log correlation.

### Safety boundaries

- Never use real customer data to test injection.
- Never run data-modifying or command-executing payloads in production.
- Never test SSRF against real metadata services or live internal networks.
- Never upload or read out-of-scope files.
- Never send heavy-load requests or unbounded queries.
- Use staging, test tenants, and synthetic data for deep testing.
- Halt immediately upon encountering out-of-scope data or unexpected behavior.

## 20. Example: order search API

An API provides order search by status, date, and sorting:

~~~http
GET /api/orders?status=paid&from=2026-01-01&to=2026-01-31&sort=created&page=1&limit=25
~~~

Secure design:

1. Parser accepts only declared parameters.
2. `status` is checked against an enum.
3. `from` and `to` are parsed as dates and checked for valid relationship.
4. `sort` maps via an allowlist to supported columns.
5. `page` is a positive integer; `limit` sits within allowed range.
6. Repeated parameters are rejected because the contract allows single values only.
7. Server derives tenant from the authenticated principal.
8. Query uses parameter binding for values and a server-generated tenant filter.
9. Response returns only fields the principal is authorized to read.
10. Logs record request ID, filter names, validation outcome, and processing time without sensitive data.

Diagram:

~~~mermaid
flowchart TD
    R[Request query parameters] --> P[Parse once]
    P --> S[Validate schema, type and range]
    S -->|Invalid| E[Reject with safe error]
    S -->|Valid| I[Resolve authenticated identity]
    I --> Z[Authorize tenant and resource scope]
    Z -->|Denied| D[Safe denial]
    Z -->|Allowed| Q[Build parameterized query]
    Q --> DB[(Orders database)]
    DB --> F[Filter allowed response fields]
    F --> O[Return response]
    S --> L[Sanitized validation event]
    Z --> L
~~~

If the client sends an unsupported `sort` or multiple `tenantId` values, the API rejects the request rather than silently choosing one value. Tenant is derived from the authenticated identity and server-side policy, never taken from client-set parameters.

## 21. Query input review checklist

- [ ] Query, path, body, header, cookie, and message inputs are inventoried.
- [ ] Every parameter has type, cardinality, required/default, and bounds.
- [ ] Parsers and decoding rules are explicitly defined.
- [ ] No unintended repeated decoding or normalization occurs.
- [ ] Sensitive parameters have explicit duplicate-handling rules.
- [ ] Server-side validation uses schemas and allowlists.
- [ ] Validation is separated from authorization and business rules.
- [ ] SQL uses parameterized queries.
- [ ] Dynamic identifiers are mapped via allowlists.
- [ ] NoSQL/search queries are built from schemas and permitted operators.
- [ ] Input is never concatenated directly into shell commands.
- [ ] LDAP, templates, and regexes use context-appropriate escaping or APIs.
- [ ] URL fetches and redirects are bounded by allowlists.
- [ ] File selection prevents arbitrary path access.
- [ ] JSON input defends against mass assignment and unsafe object merges.
- [ ] GraphQL enforces authorization and complexity limits.
- [ ] Pagination, filtering, sorting, and search enforce quotas and timeouts.
- [ ] Error responses do not leak stack traces or internal data.
- [ ] Logs redact sensitive data and include request IDs.
- [ ] Positive/negative tests exist within approved scope.
- [ ] Schema or endpoint changes trigger re-review.

## 22. Common mistakes

**Validating only on the frontend.** Clients can send requests directly. All security rules must be enforced server-side.

**Using character denylists.** Encoding and syntax variants bypass them. Define schemas and allowlists per context.

**Concatenating input into SQL.** Data can alter query structure. Use parameter binding and allowlists for dynamic identifiers.

**Assuming repeated parameters have uniform handling.** Gateways and frameworks may select different values. Define cardinality and reject ambiguity.

**Decoding multiple times.** One layer may inspect a different representation than the consumer uses. Choose standard parsers and decode strictly per protocol rules.

**Using regexes to validate URLs or paths.** Complex syntax and canonicalization edge cases are easily missed. Use standard parsers, allowlists, and network or filesystem controls.

**Letting clients send arbitrary JSON filters.** Unexpected operators and fields can alter queries. Translate input into server-built query objects.

**Checking only ID format.** A valid UUID does not prove the caller has permission on the object. Enforce authorization and tenant boundaries.

**Omitting query complexity limits.** Valid searches or filters can still cause heavy load. Enforce timeouts, quotas, depth, and page sizes.

**Logging entire requests.** Queries can carry tokens or personal data. Use allowlists and redaction.

**Treating successful validation as safe across all contexts.** A string valid for HTML may be unsafe for SQL, shell, or URLs. Use APIs and encoding matched to each sink.

## 23. Expected deliverables

A query input review activity should produce:

1. **Input inventory:** endpoints, parameters, sources, types, cardinality, limits, and owners.
2. **Schemas and validation rules:** required flags, enums, ranges, lengths, normalization, and errors.
3. **Data-flow map:** where input is parsed, validated, authorized, and consumed.
4. **Parser consistency record:** decoding, duplicate parameters, Unicode, and canonicalization across layers.
5. **Injection review:** database, search, command, LDAP, template, URL, and file path.
6. **Authorization mapping:** how object- or tenant-selecting parameters are checked against principals.
7. **Resource limit policy:** sizes, element counts, pagination, complexity, timeouts, and quotas.
8. **Test evidence:** positive/negative cases, environment, test principals, and outcomes.
9. **Monitoring plan:** validation failures, parser errors, input anomalies, and query abuse.
10. **Exception register:** legacy endpoints, parser discrepancies, unschemaed inputs, and remediation plans.

Deliverables must connect parameters to endpoints, parsers, consumers, and the decisions they affect. Whenever an API adds a filter, sort key, callback URL, or file selector, teams can determine how data is parsed, what limits apply, which resources it can touch, and which policies must be verified.

Query input is the starting point for many attack paths because it connects untrusted data to internal logic and resources. When systems parse consistently, validate against schemas, enforce authorization separately, use context-safe APIs, and cap resources, organizations reduce injection, parser confusion, out-of-scope access, and query abuse.
