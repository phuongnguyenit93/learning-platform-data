# Masking, Tokenization, and Protecting Data in Logs

When deploying applications on Alibaba Cloud, logs help trace requests, diagnose errors, investigate unauthorized access, and optimize operations. However, logs can also become an **unintended copy of sensitive data**. A debug statement like `log.info("request={}", request)` can push passwords, access tokens, phone numbers, shipping addresses, or AccessKey Secrets into files on ECS, ACK pod stdout, Simple Log Service (SLS), monitoring systems, and long-term archives.

This lesson belongs to the **Data and Secrets Protection** chapter of the `CLOUD_PROVIDERS_ALIBABA` module. In the context of a Spring Boot platform running on ECS/ACK using ApsaraDB RDS, Object Storage Service (OSS), RAM, Key Management Service (KMS), and Simple Log Service, the goal is retaining sufficient operational telemetry while minimizing the ability to infer personal information or hijack access from logs.

Three techniques to distinguish are **masking** (partially or fully obscuring values), **tokenization** (replacing real values with managed tokens), and **omitting sensitive data at the source**. Encryption and hashing also help protect data, but have distinct properties and risks.

## Learning Objectives

After completing this lesson, learners can:

1. Classify data that may appear in logs: operational data, PII, financial data, tokens, and secrets.
2. Choose among non-collection, redaction, masking, tokenization, keyed hashing, and encryption based on tracing needs.
3. Design secure logging pipelines from Java/Spring Boot on ECS/ACK through LoongCollector, SLS, and observability tools.
4. Apply **allowlist**-based logging rules, avoid logging raw requests/responses, and limit sensitive data in exceptions.
5. Configure supplemental masking using SLS ingest processors, evaluate failure gaps when processors break, and restrict Logstore access.
6. Build tests proving secrets and PII do not appear in designated storage or export destinations.

## 1. Why Is Log Data an Asset Requiring Protection?

Consider an API `POST /orders` receiving buyer info, shipping address, and payment details. A developer logs the entire request to debug an issue:

~~~java
// ANTI-PATTERN: never use in production.
log.debug("createOrder request={}", request);
~~~

Suppose `request.toString()` prints customer info and secret strings. Once logged:

~~~mermaid
flowchart LR
    A[Spring Boot<br/>request / exception] --> B[stdout or file<br/>ECS / ACK]
    B --> C[LoongCollector<br/>log collection]
    C --> D[SLS Logstore]
    D --> E[Queries / Dashboards]
    D --> F[Exports / SIEM / OSS]
    B --> G[Support systems<br/>or file copies]
~~~

Sensitive data can persist across multiple layers: app memory, container files, ECS disks, log collectors, Logstores, exports, and analytics services. **Masking only in query UIs does not remove raw data already stored**, and deleting a row from a dashboard does not delete every copy.

Typical risks:

- **Access hijacking:** `Authorization: Bearer ...`, session cookies, refresh tokens, AccessKey Secrets, JWT signing keys, or connection strings with passwords.
- **Personal data exposure:** names, phone numbers, emails, addresses, identity documents, account identifiers.
- **Financial data exposure:** full card numbers, bank accounts, invoices, transactions; may trigger compliance control obligations under applicable standards.
- **Re-identification:** even without names, combining IP addresses, timestamps, order IDs, URLs, and device attributes can identify an individual.
- **Expanded blast radius:** log platforms aggregate data across many apps and are typically readable by more people than core business databases.

**Core principle:** logs are operational telemetry, not duplicates of business payloads. Decide **which investigative questions must be answered** before choosing which fields and detail levels enter logs.

## 2. Classifying Data and Defining a Log Data Policy

No single masking rule fits every field. Classify by sensitivity, query needs, and applicable retention rules.

| Data | Examples | Recommended Policy |
|---|---|---|
| **Authentication secrets** | Passwords, API keys, AccessKey Secrets, `Authorization`, session cookies, OTPs, private keys, refresh tokens | **Never log** values; omit the field or log a flag like `credential_type=oauth`. If exposed, trigger incident response and rotation. |
| **Sensitive payment info** | Full card numbers, CVV/CVC, payment authentication data | Exclude from logs; log only transaction IDs or payment-processor-issued tokens when permitted. |
| **Direct PII** | Emails, phone numbers, shipping addresses, ID numbers | Omit unless strictly needed; if required for support, use assessed masking or controlled tokens. |
| **Business identifiers** | Customer ID, order ID, payment ID | Consider surrogate IDs, correlatable tokens, or HMACs matched to investigation needs. Never assume internal IDs are public data. |
| **Potentially sensitive technical data** | IPs, URLs/query strings, SQL bind parameters, stack traces, custom headers | Log only approved fields; strip query secrets, sanitize exceptions, and truncate/normalize identifiers. |
| **Low-sensitivity operational data** | Service name, HTTP method, route template, status code, latency, normalized error code, trace ID | Usually helpful and safe under policy; still govern access, retention, and integrity. |

Example policy specification for `order-service`:

~~~yaml
logging_policy:
  allow:
    - service.name
    - environment
    - event_name
    - request_id
    - trace_id
    - http.method
    - http.route
    - http.status_code
    - duration_ms
    - business_error_code
    - order_token
  deny:
    - authorization
    - cookie
    - set-cookie
    - password
    - otp
    - access_key_secret
    - payment_card_number
    - payment_card_cvv
    - raw_request_body
    - raw_response_body
  max_field_length: 128
  unknown_fields: drop
~~~

This is a **policy design template**, not a native config file automatically understood by SLS or Logback. Engineering teams must implement rules in app/processors and test them.

Add **retention** rules per log category. For instance, short-lived app logs can use a separate Logstore from longer-retained audit logs. Define owners, storage purpose, retention periods, query rights, and policy-driven deletion. Never set infinite retention merely because upfront costs look low.

## 3. Masking, Redaction, Tokenization, Hashing, and Encryption

### 3.1. Comparing Technical Properties

| Technique | Transformation | Recover Original Data? | Search / Correlation | Risks to Note |
|---|---|---|---|---|
| **Non-collection** | Sensitive field never written to logs. | No, not from logs. | Via other valid metadata. | Loss of some detail if allowlist is too narrow. |
| **Redaction** | Remove field or replace with `[REDACTED]`. | No, not from logs. | Cannot distinguish redacted values. | Rules missing unfamiliar fields or nested payloads. |
| **Partial masking** | Retain part of value, e.g., `*******1234`. | Usually cannot recover exact original, yet can be **guessed**. | Can aid manual cross-checks. | Trailing digits/prefixes, patterns, and metadata raise re-identification risk. |
| **Tokenization** | Replace data with opaque token; real data lives in a secure mapping vault. | **Yes**, if caller is authorized to detokenize. | Correlates events via stable tokens. | Mapping vault security, detokenize permissions, tenant scope, token lifecycle. |
| **Unkeyed hash** | SHA-256 or similar one-way digest. | Not algorithmically, though small-domain inputs can be guessed/brute-forced. | Same input gives same hash. | Emails/phone numbers are easily dictionary-attacked. |
| **Keyed HMAC** | Computes digest using a secret key held by a trusted party. | Not directly reversible. | Stable within same key and normalization. | Key leak breaks protection; stable digests remain linkable identifiers needing governance. |
| **Encryption** | Encrypts using suitable key and algorithm. | Yes, when granted decryption permission. | Does not natively support value search. | Key management, permissions, and risk of logging ciphertext alongside keys. |
| **Encoding** | Base64, URL encoding... changes representation. | **Immediately**, with no key. | Provides zero security. | Easily mistaken for masking/encryption. |

**Key reminders:**

- Full redaction is generally best for credentials. Never keep the last 4 characters of an **AccessKey Secret**, private key, or bearer token merely for "easier debugging".
- Phone masking is appropriate only when retained digits are genuinely needed and correlation risks are evaluated. `*******1234` remains PII-derived data.
- Tokenization does not mean absolute anonymity. Tokens still link activities of the same subject and **mapping vaults are reversible**.
- Plain SHA-256 of phone numbers or emails does not preserve secrecy: input spaces can be exhaustively hashed. When correlation without reversal is required, use **HMAC-SHA-256 with a secret key** and restrict access to that key.
- Base64/URL encoding is not a security control; disk encryption at rest also **does not replace** excluding secrets from log records.

### 3.2. Example Transformations for One Transaction

Business data received from client (dummy data):

~~~json
{
  "orderId": "ORD-2026-000184",
  "customerEmail": "lan.nguyen@example.test",
  "phone": "0900001234",
  "accessToken": "<FAKE_BEARER_TOKEN>",
  "amount": 1250000
}
~~~

A properly designed log event could look like:

~~~json
{
  "event": "ORDER_CREATED",
  "service": "order-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "order_token": "tok_7Q9JmY3CLrA4",
  "phone_masked": "******1234",
  "amount_band": "1000000-1999999",
  "result": "SUCCESS",
  "duration_ms": 84
}
~~~

- `order_token` is an **illustrative token** managed by a token service—never create it by Base64-encoding `orderId`.
- `phone_masked` keeps trailing digits only for a hypothetical support need; if unnecessary, drop completely.
- `amount_band` supports bucketed analytics when exact totals are unnecessary for monitoring.
- `accessToken` is **dropped**. Never store real values, prefixes, suffixes, or hashes of session tokens.
- `trace_id` links logs to OpenTelemetry/ARMS traces, while still requiring query access controls and propagation governance.

## 4. Multi-Layer Protection Architecture on Alibaba Cloud

~~~mermaid
flowchart LR
  subgraph App["Spring Boot App on ECS / ACK"]
    A[HTTP request and business logic]
    B[Allowlist structured logging<br/>redact / tokenize before logging]
    A --> B
  end
  B --> C[Filtered stdout / files]
  C --> D[LoongCollector<br/>supplemental masking]
  D --> E[SLS ingest processor<br/>SPL / mask / drop]
  E --> F[(SLS Logstore<br/>RAM + encryption + retention)]
  F --> G[Queries, alerts, dashboards]
  F --> H[Controlled exports]
  K[KMS / secret admin<br/>keys and credentials] -. authorization .-> B
  I[Audit / incident response] -. inspect .-> F
~~~

Select protection layers based on **when data could be exposed**:

1. **At the source:** avoid logging sensitive fields altogether; use allowlisted log DTOs/events and replace business IDs with tokens. This is the primary layer because it blocks sensitive data before stdout/files/containers ever receive it.
2. **During collection:** LoongCollector offers client-side processing/masking plugins; useful for legacy apps that cannot yet be modified. However, if raw ECS files already hold secrets, protect or purge those files too.
3. **Before writing to Logstore:** SLS **ingest processors** transform logs received from LoongCollector/Logtail, SDKs, or web tracking prior to Logstore storage. This reduces service-side risk, though **raw data has already been transmitted to SLS** for processing.
4. **Post-storage:** SLS data transformation can write masked logs to a destination Logstore, yet **the source Logstore may still retain raw data**. Never rely on this as the sole defense if sensitive data must never hit disk.
5. **At query/export:** enforce RAM least privilege, Logstore access scoping, auditing, HTTPS, encryption at rest, and proper retention. Exporting to OSS or third-party SIEMs requires re-evaluating target permissions and retention.

Alibaba Cloud documentation on processing stages confirms that **collection/ingest** masking fits when sensitive data must never be written unmasked into a Logstore; **data transformation/consumer** masking runs after data has entered storage.

### 4.1. Designing Investigable Logs While Minimizing Data

For `POST /payments/{paymentId}`, log records should contain:

~~~text
time=2026-11-29T06:00:00Z
service=payment-service
event=PAYMENT_DECLINED
http.method=POST
http.route=/payments/{paymentId}
http.status_code=402
business_error_code=PAYMENT_REJECTED
request_id=req_7fd2e9
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
payment_token=tok_Ptx9f3
duration_ms=37
~~~

Never log `Authorization`, `Cookie`, card numbers, request bodies, full paths like `/payments/real-customer-id?token=...`, or partner error messages that could echo payment payloads. Logging **route templates** enables per-API troubleshooting without turning URLs into leak vectors.

**Watch secondary emission paths:** application exceptions, NGINX/Ingress access logs, SQL loggers, Hibernate parameter bindings, HTTP client wire logs, OpenTelemetry span attributes, baggage, and APM tools can all capture sensitive values. Filtering one `Logger` in code does not prove the entire telemetry pipeline is safe.

## 5. Safe Logging in Java/Spring Boot

### 5.1. Common Mistakes

~~~java
// ANTI-PATTERN: contains raw data supplied by clients or external systems.
log.info("request body={}", requestBody);
log.debug("Authorization={}", authorizationHeader);
log.error("payment failed, request=" + paymentRequest, exception);
log.debug("SQL params: {}", sensitiveParams);
~~~

Common mistakes include calling `toString()` on full DTOs, logging all HTTP headers, enabling HTTP wire logging in production, logging URLs with secret query strings, logging unchecked `exception.getMessage()`, and auto-logging ORM bind parameters.

### 5.2. Explicit Allowlisted Records and Masking

Java 17 example with SLF4J illustrating a helper class allowing only vetted fields:

~~~java
package com.example.shop.logging;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import java.util.regex.Pattern;

public final class SafeOrderAudit {
    private static final Logger LOG =
            LoggerFactory.getLogger(SafeOrderAudit.class);

    private static final Pattern SAFE_TOKEN =
            Pattern.compile("[A-Za-z0-9_-]{1,80}");

    private SafeOrderAudit() {}

    public static void recordOrderResult(
            String traceId,
            String orderToken,
            String resultCode,
            String phone) {

        // Never pass request DTOs or raw exception messages to logger.
        LOG.info("event=ORDER_RESULT trace_id={} order_token={} result={} phone={}",
                safeField(traceId),
                safeField(orderToken),
                safeResult(resultCode),
                maskPhone(phone));
    }

    private static String safeField(String value) {
        if (value == null || !SAFE_TOKEN.matcher(value).matches()) {
            return "[INVALID]";
        }
        return value;
    }

    private static String safeResult(String value) {
        // Only application-approved business result codes.
        if ("SUCCESS".equals(value) || "FAILED".equals(value)) {
            return value;
        }
        return "UNKNOWN";
    }

    // Used only under policy permitting retention of last four digits.
    static String maskPhone(String value) {
        if (value == null || !value.matches("[0-9]{9,15}")) {
            return "[REDACTED]";
        }
        return "*".repeat(value.length() - 4)
                + value.substring(value.length() - 4);
    }
}
~~~

Example invocation from business code:

~~~java
SafeOrderAudit.recordOrderResult(
        traceIdFromTrustedTracingContext,
        orderTokenFromTokenService,
        "SUCCESS",
        customerPhone);
~~~

This snippet illustrates **field selection and format validation**, not automatic detection of every secret in a system. `traceIdFromTrustedTracingContext` and `orderTokenFromTokenService` come from trusted sources; `safeField()` merely blocks malformed characters and crude injection—**it does not prove an allowed string is harmless**. Pass only genuine opaque tokens from a token service, never renamed AccessKeys or real ID numbers.

When tracing via `trace_id`, extract it from a validated OpenTelemetry context per spec rather than copying arbitrary client headers. For structured JSON logs, use a schema-controlled encoder and avoid unescaped string concatenation to prevent **log injection** via newlines or control characters.

### 5.3. Errors, Stack Traces, and Third-Party Libraries

For payment failures, log normalized error codes and request IDs:

~~~java
try {
    paymentService.process(paymentCommand);
} catch (PaymentProviderException ex) {
    // Error code normalized against an approved allowlist.
    log.warn("event=PAYMENT_ERROR code=PROVIDER_UNAVAILABLE request_id={}",
             safeRequestId);
    throw ex;
}
~~~

When diagnostic stack traces are genuinely needed, inspect exception messages, causes, URLs, HTTP bodies, and local debug attachments before routing them into log pipelines. Never treat stack traces as public data. Inventory HTTP client, ORM, reverse proxy, ingress controller, and APM configs across the entire data path.

**Operational goal:** on-call engineers can answer "which request failed, when, which service, which error code, which trace, what latency?" without reading passwords, emails, or payment payloads.

## 6. Tokenization: Preserving Lookup Ability Without Logging Real Identifiers

Masking lets viewers recognize partial values, yet operations sometimes must correlate events across multiple services for one order. Logging real `orderId` everywhere turns every Logstore into a customer behavior lookup tool. **Tokenization** lets apps log surrogate codes while real data stays protected in a dedicated service.

### 6.1. Token Vault Architecture

~~~mermaid
sequenceDiagram
    participant O as order-service
    participant T as Tokenization Service
    participant V as Token Vault / RDS
    participant L as SLS Logstore
    participant A as Authorized Personnel
    O->>T: tokenize(orderId, tenant, purpose)
    T->>V: Store encrypted mapping
    V-->>T: Controlled write result
    T-->>O: Random token
    O->>L: event + order_token, without real orderId
    A->>T: detokenize(token) with valid justification
    T->>T: Verify identity, permissions, purpose
    T->>V: Retrieve authorized mapping
    T-->>A: Original value over protected channel
~~~

A **token vault** should guarantee:

- **Opaque and unpredictable:** tokens come from cryptographic randomness, e.g., 128 bits; never Base64-encode `orderId` or use sequential IDs.
- **No implicit authority:** a log token is solely a surrogate identifier. It must never act as a bearer token to invoke business actions, place orders, or fetch data.
- **Protected mappings:** stored in RDS or an appropriate datastore with managed encryption, RAM/role access controls, and app-level authorization.
- **Separated permissions:** log-emitting services can call `tokenize` yet **have no detokenize permission**; only approved support/investigation workflows can open mappings.
- **Scoped:** consider distinct tokens per tenant, purpose, or environment to limit cross-source data linkage.
- **Lifecycle:** define TTLs, purge policies, key rotation, and handling when source data is deleted; log tokens themselves remain linkable personal data.
- **Availability:** plan timeouts, safe caching, bounded retries, and **never fall back to logging real IDs** if the token service is unreachable.

### 6.2. Example Random Token Generation in Java

The snippet below illustrates only **generating the token identifier**. It is not a full tokenization service because it omits mapping persistence, authorization, tenant scoping, and lifecycle management:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class TokenGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private TokenGenerator() {}

    public static String newOpaqueToken() {
        byte[] random = new byte[16]; // 128 random bits
        RANDOM.nextBytes(random);
        return "tok_ord_" + Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(random);
    }
}
~~~

In production implementations, the token service must **persist mappings atomically** with unique constraints to avoid negligible collision risks; idempotency keys can ensure consistent tokens per object when needed. Log emitters should log the token only after mapping persistence succeeds. When detokenizing via support tools, authenticate users, emit minimized audit events, and enforce rate limits.

**Design consideration:** if multiple events must correlate to one order, generating a brand-new random token each time breaks correlation. Use deterministic/stable mapping policies for that purpose. Because a stable cross-system token becomes a **persistent pseudonymous identifier**, still restrict query access and retention.

### 6.3. When to Use HMAC Instead of a Token Vault

If you only need to answer "do two events share the same email/ID?" and never need to recover the original value, **HMAC-SHA-256** may suit better than a token vault:

~~~text
normalized_value = normalize_for_domain(value)
digest = HMAC_SHA256(secret_key, normalized_value)
log_field = hex(first_16_bytes(digest))
~~~

This is **pseudocode**, not KMS API syntax. Implementations need consistent normalization, secure key storage, access control, and rotation policies. Truncating digests to 128 bits is appropriate only after checking identifier counts and collision bounds.

- Never use plain unkeyed SHA-256 on phone numbers/emails because attackers can dictionary-hash candidate inputs.
- Never place HMAC keys in logs, source code, or unprotected configs; if using KMS, choose key types/APIs supporting signing/MAC and proper permission policies.
- Stable HMACs allow linkability; rotating keys breaks pre/post-rotation log correlation unless key-versioned lookups and query bounds are designed.
- Authentication secrets such as passwords/refresh tokens **should still never be logged**, even hashed/HMAC'd, without an approved threat-model justification.

## 7. Masking in Simple Log Service: Processing at the Right Stage

Alibaba Cloud **SLS** supports processing logs at different pipeline stages:

| Stage | Processing Location | Where Raw Data May Still Exist | When to Use |
|---|---|---|---|
| **Application** | Before logger/stdout/files | Only in business memory, if code does not leak elsewhere. | Preferred default, especially for secrets and prohibited fields. |
| **LoongCollector processing plugin** | Collector side before sending to SLS | Workload files/stdout may already contain raw data. | Supplemental protection for hard-to-change legacy apps or shared collectors. |
| **SLS ingest processor** | SLS service before writing to Logstore | Input traversed network to SLS, yet gets masked before Logstore storage. | Centralized enforcement at ingestion. |
| **SLS data transformation** | After logs enter source Logstore | **Raw logs remain in source Logstore** without separate measures. | Normalizing, aggregating, or outputting masked views in controlled pipelines. |
| **SLS consumer processor** | When clients read logs | Logstore still stores pre-processed data. | Serving tailored views to consumers with varying privileges. |

Never confuse a dashboard displaying masked values with **the underlying storage** being masked. To keep raw data out of storage, block or mask it before storage.

### 7.1. Creating an Ingest Processor with SPL

Per current SLS docs, open **Simple Log Service console → Project → Resources → Data Processor → Ingest Processor → Create**, set name, SPL, and **Error Handling**, then attach the ingest processor to the Logstore via Logstore settings. Attaching a processor can take roughly a minute to apply to newly arriving logs.

Illustrative **SPL example** when a Logstore receives text field `content` plus top-level fields:

~~~sql
* | extend content = mask(
    content,
    '[{"mode":"keyword",
       "keys":["password","access_token","phone","email"],
       "maskChar":"*",
       "keepPrefix":0,
       "keepSuffix":0}]'
  )
  | project-away authorization, cookie, access_key_secret, request_body
~~~

Here:

- `mask(content, ...)` operates on text inside `content`; `keyword` mode detects common key/value pairs listed in parameters. `buildin` mode can detect patterns like emails or payment cards per SLS-supported rules.
- `project-away` drops named top-level sensitive fields, yet **does not automatically strip a key embedded inside a JSON string concatenated into another text field**.
- This is a **supplemental defense layer**. The example assumes specific field names and input shapes; test inside SLS with dummy payloads and inspect output records. If apps emit deeply nested JSON, SDK metadata, or aliases like `authorizationHeader`, expand allowlists and source policies.
- The `mask` function is currently supported by Alibaba Cloud in **ingest processors and newer data transformations**. Do not assume it works across all SLS processing modes or legacy syntaxes.
- For AccessKey Secrets, bearer tokens, passwords, and encryption keys, the goal remains **dropping the whole field**, never relying solely on regexes or preserving trailing chars for debugging.

`regexp_replace` can target patterns like phone numbers or emails, yet regexes easily miss Unicode variations, JSON escaping, key variants, or split fields. Test against realistic dummy payloads and monitor false negatives rather than treating a single regex as a complete solution.

### 7.2. Ingest Processor Error Handling Directly Affects Secret Safety

SLS documentation lists options when **SPL processing fails**:

- **Retain Raw Data:** keeps the original event. In pipelines receiving secrets, this can leak sensitive data straight into the Logstore.
- **Discard Raw Data:** drops events that fail processing. Reduces raw leak risk at the cost of losing operational visibility; pair with alerts, counters, and audit-impact reviews.
- **SPL syntax errors:** docs note syntax/parsing errors cause the system to **retain raw data by default**, even when other error-handling settings were intended. Removing or detaching an ingest processor also lets new logs bypass masking straight into the Logstore.

Therefore, for data that **must never appear in logs**, the highest-assurance control is **not logging it at the source**. For ingest processors, test valid configs, malformed fields, processor edits, rollbacks, and error modes; tightly restrict who can edit or detach processors.

### 7.3. SLS Masking Verification Procedure

1. Create a test Project/Logstore with short retention and lab-scoped RAM permissions.
2. Send **dummy** events containing `password`, `access_token`, `email`, `phone`, plus clean technical logs; never use real secrets.
3. Create and attach the approved ingest processor. Wait for activation and resend test events.
4. Query SLS to confirm new records drop specified keys, mask target values, and preserve `service`, `event`, and `trace_id` for troubleshooting.
5. Intentionally send events with missing fields, uppercase keys, nested JSON, line breaks, special Unicode, and non-matching patterns. Record gaps.
6. Check downstream consumers: API queries, dashboards, alert webhooks, export jobs, and observability links.
7. Apply to production pipelines only after validation; monitor processor config and dropped-log rates after every change.

### 7.4. Protecting Logstores, Queries, and Exports

SLS supports **HTTPS/TLS encryption in transit** and **encryption at rest**. By Logstore design, you can use service-managed keys or KMS-integrated BYOK when key control is needed. With BYOK, disabling or deleting the master key can break Logstore reads/writes; integrate key management into operations and recovery plans.

Beyond encryption, enforce:

- **RAM least privilege:** log producers do not need log read rights; log readers should not automatically edit Logstores/processors or export data; scope permissions by project/logstore, environment, and data type.
- **Retention:** configure retention days matching purpose, regulations, and budgets; avoid retaining indefinitely. Separate Logstores for app logs, security audits, and access logs when consumers/permissions differ.
- **Auditing:** log who queries or exports logs where supported; detect overly broad queries, unusual exports, and retention/policy/processor edits.
- **Networking:** prefer VPC/private endpoints on Alibaba Cloud with TLS; never leave ingestion or dashboard endpoints open without authentication.
- **Exports and copies:** SLS → OSS, SIEM, tickets, emails, screenshots, or CSVs create new copies requiring matching permissions, retention, and masking checks.
- **Reliability:** if events are dropped on processor errors, emit metrics/alerts so telemetry loss does not go unnoticed; tune based on data risk assessments.

**KMS Secrets Manager** stores and rotates application credentials, including RAM secrets where supported. It does not "scrub" secrets already logged by apps. Workload permissions to fetch secrets must stay independent of log query and detokenization permissions.

## 8. Testing and Measuring Log Protection Effectiveness

Seeing one masked log line is not enough. You must test **non-appearance guarantees** at every pipeline hop across both success and failure paths.

### 8.1. Safe Test Dataset

Create **purely synthetic canary values** with unmistakable prefixes like `LAB_ONLY_NEVER_REAL_SECRET`, email `tester@example.test`, test phone numbers, and dummy tokens. Never test with real Alibaba Cloud AccessKeys or tokens.

| Test Case | Dummy Input | Expected Output |
|---|---|---|
| Successful request | Order payload with dummy email, phone, token | Logs keep `event`, `status`, `trace_id`, `order_token`; zero raw payload. |
| Validation error | Oversized or malformed `password` field | Logs show only `VALIDATION_FAILED`; never echoes input value. |
| SDK exception | Exception message holding URL/query or dummy credential | Operational logs omit canary strings while preserving service and error code. |
| Deeply nested data | Nested JSON array with `secret`, `authorization` | Sensitive fields dropped at source; supplemental masking does not assume depth 1 only. |
| Case variations | `Authorization`, `authorization`, `AUTHORIZATION` | Zero fields slip through via casing aliases. |
| Newlines / Unicode | Strings with CR/LF, escapes, special UTF-8 | Structured logger prevents forged log lines or parser breakage. |
| Access logs | URL containing `?access_token=LAB_ONLY...` | Logs use route templates or strip sensitive query parameters. |
| APM / tracing | HTTP headers holding dummy token | Span attributes/baggage omit tokens; keep only necessary metadata. |
| Collector / SLS | Misconfigured or detached processor | Alerts fire and fail-safe policy holds; raw secrets not silently stored. |
| Exports | Queried logs sent to OSS/SIEM | Exports maintain schema, permissions, and retention. |

Unit test example for the Section 5 masking helper placed in package `com.example.shop.logging`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class SafeOrderAuditTest {
    @Test
    void keepsOnlyLastFourDigitsForValidPhone() {
        assertEquals("******1234",
                SafeOrderAudit.maskPhone("0900001234"));
    }

    @Test
    void redactsUnexpectedInput() {
        assertEquals("[REDACTED]",
                SafeOrderAudit.maskPhone("not-a-phone"));
    }
}
~~~

This unit test verifies **a simple masking helper**, not stdout, Logback encoders, LoongCollector, or SLS. For real systems, add integration tests that emit a synthetic request, read back records from a test sink, and scan **every field** for canaries.

### 8.2. Measurement Metrics

- **Policy violation rate:** logs containing canaries/prohibited secret patterns divided by logs inspected; target for prohibited secrets is **0**.
- **Masking false negatives:** sensitive values that should be masked yet appear unmasked; high-severity defects.
- **Masking false positives:** valid operational values unnecessarily masked, hurting troubleshooting.
- **Pipeline drop count:** events dropped due to collector/ingest processor errors; count and alert—never lose logs silently.
- **Volume and cost:** daily ingested bytes, drop ratio, retention days, export volume, query API counts; quantify savings from omitting raw payloads.
- **Access scope:** principals permitted to read/export logs, edit processors, detokenize, or access the vault; audit periodically.
- **Latency and reliability:** CPU/latency overhead of tokenization/masking on requests, plus failure behavior when tokenization is unavailable.

Never rely solely on a single log-scanning regex as certification; regexes miss split secrets, multi-encoded payloads, unfamiliar keys, or embedded blobs.

## 9. Responding When Sensitive Data Has Leaked into Logs

If passwords, AccessKey Secrets, bearer tokens, or PII enter SLS or another store, treat it as a **data security incident** scaled to impact:

1. **Stop the source:** disable unsafe logging, lower debug/wire log levels, fix broken pipelines, and deploy tested patches. Never keep emitting raw secrets "to gather more observations".
2. **Revoke credentials:** for exposed auth secrets, rotate/revoke affected tokens, AccessKeys, passwords, keys, and sessions based on abuse risk. Masking in a Logstore **does not restore secrecy** to an already-leaked credential.
3. **Restrict access:** lock down unnecessary read/export permissions across SLS, OSS, SIEM, and monitoring tools; re-verify RAM policies, roles, accounts, retention, and alert destinations.
4. **Preserve evidence:** build a timeline identifying Logstores, services, regions, first/last exposure timestamps, who read/exported logs, and created copies. Keep only redacted samples in investigation docs unless originals are strictly required.
5. **Assess scope:** determine whether financial/PII data appeared, record counts, affected tenants, exposure duration, and unauthorized access signs using audit logs while recognizing log limitations.
6. **Clean up and shrink retention:** coordinate with data owners on deletion procedures, shortened retention, revoking links/exports, or isolating source Logstores consistent with evidence preservation obligations. Never blindly delete forensic/audit data before evaluation.
7. **Close the incident:** re-verify app, collector, SLS, dashboards, and exports; add detection rules, owners, deadlines, and assess regulatory notification obligations.

**Example:** a Spring Boot job turns on HTTP debug logging and logs `Authorization: Bearer ...`. Adding an SLS ingest processor to mask logs **starting today** leaves historical logs elsewhere untouched and leaves old tokens valid. You must stop the logging, revoke affected tokens, lock down old records, and audit every copy location.

## 10. Hands-on Lab: Protecting Ordering Logs on Alibaba Cloud

**Context:** three Spring Boot services `order-service`, `payment-service`, and `notification-service` run on ACK or ECS. Application logs are collected by LoongCollector into an SLS Project. Business data includes email, phone number, order ID, and a dummy token.

**Learner tasks:**

1. **Define log schema:** list 8–12 essential operational fields such as `service`, `event`, `http.route`, `http.status_code`, `trace_id`, `order_token`, `error_code`, and `duration_ms`. Write explicit deny rules for passwords, AccessKeys, cookies, card numbers, and raw bodies.
2. **Choose techniques:** explain why order IDs are tokenized in this lab, why phone numbers may be masked when support needs the last four digits, why emails are omitted, and why access tokens must be dropped.
3. **Implement in app:** apply a logging helper like Section 5 to success/error events, use the sample token generator, and simulate a permission-scoped mapping store. Never use real secrets.
4. **Verify collection path:** confirm app stdout/files contain zero raw canaries; if using LoongCollector, inspect pre-transmission processing config.
5. **Configure SLS:** create an ingest processor with masking/field-removal rules, attach to the lab Logstore, and run the Section 8 test suite. Test one misconfiguration in the **lab environment** to observe Error Handling behavior.
6. **Operational hardening:** configure RAM least privilege, suitable retention, SSL/TLS, storage encryption as required, and export restrictions. Note considerations if KMS BYOK is used.
7. **Reconcile observability:** from a failed request, locate `trace_id`, service, error code, and timestamp without needing raw email/phone/`Authorization`.
8. **Report:** compile an "input → policy → output → inspection point → result" table; document false positives/negatives and any unproven safety boundaries.

### Passing Criteria

- **Zero real credentials or prohibited canaries** in stored logs or tested export paths.
- Logs still allow correlating events, error codes, services, and trace IDs without relying on request bodies to debug.
- Accurately explains differences among **masking, tokenization, HMAC, encryption, and encoding**.
- Explains why post-ingestion masking does not prevent raw data from entering the source Logstore.
- Provides a fail-safe plan when SLS processors error or detach, alongside log-loss alerting.
- Documents detokenization permissions, token mapping management, auditing, and retention.
- Uses dummy data only; cleans up lab resources upon completion.

## 11. Production Application Checklist

- [ ] Inventoried all log sources: apps, web servers, SDKs, databases, middleware, metrics/traces, and third-party libraries.
- [ ] Defined data classification matrix and per-event allowlist/denylist specifications.
- [ ] Zero credentials, auth tokens, passwords, full card numbers, or sensitive raw request/response bodies logged.
- [ ] Correlatable identifiers are tokenized or suitably handled; mapping vaults have separate access controls and audits.
- [ ] Masking/redaction runs **before the first accessible storage hop** wherever possible.
- [ ] SLS ingest processors attached to the right Logstores with tested rules and Error Handling modes.
- [ ] Logstores/OSS exports have RAM least privilege, encryption, retention, monitoring, and owners.
- [ ] Dummy canary tests cover nested fields, Unicode, exceptions, URLs/queries, debug logs, and export pipelines.
- [ ] Operations team has a documented incident playbook when PII/secrets reach logs, including credential revocation.
- [ ] Policies are re-audited whenever APIs, SDKs, services, or collector configurations change.

## References

The links below reflect capabilities and terminology published at the time of writing. When deploying, re-verify tool versions, regions, RAM permissions, and service guidance.

1. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data to exclude from logs, log injection, confidentiality, integrity, and access control.
2. [Alibaba Cloud SLS — Compare processing plugins, ingest processors, data transformation and consumer processors](https://www.alibabacloud.com/help/en/sls/comparison-of-processing-plug-ins-write-processors-data-processing-and-consumer-processors): differences across processing stages, raw data persistence, and masking options.
3. [Alibaba Cloud SLS — Manage ingest processors](https://www.alibabacloud.com/help/en/sls/manage-ingest-processors): creating, attaching, detaching processors, and Error Handling behavior.
4. [Alibaba Cloud SLS — Use the mask function for data masking](https://www.alibabacloud.com/help/en/sls/data-masking-with-the-mask-function): `mask` parameters, `keyword`/`buildin` modes, and support scope.
5. [Alibaba Cloud SLS — Mask data using regular expressions](https://www.alibabacloud.com/help/en/sls/data-masking-with-regex): `regexp_replace` examples for phone numbers, emails, AccessKeys, IPs, and other data types.
6. [Alibaba Cloud SLS — Encryption of data in transit](https://www.alibabacloud.com/help/en/sls/data-encryption): HTTPS/TLS, server-side encryption, and KMS BYOK integration.
7. [Alibaba Cloud SLS — Manage Logstores](https://www.alibabacloud.com/help/en/sls/manage-a-logstore): retention, Logstore organization, permission boundaries, and lifecycle management.
8. [Alibaba Cloud KMS — Manage and use RAM secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-ram-secrets): storing and rotating RAM AccessKeys via Secrets Manager.
9. [Alibaba Cloud KMS — Secret management overview](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secret-management-overview): secret types, versions, and rotation.
