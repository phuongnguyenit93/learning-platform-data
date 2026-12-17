# Mapping Provider Error Codes to Application Errors

An order service integrates three providers: the inventory API returns HTTP 409 with JSON code `STOCK_RESERVED`, the payment API returns HTTP 422 with code `PAYMENT_DECLINED`, and the shipping API returns HTTP 200 whose body has `success=false` and `errorCode=ADDRESS_INVALID`. The application above should not force every business module to understand three separate schemas. Yet collapsing everything into a generic `UPSTREAM_FAILED` error strips away the ability to distinguish invalid input, missing permissions, state conflicts, exhausted quotas, transient failures, and contract violations.

**Error mapping** translates failure signals from an upstream/provider into a stable error model owned by the application. The translation must retain enough context for business handling, retries, observability, and operations support while keeping proprietary provider codes from spreading across the codebase.

This lesson belongs to the **Contracts and Data** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module targets reliable HTTP client design for service integration—from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and network fault testing. This lesson focuses on **Mapping Provider Error Codes to Application Errors**.

After this lesson, you will be able to:

1. Distinguish **HTTP statuses**, vendor error codes, transport failures, and application business errors.
2. Build a stable **error taxonomy** with categories, retryability, and diagnostic context.
3. Map multiple JSON/XML/Problem Details error schemas into one internal model.
4. Define precedence rules among HTTP status, provider code, and business contract.
5. Handle APIs returning errors inside HTTP 2xx per contract without guessing from field names.
6. Separate retryable errors, non-retryable errors, credential-refresh errors, and operator-intervention errors.
7. Implement mapping in adapters using JDK HttpClient, Spring RestClient, and WebClient.
8. Preserve causes, statuses, and vendor metadata without leaking secrets or PII.
9. Test mappings, unknown codes, schema evolution, and network failures with HTTP test servers.

> **Reference scope:** Java 17+, Spring Framework 6.x, Jackson 2.x, and HTTP semantics per RFC 9110. RFC 9457 Problem Details is a standardized error format APIs may use; it does not require every provider to emit the same schema. Error codes like `STOCK_RESERVED` and `PAYMENT_DECLINED` in this lesson are illustrative synthetic data, not codes from any specific real provider.

## 1. Why Does an Application Need Its Own Owned Error Model?

Suppose three adapters support a checkout use case:

~~~text
Inventory provider:
  HTTP 409
  {"code":"STOCK_RESERVED","message":"Item is reserved"}

Payment provider:
  HTTP 422
  {"errorCode":"PAYMENT_DECLINED","reason":"issuer_rejected"}

Shipping provider:
  HTTP 200
  {"success":false,"error":{"id":"ADDRESS_INVALID"}}
~~~

If business code directly compares vendor strings:

~~~java
if ("STOCK_RESERVED".equals(code)) {
    // ...
} else if ("PAYMENT_DECLINED".equals(errorCode)) {
    // ...
}
~~~

domain modules gradually become coupled to each partner's schema and naming conventions. When a provider changes a code, adds a version, or alters its format, edits ripple everywhere. If an adapter maps incorrectly, a payment failure turns into a data validation error or vice versa.

Instead, the application layer works with stable errors:

~~~text
INVENTORY_CONFLICT
PAYMENT_REJECTED
INVALID_ADDRESS
UPSTREAM_RATE_LIMITED
UPSTREAM_UNAVAILABLE
UPSTREAM_PROTOCOL_ERROR
~~~

The adapter is responsible for understanding the provider; the application is responsible for defining errors meaningful inside its own system.

### 1.1. The goal is not erasing all original context

A good mapping retains two layers of information:

- **Stable application classification:** category, code, retry policy, safe message, HTTP semantics.
- **Diagnostic context:** upstream name, original status, vendor code, request/correlation ID, sanitized details, and exception cause.

Do not discard the original code, as it is invaluable when checking provider docs or opening support tickets. Simply avoid forcing domain services to know that raw code.

### 1.2. Mapping is not translating message text

Never key primary logic off human message strings:

~~~text
"Payment declined"
"Your card was rejected"
"Issuer has declined the transaction"
~~~

Messages change language, wording, punctuation, or disappear altogether. Prioritize **machine-readable vendor codes**, HTTP statuses, and schema versions. Messages serve diagnostics after sanitization, never retry or business-flow branching.

### 1.3. Keep responsibility boundaries intact

| Layer | Question to answer | Responsibility |
| --- | --- | --- |
| **Transport** | Could the request connect and read a response? | DNS, TLS, connect, timeouts, cancellation, connection resets. |
| **HTTP protocol** | What status/headers did the server return? | 2xx/4xx/5xx, `Retry-After`, content type, response framing. |
| **Provider contract** | What does the error payload mean under this API? | Vendor code, error schema/version, provider-specific semantics. |
| **Application/domain** | How must the use case respond? | Inventory conflict, payment rejected, invalid address. |
| **Presentation/API boundary** | What error should the caller receive? | Application's HTTP response or message/event contract. |

A DNS timeout is not a vendor code. An HTTP 422 does not automatically mean every 422 is application input validation. Nor must a domain exception automatically turn into HTTP 422 on your public API.

## 2. Four Error Types to Distinguish

### 2.1. Transport failures: no reliable HTTP response arrived

Examples:

- DNS resolution failure.
- TCP connection refused/reset.
- TLS certificate/handshake failure.
- Connection pool acquisition timeout.
- Request timeout or response body read timeout.
- Caller cancellation.

These cases usually **have no upstream HTTP status**. Never insert a synthetic `500` into metadata as if the provider returned 500. Use a dedicated failure kind such as `TRANSPORT_TIMEOUT` or `TLS_FAILURE`.

### 2.2. HTTP response errors

The client receives a response such as:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Type: application/problem+json
~~~

HTTP status is a protocol signal. It aids classification yet does not carry full business meaning. HTTP 503 usually indicates the service is temporarily unable to handle the request; a provider-specific code may give finer detail, while still respecting protocol semantics and retry contracts.

### 2.3. Provider-level error codes

A response can return:

~~~json
{
  "code": "STOCK_RESERVED",
  "message": "The item is reserved",
  "requestId": "req-example-123"
}
~~~

The code explains why the provider rejected the call. The exact same HTTP 409 from Provider A and Provider B can carry different codes and require different actions.

### 2.4. Application/domain errors

The domain expresses:

~~~text
InventoryUnavailable
PaymentRejected
CustomerNotEligible
OrderStateConflict
~~~

These carry meaning inside your own system. Not every domain error originates from HTTP; some stem from internal business validation. Never force every domain exception into an upstream error shape.

### 2.5. Quick differentiation table

| Signal | HTTP response present? | Example | Initial classification |
| --- | --- | --- | --- |
| DNS/TLS/connect failure | No | Unknown host, invalid certificate | Transport failure |
| Timeout | Possibly none, or incomplete response body | Read timeout | Timeout |
| HTTP 401 | Yes | Unauthorized | Authentication/credential |
| HTTP 409 + code | Yes | `STOCK_RESERVED` | Conflict per provider contract |
| HTTP 422 + code | Yes | `PAYMENT_DECLINED` | Business rejection per contract |
| HTTP 503 | Yes | Service unavailable | Upstream availability |
| HTTP 200 + error envelope | Yes | `success=false` | Error only if defined by contract |
| Schema-invalid JSON | Yes | Missing required field | Provider protocol/contract error |

## 3. HTTP Status Is the First Signal Layer

Under HTTP Semantics, status codes fall into classes:

| Group | Range | General interpretation | Mapping caution |
| --- | --- | --- | --- |
| **1xx** | 100–199 | Informational | Rarely a final application result. |
| **2xx** | 200–299 | HTTP-layer request success | Body may still carry a business error if contracted. |
| **3xx** | 300–399 | Redirection/other control semantics | Never assume retry or business failure by default. |
| **4xx** | 400–499 | Request/client-side condition per semantics | Can be invalid input, auth, conflict, or rate limit; not every 4xx is the end caller's fault. |
| **5xx** | 500–599 | Server-side failure per semantics | Can be transient or permanent; never retry blindly. |

### 3.1. Common statuses in integrations

| Status | General HTTP meaning | Typical actions to consider |
| --- | --- | --- |
| **400 Bad Request** | Invalid request/malformed syntax. | Inspect contract, encoding, required parameters. |
| **401 Unauthorized** | Missing/invalid authentication credentials per challenge. | Refresh/reacquire token via proper flow if possible; never retry same credentials endlessly. |
| **403 Forbidden** | Server understood request yet refuses authorization. | Check scope/role/tenant; usually do not retry with identical permissions. |
| **404 Not Found** | Requested resource not found or hidden. | Map resource absence per contract; upstream may conceal authorization failures as 404. |
| **409 Conflict** | Conflict with current resource state. | Business conflict or version conflict; do not retry by default. |
| **410 Gone** | Resource is gone and condition likely permanent. | Expired cursor/resource per contract; usually restart/reconcile. |
| **412 Precondition Failed** | Request precondition such as `If-Match` failed. | Re-read/resolve version conflict; never retry with the same precondition. |
| **422 Unprocessable Content** | Content understood yet instructions semantically unprocessable. | Validation/business rejection per provider contract. |
| **423 Locked** | Resource is locked per extension semantics. | Check provider contract; may retry after condition clears. |
| **425 Too Early** | Server declines processing request too early per semantics. | Check retry safety and request replayability. |
| **428 Precondition Required** | Server requires a precondition. | Supply condition like `If-Match` per contract. |
| **429 Too Many Requests** | Rate limiting. | Honor `Retry-After`/quotas and retry budget. |
| **500 Internal Server Error** | Generic server failure. | Possibly transient, yet enforce a bounded retry policy. |
| **502 Bad Gateway** | Gateway received an invalid upstream response. | Possibly transient; inspect gateway/routing. |
| **503 Service Unavailable** | Service temporarily unable to handle request. | Bounded retry honoring `Retry-After` if present. |
| **504 Gateway Timeout** | Gateway timed out awaiting response. | Unknown whether upstream executed side effects. |

**Status codes are not retry policies.** HTTP method, idempotency, request body replayability, provider contract, `Retry-After`, deadlines, and retry budgets jointly determine whether retrying is safe.

### 3.2. Never blame every 4xx on your application's caller

A backend service can send a valid request and receive 401 from upstream because service client credentials expired; the end user did nothing wrong. Returning 400 to the end user hides a configuration or integration defect. Separate **caller input errors** from **upstream authentication failures**.

### 3.3. Never assume every 5xx is retryable

HTTP 501 Not Implemented or a provider code indicating an unsupported feature will not heal on retry. HTTP 500 can stem from a deterministic bug. Retry only when the error is classified as transient and the operation is replay-safe.

## 4. Error Schemas: Vendor JSON, Problem Details, and Error Envelopes

### 4.1. Providers use differing structures

~~~json
{
  "code": "INVALID_ACCOUNT",
  "message": "Account is invalid"
}
~~~

~~~json
{
  "error": {
    "type": "payment_declined",
    "reason": "issuer_rejected",
    "message": "The issuer rejected this payment"
  }
}
~~~

~~~json
{
  "errors": [
    {"field": "postalCode", "code": "INVALID_FORMAT"}
  ],
  "trace": "trace-example"
}
~~~

~~~json
{
  "success": false,
  "errorCode": "ADDRESS_INVALID",
  "errorMessage": "Address cannot be verified"
}
~~~

No single vendor DTO safely fits every upstream when schemas differ. Build **dedicated adapters/decoders per provider and API version**, then normalize into your internal error model.

### 4.2. RFC 9457 Problem Details

A response may return:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-address",
  "title": "Invalid address",
  "status": 422,
  "detail": "Postal code is not accepted",
  "instance": "/requests/abc",
  "code": "ADDRESS_INVALID"
}
~~~

**RFC 9457** standardizes members like `type`, `title`, `status`, `detail`, and `instance` for Problem Details. Providers may add extension members like `code` or `errors`. Clients should read standard members and contracted extensions without assuming every JSON body is Problem Details.

The **`status`** field inside the body is an advisory representation per RFC 9457; the actual HTTP status line remains the authoritative protocol status. If body status disagrees with HTTP status, flag a **protocol inconsistency** and apply defined precedence rather than silently overwriting the status line with a body field.

### 4.3. `Content-Type` and encoding are part of the contract

Responses may arrive as:

- `application/problem+json`
- `application/json`
- `application/vnd.partner.error+json`
- `application/xml` or `text/xml`
- `text/plain` or HTML from gateways/proxies

Never invoke Jackson on every body assuming JSON. For unsupported content types, preserve the status and a bounded/redacted diagnostic preview, classifying as **`UNSUPPORTED_ERROR_MEDIA_TYPE`** or **`UPSTREAM_PROTOCOL_ERROR`**. Never return a raw HTML proxy page to callers as a business message.

### 4.4. Error bodies may be absent or unreadable

HTTP 503 may have no body; a proxy may drop the connection mid-read; payloads may contain malformed JSON. Mapping needs fallbacks driven by HTTP status and transport outcome. **Never let a parser error erase the original status**: keep the parse failure as a diagnostic cause while preserving the original HTTP status.

### 4.5. Error payloads are also untrusted input

Error bodies from providers/gateways are external inputs. Bound bytes, nesting, string lengths, and error list counts; never execute HTML/markup; never interpolate messages into unsafe SQL or log formats. A `message` field may carry personal data, tokens, stack traces, or CR/LF log injection.

## 5. Designing an Application-Owned Error Taxonomy

A taxonomy should remain stable across vendors while offering enough detail for use cases. Never put vendor-specific enums in the domain package, and never collapse everything into `UNKNOWN`.

### 5.1. Application-level failure categories

| Category | Meaning | Example application codes |
| --- | --- | --- |
| **VALIDATION** | Input/business data fails constraints. | `INVALID_ADDRESS`, `INVALID_ORDER` |
| **AUTHENTICATION** | Missing, expired, or invalid credentials. | `UPSTREAM_CREDENTIAL_INVALID` |
| **AUTHORIZATION** | Authenticated principal lacks permission. | `UPSTREAM_ACCESS_DENIED` |
| **NOT_FOUND** | Requested resource does not exist per contract. | `CUSTOMER_NOT_FOUND` |
| **CONFLICT** | Resource state conflict. | `INVENTORY_CONFLICT`, `VERSION_CONFLICT` |
| **BUSINESS_REJECTED** | Provider business rejection. | `PAYMENT_REJECTED` |
| **RATE_LIMITED** | Quota/rate policy blocks request. | `UPSTREAM_RATE_LIMITED` |
| **UPSTREAM_UNAVAILABLE** | Provider/gateway unavailable. | `UPSTREAM_UNAVAILABLE` |
| **TIMEOUT** | Network or upstream timed out. | `UPSTREAM_TIMEOUT` |
| **TRANSPORT_FAILURE** | DNS/connect/TLS/reset without a valid response. | `UPSTREAM_CONNECT_FAILED` |
| **PROTOCOL_ERROR** | Status/body/headers/schema violate contract. | `UPSTREAM_PROTOCOL_ERROR` |
| **CONFIGURATION_ERROR** | Misconfigured URL, credentials, certificate, or client. | `INTEGRATION_CONFIGURATION_ERROR` |
| **UNKNOWN_UPSTREAM** | Provider reported an unrecognized error. | `UPSTREAM_UNKNOWN_ERROR` |
| **CANCELLED** | Caller/job actively cancelled. | `REQUEST_CANCELLED` |

This taxonomy is a **reference model**, not a mandate to use every category. Pick groups fitting your domain, yet never equate:

- **VALIDATION** from bad caller input with **PROTOCOL_ERROR** from an adapter serialization bug.
- **AUTHENTICATION** for service-to-service calls with end-user authentication.
- **NOT_FOUND** from a resource API with a nonexistent DNS hostname.
- **TIMEOUT** with HTTP 504; they may prompt similar actions yet have distinct origins.
- **BUSINESS_REJECTED** with transient provider outages.

### 5.2. Stable error codes should not contain vendor names

Good:

~~~text
PAYMENT_REJECTED
INVENTORY_CONFLICT
UPSTREAM_RATE_LIMITED
UPSTREAM_PROTOCOL_ERROR
~~~

Fragile if leaked into the domain:

~~~text
STRIPE_CARD_DECLINED
ACME_STOCK_RESERVED
PARTNER_V3_ERR_00017
~~~

Vendor codes stay in **diagnostic metadata**, while application codes describe what your system must handle. If the domain genuinely depends on a provider-specific capability, model that capability with a meaningful domain concept instead of leaking proprietary strings.

### 5.3. Retry disposition needs more nuance than a boolean

A `retryable=true` flag is too vague: you might need to refresh a token first, wait for `Retry-After`, verify payment status, or never retry at all. A clearer enum:

| Disposition | Action |
| --- | --- |
| **NEVER** | Never auto-retry. |
| **AFTER_CREDENTIAL_REFRESH** | Refresh/reacquire credentials via approved flow, then bounded retry. |
| **AFTER_BACKOFF_IF_REPLAY_SAFE** | Backoff/jitter, retry only if operation/body is replay-safe and budget remains. |
| **RECONCILE_BEFORE_RETRY** | Check side-effect state before resending. |
| **MANUAL_INTERVENTION** | Requires operator or business decision. |

Retry disposition is a policy hint, not an automatic retry trigger. A GET is typically HTTP-idempotent yet may read a changed snapshot; a POST with an idempotency key still requires provider confirmation that keys are supported.

### 5.4. Mapping preserves both application and provider identity

An internal failure can hold:

~~~text
applicationCode = PAYMENT_REJECTED
category = BUSINESS_REJECTED
upstream = payment-provider
httpStatus = 422
vendorCode = PAYMENT_DECLINED
providerRequestId = req-9f...
retryDisposition = NEVER
~~~

The domain handles **`PAYMENT_REJECTED`**. Support and observability can use **`payment-provider` + `PAYMENT_DECLINED` + `providerRequestId`** to trace upstream logs.

## 6. Precedence Policy During Mapping

Never write a switch solely on HTTP status ignoring provider codes, nor blindly trust vendor codes ignoring status and body. Define explicit processing precedence.

### 6.1. Recommended order

1. **Transport outcome:** if no HTTP response arrived (DNS/TLS/connect/timeout/cancel), classify transport first.
2. **HTTP control statuses:** handle 3xx/redirects separately; never map them into business errors.
3. **HTTP status class and exact status:** retain the actual status line.
4. **Content-Type and bounded body parsing:** select the right decoder for provider/version.
5. **Explicit provider error signal:** map vendor code via an allowlisted mapping table.
6. **Consistency check:** verify code, status, and body align with the contract.
7. **Fallback:** map unknown provider codes or broken schemas to stable unknown/protocol errors while keeping safe metadata.

This order does not mean status always overrides code. **HTTP status is a protocol fact**; provider codes refine **application category** when defined by contract. If a code says `PAYMENT_DECLINED` alongside status `503`, flag that mismatch for investigation rather than rewriting 503 to 422 and dropping the availability signal.

### 6.2. Status and code matrix

| HTTP response | Vendor signal | Initial mapping | Handling |
| --- | --- | --- | --- |
| 409 | `STOCK_RESERVED` | `CONFLICT` / `INVENTORY_CONFLICT` | No auto-retry; optionally refresh availability. |
| 422 | `PAYMENT_DECLINED` | `BUSINESS_REJECTED` / `PAYMENT_REJECTED` | Do not retry same payment method unless another flow applies. |
| 422 | `ADDRESS_INVALID` | `VALIDATION` / `INVALID_ADDRESS` | Caller/business corrects address. |
| 429 | `RATE_LIMIT` | `RATE_LIMITED` / `UPSTREAM_RATE_LIMITED` | Retry per `Retry-After` and budget. |
| 503 | `MAINTENANCE` | `UPSTREAM_UNAVAILABLE` | Backoff if request is replay-safe. |
| 401 | `TOKEN_EXPIRED` | `AUTHENTICATION` | Refresh credentials once per provider flow. |
| 403 | `INSUFFICIENT_SCOPE` | `AUTHORIZATION` | Fix scope/role; never retry with the same token. |
| 500 | `UNKNOWN_VENDOR_CODE` | `UPSTREAM_UNAVAILABLE` or `UNKNOWN_UPSTREAM` per policy | Retain status 500 and original code. |
| 200 | `success=false` + `ADDRESS_INVALID` | Map as error only if contract defines this envelope | Never infer from generic field names named `error`. |
| 200 | Body missing required fields | `PROTOCOL_ERROR` | HTTP-successful response yet violates schema. |
| 302 | `Location=/login` | `REDIRECT/AUTH_FLOW` | Handle redirect/session separately; never treat as payment rejection. |

### 6.3. Status/body mismatches

Some error envelopes embed a status field inside the body:

~~~json
{
  "status": 422,
  "code": "PAYMENT_DECLINED"
}
~~~

If actual HTTP status is `500`, do not look solely at JSON `status: 422` and downgrade the outage to a business rejection. Record **`actualHttpStatus=500`**, **`declaredBodyStatus=422`**, flag a contract mismatch, and apply a safe policy (typically protocol/upstream error). If the contract explicitly gives body status distinct semantics from HTTP status, document that exception inside the provider adapter.

### 6.4. Known code with incompatible status

A provider might accidentally emit:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"code":"PAYMENT_DECLINED"}
~~~

If the contract mandates **all errors use non-2xx HTTP**, this body is a **protocol violation**. If the contract specifies HTTP 200 with error envelopes, the adapter must detect envelopes per schema version and map accordingly. Never apply one rule blindly across all providers.

### 6.5. Unknown codes must not become invisible mapping failures

When a provider introduces a new code, older clients must:

- Not crash the parser on an unknown enum.
- Not assume the new code is retryable.
- Retain HTTP status and a **bounded/sanitized** raw code.
- Fall back to **`UPSTREAM_UNKNOWN_ERROR`** or **`UPSTREAM_PROTOCOL_ERROR`** per status/schema.
- Emit an `unknown_vendor_code` metric and alert above threshold.
- Add deliberate mappings once official semantics are understood.

Never map an unknown code to `SUCCESS` simply because the body parsed cleanly.

## 7. Internal Error Model for Java

A clean model separates **category**, **application code**, **upstream**, **HTTP status**, **vendor code**, **request ID**, **retry disposition**, **`Retry-After`**, and **safe message**.

### 7.1. Category and retry disposition enums

~~~java
public enum FailureCategory {
    VALIDATION,
    AUTHENTICATION,
    AUTHORIZATION,
    NOT_FOUND,
    CONFLICT,
    BUSINESS_REJECTED,
    RATE_LIMITED,
    UPSTREAM_UNAVAILABLE,
    TIMEOUT,
    TRANSPORT_FAILURE,
    PROTOCOL_ERROR,
    CONFIGURATION_ERROR,
    UNKNOWN_UPSTREAM,
    CANCELLED
}

public enum RetryDisposition {
    NEVER,
    AFTER_CREDENTIAL_REFRESH,
    AFTER_BACKOFF_IF_REPLAY_SAFE,
    RECONCILE_BEFORE_RETRY,
    MANUAL_INTERVENTION
}
~~~

### 7.2. Immutable `IntegrationFailure` record

~~~java
import java.time.Duration;

public record IntegrationFailure(
        String upstream,
        FailureCategory category,
        String applicationCode,
        Integer httpStatus,
        String vendorCode,
        String providerRequestId,
        RetryDisposition retryDisposition,
        Duration retryAfter,
        String safeMessage) {

    public IntegrationFailure {
        if (upstream == null || upstream.isBlank()) {
            throw new IllegalArgumentException("upstream required");
        }
        if (category == null || applicationCode == null
                || retryDisposition == null || safeMessage == null) {
            throw new IllegalArgumentException(
                    "failure classification is incomplete");
        }
        if (httpStatus != null
                && (httpStatus < 100 || httpStatus > 599)) {
            throw new IllegalArgumentException("invalid HTTP status");
        }
        if (retryAfter != null && retryAfter.isNegative()) {
            throw new IllegalArgumentException("negative retryAfter");
        }
    }
}
~~~

**`httpStatus=null`** signals no HTTP response arrived (e.g., DNS/TLS/connect failure). Never insert a synthetic `500`. **`vendorCode`** and **`providerRequestId`** may be null if absent. Never put raw response bodies in the record.

### 7.3. Exception retaining metadata and cause

~~~java
public final class IntegrationException extends RuntimeException {
    private final IntegrationFailure failure;

    public IntegrationException(
            IntegrationFailure failure, Throwable cause) {
        super(failure.safeMessage(), cause);
        this.failure = failure;
    }

    public IntegrationFailure failure() {
        return failure;
    }
}
~~~

Internal exceptions preserve the original **cause** for stack/transport debugging. Public APIs must never serialize full exceptions or causes externally; expose only a safe error response per boundary contract.

### 7.4. Never cram everything into the message string

Avoid:

~~~java
throw new RuntimeException(
    "payment-provider 422 PAYMENT_DECLINED req=... body=...");
~~~

Unstructured messages are hard to classify, leak bodies/PII, and make log queries brittle. Use strongly typed fields; keep messages human-readable and safe.

## 8. Provider Adapters and Controlled Mapping Tables

Each provider adapter should:

1. Send requests matching the API contract.
2. Classify transport outcomes and HTTP responses.
3. Read error payloads per `Content-Type` and version.
4. Translate vendor codes into stable application failures.
5. Preserve sanitized provider metadata.
6. Return failures to the application via a clean abstraction.

Domain/use-case code must never parse vendor error JSON directly.

### 8.1. Separate vendor payload DTOs

Inventory provider example:

~~~java
public record InventoryErrorPayload(
        String code,
        String message,
        String requestId) {}
~~~

Payment provider with a different schema:

~~~java
public record PaymentErrorPayload(
        String errorCode,
        String reason,
        String message,
        String requestReference) {}
~~~

Never build one mega-DTO with 25 optional fields across all providers and branch on whichever field is non-null. Contract-specific DTOs catch schema/version mismatches early and make mappings clear to review.

### 8.2. Mapping rules with expected statuses

~~~java
import java.util.Set;

public record VendorMappingRule(
        FailureCategory category,
        String applicationCode,
        RetryDisposition retryDisposition,
        String safeMessage,
        Set<Integer> allowedStatuses) {}
~~~

Inventory mapping table example:

~~~java
import java.util.Map;
import java.util.Set;

Map<String, VendorMappingRule> inventoryRules = Map.of(
    "STOCK_RESERVED",
    new VendorMappingRule(
        FailureCategory.CONFLICT,
        "INVENTORY_CONFLICT",
        RetryDisposition.NEVER,
        "Item is currently reserved.",
        Set.of(409)),
    "WAREHOUSE_BUSY",
    new VendorMappingRule(
        FailureCategory.UPSTREAM_UNAVAILABLE,
        "INVENTORY_TEMPORARILY_UNAVAILABLE",
        RetryDisposition.AFTER_BACKOFF_IF_REPLAY_SAFE,
        "Inventory service is busy.",
        Set.of(503))
);
~~~

**`allowedStatuses`** prevents a code from being silently mapped out of context. If a provider documents that one code can appear with multiple statuses, list those official statuses. Never open the set to all statuses merely to make tests pass.

Match **`vendorCode`** using the exact case and normalization published by the provider. Never blindly trim, uppercase, lowercase, or replace dashes to increase match rates: two codes may differ by case or semantics. When a provider specifies case-insensitivity, normalize in a dedicated unit-tested helper.

### 8.3. Mapper retaining actual HTTP status

~~~java
import java.time.Duration;
import java.util.Map;
import java.util.Set;

public final class InventoryErrorMapper {
    private final Map<String, VendorMappingRule> rules;

    public InventoryErrorMapper(
            Map<String, VendorMappingRule> rules) {
        this.rules = Map.copyOf(rules);
    }

    public IntegrationFailure map(
            int status,
            InventoryErrorPayload payload,
            Duration retryAfter) {
        String vendorCode = payload == null
                ? null : payload.code();
        String requestId = payload == null
                ? null : payload.requestId();

        VendorMappingRule rule = vendorCode == null
                ? null : rules.get(vendorCode);

        if (rule != null) {
            if (!rule.allowedStatuses().contains(status)) {
                return new IntegrationFailure(
                        "inventory",
                        FailureCategory.PROTOCOL_ERROR,
                        "UPSTREAM_ERROR_CONTRACT_MISMATCH",
                        status, vendorCode, requestId,
                        RetryDisposition.MANUAL_INTERVENTION,
                        null,
                        "Inventory service returned an inconsistent error.");
            }
            return new IntegrationFailure(
                    "inventory", rule.category(),
                    rule.applicationCode(), status,
                    vendorCode, requestId,
                    rule.retryDisposition(),
                    retryAfter,
                    rule.safeMessage());
        }

        return fallback(status, vendorCode, requestId, retryAfter);
    }

    private IntegrationFailure fallback(
            int status, String vendorCode, String requestId,
            Duration retryAfter) {
        FailureCategory category;
        String code;
        RetryDisposition retry;
        String message;

        if (status == 401) {
            category = FailureCategory.AUTHENTICATION;
            code = "UPSTREAM_AUTHENTICATION_FAILED";
            retry = RetryDisposition.NEVER;
            message = "Authentication with inventory service failed.";
        } else if (status == 403) {
            category = FailureCategory.AUTHORIZATION;
            code = "UPSTREAM_ACCESS_DENIED";
            retry = RetryDisposition.NEVER;
            message = "Inventory service denied access.";
        } else if (status == 429) {
            category = FailureCategory.RATE_LIMITED;
            code = "UPSTREAM_RATE_LIMITED";
            retry = RetryDisposition.AFTER_BACKOFF_IF_REPLAY_SAFE;
            message = "Inventory service is rate limiting requests.";
        } else if (status == 408 || status == 504) {
            category = FailureCategory.TIMEOUT;
            code = "UPSTREAM_TIMEOUT";
            retry = RetryDisposition.AFTER_BACKOFF_IF_REPLAY_SAFE;
            message = "Inventory service timed out.";
        } else if (status == 501 || status == 505) {
            category = FailureCategory.UNKNOWN_UPSTREAM;
            code = "UPSTREAM_FEATURE_UNSUPPORTED";
            retry = RetryDisposition.NEVER;
            message = "Inventory service does not support this request.";
        } else if (status >= 500 && status <= 599) {
            category = FailureCategory.UPSTREAM_UNAVAILABLE;
            code = "UPSTREAM_UNAVAILABLE";
            retry = RetryDisposition.AFTER_BACKOFF_IF_REPLAY_SAFE;
            message = "Inventory service is temporarily unavailable.";
        } else {
            category = FailureCategory.UNKNOWN_UPSTREAM;
            code = "UPSTREAM_UNKNOWN_ERROR";
            retry = RetryDisposition.NEVER;
            message = "Inventory service rejected the request.";
        }
        return new IntegrationFailure(
                "inventory", category, code, status,
                vendorCode, requestId, retry,
                (status == 429 || status == 503 || status == 504)
                        ? retryAfter : null,
                message);
    }
}
~~~

This fallback is intentionally simple and **provider-specific**. `401` does not auto-enable retry/refresh here: assign **`AFTER_CREDENTIAL_REFRESH`** only when `WWW-Authenticate` or the provider code confirms the token is refreshable; `401 invalid_client` or misconfigured registrations require configuration fixes. In real systems, add mappings for `404`/`409`/`412`/`422` per endpoint contract, handle `3xx` separately, and separate transient `500` from permanent `501`/`505` as needed. Never map every `4xx` to caller input validation; a malformed request serialized by the adapter is an integration defect.

### 8.4. Mapping body-level errors in HTTP 2xx

If a provider contract uses an envelope:

~~~json
{
  "success": false,
  "data": null,
  "error": {
    "code": "ADDRESS_INVALID",
    "message": "Address is not serviceable"
  }
}
~~~

the adapter must inspect **`success`** and the error schema per contract. It can emit **`IntegrationFailure`** even when actual HTTP status is 200; metadata should reflect **`httpStatus=200`** and **`bodyLevelError=true`** (if the model tracks that) so HTTP protocol success is never confused with business success. Never treat every JSON object with an `error` field as a failure if the API supports non-fatal warnings or partial results.

### 8.5. Unknown codes must emit telemetry

When a provider emits a new code:

~~~text
upstream=inventory
http_status=422
vendor_code=NEW_RESERVATION_STATE
application_code=UPSTREAM_UNKNOWN_ERROR
mapping_version=inventory-v3
~~~

Emit a metric/structured event with the sanitized unknown code. Alert on rising rates without creating metric labels containing full request IDs or messages. After reviewing provider docs or release notes, add explicit mappings and tests.

## 9. `Retry-After`: Turning Headers into Safe Retry Hints

HTTP `Retry-After` can appear as:

~~~http
Retry-After: 8
~~~

or:

~~~http
Retry-After: Fri, 11 Dec 2026 05:00:00 GMT
~~~

The first form is **delta-seconds**; the second is an **HTTP-date**. The header is a server hint, not an instruction to blow past overall deadlines or retry budgets.

### 9.1. Bounded parser

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String value, Clock clock, Duration maximum) {
        if (value == null || value.isBlank()
                || maximum.isNegative()) {
            return Optional.empty();
        }
        String candidate = value.trim();
        try {
            long seconds = Long.parseLong(candidate);
            if (seconds < 0) {
                return Optional.empty();
            }
            return Optional.of(Duration.ofSeconds(seconds)
                    .compareTo(maximum) > 0
                    ? maximum : Duration.ofSeconds(seconds));
        } catch (NumberFormatException ignored) {
            // Try HTTP-date below.
        }
        try {
            Instant at = ZonedDateTime.parse(
                    candidate,
                    DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration delay = Duration.between(
                    clock.instant(), at);
            if (delay.isNegative()) {
                delay = Duration.ZERO;
            }
            return Optional.of(
                    delay.compareTo(maximum) > 0
                            ? maximum : delay);
        } catch (DateTimeParseException ex) {
            return Optional.empty();
        }
    }
}
~~~

This parser handles delta-seconds and common HTTP-date formatting via `RFC_1123_DATE_TIME`, returning empty `Optional` on malformed input and clamping delays to `maximum`. Production may require stricter alignment with all HTTP-date grammars supported by your stack; never allow unbounded wait durations.

### 9.2. A retry hint does not decide whether retrying is allowed

Examples:

| Scenario | `Retry-After` | Retry? |
| --- | --- | --- |
| GET inventory, 429, deadline remaining | 10s | Possibly, after delay and quota check. |
| POST charge, 503, no idempotency contract | 10s | Do not auto-replay; reconcile first. |
| GET, 401 token expired | 10s | Token refresh policy, not ordinary backoff. |
| 403 insufficient scope | 10s | Never retry with identical credentials. |
| 400 malformed request | 10s | Fix request; never retry. |
| 429 with 2s deadline left, Retry-After 10s | 10s | Do not wait past deadline; report partial/timeout. |

### 9.3. Backoff, jitter, and total attempts

When a provider omits `Retry-After` or policy requires extra backoff:

~~~text
baseDelay = min(maxDelay, initialDelay * 2^attempt)
actualDelay = random(0, baseDelay)  // full jitter
wait = max(actualDelay, boundedRetryAfter)
~~~

This is an illustrative model. Pick full, equal, or decorrelated jitter per your retry framework; **never blindly add backoff on top of `Retry-After`** if doing so exceeds deadlines. Enforce max attempts, max total elapsed time, per-upstream retry budgets, and cancellation.

## 10. Error Response Handling: Bounded Reads Without Losing Status

Error responses can be huge, malformed, or contain stack traces and PII. Never read unbounded error bodies into a `String` and dump them into exception messages.

### 10.1. Processing rules

1. Capture the **actual HTTP status** before parsing the body.
2. Inspect `Content-Type` and select a decoder matching the provider contract.
3. Bound body bytes, string fields, validation error lists, and nesting depth.
4. On parse error, retain the HTTP status and record a diagnostic parse failure.
5. Never log raw bodies by default.
6. Close/release the body so the connection pool can reclaim resources.
7. Separate **`safeMessage`** for callers from internal **diagnostic details**.

### 10.2. Error body DTO captures only needed fields

~~~java
public record ProviderError(
        String code,
        String message,
        String requestId) {}
~~~

If payloads include `debugTrace`, `sql`, `accessToken`, or `customerDetails`, the adapter does not need to deserialize or forward them into application errors. Jackson can ignore unknown fields per config, yet that still does not make raw body logging safe.

### 10.3. Bounded body reader

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

public final class BoundedBodyReader {
    private BoundedBodyReader() {}

    public static byte[] read(InputStream input, int maxBytes)
            throws IOException {
        if (maxBytes <= 0) {
            throw new IllegalArgumentException("maxBytes must be positive");
        }
        ByteArrayOutputStream out =
                new ByteArrayOutputStream(Math.min(maxBytes, 8192));
        byte[] buffer = new byte[4096];
        int total = 0;
        int read;
        while ((read = input.read(buffer)) != -1) {
            if (read > maxBytes - total) {
                throw new IOException("Response body exceeds limit");
            }
            out.write(buffer, 0, read);
            total += read;
        }
        return out.toByteArray();
    }
}
~~~

The reader limits bytes buffered into memory, though it does not enforce a timeout on a stalled stream; transport or orchestrators must enforce body-read deadlines and cancellation. For compressed responses, apply limits to **decompressed bytes** at the proper decoder layer, as compressed `Content-Length` does not reflect uncompressed size.

If a JSON parser throws an exception embedding input snippets in its message, never log the raw exception message or cause chain by default. Log **exception class, parse stage, upstream/status, and correlation ID**; keep raw bodies only inside approved forensic channels with explicit redaction and retention controls.

## 11. JDK `HttpClient`: Preserving Status, Mapping Body, and Keeping Cause

JDK `HttpClient` exposes status, headers, and body separately. For error mapping, select **`BodyHandlers.ofInputStream()`** so you can enforce byte caps and close streams explicitly. Never use `BodyHandlers.ofString()` unconditionally on untrusted error bodies.

### 11.1. Inventory adapter using a bounded reader

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Clock;
import java.time.Duration;
import java.util.Optional;

public final class InventoryHttpAdapter {
    private static final int MAX_ERROR_BYTES = 64 * 1024;
    private static final int MAX_SUCCESS_BYTES = 1024 * 1024;
    private final HttpClient http;
    private final ObjectMapper json;
    private final InventoryErrorMapper mapper;
    private final Clock clock;

    public InventoryHttpAdapter(
            HttpClient http, ObjectMapper json,
            InventoryErrorMapper mapper, Clock clock) {
        this.http = http;
        this.json = json;
        this.mapper = mapper;
        this.clock = clock;
    }

    public InventoryResult reserve(
            URI uri, String token, ReserveRequest command)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json, application/problem+json")
                .header("Authorization", "Bearer " + token)
                .header("Content-Type", "application/json")
                .timeout(Duration.ofSeconds(5))
                .POST(HttpRequest.BodyPublishers.ofByteArray(
                        json.writeValueAsBytes(command)))
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());
        try (InputStream body = response.body()) {
            int status = response.statusCode();
            if (status >= 300 && status <= 399) {
                throw new IllegalStateException(
                        "Unexpected redirect from inventory API");
            }

            int maxBytes = status >= 200 && status <= 299
                    ? MAX_SUCCESS_BYTES : MAX_ERROR_BYTES;
            byte[] bytes = BoundedBodyReader.read(body, maxBytes);

            if (status >= 200 && status <= 299) {
                return json.readValue(bytes, InventoryResult.class);
            }

            InventoryErrorPayload payload = null;
            RuntimeException parseFailure = null;
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");
            if (isSupportedJson(contentType) && bytes.length > 0) {
                try {
                    payload = json.readValue(
                            bytes, InventoryErrorPayload.class);
                } catch (Exception ex) {
                    parseFailure = new IllegalStateException(
                            "Could not decode inventory error payload", ex);
                }
            }

            Duration retryAfter = RetryAfterParser.parse(
                    response.headers()
                            .firstValue("Retry-After").orElse(null),
                    clock, Duration.ofMinutes(2))
                    .orElse(null);

            IntegrationFailure failure = mapper.map(
                    status, payload, retryAfter);
            throw new IntegrationException(failure, parseFailure);
        }
    }

    private static boolean isSupportedJson(String contentType) {
        String value = contentType.toLowerCase(
                java.util.Locale.ROOT);
        return value.startsWith("application/json")
                || value.startsWith("application/problem+json")
                || value.startsWith("application/vnd.inventory.error+json");
    }
}
~~~

**`InventoryResult`** and **`ReserveRequest`** are illustrative business DTOs. The example uses **`MAX_ERROR_BYTES=64KB`** for error bodies and **`MAX_SUCCESS_BYTES=1MiB`** for success bodies; production should tailor limits per endpoint or use streaming decoders. The snippet emphasizes error response and status mapping.

### 11.2. Enhancements needed for real APIs

- **3xx:** this snippet rejects redirects; if an API contracts redirects, inspect each hop with URL and credential policies.
- **2xx body-level errors:** this assumes 2xx is success JSON; if a provider embeds error envelopes inside 2xx, parse the specific schema and map per contract before returning.
- **Content-Type:** allowlist media types per version; never parse HTML proxy pages into error DTOs.
- **Malformed JSON:** preserve the original status and parse-failure cause without turning it into a transport failure.
- **Body size:** if exceeded, preserve status and classify as payload-too-large/protocol error; never retry endlessly.
- **Timeouts:** `HttpRequest.timeout` does not guarantee cancelling every `InputStream` read under the same deadline; enforce body-read watchdogs/cancellation.
- **Command POSTs:** never retry `reserve` without an idempotency contract; if a response drops after the server reserved inventory, reconcile reservation state.

### 11.3. Handling HTTP 200 body-level errors

If a provider contract defines:

~~~java
public record InventoryEnvelope<T>(
        Boolean success, T data, InventoryErrorPayload error) {}
~~~

the adapter must handle it explicitly:

~~~java
InventoryEnvelope<InventoryResult> envelope =
        json.readValue(bytes, inventoryEnvelopeType);

if (Boolean.FALSE.equals(envelope.success())) {
    InventoryErrorPayload error = envelope.error();
    if (error == null || error.code() == null) {
        throw new IntegrationException(
                protocolFailure(200, "Missing body error code"), null);
    }
    throw new IntegrationException(
            mapper.mapBodyError(error), null);
}
if (!Boolean.TRUE.equals(envelope.success())
        || envelope.data() == null) {
    throw new IntegrationException(
            protocolFailure(200, "Invalid success envelope"), null);
}
return envelope.data();
~~~

**`protocolFailure`** and **`mapBodyError`** are application helpers implementing your taxonomy, not JDK APIs. This illustrates that HTTP 200 can carry a business failure **only when the provider contract defines a success envelope**. Never assume a generic `success` field applies across all providers.

## 12. Spring `RestClient`: ErrorHandler/Status Mapping at the Adapter

`RestClient` works with various request factories. Know where responses are handled so default exceptions never discard provider codes. When an endpoint requires reading error bodies, **`onStatus`** or a custom status handler translates responses into `IntegrationException`.

### 12.1. Reading error bodies via `onStatus`

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;

public final class PaymentRestAdapter {
    private final RestClient client;
    private final ObjectMapper json;
    private final PaymentErrorMapper mapper;
    private final Clock clock;

    public PaymentRestAdapter(
            RestClient client, ObjectMapper json,
            PaymentErrorMapper mapper, Clock clock) {
        this.client = client;
        this.json = json;
        this.mapper = mapper;
        this.clock = clock;
    }

    public PaymentResult charge(
            PaymentCommand command, String token) {
        return client.post()
                .uri("/v1/charges")
                .headers(h -> h.setBearerAuth(token))
                .body(command)
                .retrieve()
                .onStatus(HttpStatusCode::isError,
                        (request, response) -> {
                            int status = response.getStatusCode().value();
                            byte[] body = response.getBody()
                                    .readNBytes(64 * 1024 + 1);
                            if (body.length > 64 * 1024) {
                                throw new IntegrationException(
                                        mapper.payloadTooLarge(status),
                                        null);
                            }
                            PaymentErrorPayload payload = null;
                            Throwable parseFailure = null;
                            try {
                                if (body.length > 0) {
                                    payload = json.readValue(
                                            body, PaymentErrorPayload.class);
                                }
                            } catch (Exception ex) {
                                parseFailure = ex;
                            }
                            Duration retryAfter = RetryAfterParser.parse(
                                    response.getHeaders()
                                            .getFirst("Retry-After"),
                                    clock, Duration.ofMinutes(2))
                                    .orElse(null);
                            throw new IntegrationException(
                                    mapper.map(status, payload, retryAfter),
                                    parseFailure);
                        })
                .body(PaymentResult.class);
    }
}
~~~

**`PaymentCommand`, `PaymentResult`, `PaymentErrorPayload`, and `PaymentErrorMapper`** are application types. The **`onStatus`** callback must throw an appropriate exception; callback signatures or status-handler behavior can vary across Spring Framework versions/BOMs, so verify against your exact version. The body read illustrates byte capping; real adapters must also handle content types, stream cleanup, and body-read timeouts per request factory.

### 12.2. Why not use default error messages?

`RestClient` creates default exceptions for 4xx/5xx. If the application inspects only **`getMessage()`**, provider codes, request IDs, and `Retry-After` are lost. Even if catching **`RestClientResponseException`**, you still need to decode the body per provider schema and retain the actual status rather than parsing message text.

### 12.3. Configuring shared `RestClient` status handlers

An adapter covering multiple endpoints of one provider can configure **`defaultStatusHandler`** or a custom **`ResponseErrorHandler`** depending on the request factory/`RestTemplate`. However, any shared status handler must understand the **provider/endpoint contract**. Never configure a global handler that maps every `422` from every upstream into `INVALID_INPUT`.

If an endpoint uses a 2xx error envelope, status handlers do not run; the success-path decoder/adapter must recognize the envelope per schema. That is why error mapping belongs in the **provider adapter**, not solely in HTTP error callbacks.

## 13. Spring `WebClient`: Error Mapping in Reactive Pipelines

`WebClient` does not throw all HTTP error statuses the exact same way as `RestClient`. Use **`onStatus`** or **`exchangeToMono`** to control body reading and emit `IntegrationException`. When you must detect body-level errors inside 2xx, `exchangeToMono` gives control over every response path.

### 13.1. `exchangeToMono` example for a payment provider

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class PaymentWebClientAdapter {
    private final WebClient client;
    private final ObjectMapper json;
    private final PaymentErrorMapper mapper;
    private final Clock clock;

    public PaymentWebClientAdapter(
            WebClient client, ObjectMapper json,
            PaymentErrorMapper mapper, Clock clock) {
        this.client = client;
        this.json = json;
        this.mapper = mapper;
        this.clock = clock;
    }

    public Mono<PaymentResult> charge(
            PaymentCommand command, String token) {
        return client.post()
                .uri("/v1/charges")
                .headers(h -> h.setBearerAuth(token))
                .bodyValue(command)
                .exchangeToMono(response -> {
                    HttpStatusCode status = response.statusCode();
                    if (status.is3xxRedirection()) {
                        return response.releaseBody().then(
                                Mono.error(new IllegalStateException(
                                        "Unexpected payment redirect")));
                    }
                    if (status.isError()) {
                        return response.bodyToMono(byte[].class)
                                .defaultIfEmpty(new byte[0])
                                .flatMap(bytes -> {
                                    if (bytes.length > 64 * 1024) {
                                        return Mono.error(
                                                new IntegrationException(
                                                        mapper.payloadTooLarge(
                                                                status.value()),
                                                        null));
                                    }
                                    PaymentErrorPayload payload = null;
                                    Throwable parseFailure = null;
                                    try {
                                        if (bytes.length > 0) {
                                            payload = json.readValue(
                                                    bytes,
                                                    PaymentErrorPayload.class);
                                        }
                                    } catch (Exception ex) {
                                        parseFailure = ex;
                                    }
                                    Duration retryAfter =
                                            RetryAfterParser.parse(
                                                response.headers()
                                                    .asHttpHeaders()
                                                    .getFirst("Retry-After"),
                                                clock,
                                                Duration.ofMinutes(2))
                                            .orElse(null);
                                    return Mono.error(
                                            new IntegrationException(
                                                mapper.map(
                                                    status.value(),
                                                    payload, retryAfter),
                                                parseFailure));
                                });
                    }
                    return response.bodyToMono(PaymentEnvelope.class)
                            .switchIfEmpty(Mono.error(
                                    new IntegrationException(
                                            mapper.protocolFailure(
                                                    status.value(),
                                                    "Empty payment response"),
                                            null)))
                            .flatMap(envelope -> {
                                if (Boolean.FALSE.equals(
                                        envelope.success())) {
                                    if (envelope.error() == null) {
                                        return Mono.error(
                                                new IntegrationException(
                                                    mapper.protocolFailure(
                                                        status.value(),
                                                        "Missing error object"),
                                                    null));
                                    }
                                    return Mono.error(
                                            new IntegrationException(
                                                mapper.mapBodyError(
                                                    envelope.error(),
                                                    status.value()),
                                                null));
                                }
                                if (!Boolean.TRUE.equals(
                                        envelope.success())
                                        || envelope.data() == null) {
                                    return Mono.error(
                                            new IntegrationException(
                                                mapper.protocolFailure(
                                                    status.value(),
                                                    "Invalid success envelope"),
                                                null));
                                }
                                return Mono.just(envelope.data());
                            });
                })
                .timeout(Duration.ofSeconds(8));
    }
}
~~~

**`PaymentEnvelope`, `PaymentErrorMapper`**, and the DTOs are adapter-defined types. This demonstrates control flow; `bodyToMono(byte[])` is bounded by the configured codec `maxInMemorySize`, and the code adds an explicit 64 KiB check. Never disable codec limits. If provider error bodies exceed policy, never parse unboundedly.

### 13.2. Reactive errors: never map every exception to upstream unavailable

Transport errors surface as different exception types depending on Reactor Netty/JDK connectors and versions. Classify at the adapter boundary:

~~~java
import java.net.UnknownHostException;
import java.util.concurrent.TimeoutException;
import javax.net.ssl.SSLException;
import reactor.core.publisher.Mono;

Mono<PaymentResult> result = adapter.charge(command, token)
        .onErrorMap(UnknownHostException.class,
                ex -> transportFailure("UPSTREAM_DNS_FAILED", ex))
        .onErrorMap(TimeoutException.class,
                ex -> timeoutFailure(ex))
        .onErrorMap(SSLException.class,
                ex -> configurationFailure("UPSTREAM_TLS_FAILED", ex));
~~~

These helpers are illustrative application functions. Reactor Netty may wrap root causes; production classifiers should walk cause chains boundedly and separate **pool acquire timeout, connect timeout, response timeout, read timeout, and cancellation**. Never map every **`WebClientRequestException`** to timeout: DNS, TLS, connection refused, and cancellation carry distinct meanings.

**Cancellation** is usually a caller/job lifecycle signal and must never be turned into `UPSTREAM_UNAVAILABLE` and retried after the caller cancelled. When publisher timeouts fire, distinguish application-imposed timeouts from upstream-reported timeouts.

### 13.3. Cleaning up response bodies

When rejecting a status before decoding the body, release it:

~~~java
return response.releaseBody()
        .then(Mono.error(new IntegrationException(
                mapper.redirectRejected(), null)));
~~~

If `bodyToMono(byte[])` ran, the body was already consumed. If a parser or decoder fails midway, ensure connector cleanup follows API semantics. **Never ignore the body and leave the response dangling** as if the stream were untouched.

### 13.4. Retries must not hide inside global `WebClient` filters

An `ExchangeFilterFunction` retrying every 5xx can accidentally apply to payment POSTs, duplicating side effects. Place retries in **use-case/operation policies** or adapter methods aware of idempotency/replayability, and maintain a retry budget across the entire logical operation. Map errors first, decide retries second.

## 14. Domain/Application Boundary: Provider Errors Must Not Leak Across Layers

An adapter architecture can look like:

~~~mermaid
flowchart TD
    A["Provider HTTP API"] --> B["Provider adapter"]
    B --> C["Decode vendor status/body"]
    C --> D["Map to IntegrationFailure"]
    D --> E["Application use case"]
    E --> F["Domain decision / compensation"]
    E --> G["API boundary / event boundary"]
~~~

### 14.1. The domain needs behavior, not vendor JSON

A use case can write:

~~~java
try {
    inventory.reserve(command);
} catch (IntegrationException ex) {
    if ("INVENTORY_CONFLICT".equals(
            ex.failure().applicationCode())) {
        return CheckoutResult.outOfStock();
    }
    throw ex;
}
~~~

This illustrates a use case. When the domain must react to inventory conflicts, consider a **domain port returning a `Result`/typed error** instead of string checks on exceptions. Crucially, the domain knows only **`INVENTORY_CONFLICT`**, never `STOCK_RESERVED` or JSON paths.

### 14.2. Never turn technical errors into business outcomes

A fallback like:

~~~java
catch (IntegrationException ex) {
    return PaymentResult.declined();
}
~~~

is dangerous if `ex` was actually a DNS timeout, HTTP 503, or JSON parse failure. A payment decline is a business outcome; an **unknown** payment status from a timeout after sending POST may require reconciliation rather than reporting declined.

### 14.3. Public API mapping is a second boundary

If your application exposes a REST API to callers, map internal failures to your own response contract:

| Internal application failure | Possible public HTTP response | Notes |
| --- | --- | --- |
| `INVALID_ADDRESS` | 400/422 | Caller can correct input. |
| `PAYMENT_REJECTED` | 409/422 per API contract | Never expose issuer/provider internals. |
| `INVENTORY_CONFLICT` | 409 | Can return safe resource state. |
| `UPSTREAM_RATE_LIMITED` | 503 or 429 depending on whose quota | Never pretend caller directly exceeded provider's quota. |
| `UPSTREAM_UNAVAILABLE` | 503 | Can include appropriate retry guidance. |
| `UPSTREAM_TIMEOUT` | 504 in gateway-style APIs or 503 per contract | Include trace/correlation ID. |
| `INTEGRATION_CONFIGURATION_ERROR` | 500 | Operational defect in your service; never blame caller. |

This is an **API design choice**, not a mandatory status lookup table. Never mirror upstream statuses verbatim to public callers if doing so reveals topology, provider codes, credential details, or misleads callers into thinking their input caused the error.

### 14.4. RFC 9457 at the public boundary

Your public API can return Problem Details:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/upstream-unavailable",
  "title": "A dependent service is temporarily unavailable",
  "status": 503,
  "detail": "The operation could not be completed at this time",
  "code": "DEPENDENCY_UNAVAILABLE",
  "traceId": "trace-example"
}
~~~

Never expose raw vendor messages, stack traces, internal hostnames, tokens, provider request bodies, or raw provider request IDs without justification. Retain provider request IDs in internal logs for support cross-referencing.

## 15. Retries, Idempotency, and Unknown Business States

Error mapping feeds retry policy; **it must not decide retries from category alone**. The exact same `UPSTREAM_UNAVAILABLE` can stem from a replay-safe GET or a side-effecting POST with an unknown outcome.

### 15.1. Per-operation retry matrix

| Operation | Failure | Initial decision |
| --- | --- | --- |
| GET order | 503/504, connect reset | Bounded retry with backoff if deadline remains. |
| GET inventory | 429 + Retry-After | Wait per quota; retry if budget remains. |
| GET customer | 401 invalid token | Refresh credentials once; retry if token audience matches. |
| GET customer | 403 insufficient scope | Never retry with same credentials; fix permissions. |
| POST reserve | 503 after sending request | Reconcile reservation or use provider-supported idempotency key. |
| POST charge | Timeout/connection reset | Payment state may be `UNKNOWN`; query state before charging again. |
| POST create shipment | 409 duplicate reference | Inspect existing shipment; never retry creation infinitely. |
| PATCH update | 412 ETag mismatch | Re-read resource and resolve version conflict. |
| Any method | Invalid cursor / malformed body | Never retry identical input. |
| Any method | Invalid TLS certificate | Fix trust/config; never retry and never trust-all. |

### 15.2. A timeout does not prove the server skipped side effects

~~~text
Client -> POST /charges
Provider -> records charge
Provider -> 201 response lost on network
Client -> timeout
~~~

The client does not know whether the charge succeeded. Mapping `TIMEOUT` to `PAYMENT_REJECTED` and issuing a new POST can double-charge the customer. You need:

- Provider support for **idempotency keys** with explicitly guaranteed semantics.
- Resending the exact same key for the same logical operation—never generating a new key on retry.
- A status-query endpoint keyed by merchant reference or payment ID.
- Representing **`PENDING`/`UNKNOWN`** states and reconciling when inconclusive.
- Timeout and attempt budgets; never retry forever.

### 15.3. Retry only when the request is replayable

An `InputStream` request body may be readable only once. Even when GET/POST policy permits retrying, the body publisher must be replayable or reconstructed from a durable command. Never retry a partially consumed body stream. For multipart/file uploads, use resumable upload protocols or provider checkpoints.

### 15.4. Refresh tokens only for appropriate authentication failures

An HTTP 401 may indicate an invalid/expired token; refresh only when:

1. The error challenge or provider code indicates an expired/invalid refreshable token.
2. The token provider uses the right client registration, audience, and scope.
3. Refreshes are capped at a small count to prevent loops.
4. The operation can be safely re-sent after refreshing.

**`403 insufficient_scope`** is generally not fixed by refreshing the same permissions. **`401 invalid_client`** may indicate misconfigured client credentials rather than an expired access token. Mapping must distinguish codes.

### 15.5. `Retry-After` must fit within the deadline

If `Retry-After` asks for 120 seconds while only 5 seconds remain in the overall operation deadline, never sleep 120 seconds and blow past the SLA. Return a failure carrying the retry disposition, or defer the job to a scheduler/queue if the business supports it. Never sleep on the Netty event loop; use appropriate schedulers or delayed queues.

## 16. Circuit Breakers, Bulkheads, and Metrics Must Follow Classification

Circuit breakers protect systems from prolonged upstream outages; they are not a catch-all tool for every provider error.

### 16.1. Failures usually counted as dependency failures

| Failure | Count as upstream availability failure? | Reason |
| --- | --- | --- |
| DNS/connect failure | Usually yes | Cannot establish dependency connection. |
| TLS handshake/certificate failure | Usually yes, though track config separately | May be a persistent trust/config bug. |
| Connect/response timeout | Yes | Dependency failed SLA. |
| HTTP 502/503/504 | Usually yes | Gateway/dependency unavailable. |
| HTTP 500 | Depends on provider/policy | May be transient or deterministic bug. |
| HTTP 429 | Usually via rate limiter/quota; breaker policy varies | Dependency is alive yet throttling load. |
| HTTP 400/422 validation | Usually no | Does not reflect availability. |
| HTTP 401/403 | Usually exclude from availability | Separate auth/configuration path. |
| HTTP 404 business resource | No | Absent resource does not mean service down. |
| HTTP 409 business conflict | No | Business state conflict. |
| Invalid JSON/schema | Count separately as contract failure | Dependency violates protocol. |
| Caller cancellation | No | Caller initiated cancel. |

### 16.2. Never open circuits on every `IntegrationException`

If a `CircuitBreaker` records every `IntegrationException` as a failure, a wave of declined payments can trip the payment circuit breaker even while payment infrastructure is completely healthy. Configure **`recordException`/`ignoreException`** by category, upstream, and operation. Likewise, do not ignore all 5xx when provider codes signal a genuine outage.

### 16.3. Bulkheads and rate limiters

A low-quota provider must not starve worker threads or connection pools of all other integrations. Use:

- Per-upstream connection pools and connection limits.
- Bulkheads bounding concurrent calls.
- Rate limiters scoped by API key, tenant, or account.
- Bounded queues with explicit rejection policies.
- Shared retry budgets to prevent retry storms.

HTTP/2 multiplexing does not eliminate quotas or server stream limits. Error mapping should surface **`RATE_LIMITED`** so rate limiters and metrics respond properly instead of misclassifying it as a JSON parse failure.

### 16.4. Metrics to track

~~~text
integration.requests{upstream="payment",operation="charge"}
integration.failures{category="BUSINESS_REJECTED",code="PAYMENT_REJECTED"}
integration.unknown_vendor_codes{upstream="inventory"}
integration.protocol_mismatches{upstream="shipping"}
integration.retries{reason="UPSTREAM_UNAVAILABLE"}
integration.retry_after_seconds
integration.circuit_breaker.state
~~~

These are **metric naming models**, not Spring defaults. Keep labels low-cardinality: upstream, operation template, category, stable application code, and status family. Never put vendor request IDs, unbounded raw vendor codes, customer IDs, error messages, or full URLs into labels.

### 16.5. Structured logs

Include:

~~~json
{
  "event": "upstream_failure",
  "upstream": "payment",
  "operation": "charge",
  "applicationCode": "PAYMENT_REJECTED",
  "category": "BUSINESS_REJECTED",
  "httpStatus": 422,
  "vendorCode": "PAYMENT_DECLINED",
  "providerRequestId": "req-example",
  "retryDisposition": "NEVER",
  "traceId": "trace-example"
}
~~~

Never log raw response bodies, `Authorization`, cookies, payment details, or full error details. **`providerRequestId`** can also be sensitive under organizational policies; enforce appropriate retention and access controls. Sanitize CR/LF/control characters to prevent log injection.

### 16.6. Alerts for provider contract drift

Warning signs:

- Rising unknown vendor codes after a provider release.
- Unexpected rise in HTTP 200 with body-level failures.
- HTTP status disagreeing with body code/status.
- `Content-Type` shifting from `application/problem+json` to HTML.
- Rising error-payload parse failure rates.
- Malformed or consistently capped `Retry-After` headers.
- Missing request ID or correlation headers.

These signal **contract drift** even while the provider returns 2xx/4xx. Alert on rates and upstream versions rather than waiting for 100% request failures.

## 17. Testing Error Mapping with Unit Tests and HTTP Test Servers

A test verifying only that status 422 threw an exception is insufficient. Verify **category, application code, vendor code, actual HTTP status, retry disposition, and safe message**—and confirm unknown codes or new schemas never crash the client.

### 17.1. JUnit 5: known, unknown, and mismatched codes

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class InventoryErrorMapperTest {
    private InventoryErrorMapper mapper() {
        Map<String, VendorMappingRule> rules = Map.of(
                "STOCK_RESERVED",
                new VendorMappingRule(
                        FailureCategory.CONFLICT,
                        "INVENTORY_CONFLICT",
                        RetryDisposition.NEVER,
                        "Item is currently reserved.",
                        Set.of(409)),
                "WAREHOUSE_BUSY",
                new VendorMappingRule(
                        FailureCategory.UPSTREAM_UNAVAILABLE,
                        "INVENTORY_TEMPORARILY_UNAVAILABLE",
                        RetryDisposition.AFTER_BACKOFF_IF_REPLAY_SAFE,
                        "Inventory service is busy.",
                        Set.of(503)));
        return new InventoryErrorMapper(rules);
    }

    @Test
    void mapsKnownVendorCodeWithoutLosingHttpStatus() {
        IntegrationFailure failure = mapper().map(
                409,
                new InventoryErrorPayload(
                        "STOCK_RESERVED", "vendor wording", "req-123"),
                null);
        assertEquals(FailureCategory.CONFLICT, failure.category());
        assertEquals("INVENTORY_CONFLICT", failure.applicationCode());
        assertEquals(409, failure.httpStatus());
        assertEquals("STOCK_RESERVED", failure.vendorCode());
        assertEquals("req-123", failure.providerRequestId());
        assertEquals(RetryDisposition.NEVER,
                failure.retryDisposition());
    }

    @Test
    void unknownCodeFallsBackAndPreservesOriginalCode() {
        IntegrationFailure failure = mapper().map(
                422,
                new InventoryErrorPayload(
                        "NEW_PROVIDER_CODE", "new wording", "req-456"),
                null);
        assertEquals(FailureCategory.UNKNOWN_UPSTREAM,
                failure.category());
        assertEquals("UPSTREAM_UNKNOWN_ERROR",
                failure.applicationCode());
        assertEquals("NEW_PROVIDER_CODE", failure.vendorCode());
        assertEquals(422, failure.httpStatus());
    }

    @Test
    void knownCodeOnWrongStatusIsProtocolMismatch() {
        IntegrationFailure failure = mapper().map(
                503,
                new InventoryErrorPayload(
                        "STOCK_RESERVED", "reserved", "req-789"),
                null);
        assertEquals(FailureCategory.PROTOCOL_ERROR,
                failure.category());
        assertEquals("UPSTREAM_ERROR_CONTRACT_MISMATCH",
                failure.applicationCode());
        assertEquals(503, failure.httpStatus());
        assertEquals("STOCK_RESERVED", failure.vendorCode());
    }
}
~~~

### 17.2. Testing `Retry-After` deltas, dates, and malformed values

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class RetryAfterParserTest {
    private final Clock clock = Clock.fixed(
            Instant.parse("2026-12-11T04:00:00Z"),
            ZoneOffset.UTC);

    @Test
    void parsesAndCapsDeltaSeconds() {
        assertEquals(Duration.ofSeconds(8),
                RetryAfterParser.parse(
                        "8", clock, Duration.ofMinutes(1))
                        .orElseThrow());
        assertEquals(Duration.ofSeconds(60),
                RetryAfterParser.parse(
                        "600", clock, Duration.ofSeconds(60))
                        .orElseThrow());
    }

    @Test
    void parsesHttpDateAndRejectsInvalidValue() {
        assertEquals(Duration.ofSeconds(10),
                RetryAfterParser.parse(
                        "Fri, 11 Dec 2026 04:00:10 GMT",
                        clock, Duration.ofMinutes(1))
                        .orElseThrow());
        assertTrue(RetryAfterParser.parse(
                "tomorrow", clock, Duration.ofMinutes(1)).isEmpty());
    }
}
~~~

The test uses **`Clock.fixed`** to remain independent of wall-clock execution time. Production parsers should also test time-zone/date parsing, past dates, overflows, and maximum clamping.

### 17.3. `MockWebServer`: testing HTTP status and vendor body

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class InventoryErrorHttpTest {
    @Test
    void mapsProviderErrorReceivedOverHttp() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(409)
                    .setHeader("Content-Type", "application/json")
                    .setBody("{\"code\":\"STOCK_RESERVED\","
                            + "\"message\":\"reserved\","
                            + "\"requestId\":\"req-123\"}"));

            HttpClient client = HttpClient.newBuilder().build();
            HttpRequest request = HttpRequest.newBuilder(
                            server.url("/reserve").uri())
                    .header("Authorization", "Bearer synthetic-token")
                    .POST(HttpRequest.BodyPublishers.noBody())
                    .build();
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            assertEquals(409, response.statusCode());
            InventoryErrorPayload payload = new ObjectMapper()
                    .readValue(response.body(),
                            InventoryErrorPayload.class);
            Map<String, VendorMappingRule> rules = Map.of(
                    "STOCK_RESERVED",
                    new VendorMappingRule(
                            FailureCategory.CONFLICT,
                            "INVENTORY_CONFLICT",
                            RetryDisposition.NEVER,
                            "Item is currently reserved.",
                            Set.of(409)));
            IntegrationFailure failure =
                    new InventoryErrorMapper(rules).map(
                            response.statusCode(), payload, null);

            assertEquals("INVENTORY_CONFLICT",
                    failure.applicationCode());
            assertEquals(409, failure.httpStatus());
            RecordedRequest recorded =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("Bearer synthetic-token",
                    recorded.getHeader("Authorization"));
        } finally {
            server.shutdown();
        }
    }
}
~~~

This uses **`BodyHandlers.ofString()`** with a small test-authored body. It is not a pattern for unbounded error-body reading in production. The test verifies wire HTTP 409 and vendor-code mapping; additional tests must cover malformed/oversized bodies, headers, and cleanup.

### 17.4. Testing 200 body-level failures vs. 409

Fixture:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":{"code":"ADDRESS_INVALID"}}
~~~

Assert the adapter does not return a success DTO, constructs an application failure per the **body-level error contract**, preserves **`actual HTTP status=200`** in diagnostic metadata, and does not blindly treat every 200 response containing an optional `error` field as a failure.

### 17.5. Testing schema evolution and unknown codes

Create new-version fixtures with unknown fields, changed message languages, or new provider error codes. The client should:

- Skip unknown fields if the contract permits.
- Never crash simply because of a new vendor code.
- Emit the unknown-code metric.
- Never retry new codes whose semantics are unknown.
- Preserve actual status and a safe fallback.

### 17.6. Testing for zero data leakage

Assert that logs, traces, and API errors never contain Authorization Bearer tokens, API keys, passwords, payment details, full customer addresses, raw response bodies, stack traces, or unsanitized untrusted messages with CR/LF. Use **synthetic values** and log-capturing tests; never paste production payloads into fixtures.

## 18. Managing Contract Versions and Per-Provider Mapping Tables

Code mapping is part of the **provider contract**. Across API versions, semantics can change even when code names remain identical; conversely, providers sometimes reuse a code name with a new meaning in a newer version.

### 18.1. Scope by provider, API version, and operation

Never maintain a single global `Map`:

~~~text
ERROR_CODE -> APPLICATION_ERROR
~~~

because **`INVALID_STATE`** in payment can mean something entirely different from inventory. Key mappings by:

~~~text
provider = payment-provider
apiVersion = v2
operation = createCharge
vendorCode = PAYMENT_DECLINED
expectedHttpStatus = 422
~~~

Not every provider requires per-operation mappings; add that dimension only when contracts assign operation-specific semantics. Avoid building an overly complex registry if tables actually vary only by provider and version.

### 18.2. Versioned adapters

An example package structure:

~~~text
integration/
  inventory/
    v1/
      InventoryV1Client
      InventoryV1ErrorDecoder
      InventoryV1ErrorMappings
    v2/
      InventoryV2Client
      InventoryV2ErrorDecoder
      InventoryV2ErrorMappings
  payment/
    v1/
      PaymentV1ErrorDecoder
      PaymentV1ErrorMappings
application/
  IntegrationFailure
  FailureCategory
  RetryDisposition
~~~

This illustrates package layout. Application models stay stable while provider adapters evolve independently. You do not need versioned packages if a provider does not version schemas, yet always document which contract each mapping belongs to.

### 18.3. Never silently redefine an application code

If **`PAYMENT_REJECTED`** previously meant issuer decline, yet a new provider version uses that vendor code for pending risk review, do not map it to the exact same decline action unreviewed. Introduce an application code such as **`PAYMENT_REVIEW_REQUIRED`** or **`PAYMENT_STATUS_UNKNOWN`**. Stable codes are not immutable regardless of semantics; they must be version- and change-controlled.

### 18.4. Mapping tables as executable documentation

For every supported vendor code, document:

| Field | Question |
| --- | --- |
| **Vendor code** | Exact string, case sensitivity? |
| **HTTP statuses** | Which statuses may accompany the code? |
| **Operation** | Which endpoint/operation emits the code? |
| **Meaning** | What does the provider officially define it as? |
| **Application code/category** | How does our internal system interpret it? |
| **Retry disposition** | Never, refresh, backoff, or reconcile? |
| **Side effects** | Could the request have mutated state? |
| **User-safe message** | What can safely be displayed? |
| **Support context** | Which request ID/reference aids lookup? |
| **Contract version** | Which API/schema version does this mapping target? |

Reviewed and tested mapping tables prevent scattered conditional branches across services.

### 18.5. Dynamic mapping configuration carries risk

External configuration can adjust mappings without deployments, yet:

- Permit mapping only to **allowlisted application codes, categories, and retry dispositions**.
- Never let configuration turn arbitrary codes into retryable.
- Version, audit, and peer-review changes.
- Validate expected HTTP statuses and provider/operation scopes.
- Support rapid rollback if a mapping causes business defects.
- Never load unverified mappings from provider responses.

In particular, **retry policies are a critical control plane**: a single bad config can unleash retry storms or duplicate charges. Dynamic mappings require security and change governance.

### 18.6. Provider schema changes need contract tests

Keep fixtures small and free of production PII:

~~~text
fixtures/
  inventory/
    v1/
      stock-reserved-409.json
      warehouse-busy-503.json
      unknown-code-422.json
  payment/
    v2/
      payment-declined-422.json
      invalid-token-401.json
      malformed-error.json
~~~

Filenames are illustrative. Contract tests confirm decoders and mapping tables interpret fixtures accurately; when a provider ships a new version, add fixtures before releasing the updated adapter.

## 19. Common Integration Scenarios

### 19.1. Inventory 409 is a business conflict, not a dependency outage

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{"code":"STOCK_RESERVED","requestId":"inv-123"}
~~~

Map to **`INVENTORY_CONFLICT`**, category **`CONFLICT`**, retry disposition **`NEVER`**. The use case can tell the user "Item is currently reserved" or refresh availability. Circuit breakers should not count this business error as an unavailable provider.

### 19.2. Payment 422 does not mean all request input was invalid

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"...","title":"Payment declined","status":422,
 "code":"PAYMENT_DECLINED","reason":"issuer_rejected"}
~~~

Map to **`PAYMENT_REJECTED`** if the contract confirms payment decline. Do not show raw issuer details to end users unless permitted by policy; suggest trying another payment method. Never auto-retry the identical charge payload.

### 19.3. Payment timeout after POST has `UNKNOWN` status

~~~text
POST /charges sent
Connection reset before response
~~~

No HTTP status arrived. Map **`TIMEOUT`/`TRANSPORT_FAILURE`** with application code **`PAYMENT_RESULT_UNKNOWN`**, disposition **`RECONCILE_BEFORE_RETRY`**. Query the provider by idempotency key or merchant reference; never send a new charge with a fresh key.

### 19.4. 401 expired token vs. 403 insufficient scope

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
~~~

Map **`UPSTREAM_CREDENTIAL_INVALID`** and attempt a single token refresh via the token provider. By contrast:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"code":"INSUFFICIENT_SCOPE"}
~~~

maps to **`UPSTREAM_ACCESS_DENIED`**, usually requiring a registration, role, or scope change. Refreshing the same credentials will not fix it.

### 19.5. 429 quota across multiple workers

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json

{"code":"ACCOUNT_QUOTA_EXCEEDED"}
~~~

Never let every worker sleep 30 seconds and wake up simultaneously to create a new burst. Shared rate limiters/quota coordinators, jitter, and retry budgets prevent synchronized retry waves. When quotas belong to a shared API key or account, per-thread limiters are insufficient.

### 19.6. 503 maintenance with mismatched body status code

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 60

{"status":422,"code":"INVALID_INPUT"}
~~~

Actual HTTP status is `503` while the body claims `422`. The adapter should mark **`UPSTREAM_ERROR_CONTRACT_MISMATCH`**, retain both values in diagnostics, and avoid mapping to validation or returning `400` to callers. Inspect provider/gateway versions and alert on contract drift.

### 19.7. API returning 200 with a business error envelope

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":{"code":"ADDRESS_INVALID"}}
~~~

If the formal contract defines this envelope, map **`INVALID_ADDRESS`** with **`httpStatus=200`** and record the body-level error source. If the API defines no such rule, treat it as a malformed success payload rather than guessing from the `error` field name.

### 19.8. Gateway returning HTML 502

~~~http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>proxy upstream connection failed</body></html>
~~~

Never try deserializing into a provider JSON error. Map **`UPSTREAM_UNAVAILABLE`** or **`GATEWAY_FAILURE`**, keep status `502` and media type, and never expose HTML proxy internals. This indicates the gateway could not reach origin; ensure proxy-layer observability.

### 19.9. Provider adds a new vendor code

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{"code":"PAYMENT_REVIEW_PENDING","requestId":"pay-789"}
~~~

If unknown, map **`UPSTREAM_UNKNOWN_ERROR`** (or an appropriate fallback category), default retry to **`NEVER`/`MANUAL`**, emit unknown-code metrics, and alert support. Once semantics are verified, add explicit mappings/versions. Never infer that "pending" means retrying the charge.

### 19.10. Provider returns an oversized error body

A failing gateway might emit a multi-megabyte HTML stack trace. The client must halt reading at the **error body byte limit**, close the stream, keep the HTTP status, and report payload-too-large/protocol error. Never copy the entire payload into `IntegrationException` or logs for debugging.

## 20. Error-Mapping Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| **One enum holding all vendor codes** in the domain | Domain couples to providers and schema versions. | Provider adapters map into an application taxonomy. |
| **One `UNKNOWN_ERROR` for all failures** | Loses distinction among auth, conflict, rate limit, timeout. | Taxonomy with clear categories and application codes. |
| **Mapping by HTTP status alone** | Cannot tell `STOCK_RESERVED` apart from other 409 codes. | Combine status and provider code per contract. |
| **Trusting vendor code while ignoring status** | 503 can be misclassified as a business rejection. | Retain actual status and verify compatibility. |
| **Keying off message text** | Language/wording shifts break mapping. | Use machine-readable codes and versions. |
| **Mapping every 422 to caller validation** | Upstream integration bugs get blamed on callers. | Map only when code and contract confirm. |
| **Marking every 5xx retryable** | Retry storms or duplicate side effects. | Retry based on operation, code, idempotency, and budget. |
| **Mapping timeouts to business declines** | Payment/order may already have succeeded. | `UNKNOWN` state + reconciliation. |
| **Retrying POST merely on status 503** | Duplicate charges or reservations. | Idempotency keys and provider status queries. |
| **Retrying every 401 infinitely** | Credential refresh loops. | Bounded refresh with verified audience and scope. |
| **Refreshing tokens on `403 insufficient_scope`** | Cannot fix missing permissions and adds load. | Classify as authorization/configuration failure. |
| **Ignoring `Retry-After`** | Exhausts quotas or causes synchronized retries. | Parse, clamp, enforce deadlines, and use shared limiters. |
| **Sleeping `Retry-After` past the deadline** | Requests/jobs breach SLAs. | Cap by remaining budget or defer job. |
| **Parsing every body as JSON** | HTML proxy pages crash decoders and lose status. | Pick decoder by `Content-Type`. |
| **Reading error bodies unboundedly** | Heap exhaustion / DoS. | Enforce byte and decompression caps. |
| **Letting parse errors erase HTTP status** | Cannot distinguish 503 from malformed payloads. | Preserve status and parse failure separately. |
| **Concatenating headers improperly** | Mis-parses `Link`/`Set-Cookie`/error metadata. | Use proper HTTP headers APIs and parsers. |
| **Serializing entire vendor payloads into errors** | PII, tokens, and stack traces propagate. | Retain only sanitized allowlisted fields. |
| **Exposing raw vendor messages on public APIs** | Leaks internals/PII and creates unstable contracts. | Safe application messages + trace IDs. |
| **Dropping original vendor codes** | Support cannot correlate with provider logs. | Keep bounded internal diagnostic metadata. |
| **Logging Authorization and raw bodies to debug** | Exposes credentials and customer data. | Redaction, synthetic fixtures, and access controls. |
| **Defaulting unknown codes to retry** | New codes may be terminal business rejections. | Conservative fallback, alerts, and review. |
| **Defaulting unknown codes to success** | Lost transactions and masked failures. | Unknown upstream/protocol failure. |
| **Sharing one global mapper across all providers** | Identical code names carry differing semantics. | Scope by provider, version, and operation. |
| **Un-audited dynamic mapping edits** | One edit can enable infinite retries. | Versioned, peer-reviewed, validated mappings. |
| **Circuit breaker counting all exceptions as failures** | Business declines falsely trip the breaker. | Selectively count availability/technical failures. |
| **Catching `Exception` and returning null/empty** | Callers cannot detect partial/failed outcomes. | Typed failures and explicit statuses. |
| **Forwarding upstream HTTP statuses verbatim to callers** | Leaks provider topology and blurs API ownership. | Map at the public boundary per contract. |
| **Treating HTTP 200 as always business success** | Body-level error envelopes go unnoticed. | Parse envelopes only when specified by contract. |
| **Treating any 200 with an `error` field as failure** | Misinterprets warning/partial-result schemas. | Follow the specific schema/version. |
| **Letting every `IntegrationException` trip circuit breakers** | 409/422 business errors mark dependency down. | Category-aware breaker policy. |
| **Using vendor request IDs as metric labels** | Cardinality explosion. | Log field with retention; keep metrics low-cardinality. |
| **Using vendor codes as public API codes** | Public contract couples to providers. | Stable application error codes. |

### 20.1. How to review a suspicious mapping

For every mapping entry, ask:

1. Do provider docs or fixtures confirm this code and status?
2. Does this code apply only to this operation/version?
3. What behavior does the caller/application require?
4. Could side effects have happened before the error response arrived?
5. Does the retry disposition fit the method, idempotency, and deadline?
6. Are actual status, vendor code, and request ID retained for diagnostics?
7. Is the safe message fit for users/callers?
8. How will unknown codes or new schemas fall back?

When semantics are unknown, a conservative mapping—**`UNKNOWN`/`PROTOCOL_ERROR` + no automatic retry**—is almost always safer than guessing.

## 21. Implementation Checklist and Self-Check Questions

### 21.1. Production checklist

1. **Define an application error taxonomy** independent of vendor naming.
2. **Separate transport, HTTP protocol, provider contract, and domain failures.**
3. **Preserve actual HTTP status** even when the body declares a conflicting status.
4. **Build separate DTOs/decoders per provider and schema version** where shapes differ.
5. **Inspect `Content-Type` before parsing**; never parse HTML/text as JSON by default.
6. **Bound error body bytes, decompressed bytes, nesting depth, and field lengths.**
7. **Prefer machine-readable vendor codes**, never message text as mapping keys.
8. **Scope mappings by provider/version/operation and expected HTTP statuses.**
9. **Retain sanitized unknown vendor codes** and emit telemetry.
10. **Default to conservative fallbacks**; never auto-retry unknown codes.
11. **Distinguish non-2xx HTTP errors from 2xx business error envelopes** per contract.
12. **Validate status/body consistency** and detect contract mismatches.
13. **Maintain stable application codes, categories, retry dispositions, and safe messages.**
14. **Keep vendor codes, request IDs, and causes** in access-controlled diagnostic context.
15. **Never expose raw bodies, tokens, PII, or stack traces in public errors.**
16. **Parse `Retry-After`** for delta-seconds/HTTP-date, clamp, and check remaining deadlines.
17. **Retry based on method, replayable bodies, idempotency, provider contract, and attempt budgets.**
18. **Limit 401 token refreshes**, distinguishing invalid tokens from invalid clients and insufficient scopes.
19. **Reconcile side effects** when POSTs time out or lose responses; never turn `UNKNOWN` into decline.
20. **Count only technical availability failures** toward circuit breakers per policy.
21. **Apply rate limiters and bulkheads** per upstream/account quota.
22. **Map public API errors at a dedicated boundary**, never echoing vendor statuses/codes blindly.
23. **Maintain contract fixtures** for known, unknown, malformed, and newly added provider codes.
24. **Unit-test mapping tables**, including status mismatches and retry dispositions.
25. **Run HTTP integration tests** with MockWebServer/WireMock using real headers, statuses, and bodies.
26. **Test HTTP 2xx body-level errors** and HTML login/proxy responses.
27. **Test oversized/malformed bodies**, ensuring original status survives and streams clean up.
28. **Test log redaction** for tokens, PII, raw messages, and provider IDs.
29. **Monitor unknown codes, schema drift, status mismatches, and parse failures.**
30. **Version and review mapping changes** as part of API contract releases.

### 21.2. Error-mapping decision tree

~~~mermaid
flowchart TD
    A["HTTP client operation"] --> B{"HTTP response received?"}
    B -->|No| C["Classify transport / timeout / cancellation"]
    B -->|Yes| D{"3xx redirect?"}
    D -->|Yes| E["Apply redirect policy; do not map business error"]
    D -->|No| F["Read actual status + Content-Type"]
    F --> G{"Contract defines 2xx error envelope?"}
    G -->|Yes| H["Inspect envelope success/error"]
    G -->|No| I{"HTTP status is error?"}
    H --> J["Decode provider code"]
    I -->|No| K["Decode success schema"]
    I -->|Yes| J
    J --> L{"Known code and compatible status?"}
    L -->|Yes| M["Map stable application failure"]
    L -->|No| N["Unknown/protocol fallback + diagnostics"]
    M --> O["Apply retry/idempotency policy"]
    N --> O
    C --> O
    E --> O
    K --> P["Return domain result"]
    O --> Q["Caller/use case handles outcome"]
~~~

### 21.3. Self-check questions

1. Why should a DNS failure never be recorded as HTTP 500?
2. How do HTTP 422 and vendor code `PAYMENT_DECLINED` complement each other?
3. When actual HTTP status is 503 yet body `status=422`, which value must be preserved and why?
4. Why should vendor message text never serve as a mapping key?
5. When should an unknown vendor code map to `UNKNOWN_UPSTREAM` instead of retrying?
6. How does an error category differ from an application error code?
7. Why does retry disposition need richer states than a `retryable` boolean?
8. Does a payment POST timeout prove the payment did not execute?
9. Who must support idempotency keys, and how must keys behave across retries?
10. How does `401 invalid_token` differ from `403 insufficient_scope`?
11. What formats can `Retry-After` take, and why clamp it against deadlines?
12. Why must error bodies have byte limits and `Content-Type` checks?
13. If JSON error parsing fails, how do you preserve the original HTTP status?
14. When may an HTTP 200 response body be treated as a business failure?
15. Why is a single global mapper across all vendors error-prone?
16. When a provider adds a new code, how should older clients handle and alert on it?
17. Why should circuit breakers exclude 409/422 business errors from dependency unavailability?
18. Which data must never appear in public error messages or metric labels?
19. How do RestClient `onStatus` and WebClient `exchangeToMono` differ in handling error bodies?
20. How do you test that an unknown code is never mis-mapped to success?
21. Why must HTML gateway error bodies never be deserialized as vendor JSON?
22. Is a status handler sufficient to handle 2xx error envelopes?
23. When must you reconcile before retrying?
24. Should a public API mirror upstream HTTP statuses verbatim or follow its own error contract?
25. Which metadata should each mapping rule store for review and version control?

**Conclusion:** **Provider error codes are input signals, not your application's error model.** A reliable HTTP client keeps transport outcomes, actual HTTP statuses, provider error codes, and domain meanings distinct, translating them via versioned adapter contracts into **stable application categories and codes**. Retries must be governed by idempotency, replayability, credential flows, `Retry-After`, and deadlines—not 4xx/5xx status alone. When providers alter schemas or emit unrecognized codes, fall back safely, keep sanitized metadata, and emit telemetry. Public APIs expose only information belonging to the application's contract; provider specifics stay inside controlled diagnostic context.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status codes, methods, `Retry-After`, and HTTP response semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — `application/problem+json` and error representations.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — caching semantics around response metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — invalid tokens, `Authorization`, and token disclosure.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — `429 Too Many Requests`.
- [OWASP — Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — error handling and preventing sensitive information disclosure.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — log redaction, sanitization, and security events.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — sending requests and handling responses.
- [Java SE 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html) — status, headers, body, and response URI.
- [Java SE 21 — HttpHeaders](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpHeaders.html) — reading HTTP response headers.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient`, status handlers, and request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — `onStatus`, `exchangeToMono`, and reactive error handling.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — response timeouts, connection behavior, and transport errors.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/) — error operators, cancellation, retries, and backpressure.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — JSON deserialization and schema evolution.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — testing HTTP status/headers/bodies and provider error mapping.
