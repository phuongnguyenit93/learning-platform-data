# Centralized Schemas, Error Handlers, and Security Headers

## Objectives

Applications with multiple controllers, APIs, services, and UIs frequently duplicate three sets of controls: validating data structures, converting errors into consistent responses, and applying security headers. When each endpoint defines its own rules independently, minor discrepancies quickly create vulnerabilities: one route forgets body size limits, one exception handler returns stack traces, or an error response omits protective headers.

A centralized architecture shares contracts, secure defaults, and common handling logic. Nevertheless, data still must be validated at every trust boundary and according to the business rules of the service owning the resource. A shared schema does not automatically grant permissions, a shared error handler must not disclose internal details, and a header middleware cannot replace output encoding.

After this lesson, you will be able to:

- Design shared schemas and validation while still checking at each entry point.
- Separate API contracts, DTOs, and domain models to prevent mass assignment.
- Build a centralized error handler with stable error codes and non-leaking responses.
- Apply consistent security headers across applications, gateways, and CDNs.
- Manage exceptions by endpoint, version, and environment without weakening default policies.
- Test success, error, redirect, and preflight responses along the real execution path.

## 1. Why a Centralized Architecture Is Needed

When each component independently implements validation, error mapping, and security headers, configuration drift easily occurs:

- One API checks string length while another skips it.
- One JSON parser enforces a depth limit while another uses a broader default.
- One controller returns stable error codes while another returns raw exception messages.
- HTTP 200 responses carry a CSP while HTTP 500 responses from an error path omit it.
- A reverse proxy adds `X-Frame-Options` while the application sends a conflicting `CSP frame-ancestors` policy.
- One service uses an exact CORS allowlist while another reflects every `Origin`.

A centralized architecture establishes shared components and contracts:

1. **Schemas/contracts:** define structure, types, limits, and versions of exchanged data.
2. **Validation components:** reusable parsers, validators, and DTO constraints.
3. **Error handling:** maps errors into structured public responses and controlled internal logs.
4. **Security header policy:** default headers, owned exceptions, and deployment rules at the right layer.
5. **Observability/audit:** records versions, validation outcomes, error codes, and active policy states.

Centralization means sharing patterns and secure defaults. Each service remains responsible for verifying data, access permissions, and business invariants at the boundaries it owns.

## 2. Reference Architecture

A request traverses multiple layers. Each layer has a clear responsibility:

~~~text
Browser / API client / other service
                 |
                 v
        CDN / Reverse proxy
        - TLS and request size limits
        - Edge headers if assigned
                 |
                 v
          API Gateway / WAF
        - Routing and rate limits
        - Appropriate contract checks
                 |
                 v
          Application entry point
        - Authentication
        - Parsing and schema validation
        - DTO mapping
                 |
                 v
          Service / domain layer
        - Authorization
        - Business invariants
        - Business decisions
                 |
                 v
          Output / response layer
        - Context-specific encoding
        - Error mapping
        - Security headers
                 |
                 v
               Client
~~~

Not every control needs to run at every layer. For instance, the gateway can bound total request size before the application parses; the service still validates schema and permissions per its contract. Headers can be set at the gateway or application, provided a single clear owner is designated and the final response received by the client is verified.

## 3. Centralizing Schemas and API Contracts

Schemas describe the shape of data accepted by an API or message. Contracts can be published using OpenAPI, JSON Schema, Protobuf, or a format suitable for the system.

A contract must specify:

- Required and optional fields.
- Data types and representations for timestamps, IDs, decimals, or binary data.
- Min/max bounds, string lengths, patterns, and enums.
- Array cardinality and object depth.
- Handling of unknown fields, `null`, and missing fields.
- Versioning, backward compatibility, and deprecation rules.
- Error codes and associated error response formats.

Condensed JSON Schema example for a profile creation request:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["displayName", "email"],
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "email": {
      "type": "string",
      "format": "email",
      "maxLength": 254
    },
    "locale": {
      "type": "string",
      "enum": ["vi-VN", "en-US"]
    }
  }
}
~~~

This schema checks only structure and basic data constraints. It does not prove the email belongs to the sender, that the sender has permission to edit the profile, or that the locale conforms to account policy.

Choosing `additionalProperties: false` versus allowing extensible fields depends on the contract and versioning model. For sensitive APIs or state-updating DTOs, rejecting unknown fields catches misbehaving clients or mass assignment attempts. For extensible event contracts, consumers may be permitted to ignore new fields under published compatibility rules.

## 4. Share Schemas, Yet Validate at Every Trust Boundary

A shared schema registry or contract package reduces divergent definitions. However, each receiving service must perform validation at its own boundary. Never assume a gateway or upstream service validated properly.

Entry points to examine:

- HTTP request body, path, query, and headers.
- Message queues, event buses, and webhooks.
- File imports: CSV, JSON, XML, or archives.
- Caches or data re-read from storage.
- Responses from other services.
- Admin consoles, batch jobs, and internal tasks.

Every boundary must enforce parser and resource limits before running expensive logic, then validate schemas, types, ranges, cross-field relationships, and business rules.

Do not reuse one DTO across every flow merely because field names overlap. Create requests, update requests, and read responses typically have different mutability permissions. Dedicated per-action DTOs reduce the risk of clients supplying extra sensitive fields that accidentally bind into entities.

## 5. Separating Contract DTOs from Domain Models

DTOs represent the data structures exchanged at the API boundary. Domain models capture internal business state and rules within the service. Never map untrusted payloads directly into entities or privileged objects.

Java example:

~~~java
public record CreateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @NotBlank
    @Email
    @Size(max = 254)
    String email,

    @Pattern(regexp = "vi-VN|en-US")
    String locale
) {}
~~~

The controller receives the validated DTO:

~~~java
@PostMapping("/profiles")
public ResponseEntity<ProfileResponse> createProfile(
        @Valid @RequestBody CreateProfileRequest request,
        Authentication authentication) {

    Profile created = profileService.create(
        authentication.getName(),
        request.displayName(),
        request.email(),
        request.locale()
    );

    return ResponseEntity.status(HttpStatus.CREATED)
        .body(ProfileResponse.from(created));
}
~~~

This example illustrates Bean Validation. The application still needs request size limits before deserialization, identity authentication, authorization checks, and domain invariants inside the service. Never accept fields such as `role`, `tenantId`, `approved`, or `accountStatus` in a DTO if the caller is not permitted to control them.

Do not treat validation annotations as an authorization mechanism. Validation answers whether data has the right shape and value domain; authorization answers whether the caller has permission to perform the action on that resource.

## 6. Schema Versioning and Compatibility Management

Contracts shared across multiple services require versioning to avoid staggered deployment breaks.

Changes that are generally more compatible:

- Adding optional fields that older consumers can ignore.
- Adding enum values when consumers are designed to handle unknown values safely.
- Relaxing limits after impact evaluation and resource testing.

Changes that can break compatibility:

- Removing or renaming required fields.
- Changing field types or units.
- Changing business semantics while keeping the same field name.
- Tightening enums or validation such that previously valid data is rejected.
- Changing how `null`, missing fields, or timestamps are interpreted.

Contract change workflow:

1. Generate a semantic diff and identify impacted consumers.
2. Check backward/forward compatibility.
3. Run contract tests across providers and consumers.
4. Release the new schema version or published compatibility rules.
5. Deploy in safe order, supporting two versions concurrently when needed.
6. Monitor validation errors and usage of the old version.
7. Retire the old version after the announced deprecation window.

Never update a shared schema package and assume every service immediately runs the new version. Track the actual deployed version of each service and check for drift.

## 7. Centralized Error Handlers: Public Responses vs. Internal Logs

A shared error handler ensures responses follow a stable structure without exposing internal exception details to clients. Public responses need enough detail for clients to handle; internal logs need enough detail for investigation while remaining protected.

An error response might look like:

~~~json
{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Request validation failed",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "detail": "One or more fields are invalid.",
  "instance": "/api/profiles",
  "traceId": "01JEV2Y8QX",
  "violations": [
    {
      "field": "displayName",
      "code": "TOO_LONG"
    }
  ]
}
~~~

Never include raw rejected values, stack traces, SQL, internal file paths, hostnames, tokens, or unfiltered exception messages in responses. Return only defined field names and defined error codes if clients need per-field error display.

### 7.1. Stable Error Classification

| Error category | Common HTTP status | Public response |
| --- | --- | --- |
| Invalid parse or schema | 400 | Validation error code and fields to fix |
| Unauthenticated | 401 | Required authentication challenge per protocol |
| Unauthorized | 403 or 404 per policy | Generic error code without disclosing sensitive resources |
| Not found | 404 | Resource-not-found code |
| State conflict | 409 | Actionable conflict code |
| Too many requests | 429 | Rate-limit code and `Retry-After` if appropriate |
| Transient dependency failure | 502, 503, or 504 | Upstream/service-unavailable code |
| Unexpected failure | 500 | Internal-error code and trace ID |

Status codes must align with HTTP semantics and the API contract. Do not return `200` for business errors just to simplify client code. For `401`, retain required authentication headers such as `WWW-Authenticate`; for `405`, retain `Allow`; for `429`, return `Retry-After` when appropriate.

### 7.2. Detailed Server-Side Logging

The server can record exceptions, stack traces, and dependency context inside log storage with proper access controls. Attach a trace ID or correlation ID to link public responses with internal logs.

Do not log full request bodies by default. Redact passwords, tokens, cookies, API keys, and PII; enforce length limits; use structured logging; neutralize CR/LF and control characters. The error handler must not create an unredacted copy of raw payloads in logs.

## 8. Spring `ControllerAdvice` Example

In Spring, a `@RestControllerAdvice` class can standardize controller errors:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "One or more fields are invalid."
        );
        problem.setTitle("Request validation failed");
        problem.setProperty("code", "VALIDATION_FAILED");
        problem.setProperty("traceId", TraceContext.currentId());

        List<Map<String, String>> violations =
            exception.getBindingResult().getFieldErrors().stream()
                .map(error -> Map.of(
                    "field", error.getField(),
                    "code", mapValidationCode(error.getCode())
                ))
                .toList();

        problem.setProperty("violations", violations);
        return ResponseEntity.badRequest().body(problem);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> handleUnexpected(Exception exception) {
        String traceId = TraceContext.currentId();
        log.error("Unhandled API error traceId={}", traceId, exception);

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "An unexpected error occurred."
        );
        problem.setTitle("Internal server error");
        problem.setProperty("code", "INTERNAL_ERROR");
        problem.setProperty("traceId", traceId);

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(problem);
    }
}
~~~

This is an illustrative example for Spring Framework supporting `ProblemDetail`; exact APIs depend on version. `mapValidationCode` must return stable codes rather than forwarding free-form validator messages. `TraceContext` must return an ID generated or validated at the boundary; never trust an arbitrary header a client could use for log spoofing.

`ControllerAdvice` does not necessarily catch errors raised before entering MVC—such as errors in servlet filters, the Spring Security filter chain, reverse proxies, or gateways. Standardize error responses at every owning layer and verify the final response across the actual request path.

## 9. Do Not Let the Error Handler Become a Leak Source

Common mistakes:

- Returning `exception.getMessage()` for all errors.
- Returning stack traces or dependency class names.
- Returning SQL queries, table names, filesystem paths, or internal hostnames.
- Echoing rejected values inside `violations`, including tokens or PII.
- Using one message for validation and system errors while returning wrong status codes.
- Omitting required headers when generating error responses.
- Throwing another exception inside the error handler and letting the framework render a default HTML error page.

Use stable error codes and controlled public messages. Detailed diagnostics belong in internal logs with redaction, retention, and access control. For upstream errors, map them to internal error codes; never forward raw response bodies or exception text from another service.

## 10. Centralizing Security Headers at the Right Layer

Security headers can be set at the application, API gateway, reverse proxy, or CDN. Decide clearly which layer owns which header to avoid missing, duplicate, or conflicting headers.

| Header | Purpose | Configuration notes |
| --- | --- | --- |
| `Content-Security-Policy` | Restricts scripts, styles, frames, connections, and browser resources | Policy is application-specific; nonces must be unique per response if used |
| `Strict-Transport-Security` | Instructs browsers to use HTTPS for the max-age period | Send only over HTTPS; consider `includeSubDomains` once all subdomains are ready |
| `X-Content-Type-Options: nosniff` | Prevents certain MIME-sniffing behaviors | Pairs with accurate `Content-Type` responses |
| `Referrer-Policy` | Limits referrer information transmitted | Choose a level fitting the product flow |
| `X-Frame-Options` | Restricts framing in legacy browsers | Align with `CSP frame-ancestors` to avoid conflicting policies |
| `Permissions-Policy` | Restricts specific browser features | Permit only required features |
| `Cache-Control` | Controls caching, especially for sensitive data | Use `no-store` for sensitive responses per policy |
| CORS response headers | Specifies which origins may read cross-origin responses | Use exact allowlists; never combine wildcard with credentials |

Not every header needs the same value on every route. For example, CSP differs between HTML apps and JSON APIs; `Cache-Control` depends on sensitivity; CORS depends on client origins. Manage default policies centrally and document exceptions with owner, justification, and expiration date.

## 11. Policy-Based Header Configuration Examples

For HTML responses, a baseline might include:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
X-Frame-Options: DENY
~~~

This is an illustrative baseline, not a complete policy for every application. CSP must be intentionally extended for scripts, styles, images, fonts, and connect sources actually required. If nonces are used, the application must generate a cryptographically random nonce per HTML response and apply it consistently to both the header and approved scripts.

For API responses carrying sensitive data:

~~~http
Cache-Control: no-store
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Content-Type: application/json
~~~

Do not blindly attach an HTML CSP to JSON responses without reason. What matters is an accurate `Content-Type`, preventing browsers from sniffing responses as HTML, and applying cache policies suited to the data.

HSTS must be set at a layer guaranteeing responses are served only over HTTPS. Never send HSTS over HTTP and assume the browser protects the current connection. Enable `includeSubDomains` only when all relevant subdomains support HTTPS; `preload` requires a dedicated review process because it is difficult to roll back quickly.

## 12. Security Headers Must Appear on Error and Redirect Responses

A common mistake is middleware adding headers only to success responses. Browsers still receive `400`, `401`, `403`, `404`, `429`, and `500` responses; those responses also require policy headers.

Verify:

- Responses produced by controllers.
- Responses produced by `ControllerAdvice`.
- Responses from authentication entry points and access-denied handlers.
- Responses produced by servlet filters or gateways.
- `3xx` redirect responses.
- Static content and file download responses.
- Responses for non-existent routes and unsupported methods.

Do not assume application headers survive if the gateway replaces responses or renders its own error pages. Conversely, if both the gateway and application set the same header, verify the browser receives a consistent value; some headers can merge in unintended ways.

For CSP, multiple policies can be enforced by the browser simultaneously in the stricter intersection. Thus, two layers emitting different policies do not simply result in the downstream layer overriding the upstream one. Pick a single owner or establish a clear merge/validation workflow.

## 13. CORS, CSP, and Security Headers Do Not Replace Each Other

CORS and CSP are often configured near each other yet serve different purposes:

| Mechanism | Controls |
| --- | --- |
| CORS | Which origins' JavaScript the browser permits to read cross-origin responses |
| CSP | Which types of content/origins the browser is allowed to load or execute |
| HSTS | Browser preference for HTTPS to a host during the policy duration |
| `X-Content-Type-Options` | Prevents browsers from guessing MIME types in certain situations |
| `Referrer-Policy` | What referrer info is sent on navigation/resource requests |
| Authentication | Caller identity |
| Authorization | Permissions on resources and actions |
| Output encoding | Whether data is interpreted as syntax at a sink |

Do not rely on CORS to protect an API from all clients; non-browser clients are not bound by CORS. Do not use CSP to replace output encoding or HTML sanitizers. Do not substitute headers for authentication, authorization, or CSRF protection.

## 14. Organizing Shared Libraries and Policy Ownership

A shared architecture can provide:

- Versioned schema/DTO contract packages.
- Parser/validator suites with safe defaults.
- Error response models and error code mappings.
- Logging helpers with structured fields and redaction.
- Security header starters or policy configurations.
- Contract test fixtures and regression corpora.

However, avoid building one monolithic library containing every business rule. Each service must own validation and authorization for the data it processes. Shared libraries should contain only genuinely shared, stable, versioned rules.

Define owners:

| Component | Primary owner | Responsibilities |
| --- | --- | --- |
| API contracts/schemas | API/domain owner | Define fields, semantics, and versions |
| Shared validation package | Platform/security engineering | Parser defaults, shared validators, and dependency updates |
| Business validation | Service owner | Business invariants and authorization |
| Error envelope | API platform | Error schema, error codes, and non-disclosure rules |
| Security header baseline | Security/platform team | Default policies, guidance, and drift checks |
| App-specific CSP/CORS | Application owner with security | Actually required resource sources and origins |
| Gateway/edge headers | Infrastructure owner | TLS, proxy responses, and edge headers |

Every exception requires an owner, justification, scope, environment, expiration date, and verification method. Never allow services to silently disable shared security defaults.

## 15. Safe Rollouts and Changes

When updating schemas, error handlers, or header policies:

1. Create a change request and versioned diff.
2. Identify impacted services, routes, clients, and environments.
3. Run schema compatibility tests, negative validation tests, and error response tests.
4. Verify headers on success, error, redirect, and preflight responses.
5. Deploy to staging and run browser/API integration tests.
6. Roll out via canary or service groups.
7. Monitor validation failures, error codes, CSP violations, and header drift.
8. Confirm runtime versions and roll back if regressions occur.

Never widen an allowlist solely to make failing tests pass. Determine which data or resources are genuinely required and assess security impact before modifying policies.

## 16. Testing Centralized Architecture

Tests must verify each layer as well as the final response:

| Group | Scenarios | Expected outcome |
| --- | --- | --- |
| Schema | Missing fields, wrong types, unknown enums | Rejected per contract |
| Resource limits | Large bodies, deep JSON, oversized arrays | Blocked before resource exhaustion |
| Trust boundaries | Another service returns schema-invalid response | Receiving service rejects or handles fallback safely |
| DTO mapping | Payload includes extra `role`, `tenant`, or `status` | No mass assignment into domain entities |
| Authorization | Valid DTO but unauthorized caller | Rejected independently of schema validation |
| Error envelope | Validation, auth, not-found, and internal errors | Stable status and error codes |
| Information disclosure | Exceptions with SQL, paths, tokens, or stack traces | Absent from public responses |
| Correlation | Forged or malformed request ID | Generated/validated per policy |
| Header success | `2xx` responses | Appropriate headers for content type |
| Header error | `4xx`/`5xx` responses across layers | Headers applied consistently |
| Redirect | `3xx` responses | No conflicting or missing headers outside policy |
| CSP | Nonces and script sources | Per-response nonce; out-of-policy sources blocked |
| HSTS | HTTP and HTTPS endpoints | HSTS emitted only over HTTPS per policy |
| CORS | Allowed/disallowed origins and credentials | Accurate ACAO/ACAC; no arbitrary origin reflection |
| Gateway integration | Gateway writes or strips headers | Browser/client receives intended final policy |
| Version drift | Service running stale schema/header policy | Monitoring flags version mismatch |

Contract tests should run on both providers and consumers. Integration tests should traverse the gateway/CDN if that is the production path. For CSP, CORS, and cookies, verify with real browsers because standard HTTP clients do not enforce the full browser security model.

## 17. Implementation Checklist

- Are contracts/schemas versioned from an authoritative source with clear owners?
- Does every entry point parse, enforce resource limits, and validate schemas?
- Are DTOs separated from entities/domain models and restricted to allowed fields?
- Are authorization and business invariants checked at the service owning the resource?
- Do error responses use stable statuses, error codes, trace IDs, and field violations?
- Do public responses avoid stack traces, SQL, paths, tokens, secrets, and raw rejected values?
- Do internal logs use structured fields, redaction, and access control?
- Does the security header baseline have an owner and time-bound exception policy?
- Are headers present on success, error, redirect, and gateway-generated responses?
- Are CSP nonces generated per response, and is HSTS emitted only over HTTPS?
- Does CORS use exact origin allowlists and handle credentials properly?
- Do the gateway and application avoid emitting duplicate or conflicting headers?
- Are contract, integration, and browser tests tied to deployed versions?
- Is monitoring in place to detect schema/header policy drift across services?

Centralized schemas, error handlers, and security headers reduce configuration drift and establish consistent contracts across the system. Use shared schemas and libraries where standardization fits, while still validating and authorizing at each trust boundary; standardize error responses without leaking internal details; and manage security headers with clear ownership across the entire response path.
