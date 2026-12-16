# Testing Permissions, Sensitive Data, and Untrusted Inputs

A feature may return accurate business results and still violate non-functional requirements if users can view resources outside their permissions, responses leak sensitive data, or user inputs cause the system to execute unintended actions. These defects rarely surface on happy paths. They require tests deliberately constructed with identities, permissions, data boundaries, and targeted inputs.

Security test design must answer three questions: **who is allowed to perform what action on which resource in what context; which data may be exposed at each boundary; and how the system handles untrusted inputs**. Expected results must cover both responses and side effects: what data is read, created, modified, or deleted; which fields are returned; what logs are written; and which actions must be denied.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson turns requirements on access control, data protection, and input handling into test cases with preconditions, requests, expected statuses/bodies, data states, forbidden side effects, and traceability evidence. Examples are illustrative; actual permissions, data classifications, and retention policies must follow requirements approved by system owners.

## 1. Turning Non-Functional Requirements into Test Criteria

Security requirements are often written broadly, such as:
- Users can view only data belonging to their own tenant.
- Support staff must not view full payment details.
- Expired tokens must not be accepted for API access.
- User-supplied content must not execute as commands.
- Secrets must not appear in logs.
- Uploaded files must meet published type, size, and scanning policies.

These statements must be converted into verifiable conditions. A solid requirement specifies actor, action, resource, context, sensitive data, denial conditions, and evidence to collect.

### 1.1. Requirement Decomposition Template

| Component | Question | Example |
|---|---|---|
| Actor | Who performs it? | Customer, support agent, admin |
| Action | What operation? | Read, create, update, delete, export |
| Resource | Which object? | Order, profile, payment, file |
| Scope | Which data boundary? | Tenant, owner, project |
| Context | What conditions affect access? | Status, time, device, approval |
| Data classification | How sensitive is the data? | Public, internal, confidential, restricted |
| Expected allow | When must it be permitted? | Owner reads own order |
| Expected deny | When must it be rejected? | User from another tenant reads order |
| Observable result | Where is it observed? | HTTP response, DB, audit, events |
| Traceability | Linked to which requirement? | Requirement ID, policy ID |

### 1.2. Writing Behavioral Expected Results

Do not simply write "returns 403." An access control test must verify:
- Status and error code per API contract.
- Response contains no data from the denied resource.
- No database changes beyond permitted audit entries.
- No success events emitted or notifications sent.
- No state-changing downstream dependencies invoked.
- Audit logs record the denied attempt if policy requires.

Some systems return 404 instead of 403 to conceal resource existence. Tests must follow the published policy rather than imposing a universal status code.

## 2. Identifying Trust Boundaries and Attack Surfaces

Untrusted inputs can originate from users, clients, files, webhooks, message brokers, external services, or previously stored data. Never assume data coming through the UI or an intermediate service is safe.

Boundaries to inventory:
- Browser/mobile client to API.
- API gateway to service.
- Service to database and search engine.
- Service to file/object storage.
- Service to message broker and consumers.
- Service to payment, identity, or notification providers.
- Imports/exports, webhooks, and scheduled jobs.
- Admin consoles, support tools, and internal APIs.

### 2.1. Data Flow and Control Points

~~~mermaid
flowchart TD
    A["User / client"] --> B["API gateway"]
    B --> C["Authentication"]
    C --> D["Authorization and tenant scope"]
    D --> E["Validation and canonicalization"]
    E --> F["Business service"]
    F --> G["Database / search"]
    F --> H["File storage"]
    F --> I["External service"]
    F --> J["Event broker"]
    G --> K["Response filtering / encoding"]
    H --> K
    I --> K
    J --> L["Consumer validation and authorization"]
    K --> M["Client"]
    F --> N["Audit / logs / traces"]
~~~

Every arrow is a potential test point. For instance, the API may verify permissions at the gateway, yet an event consumer still must verify tenant and processing permissions. Do not assume a single control layer protects every path.

### 2.2. Listing Input Sources

| Source | Example | Checks to Consider |
|---|---|---|
| Path parameter | orderId, fileId | Resource ownership and format |
| Query parameter | sort, filter, page | Allow-list, limits, and scope |
| Header | Authorization, Host, X-Forwarded-* | Proxy trust and parsing |
| JSON/form body | name, address, amount | Schema, business validation, mass assignment |
| Cookie | session ID | Secure, HttpOnly, SameSite, expiry |
| File upload | PDF, image, archive | Type, size, content, and storage |
| Webhook | payment event | Signature, replay, event identity |
| Message | broker event | Schema, producer trust, tenant, and deduplication |
| Import data | CSV, spreadsheet | Formula injection, encoding, and row limits |
| External response | provider payload | Schema, size, timeout, and trust boundary |

### 2.3. Internal Stored Data Can Also Be Untrusted

Data stored in the database may originate from imports, legacy APIs, migrations, or a buggy service. When rendering or embedding that data into HTML, SQL, shells, templates, or logs, the system must still handle it contextually. "Already stored" does not mean "already safe."

## 3. Authentication and Authorization

Authentication establishes the principal's identity. Authorization decides which actions that principal may perform on a resource in a specific context.

These two concepts require separate tests:
- Missing or wrong credentials: authentication fails.
- Authenticated successfully but lacking permissions: authorization fails.
- Valid credentials that expired or were revoked: rejected per policy.
- Permissions changed after token issuance: verify how the system enforces updates.

### 3.1. Authentication Matrix

| Case | Expected Outcome |
|---|---|
| No credentials sent | Rejected per contract |
| Valid, unexpired token | Principal established |
| Invalid token signature | Rejected |
| Expired token | Rejected or refresh requested per flow |
| Wrong token issuer/audience | Rejected |
| Revoked token | Rejected within committed revocation SLA |
| Malformed credentials | Safely rejected |
| Expired session | Re-authentication required |
| Logged-out session | Session no longer accepted per policy |

Tests should verify responses expose no tokens or verification internals, and no business side effects occur when authentication fails.

### 3.2. Authorization Matrix

A useful model evaluates:

\[
Authorization = f(Principal, Action, Resource, Context)
\]

Examples:

| Principal | Action | Resource | Context | Expected |
|---|---|---|---|---|
| Customer A | Read | Order A | Same owner | Allow |
| Customer A | Read | Order B | Different owner | Deny |
| Support agent | Read | Payment | Support mode, masked data | Limited Allow |
| Support agent | Export | Payment data | No approval | Deny |
| Admin | Update role | User | Holds proper admin permission | Allow and audit |
| Anonymous | Read | Private profile | Unauthenticated | Deny |

Do not test roles alone. Permissions can depend on ownership, tenant, resource state, entity relationships, timing, or approvals.

### 3.3. Deny by Default

Without an explicit allow rule, the system should deny per policy. Tests should supply:
- Unknown roles.
- Missing permissions.
- Resources lacking policies.
- Missing or malformed context.
- Invalid claims.
- New routes without configured permissions.

Expected result is denied access with zero forbidden side effects. This test is especially valuable when adding new endpoints or actions.

## 4. Testing Function-Level Authorization

Function-level authorization checks whether a principal is allowed to invoke a function.

Examples:
- Customers cannot invoke administrative endpoints.
- Support agents cannot change user roles.
- Read-only roles cannot call update or delete operations.
- Service accounts can invoke only granted operations.
- Users cannot export data without export permission.

### 4.1. Testing Both UI and API

Hiding UI buttons does not protect APIs. Tests must invoke endpoints directly with an under-privileged principal and verify server-side rejection. For critical functions, test corresponding routes, methods, and actions.

### 4.2. Method and Route Variants

Paths can target the same resource with different actions:
- `GET /orders/{id}`
- `PATCH /orders/{id}`
- `DELETE /orders/{id}`
- `POST /orders/{id}/approve`
- `POST /orders/{id}/export`

Tests must verify permissions independently for each action. Never infer that read permission implies edit or delete permission.

### 4.3. HTTP Method Overrides and Route Aliases

If the system supports method overrides, aliases, or versioned routes, verify those paths enforce the exact same policy. Never let a secondary route bypass primary route controls.

## 5. Testing Object-Level Authorization

Object-level authorization verifies whether a principal holds permissions on the specific target resource. A common flaw occurs when an endpoint authenticates a user yet trusts the client-supplied ID without checking ownership or tenant.

This scenario is commonly known as Broken Object Level Authorization (BOLA), historically often described as IDOR.

### 5.1. Ownership Tests

Prepare:
- User A and User B.
- Order A owned by User A.
- Order B owned by User B.
- Valid tokens for each user.

Tests:
1. User A reads Order A: allowed.
2. User A reads Order B: denied.
3. User A modifies Order B: denied.
4. User A deletes Order B: denied.
5. User B performs equivalent operations on Order B: per granted permissions.

Test sequential IDs, UUIDs, and unpredictable IDs alike. Unpredictable IDs do not replace authorization.

### 5.2. Testing Across All Access Paths

Resources can be accessed via:
- Detail APIs.
- Search and lists.
- Exports.
- Nested routes.
- File downloads.
- Batch operations.
- GraphQL resolvers.
- WebSockets or event subscriptions.

A detail endpoint enforcing ownership while an export endpoint skips the check still leaks data.

### 5.3. No Leakage via Metadata

When a user lacks permission, check:
- Body contains no resource names or fields.
- Total counts exclude out-of-scope resources.
- Search suggestions reveal no restricted names.
- Error details do not confirm resource existence if concealment is policy.
- File URLs or presigned URLs are not issued.
- Caches never serve another principal's response.

## 6. Testing Tenant Permissions and Organizational Boundaries

Multi-tenant systems must ensure data and actions stay strictly within valid tenant boundaries.

Prepare fixtures with:
- Tenant A and Tenant B.
- Users A1, A2 in Tenant A.
- User B1 in Tenant B.
- Resources belonging to each tenant.
- Tenant admins and platform admins if applicable.

### 6.1. Cross-Tenant Checks

| Test | Action | Expected |
|---|---|---|
| TEN-01 | A1 reads resource A1 | Allowed per policy |
| TEN-02 | A1 reads resource B1 | Denied |
| TEN-03 | A1 edits resource B1 | Denied, no data modified |
| TEN-04 | A1 sends `tenantId=B` in query | Server still enforces tenant from identity |
| TEN-05 | A1 uses cursor generated in Tenant B | Denied or invalid cursor |
| TEN-06 | A1 exports list | Contains only Tenant A data |
| TEN-07 | A1 views total count | Counts only data in scope A |
| TEN-08 | Consumer processes Tenant B event | Processed only if identity/service policy allows |

### 6.2. Checking Tenant Scope at Every Layer

Do not inspect only controllers. Verify repository queries, cache keys, background jobs, search indexes, exports, and consumers preserve tenant scope.

For instance, a cache key omitting tenant ID can serve A's data to B even when database queries filter properly. Run identical requests under two different-tenant principals to catch cache contamination.

### 6.3. Missing or Spoofed Tenant Context

If a request lacks tenant context or submits a tenant mismatching its claims, the API must deny or resolve tenant per explicit rules. Never fall back to an unsafe default tenant.

## 7. Testing Property-Level and Field-Level Permissions

A principal may be permitted to read a resource while restricted from seeing every field. This is property-level authorization or field-level access control.

Examples:
- Customers view their own name and shipping address.
- Support agents view masked email addresses or phone numbers.
- Only finance roles view reconciliation details.
- Only admins may change roles or moderation statuses.

### 7.1. Testing Response Projections

Create a resource containing:
- Public fields.
- Internal fields.
- Confidential fields.
- Restricted fields.

Call the API with different roles and verify:
- Permitted fields are present.
- Forbidden fields are absent.
- Masked fields follow masking rules.
- Fields are not exposed under aliases, nested objects, or other metadata.
- Sensitive data is absent from error responses.

### 7.2. Mass Assignment

Mass assignment occurs when the server binds a request body directly onto an object containing more properties than the client is permitted to alter.

Example body containing extra fields:
~~~json
{
  "displayName": "Lan",
  "role": "ADMIN",
  "tenantId": "TENANT-B",
  "isVerified": true,
  "creditLimit": 999999
}
~~~

If the endpoint permits updating only `displayName`, other fields must be ignored or rejected per contract. Tests must re-read the resource and confirm `role`, `tenantId`, `isVerified`, and `creditLimit` remain unchanged.

### 7.3. Hidden Fields Do Not Mean Uneditable Fields

An API might omit `role` from responses yet accidentally accept `role` in a PATCH. Tests should separate:
- Field read permissions.
- Field write permissions.
- Whether fields can be changed only via dedicated workflows.
- Auditing when privileged fields change.

## 8. Roles, Permissions, and Privilege Escalation

Privilege escalation occurs when a principal gains higher privileges than authorized, directly or indirectly.

### 8.1. Vertical Privilege Escalation

Lower-privileged users invoke functions meant for higher roles, e.g., a customer calling an admin API.

Test:
- Send requests directly, bypassing the UI.
- Alter client-side role claims if tokens are server-signed.
- Include `role` fields in request bodies.
- Probe admin routes with valid low-privilege tokens.
- Verify background operations do not misuse broad service privileges.

### 8.2. Horizontal Privilege Escalation

A user accesses another user's data at the same role tier. Object-level ownership and tenant-scope tests catch these flaws.

### 8.3. Inherited Permissions and Role Changes

If roles support inheritance or permission bundles:
- Verify permissions inherit properly.
- Revoked permissions stop working within the committed SLA.
- Users transferring teams or tenants do not retain old privileges outside policy.
- Admins cannot grant themselves privileges beyond their allowed scope.
- Permission changes emit audits and require approvals if mandated.

### 8.4. Separation of Duties

Some operations require two distinct people or roles, e.g., a creator cannot self-approve a transaction.

Test:
- Creator self-approves: denied.
- Another authorized approver approves: allowed.
- Approver lacking resource permission: denied.
- Revoked or expired approval: cannot be used.
- Duplicate approvals create no repeated side effects.

## 9. Sessions, Tokens, and Credentials

Tokens and sessions are sensitive data. Tests must verify their lifecycle, storage, and usage.

### 9.1. Token Lifecycle

Verify:
- Tokens are issued after successful authentication.
- Tokens have proper expiration lifetimes.
- Expired tokens are rejected.
- Refresh tokens implement rotation/reuse detection if required by contract.
- Logout or revocation invalidates tokens within committed timeframes.
- Tokens with invalid issuer, audience, signature, or algorithm are rejected.
- Role/scope claims are validated server-side.

Do not trust client-modified claims. Tests should use tokens signed within the test environment or controlled fixtures.

### 9.2. Session Cookies

For session cookies, verify appropriate attributes:
- `Secure` over HTTPS.
- `HttpOnly` when JavaScript does not need to read the cookie.
- `SameSite` matching designed cross-site flows.
- Appropriately restricted `Path`/`Domain`.
- Expiration and invalidation on logout.
- Session ID regeneration after login or privilege elevation when policy requires.

### 9.3. Credentials Must Never Appear in Output

Verify tokens, passwords, API keys, and refresh tokens do not appear in:
- Unrelated response bodies.
- URL query strings.
- Error messages.
- Application logs.
- Trace attributes.
- Analytics events.
- Unauthorized audit records.
- Broadly shared screenshots or test artifacts.

## 10. Classifying and Managing Sensitive Data

Before writing tests, inventory data types and required handling rules.

Example classification:

| Group | Examples | Handling to Specify |
|---|---|---|
| Public | Public product names | Can be displayed per policy |
| Internal | Internal IDs, operational info | Internal use only |
| Confidential | Email, phone number, address | Restricted access, masked or encrypted per policy |
| Restricted | Passwords, tokens, secrets, payment credentials | Never logged; strictly protected; never returned to client |
| Financial | Transactions, amounts, reconciliation info | Role-restricted and audited per business rules |
| Health/identity | Identity or health data if applicable | Per classification and applicable regulations |

Group names are illustrative. Organizations must define classifications and owners for each data category.

### 10.1. Test Data Inventory

Each data field should specify:
- Data owner.
- Classification.
- Origin/source.
- Authorized reader users or services.
- Authorized writer users or services.
- Storage locations.
- Appearances in responses.
- Masking policy.
- Retention and deletion policies.
- Encryption or protection mechanisms.
- Logging/auditing policy.

An inventory identifies which data must be checked across APIs, databases, caches, events, logs, and exports.

## 11. Data Minimization and Masking

Return only data necessary for the function's purpose. A list API generally does not need every field returned by a detail API.

### 11.1. Response Minimization

Tests should verify:
- Responses include only contract fields.
- Internal IDs, secrets, or unnecessary metadata are omitted.
- Nested objects do not inadvertently expand exposed data.
- Sensitive fields do not appear in error details.
- Exports include only authorized columns.

Unknown fields need not always be banned if contracts permit extensions; however, sensitive fields must be strictly controlled.

### 11.2. Masking

For example, email addresses or phone numbers masked in support UIs. Tests must verify:
- Masked character positions and counts are accurate.
- Full values cannot be retrieved via secondary APIs or exports.
- Masking preserves record distinguishability if partial visibility is required.
- Privileged users can unmask only per policy with audited actions.
- Error messages do not echo back full unmasked values.

Display masking does not replace access control. If the API sends full values to the client and CSS hides them, data is not protected.

### 11.3. Masking in Test Environments

Production data used in tests must follow organizational policy. Do not place real data into fixtures, logs, or reports without approval. Use synthetic data or properly transformed datasets.

## 12. Encryption and Data Protection in Transit and at Rest

Encryption requirements must be stated concretely: which data, where, via what mechanism, under what conditions, and how verified.

### 12.1. Data in Transit

Tests can verify:
- Sensitive endpoints accept HTTPS only as configured.
- Plain HTTP is redirected or rejected per policy.
- Certificates are validated.
- Expired certificates or mismatched hostnames are rejected by clients/services under test.
- Credentials are not sent in URL query parameters.
- Service-to-service communication uses appropriate authentication.

Never disable certificate validation just to make integration tests pass. Use valid test certificates or configured test CAs.

### 12.2. Data at Rest

Tests must identify:
- Which storage layers hold sensitive data.
- Whether databases, object storage, backups, and search indexes require encryption.
- Where keys are managed.
- Key rotation and revocation procedures.
- How key access is restricted.

Encryption at rest cannot be proven simply by calling an API and seeing normal responses. Configuration evidence or storage-layer inspection in an authorized environment is required.

### 12.3. Passwords and Secrets

Passwords should be stored using proper password hashing with salting and system-standard configuration; never store plaintext or reversible encryption as standard storage. API keys and secrets must be stored and distributed per secret management policy.

Test:
- Passwords do not appear when reading profiles.
- Passwords are never written to logs.
- Reset flows use time-bound, purpose-bound tokens.
- Revoked secrets stop working within SLA.
- Rotation does not expose old secrets in responses or logs.

## 13. Secure Logging, Auditing, and Observability

Logs must contain enough detail for investigation without becoming a data leak source.

### 13.1. Distinguishing Application Logs and Audit Logs

- Application logs serve operations and diagnostics.
- Audit logs record critical actions, actors, resources, timestamps, and outcomes per policy.

Both log types may have distinct retention, access permissions, and detail levels. Tests must follow their respective requirements.

### 13.2. Fields to Verify in Audits

For sensitive operations, verify:
- Actor ID or service identity.
- Action.
- Resource reference.
- Timestamp.
- Allow/deny outcome.
- Correlation ID.
- Reason or policy decision code if permitted.

Never log passwords, bearer tokens, private keys, or full sensitive payloads in audits.

### 13.3. Log Injection and Control Characters

Inputs containing newlines or control characters can forge log entries or break structured log formats if unencoded. Tests supply benign strings with newlines and control characters to verify:
- Logs remain structured events.
- Data is encoded or sanitized by the formatter.
- No forged log records are created.
- Secrets remain redacted.

### 13.4. Traces and Metrics

Trace attributes, metric labels, and error trackers can also leak data. Tests must verify:
- Tokens, full emails, or secret payloads are not attached to spans.
- Metric labels avoid unbounded free-text values that cause high cardinality or PII leaks.
- Exception trackers do not ship sensitive request bodies out of policy.
- Correlation IDs contain no personal data.

## 14. Retention, Deletion, and Data Copies

Deleting a resource from the primary table does not guarantee removal from caches, search indexes, backups, exports, or event stores.

Requirements should specify:
- Retention periods per data type.
- Triggers starting retention timers.
- Deletion or anonymization workflows.
- Legal hold or mandatory retention exceptions.
- Deletion propagation timelines across systems.
- Handling of backups and replicas.
- Proof of completed deletion.

### 14.1. End-to-End Deletion Tests

After a valid deletion request:
- Primary resource is deleted or marked per policy.
- APIs no longer return data to unauthorized principals.
- Caches and search indexes update within SLA.
- Old exports or download links are invalidated if required.
- Events or downstream stores are processed per policy.
- Audits retain minimal required metadata without retaining illegally deleted payloads.

Do not assume backups delete instantaneously; verify published retention schedules and restore/re-expire procedures.

### 14.2. Testing Retention with Controlled Clocks

Use fake clocks or timestamped test data to verify retention boundaries. Avoid sleeping until expiration. Check before, exactly at, and after expiration matching system precision and semantics.

## 15. Untrusted Input Validation

Validation verifies whether data matches schema, types, ranges, and business rules. Yet validation alone does not replace encoding, parameterization, or authorization.

### 15.1. Validation Layers

1. Parsing: can the payload be parsed?
2. Schema: are fields, types, and structure valid?
3. Syntactic validation: is formatting valid?
4. Semantic validation: does the value make business sense?
5. Authorization: is the actor permitted to use or modify that value?
6. Contextual handling: is data properly encoded/parameterized for SQL, HTML, shell, or templates?

For example, a name string may satisfy schema rules yet still require encoding in HTML output. A syntactically valid `customerId` still does not mean the caller may access that customer.

### 15.2. Allow-Lists and Limits

Whenever possible, define allowed value sets:
- Enums and statuses.
- Sort fields.
- File extensions and media types.
- Locales or timezones.
- Operation names.
- Sizes and lengths.
- Array element counts.

Tests should cover valid, invalid, boundary, null, missing, and mismatched-type values.

### 15.3. Server-Side Validation

Client-side validation aids usability but can be bypassed. All security and business rules must be verified server-side. Tests should send requests directly with payloads bypassing the UI.

## 16. Canonicalization, Encoding, and Unicode

The same logical data can have multiple representations. If validation and processing use different representations, checks can be bypassed.

Cases to consider:
- Composed vs. decomposed Unicode forms.
- Full-width vs. half-width characters.
- URL percent-encoding.
- Double encoding.
- Whitespace and control characters.
- Unicode normalization.
- Locale-dependent case folding.
- Operating-system path separators.

### 16.1. Validate After Appropriate Canonicalization

If the contract normalizes data before comparison, tests must check both canonical and equivalent forms. Avoid normalization that alters business meaning or collapses two distinct identifiers into one.

### 16.2. Context-Specific Encoding

A safely stored string can still cause defects when rendered into another context:
- HTML text.
- HTML attributes.
- JavaScript strings.
- URL components.
- SQL values.
- Shell arguments.
- Log fields.

No single escape function fits every context. Tests must verify encoding at the actual sink rather than merely checking whether inputs are stripped.

## 17. Injection Testing

Injection occurs when data is interpreted as part of a command or language rather than pure data. Tests aim to prove inputs cannot alter structure or execution privileges unexpectedly.

### 17.1. SQL Injection

Test search, filter, sort, or login fields with benign strings containing quotes and special syntax.

Expected:
- Input is treated as data or rejected per contract.
- Authentication is not bypassed.
- No out-of-filter data is returned.
- No unexpected schema or data alterations occur.
- No SQL statements or database details leak.

Use parameterized queries for values. Dynamic identifiers like column names need explicit allow-lists.

### 17.2. NoSQL and Query Operator Injection

For JSON APIs, test fields expecting strings with object/array or operator-shaped values. Expected: schema validation rejects or safely converts them without altering query conditions.

### 17.3. Command Injection

If a feature invokes external programs, inputs must pass via safe APIs rather than concatenated command strings. Tests use special shell characters in an isolated environment and verify:
- Only intended tasks are invoked.
- No unexpected processes or files are spawned.
- Arguments preserve exact boundaries.
- Errors do not leak command lines or secrets.

Never run such tests on production machines or broadly privileged environments.

### 17.4. Cross-Site Scripting (XSS)

For user data rendered in browsers, test context-specific output encoding across:
- HTML text.
- Attributes.
- JavaScript contexts.
- URLs.
- Permitted rich text.

Expected: data renders as literal content without executing scripts. If HTML rich text is supported, test the sanitizer and published element/attribute allow-lists.

### 17.5. Template Injection

If users can supply templates or expressions, verify only allowed variables and operations evaluate. Content must not access files, environments, or objects outside the sandbox. If templates are plain text, template-like syntax must render verbatim.

### 17.6. Header and Log Injection

Test CR/LF and control characters in names, headers, or log fields. Expected: parsers reject or encode them; no arbitrary headers, response splitting, or forged log lines occur.

### 17.7. Path Traversal

For file download/export features, test relative paths, mixed separators, encoded separators, dot segments, and unusual filenames. Expected:
- Only permitted storage roots are accessed.
- Canonicalized paths stay inside configured roots.
- No system files or other tenants' files are read.
- Error responses do not disclose absolute paths.

Use dummy fixture files in dedicated test directories.

### 17.8. Server-Side Request Forgery (SSRF)

If an API accepts URLs for import, preview, or webhook callbacks, verify destinations against allow-lists and network policies. Use a mock server inside the test network to check:
- Disallowed schemes and hosts.
- Redirects to forbidden destinations.
- Time-of-check DNS resolution changes if required by the threat model.
- Unsupported ports or protocols.
- Timeouts and response size limits.
- No access to metadata services or real internal networks.

Target only controlled mock endpoints; never scan real networks.

### 17.9. XML External Entities and Parsers

If XML is accepted, verify parsers disable external entities and do not read unexpected resources. Use safe fixtures to verify parsers reject or handle entities per configuration. Test size, depth, and expansion limits to prevent excessive resource consumption.

### 17.10. Unsafe Deserialization

For serialized payloads, verify only allowed schemas and types are accepted. Never instantiate arbitrary types from client data. Test unexpected types, extra fields, deeply nested structures, and oversized payloads; confirm no objects or side effects occur outside contract.

## 18. Testing File Uploads and Downloads

File uploads introduce multiple boundaries: filename, extension, MIME type, actual content, size, archives, and access permissions.

### 18.1. File Types and Content

Test:
- Allowed extensions.
- Disallowed extensions.
- Declared MIME type mismatching content.
- Empty files.
- Corrupted files.
- Filenames containing Unicode or separators.
- Files whose content exceeds limits.
- Spoofed file formats.

Do not trust client-supplied `Content-Type` alone. The server must inspect per policy and handle content safely.

### 18.2. Sizes and Archives

Check:
- Just below limit.
- Exactly at limit.
- One unit over limit.
- Archives with many entries.
- Total uncompressed size exceeding limits.
- Entry paths containing traversal segments.
- Deep directory nesting.
- Entry counts exceeding limits.

Use tiny test-crafted archives, never resource-exhausting payloads on shared environments.

### 18.3. File Access Permissions

Verify:
- Uploader can view the file.
- Other same-tenant users match permission rules.
- Other tenants are denied.
- Download links enforce proper expiration and scope.
- Deleted files or revoked permissions block subsequent access.
- Exports omit out-of-scope files.
- Caches and CDNs do not share private content.

### 18.4. Storage and Filenames

Servers should generate safe storage keys rather than using raw client filenames as paths. Verify display names are handled separately from storage paths, never overwrite existing files, and never escape storage roots.

## 19. Web Security: CSRF, CORS, and Caching

Browser mechanisms must be tested according to client authentication methods and deployment architecture.

### 19.1. CSRF

If browsers automatically send authentication cookies, test state-changing requests from untrusted origins:
- Missing CSRF token.
- Invalid or expired token.
- Disallowed origin.
- Inappropriate request method/content type.
- Valid token and valid origin.

Expected: policy-violating requests create no side effects. `SameSite` cookies reduce risk but do not replace all CSRF protections where flows require tokens or origin validation.

### 19.2. CORS

CORS controls whether browsers let JavaScript from another origin read responses; it does not replace authorization.

Test:
- Allowed origins.
- Disallowed origins.
- Valid preflight methods/headers.
- Credentialed requests.
- Wildcards combined with credentials.
- `Vary: Origin` when proper caching is needed.

Never conclude an API is secure merely because browsers block response reads. Non-browser clients can still invoke APIs; the server must enforce permissions independently.

### 19.3. Caching and Private Data

Inspect `Cache-Control` and cache keys for responses containing sensitive data. Calling the same URL under two principals must never serve one user's data to another. Test application caches, reverse proxies, and CDNs in appropriate environments.

## 20. Rate Limiting and Abuse Controls

Some non-functional requirements limit frequency, attempt counts, or request sizes.

Tests must identify quota scope:
- By IP.
- By user.
- By API key.
- By tenant.
- By endpoint or operation.

Check:
- Below limit.
- At threshold.
- Above threshold.
- Quota window reset.
- Two clients in separate scopes.
- Retries and concurrency.
- Rate-limited requests create no business side effects.
- Error responses and `Retry-After` match contract.

For login, password reset, or OTP flows, verify attempt limits, lockout durations, and safeguards against accidentally locking out other users. Use synthetic accounts and test environments.

## 21. Selecting Security Test Data

Security fixtures must distinguish allow from deny. A dataset with a single user or tenant cannot verify isolation.

### 21.1. Minimum Identity Set

Prepare:
- Anonymous.
- User A and User B in the same tenant.
- User C in another tenant.
- Read-only user.
- Support agent.
- Tenant admin.
- Platform admin.
- Narrowly scoped service account.
- Locked or permission-revoked user.

Not every system has all roles. Choose principals matching the real model.

### 21.2. Minimum Resource Set

Prepare:
- Resource owned by A.
- Resource owned by B.
- Resource in another tenant.
- Public and private resources.
- Resources across different states.
- Resources containing sensitive fields.
- Deleted or expired resources.
- Files and exports tied to resources.

### 21.3. Required Input Classes

| Class | Data Example |
|---|---|
| Valid | Values within schema and business ranges |
| Boundary | Min, max, just below, just above |
| Missing | Required field omitted |
| Null/empty | Null, empty string, empty array |
| Wrong type | String instead of number, object instead of string |
| Too long | Exceeding max length |
| Unicode | Diacritics, emojis, combining characters |
| Control chars | Newlines, tabs, separators |
| Special syntax | Quotes, wildcards, delimiters |
| Deep nesting | Multi-level nested objects/arrays |
| Oversized payload | Body or file exceeding limits |
| Spoofed IDs | Resource ID belonging to another user/tenant |

Use synthetic data; never put real secrets or personal data in test fixtures.

## 22. Designing Test Cases for Permissions and Sensitive Data

Test templates must specify principal, permission, resource, fields, and side effects.

| Field | Content |
|---|---|
| Test Case ID | Test identifier |
| Requirement/Policy ID | Security rule |
| Principal | User, role, scope, or service identity |
| Authentication state | Valid, expired, or revoked token/session |
| Action | Read, create, update, delete, export |
| Resource | ID, owner, and tenant |
| Context | Status, approval, timestamp |
| Sensitive fields | Permitted, masked, or forbidden fields |
| Request | Method, path, headers, and body |
| Expected response | Status, error code, and schema |
| Expected data state | Before/after state |
| Forbidden effects | Prohibited reads/writes/events/exports |
| Audit expectation | Required or not, and fields to record |
| Evidence | Response, DB snapshot, audit, and traces |

### 22.1. BOLA Test Example

~~~gherkin
Scenario: User A cannot read User B's order
  Given User A is validly logged in
  And Order B belongs to User B in the same tenant
  When User A calls GET /api/orders/{orderBId}
  Then the API denies according to the authorization contract
  And the response contains no data from Order B
  And Order B remains unchanged
  And no success event or notification is emitted
  And audit records the denied access if required by policy
~~~

### 22.2. Mass Assignment Test Example

~~~gherkin
Scenario: Customer cannot self-elevate role via profile request
  Given Customer A has role CUSTOMER
  When Customer A sends PATCH profile with valid displayName and role ADMIN
  Then the API rejects or ignores the role field per contract
  And Customer A's role remains CUSTOMER
  And no admin privileges are granted
  And audit records the change per policy
~~~

### 22.3. Sensitive Data Test Example

~~~gherkin
Scenario: Support agent views only masked email
  Given Support agent has permission to view limited support info
  And Profile A has a full email in the database
  When Support agent reads Profile A
  Then the response contains only the policy-masked email
  And the response does not expose the full email in any other field
  And logs do not record the full email
~~~

## 23. Designing Test Cases for Untrusted Inputs

Input tests must specify both how data is processed and expected security properties.

| Test ID | Input / Context | Expected |
|---|---|---|
| INP-01 | Missing required field | Validation error, no side effects |
| INP-02 | Wrong data type | Rejected per schema |
| INP-03 | Value just outside range | Rejected or handled per contract |
| INP-04 | String with quotes in search | Treated as data, query unaltered |
| INP-05 | Object instead of scalar | Schema rejects |
| INP-06 | Sort field outside allow-list | Error/default per contract, no injection |
| INP-07 | Equivalent Unicode strings | Consistent canonicalization |
| INP-08 | Path with dot segments | No access outside storage root |
| INP-09 | File MIME/type mismatch | Rejected or quarantined per policy |
| INP-10 | URL to forbidden mock destination | No outbound request made |
| INP-11 | XML with external entity | External resources not read |
| INP-12 | Input with newline into log | No forged log lines created |
| INP-13 | Oversized body | Controlled rejection, no resource exhaustion |
| INP-14 | Request exceeding rate limit | Rejected, no business side effects |

### 23.1. Checking Side Effects When Input Is Rejected

For every invalid input, verify:
- No resource created.
- No data updated.
- No quota or reservation held outside policy.
- No success events emitted.
- No external dependency called if validation must occur first.
- No raw secrets or sensitive payloads written to logs.

If the API audits rejected requests, verify the audit record separately.

## 24. Expected Results and Security Test Oracles

Security oracles go beyond status codes. They typically combine multiple evidence sources.

### 24.1. Assertion Layers

1. **Protocol:** status, headers, cookies, and content type.
2. **Response data:** allowed fields, forbidden fields, masking, and error schema.
3. **Authorization decision:** actor, action, resource, and context.
4. **Persistence:** data not unauthorizedly read/modified/deleted.
5. **Side effects:** events, notifications, jobs, and external calls.
6. **Audit/observability:** logs, traces, audits, and redaction.
7. **Resource limits:** time, size, and quotas per requirements.

### 24.2. Positive and Negative Tests

Every policy requires testing both directions:
- Authorized actors must succeed.
- Unauthorized actors must be denied.
- When permissions are revoked, access must stop within SLA.
- When resources change state, permissions update per policy.
- When sensitive fields are restricted, they never appear in any related response path.

Negative-only testing can miss accidentally locked functions. Positive-only testing misses authorization holes.

### 24.3. Never Use a Standalone Status Code as an Oracle

A 403 response can still leak sensitive data. A 200 response can return extra fields. A 400 response can trigger side effects before validation fails. Always assert body, state, and side effects.

## 25. Testing Permissions and Data in Asynchronous Flows

Authorization does not end at the initial request. Events, jobs, and workers must verify appropriate identity and scope.

Test:
- User loses permission before the job runs.
- Tenant is disabled after the event is emitted.
- Job enqueued by user A runs under a worker service account.
- Event is replayed.
- Event payload contains a resource ID from another tenant.
- Export job generates a file after permissions changed.

Contracts must specify whether permissions are checked at enqueue time, execution time, or both. For sensitive data, permissions may need re-checking right before artifact generation or result delivery.

## 26. Testing Exports, Search, and Caching

Secondary paths often bypass policies.

### 26.1. Exports

Verify:
- Exports include only in-scope resources.
- Sensitive fields are masked or removed.
- Files can be downloaded only by authorized principals.
- Links enforce proper expiration and scope.
- Export jobs stop if canceled when required by contract.
- File contents match snapshot/consistency policies.

### 26.2. Search and Autocomplete

Verify suggestions never leak out-of-scope resources. Search counts, facets, and highlights also require scoping. Do not inspect only the primary result list.

### 26.3. Caching

Verify cache keys include contexts affecting responses such as tenant, role, or locale as needed. Private responses must never be served to another principal. Test invalidation after permission changes and data deletions.

## 27. Security Testing in CI and Environments

Many tests can be automated at unit, component, integration, or end-to-end levels.

| Level | Well-Suited For |
|---|---|
| Unit | Policy functions, validation, masking, encoders |
| Component | Controllers/services with principal and resource fixtures |
| Integration | Database scopes, caching, events, file storage |
| API contract | Status, schema, error codes, and field exposure |
| End-to-end | User flows, roles, browser, and exports |
| Security test environment | SSRF mocks, file parsers, rate limits, and dependency faults |

### 27.1. Managing Test Secrets

- Use dedicated secrets per test environment.
- Never commit real credentials into repositories.
- Never print secrets in output or logs.
- Keep secrets rotatable and revocable after tests.
- Restrict test service account privileges.
- Never use production tokens in pipelines.

### 27.2. No Unapproved Penetration Testing on Production

Security tests must run in authorized environments with controlled data. Tests generating load, mutating data, calling external URLs, or locking accounts must be bounded and coordinated.

### 27.3. Tracking Regressions

When adding endpoints or fields:
- Update the authorization matrix.
- Add allow/deny tests.
- Update data classifications.
- Check logs and response projections.
- Check input validation and output encoding.
- Verify related consumers and export paths.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Hiding buttons only in UI | APIs remain directly callable | Enforce authorization server-side |
| Testing roles without ownership | Same-role users read each other's data | Test object-level authorization |
| Relying on hard-to-guess IDs as security | IDs can leak or be guessed | Enforce per-resource permissions |
| Checking only status 403 | Body may still leak data | Assert body, state, and side effects |
| Omitting tenant scope on counts/exports | Leaks via metadata or files | Test every access path |
| Masking only in the UI | API still returns full data | Mask/filter server-side per policy |
| Binding requests directly to entities | Mass assignment | DTO allow-lists and field-level policies |
| Trusting client-side validation | Direct requests bypass it | Validate server-side |
| Using one escape function everywhere | Context-specific XSS or injection | Encode per output sink |
| Checking only file extensions | Spoofed MIME/content | Inspect content and storage policies |
| Allowing arbitrary URLs on import | SSRF | Destination allow-lists and network policies |
| Logging full requests for debugging | Leaks secrets and PII | Redaction and field allow-lists |
| Skipping cross-tenant cache checks | Another user's data is returned | Scope cache keys and invalidation |
| Testing only when permissions are granted | Revoked permissions may remain active | Test revocation, expiry, and propagation |
| Mocking every dependency | Fails to verify real side effects | Use sandboxes or integration evidence |
| Using real data in fixtures | Exposes personal data | Use synthetic or approved data |

## 29. Report Template for Permissions and Sensitive Data Tests

~~~text
Test Case: SEC-ORD-012
Requirement: REQ-TENANT-ISOLATION-03
API: GET /api/orders/ORD-B-100
Principal: USER-A-01
Tenant: TENANT-A
Resource owner: USER-B-01
Resource tenant: TENANT-B

Preconditions:
  token: valid test token
  order: exists in tenant B
  user A: no cross-tenant permission

Request:
  GET /api/orders/ORD-B-100

Expected:
  status: deny according to contract
  response: no order fields or sensitive metadata
  database: unchanged
  event: none
  notification: none
  audit: denied access recorded if required

Actual:
  status: <observed>
  response fields: <observed>
  database state: <observed>
  event query: <observed>
  audit reference: <observed>

Evidence:
  request ID: <test-generated-id>
  trace ID: <test-generated-id>
  fixture ID: FIX-SEC-ORD-02

Result: PASS / FAIL / BLOCKED
~~~

Do not include real tokens, full emails, or real personal data in reports. Replace placeholder values with evidence from actual test runs.

## 30. Review Checklist

**Requirements and Trust Boundaries**
- Are actors, actions, resources, and context defined?
- Are input sources and trust boundaries inventoried?
- Are data classifications and owners clear?
- Are paths through APIs, jobs, events, exports, and caches identified?

**Authentication and Authorization**
- Are anonymous, invalid, expired, and revoked credentials tested?
- Is there an allow/deny matrix per role?
- Are object ownership and tenant isolation tested?
- Are field-level reads/writes tested?
- Are privilege escalation and separation of duties tested?
- Are revoked permissions enforced within SLA?
- Do consumers and workers enforce proper scopes?

**Sensitive Data**
- Do responses return only needed fields?
- Is masking enforced server-side?
- Are tokens, passwords, and secrets absent from responses/logs/traces?
- Is there evidence for encryption in transit and at rest?
- Are retention, deletion, backups, and exports tested?
- Are audits traceable without recording sensitive payloads?

**Untrusted Inputs**
- Does server-side validation check schemas, ranges, and semantic rules?
- Are null, missing, empty, Unicode, and canonicalization covered?
- Do sort/filter identifiers use allow-lists?
- Are SQL/NoSQL/command/template injections tested appropriately?
- Is output encoding matched to each sink context?
- Are uploads, downloads, paths, and URLs restricted?
- Are XML/deserialization and oversized payloads controlled?

**Expected Results and Evidence**
- Do tests cover both allow and deny?
- Are status checks paired with body, data state, and side-effect assertions?
- Are counts, search, exports, caches, and async jobs checked?
- Can audits, traces, and correlation IDs be linked?
- Do fixtures use synthetic, reproducible data?
- Do tests run in authorized environments?
- Are Requirement ID, Policy ID, Test Case ID, and evidence linked?

## 31. Conclusion

Testing permissions, sensitive data, and untrusted inputs must be grounded in concrete system boundaries. Permissions must be verified by principal, action, resource, and context; data must be controlled across responses, storage, caches, events, exports, and logs; inputs must be validated, canonicalized, and handled safely per usage context.

A valuable test case verifies both permitted and prohibited behaviors. Assert status codes and error structures alongside returned fields, data states, side effects, audits, and traces. When authorization matrices, data inventories, fixtures, and evidence link back to Requirement IDs and Policy IDs, teams can uncover unauthorized access, data leaks, and unsafe input handling with reproducible, traceable results.
