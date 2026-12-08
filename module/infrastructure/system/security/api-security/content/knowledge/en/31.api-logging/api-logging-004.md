# Never log tokens, API keys, passwords, or sensitive payloads

API logs support operations, troubleshooting, and anomaly detection. However, logs also create copies of data across many places: applications, API gateways, reverse proxies, load balancers, tracing agents, APMs, message brokers, and SIEMs. If a request contains a bearer token, API key, password, OTP, personal data, or sensitive business content, logging the raw request/response can turn the logging system into a data leak channel with broad access and long retention.

The design principle is to **log what is needed to understand the event, not secrets or full payloads "just in case."** By default, never log credentials or request/response bodies. Use an allowlist of metadata fields with clear purposes, structured redaction at every collection point, restricted access, and bounded retention. For investigations, correlation IDs, controlled principal/client IDs, route templates, actions, outcomes, and reason codes are usually far more useful than a verbatim copy of the request.

In API security, logging must be designed per endpoint, data type, and business flow. Login, payment, password reset, file upload, or data export endpoints carry different logging risks than a health check endpoint. Policies must cover both application logs and intermediate infrastructure.

## 1. Why can logs become a data leak vector?

A single request can traverse multiple components before reaching a service:

~~~mermaid
flowchart LR
    A[Client] --> B[CDN / Load balancer]
    B --> C[API Gateway / Reverse proxy]
    C --> D[Application]
    D --> E[Database / Object storage]
    D --> F[Tracing / APM agent]
    B --> G[Access log]
    C --> H[Gateway log]
    D --> I[Application log]
    F --> J[Observability platform / SIEM]
    G --> J
    H --> J
    I --> J
~~~

Each component can record URLs, headers, bodies, exceptions, or span attributes. Disabling body logging in the application does not help if the proxy still logs query strings containing reset tokens, the APM automatically captures Authorization headers, or the CDN stores full URLs.

Logs are often centralized for broad team access, replicated across regions, retained long-term for trend analysis, and downloadable for support. Consequently, a secret leaked into logs may have wider exposure than the data in the original business system.

### 1.1. Common leak scenarios

- Access logs record full URLs while query strings contain access tokens, API keys, signed URLs, or password reset tokens.
- HTTP filters log Authorization, Cookie, or Set-Cookie headers.
- Debug middleware logs entire JSON requests/responses, including passwords, OTPs, card details, or customer records.
- Exception messages contain SQL statements, request URLs with credentials, or sensitive input values.
- APM agents automatically capture request bodies, headers, SQL parameters, or local variables.
- Reverse proxies log client-sent headers or forwarded headers containing sensitive identifiers.
- File-processing jobs log full filenames, extracted contents, OCR text, or document metadata.
- Logs are exported into tickets, chats, emails, or dashboards with broader access than the source service.

## 2. Classify data before deciding what to log

A blanket "log everything then mask password" rule cannot work across all endpoints. First, build a data inventory by header, query parameter, body field, response field, and metadata.

| Data category | Examples | Logging rule |
|---|---|---|
| Authentication secrets | Passwords, bearer/access tokens, refresh tokens, API keys, client secrets | Do not log values |
| Session/anti-forgery secrets | Session cookies, CSRF tokens, reset tokens, OTPs, magic links | Do not log values |
| Payment data | PAN, CVV/CVC, PIN, payment credentials | Do not log payloads; comply with PCI scope |
| Personal data | Email, phone, address, date of birth, national/government IDs | Log only with clear purpose, minimization, and appropriate protection |
| Health/legal data | Medical records, legal documents, consultation content | Do not log body; minimal metadata per policy |
| Business confidential | Contracts, pricing, transactions, ticket content, customer data | Do not log raw payloads |
| File content | Bytes, OCR, transcripts, images, documents | Do not log content |
| Operational metadata | Route template, method, status, duration, request ID | Can log per schema |
| Security outcomes | Auth failures, policy decisions, rate limit events, reason codes | Log investigative metadata only, never credentials |

Classification should map to endpoints and schemas—for instance, POST /auth/login has passwords, POST /payments has payment data, and POST /files has metadata and file bytes. Whenever an API adds new fields, schema review must evaluate whether those fields are permitted in logs.

### 2.1. Secrets can appear in many places

Do not look solely for fields named password. Secrets commonly appear in:

- Headers: Authorization, Proxy-Authorization, Cookie, Set-Cookie.
- Query parameters such as access_token, api_key, signature, code, token, reset, invite, or X-Amz-Signature.
- JSON fields such as password, secret, clientSecret, refreshToken, otp, verificationCode.
- Form fields, multipart parts, filenames, or custom metadata.
- URL paths containing reset codes or invitation tokens.
- Exceptions, SQL bind parameters, tracing baggage, or message payloads.
- Proxy/gateway-injected headers carrying internal identities or credentials.

Establish naming conventions for secret fields and classify them at the schema level. However, you cannot rely purely on field names because sensitive data may have arbitrary names or sit inside nested objects.

## 3. Safe logging principles

### 3.1. Data minimization

Log only fields necessary for a defined purpose. For a typical API request, the following fields are usually enough:

- Timestamp.
- Server-generated or format-validated request/correlation ID.
- Service, environment, and version.
- Route template and HTTP method.
- Status code, duration, and response size.
- Controlled internal principal ID or client ID.
- Tenant ID if needed for investigation and permitted to be stored.
- Action, policy result, and reason code.
- Error category or exception class.

Do not log full URLs if query strings may hold secrets. Prefer route templates such as /api/orders/{orderId} over concrete paths if IDs may be sensitive. Do not log full bodies just to "replay requests"; replay should use test fixtures or an approved, controlled capture mechanism stripped of sensitive data.

### 3.2. Allowlists outperform denylists

A denylist like "mask password, token, secret" easily misses new names such as credential, auth, key, otpValue, nested fields, or data inside multipart payloads. For body logging, disable capture by default and permit only a clearly defined set of metadata fields per endpoint.

For example, an order creation endpoint might only log:

~~~json
{
  "event": "api.request.completed",
  "route": "/api/orders",
  "method": "POST",
  "status": 201,
  "requestId": "req_7f2d...",
  "principalId": "usr_42",
  "tenantId": "tenant_8",
  "itemCount": 3,
  "durationMs": 84
}
~~~

There is no need to log shipping addresses, order notes, payment details, or the full order JSON to know that the order creation request succeeded.

### 3.3. Redact before data leaves the process

In exceptional cases where partial data must be logged, redaction must occur before sending events to console, files, agents, collectors, or network sinks. Do not rely on a downstream dashboard to mask data after raw logs have already been written.

Redaction must apply everywhere capture can happen:

- Application loggers and HTTP logging filters.
- API gateways, ingress, reverse proxies, and CDNs.
- APM/tracing agents and error reporting SDKs.
- ORM/SQL logging and database proxies.
- Message brokers, event consumers, and job workers.
- Audit exporters, SIEM pipelines, and support tooling.

Each layer has its own configuration; test actual end-to-end log outputs.

## 4. Do not log credentials in headers and cookies

### 4.1. Authorization

Never log the values of:

- Authorization: Bearer ...
- Authorization: Basic ...
- Proxy-Authorization.
- Custom headers carrying API keys or service tokens.

If you need to know the authentication method, log the credential type or auth scheme, e.g., authScheme=Bearer, clientId=service-billing, authResult=success. Never log the token, even if expired.

Do not log a partial token for "easier debugging" if that fragment can still identify or help recover the credential. Use a token ID (jti) or internal credential record ID if designed as non-secret identifiers approved for logging.

### 4.2. Cookie and Set-Cookie

Never log raw Cookie or Set-Cookie headers. Session cookies, remember-me cookies, refresh cookies, and CSRF cookies may be credentials or security-sensitive data. If you need to debug cookie attributes, log value-free metadata such as cookie name, Secure, HttpOnly, SameSite, Path, and Domain only as needed.

Never log session IDs. If session correlation is needed, use an internal identifier pseudonymized via HMAC with a separately managed secret; do not use plain hashes of session values as a default solution.

### 4.3. API keys

API keys are often sent in headers or query strings. Never log raw keys, and never log URLs containing keys. If a key separates a public identifier from a secret component, log only the public key ID designed for identification; never log the secret component.

If there is no separate key ID, assign a credential record ID in the key management system. If an API key leaks into logs, treat it as a compromised credential: revoke/rotate it, identify log copies, and restrict access.

## 5. Do not log secrets in URLs and query strings

URLs are routinely recorded automatically by access logs, browser history, proxies, CDNs, and analytics. Therefore, avoid passing credentials in query strings whenever possible.

Unsafe examples:

~~~http
GET /api/report?access_token=eyJ...
GET /reset-password?token=one-time-secret
GET /download?signature=...
~~~

Use Authorization headers or appropriate POST bodies for credentials, while still not logging those headers/bodies. For signed URLs that require query signatures, configure access logs, CDNs, APMs, and referrer handling to strip query strings or properly redact signed parameters.

### 5.1. Log route instead of full URL

Instead of:

~~~text
GET /api/reset-password?token=abc123&email=person@example.test
~~~

Log:

~~~json
{
  "method": "GET",
  "route": "/api/reset-password",
  "status": 200,
  "requestId": "req_123"
}
~~~

If you need to know the flow type, log an event code like password_reset.page_requested without logging raw tokens or emails.

### 5.2. Path parameters can also contain secrets

Query strings are not the only risk. Some systems place invitation tokens, reset codes, or signed identifiers in paths. Access-log the route template, not the raw path when path segments could be secrets or personal data. API design should avoid putting secrets in URLs because URLs are easily stored across many layers.

## 6. Do not log full request/response payloads

### 6.1. Body logging must be disabled by default

Request bodies may contain passwords, OTPs, card data, PII, contract details, medical records, or tenant data. Response bodies may contain private data, newly issued tokens, signed URLs, or export results.

Never enable "log request and response body" in production for temporary debugging and forget to turn it off. If payload capture is truly needed for a specific incident, require approval, restrict endpoint/user/time window, apply schema-based masking, encrypt, restrict access, and enforce short deletion deadlines. Disable capture immediately when done.

### 6.2. Do not rely on regex as the sole defense

Regex can miss:

- Nested fields or arrays.
- JSON with varying field key casing.
- Multipart forms and file parts.
- XML, GraphQL variables, protobuf, or custom formats.
- URL-encoded bodies and unusual encodings.
- Compressed, binary, or oversized payloads.
- Secrets embedded in error messages or free-form strings.

If partial payload logging is required, parse according to the specific content type and schema, extracting only allowlisted fields. If the parser does not understand the format or the schema is unknown, omit the payload from logs. Never fall back to logging the raw body.

### 6.3. Multipart and file uploads

Never log file bytes, base64 data, OCR text, or document content. Filenames may contain customer names, case codes, or sensitive data; log only internal file IDs, verified file types, sizes, scan statuses, and processing outcomes if needed.

Appropriate metadata example:

~~~json
{
  "event": "file.upload.scanned",
  "fileId": "file_8f1...",
  "verifiedType": "application/pdf",
  "sizeBytes": 245812,
  "scanResult": "clean",
  "status": "AVAILABLE"
}
~~~

Do not log storage paths, signed URLs, bucket credentials, or file contents. For parser errors, log the error code and file ID without including content snippets in exception logs.

## 7. PII, payment data, and business data

### 7.1. Personal data

Emails, phones, addresses, dates of birth, IP addresses, device identifiers, and user identifiers can be personal data depending on context and applicable law. Not every field is always forbidden from logging, but each requires a clear purpose, minimization, access control, retention, and lawful processing basis.

When user correlation is needed, prefer internal user IDs or pseudonymous IDs over emails/phones. Pseudonymization does not render data completely anonymous; it must still be protected and restricted in use.

### 7.2. Payment data

Never log CVV/CVC, PINs, track data, or sensitive payment authentication data. For card numbers, follow PCI DSS requirements and store/display only within permitted scope; never arbitrarily log full PANs. Use payment transaction IDs or provider references for investigations instead of card data.

### 7.3. Health, legal, and business-confidential data

Do not log medical record contents, contracts, tickets, chats, customer notes, or legal documents into operational logs. Event metadata such as document.uploaded, case.updated, payment.declined, and standardized reason codes are usually sufficient to trace flows.

Never create a free-form details field where any service can dump arbitrary data. Free-form fields quickly become dumping grounds for uncontrolled payloads or secrets.

## 8. Designing safe structured logging

Structured logging makes schema definition and field checking clearer than free-form text logs. An event can use these fields:

| Field | Content | Notes |
|---|---|---|
| timestamp | UTC timestamp | Synchronize clocks across services |
| service | Service name | Must not contain secrets |
| environment | dev/staging/prod | Avoid mixing data across environments |
| event | Stable event name | e.g., api.request.completed |
| requestId | Correlation ID | Server-generated or validated |
| traceId | Trace identifier | Do not put tokens in baggage |
| route | Route template | Do not use full URL with query |
| method | HTTP method | Metadata |
| status | HTTP status | Metadata |
| durationMs | Processing duration | Metadata |
| principalId | Internal ID/pseudonymous ID | Log only when needed |
| clientId | OAuth/API client ID | Not client secret |
| tenantId | Tenant identifier | Per data policy |
| action | Business/security action | e.g., invoice.read |
| decision | allow/deny | Policy outcome |
| reasonCode | Standardized reason code | Do not embed raw input |
| errorCode | Error code | Avoid exception messages containing payloads |

Deny event example:

~~~json
{
  "timestamp": "2026-11-18T09:15:22Z",
  "service": "security-api",
  "environment": "production",
  "event": "authorization.denied",
  "requestId": "req_7f2d",
  "traceId": "4bf92f...",
  "route": "/api/files/{fileId}/content",
  "method": "GET",
  "status": 404,
  "principalId": "usr_42",
  "tenantId": "tenant_8",
  "action": "file.download",
  "decision": "deny",
  "reasonCode": "OBJECT_NOT_ACCESSIBLE",
  "durationMs": 12
}
~~~

This event supports investigation without logging file bytes, filenames, access tokens, or raw ACLs. Choose 404 or 403 per anti-enumeration policy; internal logs can still record a more precise reason code than the public response.

### 8.1. Using route templates

Route templates reduce ID logging and avoid high cardinality. For example, /api/users/123456/orders/98765 should be logged as /api/users/{userId}/orders/{orderId}. If an ID is sensitive or investigating a specific object is required, use an approved internal resource ID and only within strictly access-controlled security audit logs.

### 8.2. Safe correlation IDs

Allow client-sent request IDs only after validating length, characters, and format; if invalid, generate a fresh ID. Never use arbitrary client values as log lines or MDC keys without sanitization. Correlation IDs must not contain emails, tokens, session IDs, or personal data.

Use standard traceId/spanId to link logs and traces. Never place credentials or personal data into tracing baggage because baggage may propagate across multiple services and exporters.

## 9. Exceptions, SQL, and debug logging

Exceptions are not automatically safe. Messages can contain full URLs, SQL bind values, request parameters, file paths, emails, or payload content.

### 9.1. Controlled exception logging

Prefer logging:

- Stable error code.
- Exception class.
- Service/operation and request ID.
- Policy decision or dependency category.
- Stack trace in access-controlled internal logs when genuinely needed.

Avoid returning stack traces to clients. Avoid putting raw exception messages into responses or broad centralized logs if messages may contain sensitive input. Map exceptions to reason codes and store sanitized technical details in more restricted sinks.

### 9.2. SQL and ORM

Do not enable SQL parameter logging in production if parameters can hold PII, password reset tokens, or business data. SQL statements may be safer than parameter values, yet they can still expose schemas, tenant IDs, or query criteria. Use query IDs, durations, row counts, and database error categories.

When investigating a specific query, use trace/query identifiers and test environments with synthetic data. If capturing bind values is necessary in exceptional circumstances, enforce strict scope, permissions, and time limits.

### 9.3. Debug mode and verbose logging

Do not enable global debug/trace logging in production for quick troubleshooting. Some libraries log headers/bodies or internal objects at higher verbosity. Use time-bounded, per-package/endpoint configurations, verify actual output content, and auto-expire them. Record who enabled it, why, and when it was turned off.

## 10. Spring Boot example: log metadata, not body/headers

A filter can record request metadata and response status/duration without reading the body or dumping headers:

~~~java
@Component
public class SafeRequestLoggingFilter extends OncePerRequestFilter {

    private static final Logger log =
            LoggerFactory.getLogger(SafeRequestLoggingFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        long started = System.nanoTime();
        String requestId = requestIdFromTrustedContextOrGenerate(request);

        try {
            chain.doFilter(request, response);
        } finally {
            long durationMs =
                    (System.nanoTime() - started) / 1_000_000;

            log.info(
                    "api_request_completed requestId={} method={} route={} status={} durationMs={}",
                    requestId,
                    request.getMethod(),
                    routeTemplateFromHandler(request),
                    response.getStatus(),
                    durationMs
            );
        }
    }
}
~~~

`requestIdFromTrustedContextOrGenerate` and `routeTemplateFromHandler` are application integration hooks; they must validate input and return route templates, never raw URLs/queries. This example intentionally omits Authorization, Cookie, arbitrary headers, and request/response bodies.

### 10.1. Do not let logging filters leak bodies via wrappers

Spring provides request/response wrappers that support re-reading bodies. Using a wrapper does not make the payload safe to log. If a filter caches the body and dumps it at the end of the request, secrets still leak. Avoid capturing bodies by default; for specific use cases, extract fields using a schema allowlist and test all content types.

### 10.2. MDC and context cleanup

MDC is useful for attaching request ID, trace ID, or principal ID to logs. However, you must:

- Add only validated and log-permitted values.
- Never add Authorization, cookies, raw emails, or payloads.
- Clear MDC in a finally block so thread pool reuse does not mix context across requests.
- For async execution, propagate context through controlled mechanisms and clear upon completion.
- Never copy all request headers into MDC.

Example:

~~~java
try {
    MDC.put("requestId", safeRequestId);
    MDC.put("principalId", safePrincipalId);
    filterChain.doFilter(request, response);
} finally {
    MDC.remove("requestId");
    MDC.remove("principalId");
}
~~~

Field names and pseudonymous IDs must be consistent across services; do not place tenant/user metadata into baggage or MDC if the log sink is not authorized to process that data.

## 11. Redaction and schema validation

### 11.1. Building per-endpoint policies

Policies can be managed per operation:

| Endpoint | Data at risk | Permitted logs |
|---|---|---|
| POST /auth/login | Password, username, MFA code | Client ID, auth result, reason code, request ID |
| POST /auth/token | Authorization code, client secret, access/refresh token | Client ID, grant type, outcome |
| POST /payments | PAN, CVV, payment token, billing details | Transaction ID, provider, amount band if permitted, outcome |
| POST /files | File bytes, filename, metadata | File ID, verified type, size, scan result |
| POST /password/reset | Reset token, email, new password | Flow ID, outcome, reason code |
| GET /users/{id} | PII and profile | Route, principal, policy outcome, response size |
| POST /exports | Query/filters and exported data | Export ID, requester, row count, status |

This table is illustrative. Every API must be reviewed against its real schema and the organization's data classification.

### 11.2. Structural redaction

If payload processing is mandatory, parse according to format and schema. For JSON, handle case-insensitive keys if the contract permits, nested objects, arrays, and field aliases. For form/XML/GraphQL/protobuf, use the respective parser. Never fail to parse and then fall back to logging the raw payload.

If the schema is unknown, payload is oversized, content type is unsupported, or parsing fails, omit the payload from logs and log a reason code like PAYLOAD_NOT_CAPTURED. Do not log partial unverified bytes.

### 11.3. Do not mask with fake values while retaining the original secret

Redaction must replace values before serialization/logging. Never construct a log object containing a raw secret hoping the encoder or dashboard will mask it later. Avoid putting secrets into exceptions or diagnostic strings prior to redaction.

You can log authorizationPresent=true or credentialType=Bearer instead of the token. You can log passwordFieldPresent=true if needed for validation statistics, without logging the password value or length unless a specific security purpose exists.

## 12. Log injection and client-controlled data

Log injection occurs when client-controlled input contains newlines, control characters, or strings interpreted as new fields/log records. For example, a username containing a newline and forged text claiming an admin login succeeded can mislead investigations if the logger outputs raw strings.

- Use structured loggers with proper field encoding.
- Never manually concatenate inputs into log lines.
- Limit lengths and sanitize control characters on permitted log fields.
- Never trust User-Agent, Referer, forwarded headers, or custom headers.
- Do not log raw queries/paths if they can contain control characters or secrets.
- Use enums/reason codes instead of free-form user input.
- Preserve escaping when exporting JSON/CSV; guard against CSV formula injection if logs are opened in spreadsheets.

Sanitization does not replace data minimization. An escaped email is still an email; a URL-encoded token is still a token. Decide first whether the field needs to be logged at all.

## 13. Logging at gateways, proxies, APMs, and tracing

A policy is effective only when every collection layer complies.

### 13.1. API gateways and reverse proxies

Access logs typically record method, path, query string, status, client IP, User-Agent, and upstream timing. Configure them to:

- Log route templates or paths stripped of query strings.
- Never log Authorization, Cookie, API keys, or request bodies.
- Redact query parameters that might carry tokens/signatures.
- Restrict logged headers via an allowlist.
- Verify log formats for error/denied requests, not just successes.
- Exclude unverified internal headers from logs.

If the gateway has full-request logging capabilities, disable or restrict them per policy. Also check CDN/load balancer logs, as they may record URLs before requests reach the gateway.

### 13.2. APMs and tracing agents

Many agents offer auto-instrumentation and capture request/response headers, bodies, SQL statements, exceptions, or local variables. Audit configurations:

- Header capture must allowlist only safe metadata; exclude Authorization, Cookie, Set-Cookie, and API keys.
- Disable body capture for sensitive endpoints.
- Disable SQL parameter capture by default.
- Do not capture local variables containing secrets.
- Never place tokens/PII into span names, attributes, baggage, or events.
- Configure intentional sampling; sampling does not make payloads safe.
- Review exporters, vendor destinations, access permissions, and retention.

### 13.3. Message brokers and background workers

Producer/consumer logs may record message payloads or serialized objects. Substitute event IDs, message types, schema versions, correlation IDs, approved tenant references, and outcomes. Never log raw messages if events contain credentials, PII, or business data.

For dead-letter queues, avoid dumping full payloads into logs during error handling. Store messages in a protected area with separate retention if needed for retries/forensics; logs should only record message ID and error category.

## 14. Distinguishing operational logs and security audit logs

Operational logs monitor service health and errors. Security audit logs record important actions to answer who did what, on which resource, and with what outcome. Both log types differ in purpose, schema, access control, and retention.

| Type | Examples | Recommended content |
|---|---|---|
| Operational | Request completed, timeout, dependency failure | Route, status, duration, dependency, request ID |
| Security event | Login fail, permission denied, key revoked | Principal/client ID, action, outcome, reason code |
| Audit trail | Role changed, sensitive record read, export, file deleted | Actor, resource ID, action, timestamp, approval/context |
| Diagnostic | Stack trace or dependency details | Sanitized technical info, restricted permissions |

Audit logs do not need tokens or payloads to prove actions. For instance, a file.download audit event can record actor ID, file ID, tenant, policy decision, timestamp, and request ID without recording bytes or signed URLs.

For critical actions, ensure audit events are written durably and protected against modification/deletion by regular service accounts. Append-only storage, access separation, integrity controls, or dedicated pipelines can be used. Do not rely on operational logs as the sole audit trail if they can be rotated, dropped, or altered by the same workload.

## 15. Access control, retention, and log protection

Logs are not harmless data. Manage them as classified assets:

- Grant read access strictly by role and job purpose; developers do not automatically need read access to all production logs.
- Separate log administration, search, export, and deletion permissions.
- Encrypt in transit and at rest.
- Audit log queries/exports, especially for security audits and sensitive data.
- Bound retention by purpose, regulation, and investigative need.
- Delete/anonymize expired data across copies, archives, and downstream sinks per policy.
- Never send production logs to dev environments or personal accounts.
- Never paste logs into public tickets/chats; create redacted excerpts when sharing is necessary.
- Review APM/SIEM vendor permissions and data residency locations.

Do not keep logs indefinitely "just in case." Overly long retention increases breach impact if a log account is compromised. Overly short retention impairs investigations; choose retention based on log type, risk, and applicable requirements.

### 15.1. Hashing and pseudonymization

Hashing emails or user IDs does not automatically anonymize data. Unkeyed hashes are vulnerable to dictionary lookups. If correlation is required without logging direct identifiers, consider HMAC with a dedicated key stored in a secret manager, restricting who can resolve/correlate them, and maintaining a rotation plan. Do not use HMAC to fingerprint passwords or bearer tokens without an evaluated requirement; prefer credential IDs/jti.

## 16. Responding when secrets leak into logs

Treat secrets in logs as a credential/data exposure incident, not merely a formatting bug.

1. Identify the secret type, endpoint, time window, and sinks that may have received the logs.
2. Revoke/rotate active credentials: API keys, access/refresh tokens, client secrets, sessions, or reset tokens.
3. Identify affected log indices, archives, replicas, exports, APM traces, tickets, and downloads.
4. Immediately restrict access; preserve necessary evidence per incident procedures.
5. Delete or redact log records per retention/legal hold policies and each system's capabilities.
6. Check for anomalous log access, queries/exports, and credential usage after the exposure time.
7. Fix the logging source in the application, gateway, proxy, APM, or worker; re-test the entire path.
8. Document scope, rotation decisions, revocation timestamps, and remediation results.

Do not just delete a line in a dashboard while raw events remain in archives or SIEMs. Check every copy and downstream connector. For personal or payment data, evaluate notification obligations and follow organizational legal/compliance procedures.

## 17. Testing logging and redaction

Test using searchable fake secret markers, e.g., TEST_SECRET_DO_NOT_LOG_9f31. Send them via headers, queries, JSON, nested objects, forms, multipart payloads, and exception paths. Then search for the marker across all log sinks.

| Test category | Input supplied | Expected result |
|---|---|---|
| Authorization header | Fake bearer token | Raw token does not appear |
| API key | Fake key in header/query | No secret in access/app/APM logs |
| Cookie | Fake session and refresh cookies | Cookie values not logged |
| Password | Login/reset payload | Password or confirmation not logged |
| OTP/reset | OTP, reset code, magic link | Code/token not logged |
| Query signature | Signed URL query | Query stripped or signature redacted across all proxies |
| Nested JSON | credentials.password, tokens.refresh | No sensitive values present |
| Multipart | File bytes and sensitive filename | Bytes not logged; filename omitted/masked per policy |
| Exception | Exception message containing test marker | Marker absent from broad logs |
| SQL parameter | Parameter containing marker | Bind value not captured |
| APM/tracing | Header/body/baggage marker | Agent/exporter does not collect marker |
| Log injection | CR/LF and JSON-like text in input | No forged records or broken structure |
| Unsupported content type | Binary/unknown payload | Payload omitted, no raw fallback |
| Oversized body | Large payload | Full body not cached/logged |
| Async worker | Message containing secret marker | Only message ID/type/outcome logged |
| Redaction failure | Parser/schema error | Fail closed: omit payload, log reason code |
| Retention/access | Unauthorized user searches logs | Query/export denied and audited |

### 17.1. Test both success and failure logs

Secrets frequently leak in error paths: validation exceptions, auth failures, downstream timeouts, retries, or dead-letter queues. Run tests for successes, 4xx, 5xx, timeouts, retries, and exceptions. Inspect logs both before and after the gateway as well as traces/APMs, not just application log files.

### 17.2. Test actual configurations

Do not merely assert that a redactor class is registered. Send test requests through a deployment path resembling production, then inspect outputs at each sink. CDN, gateway, agent, or vendor configurations may capture data before the application redactor ever runs.

## 18. Pre-release checklist

- [ ] Data classification exists for endpoints, headers, queries, bodies, responses, and files.
- [ ] Body logging is disabled by default in production.
- [ ] Authorization, API keys, passwords, cookies, OTPs, reset tokens, and client secrets are never logged.
- [ ] Query strings are stripped or redacted; secrets are avoided in URLs whenever possible.
- [ ] File bytes, base64, OCR, transcripts, and raw multipart payloads are not logged.
- [ ] Structured logging and field allowlists are used; denylists/regex are not relied upon alone.
- [ ] Redaction runs before every sink and fails closed on parse/schema errors.
- [ ] Route templates are used instead of raw paths/full URLs when IDs may be sensitive.
- [ ] Exceptions, SQL, APM, tracing, gateways, proxies, and workers do not capture secrets.
- [ ] Client-controlled inputs are encoded/validated to prevent log injection.
- [ ] Operational logs and security audit logs have separate schemas, permissions, and retention.
- [ ] Logs are encrypted, access-controlled, query/export-audited, and have clear retention.
- [ ] Procedures exist to rotate/revoke and clean up all copies if secrets leak into logs.
- [ ] Marker tests cover success, failure, proxies, APM, async, and all sinks.

Safe logging does not mean abandoning observability. Log events, routes, controlled principals/clients, actions, outcomes, reason codes, request IDs, and processing durations; keep tokens, passwords, API keys, and sensitive payloads out of logs. When every endpoint has a clear logging schema and every collection layer enforces redaction, operations teams can monitor and investigate APIs without creating another easily exploited store of secrets.
