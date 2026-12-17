# Fuzzing, XSS, and Regression Testing Checklist

Input and output controls are effective only when tested along actual data paths. A validator might accept a schema while the model-binding layer performs a different type coercion; a backend might serialize JSON safely while the frontend injects the error message into HTML; a filename might pass an extension check while the storage path remains controllable; or API logs might redact tokens while the APM agent still captures the entire request body.

This guide provides a deployment checklist combining fuzzing, XSS testing, and regression testing into the release workflow. The scope covers data from HTTP requests, messages, file uploads, headers, and metadata, as well as HTML, JavaScript, URL, JSON, log, API response, and shell/process outputs. The goal is to prove untrusted data is validated, normalized, and handled in the right context at every boundary.

Fuzzing uncovers input combinations that manual tests may not anticipate. XSS testing confirms data cannot turn into unintended markup or script in browser contexts. Regression tests preserve previously discovered failure cases so that changes to code, dependencies, templates, schemas, or configurations do not reintroduce vulnerabilities.

## 1. Define Scope Before Testing

Start by inventorying the application's data ingestion and output points. Do not list only primary endpoints; include secondary paths such as webhooks, consumers, admin pages, log dashboards, email templates, file previews, and background jobs.

| Boundary | Data Sources | Items to Verify |
|---|---|---|
| HTTP request | Path, query, header, cookie, JSON, form | Parser, validation, canonicalization, size limits |
| Message consumer | Payload, producer headers, metadata | Schema, types, duplicate fields, metadata provenance |
| File upload | Filename, MIME, content, archive metadata | Storage name, actual format, parser, scanner, resource limits |
| Database read/write | User values, legacy data | Parameter binding, display encoding, migrations |
| HTML template | Names, descriptions, user-generated content | HTML text, attributes, URL attributes, rich text |
| JavaScript/DOM | API responses, state, messages, errors | DOM sinks, script contexts, JSON serialization |
| URL/navigation | Redirects, links, callbacks, image sources | URL parsing, scheme/host allowlists, component encoding |
| Log/APM | Input, exceptions, headers, trace context | Redaction, structured logging, log injection |
| Process/shell | Filenames, parameters, metadata | Argument-passing APIs, no command concatenation, execution permissions |
| API response | Validation errors, exceptions, business data | Public schema, no input reflection, no diagnostic leaks |

For each flow, identify the owner, data type, schema, where canonicalization occurs, where validation occurs, where serialization occurs, and where final rendering takes place. Clearly document trust boundaries: data from clients, producers, browsers, third-party services, or legacy data stores must all have their provenance evaluated.

Never treat prior validation in one service as proof that downstream services can implicitly trust the value. When data passes through queues, caches, databases, or internal APIs, consumers must still verify its contract and trust provenance.

## 2. General Rules for Input and Output Testing

Before authoring test cases, align on the four operations:

| Technique | What to Verify |
|---|---|
| Input validation | Types, formats, value domains, lengths, counts, and business rules match the schema |
| Canonicalization | Equivalent representations are normalized per protocol before comparison; no multiple decodes or normalizations |
| Sanitization | Transforms data solely for a defined purpose, such as allowlist-based rich text |
| Output encoding | Data is encoded at the output point for HTML, attribute, JavaScript, URL, JSON, or log context |

A good test must verify both the result and side effects. If a request is rejected, no partial data may be written, no erroneous messages published, and no sensitive state updated. If a request is accepted, the processed value must conform to the contract without changing meaning due to inconsistent coercion or normalization.

Do not use a single regex to prove a string is safe across all contexts. HTML encoding does not protect URL schemes; JSON serialization does not make strings safe when the frontend assigns them to `innerHTML`; URL encoding does not protect SQL; and rich-text sanitization does not replace encoding in attributes or JavaScript.

## 3. Fuzzing Checklist for Parsers and Validation

Fuzzing should start at parsers and validators because that is where raw data is converted into structures used by the application. Use property-based testing to generate schema-structured data and coverage-guided fuzzing for parsers or file-processing libraries.

### Input Categories to Generate

- Data types: string, number, integer, float, boolean, null, object, array, enum, and subtypes.
- Length boundaries: empty, single character, exactly at limit, one unit over limit, and very long strings.
- Structure: deeply nested objects, large arrays, many fields, repeated fields, and duplicate keys.
- Encoding: valid/invalid UTF-8, BOM, Unicode normalization, combining characters, invisible characters, and lookalikes.
- Control characters: CR, LF, tab, NUL, and control characters permitted or forbidden by the protocol.
- Numbers: negative, zero, decimals, very large numbers, exponents, overflows, and precision loss across runtimes.
- URLs: unusual schemes, userinfo, ports, Unicode hosts, percent-encoding, fragments, queries, and repeated escapes.
- Headers: long names, long values, casing variations, duplicate headers, and multi-line values if accepted by parsers.
- Files: spoofed extensions, mismatched MIME types, magic bytes differing from declarations, nested archives, traversal filenames, and truncated files.
- Messages: unsupported schema versions, unknown metadata, duplicate keys, and conflicting producer claims.

### Properties to Assert

1. Schema-invalid input is rejected per contract without throwing unhandled exceptions.
2. Valid input preserves its defined meaning and type after parsing.
3. Unknown fields are rejected, ignored, or preserved strictly per endpoint policy.
4. Server-managed fields such as `role`, `tenant`, `owner`, `balance`, or `status` cannot be modified via extra input.
5. Parsers enforce depth, size, element count, and processing-time limits.
6. Canonicalization follows deterministic rules and never introduces conflicting interpretations between gateway and backend.
7. Rejected requests produce no partial side effects.
8. Error responses and logs never reflect seeded input markers or secrets.

Fuzzing must enforce timeouts, memory limits, iteration bounds, and reproducible seeds. Run in test or isolated environments. Never send fuzz payloads directly to production endpoints, live systems, or third-party services without explicit approval and defined testing scope.

## 4. Context-Specific XSS Checklist

XSS occurs when data is interpreted as markup or executable code in the browser. Tests must identify where data enters the DOM, how templates serialize it, and the final sink type.

### HTML Text

Test names, descriptions, comments, error messages, and search content rendered as text. Use test strings containing angle brackets, quotes, and a harmless tag with a marker to verify it renders as literal characters without creating elements.

- Templates must enable auto-escaping for HTML text.
- Never concatenate input into raw HTML.
- Never mark content as safe/trusted unless it has passed through a dedicated sanitizer.
- Verify list pages, detail pages, search results, and administrative pages.

### HTML Attributes

Test attributes such as `title`, `value`, `alt`, and `data-*`, especially attributes that can accept URLs or event names.

- Data must be attribute-quoted and encoded for its exact context.
- Never concatenate data into attribute names or event handlers.
- Prevent input from injecting attributes like `onerror`, `onclick`, or out-of-contract `style`.
- Test single quotes, double quotes, backticks, and whitespace characters.

### URLs in HTML

Attributes such as `href`, `src`, `action`, `formaction`, and `poster` require validation of both syntax and destination.

- Parse URLs with a standard library.
- Allow only required schemes such as `https` and, where justified, `http`.
- Allowlist hosts or origins when functionality requires fixed destinations.
- Reject executable schemes like `javascript:` and unsupported URL forms.
- Encode URL components in their exact positions; do not treat percent-encoding as destination safety validation.
- Test redirects, links, avatars, image proxies, and callback URLs.

### JavaScript and DOM

Avoid embedding input directly into scripts or event handlers. Test for sinks like `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `Function`, and string-based `setTimeout`/`setInterval`.

- Prefer `textContent`, `createTextNode`, and typed DOM APIs.
- When passing data into scripts, use a safe serializer and a framework-supported embedding mechanism.
- Never build JavaScript by concatenating input strings.
- Never place untrusted data into function names, expressions, selectors, or event code.
- Test both data fetched from APIs and previously stored data rendered later.

### CSS, SVG, and Rich Text

- Never concatenate input into CSS selectors, style strings, or CSS values capable of controlling resource loading.
- If rich text is permitted, use a maintained sanitizer configured with element/attribute/protocol allowlists and test sanitized output.
- Disallow scripts, event handlers, foreign content, or unapproved URL schemes inside SVGs.
- Re-test sanitizers after library upgrades and allowlist changes.
- Sanitized HTML must still be used in its proper context; never reuse it as JavaScript or inside attributes.

## 5. Safe XSS Test Payload Set

Use synthetic markers; never use real accounts or live data. The strings below are intended solely to verify rendering behavior; in test environments, a clearly visible marker can be used instead of executable code.

~~~text
XSS_MARKER_41a7
<img src=x data-test="XSS_MARKER_41a7">
"><span data-test="XSS_MARKER_41a7">marker</span>
'"><XSS_MARKER_41a7>
javascript:alert(1)
data:text/html,<title>XSS_MARKER_41a7</title>
%3Cimg%20src%3Dx%20data-test%3DXSS_MARKER_41a7%3E
~~~

Place these payloads into multiple sources:

- Query parameters and path parameters.
- JSON bodies, form fields, and multipart metadata.
- Headers displayed or logged by the application.
- Filenames, embedded file metadata, and rich-text content.
- Producer messages or content forwarded by consumers.
- Error responses, search results, audit logs, and admin pages.

Do not merely search strings in raw HTML responses. Inspect the DOM after browser parsing, the count of created elements, actual attributes, resolved URLs, and whether unintended handlers or scripts exist. A string can be encoded in the source yet decoded when assigned to the DOM in a subsequent step.

For automated tests, use browser automation in a test environment to verify markers render as literal text without creating unexpected elements or triggering requests outside the allowlist. There is no need to execute dangerous code or steal real cookies to prove a defect.

## 6. Output Encoding Tests for APIs and Structured Data

JSON responses must be produced by the framework's serializer. Tests must verify that JSON parses cleanly, matches the schema, and data strings do not break out into new syntax.

- Test double quotes, backslashes, newlines, Unicode, and control characters in values.
- Test nested JSON, arrays, nulls, and large numbers.
- Verify APIs do not return exceptions, stack traces, or raw requests in error fields.
- If JSON is consumed by a frontend, verify final rendering; JSON encoding is not HTML encoding.
- Verify response `Content-Type` and `charset`.
- Verify responses do not include internal fields or out-of-contract server-managed properties.

For XML, CSV, or other formats, test encoding and escaping per each format's specification. CSV exports must test formulas starting with characters that spreadsheets may interpret; when exporting data, apply protective rules suited to the target application without corrupting legitimate business data.

## 7. File Upload and File Output Testing

File uploads are complex data sources because metadata and content can disagree. The checklist should include:

- Filenames containing `../`, `..\`, path separators, device/reserved names, and lookalike Unicode.
- Extensions mismatching MIME types or magic bytes.
- Empty files, truncated files, oversized files, and deeply nested structures.
- Archives with many entries, traversal paths, symlinks, or abnormal decompression ratios.
- Document metadata containing URLs, scripts, author names, or personal data.
- Duplicate filenames, names colliding after normalization, or case differences.
- Parser/scanner timeouts, failures, and exceptions revealing internal paths.

Expected outcomes:

1. The server generates its own storage name and path; client filenames never determine paths.
2. File types are verified via actual content inspection and functional allowlists.
3. Size, entry count, depth, time, and memory are bounded.
4. Rejected files leave no temporary files or partial business records behind.
5. Error responses return no paths, parser diagnostics, or file contents.
6. Served files carry appropriate content type and disposition; untrusted content is not rendered inline as HTML without dedicated requirements and isolation.

## 8. Injection Testing for SQL, Shell, URL, and Logs

XSS is only one part of output security. The same untrusted data can enter other interpreters.

| Target | How to Test | Expected Result |
|---|---|---|
| SQL | Values with quotes, operators, comments, and wrong types | Parameterized queries; data cannot alter statement structure |
| Shell/process | Filenames or parameters with spaces, quotes, control characters | Arguments passed separately; no unintended commands spawned |
| URL/redirect | Unusual schemes, non-allowlisted hosts, userinfo, ports, encoded separators | URLs parsed and destinations verified; redirects only to permitted targets |
| Log | CR/LF, tabs, terminal escapes, and long strings | Structured logs cannot be forged across lines; data is bounded and redacted |
| JSON/HTML | Quotes, tags, backslashes, and Unicode | Context-appropriate serializer/encoder; no markup or script created |
| Message routing | Invalid `reply-to`, destination, tenant, and routing keys | Consumers enforce policy; no arbitrary routing |

Never test by executing arbitrary shell payloads on production machines. Use mock processes or sandboxes and verify `argv`, exit status, and side effects. For SQL, use a test database with synthetic fixtures; inspect query data and structure instead of testing against real data.

## 9. Verifying Error Responses and Logging

Every error branch should return a public error code and an approved message. Seed markers into inputs and simulated exceptions to detect leaks.

~~~json
{
  "code": "INVALID_REQUEST",
  "errors": [
    {"field": "email", "code": "INVALID_FORMAT"}
  ],
  "requestId": "req_test_41a7"
}
~~~

Test all error sources: parser, validator, authentication, authorization, database, file scanner, external service, queue, filesystem, and unexpected exceptions. Verify:

- Bodies contain no input markers, tokens, cookies, raw exceptions, SQL, or stack traces.
- Headers contain no debug data, internal hosts, credentials, or interpolated input.
- Redirects do not reflect arbitrary URLs.
- Logs do not record raw bodies, `Authorization`, `Cookie`, passwords, or secret markers.
- APM/tracing does not automatically capture sensitive payloads.
- Dashboards and support pages render logs using output encoding; never use raw HTML.
- Request IDs are server-generated and correlate responses with protected logs.

Do not search only for generic words like `"database"` or `"error"`, which create false positives. Prefer synthetic markers seeded into inputs/exceptions, secret patterns, and test-specific internal paths. CI failure reports must also redact data; never print full responses or logs when assertions fail.

## 10. Regression Testing and Corpus Management

Every discovered bug should produce a reproducible regression case. Record the minimal input, reproduction conditions, expected behavior, affected component, and fixed version. Never store real credentials or personal data in the corpus.

Corpus categories:

- Parser/schema: invalid types, duplicate keys, unknown fields, Unicode, nesting, and size boundaries.
- XSS/DOM: payloads for HTML text, attributes, URLs, JavaScript, SVG, and rich text.
- Output/API: error markers, exception markers, secret markers, and response schemas.
- File: traversal names, MIME mismatches, archive boundaries, and parser errors.
- Injection: SQL, shell arguments, URL redirects, and log control characters.
- Cross-service: schema versions, producer metadata, gateway/backend normalization.

A regression test should verify both expected behavior and non-recurrence conditions. For example, when fixing reflected XSS, the test should assert the marker creates no elements or event handlers in the DOM rather than merely checking for encoded characters in HTML source. When fixing mass assignment, the test should re-read the database and prove privilege fields remain unchanged.

Tag tests with bug IDs or internal ticket references where available. Keep the corpus compact, owned, and periodically reviewed; remove duplicate cases only after proving equivalent coverage. Never make a failing test pass by relaxing assertions or adding hosts to a CSP allowlist without determining the root cause.

## 11. Recommended CI/CD Pipeline

Tier tests by cost and reproducibility. Fast tests run on every commit; heavier tests run on schedule or prior to release.

~~~mermaid
flowchart TD
    A[Commit / Pull Request] --> B[Unit tests for validation and encoders]
    B --> C[Property-based and seed corpus]
    C --> D[Integration tests for API, files, logs]
    D --> E[Browser tests for XSS and DOM]
    E --> F[Dependency / static analysis]
    F --> G[Staging smoke and scoped DAST]
    G --> H{Security gates pass?}
    H -->|Yes| I[Monitored release]
    H -->|No| J[Block release and add regression case]
    I --> K[Monitor errors, CSP, and telemetry]
    K --> L[Analyze new regressions]
    L --> C
~~~

Suggested tiering:

| Stage | Tests | Release-Blocking Condition |
|---|---|---|
| Every commit | Unit validation/encoding, compact regression corpus | Critical security test fails |
| Pull request | Bounded property-based tests, integration tests, secret scan | Parser defect, XSS, mass assignment, or leak detected |
| Pre-release | Browser tests, full fuzz corpus, file tests, API contracts | Unaccepted regression failure |
| Staging | Scoped DAST, gateway/proxy tests, config tests | Debug leak, unsafe redirect, or CSP enforcement failure |
| Post-release | Error rates, CSP violations, collector health, telemetry | User-impacting signal or unexpected policy relaxation |

Every pipeline must save seeds and reproduction metadata when fuzz tests fail. Bound execution time and resources so fuzzing cannot hang CI. If a test is flaky, diagnose and fix the test condition; never skip it by default because it takes too long.

## 12. Testing CSP and Browser Security as an Additional Layer

Content Security Policy can mitigate the impact of certain XSS flaws, but it does not replace validation, sanitization, or output encoding. Test CSP alongside rendering tests:

- CSP headers are present on every protected HTML response.
- Nonces are freshly generated per response and match between headers and allowed scripts/styles.
- No `unsafe-inline` or `unsafe-eval` exists outside approved exceptions.
- Script, style, frame, connect, and image sources follow owned allowlists.
- Report-Only and enforce modes are distinguished; new violations are investigated per route/release.
- Browser tests verify disallowed scripts are blocked, valid scripts run, and no unexpected resource loads occur.
- CSP report collectors enforce rate limits, schema validation, and redaction; raw reports are never rendered directly in dashboards.

Never make tests pass by opening CSP to all sources. If a test discovers a new source, determine which library, bundle, or integration triggered the request and whether it is genuinely required.

## 13. Testing Resource Limits and Resilience

Fuzzing can uncover security bugs while also generating heavy load. Verify the application rejects oversized or abusive inputs cleanly.

- Request bodies, headers, queries, and cookies have size limits.
- JSON/XML nesting and element counts are bounded.
- Regexes and parsers are free from catastrophic backtracking.
- Files/archives enforce size, entry count, compression ratio, and decompression time limits.
- Image/document parsers run with memory quotas and timeouts.
- Validation errors do not return thousands of errors or overly large responses.
- Rate limits apply to public endpoints, including report/telemetry endpoints.
- Queues and dead-letter handling do not infinitely retry invalid messages.
- Timeouts or cancellations leave no dangling locks, temp files, or open transactions.

Tests must verify resources are released after errors and the system continues serving valid requests. Monitor latency, memory, CPU, queue backlog, and rejection rates in the test environment.

## 14. Ordered Release Checklist

### Before Code Freeze

- [ ] Inventory of all input sources and output sinks is updated.
- [ ] Schemas define types, value ranges, null/missing semantics, unknown fields, and coercion.
- [ ] Canonicalization follows a single per-protocol rule; no repeated decoding.
- [ ] Encoders/templates/serializers match their exact context.
- [ ] No raw input is concatenated into SQL, shells, HTML, JavaScript, or logs.
- [ ] File uploads use server-generated storage names and real content inspection.
- [ ] Error responses use public codes without exposing exceptions or input.

### Before Merge

- [ ] Validation and output encoding unit tests pass.
- [ ] Fuzz/property-based tests enforce timeouts, quotas, and reproducible seeds.
- [ ] XSS tests run across HTML text, attributes, URLs, DOM, rich text, and admin pages.
- [ ] Unknown field, duplicate key, type confusion, and mass assignment tests pass.
- [ ] Integration tests verify databases, queues, and files have no unintended side effects.
- [ ] Response bodies/headers, logs, and APM contain no test markers or secrets.
- [ ] Existing regression corpus passes; new tests are added for fixed bugs.

### Before Release

- [ ] Browser end-to-end tests run across supported routes and browsers.
- [ ] Gateways, reverse proxies, debug modes, and error pages are verified.
- [ ] CSP enforce/Report-Only, nonces, and report endpoints are properly configured.
- [ ] DAST/fuzz tests run within approved staging scope.
- [ ] Dependencies and sanitizers have versions and configurations reviewed.
- [ ] CI does not emit sensitive payloads in logs or artifacts.
- [ ] Release ID, owner, and rollback steps exist for policy/schema changes.

### After Release

- [ ] Monitor error rates, validation rejections, and new parser failures.
- [ ] Monitor CSP violations by directive, route, browser, and release.
- [ ] Monitor collectors, queues, dropped events, and log redaction.
- [ ] Investigate new fingerprints or unusual spikes; never auto-relax allowlists.
- [ ] Convert reproducible bugs into regression cases.
- [ ] Re-evaluate tests after framework, dependency, template, schema, or gateway changes.

## 15. Completion Criteria and Handling Test Failures

A release passes only when critical tests prove three things:

1. Valid input is interpreted accurately per contract; ambiguous, mistyped, or out-of-bounds input is handled cleanly.
2. Untrusted data cannot become unintended HTML, JavaScript, URL destinations, SQL, shell commands, or log records.
3. Responses, headers, file outputs, logs, and telemetry leak no sensitive data; known flaws have reproducible regression tests.

When a failure is detected:

- Halt the corresponding gate and record the version, route, request ID, or reproduction seed.
- Collect minimal evidence in a test environment; redact payloads and sensitive data.
- Identify the source, transformation points, sink, and missing control layer.
- Fix the root cause in the parser, schema, model binding, serializer, template, or policy.
- Add a regression test verifying outcome, DOM/side effects, and emitted output.
- Re-run related tests and confirm contract compatibility is intact.
- Re-open the release gate only with passing evidence and owner sign-off.

This checklist must be bound to each application and release rather than used as a generic sign-off form. Maintaining the input/output inventory, fuzz corpus, browser tests, and regression history together allows teams to catch flaws early and prove protections continue working across every change.
