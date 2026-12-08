# Third-Party Responses Must Be Validated Like Input

In the **Unsafe consumption** chapter of the `SECURITY_API_SECURITY` module, a core principle is: every piece of data entering the system must be inspected at the trust boundary, including data returned by a partner API. HTTPS protects the transport channel and authenticates the server; API keys or contract-defined signatures can authenticate the caller or verify payload integrity. However, those mechanisms do not prove that the response content is structurally sound, business-valid, or safe for the application to use.

This module designs API security per endpoint, data object, and business flow. Therefore, validating third-party responses must be tied to their specific intended use: which data is allowed into internal objects, which states are permitted to alter a workflow, and which values may be used to call subsequent services.

## Why Are Third-Party Responses Untrusted Input?

An external response can be controlled or altered for many reasons:

- The provider's accounts, systems, or infrastructure are compromised.
- The API changes its schema, returning missing, mistyped, or incompatible data for the version the application uses.
- The provider's underlying data originates from end users—for example, recipient names, shipping addresses, descriptions, or user-entered URLs.
- The provider returns content that is overly large, deeply nested, malformed, or contains values outside the business domain.
- The response includes URL, hostname, or redirect fields that cause the application to make follow-up calls to an unauthorized address.
- A stale, replayed, or cross-transaction response is processed as a fresh result.

For example, a payment service returns `status: "PAID"`. If the application only checks that the HTTP status is `200` and marks the order as paid, an attacker could exploit integration flaws, spoofed responses, or data not tied to the right transaction to manipulate order state. Similarly, a shipping service might return a recipient name containing HTML or JavaScript; if the UI renders that content directly, partner data can become a source of XSS.

**TLS authenticates and protects the transport channel; validation inspects the content and meaning of the data.** These two layers solve different problems and must be used together.

## Defining the Trust Boundary

Treat the response as external data until it passes the appropriate checks. A typical processing flow:

```mermaid
flowchart TD
    A[Third-party API] --> B[Bound connection and response]
    B --> C[Check HTTP status and Content-Type]
    C --> D[Safe parsing]
    D --> E[Validate schema and data types]
    E --> F[Validate business rules]
    F --> G[Map to internal model]
    G --> H[Use safely at each sink]
    E -->|Invalid| X[Reject and log safely]
    F -->|Invalid| X
```

This boundary applies to both outbound APIs actively called by the server and inbound webhooks sent by partners. For webhooks, requests arrive from the Internet, so you must also verify the signature, timestamp, and replay protection before trusting the content.

## Required Validation Layers

### 1. Bound Connections and Resources Before Reading the Body

Set limits as soon as you create the HTTP client and send the request:

- Call only the `HTTPS` scheme and hostnames on a configured allowlist. Never construct the target URL directly from user data or an unvalidated response field.
- Verify TLS certificates; do not disable hostname verification or accept all certificates to bypass connection errors.
- Configure appropriate connect timeouts, request timeouts, and connection limits.
- Disable automatic redirect following or re-validate each redirect destination against the allowlist. Partner redirects must not automatically grant access to other hosts.
- Limit actual body size while reading the stream. `Content-Length` is only an early-check signal because the header can be missing or untrustworthy; you must still bound the number of bytes read.
- If decompression is enabled, bound the decompressed data as well to prevent zip bombs or responses with extreme expansion ratios.
- Accept only the HTTP status codes and `Content-Type` values specified by the API contract. Do not parse an HTML error page as JSON just because the request succeeded at the HTTP layer.

These limits help prevent a malicious or misconfigured response from exhausting memory, CPU, threads, or connections.

### 2. Parse Data Using a Safe Parser

Choose a parser matching the agreed format. For JSON, limit nesting depth, string length, and number length if supported by the library. Do not broadly enable polymorphic deserialization or default typing; never deserialize Java native objects from external data.

If integrating XML, disable DTDs and external entities to prevent XXE. When processing CSV or other text formats, define encoding, escaping rules, and row/column limits. Do not sniff formats from content and dispatch across multiple parsers.

Parse into a partner-specific DTO. Avoid deserializing directly into JPA entities, domain objects with sensitive setters, or objects containing privilege fields like `role`, `ownerId`, `tenantId`, or `isAdmin`. Using DTOs explicitly restricts which data can cross the boundary.

### 3. Validate Schema and Individual Fields

Check the response against the agreed API contract. Depending on contract stability, verify:

| Aspect | What to check | Example |
|---|---|---|
| Required fields | Present and non-null | `transactionId`, `amount`, `status` |
| Data types | Exact types, no arbitrary coercion | `amount` must be a decimal number, not an arbitrary string |
| Length and size | Upper bounds enforced | ID max 64 characters, description max 2,000 characters |
| Value range | Within allowed range or enum | `status` accepts only defined states |
| Format | Matches standard rules | Currency codes, timestamps, emails, or identifiers |
| Repeated structures | Limit element count and uniqueness when needed | A single response cannot contain millions of items |
| Unknown fields | Handled per schema policy | Reject if closed contract; ignore safely if extensible contract |

Checking only whether a field exists is not enough. For example, `amount: -500`, `quantity: 999999999`, or `status: "SUPER_ADMIN"` can parse cleanly yet be invalid for the application.

The policy for new fields should follow the contract. Rejecting all unknown fields can break integrations when providers make additive updates; ignoring unknown fields still requires reading and mapping only allowlisted fields. In either case, unknown fields must never be automatically populated into internal models.

### 4. Validate Semantics and Business Rules

A schema-valid response does not guarantee it belongs to the right business flow. Verify relationships that a standalone schema cannot express:

- Does the ID in the response match the transaction or resource ID that was sent?
- Did the partner return data for the right customer, tenant, order, or account being processed?
- Are amounts, currencies, quantities, and fees within expected bounds? For monetary values, use `BigDecimal` or an exact decimal type instead of `double`.
- Is the state transition valid? For example, an order already `CANCELLED` must not revert to `PAID` because of a delayed response.
- Is the timestamp within an acceptable window? Is the response too old or outside the transaction validity window?
- Is a response being processed more than once? Use an idempotency key or unique event ID when required by the business flow.

Do not rely on a `success: true` field or HTTP `200` as sole proof to execute financially impactful actions or privilege changes. Reconcile resource identity, prior state, and state-transition conditions.

### 5. Selective Mapping and Protection at the Point of Use

After validation, transfer data from the external DTO to the internal model by explicitly assigning each allowed field. Do not bind the entire response into an entity or mass-update attributes by field name. Allowlist-based mapping prevents partners from accidentally or intentionally overwriting internal attributes like owner, tenant, permissions, or approval status.

Validation does not replace sink-level protections. A string that passes length validation can still contain dangerous HTML content. Therefore:

- When rendering HTML, apply context-aware encoding or use a safe rendering mechanism; never concatenate response strings into HTML or JavaScript.
- When querying databases, use prepared statements or ORM parameter binding; never concatenate SQL strings.
- When invoking shells, template engines, or expression evaluators, avoid passing response data directly into command or expression syntax.
- When using a URL from a response to fetch images, invoke callbacks, or retrieve the next page, verify scheme, hostname, port, IP address, and redirects against egress policy. This is a common SSRF entry point.
- When writing logs, strip or mask sensitive data and cap field lengths; never log raw bodies that could contain tokens, personal data, or malicious payloads.

## Java Example: Reading a Bounded JSON Response and Checking the Contract

The following example illustrates a request to fetch a quote from a partner. `HttpClient` must be built with a connect timeout and automatic redirects disabled:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

The DTO contains only the fields needed by the business flow:

```java
record PartnerQuote(
    String quoteId,
    BigDecimal amount,
    String currency,
    String status
) {}
```

The API call checks the destination, status, content type, and limits the bytes read from the stream. The example assumes the partner endpoint comes from fixed configuration:

```java
private static final int MAX_BODY_BYTES = 256 * 1024;

static PartnerQuote fetchQuote(
        HttpClient client,
        ObjectMapper mapper,
        URI endpoint,
        String expectedQuoteId
) throws IOException, InterruptedException {
    if (endpoint == null
            || !"https".equalsIgnoreCase(endpoint.getScheme())
            || !"partner.example".equalsIgnoreCase(endpoint.getHost())
            || endpoint.getUserInfo() != null
            || (endpoint.getPort() != -1 && endpoint.getPort() != 443)) {
        throw new IllegalArgumentException("Partner endpoint is not allowed");
    }

    HttpRequest request = HttpRequest.newBuilder(endpoint)
        .timeout(Duration.ofSeconds(3))
        .header("Accept", "application/json")
        .GET()
        .build();

    HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
    );

    try (InputStream body = response.body()) {
        if (response.statusCode() != 200) {
            throw new IOException("Partner returned an unexpected HTTP status");
        }

        long contentLength = response.headers()
            .firstValueAsLong("Content-Length")
            .orElse(-1L);
        if (contentLength > MAX_BODY_BYTES) {
            throw new IOException("Partner response is too large");
        }

        String contentType = response.headers()
            .firstValue("Content-Type")
            .orElse("");
        String mediaType = contentType.split(";", 2)[0]
            .trim()
            .toLowerCase(Locale.ROOT);
        if (!mediaType.equals("application/json")
                && !mediaType.endsWith("+json")) {
            throw new IOException("Partner response has an unsupported content type");
        }

        // Bound the actual stream, even if Content-Length is missing or incorrect.
        byte[] payload = body.readNBytes(MAX_BODY_BYTES + 1);
        if (payload.length > MAX_BODY_BYTES) {
            throw new IOException("Partner response is too large");
        }

        PartnerQuote quote = mapper.readerFor(PartnerQuote.class)
            .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
            .readValue(payload);

        validateQuote(quote, expectedQuoteId);
        return quote;
    }
}

private static final BigDecimal MAX_AMOUNT = new BigDecimal("1000000000");
private static final Set<String> ALLOWED_CURRENCIES = Set.of("VND", "USD");
private static final Set<String> ALLOWED_STATUSES = Set.of("AVAILABLE", "UNAVAILABLE");

static void validateQuote(PartnerQuote quote, String expectedQuoteId)
        throws IOException {
    if (quote == null
            || quote.quoteId() == null
            || !quote.quoteId().matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IOException("Partner response has an invalid quote ID");
    }

    if (expectedQuoteId == null || !expectedQuoteId.equals(quote.quoteId())) {
        throw new IOException("Partner response does not match the requested quote");
    }

    if (quote.amount() == null
            || quote.amount().signum() < 0
            || quote.amount().compareTo(MAX_AMOUNT) > 0) {
        throw new IOException("Partner response has an invalid amount");
    }

    if (quote.currency() == null
            || !ALLOWED_CURRENCIES.contains(quote.currency())) {
        throw new IOException("Partner response has an unsupported currency");
    }

    if (quote.status() == null
            || !ALLOWED_STATUSES.contains(quote.status())) {
        throw new IOException("Partner response has an unsupported status");
    }
}
```

This snippet is an illustrative skeleton; add imports and configure `ObjectMapper` according to the library version in use. You can enable `FAIL_ON_UNKNOWN_PROPERTIES` when the contract is a closed schema. If the provider follows a backward-compatible additive field policy, you may ignore unknown fields while still deserializing into a bounded DTO and mapping only allowlisted fields. You should also configure nesting depth, string length, and number length limits on the parser.

The stream limit in the example protects memory while reading the body; checking `Content-Length` alone is insufficient. When using `BodyHandlers.ofInputStream`, ensure a body-reading deadline and request cancellation on timeout; do not assume the request timeout replaces all stream reading time limits. If the application enables response decompression, apply size limits to the decompressed stream as well. The endpoint allowlist in the example must also reside in trusted configuration; if URLs are built from dynamic data, add DNS/IP checks and SSRF protection for every connection.

## Specifically for Webhooks: Source Verification and Replay Protection

Webhooks are the reverse direction of outbound APIs: the partner sends requests to your system's endpoint. A secure workflow typically includes:

1. Limit body size and request duration.
2. Verify the signature on the **raw body** using a securely stored secret and the algorithm specified in the provider's documentation. Compare signatures in constant time.
3. Validate timestamp, nonce, or event ID; reject events that are too old or already processed. Store event IDs idempotently to handle legitimate retries safely.
4. After signature verification, parse the body and run schema validation along with business validation just as with any other API response.
5. Update only the resource belonging to the right tenant and transaction; never infer user identity from a payload field that is not bound to internal data.

A valid signature proves the payload was created by the party holding the secret and was not altered after signing; it does not prove the payload is business-valid or not replayed. Therefore, signatures do not replace schema validation, state checks, and idempotency.

## Error Handling and Monitoring

When a response is invalid, reject processing and keep business state in a safe state. Do not transition to a success outcome, do not use partial data, and do not ignore validation errors just to keep the integration running.

Categorize errors for easy operational investigation: connection/timeout errors, out-of-contract HTTP statuses, wrong content type, oversized body, parse failure, schema error, and business rule violation. Log correlation ID, partner name, logical endpoint, contract version, and error code; avoid logging secrets, tokens, payment info, or full responses. Track error rates per partner to detect schema changes or provider incidents.

Retry only potentially transient errors like timeouts or certain HTTP 5xx responses, with bounded attempts and backoff. Do not retry endlessly on schema-invalid or business-invalid responses. For critical flows, use circuit breakers and alert when the invalid response rate spikes abnormally.

## Testing Abnormal Cases

Beyond success responses, include tests for the following scenarios:

| Scenario | Expected outcome |
|---|---|
| Missing required field or `null` value | Reject response |
| Wrong type, negative number, out-of-bounds value, or unknown enum | Reject response |
| Returned ID does not match request | Do not update resource |
| Out-of-contract HTTP status or `Content-Type` | Do not parse body as business data |
| Oversized body, deeply nested JSON, or overly long string | Stop reading/parsing and log a controlled error |
| Unknown field named like an internal sensitive attribute | Cannot overwrite model or entity |
| Redirect or URL in response points to disallowed host/IP | Do not execute follow-up request |
| Content containing HTML/JavaScript is displayed | Contextually encoded, not executed |
| Webhook with invalid signature, expired timestamp, or duplicate event ID | Rejected or ignored per idempotency policy |
| Schema-valid response with invalid state transition | Do not alter business state |

Tests should verify both the returned output and side effects: whether the database was updated, whether follow-up requests were issued, and whether logs inadvertently contain sensitive data.

## Pre-Production Integration Checklist

- [ ] Endpoints, TLS, redirects, timeouts, and response limits are configured.
- [ ] Parsers are safe and resource-bounded.
- [ ] External DTOs are separated from internal entities/domain models.
- [ ] Required fields, types, lengths, ranges, enums, and repeated structures are validated.
- [ ] IDs, tenant, amounts, timestamps, and statuses are reconciled against the request context.
- [ ] Only allowlisted fields are mapped into internal models.
- [ ] Data is encoded or parameterized appropriately at every sink.
- [ ] URLs from responses cannot arbitrarily control outbound connections.
- [ ] Webhooks enforce signature verification, replay protection, and idempotent handling.
- [ ] Validation errors are logged safely and cause no unintended side effects.

A partner response is an input crossing a trust boundary. The system should use the data only after verifying resource limits, format, schema, business semantics, and sink-level preconditions. This approach keeps the API safe even when external services change, fail, or are compromised.
