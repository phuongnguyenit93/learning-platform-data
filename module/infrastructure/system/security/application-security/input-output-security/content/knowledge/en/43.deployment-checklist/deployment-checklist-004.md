# Parser, Serializer, File, Log, and Header Checklist

An application security change is only complete once data boundaries are verified in the live deployment configuration. Parsers can accept oversized payloads; serializers can place data into the wrong context; file uploads can be stored or served as active content; logs can record credentials; and proxies can add, strip, or overwrite security headers. These flaws typically emerge when integrating multiple components, even when individual functions already have unit tests.

This checklist helps development, operations, and security review teams verify parser, serializer, file, log, and HTTP header controls prior to release. Each item requires test or configuration evidence, an accountable owner, and a PASS/FAIL result. Do not mark PASS solely because a header or middleware exists; verify actual behavior across endpoints, proxies, storage, log pipelines, and browsers.

The overarching principle is maintaining clear boundaries: untrusted data must never become syntax or control authority; data may only be used after safe parsing and validation against schemas and policies; outputs must be serialized for their exact context; authorization must precede side effects; and logs must contain only necessary data.

## Learning Outcomes

After this lesson, you will be able to:

- Build a pre-deployment checklist for parsers/deserializers, serializers, files, logs, and HTTP headers.
- Verify parsers bound size, depth, element counts, and permitted data types.
- Check output encoding across HTML, attribute, JavaScript, CSS, URL, JSON, and HTTP header contexts.
- Evaluate upload/download flows, MIME detection, storage keys, quarantine, and `Content-Disposition`.
- Confirm logs do not contain passwords, tokens, secrets, or sensitive payloads.
- Verify `Host`, `Forwarded`, cookies, CORS, CSP, HSTS, caching, and headers behind proxies.
- Establish a release gate with evidence, rollback plans, and post-deploy verification.
- Organize regression tests to prevent deployment configurations from undermining code-level controls.

## 1. Scope and How to Use This Checklist

This checklist applies to web/API applications receiving data from browsers, mobile clients, partners, queues, file imports, or other services, processing that data, and returning responses, files, or logs. Not every system uses all formats or headers. For non-applicable items, document the rationale and any compensating component; do not leave items blank without explanation.

### Boundaries to Verify

~~~text
Client / Partner / Queue / File
              |
              v
     Gateway / Reverse Proxy
              |
              v
       Parser / Deserializer
              |
              v
      Schema + Policy Validation
              |
              v
         Business Logic
          /        \
         v          v
  File / Database  Serializer
         |          |
         v          v
    Storage      HTTP Response
         |
         v
 Download Endpoint

Application events ---> Logger ---> Agent/Queue ---> Log Store/Export
~~~

Each path can introduce a distinct boundary. For example, an API may validate JSON bodies while a background job deserializes queue messages using a different parser. Files may be scanned on upload while the download endpoint serves them directly from storage with a client-declared `Content-Type`. Application logs may be redacted while an APM agent automatically captures request bodies.

### Verification Statuses

| Status | Meaning |
|---|---|
| PASS | Configuration or test evidence confirms the control operates as intended |
| FAIL | Control is missing, misconfigured, or tests produce out-of-policy results |
| N/A | Not applicable; documented reason and reviewer approval |
| BLOCKED | Cannot verify yet due to missing environment, permissions, or evidence |

A `BLOCKED` item must never count as `PASS`. For critical controls, the release gate must specify release-blocking conditions or the authority empowered to accept risk.

## 2. Change and Configuration Management Checklist

Before examining individual technical areas, confirm the exact deployed version and data paths.

- [ ] Record commit/build, application version, container/image digest, and dependency lockfiles.
- [ ] Record versions of runtime, framework, parser, serializer, web server, proxy, gateway, CDN, and logging agent.
- [ ] Identify ingestion endpoints, queue/file sources, HTML/JS/CSS/URL sinks, download routes, and log sinks.
- [ ] Identify trust boundaries between client, proxy, backend, workers, storage, and external services.
- [ ] Capture actual production configurations, not only sample or local configs.
- [ ] Compare staging and production configurations and explain any security-relevant differences.
- [ ] Assign owners for parsers, serializers, file pipelines, log pipelines, and the HTTP edge.
- [ ] Confirm secrets/configs are provisioned via a secret manager or proper config management mechanism.
- [ ] Never commit passwords, tokens, private keys, connection strings, or log fixtures containing real secrets.
- [ ] Maintain review and audit workflows for changes to allowlists, CORS, proxy trust, MIME policies, and retention.
- [ ] Maintain rollback plans for parser, header, file storage, or logging pipeline changes.

### Data Flow Mapping

For each endpoint or job, document:

| Field | Details to Specify |
|---|---|
| Source | Request body, header, query, path, queue, file, database, or partner |
| Format | JSON, XML, YAML, multipart, binary, message schema |
| Parser | Library, version, mode, and security options |
| Validation | Schema, canonicalization, semantic rules |
| Sink | Database, shell/process, HTML, JS, CSS, URL, file, log, or response header |
| Authorization | Actor, tenant, resource, and action |
| Output control | Parameter binding, context encoding, file disposition, or header policy |
| Evidence | Tests, config snapshots, redacted traces, or reviewer sign-off |

Do not infer data safety from endpoint or field names. Trace payloads to their final sink.

## 3. Parser and Deserializer Checklist

Parsers must process input according to the published grammar and enforce resource bounds before data reaches business logic.

### Configuration and Limits

- [ ] Accept only content types and charsets supported by the endpoint.
- [ ] Limit request body bytes while streaming, before buffering the entire payload into memory.
- [ ] For compressed bodies, limit compressed size, decompressed size, expansion ratio, and decompression time.
- [ ] Configure maximum nesting depth, total nodes, object members, array length, and string length if supported by the parser.
- [ ] Enforce parse timeouts and concurrency limits for resource-intensive endpoints/jobs.
- [ ] Reject invalid byte sequences or encodings per policy; do not silently substitute characters in ways that alter identifiers.
- [ ] Define a policy for duplicate JSON keys; prefer rejection since proxies and parsers may pick first vs. last values differently.
- [ ] Check numeric precision, integer ranges, overflows, `NaN`/`Infinity`, and decimal semantics.
- [ ] Disable arbitrary type metadata, dynamic class loading, or polymorphic deserialization from input.
- [ ] Do not deserialize native objects from untrusted sources.
- [ ] Parsers and dependencies are actively supported, patched for security vulnerabilities, and re-verified on upgrades.

### By Format

| Format | Items to Verify |
|---|---|
| JSON | Body limits, depth, duplicate keys, number precision, unknown fields, and schema validation |
| XML | DTD/external entities disabled when unnecessary; limits on entity expansion, depth, and external resources |
| YAML | Safe loader / data-only mode; disallow arbitrary object construction tags/constructors |
| Java/.NET/Python/PHP native objects | Never use native deserialization on untrusted input; replace with schema-bound data formats |
| Multipart/file | Limits on part count, part size, filename, boundaries, and total body |
| Queue/event | Schema version, producer identity, message size, retries, and poison-message handling |

### Post-Deserialization Validation

- [ ] Parse into plain DTOs/data structures; never map directly onto domain entities.
- [ ] Schema validates required/optional/null, types, shapes, enums, ranges, and lengths.
- [ ] Unknown fields are rejected or stripped per an explicit policy.
- [ ] Sensitive fields such as `owner`, `tenant`, `role`, `price`, `balance`, and workflow state are server-determined.
- [ ] Canonicalization applies only to fields requiring normalization; passwords, tokens, and opaque identifiers remain untouched.
- [ ] Cross-field semantic invariants are validated before business logic runs.
- [ ] Authorization runs independently per actor, tenant, resource, and action.
- [ ] Validation failures produce no database writes, message publishes, file moves, or external side effects.
- [ ] Identical rules apply across HTTP, queues, file imports, caches, and all other trust boundaries.

Example pipeline:

~~~text
Body size / encoding limits
          |
          v
     Safe parser
          |
          v
  DTO + schema validation
          |
          v
  Canonicalize selected fields
          |
          v
  Semantic invariants
          |
          v
 Authentication + authorization
          |
          v
    Business service
          |
          v
       Side effect
~~~

### Evidence to Retain

- Redacted parser configuration.
- Tests for oversized bodies, excessive depth, duplicate keys, and abnormal type metadata.
- Tests proving business services are not invoked when parse/schema validation fails.
- Dependency versions and vulnerability review results.
- Test logs containing no raw payloads or secrets.

## 4. Serializer and Output Context Checklist

Serializers must preserve proper data types and context. No single escape function is safe simultaneously across HTML, JavaScript, CSS, URL, JSON, and HTTP headers.

### HTML and Attributes

- [ ] HTML text is rendered via auto-escaping or text APIs.
- [ ] Attribute values are quoted and serialized for the HTML attribute context.
- [ ] Attribute names, event handlers, and element names are code-controlled, never taken from input.
- [ ] URL-bearing attributes such as `href`/`src`/`action` are URL-validated before attribute serialization.
- [ ] Raw HTML sinks are used only with allowlist-sanitized content under a reviewed policy.
- [ ] Do not use `innerHTML`/`outerHTML`/`insertAdjacentHTML` for untrusted text data.
- [ ] DOM tests verify input does not create unexpected elements or attributes.

### JavaScript and JSON

- [ ] Never interpolate raw input into inline scripts, event handlers, or expressions.
- [ ] Prefer JSON endpoints with `response.json()` or safe framework state binding.
- [ ] When embedding JSON in HTML script data blocks, use an HTML-script-context serializer that escapes sequences capable of closing the script tag.
- [ ] Plain `JSON.stringify` alone is not treated as sufficient when embedding inside `<script>` elements.
- [ ] Do not use `eval`, `Function`, or dynamic code generation with input.
- [ ] Sentinel tests confirm input does not execute; re-parsing data restores valid values.

### CSS

- [ ] Do not accept arbitrary CSS syntax from users.
- [ ] Themes, alignments, colors, sizes, and properties are selected from enums/allowlists or typed values.
- [ ] Do not concatenate input into selectors, stylesheets, or `cssText`.
- [ ] Test computed styles and network requests to detect out-of-policy declarations or CSS URLs.

### URLs

- [ ] Parse URLs with standard parsers; check scheme, hostname, port, userinfo, and destination.
- [ ] Use exact host/origin allowlists; avoid loose substring or suffix matching.
- [ ] Encode query values and path segments individually as URL components.
- [ ] Do not URL-encode an entire complete URL as a single component.
- [ ] Reject schemes like `javascript:`/`data:` unless a reviewed use case requires them.
- [ ] Redirect targets are never taken verbatim from input.
- [ ] When a URL is placed in `href`, validate the URL first and attribute-serialize afterward.

### JSON APIs and Responses

- [ ] Responses are serialized using standard serializers; never manually concatenate JSON strings.
- [ ] Sensitive and internal fields are excluded from client responses.
- [ ] Numbers, decimals, timestamps, and Unicode preserve published semantics.
- [ ] `Content-Type` matches the actual representation.
- [ ] Error responses do not echo raw input, secrets, stack traces, or parser internals.
- [ ] Response schemas are validated to prevent accidental data exposure.

### Context Testing

- [ ] Fixtures include quotes, delimiters, CR/LF, Unicode, script-closing sequences, CSS syntax, and URL schemes.
- [ ] Unit tests cover encoders/serializers and URL policies.
- [ ] Integration tests cover template/API responses.
- [ ] Browser E2E tests verify DOM, attributes, computed styles, URLs, and navigation.
- [ ] Regression tests run on upgrades to frameworks, template engines, or serializers.

## 5. File Upload Checklist

Uploaded files must be treated as untrusted data until inspected and processed. Client-sent filenames and MIME types are merely advisory metadata.

### File Ingestion

- [ ] Limit total request size, per-file size, file count, part count, and upload duration.
- [ ] Treat declared `Content-Type` as a secondary signal; do not trust it as the true format.
- [ ] Inspect magic bytes/containers and decode using appropriate libraries.
- [ ] Enforce format-specific parser limits; defend against archive/decompression bombs.
- [ ] Verify extension, media type, and content consistency per policy.
- [ ] Run malware scanning or appropriate format-specific processing pipelines.
- [ ] Re-encode images or documents into controlled representations whenever possible.
- [ ] Unscanned or policy-failing files remain quarantined and cannot be downloaded or previewed.
- [ ] Client filenames are never used as filesystem paths, object keys, shell arguments, or URL paths.
- [ ] Storage keys are server-generated, opaque, and reveal no internal paths.
- [ ] Do not store uploaded files in a web root capable of direct execution.

### Filename Handling

- [ ] Reject CR, LF, NUL, and control characters.
- [ ] Handle slashes, backslashes, dot segments, drive prefixes, and UNC paths per policy.
- [ ] Limit length and handle reserved names for target filesystems/browsers.
- [ ] Handle Unicode and bidi controls to avoid misleading names.
- [ ] Separate file ID, storage key, and display filename.
- [ ] Never use filenames as proof of MIME or file type.

### Storage and Permissions

- [ ] Storage buckets/containers are not public by default.
- [ ] Encryption at rest and access policies are configured.
- [ ] File IDs are not authorization; every read verifies actor/tenant/resource permissions.
- [ ] Deleted, expired, quarantined, or scan-pending files cannot be downloaded.
- [ ] File accesses are audited by reference without logging file contents or signed URLs.
- [ ] Retention/deletion workflows cover objects, versions, replicas, and backups per policy.

## 6. File Download Checklist

Download endpoints must determine disposition, MIME type, caching, and access rights from server-controlled metadata.

- [ ] Authenticate the actor and verify read permission for the specific file before streaming.
- [ ] Look up metadata by file ID; never accept arbitrary storage paths/buckets as parameters.
- [ ] Select `Content-Type` from server-side detection or an allowlisted mapping.
- [ ] Untrusted files default to `Content-Disposition: attachment`.
- [ ] `inline` is permitted only for allowlisted MIME types/use cases with proper isolation.
- [ ] `filename` provides an ASCII fallback; `filename*` uses UTF-8 extended parameters per RFC 8187.
- [ ] Use framework/header builders to serialize filenames; never concatenate raw input into headers.
- [ ] Set `X-Content-Type-Options: nosniff` where appropriate.
- [ ] Untrusted HTML/SVG or active content is not rendered on a sensitive origin.
- [ ] Sensitive files carry appropriate `Cache-Control`, typically `private, no-store`.
- [ ] CDNs/proxies cannot cache private files and serve them to other users.
- [ ] Signed URLs have narrow scope, expiry, specific permissions, and log redaction.
- [ ] `Range`, `HEAD`, and streaming requests preserve headers and enforce authorization before sending data.
- [ ] Client disconnects or stream errors release resources cleanly.

### Response Example

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
~~~

These headers are illustrative; filenames must be generated using a standard serializer. Verify final responses behind proxies and across supported browsers/OSes.

## 7. Log and Telemetry Checklist

Logs are frequently replicated across applications, proxies, agents, queues, APMs, dashboards, alerts, exports, and backups. Prevent secrets at the source; collector-level redaction is only an additional layer.

### Never Log Sensitive Data

- [ ] Never log passwords, OTPs, recovery codes, session IDs, access/refresh tokens, API keys, or private keys.
- [ ] Never log `Authorization`, `Proxy-Authorization`, `Cookie`, or `Set-Cookie`.
- [ ] Never log connection strings containing credentials, signing keys, or client secrets.
- [ ] Do not log full request/response bodies by default.
- [ ] Do not log URL queries/paths containing reset tokens, magic links, or signed URLs.
- [ ] Do not log SQL bind values, password hashes, or sensitive payment data.
- [ ] Do not log raw file contents, private document contents, or personal data without a valid purpose.
- [ ] Do not log raw exceptions if their message/cause/context might contain input, URLs, queries, or credentials.

### Schema and Redaction

- [ ] Structured logging uses a field allowlist; never serialize entire request/response/domain objects.
- [ ] Event names, log levels, and field names are server-defined.
- [ ] Log only necessary request IDs, route templates, methods, status codes, durations, error codes, and actor references.
- [ ] Redaction occurs where logs are created before writing to stdout/files/agents.
- [ ] APM, error trackers, breadcrumbs, crash reporters, and SQL tracing are audited for auto-capture.
- [ ] Do not treat partial character masking or plain hashing of tokens/passwords as sufficient secret removal.
- [ ] If using pseudonymous references/HMACs, define purpose, key management, rotation, and access policies.
- [ ] CR/LF, delimiters, Unicode controls, and oversized fields cannot forge log records.
- [ ] Log pipelines have access controls, encryption, auditing, retention, and deletion policies.
- [ ] Alert/chat/email integrations do not copy raw payloads or secrets.

### Incident Readiness

- [ ] Maintain a procedure to locate all sinks/copies if a secret leaks into logs.
- [ ] Ability to revoke affected sessions/tokens/API keys and rotate exposed secrets.
- [ ] Ability to purge/expire indices, queues, archives, and exports per procedure.
- [ ] Maintain an audit trail to inspect log queries/exports.
- [ ] Regression tests prove the secret no longer appears in any relevant sink.

## 8. HTTP Request and Proxy Trust Checklist

Applications often receive requests through CDNs, WAFs, load balancers, or reverse proxies. Client-sent headers are not trustworthy merely because they start with `X-Forwarded`.

- [ ] Edge proxies strip or overwrite client-supplied `Forwarded` and `X-Forwarded-*` headers.
- [ ] Backends trust forwarded metadata only from configured proxies/networks.
- [ ] `Host` and `:authority` are validated against a host allowlist.
- [ ] Never construct absolute URLs, redirects, cookie `Domain`s, or tenant routing from an arbitrary `Host`.
- [ ] External scheme/port come from trusted proxy metadata or configuration.
- [ ] TLS termination is verified so `Secure` cookies, redirects, and absolute URLs use the correct scheme.
- [ ] Path rewrites/prefixes, encoded slashes, and dot segments behave consistently across proxy and app.
- [ ] Duplicate or malformed request headers have explicit handling; prevent parser differentials between proxy and backend.
- [ ] Request size and timeouts are bounded at both edge and backend.
- [ ] Client IPs from forwarded chains are extracted only up to the defined number of trusted hops/proxies.
- [ ] Logs do not capture raw forwarded chains or headers that could contain sensitive data unnecessarily.

### Spoofing Verification

In a test environment, send unexpected `Host` values and spoofed forwarded headers. Verify the edge overwrites them, the backend receives trusted metadata, and responses do not generate redirects/links/cookies using the spoofed values. Never send disruptive test payloads to production.

## 9. Response Header and Browser Policy Checklist

Security headers must be verified on the final response received by the browser after proxies/CDNs.

### Cookies

- [ ] Session cookies use `Secure` and `HttpOnly` as required.
- [ ] `SameSite` is explicitly set according to the flow.
- [ ] `Domain`/`Path` are scoped tightly; use host-only cookies where appropriate.
- [ ] `__Host-` or `__Secure-` prefixes are used with proper prerequisites if adopted.
- [ ] Login/session rotation/logout/expiry are tested in the browser.
- [ ] Logout clears cookies with the exact `Domain`/`Path` originally set and revokes server-side sessions.

### CORS and Caching

- [ ] `Access-Control-Allow-Origin` responds only to parsed, exact-allowlisted origins.
- [ ] Never reflect arbitrary `Origin` values or use loose substring/suffix matching.
- [ ] Credentialed CORS uses explicit origins; never combine wildcard with credentials.
- [ ] Preflight methods/headers are selected from per-route allowlists.
- [ ] `Vary: Origin` is merged properly; preflight `Vary` includes request headers that vary the response.
- [ ] CORS is never used in place of authentication, authorization, or CSRF protection.
- [ ] Private responses have appropriate `Cache-Control`; test caching across multiple users/tenants.

### Browser Security Headers

- [ ] HSTS is sent only over HTTPS; `max-age` and `includeSubDomains` follow the domain rollout plan.
- [ ] CSP policy is actively tested; do not merely check that the header is present.
- [ ] `X-Content-Type-Options: nosniff` is set on appropriate responses.
- [ ] `Referrer-Policy` prevents leaking sensitive URLs/queries.
- [ ] `Permissions-Policy` enables only required capabilities.
- [ ] `Access-Control-Expose-Headers` exposes only necessary fields.
- [ ] `Content-Security-Policy-Report-Only` is not mistaken for an enforced policy.

### Header Integrity

- [ ] Input is not reflected into `Location`, `Content-Disposition`, or custom headers without validation.
- [ ] CR/LF and control characters are rejected before constructing response headers.
- [ ] Multiple `Set-Cookie` values remain separate headers and are not improperly merged.
- [ ] `Vary` is merged rather than overwritten by middleware.
- [ ] Duplicate CSP/CORS/header policies do not create conflicting semantics.
- [ ] Verify behavior across HTTP/1.1, HTTP/2, and HTTP/3 if supported by the edge.

## 10. Related API, Database, and Shell Sink Controls

Parser/serializer checklists must connect to actual sinks. A schema-valid payload can still cause injection if concatenated into SQL or shell commands.

### Database

- [ ] All query values are bound via parameterized queries / prepared statements.
- [ ] Never concatenate input into SQL strings or manually escape quotes.
- [ ] Dynamic identifiers such as tables/columns/sort orders are selected only via allowlists.
- [ ] ORM raw queries, stored procedures, and dynamic SQL are reviewed separately.
- [ ] Previously stored data is still treated as untrusted when reused in queries.
- [ ] Tenant/owner authorization is enforced independently of parameter binding.
- [ ] Database runtime accounts follow least privilege.

### Shell/Process

- [ ] Prefer non-shell APIs that pass separate argument arrays.
- [ ] Never concatenate user input into command strings or shell expressions.
- [ ] Executable paths and options are selected from allowlists.
- [ ] Every argument is validated for its purpose; input must not dictate out-of-policy options.
- [ ] If a shell is unavoidable, design fixed commands, disable unnecessary expansions, and review per OS/shell.
- [ ] Processes run with least privilege, restricted working directories, and constrained environments.
- [ ] Timeouts, output size, and process cleanup are controlled.
- [ ] Test inputs containing spaces, quotes, separators, hyphen-prefixed options, and Unicode to verify command structure cannot change.

These controls do not replace validation/schemas; they protect the sinks where data acts as parameters or command content.

## 11. Pre-Deployment Release Gate

Each control group requires concrete evidence. You can use the following table in pull requests or release tickets:

| Group | Minimum Evidence | Gate |
|---|---|---|
| Parser | Config review, body/depth/duplicate-key tests, schema failure tests | No out-of-bounds input accepted |
| Serializer | Context unit tests, template integration, browser DOM assertions | No out-of-policy syntax or execution |
| File upload | MIME/magic-byte tests, quarantine flow, storage permission review | Unclean files cannot be accessed |
| File download | Authorization, disposition, filename, `nosniff`, cache, and range tests | No cross-user reads; no out-of-policy untrusted rendering |
| Log | Secret fixture scan across app/APM/collector/export | No prohibited credentials or payloads appear |
| Proxy/header | `Host`/`Forwarded` spoof tests, final response header capture | Trusted proxy metadata only; header policies accurate |
| CORS/cookie | Browser credential/preflight/cache tests | Origin and cookie behaviors match allowlist |
| Database/shell | Parameter binding / argument-array tests | Input cannot alter command/query structure |
| Operations | Rollback, alerts, access, retention, and incident runbooks | Capability to detect and respond to incidents |

### Release-Blocking Conditions

Do not release if any of the following conditions exist, unless formally approved and documented by an authorized risk-acceptance process:

- A parser lacks body/resource limits on endpoints accepting untrusted data.
- Native deserialization or polymorphic type loading can be controlled by input.
- Business logic executes before required schema/semantic validation or authorization.
- Output sinks use raw interpolation without context controls.
- Unscanned or quarantined files can still be downloaded or rendered.
- Downloads do not enforce per-file/per-resource authorization.
- Passwords, tokens, or secrets appear in logs, traces, or alerts.
- Proxy trust permits clients to spoof `Host`/`Forwarded` metadata.
- CORS reflects arbitrary origins or credentialed responses use an improper policy.
- Responses contain header injection or caches can share private data.
- Critical security changes lack an owner or rollback plan.

## 12. Post-Deploy Smoke Tests

After release, verify behavior along the real request path. Do not merely read configs or call the backend directly.

### Parser and API

- [ ] Valid requests are processed according to schema.
- [ ] Oversized bodies, excessive depth, duplicate keys, or wrong types are rejected.
- [ ] Error responses do not echo raw payloads or stack traces.
- [ ] Validation failures produce no side effects.
- [ ] Queue/import paths enforce the same schemas and limits.

### Serializer and Browser

- [ ] HTML text/attributes render literally without creating unexpected DOM nodes.
- [ ] JavaScript data does not execute input.
- [ ] CSS computed styles remain within allowlists.
- [ ] URLs navigate only to permitted destinations.
- [ ] Security headers are present and enforced by the browser.
- [ ] SSR and hydration do not produce divergent unexpected output.

### Files

- [ ] Valid file uploads pass scanning/processing and are stored with server-generated keys.
- [ ] Rejected/quarantined files cannot be downloaded.
- [ ] Download responses carry accurate `Content-Disposition`, `Content-Type`, `nosniff`, and cache policies.
- [ ] Unauthorized users/tenants receive `403`/`404` per policy.
- [ ] `Range`/`HEAD` and CDN responses preserve authorization and headers.

### Logs and Headers

- [ ] Synthetic test credentials do not appear in app logs, APM, collectors, or alerts.
- [ ] Request IDs correlate across layers without using tokens as correlation IDs.
- [ ] `Host`/`Forwarded` spoofing does not affect redirects, tenants, or schemes.
- [ ] CORS allow/deny, preflight, and credentials are verified in the browser.
- [ ] Caches do not serve private responses to different actors.

Production smoke tests must use only approved test accounts and synthetic data; never send exploit payloads or real secrets.

## 13. Rollback, Monitoring, and Operations

Security controls can introduce compatibility failures when policies change. Rollouts must monitor both security and functional errors.

- [ ] Dashboards track parser rejections, validation failures, upload quarantines, download denials, and CORS rejections.
- [ ] Metrics use fixed reason codes/route labels; never use raw input or tokens as labels.
- [ ] Alerts do not attach raw request bodies, cookies, or `Authorization` headers.
- [ ] Thresholds detect sudden spikes in oversized payloads, parse timeouts, file scan failures, and header anomalies.
- [ ] Safe config rollback is available; rollback must not disable parser limits, authorization, or secret redaction.
- [ ] Procedures exist to revoke signed URLs, sessions/tokens, and file access when needed.
- [ ] Allowlist changes have owners, audit trails, and review expiration dates.
- [ ] After a rollback, re-run smoke tests for security headers, logging, and file access.

Never roll back by disabling all validation or allowing every origin/file just to restore service quickly. If functionality must be reduced, temporarily disable the affected endpoint or feature per operational procedure.

## 14. Evidence Table and Sign-Off

Every critical item needs reviewable evidence. Evidence must be sanitized so that no real secrets or user data are stored.

| Group | Evidence Examples |
|---|---|
| Parser | Redacted config excerpts, body/depth/duplicate-key test reports |
| Serializer | Unit/integration test reports, browser DOM assertions |
| File | Synthetic upload scan results, metadata, download response headers |
| Log | Fixture secret scans, config allowlists, retention/access policies |
| Header | Redacted response captures from the edge, browser tests |
| Database/shell | Tests proving parameter binding / argument arrays and allowlists |
| Operations | Release tickets, rollback procedures, alert/runbook owners |

Sign-off should record the reviewer, build/version, environment, timestamp, any N/A or BLOCKED items, and risk acceptances if applicable. Never paste raw headers/requests or raw logs into tickets.

### Result Template

~~~text
Build:
Environment:
Reviewer:
Parser: PASS / FAIL / N/A / BLOCKED
Serializer: PASS / FAIL / N/A / BLOCKED
File upload/download: PASS / FAIL / N/A / BLOCKED
Log/telemetry: PASS / FAIL / N/A / BLOCKED
HTTP proxy/header: PASS / FAIL / N/A / BLOCKED
Database/shell sinks: PASS / FAIL / N/A / BLOCKED
Smoke test: PASS / FAIL / N/A / BLOCKED
Rollback owner:
Open risks:
Decision: GO / NO-GO
~~~

## 15. Common Checklist Pitfalls

| Pitfall | Why It Is Insufficient | Remediation |
|---|---|---|
| Marking PASS because middleware exists | Middleware can run in the wrong order or miss routes | Test behavior on live endpoints across every trust boundary |
| Checking only local config | Production proxies/CDNs may override settings | Collect evidence from the deployed environment |
| Testing parsers only with valid payloads | Misses resource exhaustion or parser ambiguity | Test size, depth, duplicate keys, encoding, and malformed data |
| Using one encoder for all outputs | HTML/JS/CSS/URL contexts differ | Test each sink and browser behavior |
| Scanning only file extensions | Actual content may differ from the extension | Check magic bytes, decode, scan, and map MIME server-side |
| Relying on collector redaction | Secrets may already enter stdout/queues/APM | Redact at source and test every sink |
| Checking headers at the backend | Proxies can add/strip/overwrite headers | Capture the final response at the edge/browser |
| Using CORS instead of authorization/CSRF | CORS does not block all requests from being sent | Enforce authentication, authorization, and CSRF separately |
| Smoke-testing with only one user | Misses cache or tenant leakage | Test multiple actors/tenants and cache ordering |
| Skipping rollback verification | Rollback might inadvertently disable security controls | Maintain runbooks and run smoke tests after rollback |
| Evidence contains raw secrets | Creates additional leak copies | Use synthetic fixtures, redaction, and safe references |

## 16. Summary Checklist for Release Tickets

- [ ] Build, dependency, runtime, proxy, CDN, and logging agent versions recorded.
- [ ] Data-flow map identifies sources, parsers, validators, sinks, authorization, and output controls.
- [ ] Parsers have body, decompression, depth, node, timeout, and concurrency limits.
- [ ] Deserializers construct only allowed data structures/DTOs; no dynamic type loading from input.
- [ ] Schema, canonicalization, semantic validation, and authorization run before side effects.
- [ ] HTML, attribute, JavaScript, CSS, URL, and JSON outputs are tested in their exact contexts.
- [ ] SQL uses parameter binding; shell/process uses argument arrays and executable/option allowlists.
- [ ] File uploads enforce size/type/scan/quarantine and server-generated storage keys.
- [ ] File downloads enforce authorization, `Content-Disposition`, filename serialization, MIME, `nosniff`, and cache policies.
- [ ] Log schemas use allowlists; sensitive secrets/bodies/headers are stripped at the source.
- [ ] APM, error trackers, SQL traces, alerts, exports, and backups are audited.
- [ ] Proxies trust forwarded metadata only from designated proxies; `Host`/scheme/path are validated.
- [ ] Cookies, CORS, CSP, HSTS, `Referrer-Policy`, `Vary`, and caching are verified at the browser/edge.
- [ ] Response headers do not reflect input; CR/LF and duplicate headers are handled.
- [ ] Appropriate unit, integration, browser E2E, regression, and fuzz tests exist.
- [ ] Post-deploy smoke tests, dashboards/alerts, and runbooks are in place.
- [ ] Rollback owner assigned and rollbacks do not disable security controls.
- [ ] Evidence is redacted, reviewer sign-off completed, and GO/NO-GO decision recorded.

## Conclusion

A deployment checklist is only valuable when every item maps to a data boundary, an owner, and behavioral evidence. Verify parsers before and after deserialization; confirm serializers per output context; control files from upload through download; strip secrets at log sources; and verify headers on final post-proxy responses. Combine automated tests, browser smoke tests, log/telemetry reviews, rollback readiness, and sign-offs to ensure controls remain effective in live configurations on every release.
