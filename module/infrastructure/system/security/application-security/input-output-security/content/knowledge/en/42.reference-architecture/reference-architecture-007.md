# Checkpoints for Browser, API, and Service-to-Service

Untrusted data crosses multiple boundaries before becoming business state or leaving for another system. A user may enter data in a browser, send a request to an API gateway, trigger a service, and that service may call downstream services or external providers. In the reverse direction, data from databases, queues, partner services, and file imports can be returned to the browser, written to logs, or forwarded to another system.

A secure input/output architecture places controls wherever data changes ownership, format, or context. The browser protects how data is rendered and requests are sent; the edge/gateway bounds traffic and normalizes protocols; the API authenticates, authorizes, and checks contracts; services enforce business invariants; service-to-service connections verify workload identity and call permissions; output adapters control data before sending it to databases, shells, files, logs, or external providers. No single layer can replace all the others.

Crucially, every checkpoint has an owner, a contract, and verifiable evidence. Even if the gateway checked body size, the application still limits stream reads. Even if the API validated the schema, the service still checks resource permissions. Even if a service receives a response from an internal service, that data still must be checked before being passed to another sink. Trust boundaries depend on source and intended use, not merely network location.

## 1. Diagram of Data Boundaries

The diagram below illustrates a typical web flow. Checkpoints must be placed on both inbound and outbound paths:

```mermaid
flowchart LR
    B[Browser] -->|HTTPS request| E[Edge / WAF / Gateway]
    E -->|Authenticated API request| A[API service]
    A -->|Authorized command| S[Internal service]
    S -->|mTLS + scoped identity| D[Downstream service]
    D --> S
    S --> A
    A -->|Response DTO / JSON| B
    A -.->|Audit / security events| L[Logs and monitoring]
    S -.->|Redacted telemetry| L
    B -.->|Rendered HTML / DOM| V[Browser output controls]
```

Every arrow represents a boundary to define: who sends, who receives, what format the data takes, what permissions travel with it, which resource limits apply, and which context the output enters. Data returning from a downstream service must also be treated as input by the calling service.

| Checkpoint | Primary controls | Typical owner | Verification evidence |
|---|---|---|---|
| Browser before sending | Client-side validation for UX, CSRF token when using cookies, no privileged fields sent | Frontend team | Form and request tests; cannot replace server tests |
| Edge / gateway | TLS, byte and timeout limits, rate limits, route/method allowlists, header normalization | Platform/API gateway team | Policies, 413/429 metrics, ingress tests |
| API ingress | Authentication, authorization, content type, schema, DTO, idempotency | API owner | Contract tests, authorization tests, audit events |
| Domain/service | Business invariants, object and tenant permissions, transactions, state transitions | Service owner | Unit/integration tests, database state |
| Service-to-service | Workload identity, mTLS, audience/scope, per-operation authorization | Platform and service owners | Certificate/token policies, access logs, negative tests |
| Egress / adapter | Destination allowlists, parameterization, output encoding, timeouts, response validation | Service owner/platform | Egress policies, sink tests, outbound telemetry |
| Browser response | Response DTO, CSP, output encoding, cookie/header policies | API and frontend owners | Browser integration tests, CSP report/enforce |
| Logs / audit | Redaction, structured logging, access control, retention | Service owner/SecOps | Log samples, DLP checks, access reviews |

## 2. Browser: Input Data and Displayed Data

The browser is a user-controlled environment. Users can modify JavaScript, bypass form validation, craft requests with custom tools, replay requests, or submit fields hidden from the UI. Consequently, browser-side validation provides fast feedback and UX improvements only; the server must re-run every security-relevant check.

### Before Sending Requests

The frontend should constrain data according to the same contract the API publishes: types, lengths, ranges, enums, and formats. Display errors close to input fields and avoid silently altering data in ways that change user intent without their knowledge. Never include `role`, `tenantId`, `ownerId`, approval status, or permissions in requests as if the browser could dictate them.

For applications authenticating with cookies automatically sent by the browser, proper CSRF protections are required—such as synchronizer tokens or properly designed double-submit cookies, paired with `Origin`/`Referer` checks where appropriate. Session cookies should use `Secure`, `HttpOnly`, and `SameSite` aligned with product flows. `SameSite` mitigates some CSRF paths but should not be treated as the sole defense across all integrations or browsers.

CORS governs whether JavaScript from another origin may read responses under browser rules. CORS does not authenticate callers, authorize resources, or block forged requests from non-browser clients. If an API uses cookies cross-origin, configure explicit origins, intentional credentials handling, and CSRF protection; never combine wildcard origins with credentials.

### When Displaying Data

All data coming from APIs, query strings, fragments, storage, messages, or other user content can be untrusted. Encode according to the exact context at render time. HTML text, HTML attributes, JavaScript strings, URL components, and CSS follow different rules. Prefer auto-escaping template engines, DOM APIs like `textContent`, and node-creation APIs. Avoid `innerHTML`, `document.write`, `eval`, and `new Function` with untrusted data.

For example, when displaying a name as plain text:

```javascript
const nameElement = document.querySelector("#display-name");
nameElement.textContent = profile.displayName;
```

Do not use `innerHTML` merely to insert a string into the page. If the product permits rich text, use a dedicated sanitizer with an allowlist of tags/attributes/URL schemes, test against a corpus, and sanitize at the appropriate boundary. Sanitizer output still must be used in its intended context; never convert sanitized HTML into JavaScript or URLs.

CSP is a mitigation layer limiting XSS impact. A strict policy should restrict scripts using nonces or hashes when inline scripts are needed, block unnecessary objects, and constrain resource origins. Nonces must be random, fresh per response, and never reused by caching; hashes must match script content exactly. CSP does not replace output encoding and does not make an allowed script safe if that script passes untrusted data into a dangerous sink.

### Cookies, Responses, and Browser Storage

Never put long-lived tokens or sensitive secrets in URLs, query strings, or fragments, as they can appear in browser history, referrers, analytics, and logs. Choose token storage according to the threat model; `localStorage` can be read by JavaScript under XSS, while `HttpOnly` cookies reduce script-readability but require CSRF controls. Avoid storing sensitive data in browser storage unnecessarily.

APIs should return response DTOs containing only fields approved for disclosure. Never serialize entities directly if they contain password hashes, tokens, internal notes, tenant info, or operational flags. Configure appropriate response security headers such as exact `Content-Type`, `X-Content-Type-Options: nosniff`, CSP, and cache policies for sensitive data. JSON serialization does not guarantee safety if the JSON string is embedded into HTML or scripts.

## 3. Edge and API Gateway: Controls Before Requests Reach Applications

The edge/gateway serves as a central point for enforcing consistent transport rules. It can terminate TLS, route requests, enforce request limits, rate-limit, block unsupported methods, validate certain credentials, and emit telemetry. However, gateways usually lack enough business context to decide whether a user has permission to modify a specific account or view a specific document.

Controls should be explicitly defined:

- **TLS and hosts:** accept only configured hosts/protocols; forward to backends over connections protected per the network model.
- **Sizes:** bound actual bytes of bodies, headers, URLs, and header counts; return `413` when bodies exceed limits.
- **Timeouts:** connect, body-read, upstream, and overall request timeouts; limit concurrent connections.
- **Rate limits:** apply by IP, API key, principal, or tenant depending on the endpoint; avoid relying solely on IP when clients sit behind NAT or proxies.
- **Methods and routes:** expose only required methods/paths; reject unsupported methods and internal routes.
- **Header normalization:** strip or normalize hop-by-hop headers; trust `Forwarded`/`X-Forwarded-*` only from configured proxies.
- **Content type:** check media types supported by the endpoint; never sniff or guess body formats.
- **Egress policy:** restrict gateways and workloads from calling unnecessary hosts/ports.

Request smuggling and parser differentials arise when proxies and backends interpret framing or headers differently. Normalize consistently, reject ambiguous requests, and keep proxy/server components updated. Never treat WAF signatures as full schema validation: WAFs can miss new variants or falsely block valid data.

Limits at the gateway must be repeated in the application. Backends may be reached from queues, jobs, internal networks, or paths bypassing the gateway. Applications must enforce stream limits before parsing, check timeouts, and enforce parser/token limits per contract.

## 4. API Ingress: Authentication, Authorization, and Contract Checks

The API converts transport requests into business commands. A reference pipeline may include:

1. Check method, route, content type, charset, and body limits.
2. Verify credentials or webhook signatures per protocol.
3. Parse and deserialize into a specific request DTO.
4. Validate schema: required fields, types, ranges, lengths, enums, nested objects, and unknown fields.
5. Canonicalize per-field rules if required by the contract.
6. Check permissions on the resource/tenant and business rules.
7. Check idempotency/replay, execute the transaction, and emit events in safe order.
8. Map to a response DTO, encode per output context, and record redacted audit logs.

The order of signature verification relative to parsing depends on the protocol: webhooks signed over raw bodies generally require preserving exact bytes to verify accurately. Regardless of order, perform no side effects until authentication, contract checks, permissions, and required business preconditions succeed.

A schema-valid request can still be unauthorized. For instance, an account UUID has valid format yet belongs to another tenant; a product ID exists yet is not sold in the current tenant; an amount falls within range yet exceeds a quota. Authorization must rely on the verified principal and resources loaded from trusted sources, never deriving permissions from `ownerId` or `tenantId` fields in the request body.

Example illustrating an endpoint using DTOs and service-layer permission checks:

```java
public record UpdateProfileRequest(
    @NotBlank @Size(max = 80) String displayName,
    @Email @Size(max = 254) String email
) {}

@PatchMapping("/accounts/{accountId}/profile")
public AccountResponse updateProfile(
    @PathVariable UUID accountId,
    @Valid @RequestBody UpdateProfileRequest request,
    @AuthenticationPrincipal AppPrincipal principal
) {
    return accountService.updateProfile(accountId, principal.userId(), request);
}

@Transactional
public AccountResponse updateProfile(
    UUID accountId, UUID actorId, UpdateProfileRequest request
) {
    Account account = repository.findById(accountId)
        .orElseThrow(AccountNotFoundException::new);

    authorization.requireCanEditProfile(actorId, account);
    account.changeProfile(request.displayName(), request.email());
    return AccountResponse.from(account);
}
```

This snippet illustrates the boundary: the controller receives the DTO and principal; the service loads the resource, checks permissions, and invokes the domain method. Authentication configuration, transaction management, and validation exception handling must be implemented in the real application. Never copy generic requests onto entities via mappers without allowlists.

## 5. Service-to-Service: Verifying Workloads and Call Permissions

An internal network does not equate to an absolute trust zone. Services can be compromised, credentials can leak, an old job can call the wrong endpoint, or a misconfigured service can send out-of-contract data. Every service-to-service connection must verify workload identity and per-operation permissions.

Key components include:

- **Workload identity:** stable service or workload identity issued and managed by the platform; never rely solely on IP or DNS names.
- **mTLS:** mutual authentication and channel encryption where appropriate; verify certificate chain, subject/SAN, validity window, rotation, and trust bundles.
- **Access tokens with audience/scope:** tokens scoped strictly to the target resource server with least-privilege permissions; the receiving service must verify issuer, audience, expiry, scopes/roles, and required claims.
- **Per-operation authorization:** the target service still verifies the caller is permitted to invoke the specific operation, rather than merely checking that the request came from the internal network.
- **Credential lifecycle:** secrets/certificates have rotation, revocation, short lifetimes, and are never hardcoded in source or images.
- **Replay/idempotency:** side-effecting operations require request IDs/idempotency keys or nonces/timestamps per protocol to handle retries and replays.

mTLS guarantees the connection reaches a workload with a trusted identity per TLS configuration; it does not prove that workload may read all data or perform every action. Likewise, valid tokens must be constrained by audience, scope, and resource. Do not forward end-user bearer tokens to every downstream service by default; pass user context only when business logic requires it via controlled delegation/token exchange mechanisms.

When service A calls service B, B should verify workload A's identity and check permissions for the operation. If B needs to know the end user, pass verified actor info through a trusted structure with clear provenance and integrity; never trust arbitrary headers such as `X-User-Id` if clients could send them directly or if the gateway fails to strip/overwrite them reliably.

## 6. Responses from Other Services Are Also Input

A service must not treat every internal response as safe data. Downstream services can malfunction, return a different schema version, be compromised, or relay data from other users. Callers must bound response size, timeouts, content types, and validate schemas before using the data.

In particular, never feed downstream responses directly into HTML, SQL, shell, file paths, or logs. If service A retrieves `displayName` from service B and renders it in a browser, A must still ensure output encoding at the template/DOM sink. If B returns a URL for A to fetch content from, A must verify host, scheme, DNS resolution, redirects, and IP addresses under anti-SSRF policy; never let downstream data pick arbitrary network destinations.

For internal JSON, use explicit DTO/schema versions and reject unsupported subtypes/fields per policy. For file responses, verify size and actual format. For numeric, temporal, or state data, check ranges and invariants before updating the domain. If downstream returns an error, never reflect raw responses, stack traces, or sensitive headers back to the client.

Timeouts, retries, and circuit breakers need clear budgets. Retries apply only to transient errors on idempotent operations or operations with idempotency controls. Unbounded retries can amplify outages; circuit breakers and bulkheads contain blast radius across services.

## 7. Egress: Controlling Data Leaving the Service

Egress is where data leaves a trust boundary: calling partner APIs, publishing messages, querying databases, writing files, invoking shells, or writing logs. Controls must match the specific sink:

| Sink/destination | Controls to apply |
|---|---|
| SQL/database | Prepared statements, parameter binding, least-privilege DB permissions, transactions, and tenant access controls |
| Shell/process | Never concatenate command strings; invoke allowlisted executables with separated arguments, timeouts, and least OS privilege |
| Filesystem/object storage | Server-generated object keys, canonical paths, root containment checks, storage permissions, and file scan status |
| External HTTP/API | Host/scheme allowlists, DNS/IP policies, redirect limits, timeouts, TLS verification, and response size limits |
| Queue/event bus | Schema/version, producer identity, topic permissions, message sizes, and poison-message/DLQ handling |
| Browser/HTML | Response DTOs, context-specific output encoding, CSP, and security headers |
| Logs/telemetry | Structured logging, redaction, control-character handling, access control, and retention |

No single escape function works for every sink. SQL parameter binding protects query values but does not replace allowlists for table/column names. Shell argument separation prevents shell parsing, yet the target program can still interpret an argument as an option; use allowlists and `--` when supported. URL encoding does not replace host allowlists or SSRF protection. HTML encoding does not validate `href` schemes.

For HTTP egress, enforce egress firewalls or proxy policies restricting workloads from reaching metadata endpoints, loopback, private networks, or disallowed hosts. If the application accepts URLs from users or downstream services, parse URLs with a standard library, allowlist schemes/hosts, verify DNS resolution and destination IPs, handle redirects step-by-step, and prevent DNS rebinding using an appropriate architecture. Never rely solely on simple regex checks over URL strings.

## 8. Logging and Audit Across All Layers

Logs are a sink receiving data from every layer. Record correlation/request IDs, verified actors, service identities, operations, outcomes, and necessary error codes. Do not log full request/response bodies by default. Passwords, access tokens, cookies, session IDs, API keys, payment data, and personal data must be stripped or masked per policy.

Use structured logging so data cannot forge new log lines or alter record structure. Encode/escape CR, LF, and control characters per log format; bound field lengths and attribute counts. Never use arbitrary client values as high-cardinality metric labels. Audit trails for sensitive operations must record actor, resource, action, timestamp, and outcome, while protecting integrity and access.

When requests traverse multiple services, correlation IDs link traces yet are not credentials. Never make authorization decisions from trace IDs. Never put tokens into baggage or span attributes; inspect telemetry exporters to prevent shipping sensitive data to unauthorized observability systems.

## 9. Error Handling and Fail-Safe Principles

Each layer must return structured errors without disclosing internal details. The gateway may return `413` for oversized bodies or `429` for rate limits; the API returns schema/authentication/authorization errors per contract; service-to-service returns stable error codes and correlation IDs; adapters record egress failures without reflecting secrets from target systems.

Never ignore validation errors and "try to process the rest" when data could produce invalid state. On invalid input, create no side effects and never acknowledge messages as successful. For transient dependencies, retry with backoff and caps; for unsupported schemas or denied permissions, transition to appropriate error handling rather than retrying infinitely.

Design fail-closed for authentication, permission, signature, allowlist, and file-scan checks. If workload identity cannot be verified, never treat an internal connection as sufficiently trusted. If a file cannot be checked per policy, keep it quarantined. If egress policy cannot confirm a safe destination, do not send the request there.

## 10. Assigning Responsibility and Verifying the Architecture

No team should assume another team implemented a control. A simple RACI matrix can identify primary owners:

| Control | Accountable owner | Responsible team | Consulted |
|---|---|---|---|
| Browser validation, DOM, and CSP | Product/frontend owner | Frontend team | Security, API team |
| Edge, TLS, rate/body limits | Platform owner | Gateway/infra team | API owners, SecOps |
| Endpoint schemas and authorization | API/service owner | Service team | Security, frontend |
| Workload identity and mTLS | Platform/security owner | Platform team | Service owners |
| Domain invariants and transactions | Domain/service owner | Service team | Product, QA |
| Egress allowlists and sink safety | Service owner | Service/platform team | Security, operations |
| Logging, audit, and retention | Data/security owner | Service/SecOps | Privacy, platform |

RACI must be tailored to the actual organization; team names in the table are illustrative. What matters is that every control has an accountable owner, an implementing team, verification evidence, and an exception process.

Verify the architecture with cross-layer tests rather than testing only individual libraries:

- Submit manually tampered browser requests to prove the server does not rely on client-side validation.
- Test requests missing CSRF tokens, invalid origins, and CORS origins outside the allowlist.
- Send oversized bodies, ambiguous headers, wrong content types, duplicate JSON keys, and deeply nested payloads through the real ingress.
- Attempt to access another tenant's resources with a valid token; verify service-layer authorization.
- Make service-to-service calls with certificates/tokens having wrong audience, scope, or workload identity; verify rejection.
- Force downstream to return invalid schemas, oversized responses, abnormal redirects, or timeouts; verify safe caller handling.
- Feed fuzz markers through HTML, URL, SQL, shell, file, and log sinks; verify structure and side effects remain unchanged.
- Inspect traces/logs to confirm no tokens, cookies, passwords, or sensitive raw payloads appear.
- Verify retries do not create duplicate transactions, events, or files when clients/services replay requests.

Tests must run in sandboxed environments with synthetic data and controlled downstream services. For browsers, run real integration tests to observe DOM and CSP enforcement. For service-to-service, test network policies, TLS identities, and application permissions together. For egress, substitute mock servers or test executables for real targets to avoid unintended side effects.

## Architecture Checklist: Browser → API → Service

- [ ] Browser treats all client data as untrusted; client validation serves UX only.
- [ ] CSRF is handled for cookie flows; CORS opens only required origins and is never treated as authorization.
- [ ] HTML/DOM output is context-encoded; CSP and security headers are enforced.
- [ ] Gateway bounds body/header/time/rate, normalizes requests, and trusts forwarded headers only from authenticated proxies.
- [ ] API authenticates callers, checks resource/tenant permissions, parses into DTOs, and validates schemas.
- [ ] Services enforce invariants, idempotency, and transactions before creating side effects.
- [ ] Service-to-service uses workload identity, mTLS, and least-privilege audience/scope tokens.
- [ ] Downstream responses are treated as input; schemas, sizes, timeouts, and semantics are checked.
- [ ] Egress controls hosts, URLs, SQL, shells, files, queues, and logs per sink.
- [ ] Logs/audits are redacted, structured, access-controlled, and have explicit retention.
- [ ] Cross-layer integration tests, negative tests, and owner evidence exist for every control.
- [ ] Exceptions have owners, justifications, scopes, expiration dates, and remediation evidence.

A secure architecture emerges from multiple checkpoints with clear responsibilities. The browser reduces rendering flaws and forged requests; the gateway bounds protocols and resources; the API verifies identity, contracts, and permissions; services preserve business invariants; service-to-service connections verify workloads; egress protects every sink. When each layer inspects data according to its role without assuming upstream layers handled everything, untrusted data is far less likely to cross boundaries to cause injection, XSS, unauthorized access, or data leakage.
