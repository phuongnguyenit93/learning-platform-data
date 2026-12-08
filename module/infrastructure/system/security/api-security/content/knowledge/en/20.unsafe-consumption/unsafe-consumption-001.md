# API10: Unsafe Consumption of APIs

APIs often need to call external systems to retrieve payment, shipping, identity, map, email, partner data, or SaaS service information. These APIs extend functionality, but a response from an external provider does not automatically become trusted data. A partner system can be compromised, misconfigured, change its contract, return erroneous data, or be manipulated by a third party.

**Unsafe Consumption of APIs** is the risk that arises when an application consumes another API while placing excessive trust in that system's data, behavior, or level of protection. Developers may thoroughly validate user-submitted data yet omit validation on data received from partner APIs. An attacker can then indirectly impact the application through an external API, a compromised partner account, or a malformed response.

Within the scope of API security by endpoint, object, and workflow, every call to another API must be treated as a trust boundary. The application must verify the right partner, protect outbound credentials, limit resources, validate responses against the contract, and pass only verified data into business logic.

## 1. Understanding the Risk of Unsafe Consumption of APIs

The OWASP API Security Top 10 2023 describes API10: Unsafe Consumption of APIs as a category of risks where an application consumes third-party APIs without applying appropriate controls. A common misconception is that partner APIs are more trustworthy than user-submitted data because the provider has its own engineering team and security mechanisms. In reality, a partner's system can have vulnerabilities, suffer account takeovers, return data that violates the contract, or be attacked through the integration chain.

Common scenarios:

- The application directly uses prices, payment statuses, or recipient details returned by a partner API without re-validating them.
- A response contains unexpected fields, wrong data types, out-of-range values, or an overly large structure that causes unsafe parser and business processing.
- Returned data is passed straight into SQL, shell commands, templates, HTML, or file paths.
- The application automatically follows redirects to another host and inadvertently sends credentials or accesses unauthorized network segments.
- A client calls a partner API without proper timeouts, response limits, concurrency limits, or retries, exhausting resources when upstream is slow or failing.
- The application treats a 2xx status code as proof that a transaction succeeded, even when the business response is contradictory or unverified.
- Credentials are shared across multiple integrations, have overly broad scopes, or are written to logs.
- The partner's contract changes, yet the application lacks compatibility testing and monitoring.

### 1.1. Distinguishing Provider Bugs from Unsafe Consumption Flaws

A partner API returning bad data does not necessarily constitute a vulnerability in your application by itself. The risk arises when your system consumes that data in a way that creates security or business consequences.

For example, a shipping partner returns an incorrect delivery time. If the application only displays an estimate, the impact may be limited. However, if the application uses that response to automatically issue refunds, change order statuses, or confirm delivery, the bad data can cause financial consequences. Given the same response, the risk level depends on how the application uses it.

### 1.2. Assets to Protect

| Component | Risk if consumed unsafely |
|---|---|
| Business data | Prices, amounts, statuses, owners, or entitlements are altered |
| Identity and permissions | Tokens, roles, or user information are erroneously trusted |
| Application resources | CPU, heap, threads, connection pools, and queues are over-consumed |
| Internal systems | Response data causes injection or triggers unintended access |
| Sensitive data | Personal information or secrets are logged, returned, or forwarded |
| Availability | Slow upstream, errors, or retries cause cascading failures |
| Integrity | Internal state becomes inconsistent with the partner system |

## 2. Cataloging External APIs and Trust Boundaries

Before integrating or performing a security review, you need to know which systems the application calls, for what purpose, and which boundaries the data crosses. The inventory does not only include Internet-facing providers; internal services, SaaS platforms, partner APIs, payment systems, and services operated by other teams can also be dependencies that require evaluation.

For each integration, record:

- Provider name, internal owner, and incident response point of contact.
- Base URL, environment, and allowed hostnames.
- Endpoints, HTTP methods, and business functions used.
- Outbound data sent and inbound data received, including personal or financial data.
- Authentication mechanism, scopes, audience, credentials, and rotation process.
- Contract/schema, API version, and compatibility policy.
- Timeouts, response size, rate limits, quotas, and concurrency.
- Retries, redirects, webhooks/callbacks, and error handling.
- Internal systems or workflows that depend on the response.

### 2.1. Mapping Outbound Data Flows

A typical integration flow:

~~~mermaid
flowchart TD
    A[Client request] --> B[Authenticate caller]
    B --> C[Authorize function and object]
    C --> D[Build outbound request from trusted config]
    D --> E[Authenticate partner connection]
    E --> F[Receive bounded response]
    F --> G[Validate status, content type and schema]
    G --> H[Validate business invariants]
    H --> I[Map external DTO to internal domain model]
    I --> J[Apply business transition and audit]
~~~

At each step, identify which data comes from the client, which comes from the provider, and which is generated by the internal system. Do not allow an unverified value from a response to be used as proof of identity, access permissions, tenant, or financial outcome.

### 2.2. Assessing Provider Trustworthiness

Provider assessment should be based on the purpose and impact of the integration:

- Are contract documentation and change notification processes available?
- Are TLS, strong authentication, credential rotation, and auditing supported?
- Are there commitments for availability, rate limits, and incident notification?
- Where is data stored, processed, and shared?
- Is a sandbox or test environment available to verify the integration?
- Are response signing, webhooks, or reconciliation mechanisms available when the workflow requires them?
- Can the integration be temporarily disabled or switched to a safe mode during an incident?

Assessing a provider does not replace validation at the consumer. Even if a partner holds certifications or a strong SLA, the application must still validate received data before using it.

## 3. Protecting Outbound Connections and Authentication

### 3.1. Using TLS Properly

Connections to partner APIs must use HTTPS with certificate and hostname verification. Do not disable certificate validation or hostname verification just to work around environment errors. If a provider uses a private CA, install the appropriate trust chain and manage CA updates in a controlled manner.

TLS protects data in transit and helps verify the server against the trust store; TLS does not prove that the response is business-valid or was not generated improperly by the partner system itself. Therefore, application-level authentication, response validation, and workflow controls are still required.

### 3.2. Choosing the Right Authentication Mechanism

Depending on the provider, you can use OAuth 2.0 client credentials, mTLS, API keys, or request signing. You must:

- Create a separate identity for each integration and each environment.
- Grant only the minimum required scopes/permissions.
- Restrict the audience and endpoints that the credential is allowed to call.
- Rotate, revoke, and monitor credentials.
- Never embed secrets in source code, container images, URLs, or logs.
- Never use a single shared administrative API key across all services.

Do not send a user's access token to a partner API simply because the application happens to hold that token. If you need to call on behalf of a user, use a clearly designed delegation or token exchange mechanism; restrict audience and scopes to the intended purpose. Forwarding tokens indiscriminately can leak credentials or grant broader permissions than intended.

### 3.3. Never Put Credentials in URLs

Avoid passing API keys or tokens in query strings. URLs frequently appear in access logs, proxy logs, browser history, traces, and error messages. Prefer authentication headers per the provider's contract, use TLS, and filter credentials out of logs.

Example header:

~~~http
Authorization: Bearer <short-lived-access-token>
Accept: application/json
~~~

The placeholder value only illustrates where to pass the token; never write real tokens into source code or documentation.

### 3.4. Restricting Endpoints and Redirects

An integration's base URL should come from managed configuration, not directly from a partner response or arbitrary user input. Allow only approved hostnames and schemes. If an HTTP client automatically follows redirects, a 302 response can divert the request to a different host.

For sensitive integrations, disable automatic redirects or check each redirect against an allowlist. Do not forward the `Authorization` header to another host. If the business flow requires redirects, verify the scheme, hostname, port, and destination address against policy, while also considering DNS rebinding and domain re-resolution.

This control also helps reduce SSRF risk. If an application has a feature that calls user-supplied URLs, you must apply dedicated SSRF protections: destination allowlisting, blocking loopback/private/link-local and metadata addresses, post-resolution DNS/IP checks, redirect controls, and response limits. Do not consider checking that a URL starts with a valid hostname to be sufficient.

## 4. Validating Responses Before Use

An HTTP 200 response only indicates that the HTTP layer returned success at the protocol level. It does not prove that the data matches the schema, belongs to the right tenant or subject, or is valid for the business logic.

### 4.1. Checking Status Codes and Content-Type

The consumer must clearly define which status codes are acceptable for each operation. Do not treat every 2xx code as the same outcome. For instance, 202 Accepted may only mean the request was accepted for processing; 204 No Content has no body; 206 Partial Content may return only part of the data.

Verify that `Content-Type` matches the contract, such as `application/json`. Do not attempt to parse an HTML error page or arbitrary content as JSON just because the request expected JSON. If an API supports multiple formats, enable parsers only for the declared formats.

### 4.2. Checking Structure and Data Types

Responses should be parsed into dedicated DTOs rather than bound directly to entity/domain objects. Verify:

- Required fields are present and non-null when the contract requires it.
- Data types are exact; do not implicitly coerce strings into numbers or booleans unexpectedly.
- Strings, numbers, arrays, and objects fall within bounds.
- Enums belong to the set of supported values.
- Timestamps, timezones, currencies, and units of measurement are interpreted correctly.
- IDs and references match expected formats.
- Nesting depth and element counts do not exceed limits.

The policy for unknown fields must be decided according to the contract. Harmless extension fields can be ignored to remain compatible with additive changes, but unknown fields must never auto-bind to permissions, statuses, owners, or sensitive attributes. For security-significant fields, validate explicitly and reject ambiguous data.

### 4.3. Checking Business Semantics

Even a schema-valid response can still be invalid in business terms. For example:

- Negative or out-of-limit amounts.
- Currency not matching the order.
- A payment reference belonging to a different transaction.
- Tenant or merchant ID not matching the original request.
- A status that cannot legally transition from the current state.
- Expired validity period or a timestamp outside a reasonable range.
- A response reporting success while the operation ID does not match the request.

The consumer must verify critical invariants before updating internal state. For financial data, reconcile amount, currency, merchant, transaction ID, and status against the previously created operation.

### 4.4. Verifying Source and Integrity When Required

TLS verifies the connection to the endpoint, but certain workflows may require stronger proof of the response or callback's origin. For example, a payment webhook should verify the signature according to the provider's mechanism, timestamp, event ID, and replay protection. Do not accept a callback merely because the payload contains a `status` field set to `paid`.

If the provider signs responses, verify the signature over the exact bytes or canonical representation per their documentation. Manage key rotation and validity periods; do not invent a custom signature algorithm when the provider already supports a standard.

## 5. Safe Parsing and Deserialization

External data must be treated as untrusted when entering a parser. A response may contain deeply nested JSON, huge arrays, very long strings, duplicate keys, or data crafted to trigger parser flaws.

Principles:

- Limit response bytes before reading the entire body into memory.
- Limit decompressed size if content encoding is accepted.
- Limit nesting depth, string/number lengths, and token counts according to parser capabilities.
- Disable polymorphic default typing or mechanisms that allow data to instantiate arbitrary classes.
- Do not deserialize directly into classes with sensitive setters or side effects.
- Accept only required formats; configure XML parsers safely if XML is supported.
- Never use Java native deserialization for data arriving from external systems.

### 5.1. Using Boundary DTOs

External DTOs should contain only the fields the integration needs. After parsing, validating, and checking relationships, map them to internal domain models. This prevents external responses from directly controlling internal fields such as owner, tenant, role, or status.

Example DTO:

~~~java
public record PartnerPaymentResponse(
    String transactionId,
    String merchantReference,
    String status,
    BigDecimal amount,
    String currency
) {}
~~~

After parsing, verify that `transactionId` matches the sent operation, `merchantReference` matches the current merchant, `amount`/`currency` match server-calculated data, and `status` belongs to the supported value set. Only then should you convert it into a domain event or update payment status.

### 5.2. Jackson Parser Limit Example

With Jackson 2.15 or later, you can configure read limits:

~~~java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(64)
    .maxStringLength(100_000)
    .maxNumberLength(128)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper partnerMapper = JsonMapper.builder(factory)
    .build();
~~~

These thresholds are examples only. Confirm your Jackson version and ensure this mapper is actually used for the corresponding `WebClient` or HTTP client responses. Parser constraints do not replace response byte limits, schema validation, or business validation.

## 6. Preventing Response Data from Causing Injection

Data from a partner API can become dangerous input when passed to another sink. Originating from a reputable server does not make data safe for SQL, shell, HTML, or templates.

| Sink using data | Risk | Mitigation |
|---|---|---|
| SQL/query builder | SQL injection or query scope alteration | Prepared statements, parameter binding, and allowlisting column/operator names |
| Shell/process | Command injection | Avoid shells; use parameterized APIs and allowlist executables/arguments |
| HTML/web UI | XSS or spoofed content | Contextual output encoding and content-type-appropriate sanitization |
| Template engine | Template injection | Never treat external data as an executable template or expression |
| File path/storage key | Path traversal or file overwrite | Generate internal storage names, canonicalize, and restrict directories |
| URL/outbound call | SSRF or redirect to unsafe target | Allowlist destinations, validate DNS/IP, scheme, port, and redirects |
| Log | Log injection or data exposure | Structured logging, length limits, escaping, and redaction |
| HTML email/notification | XSS or spoofed content | Context-aware escaping and template validation |

### 6.1. Using Parameterized Queries

Never concatenate response strings into SQL:

~~~java
// Unsafe: external data is concatenated directly into the SQL statement.
String sql = "SELECT * FROM partner_orders WHERE reference = '" + reference + "'";
~~~

Use parameters:

~~~java
String sql = "SELECT * FROM partner_orders WHERE reference = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, reference);
    try (ResultSet result = statement.executeQuery()) {
        // Process results within the authorized scope.
    }
}
~~~

Parameter binding protects data values. If a response determines a table name, column name, or operator, those elements cannot be protected by bind parameters alone; an allowlist mapping valid values to fixed identifiers is required.

### 6.2. Context-Aware Output Escaping

If a response contains names, descriptions, or HTML content, escape it according to the exact rendering context. HTML text, HTML attributes, JavaScript, URLs, and CSS have different encoding rules. Do not use a single generic escape function for every context.

If the business requirement needs to display rich text, use an HTML sanitizer with an allowlist of tags/attributes and a safe configuration. Do not pass external content into `innerHTML` or a template engine as trusted code.

## 7. Controlling Response Size and Resources

A partner API can return a massive body, an unbounded stream, excessively compressed data, or too many elements. Consumers must limit:

- Total response bytes.
- Decompressed size.
- Connection time, response time, and total deadline.
- Number of items, page size, and total pages allowed to be read.
- Parser depth and complexity.
- Concurrent requests per provider.
- Retry count and total retry duration.

Do not load entire large responses or files onto the heap when streaming can be used. For pagination, limit page size and total page count; do not follow an arbitrary `next` URL from a response without checking host and scheme. For files, use streaming with quotas and verify actual size.

### 7.1. Pagination and Batching

A provider may return `nextPage`, `nextCursor`, or a next-page link. Do not assume the provider always returns a finite number of pages or links on the same host. You should:

- Validate the next-page URL against an allowlist.
- Limit the total number of pages and total records.
- Detect repeated cursors or pagination loops.
- Stop when the deadline or quota is exceeded.
- Maintain tenant and operation context while processing each page.

If a response contains multiple records, verify the scope of each record when it is applied to tenant or user data. Never let a provider batch response become a vector for bulk writes into unrelated tenants.

## 8. Timeouts, Retries, and Resilience

A slow or failing upstream can hold consumer threads, connections, and queues for extended periods. A secure integration needs explicit timeouts and concurrency limits.

### 8.1. Timeouts Across Each Phase

Configure timeouts for:

- DNS resolution if the client allows configuration.
- TCP connect.
- TLS handshake.
- Waiting for response headers.
- Reading the response body.
- Overall workflow deadline.

The overall deadline must be propagated across steps so a single request cannot consume unbounded time. Do not set only a read timeout while forgetting connection time or post-body processing time.

### 8.2. Conditional Retries

Retries are only appropriate when failures may be transient and the operation is safe to repeat. You should:

- Retry only network errors or policy-permitted status codes.
- Use exponential backoff and jitter.
- Set maximum retry attempts and an overall deadline.
- Respect `Retry-After` when appropriate.
- Avoid continuous retries when the provider is overloaded.
- Use an idempotency key for operations with side effects.
- Do not retry validation, authentication, or authorization errors as if they were transient failures.

A payment `POST` request may have already been processed by the provider even if the consumer timed out before receiving the response. Sending a new `POST` without idempotency can charge twice. When the outcome is uncertain, query the operation by reference/idempotency key or reconcile before issuing a new request.

### 8.3. Circuit Breakers and Bulkheads

A circuit breaker temporarily halts calls to an upstream when error or timeout rates cross a threshold, preventing continued load on a failing service. A bulkhead limits concurrency or connections allocated per provider so one integration cannot exhaust shared resources.

Fallbacks must be business-safe. If the identity service is unavailable, do not automatically accept the user; if a payment provider times out, do not mark the payment as succeeded or failed before knowing the result. You can return a pending status, send it to reconciliation, or route it to manual review.

## 9. Handling Sensitive Data and Privacy

Send providers only the data required to perform the function. Do not send entire objects or personal information just because a partner endpoint accepts many fields.

Before calling:

- Identify what data is shared and for what purpose.
- Strip unnecessary fields.
- Mask or tokenize sensitive data where possible.
- Verify tenant and object authorization before sending.
- Use credentials with appropriate scopes.

After receiving:

- Store only the fields needed for business logic.
- Do not write raw responses to logs.
- Do not return internal fields or raw provider data to clients unnecessarily.
- Apply retention and access controls based on data classification.
- Delete temporary data after processing if retention is not needed.

If a provider returns data for multiple tenants or users, the consumer must verify references and tenant mappings before persisting. Never use a tenant ID from the response as the sole basis for choosing where to store data.

## 10. Handling Errors from External APIs

Never pass a provider's raw error response straight to the client. Error bodies can contain stack traces, internal hostnames, tokens, SQL, partner-specific request IDs, or other users' data.

Map external errors to stable internal errors:

| Upstream error | Consumer behavior |
|---|---|
| 400 due to malformed integration request | Log internal integration error; do not blame the client if client input was valid |
| 401/403 from provider | Inspect credential/scope; do not automatically translate into a 401 for the end user |
| 404 | Distinguish a missing provider resource from a missing internal object |
| 429 | Respect quotas and `Retry-After`; avoid aggressive retries |
| 5xx or timeout | Retry within limits if safe; otherwise return a temporary or pending state |
| Schema-invalid response | Reject data, log a reason code, and alert on contract drift |

An internal API may return `502 Bad Gateway` when upstream returns an invalid response, `503 Service Unavailable` when a dependency is temporarily unavailable, or `504 Gateway Timeout` when waiting for upstream takes too long. Choose status codes per your contract and keep responses free of internal details.

## 11. Implementation Example with Java and Spring WebClient

The following example illustrates a client configured for a fixed provider, with timeouts, a codec memory limit, and automatic redirects disabled. The values are illustrative; adjust them according to your provider's SLA and contract.

### 11.1. Client Configuration

~~~java
HttpClient httpClient = HttpClient.create()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1_000)
    .responseTimeout(Duration.ofSeconds(3))
    .followRedirect(false);

ExchangeStrategies strategies = ExchangeStrategies.builder()
    .codecs(codecs -> codecs.defaultCodecs()
        .maxInMemorySize(1 * 1024 * 1024))
    .build();

WebClient partnerClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .clientConnector(new ReactorClientHttpConnector(httpClient))
    .exchangeStrategies(strategies)
    .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
    .build();
~~~

The base URL must come from managed configuration and an allowlist; do not assemble URLs supplied by users or partner responses. Limiting `maxInMemorySize` helps avoid buffering overly large responses when the codec decodes into memory, but does not replace gateway/network limits, overall timeouts, or streaming policies.

### 11.2. Calling the API and Mapping Errors

~~~java
Mono<PartnerPaymentResponse> fetchPayment(
        String reference,
        PaymentOperation expected) {
    return partnerClient.get()
        .uri("/v1/payments/{reference}", reference)
        .retrieve()
        .onStatus(HttpStatusCode::isError,
            response -> response.createException())
        .bodyToMono(PartnerPaymentResponse.class)
        .map(response -> validatePartnerPayment(response, expected));
}
~~~

Do not pass an arbitrary `reference` into the URL; path parameters must be properly encoded and validated against the contract. In production applications, upstream errors, timeouts, and invalid responses must be classified into internal exceptions with appropriate reason codes.

### 11.3. Checking Invariants Before Updating the Domain

~~~java
PartnerPaymentResponse validatePartnerPayment(
        PartnerPaymentResponse response,
        PaymentOperation expected) {

    if (response == null
            || response.transactionId() == null
            || response.merchantReference() == null
            || response.amount() == null
            || response.currency() == null) {
        throw new InvalidPartnerResponseException();
    }

    if (!expected.reference().equals(response.merchantReference())
            || expected.amount().compareTo(response.amount()) != 0
            || !expected.currency().equals(response.currency())) {
        throw new PartnerResponseMismatchException();
    }

    if (!Set.of("AUTHORIZED", "CAPTURED", "FAILED")
            .contains(response.status())) {
        throw new InvalidPartnerResponseException();
    }

    return response;
}
~~~

This example shows that the response must match the internal operation previously created. In real code, the status set must follow the contract; do not use a single shared list of statuses across all providers. Callback signature verification, idempotency, tenant mapping, and ledger updates must occur at the appropriate steps of the workflow.

## 12. Integration and Contract Testing

Testing should not rely solely on a mock that always returns a successful response. You must verify that the consumer handles provider changes, failures, and malicious data properly.

| Test category | Scenarios | Expected outcome |
|---|---|---|
| TLS/authentication | Invalid certificate, expired token, or wrong scope | Connection/request rejected; checks are not disabled to proceed |
| Status/content type | 3xx, 4xx, 5xx, or wrong `Content-Type` | Handled per contract, not parsed arbitrarily |
| Schema | Missing fields, wrong types, unknown enums, duplicate keys | Rejected or handled with deliberate compatibility rules |
| Business invariants | Mismatched amount, currency, tenant, or transaction reference | Business state is not updated |
| Injection | Response strings containing SQL/HTML/shell payloads | Not executed; handled according to context |
| Parser/resources | Oversized body, deep JSON, long strings, or excessive compression | Bounded before exhausting resources |
| Redirect/URL | Redirect to unknown host or invalid next-page URL | Credentials not sent and forbidden targets not called |
| Timeout/retry | Slow upstream, timeout, or 429 | Bounded retries and deadline respected |
| Idempotency | Re-sent POST or duplicate callback | Does not create duplicate side effects |
| Contract drift | Provider adds, removes, or changes fields | Tests/monitoring detect and handle per policy |
| Privacy/logging | Response contains tokens or sensitive data | Raw data is not written to logs |

### 12.1. Contract Testing and Compatibility Testing

Contract tests verify the requests and responses that the consumer expects. Schemas or consumer-driven contracts can be used to detect changes before the provider deploys. Contract tests do not replace security testing: a schema-valid payload can still contain business-invalid values or malicious data.

Test against:

- Valid sample responses.
- Boundary responses and `null` values.
- Added or removed fields.
- Changed data types.
- New status codes.
- Abnormal pagination.
- Large and slow responses.
- Data containing control characters or potential injection strings.

Do not use real production data in fixtures if it contains personal information or secrets. Fixtures must be synthetic or pseudonymized.

### 12.2. Chaos and Failure Testing

For critical integrations, test timeouts, connection resets, DNS failures, provider unavailability, partial responses, delayed callbacks, and duplicate callbacks. Verify that the system maintains consistent state, avoids unbounded retries, and can reconcile once the dependency recovers.

## 13. Monitoring and Managing Provider Changes

Monitor these signals:

- Request count, latency, and error rate by provider/endpoint.
- Rate of responses failing schema or business invariant checks.
- Counts of timeouts, retries, circuit breaker opens, and fallbacks.
- Response bytes, record counts, and parsing duration.
- Rate of callbacks with invalid signatures, duplicate events, or correlation mismatches.
- Credential age, rotation timestamps, and authentication errors.
- Drift between internal state and provider state.

Logs should include provider name, endpoint template, operation ID, request/trace ID, status, latency, and reason code. Do not log `Authorization` headers, API keys, full response bodies, or sensitive data. If sample responses must be retained for investigation, redact them and apply appropriate access controls, encryption, and retention policies.

When a provider changes its contract, the team must know which changes could affect the consumer. Monitor changelogs, version sunsets, maintenance notices, and security advisories. Every integration needs an owner, an upgrade process, and a plan for disconnecting or switching to a safe mode.

## 14. Common Mistakes

- **Blindly trusting third-party APIs:** external data can still be wrong, malicious, or manipulated.
- **Validating only client requests:** skipping validation for upstream responses.
- **Treating HTTP 200 as a successful transaction:** failing to verify business state and references.
- **Deserializing directly into domain entities:** responses can alter owner, tenant, or sensitive fields.
- **Disabling TLS verification:** opening the door to spoofing or connection interception.
- **Forwarding user tokens:** leaking credentials or granting permissions to the wrong audience.
- **Trusting redirects and next-page URLs:** can send credentials or requests to unauthorized hosts.
- **Not bounding responses:** upstream can exhaust the heap or parser.
- **Retrying every error:** amplifying load or creating duplicate transactions.
- **Lacking idempotency:** timeouts can lead to multiple charges or refunds.
- **Returning raw provider errors to clients:** exposing stack traces, hostnames, or sensitive data.
- **Skipping contract drift testing:** minor provider changes can break workflows.
- **Logging raw responses:** turning logs into a storage location for tokens and personal data.
- **Lacking a fallback plan for upstream failures:** an external dependency can bring down the entire internal API.

## 15. Pre-Release Integration Checklist

- [ ] API providers, endpoints, owners, and exchanged data are recorded in the inventory.
- [ ] Trust boundaries and response-dependent workflows are defined.
- [ ] Connections use TLS with certificate and hostname verification.
- [ ] Base URLs/hosts come from managed configuration and allowlists.
- [ ] Redirects and pagination URLs are controlled; credentials are never sent to unknown hosts.
- [ ] Outbound identities have minimal scopes, proper audiences, and rotation/revocation processes.
- [ ] No secrets are placed in URLs, source code, images, or logs.
- [ ] Status codes, `Content-Type`, and schemas are validated.
- [ ] Responses are parsed into boundary DTOs, not bound directly to domain entities.
- [ ] Parsers enforce appropriate byte, depth, length, and element count limits.
- [ ] Business invariants such as tenant, reference, amount, currency, and state are verified.
- [ ] Response data is safely handled before SQL, shell, HTML, templates, file paths, and logs.
- [ ] Timeouts, response sizes, concurrency, rate limits, and overall deadlines are configured.
- [ ] Retries use backoff, jitter, limits, and idempotency for side effects.
- [ ] Circuit breakers, bulkheads, and fallbacks preserve business correctness.
- [ ] Callbacks/webhooks verify signatures, correlation, and replay protection where used.
- [ ] Error responses are mapped without forwarding sensitive provider content.
- [ ] Contract tests and tests for malicious data, timeouts, redirects, replays, and failures exist.
- [ ] Logs/metrics/tracing support investigation without storing credentials or sensitive payloads.
- [ ] An owner, provider change tracking process, and safe integration shutoff plan are in place.

Unsafe Consumption of APIs reminds us that every response from another system must be processed across a trust boundary. When the consumer verifies connections, bounds resources, checks contracts and business invariants, and transfers only verified data into the domain model, an upstream bug or incident is far less likely to propagate into a vulnerability in the internal API.
