# Fallbacks Must Not Bypass Validation or Encoding

A fallback is a mechanism that helps an application continue providing partial functionality when a data source, dependent service, or processing step fails. For example, an application may read from cache when the primary API is temporarily unreachable, use a backup replica when the main datastore is disrupted, or return a degraded response in place of a full result. This increases availability, yet also introduces an additional data path. If the fallback path skips input checks, permission checks, data validation, or output encoding, an availability failure can turn into a security vulnerability.

Within the scope of application input and output data security, the rule to uphold is: **every value used or returned, whether from the primary flow or a fallback flow, must pass through the corresponding security controls before being used**. A fallback may change the data source or result completeness; it must never alter validity conditions, access permissions, or how data is encoded.

## 1. Why Fallbacks Easily Create Vulnerabilities

The primary path is usually scrutinized carefully during design. When adding a fallback, development teams may introduce a quick shortcut branch to prevent visible errors or keep an API responding. That branch sometimes returns cached data, default values, or error messages directly without passing through the shared pipeline.

Common scenarios:

- The primary API returns schema-validated data, but when the API fails, the application uses a stale cache object without verifying schema version, tenant, access permissions, or expiration.
- The primary parser rejects malformed payloads, while the fallback branch uses a looser parser or regex extraction and continues processing.
- The primary template automatically HTML-escapes data, yet the error or fallback page concatenates strings directly into HTML.
- The primary API constructs a response DTO containing only publicly permitted fields, while the fallback serializes an entire internal object or returns a verbatim exception.
- The file-scanning service is unavailable, yet the application allows uploads or downloads as if the file had been verified.
- The primary query uses prepared statements, while the fallback branch builds SQL queries or shell commands via string concatenation.

These mistakes can lead to injection, XSS, cross-tenant access, stale data usage, internal information disclosure, or processing of unverified file contents. They are often hard to detect because they surface only during timeouts, network errors, cache misses, parser failures, or rare degraded states.

## 2. Distinguishing Errors Eligible for Fallback from Errors That Must Be Rejected

Not every error should trigger a fallback. Before designing a fallback branch, classify the root cause and define safe behavior:

| Scenario Type | Appropriate Behavior | Reason |
|---|---|---|
| Timeout or dependent service temporarily unavailable | May use an approved fallback source, followed by data and permission checks. | This is an availability error; an alternate source may satisfy the same data contract. |
| Cache miss or primary replica unreachable | May use another cache/replica if origin, scope, freshness, and permissions can be verified. | Alternate data may be stale or belong to another scope. |
| Invalid input or schema violation | Reject the request; do not switch to a fallback to continue processing. | A fallback does not turn an invalid request into a valid one. |
| Authentication or authorization failure | Reject per security policy; never try a fallback source with broader privileges. | Fallbacks must not be used to bypass identity or permission checks. |
| Malformed source data, integrity failure, or validation failure | Reject by default; use a fallback only if policy explicitly defines the case and the independent fallback is fully verified. | Corrupt data may indicate an attack, data corruption, or component mismatch. |
| Programming error or unexpected exception | Log, handle with a safe error response, and investigate; never silently turn into a success result. | Catching all exceptions and returning default data can mask security bugs. |

In particular, never use a fallback to handle validation errors on user-submitted data. For example, if a user requests a malformed resource ID, the application should not substitute a default ID and return another resource's data. That behavior both hides input errors and can cause unintended access.

Fallbacks are generally appropriate only after the request has passed syntax, type, value-domain, and initial permission checks, and when the branch-switching trigger belongs to an approved error class. Once a data source is selected, data from that source must still be parsed, canonicalized where needed, validated, and permission-checked before use.

## 3. Primary and Fallback Flows Must Share the Security Pipeline

Good design separates choosing the data source from validating and using the data. Two branches may fetch data from different sources, then converge into the exact same pipeline:

~~~mermaid
flowchart TD
    A[Receive request] --> B[Parse and check limits]
    B --> C[Validate input]
    C --> D[Authenticate and authorize]
    D --> E[Read primary source]
    E -->|Success| G[Select candidate]
    E -->|Fallback-eligible error| F[Read fallback source]
    F --> G
    G --> H[Parse per contract]
    H --> I[Canonicalize if needed]
    I --> J[Validate data and freshness]
    J --> K[Authorize on actual resource]
    K --> L[Build minimal DTO]
    L --> M[Encode / serialize per sink]
    M --> N[Return result]
~~~

Each control step serves a distinct purpose:

1. **Validate request before calling sources:** check types, lengths, formats, value ranges, and resource limits. Never let a fallback receive an invalid request.
2. **Verify identity and permissions:** establish principal, tenant, and action scope before accessing data. Using a fallback source does not change the principal or policy.
3. **Select source by classified error:** fall back only on policy-approved errors. Do not catch all errors and treat them as availability issues.
4. **Parse and canonicalize candidate:** apply the prescribed parser and representation rules to both primary and fallback data.
5. **Validate candidate:** verify schema, types, value ranges, business invariants, provenance, and freshness.
6. **Authorize on actual data:** confirm the principal has permission to view or modify the resource represented by the candidate.
7. **Construct output intentionally:** map data into a DTO or output model containing only permitted fields.
8. **Encode at the output point:** use context-appropriate serializers or output encoding. Never skip this step because data came from cache, constants, or internal sources.

If fallback data cannot be verified as meeting required conditions, the application must return a safe error or a degraded state containing no sensitive data. Maintaining availability does not mean returning untrustworthy results.

## 4. Validation Applies to Every Candidate

A candidate is data selected for further processing, regardless of whether it came from a primary API, cache, replica, config file, default value, or partner service. Define a shared contract and validate candidates after parsing:

- **Schema and types:** required fields, data types, nested structures, schema version, and unsupported fields.
- **Size and limits:** string lengths, element counts, nesting depth, byte sizes, and processing time limits.
- **Value domain:** enums, numeric ranges, identifier formats, valid states, and allowlist rules.
- **Business invariants:** cross-field relationships, permitted state transitions, totals, owners, or consistency conditions.
- **Provenance and scope:** data creator, tenant, user, or owning object.
- **Freshness:** creation time, expiration time, version, and policy allowing stale data usage.
- **Integrity:** checksums, signatures, or content identifiers if required by contract.

Do not merely check that an object is non-null or has a few fields. Cached data may be structurally valid yet belong to another tenant; replica data may have valid types yet represent revoked permissions; default values may match the schema yet conflict with current business state.

### 4.1 Cache and Stale Data

Caches are a common fallback source but carry specific risks:

- Bind cache keys to all necessary scope attributes, such as tenant, principal, or access rights, instead of sharing one key across multiple users.
- Never treat a cache key as proof of authorization. Permission checks must still run against current policy.
- Store metadata regarding creation time, expiration time, schema version, and data origin.
- Establish a clear stale-data policy: which fields may be stale, maximum allowed staleness, and when to reject.
- When permissions are revoked or data is deleted, invalidate caches and avoid serving stale copies violating policy.
- If the cache holds user-generated content, continue treating that content as untrusted data when rendering or forwarding.

### 4.2 Default Values and Fallback Configurations

Hardcoded default values in the application may be more trustworthy than network data, yet still require verification that they fit the schema and business context. A default value must never automatically grant permissions, select a tenant, widen search scope, or replace a user-requested resource identifier.

If a fallback uses local configuration, control write permissions on the config file, validate structure on load, and manage versions. Never use a single shared default across all tenants or users when that field carries permission or ownership meaning.

## 5. Fallbacks Must Not Bypass Output Encoding

Validation determines whether a candidate is permitted for use. Output encoding ensures values are interpreted strictly as data in the target context. Neither replaces the other. Already-validated data can still contain quotes, brackets, delimiters, or user-controlled content; placed into the wrong context, it can become executable syntax.

A common mistake is having the primary template auto-escape while the fallback page is built via string concatenation. Another mistake is using a JSON serializer for success responses while the error handler builds JSON by concatenating exception messages into strings. Both branches must use the same controlled rendering or serialization layer.

| Output Context | Safe Behavior for Fallback Results | Behavior to Avoid |
|---|---|---|
| HTML text | Use an auto-escaping template engine or DOM APIs like textContent. | Directly interpolating fallback data into innerHTML. |
| HTML attribute | Let the template engine encode attributes; use only fixed, safe attribute names. | Inserting data into onclick, onerror, or executable attributes. |
| URL | Parse URL, validate scheme/host/target against allowlist, encode components, and HTML-attribute-encode if placed in HTML. | Only HTML-escaping or concatenating arbitrary URLs from fallback data. |
| JavaScript | Avoid interpolating data into script code; pass data via safe JSON or DOM APIs. | Building script blocks or event handlers via string concatenation. |
| JSON | Use a JSON serializer with exact Content-Type; build DTOs with permitted fields only. | Manually assembling JSON or returning raw internal error objects. |
| SQL | Use prepared statements/query parameters for data; allowlist table or column names if dynamically chosen. | Using a separate query string in the fallback branch and concatenating input into SQL. |
| Shell/process | Invoke fixed executables via argument-array APIs; validate every argument and call permission. | Building command strings from input or error messages. |
| Log | Use structured logging, escape CR/LF per format, and mask secrets. | Logging verbatim data or exceptions that may contain tokens, cookies, and personal info. |

Output encoding must occur at the point of emission and match the exact context. Never store an HTML-escaped string in cache and reuse it in JavaScript, URLs, or JSON. Never mark data as "safe" with a global flag. If storing encoded data for a specific protocol, bind it explicitly to that context and avoid double encoding that alters content.

### 5.1 HTML and XSS in Fallback Pages

Error pages, maintenance pages, and degraded notices are also interfaces that can receive untrusted data. Values such as service names, request parameters, resource IDs, filenames, or upstream messages should never be inserted directly into HTML.

Use a template engine with auto-escaping for text and attributes, or set content via textContent. If user-generated HTML must be displayed, use a well-maintained allowlist HTML sanitizer and still place the output into the proper context. Never use regex or a handful of string replacements as a sanitizer.

### 5.2 JSON and Error Messages

Fallback APIs should return a stable error structure, such as an error code, generic message, and correlation ID. The JSON serializer handles character escaping per JSON grammar. However, serializing to JSON does not justify returning arbitrary internal fields: strip stack traces, queries, server paths, tokens, and sensitive data.

Never put raw exception messages into responses because messages can contain input, internal URLs, table names, or credentials. Write error details to controlled observability systems and return safe notices to clients.

### 5.3 Fallback URLs and Redirects

A fallback page may redirect users to a login page, status page, or alternate service. Redirect targets must be determined by trusted configuration or an allowlist. Never use client-sent URLs or URLs extracted from exceptions without parsing and checking scheme, host, port, and redirect policy.

If a URL is rendered inside an HTML link, validate the URL per policy first, then encode it for HTML attributes. URL validation and HTML attribute encoding are two distinct protective layers.

## 6. Never Lower Controls in Sensitive Workflows

In certain workflows, an insecure fallback can cause far worse consequences than temporarily withholding functionality:

- **Login and authorization:** never fall back to a default account, stale session, or broader permission policy when the identity service fails. If identity or permissions cannot be verified, deny the protected operation.
- **Payments and transactions:** never use prices, limits, or statuses stale beyond permitted windows; never auto-approve transactions when risk checks or ledgers are unavailable.
- **File upload and download:** if malware scanning or format inspection is unavailable, keep files quarantined or refuse service. Never treat "unable to scan" as "clean."
- **Archive processing:** fallback parsers must not skip path checks, symlink checks, decompressed size limits, or entry count limits.
- **Data queries:** fallback branches must preserve tenant and access filters. Never drop permission filters just to return results.
- **Process execution:** if the primary command fails, do not invoke another shell command constructed from unvalidated input. All arguments must still be validated and passed via safe APIs.

When minimum security conditions cannot be met, choose a fail-closed refusal or a degraded response containing no sensitive data. Clearly communicate which feature is temporarily unavailable so users or callers can retry per policy.

## 7. Implementation Pattern: Select Source First, Validate Candidate After

The pseudocode below illustrates falling back only for known availability errors. Once selected, the candidate always passes through shared parsing, canonicalization, validation, and authorization:

~~~text
function getAccount(request, principal):
    input = validateAccountRequest(request)
    authorizeAccountLookup(principal, input.accountId)

    try:
        rawCandidate = primaryStore.read(input.accountId)
    catch error:
        if not isApprovedAvailabilityError(error):
            raise safeServiceError()
        rawCandidate = fallbackCache.read(input.accountId)

    parsed = parseAccountAccordingToContract(rawCandidate)
    canonical = canonicalizeAccountFields(parsed)
    validateAccountSchemaAndRules(canonical)
    validateFreshnessAndProvenance(canonical)
    authorizeAccountRead(principal, canonical)

    responseDto = createPublicAccountDto(canonical)
    return jsonSerializer(responseDto)
~~~

Key properties preserved by this pattern:

- Request validation occurs before accessing either the primary or fallback source.
- Only clearly defined availability errors switch to the fallback.
- Candidate parsing or validation errors are never caught broadly and turned into success.
- Cached candidates still undergo schema, freshness, provenance, and permission checks.
- A field-restricted DTO is returned; the JSON serializer handles syntactic encoding.

In real systems, add appropriate timeouts, bounded retries, circuit breakers, cancellation, and resource limits. These mechanisms govern resilience and system load; they do not replace validation or authorization.

## 8. Safe Exception Handling and Logging

Error handlers are an output point and a potential leak point. When a fallback triggers, log the cause server-side while returning only designed content to the client.

- Catch specific exception types the application expects to handle; do not use catch-alls to mask arbitrary errors.
- Distinguish timeouts, connection errors, authentication errors, authorization errors, data errors, and programming bugs.
- Do not log full requests, headers, or exceptions if they may contain passwords, tokens, cookies, API keys, or personal data.
- Use structured logging to record error codes, source names, fallback status, processing duration, and correlation IDs.
- Escape or handle CR/LF per log format so input data cannot forge log lines.
- Do not put stack traces, internal paths, queries, or class names into public responses.
- Set alerts for unusual spikes in fallback usage, overly stale cache hits, validation failures, or simultaneous unavailability of multiple sources.

Logs should enable operations to distinguish requests served by the primary source from requests served via fallback. Never log sensitive data solely for diagnostics; use correlation identifiers and selected status metadata.

## 9. Testing Fallback Branches as Part of the Attack Surface

Testing only the happy path misses bugs that appear only when the primary source fails. Every endpoint or workflow with a fallback should have tests for the primary source, the fallback source, and unrecoverable states:

| Scenario | What to Verify |
|---|---|
| Primary source succeeds | Both request and candidate are validated; authorization and output encoding are applied. |
| Timeout and cache used | Cached candidate passes through the same pipeline; tenant, permissions, schema, and freshness are checked. |
| Cache miss | Defined status returned; no unsafe default data or permissions fabricated. |
| Fallback candidate violates schema | Rejected safely; corrupt candidate is neither serialized nor used. |
| Invalid request | Rejected before invoking fallback; invalid input is not replaced with defaults. |
| Authentication/authorization fails | Does not try fallback source with a different identity or permission set. |
| Stale data or revoked permissions | Does not return policy-violating data; cache invalidation and permission checks function. |
| Exception containing secrets | Response leaks no details; logs are masked and include a correlation ID. |
| XSS strings or control characters in data | HTML/JS/URL/JSON/logs are still handled per exact context. |
| File-scanning service fails | Files remain quarantined or rejected; never treated as verified. |
| Cascading failures and retries | No fallback loops, infinite retries, or resource exhaustion. |

Beyond functional tests, run contract tests between primary and fallback sources to verify they supply the same schema or explicitly supported versions. Security tests must confirm no branch bypasses validation, authorization, DTO filtering, serializers, or output encoding.

## 10. Review Checklist

- [ ] Classified which errors are permitted to trigger fallback and which must be rejected.
- [ ] Input is validated and requests are authorized before calling data sources.
- [ ] Fallbacks never replace invalid requests with default values to continue processing.
- [ ] Every candidate is parsed per contract and independently validated.
- [ ] Caches/replicas verify tenant, provenance, schema, freshness, and current permissions.
- [ ] Fallback data is never trusted solely because it comes from internal or locally stored sources.
- [ ] Authorization is enforced on the actual resource before returning or modifying data.
- [ ] Responses are built from field-restricted DTOs; internal objects are never serialized directly.
- [ ] HTML, JavaScript, URLs, JSON, SQL, shells, and logs are protected per exact context.
- [ ] Exceptions are not returned verbatim to clients or logged alongside secrets.
- [ ] File uploads and processing still require format, content, and scan-status verification.
- [ ] Branches for timeout, cache miss, corrupt data, revoked permissions, and repeated errors are tested.

Fallbacks only help an application recover when the alternate source meets the same security requirements as the primary flow. If a candidate cannot be verified or output cannot be encoded properly, the application must fail closed or return a degraded state containing no sensitive data. Every execution branch must preserve validation, authorization, and context-specific output encoding.