# Path parameter

In a web application, a URL does more than indicate which page a user is opening. Part of the path can identify the resource or action the server needs to process. For example, in `/api/invoices/INV-2048`, the segment `INV-2048` is a path parameter identifying an invoice. Similarly, `/users/42`, `/teams/blue/projects/roadmap`, or `/files/report.pdf` can all contain client-selected values.

A **path parameter** is a variable segment of a URL path extracted by a router or application to identify a resource, resource group, or processing context. Because this value comes from the client's request, it must be treated as untrusted input. How an application parses, normalizes, looks up, and uses path parameters can create significant entry points in the web attack surface.

Managing path parameters requires multiple layers of control: accurate route matching, format validation, resource-level authorization, tenant boundary enforcement, safe path handling, and avoiding passing raw values into sensitive sinks such as database queries, filesystems, or OS commands.

## 1. URL structure and placement of path parameters

A URL can consist of scheme, host, port, path, query string, and fragment. Path parameters reside in the path portion and are typically matched by the router according to a route pattern.

Example:

~~~text
https://shop.example.com/api/orders/ORD-2048/items/3?view=summary
~~~

In this example:

- The scheme is `https`.
- The host is `shop.example.com`.
- The path is `/api/orders/ORD-2048/items/3`.
- The query parameter is `view=summary`.
- `ORD-2048` and `3` are path parameters if the route is declared accordingly.

A route might be expressed as `/api/orders/{order_id}/items/{item_id}`. The router maps the concrete request to this route and passes `order_id` and `item_id` values to the handler.

Path parameters differ from query parameters in placement and typical usage:

| Type | Example | Common usage |
|---|---|---|
| Path parameter | `/users/42` | Identify a specific resource |
| Query parameter | `/users?role=admin` | Filter, sort, or adjust query behavior |
| Header | `Accept-Language: vi` | Pass metadata or request preferences |
| Request body | JSON containing update fields | Send data to create or modify a resource |

Location does not determine trust. Whether a value sits in the path, query, header, or body, the client can alter it. A path parameter is never proof of identity or access permission.

## 2. Common types of path parameters

Path parameters can represent many types of data. Each type leads to different verification requirements:

| Value type | Route example | Controls required |
|---|---|---|
| Resource identifier | `/invoices/{invoice_id}` | ID format, permission on the exact object |
| Tenant identifier | `/tenants/{tenant_id}/users` | Membership and permissions within the tenant |
| Slug or friendly name | `/articles/{slug}` | Normalization, allowed characters, collision handling |
| Resource hierarchy | `/teams/{team_id}/projects/{project_id}` | Parent-child relationship and permissions at each level |
| API version | `/v2/customers/{id}` | Support policy and version control |
| Filename | `/downloads/{filename}` | Prevent directory traversal and restrict file types |
| Date or time range | `/reports/{year}/{month}` | Value range checks and resource limits |
| Language or locale | `/vi/products/{slug}` | List of supported values |
| Action or state | `/jobs/{id}/cancel` | Method, state, and execution permission checks |

Do not apply one generic validation rule to every parameter type. UUIDs, integers, slugs, filenames, and dates have distinct structures; define data types and bounds tailored to each route.

## 3. How path parameters create attack surface

Every path parameter is an input point. Its value can affect:

- Which route or handler is selected.
- Which record is read, modified, or deleted.
- Which tenant or workspace is accessed.
- Which file path the server opens.
- Which database queries or search operations run.
- Which internal services the application invokes.
- Cache keys and returned content.
- Compute resources required to handle the request.

For example, `/api/accounts/{account_id}/statements/{statement_id}` has two parameters. The application must verify that the account falls within the user's authorized scope and that the statement actually belongs to that account. Checking only that `statement_id` exists allows a user to swap IDs to request another statement.

Path parameters can also pass through multiple components: CDN, reverse proxy, WAF, API gateway, router, middleware, handler, and data-processing libraries. If components interpret paths differently, controls at an earlier layer may not align with how a downstream layer processes them.

## 4. Common risks associated with path parameters

### 4.1. Insecure direct object reference (IDOR / BOLA)

Insecure Direct Object Reference (IDOR) and Broken Object Level Authorization (BOLA) occur when an application lets users operate on an object merely by supplying an identifier, without adequately verifying permissions on that object.

For instance, user A logs in and views an invoice at `/api/invoices/1001`. If changing it to `/api/invoices/1002` causes the server to return user B's invoice, the API lacks object-level authorization.

Key points to remember:

- Unguessable IDs do not replace access controls.
- Successful authentication does not grant access to every object.
- UI permission checks do not protect APIs when clients call them directly.
- Relationships among object, owner, tenant, and actor must be verified server-side.
- Checks must apply to read, update, delete, download, export, and auxiliary actions.

### 4.2. Path traversal

Path traversal occurs when a path parameter is used to construct a file path without properly confining it to an allowed directory. An attacker may attempt to introduce parent-directory sequences or encoded variants into a filename to make the application access locations outside the intended area.

For example, a route `/download/{filename}` can be risky if the handler concatenates `filename` directly onto a storage directory. Paths containing `../`, encoded separators, or multiple encoding layers can bypass naive checks if processing layers disagree.

Primary defenses:

- Never treat client-supplied filenames as trusted paths.
- Prefer mapping file IDs to server-managed storage keys.
- If accepting names is unavoidable, restrict characters and format per business rules.
- Normalize paths under one consistent rule before checking.
- After resolving the final path, verify it remains inside the permitted root directory.
- Do not rely solely on stripping `../`; verify the final resolved path.
- Process accounts should have read/write permissions limited to required directories only.

### 4.3. Discrepancies in path decoding and normalization

URLs can contain percent-encoding, separators, Unicode characters, and special path segments. Reverse proxies, WAFs, routers, and frameworks may decode or normalize at different stages.

Risk arises when one layer inspects a string in one form while a downstream layer interprets it in another. For instance, a filter inspects the string before decoding while the router decodes afterward; or one component decodes twice while another decodes once.

Cases to review:

- `/` and `\` characters and platform-specific handling.
- Dots and segments representing current or parent directories.
- Percent-encoding and multi-layered encoding.
- Equivalent Unicode characters or differing normalization forms.
- Case sensitivity in routes and resource names.
- Trailing `/`, repeated separators, and empty segments.
- Framework rules for semicolons or special characters.

Applications must standardize path parsing across proxies, gateways, and backends. Do not rely on a single regex to replace framework-consistent normalization and verification.

### 4.4. Injection at parameter usage sinks

Path parameters are frequently passed to data queries, search expressions, filesystems, templates, or OS tools. Concatenating them directly into expressions or commands allows input to be interpreted as syntax rather than data.

Examples of sinks to review:

- SQL or NoSQL queries built via string concatenation.
- Search filters or regular expressions.
- Shell commands or subprocesses.
- File paths and archive entry names.
- Template engines or expression evaluators.
- Calls to downstream services built from URLs or hostnames.

Mitigations:

- Use prepared statements or parameterized query APIs.
- Select fields and operators from allowlists rather than accepting arbitrary syntax.
- Avoid passing parameters directly to shells; use dedicated library APIs.
- Limit length and character sets according to data type.
- Separate data from syntax and enforce output controls at the consuming layer.

Input validation does not replace safety at the sink. A syntactically valid value may still require parameterized APIs downstream.

### 4.5. Route confusion and wrong handler invocation

An application may declare similar routes, static and dynamic routes, or routes with differing precedence. If route matching order is ambiguous, a path parameter may cause a request to hit an unintended handler.

For example, `/admin/{section}` might compete with `/admin/users` depending on how the framework orders routes. Proxies and frameworks may also differ on trailing slashes, empty segments, or file extensions.

Recommendations:

- Declare static and dynamic routes explicitly.
- Apply data-type constraints to parameters.
- Verify route ordering and precedence.
- Reconcile gateway routes against backend routes.
- Return consistent errors for invalid routes.
- Test overlapping, nested, and lookalike routes.

### 4.6. Resource abuse and denial of service

Parameters can control the scale or cost of an operation. For example, a route accepting year, month, group ID, or report name can trigger massive queries, expensive searches, or complex expression evaluation.

Controls to consider:

- Bound parameter lengths and value ranges.
- Cap result counts, query execution times, and response sizes.
- Use bounded pagination.
- Enforce timeouts and quotas on expensive operations.
- Avoid regexes prone to catastrophic backtracking.
- Monitor error rates and expensive requests per route.

### 4.7. Cache leakage and multi-tenant handling

If a cache key is built from the path while omitting tenant, identity, or permissions, the application may serve another user's or tenant's data. Risk increases when multiple customers share an endpoint and use identical IDs or slugs.

Caching must respect data scope. Verify permissions before returning sensitive cached data, include required isolation dimensions in cache keys, and avoid storing personalized responses in shared caches without explicit policy.

## 5. Validating and normalizing path parameters

Parameter validation should occur early according to route-specific rules and data types.

### 5.1. Data type validation

Examples:

- Integer IDs must fall within supported bounds.
- UUIDs must conform to the structure used by the application.
- Slugs should contain only the designated character set.
- Locale or language codes must belong to the supported list.
- Dates must be valid per chosen format and calendar rules.
- Filenames must obey business naming and extension policies.

Do not merely check that a parameter is non-empty. Validate maximum length, character set, type, value bounds, and relationships to other resources.

### 5.2. Consistent normalization

Normalization ensures components interpret a value identically. Define clearly:

1. Which component is responsible for URL parsing.
2. When percent-decoding occurs.
3. Unicode and case-sensitivity rules.
4. Handling of separators, empty segments, and trailing `/`.
5. The canonical form passed to downstream layers.
6. How ambiguous or invalid inputs are rejected.

Avoid repeated decoding or conflicting normalization between proxies and applications. If a value cannot be interpreted unambiguously under defined rules, reject it rather than guessing intent.

### 5.3. Router constraints

Many frameworks support route constraints or parameter types. Use them to constrain values at the router level, such as UUIDs or integer IDs. However, route constraints verify only data shape; they do not prove the actor is authorized to access the resource.

### 5.4. Parameter check example

Illustrative pseudocode:

~~~text
route: GET /api/invoices/{invoice_id}

invoice_id = parse_uuid(path.invoice_id)
if invoice_id is invalid:
    return 400

invoice = repository.find(
    id = invoice_id,
    tenant_id = authenticated_context.tenant_id
)

if invoice does not exist in this tenant:
    return 404

if not authorize(user, "invoice:read", invoice):
    return 403

return invoice
~~~

This example shows ID parsing, tenant-scoped lookup, and authorization as distinct steps. Applications may choose to return 403 or 404 per anti-enumeration policy, while keeping behavior consistent and avoiding data disclosure.

## 6. Controlling permissions on path-identified resources

Path parameters usually select a specific resource. Therefore, access control must bind to the exact object rather than checking only a generic role.

For every request, the backend should determine:

- Who is the authenticated identity?
- What is the active tenant or workspace?
- Which resource does the parameter select?
- Does the resource belong to the actor's tenant or scope?
- Does the actor have permission to perform the exact action on that resource?
- Does the resource's state allow the action right now?

For instance, `invoice:read` does not necessarily grant `invoice:delete`. Permission to view a project does not automatically grant permission to view every sub-project or attached file.

For hierarchical routes like `/teams/{team_id}/projects/{project_id}`, verify that the project actually belongs to the specified team. Do not check merely that both IDs exist independently.

### 6.1. Do not use secret IDs as authorization

UUIDs, random codes, or hard-to-guess slugs reduce guessability but do not replace authorization. IDs can leak via logs, links, emails, browser history, referrers, or shared data.

### 6.2. Check auxiliary operations too

Not only primary read endpoints require permission checks. File downloads, previews, exports, counts, autocomplete, history, version endpoints, and bulk actions can all leak or mutate data.

## 7. Handling path parameters in filesystem access

Routes containing filenames or paths require extra caution because path semantics differ across operating systems, libraries, and filesystems.

Preferred design:

- Client submits a stable file ID.
- Backend looks up file metadata and actor permissions.
- Backend retrieves a server-managed storage key.
- Storage layer accesses only the configured area.
- File is returned after verifying permissions and content type.

If business logic strictly requires accepting a relative path, normalize it with an appropriate path library, resolve the final path, and verify it resides inside the permitted root directory. Checks must account for symlinks and filesystem behavior where supported.

Avoid:

- Concatenating filenames directly onto a root directory and opening.
- Relying on stripping a few special substrings.
- Allowing clients to specify drives, root folders, or absolute paths.
- Running the application under an account able to read the entire host.
- Returning error messages containing internal paths or filesystem layout.

## 8. Intermediary layers must agree on handling

Path parameters may traverse several layers before reaching the application:

~~~mermaid
flowchart LR
  client["Client / URL"] --> cdn["CDN / WAF"]
  cdn --> proxy["Reverse proxy"]
  proxy --> gateway["API gateway"]
  gateway --> router["Application router"]
  router --> middleware["Auth / validation middleware"]
  middleware --> handler["Route handler"]
  handler --> service["Business service"]
  service --> data["Database / storage / service"]
~~~

Each layer must align on:

- Path decoding and normalization rules.
- Route and separator handling.
- URL length and segment count limits.
- Handling malformed or ambiguous requests.
- Passing identity and tenant context.
- Safe logging and correlation IDs.

A WAF can block certain suspicious input patterns, yet it does not replace backend permission checks. An API gateway can verify tokens, yet it does not necessarily know which tenant owns a specific resource. Route handlers must still enforce the controls within their responsibility.

## 9. Building a path parameter inventory

To manage the attack surface, catalog routes and parameters instead of listing only hostnames or endpoints.

Fields to record:

| Field | Purpose |
|---|---|
| Route pattern | Route template, e.g., `/api/invoices/{invoice_id}` |
| HTTP method | GET, POST, PATCH, DELETE, or other method |
| Parameter name | Variable name, e.g., `invoice_id` |
| Data type | UUID, integer, slug, date, filename |
| Source | Client, token context, or nested route |
| Purpose | Selected resource or action |
| Authentication | Required authentication mechanism |
| Authorization | Required object-level permissions |
| Tenant scope | Tenant/workspace binding rules |
| Downstream use | Database, filesystem, search, or service |
| Validation | Type, length, allowlist, and normalization |
| Owner | Endpoint owning team |
| Exposure | Public, partner, internal, or admin |
| Evidence / review | Tests, documentation, and verification date |

Example inventory:

| Route | Parameter | Target | Key controls |
|---|---|---|---|
| GET /api/invoices/{invoice_id} | `invoice_id` UUID | Read invoice | Tenant scope and read permission on invoice |
| PATCH /api/users/{user_id} | `user_id` UUID | Update profile | Object edit permission and allowed fields |
| GET /files/{file_id} | `file_id` UUID | Download file | File permission and server-side storage key |
| GET /reports/{year}/{month} | `year`, `month` integer | Generate report | Value bounds, quota, and report permissions |
| POST /teams/{team_id}/projects/{project_id}/archive | Two IDs | Archive project | Team-project relationship, role, and state |

The inventory must cover legacy routes, newer versioned routes, internal endpoints, and admin-only routes. Unused routes should be verified before removal.

## 10. Controlled testing of path parameters

Testing must use approved environments and accounts. Use test data that clearly distinguishes owners and tenants to verify outcomes.

### 10.1. Basic test matrix

| Test group | Scenario | Expected outcome |
|---|---|---|
| Data type | Malformed ID | Rejected with controlled response |
| Length | Value exceeding limit | Rejected prior to expensive processing |
| Boundary values | Negative numbers, oversized integers, invalid dates | Rejected or handled per business rules |
| Object | ID belonging to another user | Neither disclosed nor accessible |
| Tenant | ID belonging to another tenant | Rejected per policy |
| Hierarchy | Project does not belong to team in path | Rejected |
| Method | Method unsupported by route | Appropriate method error returned |
| Normalization | Unusual separators or encodings | Consistent behavior, ambiguous input rejected |
| Files | Unpermitted filename or file ID | No access outside storage area |
| Resources | Parameter triggering large query | Result count, execution time, and quota bounded |
| Cache | Two tenants using same route and ID | No cross-tenant data leakage |
| Errors | Non-existent resource | No internal paths or details disclosed |

### 10.2. Testing object-level permissions

Prepare two test users and two test tenants. Create distinct resources for each user, then verify:

1. User A accesses resource A with appropriate permissions.
2. User A replaces the path parameter with resource B's ID.
3. User A tests different actions such as read, edit, delete, and export.
4. Multi-tenant users switch contexts and re-verify permissions.
5. Users whose membership was revoked test remaining sessions or tokens per policy.
6. Auxiliary endpoints using the same ID are also tested.

Record actor, tenant, route, method, masked parameter where needed, test object, expected outcome, and actual outcome.

### 10.3. Testing normalization and routing

Test equivalent or ambiguous representations in an approved environment. Compare how CDN, WAF, proxy, and framework handle them. Verify that a single request is not evaluated under one route yet executed under another.

For file-access routes, use test datasets in an isolated directory to confirm files outside the permitted area cannot be read. Do not test against out-of-scope data or filesystems.

### 10.4. Regression testing

Whenever changing routers, frameworks, reverse proxies, WAFs, or normalization rules, re-run the path parameter test suite. Updates can alter decoding, route matching, or separator handling.

## 11. Monitoring and logging

Logs support detecting resource enumeration and investigating incidents. Record:

- Route pattern and HTTP method.
- Authentication and authorization outcomes.
- Safe error code or denial reason.
- Actor, tenant context, and correlation ID.
- Resource type or masked ID per policy.
- Timestamp, request source, and related request volume.

Avoid logging tokens, cookies, secrets, sensitive data contents, or full paths containing personal data unless necessary. Paths can contain emails, customer IDs, or identifying info; enforce masking rules and log access controls.

Signals to watch:

- One user probing numerous resource IDs sequentially.
- Elevated denials due to tenant mismatch or object ownership.
- High rates of malformed parameters.
- Elevated requests targeting admin routes or file download endpoints.
- Unusual access patterns to sensitive resources.
- Requests with abnormal encoding or normalization patterns.

A single denied access is not necessarily an attack. Correlate multiple events, user context, and baseline behavior to reduce false positives.

## 12. Secure design principles

When designing new endpoints or reviewing existing routes, apply these principles:

1. Treat every client-supplied path parameter as untrusted data.
2. Define type, length, value range, and character set for each parameter.
3. Use explicit route constraints and avoid ambiguous routes.
4. Normalize paths consistently across proxy, gateway, and application.
5. Authenticate identity before processing protected actions.
6. Enforce backend permissions on the exact object, tenant, and action.
7. Never use hard-to-guess IDs as an authorization mechanism.
8. Use parameterized queries and safe library APIs at consuming sinks.
9. Use server-managed file IDs and storage keys instead of trusting client paths.
10. Bound execution time, size, result counts, and compute resources.
11. Log enough for investigation without storing secrets and sensitive data.
12. Re-test when changing routes, proxies, frameworks, or access policies.

## 13. Endpoint review checklist

Before releasing an endpoint to production, check:

- [ ] Route pattern and HTTP methods are explicitly defined.
- [ ] Each path parameter has a concrete data type and bounds.
- [ ] Values are parsed and normalized consistently.
- [ ] Static and dynamic routes do not conflict unexpectedly.
- [ ] The backend authenticates identity and checks object-level permissions.
- [ ] Parent-child resource and tenant relationships are verified.
- [ ] Parameters are not concatenated directly into SQL, shells, or unsafe expressions.
- [ ] File access uses server-managed storage keys or containment verification.
- [ ] Cache keys and returned data are isolated by permission/tenant where required.
- [ ] Size, time, pagination, and quota limits are enforced.
- [ ] Logs contain no tokens, secrets, or unnecessary sensitive details.
- [ ] Cross-object, cross-tenant, and regression tests exist.
- [ ] Owner and verification evidence are updated in the inventory.

## 14. Practical example: reviewing an invoice download route

Suppose an application exposes `GET /api/invoices/{invoice_id}`. The goal is to let users view invoices belonging to their tenant.

Review workflow:

1. Identify route, method, ID type, and permitted user groups.
2. Verify authentication middleware provides trusted identity and tenant context.
3. Check that the handler parses the ID per defined type.
4. Check that the query looks up invoices solely within the active tenant context.
5. Verify read permissions on the invoice and returned fields.
6. Check that PDF download, preview, export, and history endpoints enforce the same policy.
7. Verify caching does not serve another tenant's response.
8. Test across two tenants and multiple roles.
9. Inspect logs to ensure access and denial events are safely recorded.
10. Record findings, owner, evidence, and next review date.

If the API is found to verify only that the user is logged in without checking invoice permissions, fix the backend control, add regression tests, and audit other endpoints following the same access pattern.

## 15. Common mistakes

- **Trusting path parameters:** assuming client-sent IDs or slugs are valid and authorized.
- **Checking login only:** omitting object-level permissions or tenant relationships.
- **Relying on unguessable IDs:** treating UUIDs or random tokens as authorization.
- **Validating strings before normalization:** missing alternative interpretations by proxies or frameworks.
- **Concatenating parameters into file paths:** creating path traversal and out-of-directory access risks.
- **Using overly broad dynamic routes:** routing requests to unintended handlers.
- **Overlooking auxiliary endpoints:** protecting the primary read route while forgetting preview, export, download, or bulk actions.
- **Unscoped caching:** serving data across users or tenants.
- **Omitting resource bounds:** letting parameters trigger excessively expensive queries or processing.
- **Logging full URLs:** inadvertently capturing personal data or sensitive identifiers.
- **Skipping tests after infrastructure changes:** new proxies or frameworks can alter path handling.

## 16. Self-check

1. How do path parameters differ from query parameters in placement and router usage?
2. Why is validating ID format insufficient to prevent IDOR or BOLA?
3. How can path traversal occur when a parameter is used to open files?
4. Why must proxies, WAFs, and backends agree on path decoding and normalization?
5. For nested routes, which resource relationships must be verified?
6. Which auxiliary endpoints should be tested alongside the primary route?

Path parameters are critical entry points because they often determine which resource and action an application executes. When routes are clearly defined, data is normalized consistently, permissions are checked on the exact object, and every consuming component handles values safely, organizations can reduce risks of cross-data access, path traversal, and routing mismatches.
