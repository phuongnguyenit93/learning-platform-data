# Masking Personal Data, Tokens, Credentials, and Sensitive Content

Observability helps operations teams understand how a SOAP request flows through the system, how long it takes, which layer failed, and which partners are affected. However, logs, traces, metrics, exceptions, and support tools can also become places that **collect copies of sensitive data**. A single appearance of an access token in an HTTP log can allow it to be reused; a SOAP Envelope can contain PII, financial data, UsernameToken, or attached documents that multiple downstream systems continue to store.

This lesson belongs to the **Observability and Diagnostics** chapter of the `SPRING_WEB_SERVICES` module. The module develops contract-first SOAP services with Spring Web Services, designing XSD/WSDL, JAXB mappings, endpoints, and clients; it also handles SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. Therefore, data protection must cover **HTTP transport, SOAP Header/Body, attachments, security processing, application logs, and telemetry**.

**Core principle:** log only the fields truly needed for operations; use an allowlist instead of logging the entire payload and trying to mask it with regex; completely remove reusable secrets; minimize/mask personal identifiers; verify the final output with automated tests.

Examples target Java 17+, Spring Boot/Spring Security 6+, Spring-WS 4.1.x, and Micrometer/OpenTelemetry. Package/config names may vary by version and logging stack. This lesson does not define a specific legal compliance framework; organizations must verify retention, data residency, consent, and industry policies. No additional SPECIAL_NOTE applies to this lesson.

## Learning Objectives

After this lesson, you will be able to:

1. Classify PII, sensitive data, authentication secrets, cryptographic material, and operational metadata.
2. Design safe log allowlists for SOAP operations without logging the full Envelope.
3. Mask Bearer/Basic credentials, cookies, UsernameToken, X.509 material, XML signatures/encryption, and attachment data.
4. Distinguish between mask, redact, truncate, tokenize, and pseudonymize/hash; choose the right operation for each purpose.
5. Control SOAP Faults, exceptions, tracing baggage, metric labels, audit events, and support bundles.
6. Design retention, access control, encryption, and data deletion for observability storage.
7. Build tests that detect secret/PII leakage in logs/traces/errors.
8. Debug production using correlation IDs, metadata, and controlled access procedures without asking partners to send credentials or sensitive payloads.

## 1. What Data Is Sensitive in a SOAP Integration?

A SOAP request does not only hold business data in the Body. Information can reside in HTTP headers, SOAP Headers, XML attributes, text nodes, MIME attachments, exception messages, and even URLs.

### 1.1. Data Classification by Handling Strategy

| Group | Examples in a SOAP Service | Default Handling |
| --- | --- | --- |
| Authentication secrets | `Authorization: Bearer`, Basic password, API key, refresh token, session cookie | **Never log**; strip completely |
| Password/credential material | Raw password, password hash, WS-Security PasswordText/PasswordDigest, client secret | Never log; do not send stored hashes to telemetry either |
| Cryptographic private material | Private key, keystore password, HSM PIN, symmetric key, decrypted session key | **Strictly never log/export** |
| Personal data (PII) | Name, email, phone, address, date of birth, government ID | Do not log by default; mask/tokenize if an approved use case exists |
| Sensitive business data | Account/order details, prices, contracts, medical/financial records, document contents | Log only non-sensitive business codes/aggregates as needed |
| Security metadata | Issuer, auth mechanism, cert fingerprint, validation outcome | Can be logged under control; never log credential/token bytes |
| Operational metadata | Operation QName, SOAP version, status, latency, payload size, fault category | Usually safe to log if unaccompanied by sensitive identifiers |

Not every ID value is PII, but `customerId`, `buyerId`, `accountNumber`, and `orderId` can link back to an individual or reveal behavior. Classify based on linkability and internal policy, not on whether a field name sounds "technical".

### 1.2. Reusable Secrets vs. PII

- **Reusable secret:** anyone holding the value can authenticate/decrypt/sign. Examples include active access tokens, refresh tokens, passwords, API keys, and private keys. Removing them from logs is the default choice.
- **PII:** may be needed for business logic, but observability usually only needs to know "which customer was processed?" at a pseudonymous or aggregate level.
- **Business confidential:** not necessarily PII, yet can still cause harm if exposed, such as contract pricing, account balances, or order contents.

For secrets, `[REDACTED]` is the replacement in logs; **do not store a hash of a bearer token as a default log field**. If token correlation is needed in security analytics, design a dedicated keyed fingerprint with restricted access and retention; never use the fingerprint for authentication or share it outside approved scope.

### 1.3. Data Flows Have Multiple Leakage Points

~~~mermaid
flowchart LR
    A["HTTP request\nAuthorization/Cookie"] --> B["Servlet filters"]
    B --> C["SOAP message factory"]
    C --> D["SOAP Header/Body"]
    D --> E["WSS4J/interceptors"]
    E --> F["JAXB/endpoint/service"]
    F --> G["Database/downstream"]
    A -.-> L["Access logs/APM"]
    D -.-> X["Payload logger"]
    E -.-> Y["Security exceptions"]
    F -.-> Z["Application logs"]
    G -.-> M["SQL/audit traces"]
    L --> O["Log/trace storage"]
    X --> O
    Y --> O
    Z --> O
    M --> O
~~~

Each component can emit records independently. Masking data in `@Endpoint` does not protect HTTP access logs that already recorded `Authorization` earlier; a filter masking Headers does not mask a SOAP Body logger; application loggers do not control exception reporters or APM agents.

## 2. Logging Policy: Allowlist Instead of Blacklist

### 2.1. Log Metadata, Not the Full SOAP Envelope

A useful request record typically only needs:

~~~json
{
  "event": "soap.request.completed",
  "service": "orders",
  "operation": "{urn:example:orders:v1}SubmitOrder",
  "soapVersion": "1.2",
  "correlationId": "c-7f31a2",
  "partnerRef": "partner-17",
  "httpStatus": 200,
  "outcome": "SUCCESS",
  "durationMs": 84,
  "requestBytes": 1832,
  "responseBytes": 924
}
~~~

The values above are synthetic data. `partnerRef` should only be used if it is a technical code that does not expose PII and access permissions are appropriate. Never log `Authorization`, tokens, full URLs with query strings, SOAP Body, `UsernameToken`, certificate contents, or attachment contents.

### 2.2. Building Events from Allowed Fields

Application event example with SLF4J:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SoapAuditLogger {
    private static final Logger log =
        LoggerFactory.getLogger(SoapAuditLogger.class);

    public void completed(
            String operation,
            String correlationId,
            String partnerRef,
            int status,
            long durationMs,
            long requestBytes,
            String outcome) {

        // Accept only approved metadata fields.
        log.atInfo()
            .addKeyValue("event", "soap.request.completed")
            .addKeyValue("operation", safeOperation(operation))
            .addKeyValue("correlationId", safeId(correlationId))
            .addKeyValue("partnerRef", safePartnerRef(partnerRef))
            .addKeyValue("httpStatus", status)
            .addKeyValue("durationMs", Math.max(0, durationMs))
            .addKeyValue("requestBytes", Math.max(0, requestBytes))
            .addKeyValue("outcome", safeOutcome(outcome))
            .log("SOAP exchange completed");
    }

    private String safeOperation(String value) {
        return OperationNames.allowedOrUnknown(value);
    }

    private String safeId(String value) {
        return IdentifierPolicy.safeCorrelationId(value);
    }

    private String safePartnerRef(String value) {
        return PartnerRegistry.knownNonSensitiveRefOrUnknown(value);
    }

    private String safeOutcome(String value) {
        return OutcomeNames.allowedOrUnknown(value);
    }
}
~~~

`OperationNames`, `IdentifierPolicy`, `PartnerRegistry`, and `OutcomeNames` are application helpers to implement; `safeId` should validate charset/length and correlation ID origin. Do not assume structured logging automatically makes logging safe: **field values still require allowlisting and validation**.

### 2.3. Avoid String-Concatenation Style Logging

~~~java
// UNSAFE:
log.info("SOAP request: {}", soapEnvelope);
log.debug("Authorization={}", authorizationHeader);
log.error("Failed request " + requestXml, exception);
~~~

Even when the current log level is disabled, expressions or serialization may still be evaluated before the logger discards them; checking `isDebugEnabled()` does not solve the secret problem. Instead, log operation, fault category, duration, and correlation ID.

### 2.4. Do Not Rely on a Field-Name Blacklist

A blacklist might mask `password`, `token`, and `secret`, while missing:
- `credential`, `assertion`, `saml`, `jwt`, `apiKey`, `clientSecret`.
- SOAP namespace-specific fields like `wsse:Password`, `wsse:BinarySecurityToken`.
- Business aliases like `nationalIdentity`, `taxNo`, `bankAccount`.
- Sensitive data inside nested arrays, Base64 text, or attachments.
- URL/query parameters with other names like `sig`, `code`, `access_key`.

Allowlisting log fields is easier to verify: only approved fields are serialized into the event. A blacklist can serve as defense-in-depth, but never replaces an allowlist.

## 3. Masking Data at the HTTP Transport and Servlet Layer

### 3.1. HTTP Headers to Exclude from Access Logs

SOAP over HTTP often carries credentials outside the Envelope:

~~~http
POST /ws/orders HTTP/1.1
Authorization: Bearer eyJ...<SECRET>
Cookie: JSESSIONID=...
X-Api-Key: ...
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:SubmitOrder"
X-Correlation-ID: c-7f31a2
~~~

Do not log all request headers. Configure access logs/reverse proxies to **select only** method, route template, status, bytes, duration, controlled user-agent, and system-generated/validated correlation ID. Exclude at minimum:

- `Authorization`, `Proxy-Authorization`.
- `Cookie`, `Set-Cookie`.
- API key/custom auth headers: `X-Api-Key`, `X-Auth-Token`, `X-Client-Secret`.
- Partner-defined headers containing credentials.
- Query strings if they may contain `token`, `code`, `signature`, or user data.

Apply rules at **every hop**: CDN/WAF, load balancer, ingress, reverse proxy, servlet container, APM agent, and application. Masking in the app does not erase records already written at an upstream proxy.

### 3.2. Avoid Filters That Read the Request Body to Log

A servlet filter calling `request.getInputStream()` to log SOAP XML can consume the stream before `MessageDispatcherServlet`. Body-caching wrappers allow re-reading, but buffer the entire payload and increase heap usage; wrappers are not automatically safe with MTOM/multipart or large payloads.

If byte counts are needed, use transport/container metrics or a bounded counting stream that does not retain content. If the operation QName is needed, extract metadata in a component designed inside the Spring-WS pipeline, after trust/security ordering is established. Never log the raw Body in a filter.

### 3.3. URLs and Query Parameters

Access logs typically record the request target. If a WSDL URL or SOAP endpoint accepts query parameters for routing, never allow secrets/PII in query strings. Use path templates instead of raw paths when path segments contain sensitive customer/order IDs; log the route name `/ws/orders/{orderId}` rather than the actual value.

Do not automatically log `Referer`, `Forwarded`, or `X-Forwarded-*` as trusted data; they may contain internal URLs or be spoofed by callers if proxy trust is not configured.

## 4. Masking SOAP Envelope and WS-Security

### 4.1. Why Regex on XML Is Usually Unsafe

~~~java
xml.replaceAll("<Password>.*?</Password>", "<Password>[REDACTED]</Password>");
~~~

It can miss different prefixes/namespaces, attributes, whitespace, CDATA, nested elements, different encodings, comments, and XML entities. Simple regex cannot reliably handle namespace semantics; attacker-controlled payloads can cause logging/redaction code to burn CPU or strip the wrong region. If digital signatures apply to the XML, modifying the DOM/String to redact before or after verification can break signature verification and alter evidence.

### 4.2. Identifying Sensitive Regions by QName and Location

| Location | Examples | Rule |
| --- | --- | --- |
| SOAP Header | Custom auth header, session key, customer identifiers | Allowlist header fields; drop credential-bearing nodes |
| WS-Security | `wsse:UsernameToken/wsse:Password` | Never serialize the value |
| BinarySecurityToken | X.509 certificate bytes | Do not log token/certificate body; approved fingerprint may be logged |
| XML Signature | SignatureValue, KeyInfo, references | Do not log entire block; log only security result + approved algorithm code |
| XML Encryption | CipherValue, EncryptedKey | Do not log ciphertext by default; metadata also needs classification |
| SOAP Body | PII, financial, business records | Do not log body; field allowlist at mapper if needed |
| Fault Detail | Internal IDs, SQL, validation values | Map to safe error code |
| MTOM/SwA | Documents, images, binary attachments | Do not read/copy into logs |

A QName consists of namespace URI + local name; never match text prefixes like `wsse:` because prefixes can be aliased. Use a namespace-aware parser when structural inspection is truly required, with parser hardening and resource limits. However, **for logging, it is best not to parse the entire Body looking for things to mask**; simply construct safe event metadata at boundaries with typed fields.

### 4.3. Never Log UsernameToken Even When Digested

`wsse:PasswordText` can contain a password or password-equivalent; `wsse:PasswordDigest` contains a digest, nonce/timestamp combined per profile. A digest is not plaintext, yet remains authentication material in certain threat models and is unnecessary for telemetry. Strip Password, Nonce, and sensitive token identifiers. You can log a normalized outcome such as `wssec.validation=SUCCESS/FAILED`, mechanism `USERNAME_TOKEN`, and an allowlisted failure category.

### 4.4. X.509: Fingerprints Differ from Certificate Bytes

Do not log the full `BinarySecurityToken`, PEM, DER, private keys, or keystores. If operations need to identify a partner certificate, you may log its SHA-256 fingerprint/serial/issuer **after the certificate is parsed and approved by policy**, along with a registered partner ref. A fingerprint is still security metadata that can identify a partner; restrict access and retention. Never log intact `KeyInfo` or certificate chains in exceptions.

### 4.5. Signature/Encryption Is No Reason to Log Raw XML

WS-Security signatures verify integrity/authentication of signed parts, while XML Encryption protects confidentiality on the wire. When diagnostics enable payload logging after decryption, plaintext appears in logs and loses wire protection in storage. When logging before decryption, ciphertext, token identifiers, and metadata can still be sensitive. **Do not log the entire SOAP message on either side**; log outcome/algorithm/reference count if approved, never `SignatureValue`/`CipherValue` or plaintext.

### 4.6. Do Not Mutate the Real Message Just to Redact Logs

Redaction applies only to a telemetry copy—never modify the real SOAP message before endpoint processing or before WSS4J verification. Do not mutate the message tree to "sanitize" it and continue forwarding; doing so can break signatures, canonicalization, audit evidence, and contract semantics. Safe logging events should be built **in parallel from selected metadata**, independent of message bytes.

## 5. Redaction Strategy: Redact, Mask, Truncate, Tokenize

| Technique | Behavior | Example | When to Use |
| --- | --- | --- | --- |
| Redact/drop | Do not record value; replace with marker | `[REDACTED]` | Tokens, passwords, private material |
| Mask | Keep partial characters for authorized recognition | `PAN ending 1234` | PII needing limited support visibility |
| Truncate | Keep only head/tail or byte limit | First 128 bytes | Safe diagnostics after allowlist; never apply blindly to secrets |
| Tokenize | Replace with random token mapped in a vault | `cust_ref_8f...` | Correlation needing joins without exposing identity |
| Pseudonymize/hash | Deterministic/hard-to-reverse algorithmic transform | HMAC of customer key | Analytics, controlled event correlation |
| Aggregate | Store grouped metrics only | Count by operation/result | Metrics and capacity planning |

### 5.1. Masking Is Unsuitable for Bearer Tokens

For PANs or phone numbers, masking may retain a few characters if policy permits. For bearer tokens/passwords/API keys, partial masking can still leak token prefixes/metadata, aid recovery when entropy is low, create lookalike tokens pasted into tickets/chats, or mislead staff into treating log entries as usable credentials.

Secrets should be **dropped completely**, including prefix/suffix, unless an independent fingerprint is approved by security design.

### 5.2. Hashing Usually Does Not Mean Anonymous

Hashing email, phone, or IDs with unsalted SHA-256 can be reversed via dictionary attacks because the value space is small. When stable pseudonymous joins are required, use HMAC with a dedicated key managed in KMS, clear scope/rotation, and log only a tag that cannot be used to authenticate. HMAC remains pseudonymous personal data as long as it can be linked/re-identified via the key; do not assume it is anonymous.

~~~java
byte[] digest = hmacSha256(
    telemetryKey,
    normalizedCustomerReference.getBytes(StandardCharsets.UTF_8));

String pseudonymousRef = HexFormat.of().formatHex(digest);
~~~

`hmacSha256` and `telemetryKey` are assumed helper/key management primitives. Keys must reside in KMS/secret manager, never in source/log config; access permissions are separated from log viewers. When rotating keys, decide whether to maintain cross-version correlation or create separate namespaces/versions.

### 5.3. Truncation Cannot Protect Secrets

Do not log "the first 100 bytes" of a payload for debugging if the beginning is usually the SOAP Header containing tokens. Byte truncation is unaware of XML element boundaries or encoding and can cut mid-UTF-8 or mid-XML token. If an approved sample exists, use a parser/typed mapper with an allowlist and serialize a bounded **diagnostic projection**, not prefix bytes of the request.

## 6. SOAP Faults, Exceptions, and Error Reporting

### 6.1. Public Faults Differ from Internal Diagnostics

An internal error may contain stack traces, SQL, filesystem paths, keystore aliases, partner endpoints, payload fragments, or cause chains. Never serialize raw exceptions into SOAP Fault Details or HTTP responses. Define a stable fault contract containing:

- Normalized fault code/reason without internal class names/messages.
- Server-controlled application error code and correlation ID.
- Minimal detail the client needs to fix the request or decide on retries.
- No tokens, passwords, unnecessary PII, SQL, stack traces, or server paths.

Safe Fault Detail example:

~~~xml
<ord:ServiceError xmlns:ord="urn:example:orders:fault:v1">
  <ord:code>ORDER_VALIDATION_FAILED</ord:code>
  <ord:correlationId>c-7f31a2</ord:correlationId>
</ord:ServiceError>
~~~

The correlation ID is not an authentication token; it is only used by authorized personnel to look up operational records. Clients must not use a correlation ID as authorization to access tickets or other data.

### 6.2. Server-Side Error Classification

| Error Class | Internal Example | Client-Facing Result | Appropriate Log |
| --- | --- | --- | --- |
| Transport | TLS handshake, timeout, connection reset | HTTP/transport error, possibly no SOAP Fault | Error category, allowlisted peer alias, duration |
| SOAP parse | Malformed XML, unsupported encoding | Sender/Client Fault if stack can emit response | Parser error category, line/column if safe |
| WS-Security | Invalid signature, untrusted cert, expired token | Security Fault/HTTP response per stack | Validation outcome, mechanism, failure code |
| Contract validation | XSD missing element/invalid type | SOAP Client/Sender Fault | Schema version, QName, validation code |
| Authentication | Missing/invalid bearer | Usually HTTP 401 before SOAP dispatcher | Auth mechanism + reason code; never log token |
| Authorization | Scope/tenant/resource denial | HTTP 403 or SOAP Fault per boundary | Policy code, operation, pseudonymous principal ref if approved |
| Business | Order state conflict | Typed SOAP Fault | Domain error code, correlation ID |
| Internal | DB unavailable, bug | Generic Receiver/Server Fault | Exception class + scrubbed stack trace in protected sink |

Do not collapse all errors into a generic SUCCESS/FAILED event; nor allow raw exception messages into public logs. Classify just enough to investigate trends without disclosing secrets.

### 6.3. Stack Traces Can Also Contain Secrets

Exception messages can embed raw XML, URL queries, SQL bind values, headers, or tokens. A stack trace itself usually shows code locations, but cause/suppressed exceptions and messages are very likely to hold data. Do not assume `log.error("operation failed", ex)` is safe if the exception came from a parser/HTTP client/vendor that embeds response content.

Design error handlers with two paths:

1. **Client response:** allowlisted fault code/reason/detail and correlation ID.
2. **Internal diagnostic sink:** scrubbed exception or safe exception metadata, readable only by authorized teams.

If an exception object cannot be reliably scrubbed, log only class/category, stack location, and correlation ID; keep the raw exception in a temporary secure debugger/session per incident procedure, not in centralized logs.

### 6.4. Exception Mapping Must Preserve Root Cause While Protecting Content

Spring-WS provides exception resolvers and `@SoapFault`/`SoapFaultMappingExceptionResolver` depending on configuration. Map application exceptions to a clear fault contract. For pre-endpoint errors (TLS, Servlet authentication, parser, or WSS4J), the business fault resolver may not be invoked; observability must distinguish HTTP failures from SOAP Faults. Never return WSS4J, cryptographic provider, or DB details to clients.

## 7. Correlation ID, Distributed Tracing, and Baggage

### 7.1. Correlation IDs Must Not Be Freely Defined by Callers

Correlation IDs link a SOAP request across gateways, services, databases, and downstreams. You can accept an external request ID if a trust rule exists, but you should generate a separate internal trace/correlation ID. Validate length/charset, bound values, strip CR/LF, and prevent callers from using it to inject log lines.

Both can be maintained:

| Identifier | Source | Purpose |
| --- | --- | --- |
| Internal trace ID | Tracing SDK/gateway | Distributed trace |
| Internal request ID | Application/edge | Query log events within a service |
| External partner reference | Partner, validated | Reconciliation; treat as untrusted input |
| SOAP `wsa:MessageID` | SOAP caller | Protocol correlation; not an identity |
| Business idempotency key | Client contract | Prevent duplicate side effects; avoid raw logging if sensitive |

Do not confuse a correlation ID with `wsa:MessageID`, business request ID, or credentials. Each has a different lifecycle, trust level, and retention.

### 7.2. W3C Trace Context and HTTP Propagation

HTTP services typically use `traceparent`/`tracestate` per W3C Trace Context. These values are tracing metadata, not secrets, yet callers can send forged trace contexts to cause trace confusion, sampling manipulation, or log injection. Trust gateway policies, validate format, limit size, and never use trace IDs for authorization.

Do not forward arbitrary external `baggage` into all downstream calls without filtering. Baggage can propagate to multiple vendors/services, spreading PII far beyond the original request.

### 7.3. Baggage and Span Attributes Must Be Allowlisted

Recommended span attributes include:

- `rpc.system=soap`, allowlisted service/operation QName.
- SOAP version, transport protocol, and response status class.
- Payload size bucket instead of exact payload bytes or filename.
- Fault category, validation result, and auth mechanism.
- Internal correlation ID, if generated/validated.

Never put into span attributes or baggage:

- Authorization headers, JWTs, cookies, UsernameToken, API keys.
- Name/email/phone, account numbers, raw customer IDs, or SOAP Body fields.
- Raw URL queries, request/response XML, SQL bind values.
- Certificate PEM/private keys, signature/cipher values, or attachment names containing PII.

Span events are also telemetry: do not attach verbatim exception messages or raw SOAP payloads. When recording exceptions, use exception type/category, policy-scrubbed stack traces, and never emit events containing sensitive content.

### 7.4. Sampling Is Not a Security Control

Head-based or tail-based sampling decides which traces are retained, not whether secrets were stripped from retained traces. Do not assume 1% sampling makes 99% of payload logs safe. Scrubbing/allowlisting must occur **before the telemetry exporter sends data**, at a controllable instrumentation point.

## 8. Metric Labels and Audit Events

### 8.1. Metrics Must Avoid High Cardinality

Metrics should aggregate by route/operation, status class, fault category, and payload size bucket. Do not put every customer ID/order ID/request ID into labels: cardinality explodes, queries slow down, and it creates a searchable store of personal identifiers.

| Good | Avoid |
| --- | --- |
| `soap_requests_total{operation='SubmitOrder', outcome='SUCCESS'}` | `soap_requests_total{customerId='...'}` |
| `soap_request_duration_seconds{operation='GetOrder'}` | `soap_request_duration_seconds{orderId='...'}` |
| `soap_faults_total{category='VALIDATION'}` | `soap_faults_total{faultDetail='...'}` |
| `soap_payload_bytes{size_bucket='1-10MiB'}` | Labels with filenames or document IDs |

Metric labels must have a bounded value set and contain no arbitrary user-controlled data. Even for an operation label, if a QName contains dynamic paths/tenants, normalize it to a route/operation template.

### 8.2. Audit Events Differ from Application Debug Logs

Audit logs record security/business-significant actions: who (verified principal), did what, on which resource, with what outcome, when, and under which correlation. Audit logs need separate integrity/access/retention; never simply turn on `DEBUG` for the SOAP Body.

Safe audit event example:

~~~json
{
  "event": "order.cancel.denied",
  "principalRef": "prn_hmac_3c81",
  "operation": "CancelOrder",
  "resourceRef": "ord_ref_84a2",
  "policyCode": "TENANT_BOUNDARY",
  "correlationId": "c-7f31a2",
  "outcome": "DENIED"
}
~~~

`principalRef`/`resourceRef` are pseudonymous references, logged only if approved by policy. Do not log full authorization claims/tokens or object fields to "prove" an audit entry.

## 9. Retention, Access Control, and Telemetry Storage

### 9.1. Log Storage Is a Data Store That Must Be Protected

Even when the application redacts properly, the observability backend still requires:

- TLS in transit and encryption at rest per security baseline.
- Role-based access control (RBAC): developer, operator, security responder, auditor.
- Tenant/project/index isolation so partners cannot read each other's logs.
- Auditing of searches, exports, downloads, and retention changes.
- Minimum retention needed for operational/audit purposes; automatic expiration/deletion.
- Restrictions on exporting to laptops, email, chat, issue trackers, or vendor support portals.
- Backups/snapshots must enforce equivalent encryption, access, and deletion policies.

Do not use a single broad debug index for all teams merely for search convenience. Audit/security events may require append-only/tamper-evident permissions and different retention than application debug logs.

### 9.2. Retention Must Match Data Class and Purpose

| Telemetry Type | Content | Retention Principle |
| --- | --- | --- |
| Aggregate metrics | Counts, latency histograms, size buckets | Can be kept longer if no personal identifiers |
| Application logs | Operation, status, duration, correlation ID | Limited to troubleshooting window and policy |
| Security/audit events | Auth outcome, policy decisions, admin actions | Per audit/legal policy; strict access, high integrity |
| Sample diagnostics | Allowlisted diagnostic projection | Short TTL, explicit approval, automatic deletion |
| Raw payload capture | Full SOAP/attachments | Off by default; if exception-approved, isolated, encrypted, very short TTL |

Retention should not be extended just because storage is cheap. The longer data is kept, the greater the blast radius if credentials/PII are accidentally logged.

### 9.3. Controlled Debugging Workflow

When information is insufficient to resolve an incident:

1. Start with trace ID/correlation ID and scrubbed event metadata.
2. Gather SOAP fault code, operation QName, schema version, latency, and auth mechanism.
3. Check server-side validation/security category and downstream dependency status.
4. If a payload sample is needed, generate a diagnostic projection containing only approved fields in an isolated staging environment.
5. Require approval, restrict viewers, enforce TTL, encryption, and audit access.
6. Delete samples and exports after closing the incident; retain only non-sensitive conclusions.

Never ask partners to send production bearer tokens, passwords, private keys, or full SOAP payloads via email/chat for debugging. You can ask them for sanitized fixtures, correlation IDs, timestamps, partner references, and request shapes without real data.

## 10. Configuration and Code to Protect Logs

### 10.1. Disable Raw Header/Body Logging in Production

Logback/Log4j or access log configurations must be verified against your actual version and appenders. Never enable debug logger categories for HTTP clients, servlet containers, SOAP message tracing, or WSS4J and assume output is automatically redacted.

In proxy/container configs, select allowlisted header fields and route templates; never serialize all request headers/bodies. In the application, use a dedicated logger for structured audit metadata. Never place tokens in MDC.

### 10.2. MDC Must Only Hold Controlled Identifiers

Example with SLF4J MDC:

~~~java
import org.slf4j.MDC;

try (var ignored = MDC.putCloseable(
        "correlationId", correlationPolicy.validateOrCreate(inboundId))) {
    service.process(command);
}
~~~

`correlationPolicy.validateOrCreate` is an assumed application helper. MDC is typically thread-bound; inside async executors, explicit propagation/cleanup is required. Never place `Authorization`, username/email, raw `customerId`, or SOAP Body fields into MDC; values may be automatically appended to every log event on that thread.

### 10.3. Exporter Redaction Is a Secondary Defense

Collectors/exporters can scrub attributes before sending logs/traces to a vendor; this is useful defense-in-depth when upstream instrumentation cannot be guaranteed. However, data may already have been written to local files, buffers, queues, or collectors before the filter. Therefore:

- Prevent sensitive fields from being emitted at the source first.
- Filter at the instrumentation/application boundary.
- Apply additional filtering at the collector/exporter.
- Check dead-letter queues, retry buffers, local files, and crash dumps as well.

Do not rely solely on exporter regexes to mask SOAP XML; exporters usually do not understand schemas/QNames and can cut incorrectly.

## 11. Testing Redaction and Preventing Leakage

### 11.1. Seed Canary Values in Tests

Insert easily recognizable synthetic values into request fixtures:

~~~text
Bearer token: TEST_BEARER_SECRET_9f8c
Password: TEST_PASSWORD_DO_NOT_LOG
API key: TEST_API_KEY_123456
Email: alice.private@example.test
Phone: +84-900-000-111
WSSE Password: TEST_WSSE_PASSWORD
Attachment marker: TEST_PRIVATE_DOCUMENT_CONTENT
~~~

Run requests through filters, the SOAP message factory, interceptors, endpoints, exception handlers, and test trace exporters. Then collect all output sinks and assert that canary secrets/PII **do not appear** in logs, trace attributes/events, SOAP Faults, HTTP responses, or metric labels.

### 11.2. Tests Must Cover XML Variations

- Namespace prefix changed from `wsse` to another prefix with the same namespace URI.
- Elements/attributes with whitespace, line breaks, nested nodes, or CDATA.
- HTTP Bearer and Cookie supplied in real headers.
- UsernameToken PasswordText/PasswordDigest, Nonce, and Created.
- X.509 BinarySecurityToken and KeyInfo.
- SOAP Fault with internal exception cause.
- MTOM attachment with sensitive filename/content.
- Invalid/malformed XML where parser exception contains input excerpts.
- Large or deeply nested requests so redaction does not cause DoS.

Do not only test regex helpers; test the entire pipeline with logging configurations and exporters resembling production.

### 11.3. Testing with JUnit and Logback ListAppender

Simple example verifying an event created through an allowlisted logger:

~~~java
@Test
void auditEventDoesNotContainCredentialOrPersonalData() {
    String token = "TEST_BEARER_SECRET_9f8c";
    String email = "alice.private@example.test";

    auditLogger.completed(
        "SubmitOrder",
        "c-test-001",
        "partner-17",
        200,
        84,
        1024,
        "SUCCESS");

    String renderedLogs = listAppender.list.toString();
    assertFalse(renderedLogs.contains(token));
    assertFalse(renderedLogs.contains(email));
    assertTrue(renderedLogs.contains("SubmitOrder"));
}
~~~

This is a skeleton; `listAppender` must be attached to the logger/appender in the test, and events must pass through the actual production encoder/layout. The test illustrates allowlisted metadata; add full-pipeline tests using raw SOAP fixtures containing canary values, then check all sinks. Do not assert only one appender if the app also sends telemetry to console, file, OTLP, or queues.

### 11.4. Negative Tests and Fail-Safe Behavior

- If the redaction component fails, **do not fall back to logging the raw request**.
- If a QName/field is unrecognized, drop the entire payload section from telemetry.
- If a correlation ID has an invalid format, generate a new internal ID; do not log the raw input.
- If an exception message contains a canary, do not append the verbatim exception to public logs.
- If a diagnostic projection exceeds the size limit, truncate by allowlisted fields or drop the sample; never slice raw bytes.
- Verify production configuration does not enable payload tracing/debugging outside an approval window.

## 12. Incident Response When Secrets/PII Are Logged

Discovering credentials in logs is a security incident, not merely a logger formatting tweak. Follow these steps in order:

1. **Containment:** lock down access to affected indices/files/traces, disable the faulty payload logging or exporter, and stop further ingestion.
2. **Classification:** determine data types, exposure timeframe, receiving systems/regions/backups/queues, and who had read access.
3. **Credential response:** revoke access/refresh tokens, rotate API keys/passwords/client secrets/certs or keys as appropriate; evaluate active sessions and downstream credentials.
4. **Data handling:** delete/expire records and copies per incident/legal process; if immutable backups cannot be deleted immediately, restrict restore/access and document expiry.
5. **Investigation:** use access audits to determine who viewed/exported the data; do not copy secrets into new tickets during investigation.
6. **Prevention:** fix source loggers, proxy/APM configs, exporter filters, and add canary regression tests.
7. **Communication:** notify security/privacy owners, data owners, and partners per organizational procedure; maintain timeline and remediation decisions.

Do not just delete log lines from a dashboard and consider the incident closed. Check index replicas, object storage, snapshots, collector buffers, SIEM exports, alert payloads, and support bundles.

### 12.1. When Must Credentials Be Rotated?

If an access token/password/API key/private key or password-equivalent was exposed in an unauthorized location, treat it as a credential compromise. Rotate/revoke based on credential type and reusability. For certificates, determine whether the private key was exposed or only the public certificate; public certificates/fingerprints are usually not equivalent to private key compromise, though policy should still be checked.

For PII/business confidential data, containment and deletion/access review are still required even if there are no credentials to revoke.

## 13. Production Checklist

### Logging

- Is there an event field allowlist per SOAP operation?
- Is raw SOAP Envelope/Body/attachment logging disabled by default in production?
- Are HTTP Authorization/Cookie/API keys and query secrets stripped at proxy, container, and app?
- Are exception messages/cause chains scrubbed or logged only as category/class/location?
- Does redaction failure fail closed?

### WS-Security and SOAP

- Are UsernameToken PasswordText/PasswordDigest, Nonce, BinarySecurityToken, KeyInfo, and Signature/Cipher values excluded from logs?
- Are private keys, keystore passwords, HSM PINs, and decrypted session keys excluded from logs/config dumps?
- Does redaction leave the real SOAP message untouched and signature verification intact?
- Do SOAP Faults contain only safe contract error codes/reasons/details?
- Are MTOM/SwA attachment contents and filenames protected?

### Tracing and Metrics

- Do trace attributes/baggage use an allowlist and contain no tokens/PII?
- Is external trace context validated; are trace IDs never used for authorization?
- Are metric labels free of customer/order/request IDs or arbitrary XML values?
- Do audit events have separate integrity, access, and retention controls?

### Storage and Operations

- Does log/trace storage enforce TLS, encryption at rest, RBAC, and access auditing?
- Is retention as short as operational needs allow; are backups/exports controlled too?
- Is there a production debugging procedure using correlation IDs and sanitized fixtures?
- Do canary tests run across the entire pipeline and all sinks?
- Is there a runbook for revoking/rotating credentials and handling telemetry copies?

## 14. Self-Check Exercises

**Exercise 1.** A SOAP request carries an HTTP Bearer token and PII in the Body. Why is masking in `@Endpoint` insufficient if the reverse proxy already logged all headers?

**Exercise 2.** Why is allowlisting log fields safer than logging the full XML and applying a regex blacklist?

**Exercise 3.** WS-Security `PasswordDigest` does not contain the raw password. Why should digest, Nonce, and Created still be redacted?

**Exercise 4.** An XML Signature is valid. Can you modify the DOM to remove PII and then continue processing that message? Why or why not?

**Exercise 5.** Distinguish redact, mask, truncate, tokenize, and pseudonymize. Which is appropriate for an active access token?

**Exercise 6.** Why is unsalted SHA-256 of email/phone insufficient for anonymization? When pseudonymous event joins are needed, how does HMAC help and what risks remain?

**Exercise 7.** Why can raw exception messages from WSS4J/HTTP clients leak data even if the application does not log the SOAP Body?

**Exercise 8.** Tracing baggage containing a customer email was propagated to three downstream services. Describe containment and prevention steps.

**Exercise 9.** A metric has an `orderId` label. What are the cardinality and privacy risks? Propose a replacement label.

**Exercise 10.** A client sends a correlation ID containing CR/LF and content mimicking a log entry. How should it be validated/normalized?

**Exercise 11.** When can a certificate fingerprint be logged? Which certificate fields/private material must never be logged?

**Exercise 12.** Production logs captured a refresh token. Outline containment, revoke/rotate, access audit, and replica/backup handling steps.

**Exercise 13.** Write a canary test proving tokens/PII do not appear in logs, trace spans, SOAP Faults, and metrics.

**Exercise 14.** A redaction library fails mid-request. How should the system fall back so debugging remains possible without emitting raw payloads?

**Exercise 15.** Design a support workflow for a partner encountering `InvalidSecurity` without asking them to send private keys, passwords, or full production SOAP Envelopes.

### Core Answer Hints

- **1–2:** Redaction must be applied at every hop; allowlisting minimizes the fields permitted to be emitted.
- **3–4:** Digest/nonce can be authentication material; mutating real XML can break signatures/canonicalization.
- **5–6:** Drop secrets completely; HMAC supports pseudonymous joins yet remains linkable data.
- **7–8:** Exceptions/baggage are telemetry sinks; scrub at the source and restrict propagation.
- **9–10:** Use operation/status buckets; validate length/charset and strip CR/LF for external IDs.
- **11–12:** Public cert fingerprints may be approved; credential/private key leaks require containment and rotation; delete copies too.
- **13–15:** Test the full pipeline and all sinks; fail closed; debug using correlation IDs, failure categories, timestamps, and sanitized fixtures.

## References

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — data never to log, sanitization, access, and retention.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — storage, rotation, and secrets management.
- [OWASP Logging Vocabulary Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Vocabulary_Cheat_Sheet.html) — classifying logging events and data.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — data/API risks and authorization.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — `traceparent`, `tracestate`, and propagation.
- [W3C Baggage](https://www.w3.org/TR/baggage/) — baggage propagation and tracing metadata limits.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — trace context, baggage, and propagation boundaries.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — span attributes/events and conventions.
- [Spring Web Services Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — SOAP message processing, interceptors, faults, and WS-Security.
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/) — HTTP authentication, security filters, and error handling.
- [OASIS WS-Security UsernameToken Profile 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-UsernameTokenProfile-v1.1.1-os.html) — UsernameToken and password digest semantics.

**Remember:** logs, traces, metrics, faults, and support bundles are all data stores. **Never log secrets**, use allowlists for metadata, pseudonymize PII when joins are required, never mutate real SOAP messages to redact, filter baggage/labels, enforce retention/access controls, and run canary tests across every sink. When secrets are found in logs, treat it as an incident: containment, revoke/rotate, access audit, and cleanup across replicas/backups.
