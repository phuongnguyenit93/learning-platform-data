# JSON response

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of JSON responses and identify points where response data is generated, transformed, cached, and consumed.
- Design response contracts with explicit schemas containing only the fields needed for the use case.
- Prevent sensitive data exposure and enforce authorization at the object, tenant, and property levels before serialization.
- Distinguish JSON serialization from HTML encoding and safely handle JSON data brought into the browser.
- Configure Content-Type, CORS, CSRF protection, caching, and appropriate HTTP headers.
- Handle errors, pagination, large payloads, and versioning without exposing internal information.
- Test JSON responses within an approved scope and monitor changes to response contracts.

## 1. JSON Responses in the Output and Browser Attack Surface

JSON (JavaScript Object Notation) is a common data format for APIs exchanging information with browsers, mobile apps, services, and integrated systems. JSON responses are typically constructed from business data, serialized into JSON strings, and sent over HTTP.

For example, a profile API might return a user's display name, language, and avatar. An orders API might return order ID, item list, status, and total amount. Responses are part of the attack surface because they determine what data leaves the server, who can receive it, and how the client interprets it.

A validly serialized response can still be insecure. It may contain internal fields, another tenant's data, tokens, or unnecessary personal information. When a browser inserts JSON values into the DOM improperly, content can become HTML or script. If a response is cached with the wrong scope, private data can be returned to another user.

The attack surface of a JSON response includes:

- Controllers, handlers, and serializers that generate responses.
- DTOs, schemas, field mappings, and data-filtering logic.
- Authorization decisions before returning objects.
- HTTP status codes, Content-Type, and response headers.
- CORS, cookies, CSRF, and cross-origin policies.
- Browser code that parses JSON and renders data.
- Caches in browsers, proxies, CDNs, and API gateways.
- Error handlers, pagination, exports, and endpoints returning large datasets.
- Logging, tracing, analytics, and systems that store responses.

### 1.1. JSON Is Not Automatically Safe

JSON is a data format, not a security mechanism. Standard JSON parsers do not automatically execute string values as JavaScript. However, an application can turn data into active content when inserting it into HTML, using eval, or assigning it to the DOM via APIs that interpret markup.

Three steps must be separated:

1. **Data authorization:** deciding which data the caller is allowed to receive.
2. **Serialization:** converting selected data into JSON according to a schema.
3. **Client-side handling:** the browser or consumer parses and uses values according to context.

Controlling one step does not replace controlling the remaining steps.

## 2. Response Contracts and Schemas

A response contract defines the structure, data types, semantics, and compatibility rules of data returned by an API. Each endpoint should have an explicit contract rather than serializing an entire internal object directly.

### 2.1. Designing Response DTOs

Use dedicated DTOs or response models per use case. A DTO should contain only fields permitted to appear in the response. Avoid serializing domain entities, ORM models, or objects with numerous internal properties directly.

For example, a public profile response might include:

~~~json
{
  "id": "usr_7f31",
  "displayName": "Nguyen An",
  "avatarUrl": "https://cdn.example.test/avatar/7f31",
  "locale": "vi-VN"
}
~~~

Fields such as password hashes, reset tokens, internal notes, fraud scores, permission flags, or credentials should not appear in this DTO.

### 2.2. Field Allowlisting

Explicitly define which fields are returned for each endpoint. Adding a new property to a domain model should not automatically include that property in the response.

Fields can be classified as:

- Public: displayable to anyone.
- User-private: viewable only by the subject or permitted roles.
- Tenant-private: viewable only by members of the corresponding tenant.
- Restricted: viewable only by privileged groups or specific use cases.
- Secret: never returned via standard APIs.

Field classifications should be documented in the schema or contract documentation and reviewed upon change.

### 2.3. Data Types and Consistency

Explicitly specify the type of each field:

- IDs use a stable format and do not change meaning across endpoints.
- Timestamps use ISO 8601 with an explicit timezone, typically UTC.
- Booleans should not be returned sometimes as true/false and other times as strings.
- Enums have an explicit list of values and extension rules.
- Nulls and absent fields need clear semantics.
- Monetary amounts require an exact representation by currency and precision.

JavaScript Number only represents integers accurately up to the safe limit of 2^53 - 1. For large integers such as database IDs or minor-unit monetary amounts, consider strings or explicit decimal formats to avoid precision loss on the client.

### 2.4. Unknown Fields and Schema Evolution

Clients may ignore new fields if the contract permits extension; the server should not change the type or meaning of existing fields without a compatibility plan.

Document clearly:

- Required and optional fields.
- Data types and formats.
- Enums and defaults.
- Nullability.
- API or schema version.
- Behavior when a field is removed or renamed.

Avoid generic field names that cause clients to interpret them differently over time.

## 3. Data Minimization and Preventing Information Disclosure

The most important principle of a JSON response is returning only the data necessary for the endpoint's purpose. Every returned field can be logged, cached, copied, or displayed on the client.

### 3.1. Data That Should Not Be Returned

Depending on the use case, exclude:

- Passwords, password hashes, and password reset tokens.
- Access tokens, refresh tokens, API keys, client secrets, and private keys.
- Session IDs or cookie values.
- Internal notes, fraud signals, and moderation metadata.
- Stack traces, filesystem paths, database queries, and connection details.
- Personal data unrelated to the feature.
- Information belonging to other users or tenants.
- Internal roles or feature flags that could expose administrative logic.
- Unapproved or unmoderated data not yet permitted to be public.

Do not rely on the client "not displaying" a field to protect data. If a field is in the response, users can inspect it via developer tools or a network proxy.

### 3.2. Field-Level Authorization

A user may be allowed to view an object without being allowed to view all properties of that object. For example, a staff member may view an order's name and status but not its billing address or authentication details.

Enforce property-level permissions when necessary. Different response DTOs can be used for owners, support agents, auditors, and administrators. Do not produce one full response and expect the frontend to hide fields.

### 3.3. Tenant Isolation

When an API serves multiple tenants, data must be filtered by the authenticated tenant context. Do not treat a client-supplied tenant ID as authoritative without verifying authorization.

Before serializing:

- Identify the principal and tenant from a trusted context.
- Query objects within the tenant scope or verify ownership relationships.
- Apply field-level policies.
- Include only authorized objects in the response.
- Check nested relationships and linked data.

A list response can leak cross-tenant data even when the detail endpoint checks ownership.

### 3.4. BOLA and Excessive Data Exposure

Broken Object Level Authorization (BOLA) occurs when a caller accesses objects outside their permissions. Excessive data exposure occurs when an API returns more data than needed and leaves filtering to the client.

Both issues can occur together. Filter data on the server, verify object-level and field-level permissions, and only then serialize the response.

## 4. Safe Serialization

Serializers convert objects or DTOs into JSON. Use standard libraries instead of manually concatenating JSON strings.

### 4.1. Never Manually Concatenate JSON Strings

Do not construct responses by concatenating input strings:

~~~javascript
// Unsafe: input can break structure or inject unintended content.
const body = '{"displayName":"' + userInput + '"}';
~~~

Use a standard serializer:

~~~javascript
// Serializer handles character escaping per JSON syntax.
const body = JSON.stringify({
  displayName: userInput
});
~~~

A JSON serializer handles characters required by JSON syntax. It does not decide whether the user is permitted to receive a field or whether the data is safe when placed into HTML.

### 4.2. Serializers and Internal Objects

Do not serialize entire objects simply because the library supports it. An object can contain hidden properties, lazy-loaded relations, getters, or internal metadata. Some serializers invoke getters or hooks while generating output.

Create explicit response DTOs, inspect fields, and avoid side effects during serialization.

### 4.3. Circular References and Object Graphs

Object graphs can contain circular references or deeply nested relations. Serializers may fail, loop infinitely, or produce huge responses. Define how relations are represented: use reference IDs, bounded nested objects, or separate endpoints.

Do not serialize an entire ORM entity graph. Fetch and return only the required relations.

### 4.4. Nulls, Numbers, and Dates/Times

Standardize representations for null, absent fields, decimal numbers, timezones, and precision. Avoid passing monetary amounts through floating-point types when business logic requires exact precision. Client and server must share the same understanding of timestamp and currency semantics.

## 5. JSON Responses and Browser Rendering

JSON responses are commonly parsed by the browser and inserted into the UI. XSS can occur when data is consumed, not necessarily when the server serializes it.

### 5.1. DOM-Based and Stored XSS

A value such as a display name, comment, or filename can be legitimately returned in JSON. If the frontend assigns that value to innerHTML, the browser may interpret it as markup.

Prefer:

- Using textContent or safe text-setting APIs when only displaying plain text.
- Using framework bindings with default escaping.
- Avoiding raw HTML rendering APIs or disabling escaping.
- Where rich HTML is required, sanitizing with a maintained library and an allowlist of tags and attributes.
- Checking data from APIs, local storage, URLs, and message events alike.
- Applying Content Security Policy as an additional defense layer.

### 5.2. JSON Is Not HTML

A valid JSON string should not be placed directly into an HTML location with the assumption that the browser will treat everything as data. When embedding JSON into a script block or HTML attribute, follow the rules for that context.

Ideally, fetch JSON via an API and parse it with response.json(). If embedding data into HTML is mandatory, use a serializer or framework helper that supports safe JSON embedding, escape characters capable of terminating a script element such as the less-than sign in script-closing sequences, and avoid manual string concatenation.

### 5.3. Do Not Use eval

Do not use eval, the Function constructor, or similar mechanisms to parse JSON. Use JSON.parse or response.json() and handle parse errors. eval turns data into code and unnecessarily expands the attack surface.

### 5.4. URLs from JSON

If a response contains URLs provided by users or partners, the frontend must validate the scheme and destination before navigating or creating links. Avoid assigning untrusted URLs to executable sinks such as javascript URLs. Use a host or scheme allowlist if the use case requires it.

## 6. Content-Type and HTTP Response Headers

### 6.1. Content-Type

JSON APIs should return an appropriate Content-Type, typically application/json. Do not return JSON as text/html just because an older client expects it. Accurate Content-Type helps browsers and intermediaries interpret responses in the intended format.

### 6.2. X-Content-Type-Options

The following headers can be used:

~~~http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
~~~

nosniff instructs the browser not to MIME-sniff content in supported contexts. It complements an accurate Content-Type; it does not replace output encoding or authorization.

### 6.3. Content Negotiation

If an API supports multiple representations, validate the Accept header and return the proper content type. Do not let an endpoint switch from JSON to HTML or another format without an explicit contract.

If the requested representation is unsupported, return an appropriate error. Do not silently return an HTML login page to an API expecting JSON, as the frontend may fail to parse it or mishandle it.

### 6.4. Response Status Codes

Use status codes consistently:

- 200 for successful requests with a response body.
- 201 when a resource is created.
- 202 when a task is accepted for asynchronous processing.
- 204 on success with no response body.
- 400 for requests invalid against the contract.
- 401 when credentials are missing or invalid.
- 403 when authenticated but lacking sufficient permissions.
- 404 when a resource does not exist or policy restricts disclosing existence.
- 429 when rate limits are exceeded.
- 5xx for server errors.

Do not return 200 with inconsistent business-error bodies if clients rely on status codes for handling.

## 7. CORS, CSRF, and JSON Hijacking

### 7.1. What Is CORS?

Cross-Origin Resource Sharing (CORS) is a browser mechanism that determines whether JavaScript from one origin is allowed to read responses from another origin. CORS primarily governs response sharing for browsers; it is not an authentication mechanism and does not prevent all cross-site requests from being sent.

### 7.2. Configuring CORS

- Allow only necessary origins.
- Do not reflect an arbitrary Origin into Access-Control-Allow-Origin.
- Do not use wildcard origins with credentialed requests.
- If credentials are permitted, specify exact origins and control cookies.
- Allow only necessary methods and headers.
- Return Vary: Origin when the response depends on Origin.
- Control preflight handling and do not treat preflight as authorization.
- Do not allow testing environment origins to access production data.

CORS policies should be reviewed whenever adding a frontend, partner domain, or new subdomain.

### 7.3. CSRF with Cookie Authentication

If the browser automatically sends cookies to authenticate API calls, state-changing requests may be vulnerable to CSRF. Apply CSRF tokens or equivalent controls, appropriate SameSite cookies, and Origin/Referer checks per policy.

Do not rely on CORS as the sole CSRF defense. Certain simple requests can be sent cross-site even if JavaScript cannot read the response. The server must still verify state-changing requests.

### 7.4. JSON Hijacking

JSON hijacking refers to historical issues involving how browsers handle sensitive JSON responses in certain cross-site contexts, particularly GET endpoints returning arrays or data accessible via cookies. Modern browsers have changed many mechanisms, but APIs still need to check their client threat model and cookie policies.

Controls:

- Do not return sensitive data to requests without valid authorization.
- Use CSRF protection appropriate for cookie-authenticated APIs.
- Avoid JSONP for private data.
- Do not rely on anti-JSON-hijacking prefixes as the sole defense.
- Set proper Content-Type and never return sensitive JSON as executable JavaScript.
- Review SameSite cookies and CORS according to the architecture.

### 7.5. JSONP

JSONP wraps data inside a JavaScript function call and can execute when loaded via a script tag. Do not use JSONP for sensitive APIs. Prefer properly configured CORS with standard JSON responses and appropriate authorization.

## 8. Caching and Sensitive Data

JSON responses can be stored in browser caches, reverse proxies, CDNs, API gateways, or service workers. Incorrect cache keys or policies can cause one user's data to be served to another user.

### 8.1. Cache-Control

For responses containing sensitive or per-user data, consider:

~~~http
Cache-Control: private, no-store
~~~

no-store instructs caches not to store the response per HTTP semantics. private prevents shared caches from storing the response. For cacheable public data, set an explicit max-age and policy.

Do not use a single cache header across all endpoints. Classify responses by sensitivity and personalization.

### 8.2. Shared Caches and CDNs

If a response is cached in a shared cache, the cache key must reflect the factors that influence the representation. However, do not rely on complex cache keys to protect private responses if shared caching can be disabled.

Verify:

- Whether the CDN caches Authorization responses.
- Whether cookies are included in the cache key.
- Which query parameters affect content.
- Whether the Vary header is accurate.
- Purging when permissions or data change.
- Whether service workers store sensitive responses.

### 8.3. ETag and Conditional Requests

ETags allow clients to cache representations and send If-None-Match. For private data, ETags do not replace authorization. The server must check permissions before returning 304 or confirming the representation remains valid for the current user.

Avoid predictable ETags or ETags used as bearer secrets. Do not include sensitive data in an ETag.

### 8.4. Caching and Tokens

Do not place access tokens, refresh tokens, or session secrets in response bodies for clients to cache arbitrarily. If an API returns credentials per a use case, explicitly define storage location, lifetime, and caching policy.

## 9. Safe Error Responses

Error responses are also JSON output and can leak information.

### 9.1. Do Not Return Internal Details

Avoid returning:

- Stack traces and exception classes.
- SQL queries, table names, and database connection details.
- Filesystem paths, internal hostnames, and IPs.
- Secrets, tokens, cookies, or keys.
- Debug configurations and unnecessary dependency versions.
- Data of objects the caller is not permitted to view.

### 9.2. Consistent Error Structure

A structure following Problem Details for HTTP APIs can be used, with type, title, status, detail, and instance where appropriate. Detail should contain only information needed by the client; internal error codes and correlation IDs help support inspect logs.

Illustrative example:

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid request",
  "status": 400,
  "detail": "One or more fields do not meet requirements.",
  "instance": "/v1/profile"
}
~~~

Do not return sensitive input values in error messages. Do not reflect user-submitted content without encoding when the frontend displays errors.

### 9.3. Enumeration

Different errors can reveal whether an account, email, or resource exists. For sensitive endpoints, consider consistent responses to reduce enumeration while still supporting valid handling.

Do not mask every error with a single generic status if that prevents the client from handling it; define the boundary of information permitted to be disclosed.

## 10. Pagination, Filtering, and Large Responses

List endpoints often return many records. Without limits, responses can expose broad datasets or exhaust resources.

### 10.1. Page Size and Limits

- Set default and maximum page sizes.
- Limit the number of filters, sorts, and field selections.
- Do not let clients request unlimited full datasets.
- Limit the depth of nested relations.
- Enforce authorization on every record.
- Use streaming or export jobs for large datasets.
- Limit query execution time and response size.

### 10.2. Cursor Pagination

Cursors can encode the continuation position in a result set. Cursors must be generated and verified on the server; they should not contain sensitive data or arbitrary permissions.

Bind cursors appropriately to filters, sorts, tenant, and principal. If a client modifies a cursor, the server must reject it or handle it per contract. An opaque cursor does not replace per-record authorization.

### 10.3. Field Selection

Some APIs allow clients to choose fields. This feature must be controlled because it can create access paths to internal properties.

Only permit fields on an allowlist by role and use case. Do not use reflection to serialize any requested property. Field selection must not bypass field-level authorization.

### 10.4. Nested Responses

Nested objects reduce request counts but can create overly broad responses. Limit included relations, nesting depth, and nested record counts. Check permissions on each relation; read access to a parent does not automatically grant read access to all child objects.

## 11. Compression and Side-Channels

HTTP compression reduces bandwidth but can introduce side-channel risks in certain designs. If a response contains a secret while simultaneously reflecting attacker-controlled input within the same compression context, compressed response lengths can leak information across repeated observations.

Assess:

- Does the response contain CSRF tokens, secrets, or authentication data?
- Can an attacker control reflected content within the same response?
- Can response sizes be observed across multiple requests?
- Is compression necessary for that endpoint?

For sensitive responses at risk, consider disabling compression or separating secrets from attacker-controlled data. TLS protects content in transit but does not eliminate all size-based side-channels.

Do not disable compression system-wide mechanically; evaluate by response type and observability.

## 12. Versioning and Compatibility

JSON response contracts evolve as fields are added, changed, or removed. Breaking changes can cause clients to misprocess data, display incorrect data, or inadvertently bypass controls.

Manage:

- API versions or schema versions.
- Rules for adding optional fields.
- Deprecation and removal processes for fields.
- Enum and default value changes.
- Numeric types, dates/times, and nullability.
- Legacy clients and transition periods.
- Contract tests between producers and consumers.

Do not alter a field's meaning while keeping its name and type if clients may rely on old semantics. Changes to sensitive data or permission fields require a security review.

## 13. Logging, Monitoring, and Privacy

### 13.1. Events to Record

- Endpoint, method, status code, and correlation ID.
- Verified actor, client, and tenant.
- Response schema/version and representation type.
- Field-level authorization decisions at the necessary level.
- Cache status, CORS decisions, and response size.
- Error category and processing duration.
- Events exporting or returning sensitive data.
- Changes to response DTOs, serializers, or policies.

Do not log entire response bodies by default. JSON can contain PII, financial data, access tokens, or customer records. If evidence must be stored, use access-controlled storage, redaction, and explicit retention.

### 13.2. Signals Requiring Alerts

- Responses containing sensitive fields outside the schema.
- One user accessing a large volume of objects or other tenants.
- Sudden spikes in response size.
- APIs serving personal data via shared caches.
- Out-of-process changes to the CORS allowlist.
- Error responses containing stack traces or internal paths.
- A client repeatedly requesting unauthorized fields or relations.
- Unusual 304 rates or cache hits on personalized endpoints.
- Browser reports or telemetry detecting DOM XSS tied to API data.

### 13.3. Data Exposure Incident Response

1. Identify the endpoint, fields, tenant, actor, and time window.
2. Preserve logs, response schema/version, cache configuration, and access evidence.
3. Disable or restrict the exposed endpoint/fields if necessary.
4. Purge caches or CDNs within scope; check browser/service worker caches if applicable.
5. Assess affected users and data.
6. Revoke credentials if the response exposed tokens or secrets.
7. Fix the DTO, authorization, serializer, or cache policy.
8. Retest using principals across multiple roles/tenants.
9. Update the inventory and response contract review process.

## 14. Scoped JSON Response Testing

Testing must explicitly define APIs, endpoints, environments, roles, tenants, data types, and clients. Use only approved test accounts and synthetic data.

| Category | Case to verify | Expected result |
|---|---|---|
| Field allowlist | Responses per role | Only permitted fields present |
| Sensitive data | Password hashes, tokens, secrets, internal notes | Do not appear |
| Object authorization | Querying unauthorized objects | Rejected or not disclosed per policy |
| Tenant isolation | Lists/details with another tenant's data | No cross-tenant records |
| Property authorization | User can view object but not sensitive field | Field omitted or masked per policy |
| Serialization | Special characters, Unicode, null, and large numbers | Valid JSON, consistent semantics |
| Browser rendering | Data inserted into DOM | Untrusted text not interpreted as HTML/script |
| Content-Type | JSON endpoints | application/json and appropriate headers |
| CORS | Unauthorized origin or credentialed request | Read access not granted outside policy |
| CSRF | Cookie-authenticated state-changing requests | CSRF controls enforced |
| Cache | Private responses via CDN/proxy/browser | Not misdelivered by shared cache |
| Error response | Parser/database/authentication errors | No stack trace or internal data disclosed |
| Pagination | Page size, cursor, and field selection | Enforced limits, bound cursors |
| Resource limits | Large or deeply nested responses | Safely bounded |
| Compression | Secrets alongside attacker-controlled content | Side-channel evaluated |
| Logging | Responses containing PII/tokens | Raw bodies or secrets not logged |
| Versioning | Legacy clients and new schemas | Compatible per contract |

### 14.1. Post-Change Testing

Re-evaluate when:

- Adding fields, nested relations, or new endpoints.
- Changing serializers, DTOs, or ORM mappings.
- Changing role, tenant, or field-level policies.
- Changing CORS, cookies, CSRF, or authentication.
- Enabling CDN, caching, ETags, or service workers.
- Adding field selection, filtering, exports, or pagination.
- Changing error handlers or API versions.
- Changing how the frontend inserts JSON into the DOM.

Each finding must link the endpoint, field, actor, tenant, schema version, evidence, owner, and re-verification results.

## 15. Example: JSON Response for Customer Profiles

Suppose an application has an API returning profile information. End users can view their personal information; support agents can view a restricted set of fields when carrying out a valid task.

### 15.1. Role-Based Contracts

The response for users may include:

- Profile ID.
- Display name.
- Verified email.
- Language.
- Avatar image.

The response for support agents may additionally include account status and creation timestamp, if policy permits. Do not return password hashes, reset tokens, internal risk scores, or private notes.

### 15.2. Processing Flow

1. Authenticate the principal and determine the tenant.
2. Query the profile within tenant scope and ownership relations.
3. Determine role/use case and field policy.
4. Map data to a dedicated DTO.
5. Serialize using a standard JSON serializer.
6. Return Content-Type application/json and an appropriate cache policy.
7. Frontend parses JSON and renders text via safe bindings.
8. Record audit events without storing raw response bodies.

### 15.3. Layered Controls

| Layer | Control |
|---|---|
| Identity | Principal and tenant context verified |
| Authorization | Object-level and property-level policies |
| DTO | Use-case field allowlist |
| Serialization | Standard serializer, clear types and formats |
| HTTP | Content-Type, nosniff, status, and cache policy |
| Browser | Parse JSON, text binding, avoid arbitrary innerHTML |
| Cross-origin | CORS allowlist and CSRF controls when using cookies |
| Operations | Audit, redaction, monitoring, and cache purge |

### 15.4. Expected Outcome

Users receive only fields belonging to their profile and permissions. Support agents receive only fields needed for their task. The frontend does not interpret text data as script. Private responses are not stored or served by shared caches to other users.

## 16. Common Pitfalls

- **Serializing entire domain objects:** accidentally returning internal fields or unnecessary relations.
- **Letting the frontend filter sensitive data:** fields sent over the network can still be inspected.
- **Enforcing permissions in the UI but not the API:** endpoints can be called directly.
- **Checking permissions only on the parent:** nested relations may belong to another tenant.
- **Manually concatenating JSON strings:** causes escaping errors or invalid structure.
- **Treating JSON as HTML-safe:** placing JSON into innerHTML or script contexts unsafely.
- **Using eval to parse responses:** turns data into code.
- **Returning JSON under the wrong Content-Type:** browsers/intermediaries may interpret it unexpectedly.
- **Configuring CORS to reflect every Origin:** expands response read access outside policy.
- **Treating CORS as CSRF protection:** requests can still be sent even if responses cannot be read.
- **Caching private responses at the CDN:** one user's data can reach another user.
- **Returning detailed errors:** leaks schemas, paths, queries, or secrets.
- **Not limiting pagination:** enables broad data extraction and heavy load.
- **Logging full responses:** creates uncontrolled copies of sensitive data.
- **Using ETags instead of authorization:** conditional requests still require permission checks.

## 17. JSON Response Review Checklist

- [ ] Each endpoint has an explicit response contract and owner.
- [ ] Response DTOs are separated from domain/ORM entities.
- [ ] Fields are allowlisted by role, tenant, and use case.
- [ ] Password hashes, tokens, secrets, internal notes, or unnecessary data are not returned.
- [ ] Object-level and property-level authorization are enforced on the server.
- [ ] Nested relations are checked separately for permissions and tenant.
- [ ] JSON is produced using a standard serializer, not manual string concatenation.
- [ ] Numeric types, timestamps, nullability, and enums have clear semantics.
- [ ] Browsers parse JSON using standard parsers, never eval.
- [ ] Data displayed in the DOM is encoded according to context.
- [ ] JSON is not inserted into HTML/script contexts via string concatenation.
- [ ] Content-Type is application/json and nosniff is considered.
- [ ] CORS uses an allowlist; credentialed requests never combine with wildcard origins.
- [ ] CSRF is handled if the API relies on cookie authentication.
- [ ] JSONP is not used for sensitive data.
- [ ] Cache-Control is appropriate; private responses do not enter shared caches.
- [ ] ETags/304 do not bypass authorization.
- [ ] Error responses do not disclose stack traces, secrets, or unauthorized data.
- [ ] Pagination, field selection, nesting depth, and response size have limits.
- [ ] Compression side-channels are evaluated for sensitive responses.
- [ ] Logs provide traceability without storing raw responses or unnecessary PII.
- [ ] Contract and security tests are executed after changes.

## Conclusion

The JSON response is a data boundary flowing from the server to browsers or other consumers. A secure response must return the right fields to the right principal, tenant, and use case; serialize via standard libraries; use appropriate Content-Type, caching, and CORS; and ensure the browser handles data according to context. CORS does not replace authorization or CSRF protection, JSON serialization does not replace output encoding, and caching does not replace permission checks. When response contracts, field policies, browser handling, logging, and testing are managed together, organizations can reduce data leakage, XSS, and cross-tenant access through output APIs.
