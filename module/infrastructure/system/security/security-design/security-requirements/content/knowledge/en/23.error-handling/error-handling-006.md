# Error messages for clients

## 1. Error messages are part of the security contract

Client error messages are the information a system returns to a caller when a request cannot be completed per contract. Clients can be web interfaces, mobile apps, integrating services, or automated tools. Messages must be sufficient for callers to understand the situation and take appropriate action, without disclosing unauthorized internal data or structure.

In the **Error handling** chapter, the goal of "no stack trace disclosure" solves only part of the problem. A response without a stack trace can still reveal that an account exists, another tenant's resource exists, table names, service addresses, tokens, or whether a transaction occurred.

Security requirements design must clarify:

- What does the client need to know to fix a request or proceed?
- Under current permissions, may the client know whether the resource or account exists?
- How do machine-readable codes, HTTP statuses, and user-facing text relate?
- When an error is unknown or partial side effects occurred, what guidance is accurate?
- What data may only be recorded in controlled investigative systems?
- Which layers can generate errors outside the application's handler?

This lesson uses a multi-tenant e-learning platform as an example. Error codes, schemas, limits, and thresholds are illustrative design choices to be tailored to actual contracts and threat models.

## 2. Starting from risks and caller needs

### 2.1. Threat scenarios

| Risk ID | Scenario | Consequence | Resulting requirement |
|---|---|---|---|
| R-ERR-01 | Exceptions are serialized straight into responses | Leaks SQL, paths, personal data, or secrets | Map errors via catalog; never return exception objects |
| R-ERR-02 | Login returns different errors for nonexistent account vs wrong password | Account enumeration | Uniform response policy across protected cases |
| R-ERR-03 | API reports resource belongs to another tenant but denies access | Reveals existence and data relationships | Check permissions before disclosure; consistent resource hiding |
| R-ERR-04 | Client branches on translated text that later changes | Incorrect retries or broken business handling | Stable machine-readable codes independent of display text |
| R-ERR-05 | Timeouts are phrased as guaranteed unrecorded | Clients resend and cause duplicate effects | Distinguish confirmed non-execution from indeterminate outcomes |
| R-ERR-06 | Input content is injected into HTML or error headers | Unintended execution or content injection | Context-aware encoding; no arbitrary reflection |
| R-ERR-07 | Gateways, proxies, or default error pages leak details | Bypasses application-layer controls | Requirement scope covers the entire response path |
| R-ERR-08 | Error-lookup URLs or request IDs grant log-reading rights | Leaks investigative data | Non-capability references; authenticated, authorized support APIs |
| R-ERR-09 | Clients display external messages or uncontrolled fallbacks | Data leaks and misleading guidance | Presentation layer uses catalog, fallbacks, and explicit trust rules |

### 2.2. Helpfulness and bounded disclosure must both be met

An out-of-range quantity error can name the field to fix and published bounds. A database write failure does not need to return constraint names, SQL statements, or hostnames for learners to know the action did not complete.

OWASP recommends centralized handling of unexpected errors, returning an appropriate generic response to callers while retaining investigative details on the controlled server side. This reduces accidental implementation disclosure from unhandled errors. [OWASP: Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html)

"Generic" does not mean all errors share one identical message. Classify errors, permitted knowledge, and required actions before deciding the level of detail.

## 3. Building disclosure policies by error type and permissions

### 3.1. Context-appropriate information levels

| Context | May need to return | Should not automatically return |
|---|---|---|
| Syntactically invalid request | Format error code and contract-compliant resubmission guidance | Parser stack, file paths, body snippets with secrets |
| Permitted business validation | Public field, rule code, safe bounds | Raw sensitive values or internal constraint names |
| Public login, account recovery | Messages per anti-enumeration policy | Account existence, lock state, or unauthorized detailed auth causes |
| Object access | Outcome matching permission to know resource exists | Owner name, tenant, or content of forbidden objects |
| Permitted state conflict | Conflict code and guidance to reload or pick another action | Another user's data causing the conflict |
| Unexpected error | Generic code, safe message, support reference | Exceptions, SQL, configs, tokens, infrastructure addresses |
| Internal support tools | Necessary details per dedicated role and purpose | Full data merely because caller holds a support label |

Privilege to read one resource does not grant permission to view all infrastructure errors. Never unlock sensitive details via `debug=true` parameters, client-supplied headers, or unverified role names.

### 3.2. Anti-enumeration must cover multiple signals

Changing copy to "Unable to log in" is insufficient if nonexistent accounts return one status, locked accounts return another, or each follows a different redirect.

OWASP notes that authentication responses can create enumeration differences via content, HTTP codes, and processing times. Evaluate these signals across login, recovery, and registration flows per the threat model. [OWASP: Authentication and Error Messages](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages)

In the example, recovery requests may return the same accepted notice for protected cases. Internally, the system performs the right action with abuse limits and auditing; do not send dummy emails to nonexistent addresses just to mimic responses.

Do not promise "strictly equal timing" by adding fixed sleeps. Avoid skipping sensitive steps in ways that create stark differences, measure timing distributions, and pair with risk-based anti-automation controls.

### 3.3. Evaluation order can leak information

If an API checks "does this course exist?" and returns the course name in an error before checking tenant permissions, the error itself violates authorization.

Specify which errors are allowed at each stage. Public checks like JSON syntax may run early; validation tied to private data must respect permissions on that data. A single fixed ordering is not universally mandated, provided observable outputs never exceed policy.

## 4. Preserving HTTP semantics and client actions

### 4.1. Status codes do not replace business codes

HTTP statuses describe protocol-layer results. Application error codes distinguish cases within the same group and drive stable handling. Never return `200` for every error and force clients to parse prose for failures.

| Scenario group | Common contract choices | What to specify |
|---|---|---|
| Syntactically invalid request | `400` | Do not return parser internals or sensitive content |
| Missing or invalid credentials for resource | `401` | Challenge header matching authentication mechanism |
| Request understood but refused | `403` | Not every refusal means unauthenticated |
| Not found or existence must be hidden | `404` per policy | Ensure body, headers, or other paths do not defeat hiding |
| Conflict with current state | `409` | Should client reload or pick another action? |
| Syntactically valid but violates domain rules | `422` if contract chooses | Do not mix across controllers without convention |
| Rate limited | `429` | Limit scope and safe waiting guidance |
| Server or upstream error | Appropriate `5xx` | Do not forward raw internal responses to clients |

RFC 9110 distinguishes HTTP semantics; for instance, `401` responses require an appropriate `WWW-Authenticate` challenge, and `404` may substitute for `403` when hiding forbidden resource existence. This decision must align with the API's security goals. [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/info/rfc9110/)

This table is a design guide, not a single mandatory mapping for all systems. Document actual statuses, required headers, and policies in the project error catalog.

### 4.2. Never instruct retries when impact is unknown

A timeout can occur after enrollment or payment was recorded but before the client gets the result. A message saying "Failed, please resend" can cause duplicate effects.

Distinguish:

- **Known not executed:** may instruct fixing or retrying under defined conditions.
- **Known rejected:** explain appropriate action without promising a retry will succeed.
- **Indeterminate outcome:** direct callers to status checks or supported idempotency mechanisms.

`retryable`, if exposed, must carry concrete semantics: which operation, under what conditions, and whether the same idempotency key applies. Never conclude "all 5xx are safe to retry."

When `Retry-After` is used appropriately, the duration is wait guidance, not a guarantee of subsequent success. Clients still need backoff, retry limits, and operation safety awareness.

## 5. Designing a stable, bounded error contract

### 5.1. Use structured formats instead of arbitrary strings

RFC 9457 defines Problem Details for HTTP APIs, including JSON with media type `application/problem+json`. Its goal is describing problems at HTTP interfaces, not providing an internal debugging tool. Projects can adopt this model instead of inventing a custom error envelope. [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)

| Member | Meaning in design |
|---|---|
| `type` | URI identifying the problem type; primary Problem Details identifier |
| `title` | Short human-readable summary, localizable |
| `status` | Matching status supplied by the origin, consistent with contract |
| `detail` | Safe explanation for this specific occurrence |
| `instance` | Occurrence reference if needed; not log-reading permission |
| Project extensions | Schema-defined fields like app code or request ID, never exception objects |

Clients must not branch on `detail` or localized strings. If a project adds `code`, define a stable relationship with `type` so the two identifiers never contradict each other. Extensions and examples below are choices of the sample system.

### 5.2. Example of a disclosable business error

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: en
Cache-Control: no-store
X-Request-ID: req-test-042

{
  "type": "https://api.example.invalid/problems/course-capacity-reached",
  "title": "Unable to enroll",
  "status": 409,
  "detail": "The class is full. Please choose another class or check again later.",
  "code": "COURSE_CAPACITY_REACHED",
  "requestId": "req-test-042"
}
```

This is illustrative data. That a class is full may only be disclosed in flows where the caller is permitted to know that state. Never leak this message to a cross-tenant request before authorization.

`requestId` is a server-generated or policy-validated reference. Holding a request ID grants no permission to view another user's records, logs, or state. Support lookup channels still need separate authorization.

In the example, `no-store` is the policy for error responses in flows with user context. Do not treat it as mandatory for every public error, though cache policy must always be decided to avoid cross-user response sharing.

### 5.3. Validation errors without reflecting submitted values

An extension can represent fields and rules as:

```json
{
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "path": "/quantity",
      "code": "OUT_OF_RANGE",
      "params": { "min": 1, "max": 10 }
    }
  ]
}
```

This snippet only illustrates a contract extension, not a complete Problem Details document. `path` and rule codes must come from approved schemas. Never return passwords, tokens, emails, or input strings in `rejectedValue` just to highlight input fields.

Cap error counts, lengths, and parameter data. If errors are truncated, define schema-compliant semantics rather than silently slicing mid-JSON or producing invalid payloads.

## 6. Error-mapping architecture and enforcement boundaries

### 6.1. Separating internal errors from public representations

```mermaid
flowchart LR
    C[Client] --> E[Gateway and protocol layer]
    E --> A[Authentication and authorization]
    A --> B[Business processing]
    B --> M[Map error by catalog and permissions]
    A --> M
    M --> P[Schema-compliant public response]
    P --> C
    B --> L[Data-minimized investigative event]
    M --> L
    L --> S[(Authorized internal store)]
```

The mapping layer receives internal info but builds responses strictly from permitted fields. Never serialize an exception and strip a few properties; objects can carry nested causes, parameters, or library-added data.

Error catalogs should include recognized internal types, public codes, statuses, localized messages, disclosure conditions, headers, action guidance, and log levels. Multiple internal errors may map to one public code when anti-distinction is required.

Never catch all exceptions into one specific business code. A programming bug should not be presented as "course not found" merely because both hit the same `catch`.

### 6.2. Pseudocode for error adapter

```text
function createClientError(failure, trustedContext):
    requestId = serverControlledRequestId(trustedContext)
    classification = classifyKnownFailure(failure)
    policy = publicErrorCatalog.resolve(
        classification,
        trustedContext.disclosureScope
    )

    if policy is missing or invalid:
        policy = minimalInternalErrorPolicy()

    response = constructAllowedProblemFields(
        policy = policy,
        safeParameters = selectApprovedParameters(failure, policy),
        requestId = requestId,
        language = chooseSupportedLanguage(trustedContext)
    )

    recordProtectedDiagnosticEvent(
        requestId,
        classification.safeInternalCode,
        trustedContext.authorizedDiagnosticScope
    )

    if not validatePublicErrorContract(response):
        return minimalStaticErrorResponse(requestId)

    return response
```

This is architectural pseudocode, not a complete handler. Response builders never call `exception.toString()` or place `exception.message` directly into `detail`. Safe parameters are chosen per error type, never passed as an arbitrary map.

Investigative events can hold additional permitted details in a dedicated area, subject to minimization and protection policies. "Logged only on the server" does not authorize dumping all secrets or bodies.

If logging fails, the adapter must never return logger exceptions to clients or recurse infinitely. Bounded fallbacks and error metrics are required; for mandatory audits, specify separately whether the business action may proceed.

### 6.3. Global handlers do not cover all errors

Inventory errors originating at:

- Gateways, WAFs, reverse proxies, size limits, and rate limiters.
- Parsers, routers, authentication filters, serializers, and pre-controller validators.
- Controllers, services, transactions, and upstream clients.
- Asynchronous jobs and job-status lookup APIs.
- Streaming, WebSocket, or other product-supported protocols.

For organization-controlled layers, specify safe formats and content. For components unable to emit the same schema, define that response class and compatible client fallbacks, verifying no detail leaks.

Do not claim every error on the Internet yields an application JSON body. Network drops, TLS failures, or CORS blocks prevent clients from reading bodies. Clients still need safe local messages and must not equate missing bodies with non-execution on the server.

### 6.4. Started responses and other protocols

Once status and headers are sent, servers typically cannot replace a streaming response with a fresh JSON error. Never append stack traces or error objects to the end of content and treat it as valid.

Specifications must define per-protocol behavior: controlled stream termination, contract-defined error frames, or queryable job status. Business codes can map across protocols, without forcing HTTP statuses onto channels lacking those semantics.

An error message also does not roll back data. Transaction state and external effects must be handled in the business layer; adapters accurately report what is known so clients take safe next steps.

## 7. Requirements for clients displaying and handling errors

### 7.1. Separating error identifiers from prose

Clients branch on `type` or contract-defined codes, never by searching substrings in `title` or `detail`. Translations, punctuation, or explanatory phrasing can change without breaking logic.

Upon encountering an unknown error type, clients display a safe fallback, retain an appropriate support request ID, and avoid inferring risky actions. Never fetch `type` URIs or body-supplied URLs to execute instructions; support links require explicit destination and opening policies.

Never convert every `401` into blindly resending the original request after login. Avoid authentication loops and replay operations only when contracts indicate safety, especially for non-idempotent business actions.

### 7.2. Never place messages into execution contexts

Messages from APIs remain untrusted data. Browsers render them via text nodes or proper encoding; never inject them directly into HTML, scripts, arbitrary templates, or notifications with links built from unverified inputs.

In particular, never insert raw URLs, headers, or request filenames into response headers or HTML lines of error pages. A proper JSON serializer prevents some syntax bugs but does not protect clients that subsequently insert strings into HTML.

If rich-formatted messages are allowed, specify component contracts and sanitization separately. Never skip client display boundaries because the source is an "internal API."

### 7.3. Localization and accessibility

In the sample system, machine-readable codes do not vary by locale. Servers or clients select messages from supported languages, with clear fallbacks for missing translations. Locale values must never select arbitrary files or templates from client data.

Messages should be concise, state actionable steps, and avoid vague blame. For validation, highlight affected fields, provide summaries where needed, and support assistive technologies. Do not rely solely on color or fleeting toasts for critical errors.

When users must re-authenticate or resolve conflicts, explain appropriate next steps. Never ask them to send passwords, tokens, or screenshots full of personal data to support.

### 7.4. Caches, state, and client-side notifications

Notifications holding one user's context must never be reused for another via shared caches or post-logout state. Clients must clear relevant state when switching accounts or tenants.

If preserving drafts upon errors, define which fields are kept and where. Never persist passwords or sensitive data to durable storage merely to make retries convenient.

If responses are unreadable, clients use local messages rather than rendering raw proxy HTML or text. Distinguish "unknown outcome" from "server definitely rejected the operation."

## 8. Writing verifiable security requirements

### 8.1. Statement structure

> When **[error class]** occurs under **[context and permissions]**, the system must return **[status, schema, code, and information level]**. It must not disclose **[prohibited data groups]**. The client must **[appropriate action]**. Verify by **[test cases and observation points]**.

Weak requirement: "Errors must be friendly and leak no info." This omits recipient, information types, format, action, and evidence.

More concrete requirement: "For exceptions unrecognized by the catalog on public API flows, responses must use `INTERNAL_ERROR` and fallback wording; bodies and headers must contain no exception messages, class names, SQL, internal paths, or fixture secrets."

### 8.2. Sample requirements suite

| ID | Requirement statement | Acceptance criteria and evidence |
|---|---|---|
| REQ-ERR-01 | Every public code must define status, schema, messages, disclosure rules, and action guidance in the catalog. | Cross-check endpoints and error origins; undefined codes never auto-emit details. |
| REQ-ERR-02 | Unexpected errors must use safe fallbacks, returning no exceptions or internal data outside profile. | Inject faults with SQL, path, secret, and PII fixture markers; inspect actual bodies, headers, and error pages. |
| REQ-ERR-03 | Anti-enumeration auth scenarios must be indistinguishable across defined public attributes. | Compare nonexistent, wrong-credential, and locked accounts across content, status, headers, redirects, and timing measurements. |
| REQ-ERR-04 | Object errors must obey resource-existence permissions, including cross-tenant. | Probe real unauthorized IDs, nonexistent IDs, and data-dependent validation errors; no prohibited disclosure. |
| REQ-ERR-05 | Machine codes are locale-independent; Problem Details if used must keep `type`, `code`, and `status` consistent per contract. | Switch languages and translations; clients behave properly; detect body `status` mismatches. |
| REQ-ERR-06 | Validation returns only approved fields, codes, and safe parameters; never reflects sensitive values. | Fixtures with passwords, tokens, emails, nested objects, and arbitrary keys; responses fit schema and limits. |
| REQ-ERR-07 | Retry guidance must match effect state and operation idempotency mechanisms. | Post-commit timeouts and pre-commit errors produce accurate responses or lookup behavior without blind retries. |
| REQ-ERR-08 | Clients must fall back safely on unknown or bodyless errors and render data as safe text. | Test malformed JSON, proxy HTML, new codes, markup strings, and network loss; no execution or out-of-profile raw display. |
| REQ-ERR-09 | Public request IDs grant no detail-read rights; support APIs and logs enforce separate authorization. | Probe another user's ID, forged IDs, and client headers with data; unauthorized investigative lookups blocked. |
| REQ-ERR-10 | Gateways, parsers, auth filters, and serializers must have safe error policies; format exceptions handled by clients. | Trigger pre-controller errors, oversized responses, and serialization errors; no default debug pages or stack traces. |
| REQ-ERR-11 | Fallbacks must not escalate permissions, alter business rules, or claim unverified rollbacks. | Inject policy, dependency, and logger faults; sensitive actions never proceed merely because handlers returned errors. |
| REQ-ERR-12 | Caches, locales, and account switches must not leak another user's or tenant's responses. | Switch principals, tenants, languages through caches; messages and references stay bound to proper context. |

### 8.3. Quantifying parts requiring bounds

A project may set sample bounds: max 20 validation items, max 500 characters per detail, and application error bodies no larger than 8 KiB in the defined profile. These are technical examples to align with real needs and enforce before serialization.

Never blindly truncate raw data to meet size limits: a truncated token slice can still be sensitive. Reconstruct using permitted fields, keep valid documents, and convey clear truncation semantics.

Adapter processing time can be measured under reference load, configuration, and in-scope error counts. If over budget, optimize the path rather than dropping safe mappings or returning raw exceptions to save overhead.

## 9. Linking public responses to internal investigations

### 9.1. One event with two information tiers

Client responses must be minimal and authorized. Internal events must enable operations investigations while enforcing classification, access limits, and retention.

An audit or diagnostic event may record request ID, public error code, safe internal classification, service version, timestamp, and confirmed execution outcome. Deeper details belong only in areas with matching purpose and permissions.

Never log full requests or exception chains by default and treat that as an adequate trade-off for sanitizing responses. Sensitive data can be copied from logs into alerts, tickets, or bug trackers.

### 9.2. Fallbacks must have minimal dependencies and avoid error loops

Fallback paths should have minimal known content, reliable serialization/response logic, and memory bounds. Avoid requiring database queries or remote translation services just to report an unexpected error.

If the catalog or translations are unavailable, return a safe message in the specified fallback language. If the client connection is lost, record delivery state appropriately without falsely claiming the client received the error.

Monitor fallback counts, schema failures, status inconsistencies, repeated retries, and pre-controller errors. Metrics use finite codes, never attaching exception messages, emails, or raw URLs as labels.

## 10. Testing error messages as a security surface

### 10.1. Checking what must appear and what must not

A response with `code = INTERNAL_ERROR` does not prove safety if the same body contains a `cause` field with a stack trace. Tests must combine allowlisted schemas with canary fixtures marking prohibited data.

Fixtures should use synthetic data: test addresses, fake class names, fake paths, dummy token strings, and markup content. Never use real secrets to prove secret suppression.

Observation points include status, body, headers, cookies, redirects, error pages, UI alerts, and support links. For mobile apps or service integrations, verify client adapters and retry behavior as well.

### 10.2. Test case matrix

| Test case | Setup or action | Expected result |
|---|---|---|
| TC-ERR-01 | Exception containing SQL, path, fake token, and PII fixture markers | Public response omits prohibited fields or values across all defined parts |
| TC-ERR-02 | Nonexistent, wrong-credential, or locked account in protected group | Creates no out-of-policy differences across content, status, headers, or redirects |
| TC-ERR-03 | Measure auth cases repeatedly under identical conditions | Detect and assess timing differences; never conclude from a single sample |
| TC-ERR-04 | Real out-of-tenant ID vs nonexistent ID | Follows existence-permission policy; leaks no name, tenant, or private attributes |
| TC-ERR-05 | Validation with password, token, email, and nested object | Returns only approved paths, codes, and parameters; reflects no values |
| TC-ERR-06 | Change locale and remove translation | Machine code stays stable; safe fallback with no template errors or paths |
| TC-ERR-07 | Body status differs from error-originating layer's expected status | Verification catches contract mismatch; does not treat body status as transport status |
| TC-ERR-08 | Client receives new code, invalid JSON, or proxy HTML | Local fallback; does not render raw content or execute markup |
| TC-ERR-09 | Timeout after business commit | Does not instruct or auto-retry assuming non-execution; provides proper reconciliation |
| TC-ERR-10 | Contract retry of idempotent operation | Preserves key semantics and retry limits; zero duplicate effects outside contract |
| TC-ERR-11 | Another user's request ID, forged ID, or oversized header | Grants no log-read rights; reflects no unauthorized content |
| TC-ERR-12 | Gateway, parser, auth filter, and serializer errors | No debug pages or internal details; client handles defined format class |
| TC-ERR-13 | Logger, catalog, or translation service failure | No recursion, no new leaked exceptions, no privilege expansion or business bypass |
| TC-ERR-14 | Switch accounts, tenants, or traverse shared caches | Does not show another user's messages or references |
| TC-ERR-15 | Error occurs after stream begins | Follows stream contract; appends no arbitrary JSON or stack trace |
| TC-ERR-16 | Exceed error count and parameter length limits | Document remains valid, truncated per rules without slicing sensitive payloads |
| TC-ERR-17 | New controller or framework config change | New errors traverse approved policy instead of reverting to default debug responses |

Test through actual ingress in the test environment, not just unit-calling handlers with mocked exceptions. Proxy or parser errors may trigger before that handler runs.

### 10.3. Comparing anti-enumeration responses properly

Do not demand byte-for-byte identity between two responses when they legitimately differ in random request IDs or allowed timestamps. Predefine permitted variation versus variation that distinguishes sensitive states.

After discounting permitted variation, compare schemas, codes, profile-aligned lengths, headers, redirects, and subsequent behavioral paths. A generic message where only real accounts set a special cookie still forms an enumeration signal.

For timing, use multiple samples, controlled environments, documented loads, and inspect distributions rather than averages alone. Criteria and evaluation methods should be set by security teams per adversary model. Do not treat close p95 values as absolute proof against inference channels.

### 10.4. Given–When–Then criteria

```gherkin
Scenario: Object errors do not disclose resources of another tenant
  Given a user belonging to tenant-test-a
    And resource resource-test-b belonging to tenant-test-b
    And policy prohibits the user from knowing that resource exists
  When the user calls the API with resource-test-b
  Then the response obeys the defined existence-hiding policy
    And neither the resource name nor tenant appears in body, headers, or redirects
    And the request ID does not grant access to unauthorized internal logs
    And no extra access to resource-test-b data or actions is granted
```

Add concurrency cases between permission revocation and in-flight requests. Security and outcome guarantees must rest on designed business boundaries, not solely on final message text.

### 10.5. Limitations of evidence

Marker scanning catches known leak classes but does not cover every encoding transformation or unseen bug. Combine prohibited-data catalogs, schemas, effective-config checks, error-branch coverage, and disclosure permission reviews.

Reports must identify endpoints, clients, locales, infrastructure layers, versions, and fixtures. Never declare an entire system secure from one screenshot lacking a stack trace.

## 11. Managing catalogs, configurations, and operations

### 11.1. Error catalogs are contracts with lifecycles

Each catalog entry should define a stable ID, internal description, public type or code, status, message templates, allowed parameters, disclosure scope, retry guidance, and owner.

When adding codes, assess impact on old clients and fallbacks. When changing code meaning, define compatibility or versioning strategies; never keep a code while shifting from "guaranteed unexecuted" to "indeterminate outcome" without updating contracts.

Translations may adjust phrasing but must not add unauthorized information or conflicting instructions. Inspect placeholders carefully, especially spots prone to interpolating free-form data.

### 11.2. Production configuration and support paths

Debug modes, default error pages, and framework exception displays must have managed states. Never rely solely on developers remembering to toggle a setting before release.

If environments or diagnostic tools allow deeper views, enforce separate authentication, authorization, purpose, time limits, and auditing. Never turn a public endpoint into a debug endpoint via a client-asserted flag.

Support may ask for request IDs, timestamps, and minimal action descriptions. Never ask users to send passwords or tokens to look up errors. Support documentation must show how to share information safely.

### 11.3. Monitoring contract errors and responding to leaks

Monitor fallback counts, out-of-catalog responses, unknown client codes, schema failures, proxy-originated errors, and abnormal retry chains. Metrics use finite names and labels, omitting raw details.

When a response data leak is found, identify the originating layer, recipient scope, timeframe, caches, and related copies. Fixing UI display alone is insufficient if the API or proxy still returns the data.

If secrets leaked, handle secret exposure per incident response procedures; changing messages or templates does not revoke tokens someone already saw. Protect investigative evidence instead of pasting payloads into broad-access tickets.

### 11.4. Recovery and dependency changes

Application rollbacks, config restores, framework upgrades, gateway swaps, or enabling instrumentation can route errors down different paths. Before reopening flows, verify error pages, debug flags, caches, and mappings comply with current policy.

Sharing a common library does not prove every service is configured identically. Verify versions, effective configs, and boundary tests for each service.

## 12. Tracing requirements from risks to evidence

| Risk | Requirements | Architectural decision | Key evidence | Example owner |
|---|---|---|---|---|
| R-ERR-01 | REQ-ERR-01, REQ-ERR-02 | Catalog and public DTO, fallback never serializes exceptions | TC-ERR-01, TC-ERR-05 | Application and security teams |
| R-ERR-02 | REQ-ERR-03 | Authentication response grouping policy and matched execution paths | TC-ERR-02, TC-ERR-03 | Identity team |
| R-ERR-03 | REQ-ERR-04 | Resource-existence permissions and tenant checks | TC-ERR-04 | Authorization team, data owners |
| R-ERR-04 | REQ-ERR-05, REQ-ERR-08 | Stable codes, client fallbacks, and locale separation | TC-ERR-06 to TC-ERR-08, TC-ERR-17 | API, web, and mobile teams |
| R-ERR-05 | REQ-ERR-07 | Effect-state model, lookups, and idempotency | TC-ERR-09, TC-ERR-10 | Business domain team |
| R-ERR-06 | REQ-ERR-06, REQ-ERR-08 | Permitted parameters and context-aware rendering | TC-ERR-05, TC-ERR-08, TC-ERR-16 | Application team |
| R-ERR-07 | REQ-ERR-10, REQ-ERR-11 | Multi-layer error controls and minimal-dependency fallbacks | TC-ERR-12, TC-ERR-13, TC-ERR-15 | Platform team |
| R-ERR-08 | REQ-ERR-09 | Correlation-only request IDs, separately authorized support queries | TC-ERR-11 | Operations and security teams |
| R-ERR-09 | REQ-ERR-08, REQ-ERR-12 | Clients distrust raw responses; isolate state and caches | TC-ERR-08, TC-ERR-14 | Client and platform teams |

Re-evaluate requirements whenever changing endpoints, authentication mechanisms, tenant models, schemas, languages, or proxy layers. Passing evidence on a prior version does not prove every response on the new version remains compliant.

Traceability helps implementers see why one error needs a generic message while another names a field. It also helps reviewers spot whether changes weaken client recovery or open new disclosure channels.

## 13. Applied exercise

An enrollment API returns `exception.getMessage()` in `message` and always returns status `200`. The login screen reports distinct messages for "account does not exist," "wrong password," and "account locked." Resource endpoints return the tenant name in access-denied errors. On timeout, the mobile app automatically resends the request. The gateway serves a default HTML error page and the client injects raw responses into alerts.

Build an improvement specification:

1. Identify at least six risks and the layers that can generate errors.
2. Build a catalog covering validation, authentication, authorization, conflict, rate limiting, and unexpected errors.
3. Design a public schema defining relationships between `type`, `code`, `status`, `locale`, and `requestId`.
4. Write at least six requirements with IDs, disclosure scope, fallback behavior, and acceptance criteria.
5. Define messages and client behavior for post-commit timeouts, including retry or status-lookup conditions.
6. Design test cases for anti-enumeration, cross-tenant probing, markup injection, caching, and pre-controller errors.
7. Explain how to retain necessary investigative details without exposing exceptions or secrets to clients.
8. Identify remaining limitations, especially already-committed effects, lost connections, and differences from infrastructure outside direct control.

A sound design preserves both utility and disclosure limits: clients know valid next steps, machine codes stay stable, public info matches permissions, and operations teams retain protected evidence for investigations. That is the foundation for turning error-message requirements into implementable, measurable, and verifiable security behavior.
