# Testing Output from Database Data and External Services

Data retrieved from a database or external service is often assumed to be "already validated" or "already handled by another system." That assumption is not enough to treat the data as trustworthy. A database may hold user-submitted content from years ago, imported records, rows modified by another workflow, or values stored before current validation rules existed. External services can return out-of-schema payloads, data controlled by other users, unexpected redirects, or malicious content.

Within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, this lesson belongs to the **Output Testing** chapter and focuses on testing data sourced from databases and external services as it flows to output sinks. The goal is to verify that data remains properly controlled at the point of use: HTML/DOM, URLs, JSON, logs, files, messages, or downstream APIs. Testing must trace the full data path from source to sink, verifying authorization and field exposure, context-aware encoding, service contracts, resource limits, and error handling.

## 1. Why Database Data Is Not Implicitly Trusted

A database is a storage layer, not a safety boundary for every subsequent use. A value may be validly stored for one business purpose yet become dangerous when interpreted in a different context.

For example:

- A display name containing HTML-meaningful characters may be safe when rendered as a text node yet dangerous if passed to `innerHTML`.
- Rich text stored from an editor may have gone through an older sanitizer; the sanitizer policy may have evolved or the library may have newly discovered bypasses.
- A URL stored in a configuration table may point to a scheme or host that is no longer permitted.
- A filename stored in the database may contain path separators or control characters if the record was imported from a legacy system.
- Comment content may contain CR/LF and forge log entries if concatenated directly into a log line.
- A `role` field stored in the database may be used for access decisions without checking current authorization.
- A record may have been created by a broad-privilege service account and later displayed to an actor lacking permission to view every field.

Data sources that must be treated as untrusted or re-verified:

| Source | Why Testing Is Required |
|---|---|
| User-created records | Content may contain characters or structures unsafe for output sinks. |
| Records imported from CSV/legacy systems | May violate current validation and schemas. |
| Database replicas/caches/search indexes | May lag, omit fields, differ in schema, or hold stale data. |
| Records updated by batch/jobs | May bypass the current API processing path. |
| Stored rich HTML | Sanitizer version or allowlist may be outdated. |
| Admin-entered metadata | Admin privileges do not make content safe for every parser context. |
| Data written by other services | Other services may have bugs, be compromised, or interpret contracts differently. |

Never cite "already stored in the database" as proof that data is encoded for HTML, URLs, JavaScript, or SQL. Output encoding must match the active sink and happen at the point of output.

## 2. Why External Service Responses Are Not Implicitly Trusted

Even a service within the same organization represents a separate trust boundary. It may have a different release cadence, different dependencies, different permissions, and different validation logic. An external third-party service can also alter payloads, domains, certificates/configurations, or behavior outside the consumer's control.

Scenarios to test:

- Successful HTTP status with an out-of-schema body or missing fields.
- Response whose `Content-Type` mismatches the body.
- Overly long string fields, oversized collections, or deeply nested structures.
- Service returning URLs controlled by its own users.
- Responses containing HTML, Markdown, SVG, or renderable content.
- Error bodies containing stack traces, internal paths, tokens, or personal data.
- Redirects sending the client to hosts outside the allowlist.
- Responses experiencing timeouts, partial reads, compression expansion, or malformed encodings.
- API versions changing enums, nullability, defaults, or semantics.
- Service returning another tenant/actor's data due to a provider-side authorization bug.

TLS authenticates the transport channel and endpoint identity per configuration; it does not prove response contents match the contract or are safe for HTML, shells, URLs, or logs. Consumers must still validate schemas, semantics, authorization, and output contexts.

## 3. Source-to-Sink Testing Model

A thorough output test tracks data across each step:

~~~text
Database record / external response
              |
              v
        Parse / deserialize
              |
              v
      Validate contract + limits
              |
              v
      Authorize actor / resource
              |
              v
     Map to response/view model
              |
              v
       Encode for final context
              |
              v
       HTML / JSON / URL / log
              |
              v
       Assert actual output
~~~

Tests must determine:

1. Where does the data originate and who can modify it?
2. Which schema/version is used to read the data?
3. What validation and authorization run after loading?
4. Is the data mapped to an allowlisted DTO/view model?
5. Which parser/context is the final sink?
6. What encoding, sanitization, or parameterization is applied?
7. Does the test observe actual output rather than inspecting only internal objects?

Do not assume data was safely handled by another service. Even if a producer runs a sanitizer, the consumer must understand its own output context; a string sanitized for HTML display cannot automatically be used in JavaScript, URLs, or SQL.

## 4. Distinguishing Validation Testing from Output Encoding Testing

These test categories answer different questions:

| Category | Question | Example Assertion |
|---|---|---|
| Input/data validation | Does data match schema, types, ranges, and business rules? | Record status belongs to an allowed enum; response contains required fields. |
| Authorization | Is the actor permitted to read the resource and each field? | Tenant A user receives no records or fields belonging to Tenant B. |
| Canonicalization | Are equivalent representations handled consistently? | Unicode/paths/URLs are normalized per contract before policy checks. |
| Sanitization | Does rich content contain only permitted structures? | Post-sanitization DOM has no out-of-allowlist tags/attributes/URLs. |
| Output encoding | Is the value interpreted purely as data in the final sink? | HTML text creates no elements; JSON parses cleanly; logs cannot be forged. |
| Resource controls | Does the payload stay within budget? | Oversized/deep responses are rejected prior to deep processing. |

A record can pass validation yet still require output encoding. A service response can pass schema validation yet still contain a disallowed URL. Sanitized content may still need re-encoding if placed into an attribute or another context. Tests must not collapse these mechanisms into a single "input is valid" assertion.

## 5. Preparing Provenance-Tagged Data Fixtures

Fixtures should represent realistic sources and states:

- Newly created records from the current API.
- Legacy records created before current policies took effect.
- Records imported from external systems.
- Records updated by background jobs.
- Successful, empty, and partial responses from external services.
- Responses matching old and new schema versions.
- Data containing Unicode, quotes, delimiters, and control characters.
- Valid rich content alongside rich content containing out-of-allowlist elements.
- Deleted, archived, or cross-tenant records.

Never use real production data as fixtures if it could contain secrets or personal information. Use synthetic data, fake markers, and IDs meaningful only in tests. Fixtures should document the simulated source and schema version so others understand which path the test protects.

### 5.1. Test Marker Set

Non-executing markers can verify encoding and redaction:

~~~text
<tag-marker>plain text</tag-marker>
quote-marker: " ' & >
url-marker: https://example.invalid/path?q=a&next=b
line-marker: first-line / second-line
unicode-marker: Tiếng Việt – café – 😀
long-marker: [controlled-length repeated string]
~~~

Markers exist solely to observe how outputs are serialized/encoded; scripts do not need to execute and real hosts must not be called. For URLs, use test-reserved domains like `example.invalid` without making network requests. For CR/LF, construct fixtures in test code and confirm log records maintain valid structure.

## 6. Testing Database Data Rendered as HTML

When pulling database data to render HTML, verify:

- Text fields render via text nodes or template auto-escaping.
- Attribute values are encoded for the HTML attribute context, with code-controlled attribute names.
- URL fields have their schemes and origins parsed/validated before placement in `href`/`src`.
- Rich HTML is sanitized under the current policy if markup is genuinely permitted.
- Raw/unescaped template modes never receive unclassified database data.
- No internal fields or other tenants' data appear in the DOM.
- Cached template fragments never reuse output encoded for a different context.

For instance, a test can save a marker to the database, hit the profile page endpoint, and inspect the HTML response:

~~~java
@Test
void profileNameIsRenderedAsText() throws Exception {
    repository.save(new Profile("profile-1", "<tag-marker>"));

    mockMvc.perform(get("/profiles/profile-1"))
        .andExpect(status().isOk())
        .andExpect(content().string(
            org.hamcrest.Matchers.containsString("&lt;tag-marker&gt;")
        ));
}
~~~

This illustrates a specific HTML template/serializer behavior. Stronger assertions parse the HTML response and verify the marker is a text node without creating a `tag-marker` element. If the template engine uses another valid encoding representation, test DOM semantics rather than locking onto a single entity string.

### 6.1. Testing Stored Rich HTML

If the database stores rich HTML:

1. Build fixtures reflecting both old and current policies.
2. Run the data through the deployed sanitizer version.
3. Parse the output into a DOM within the test.
4. Check tags, attributes, URL schemes, and namespaces against the allowlist.
5. Verify no event handlers, `srcdoc`, or out-of-policy resource URLs exist.
6. Confirm the output is not concatenated with raw fragments post-sanitization.

Do not compare only output strings against snapshots. Browser parsing and DOM mutations can behave differently than string inspection suggests. For rich content, tests should inspect the final DOM inside a real parser context.

## 7. Testing Database Data Returned as JSON

Database data serialized into JSON requires checking:

- Response DTOs contain only fields permitted for exposure.
- Authorization is enforced at both resource and field levels.
- Missing/null/default fields preserve contract semantics.
- Strings with quotes, backslashes, newlines, and Unicode serialize accurately.
- Numbers, decimals, timestamps, and enums preserve exact types/formats.
- Arrays/objects stay within published limits.
- Lazy relationships or entity graphs do not inadvertently expose extra data.
- Error paths never return entities, SQL, or exception objects.

Never serialize ORM entities directly if they contain password hashes, internal flags, tenant metadata, or relationships not meant for the caller. Use allowlisted response DTOs and explicit mapping.

Response field test example:

~~~java
mockMvc.perform(get("/api/v1/profiles/profile-1")
        .accept("application/json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.displayName").value("<tag-marker>"))
    .andExpect(jsonPath("$.passwordHash").doesNotExist())
    .andExpect(jsonPath("$.internalNotes").doesNotExist());
~~~

JSON serializers are allowed to keep less-than characters literal inside valid JSON strings. Do not demand HTML escaping in JSON responses merely because data contains those characters; if the client places values into HTML, the client must use safe DOM/text sinks. Test JSON parsing and schemas rather than confusing JSON encoding with HTML encoding.

## 8. Testing Database Data Used for URLs or Redirects

URLs stored in the database may have been entered by admins, imports, or users. Before using them as links or redirects:

- Parse the URL using standard libraries.
- Allowlist schemes per use case.
- Compare exact hostname/origin, including port when applicable.
- Handle userinfo, IDN, trailing dots, relative URLs, and scheme-relative URLs.
- Enforce redirect policies; never trust a redirect target merely because it lives in the database.
- Encode query/path components using a URI builder.
- When rendering in HTML, additionally encode for the attribute context.

Test values:

| Stored Data | Expected Behavior |
|---|---|
| Valid internal relative path | Accepted if contract allows. |
| Allowlisted HTTPS origin | Accepted per policy. |
| Unusual scheme | Rejected. |
| Host resembling a trusted host | Rejected. |
| URL containing userinfo or out-of-policy port | Rejected. |
| Scheme-relative URL | Handled per policy, never implicitly trusted. |
| Query containing delimiters | Components encoded; no unintended parameters injected. |
| Redirect chain to another host | Re-validate each hop or reject. |

If the server uses a database URL to fetch data, that is also a server-side request requiring SSRF controls: DNS/IP validation, blocking disallowed IP ranges, checking redirects, bounding response bytes/time, and egress network controls. Testing URL output in a browser is not enough to prove backend fetches are safe.

## 9. Testing Database Data Written to Logs

Database values may contain CR/LF, tokens, PII, or long strings. When logging:

- Select only fields needed for diagnostics.
- Redact secrets and personal data before the first sink.
- Use structured logging rather than string concatenation.
- Bound field lengths and total event bytes.
- Never use raw user values as metric labels.
- Never log full ORM entities or exceptions containing queries/parameters.
- Inspect logs after formatting and collection, not just objects passed to the logger.

Test with fake markers to verify:

1. Secret markers never appear in log output.
2. CR/LF cannot forge log records.
3. Overlong fields are truncated or dropped observably per policy.
4. Correlation IDs and error codes remain sufficient for investigation.
5. No cross-tenant data or internal fields leak.

Never log raw database rows to debug an output issue. If deeper evidence is needed, use a scoped, time-bounded capture mechanism with separate access controls and auditing.

## 10. Testing Responses from External Services

Consumers must test both normal and abnormal responses from dependencies. Mock services should be able to return:

- Success status code with valid schema.
- Success status code with out-of-schema body.
- Error status code with a huge error body or internal details.
- `Content-Type` mismatching the body.
- Empty or partial body.
- Timeouts and connection resets.
- Redirects to disallowed hosts.
- Responses with small compressed size yet huge decoded size.
- String/array/depth fields exceeding limits.
- Old schema versions, new enums, or changed nullability.

Do not mock services by returning pre-built Java objects alone. Run integration tests through the real HTTP client, serializer/deserializer, and response validator to catch media type, charset, parsing, and redirect bugs.

### 10.1. Testing Contracts Before Mapping Data

Consumer flow should:

1. Select endpoints from trusted configuration.
2. Send requests with appropriate authentication and timeouts.
3. Check status, `Content-Type`, and `Content-Encoding`.
4. Bound response bytes before or during reading.
5. Parse according to supported media types.
6. Validate schema/version, required fields, types, ranges, and unknown-field policy.
7. Map explicitly to internal DTOs.
8. Check business invariants and authorization within your own system.
9. Pass only mapped data to output sinks with appropriate encoding.

Never deserialize arbitrary responses into domain entities or behavioral object graphs. Parse into concrete DTOs/schemas; never let external responses dictate which classes/types get instantiated.

### 10.2. Example External Service Test with a Mock HTTP Server

Conceptual example with a mock server:

~~~java
@Test
void rejectsPartnerResponseWithUnexpectedContentType() {
    partnerMock.stubFor(get("/v1/customer/123")
        .willReturn(ok("{\"name\":\"Example\"}")
            .withHeader("Content-Type", "text/html")));

    assertThrows(PartnerContractException.class,
        () -> partnerClient.loadCustomer("123"));
}
~~~

Mock server APIs vary by the project's chosen library. What matters is that responses traverse the real HTTP client and the consumer rejects mismatched media types per contract rather than guessing parsers from the body.

## 11. Testing External Service Data Rendered as HTML

External services may return descriptions, display names, notifications, article content, or status messages. Even over TLS and authentication, contents must follow HTML context rules:

- Text fields are rendered via `textContent` or template auto-escaping.
- HTML fields are rendered only when the contract defines them as rich content and sanitization runs at the proper boundary.
- URL fields have schemes/origins validated and are encoded when placed in attributes.
- Never use response strings as script sources, event handlers, or CSS.
- Never let remote services pick template names, tag names, or attribute names.
- Never pass response text to `innerHTML`.

Test external responses containing markers like `tag-marker` and confirm the final DOM has only text. For rich content, use fixtures with both valid and out-of-allowlist tags/attributes; inspect output DOM per policy. Test cases where the service returns HTML even though the contract allows only plain text.

Never treat `Content-Type: text/html` as proof content is safe. Media types describe representation, not whether HTML was sanitized. If the consumer does not expect rich HTML, reject it or render it as plain text.

## 12. Testing External Data Used for Links, Fetches, or Resource URLs

External services may return `avatarUrl`, `documentUrl`, `callbackUrl`, `imageUrl`, or redirect targets. Those fields may be controlled by the provider's users.

For links in browsers:

- Parse URLs and allowlist schemes.
- Specify allowed origins or permit only relative URLs.
- Encode URL components when constructing queries/paths.
- Encode HTML attributes when rendering `href`/`src`.
- Use appropriate `rel` attributes when opening new tabs and never let URLs control script sources.

For backend fetches:

- Fetch only configured hosts/origins.
- Validate DNS resolution and IP addresses per SSRF policy.
- Re-validate redirect destinations or disable automatic redirects.
- Bound response size, timeout, decompression, and content type.
- Block access to loopback, link-local, private networks, or metadata endpoints unless explicitly allowlisted.
- Never send application credentials to URLs supplied by external services.

Test valid URLs, disallowed schemes, look-alike hosts, IP literals, redirect chains, and oversized responses. Use mock DNS/HTTP or network sandboxes; never call real internal endpoints in security tests.

## 13. Testing External Responses in JSON and XML

JSON/XML from external services must be parsed and validated prior to mapping:

- Check `Content-Type` and charset.
- Reject malformed syntax and out-of-contract trailing data.
- Enforce duplicate JSON key policies.
- Bound body bytes, depth, token/node count, array size, and string length.
- Check numeric precision, timestamps, enums, and nullability.
- For XML, disable unnecessary DTDs/external entities/XInclude.
- Never fetch external schemas or entities from URLs inside documents.
- Never let responses control class types or deserialization gadgets.
- Never pass raw error bodies into client responses.

If a service returns XML when the consumer only supports JSON, never fall back to an XML parser. Return a clear dependency contract error and log redacted metadata.

## 14. Testing Database/Service Data Entering Output APIs

An API may aggregate data from multiple sources and return it to clients. Tests must verify:

- Response DTOs use field allowlists.
- Object-level and field-level authorization are enforced for the current actor.
- Tenant scoping is never dropped when joining tables or calling external services.
- Dependency fields are never trusted as permissions or authentication status.
- Null/missing/default values map properly per API contract.
- Error mapping never echoes internal error bodies.
- `Content-Type` and serializers match the response representation.
- Cache keys and cache policies never mix data across users/tenants.

A common mistake occurs when an external service returns `isAdmin`, `ownerId`, or `tenantId`, and the application relies on them directly for authorization decisions. Those fields may be informational reference data, not authoritative state. Authority must come from the authentication source and policies of the system responsible for the resource.

### 14.1. Testing Caches and Stale Data

Caches or search indexes can retain records from before a policy changed. Test:

- Records cached before a user's permissions were revoked.
- Services returning stale responses or outdated versions.
- Cache keys missing tenant/user scope.
- Tenant A data served to Tenant B.
- Previously sanitized HTML rendered after sanitizer policies tightened.
- Caches holding URLs/resources since removed from allowlists.

Authorization should be evaluated at access time or under a caching model with clear invalidation/authorization semantics. Never treat a cache hit as proof that a user still holds access.

## 15. Testing File Exports and Downloads from External Sources

Database or external service data may be exported as CSV, PDF, XML, archives, or downloadable files. Test:

- CSV cells starting with characters that spreadsheets may interpret as formulas.
- Filenames built from bounded metadata rather than raw paths.
- Proper `Content-Type` and `Content-Disposition`.
- File size, page count, record count, and generation time staying within budget.
- PDF/HTML templates encoding fields for the right context.
- Archives containing no path traversal, symlink escapes, or excessive entry counts.
- External service content never embedded raw into HTML/SVG/PDF templates.
- Files downloadable only by authorized actors and not cached by public CDNs outside policy.

When exporting CSV for spreadsheets, enforce a formula-injection defense policy tailored to target consumers; standard CSV quoting alone does not always stop spreadsheets from evaluating cells as formulas. Test exported files with an appropriate parser/consumer rather than inspecting CSV strings alone.

## 16. Testing Output from Messages and Background Jobs

Data from queues or jobs may originate in databases and external services yet be processed minutes or days later. Consumers must re-verify:

- Schema version and event type.
- Message size, depth, array counts, and string limits.
- Tenant/resource authorization at execution time.
- Idempotency and duplicate delivery.
- Output sinks specific to the worker: database, file, email, log, shell, or API.
- Retries/DLQs not leaking raw payloads.
- Stale events not overwriting newer states if ordering/version policies forbid it.

Never trust a message solely because it arrived from an internal topic. Topics may have other producers, DLQ replays, or stale data. Test producer identity, schemas, authorization context, and consumer side effects.

## 17. Testing Error Paths and Observability

When a database or external service fails, outputs can still leak data:

- Error responses contain no SQL, stack traces, absolute paths, tokens, or raw dependency bodies.
- Logs record error code, dependency name, request ID, duration, and chosen retry category.
- Secrets inside exception messages are redacted before the logger.
- Full response bodies or request headers are never logged.
- Correlation IDs are validated; never use user-controlled values as identities.
- Metric labels use finite enums/cardinality rather than raw URLs, emails, or IDs.
- Timeouts/retries do not trigger log floods or duplicate side effects.

Test with error fixtures containing fake secret markers and confirm markers never appear in response/log outputs. At the same time, verify error events carry sufficient metadata to locate corresponding traces.

## 18. End-to-End Source-to-Sink Test Example

A test scenario might include:

1. Save a profile with a display name containing an HTML marker.
2. Save a disallowed URL into a test configuration record.
3. Mock an external profile service returning responses with markers in descriptions and URLs.
4. Call both the HTML endpoint and JSON endpoint as an authorized actor.
5. Parse the HTML response and verify the marker is a text node; confirm links never point to out-of-policy hosts.
6. Parse the JSON response and verify schema, field allowlist, and Unicode.
7. Call endpoints as an actor from another tenant and verify zero data leaks.
8. Trigger a dependency error containing a secret marker and check response/log redaction.
9. Send responses exceeding size/depth limits and verify rejection occurs before side effects.
10. Verify metrics/logs never use raw user values as labels.

End-to-end tests require a test database and controllable mock services. Do not depend on production services or real records. Keep fixtures deterministic and store synthetic requests/responses so regressions run repeatably.

## 19. Comprehensive Test Matrix

| Source | Output Sink | Data/Condition | Expected Outcome |
|---|---|---|---|
| Database profile | HTML text | Marker containing markup characters | DOM contains only a text node. |
| Database rich content | HTML fragment | Out-of-allowlist tags/attributes/URLs | Sanitizer strips disallowed items; final DOM obeys policy. |
| Database URL field | `href`/redirect | Unusual scheme, look-alike host, redirect | Rejected; valid URLs encoded for attribute context. |
| Database entity | JSON API | Entity with internal fields | DTO exposes only permitted fields. |
| Database comment | Log | CR/LF, PII marker, and long string | Structured event, redaction, and size limits work. |
| External JSON service | HTML | Description containing markup marker | Rendered as text or sanitized per contract. |
| External service | Backend fetch | Out-of-allowlist URL/IP/redirect | Disallowed hosts/IPs are never accessed. |
| External service | JSON response | Unknown fields, duplicate keys, large numbers | Parse/contract policies enforced; no silent precision loss. |
| External XML service | XML parser | DTD/external entity/deep nesting | No external access; resource limits held. |
| External error body | Client error response | Stack trace/token/PII marker | Returns only generic error code/message and request ID. |
| DB/cache | API response | Revoked permissions or different tenant | Authorization checked; no stale unauthorized data served. |
| Queue/job | File/shell/API sink | Stale or duplicate message | Validation, idempotency, and sink controls enforced. |
| DB/external data | CSV export | Cell with formula prefix | Output obeys anti-formula-injection policy. |
| Any source | Resource limit | Oversized/deep/large collection | Controlled rejection before side effects. |

## 20. Common Testing Mistakes

| Mistake | Why It Is Insufficient | How to Improve |
|---|---|---|
| Testing data only right after input | Misses old records, imports, batches, and other services. | Test data retrieved from databases and external dependencies. |
| Trusting the database | Persistence does not certify future usage contexts. | Treat data as untrusted at the sink and encode per context. |
| Trusting internal services | Services have separate contracts/versions/owners and can fail or be compromised. | Validate responses as trust boundaries. |
| Testing only DTOs, not HTTP bodies | Misses serializer/header/template behaviors. | Verify actual output through HTTP/browser/parsers. |
| Checking only escaped strings | Does not prove browser DOM or final parsers are safe. | Parse output and assert final semantics. |
| Reusing one fixture for all contexts | Misses context-mismatched encoders. | Build separate tests for HTML, URL, JSON, logs, files, and other sinks. |
| Mocking external services with Java objects | Skips HTTP, `Content-Type`, charset, and deserialization. | Mock raw HTTP responses through the real client. |
| Testing only 200 responses | Misses malformed/error/timeout/redirect/oversized bodies. | Test success, failure, and boundary cases. |
| Checking authorization only in DB queries | Services/caches/response mappings may still leak other fields. | Test end-to-end across actor, tenant, and field levels. |
| Testing only with fresh data | Misses legacy records and outdated sanitizer policies. | Build fixtures for legacy/imported/cached data. |
| Logging full fixtures to debug | Tests can accidentally encourage logging raw payloads. | Use fake markers and verify redaction. |

## 21. Design and Review Checklist

1. Do tests cover new, legacy, imported, cached, batch, and external-service data?
2. Does each source have clear provenance/schema versions and trust boundaries?
3. Is data validated against contracts and resource limits after loading/deserialization?
4. Is authorization enforced at resource and field levels for the current actor?
5. Do DTOs/view models use field allowlists and prevent direct entity serialization?
6. Do HTML text, attributes, rich HTML, URLs, JSON, XML, logs, and files have context-specific tests?
7. Do URLs from databases/services enforce scheme/origin/redirect policies and SSRF controls for backend fetches?
8. Do external responses check `Content-Type`, charset, schema, size, depth, and timeouts?
9. Do XML parsers disable unnecessary external entities/DTDs/XInclude and are they tested?
10. Do error responses/logs strip stack traces, tokens, PII, and raw dependency bodies?
11. Are caches, replicas, and search indexes tested for stale data, tenant isolation, and revoked access?
12. Do file exports protect against formula injection, path traversal, and resource exhaustion?
13. Do messages/jobs enforce schema validation, idempotency, and output sink controls?
14. Do tests inspect the final DOM/parser/file/log rather than intermediate strings or DTOs alone?
15. Are fixtures synthetic, deterministic, and free of production secrets?

Database and external service data remain untrusted as they travel toward output sinks. Verify provenance, contracts, authorization, and resource limits after reading or receiving responses; then encode, sanitize, or serialize for the final context. Testing must follow actual processing paths and inspect the DOM, JSON/XML, URLs, files, logs, or API responses received by consumers. A stored record, a TLS-protected response, or a deserialized object never automatically proves data is safe to display or execute.
