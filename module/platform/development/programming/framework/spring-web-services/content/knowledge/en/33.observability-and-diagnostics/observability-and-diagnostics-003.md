# Distinguishing Payload Logging from Full SOAP Envelope Logging

When operating a SOAP system, logging XML helps investigate integration issues: did the request have the right QName, which Headers did the endpoint receive, what action did the client send, what SOAP Fault did the server return, and do both systems understand the contract the same way. However, the more XML you log, the greater the risk of exposing personal data, business information, authentication tokens, and confidential data.

In Spring Web Services (Spring-WS), two scopes must be distinguished:

- **Payload logging** logs the business content inside the SOAP Body, typically the request/response XML of an operation.
- **Full SOAP Envelope logging** logs the entire Envelope including Header and Body. Depending on the capture mechanism, the logger may also record transport metadata or MIME attachments outside the XML Envelope.

Payload logging is suitable for checking business structure; Envelope logging is useful when investigating SOAP Headers, WS-Addressing, WS-Security, and interoperability. Do not enable full Envelope logging in production simply because it contains more information.

This lesson belongs to the **Observability and Diagnostics** chapter of the **SPRING_WEB_SERVICES** module. The goal is to choose the right data layer to log, mask sensitive data before logging, correlate logs with trace/request IDs, and control sampling, access permissions, retention, and performance impact.

> **Principle:** prioritize metadata and correlation first; only log XML when there is a specific diagnostic need, data has been classified, and redaction is in place. Logs must not become a secondary export channel for SOAP data.

## 1. What Parts Make Up a SOAP Message?

A SOAP message has an Envelope, consisting of an optional Header and a mandatory Body. A SOAP Fault also resides in the Body. Messages can carry MIME attachments via SwA/MTOM; attachments are not XML elements inside the Envelope.

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <soap:Header>
    <wsa:Action>https://example.test/orders/GetOrder</wsa:Action>
    <wsa:MessageID>urn:uuid:...</wsa:MessageID>
    <!-- WS-Security header may be present -->
  </soap:Header>
  <soap:Body>
    <ord:GetOrderRequest xmlns:ord="https://example.test/orders/v1">
      <ord:orderId>42</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

| Layer | Examples | Meaning |
| --- | --- | --- |
| Transport metadata | HTTP method, path, status, Content-Type | Transport |
| SOAP Envelope | Namespace, Header, Body | SOAP structure |
| SOAP Header | Action, MessageID, security token | Routing, addressing, security |
| SOAP Body | Request/response/Fault payload | Operation content |
| MIME attachments | Files, binary, MTOM parts | Data outside the XML Envelope |
| Runtime context | Trace ID, duration, retry count | Operations/observability |

Logging the full Envelope does not automatically mean MIME attachments were logged. That depends on the message factory, transport, and logger. Conversely, an HTTP wire dump may contain MIME boundaries, attachment headers, or binary data.

## 2. What Is Payload Logging?

The payload is the XML inside the SOAP Body. For example:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.test/orders/v1">
  <ord:orderId>42</ord:orderId>
</ord:GetOrderRequest>
```

Payload logging helps verify QName/namespace, elements/attributes, required fields, JAXB marshal/unmarshal, response mapping, and business validation errors. It usually does not show SOAP Headers, WS-Addressing Action/To/MessageID, WS-Security tokens/signatures, HTTP SOAPAction/Content-Type/Authorization, or TLS/connection timing.

Payloads can contain names, addresses, account numbers, payment references, documents, or free-text. "Body-only logging" does not mean "safe to log".

## 3. What Is Full SOAP Envelope Logging?

Full Envelope logging logs the SOAP Envelope including Header and Body:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <soap:Header>
    <wsa:Action>https://example.test/orders/GetOrder</wsa:Action>
    <wsa:MessageID>urn:uuid:masked-message-id</wsa:MessageID>
  </soap:Header>
  <soap:Body>
    <ord:GetOrderRequest xmlns:ord="https://example.test/orders/v1">
      <ord:orderId>42</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

Envelope logging is useful when investigating routing by SOAPAction/WS-Addressing, security interceptor failures, custom Headers, mustUnderstand/role, SOAP version mismatches, and Fault details. Headers may contain UsernameToken, BinarySecurityToken, nonce, certificate metadata, signatures, timestamps, and tenant identity. Therefore, Envelope logging requires XML-structure-aware redaction and stricter controls.

## 4. Comparing Payload and Envelope Logging

| Criterion | Payload-only | Full Envelope |
| --- | --- | --- |
| SOAP Body | Yes | Yes |
| SOAP Header | No | Yes |
| WS-Addressing | No, unless captured separately | Yes if inside Envelope |
| WS-Security header | No | May be present; must mask |
| HTTP headers | Not included automatically | Not included automatically |
| MIME attachments | Not included automatically | Not included automatically if logger only serializes Envelope |
| Serialization cost | Usually lower | Usually higher |
| Secret exposure risk | Yes | Higher due to Header |
| Used for | Debugging payload/schema | Investigating headers/protocol/security |

Use clear field names like **soap.payload.redacted**, **soap.envelope.redacted**, or **soap.header.metadata**. Never label a log that only records the Body as "full SOAP request".

## 5. Metadata-First: Record What You Need Before XML

Many production issues can be isolated without storing payloads.

| Field | Example | Purpose |
| --- | --- | --- |
| timestamp | UTC | Event ordering |
| service/operation | orders/GetOrder | Identify operation |
| direction | inbound/outbound | Message direction |
| destination group | partner-orders | Logical target |
| SOAP version | 1.1/1.2 | Binding diagnostics |
| HTTP status | 200/500/401/415 | Transport result |
| Content-Type | text/xml | Media type |
| action | Normalized URI | Routing |
| correlation ID | Opaque ID | Pair request/response |
| trace/span ID | Trace context | Distributed tracing |
| duration | Milliseconds | Latency |
| outcome | success/fault/timeout | Classification |
| fault code | Sender/Receiver | Fault diagnostics |
| contract version | orders-v2 | Schema cross-reference |
| retry attempt | 1/2/3 | Retry investigation |

You do not need to log the Body to record these fields. Metadata must also have bounded cardinality; do not put customer IDs or raw URLs containing tenant parameters into metric labels.

## 6. Choosing a Logging Mechanism in Spring-WS

Spring-WS provides logging/tracing across different layers; specific configuration depends on version and transport:

1. **Message/transport tracing:** logging framework can record message traces by category and log level. Verify whether the logger in your version logs requests, responses, or both.
2. **EndpointInterceptor:** logs metadata before/after endpoint processing.
3. **ClientInterceptor:** logs outbound/inbound metadata around `WebServiceTemplate`.
4. **HTTP client instrumentation:** logs HTTP status, allowlisted headers, duration, and connection metrics.
5. **Custom message logging layer:** when XML-aware redaction, size limits, or custom policies are required.

Do not assume enabling `DEBUG` on a broad package only logs payloads. Some loggers may log the Envelope/message bytes. Test with a fake token in a test environment, inspect actual output, and only then use real data.

## 7. Metadata Logging with EndpointInterceptor

A server-side `EndpointInterceptor` can log metadata in lifecycle callbacks. APIs for reading payload/header vary by Spring-WS version; avoid serializing the entire message just to obtain the operation name.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public class SoapMetadataInterceptor implements EndpointInterceptor {
    private static final Logger log =
            LoggerFactory.getLogger(SoapMetadataInterceptor.class);

    @Override
    public boolean handleRequest(MessageContext messageContext, Object endpoint) {
        log.info("soap.inbound stage=request");
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext messageContext, Object endpoint) {
        log.info("soap.inbound stage=response");
        return true;
    }

    @Override
    public boolean handleFault(MessageContext messageContext, Object endpoint) {
        log.warn("soap.inbound stage=fault");
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext messageContext, Object endpoint, Exception ex) {
        if (ex != null) {
            log.warn("soap.inbound result=exception type={}",
                    ex.getClass().getSimpleName());
        }
    }
}
```

This is an illustrative skeleton; imports/callback signatures must match the project's Spring-WS API. A production version adds correlation ID, operation, and elapsed time from verified context. Never log the entire `MessageContext` or exception messages if they contain payloads/credentials.

## 8. Client-Side Metadata Logging with ClientInterceptor

`ClientInterceptor` covers the lifecycle of sending requests and receiving responses/Faults. It can be used to link outbound calls with a correlation ID.

```java
public class SoapClientMetadataInterceptor implements ClientInterceptor {
    @Override
    public boolean handleRequest(MessageContext messageContext) {
        // Log operation/correlation metadata only.
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext messageContext) {
        // Log response outcome and duration.
        return true;
    }

    @Override
    public boolean handleFault(MessageContext messageContext) {
        // Log fault category after redaction.
        return true;
    }

    @Override
    public void afterCompletion(MessageContext messageContext, Exception ex) {
        // Finish client span; do not serialize raw message here.
    }
}
```

This is pseudocode; verify interface signatures against your Spring-WS version. A client interceptor cannot necessarily see HTTP headers/TLS timing; those belong to the sender/HTTP client instrumentation.

## 9. Envelope Logging Needs Its Own Mechanism

When both Header and Body are needed, use a message tracer/logger confirmed to log the Envelope or a custom capture mechanism. Before enabling, answer:
- Capture before or after WS-Security processing?
- Have signatures/encryption already been applied?
- Which Headers contain tokens/PII?
- Does it capture outbound plaintext before encryption?
- Does it capture decrypted inbound content?
- Do Fault details contain stack traces/internal data?
- Do attachments enter the log stream?
- Could XML be truncated mid-document?

Capture placement affects content. A logger before the security interceptor may see encrypted XML; a logger after decryption may see plaintext. Both require threat analysis.

## 10. WS-Security: Fields That Must Never Be Logged Verbatim

WS-Security Headers may contain UsernameToken/password digests, Nonce/Created, BinarySecurityToken, SecurityTokenReference, KeyIdentifier, SignatureValue, DigestValue, EncryptedKey, EncryptedData, and timestamps.

Never log passwords, tokens, signature material, or private keys. A public certificate is not a private key, but its subject/issuer/serial can be identifying; if needed, log only policy-approved fingerprints/identifiers.

When XML Signature verification is active, masking the message directly invalidates the signature. **Redact a copy dedicated to logging**, never modify the message being processed. Keep the original untouched in the request processing path and never mutate it before endpoint/security processing.

## 11. Redaction Based on XML Structure

Regex across raw XML can match the wrong namespace/prefix, delete unintended elements with the same local name, miss CDATA/attributes/nested tokens, or produce malformed XML.

Redaction workflow:
1. Parse a copy of the XML using a hardened parser.
2. Select nodes by namespace URI + local name or namespace-aware XPath.
3. Replace text/attributes with a `[REDACTED]` marker.
4. Use an allowlist of retained fields plus a supplementary denylist.
5. Enforce depth, size, and processing time limits.
6. Serialize the masked copy.
7. If redaction fails, drop the payload and log `redaction_failed=true` metadata.
8. Never fall back to raw XML.

Example:

```xml
<!-- Before -->
<sec:UsernameToken xmlns:sec="urn:example:security">
  <sec:Username>partner-user</sec:Username>
  <sec:Password>very-secret</sec:Password>
</sec:UsernameToken>

<!-- Redacted log copy -->
<sec:UsernameToken xmlns:sec="urn:example:security">
  <sec:Username>[REDACTED]</sec:Username>
  <sec:Password>[REDACTED]</sec:Password>
</sec:UsernameToken>
```

Apply the policy to Body, Header, Fault detail, attributes, attachment metadata, and classified custom fields.

## 12. PII and Business Data in the Body

The SOAP Body may contain names, addresses, emails, phone numbers, customer/account/order IDs, prices, payment references, contracts, documents, business notes, or restricted data.

Classify fields at the contract/domain layer. When debugging structure, log field names, data types, lengths, or an appropriate hash instead of raw values. Hashed identifiers can still link back to the same subject; they do not automatically make data anonymous. If pseudonymization is required, use a secret/salt and proper policy.

## 13. Allowlist and Denylist

| Approach | Advantage | Risk |
| --- | --- | --- |
| Allowlist fields to log | New schema fields are not exposed by default | May miss debugging data |
| Denylist fields to mask | Easy to get started | New schema versions may add unlisted secrets |

An allowlist is recommended for production payload capture; a denylist serves as defense-in-depth. For Headers/security, default to logging no token/certificate contents. For the Body, retain only non-sensitive fields approved by the owner.

Every new contract version requires a redaction policy review. Free-text fields such as comment/description/notes often contain unpredictable data.

## 14. Sampling, Size Limits, and Retention

Not every request needs XML logged:
- Capture only in test profiles or time-bounded diagnostic flags.
- Low sampling for the success path; increase under control during incidents.
- Error-based sampling must still apply redaction since Faults can contain sensitive data.
- Enforce byte limits on payloads/Envelopes.
- Truncate safely after redaction and mark `truncated=true`.
- Never write binary attachments into application logs.
- Use short retention and least-privilege access.
- Maintain deletion/hold procedures and access auditing.

Truncating XML via substring can produce malformed fragments. If valid XML is required, truncate by node or log only size metadata and present elements. Never truncate before redaction and assume the discarded portion contained no secrets.

## 15. Separating Audit Logs from Diagnostic Logs

Do not use raw SOAP Envelopes as audit records.

| Log Type | Content | Requirements |
| --- | --- | --- |
| Audit | Actor, action, resource, outcome, timestamp | Integrity/access/retention |
| Diagnostic | Operation, duration, status, trace/correlation | Searchability, bounded cardinality |
| Payload sample | Redacted XML | Sampling, size limit, short retention |
| Security event | Auth/signature/trust result | No secrets, access audited |
| Transport metric | Latency, pool/status/timeout | No payload |

Audit logs need a stable event schema. If payload evidence is required, use a dedicated evidence store with encryption/access/audit controls; do not push it into application logs.

## 16. Correlation ID and Trace Context

When a client sends a SOAP request, generate or propagate a correlation ID according to policy. You may use HTTP trace headers, WS-Addressing MessageID, or a custom SOAP Header; these three values do not necessarily hold the same ID.

Logs can link the inbound HTTP request ID, MessageID/RelatesTo, outbound partner call ID, W3C trace/span context, retry attempt, and contract version.

Never blindly trust a correlation ID from an external caller; validate length/format, sanitize it, and keep internal trace IDs separate. Never use an external ID as a log format string.

## 17. Logging Failures Must Not Break SOAP Processing

Errors in a diagnostic logger/parser/redactor should generally not fail business requests; however, never fall back to logging raw sensitive XML.

- Redaction exception: drop the payload, log metadata + `redaction_failed`.
- Logging queue full: drop/sample with a metric, never block indefinitely.
- Log backend down: do not stall SOAP threads for long.
- Bounded buffer and async appender with a backpressure policy.
- Security audit events may require a separate durable path; do not share the debug log drop policy.
- Avoid recursive logging when an appender fails.

Verify that loggers do not lose the response or mask the original exception. A logging error must never replace a business error.

## 18. Configuration by Environment

| Environment | Payload Logging | Envelope Logging |
| --- | --- | --- |
| Local development | Can be enabled with synthetic data | Can be enabled to learn the protocol |
| CI/integration | Limited capture, fake data | Enable to inspect Headers/versions when needed |
| Staging | Off by default or redacted/sampled | Controlled diagnostic window |
| Production | Metadata-first, XML opt-in | Off by default; incident-only |

Do not leave package-wide `DEBUG` enabled permanently in production. A diagnostic window must specify partner/operation/trace scope, expiry, sampling, redaction, access control, byte limit, and a post-incident disable/verification step.

## 19. Structured Log Event Examples

Instead of the raw Envelope, log metadata:

```json
{
  "event": "soap.client.exchange",
  "service": "orders",
  "operation": "GetOrder",
  "direction": "outbound",
  "soapVersion": "1.2",
  "contentType": "application/soap+xml",
  "action": "https://example.test/orders/GetOrder",
  "correlationId": "7bb4...masked",
  "traceId": "0af7...masked",
  "contractVersion": "orders-v2",
  "durationMs": 184,
  "httpStatus": 200,
  "outcome": "success",
  "payloadCaptured": false
}
```

This is an illustrative schema. Normalize action/URI and avoid query strings containing secrets; never place correlation/customer IDs into high-cardinality metric labels.

If capturing payload, record capture metadata separately:

```json
{
  "event": "soap.message.capture",
  "scope": "payload",
  "redacted": true,
  "truncated": false,
  "bytes": 836,
  "redactionPolicyVersion": "orders-log-policy-v3",
  "captureReason": "incident-sample"
}
```

Raw XML should not appear in default event metadata.

## 20. Testing Loggers and Redaction

Use a canary value such as `SECRET_CANARY_123` and verify the canary never appears in log output. Test Body, Header tokens/passwords, attributes, Fault details, alternate prefixes, CDATA, attachment metadata, exception messages, and HTTP headers.

Do not only test the redactor helper; test around the interceptor/logger to ensure no other logger records the raw message.

## 21. 40-Case Test Matrix for Payload and Envelope Logging

| Code | Scenario | Result to Verify |
| --- | --- | --- |
| O01 | Payload logging enabled | Body only per scope |
| O02 | Envelope logging enabled | Header and Body captured |
| O03 | Metadata-only mode | No XML content |
| O04 | WS-Addressing Action in Envelope | Header metadata accurate |
| O05 | Payload-only mode | SOAP Header not exposed |
| O06 | UsernameToken in Header | Username/password masked or omitted |
| O07 | BinarySecurityToken | Raw token/certificate not logged |
| O08 | SignatureValue/DigestValue | Cryptographic material not logged |
| O09 | Custom Header with PII | Redaction applied |
| O10 | Body with customer name/email | Sensitive fields masked |
| O11 | Account/payment reference | Fields masked per policy |
| O12 | Free-text notes with canary | Canary does not appear |
| O13 | Sensitive XML attribute | Attribute redacted |
| O14 | Namespace prefix changed | Redaction still works |
| O15 | Different namespace, same local name | Wrong namespace not masked |
| O16 | Nested secret element | Deep redaction accurate |
| O17 | CDATA containing secret | Secret does not leak to logs |
| O18 | Fault detail with PII/stack | Detail sanitized |
| O19 | MIME attachment | Binary not dumped |
| O20 | Sensitive attachment filename | Metadata masked |
| O21 | XML exceeds size limit | Truncated/dropped per policy |
| O22 | Truncation mid-element | Dangerous fragment not emitted |
| O23 | Redactor throws exception | No fallback to raw XML |
| O24 | Malformed XML | Safe metadata/error category |
| O25 | Logging backend unavailable | SOAP flow does not block indefinitely |
| O26 | Async queue full | Drop/sample + metric |
| O27 | Unexpected DEBUG level | Caught by config test |
| O28 | Production profile | Envelope capture off by default |
| O29 | Diagnostic flag expired | Capture stops automatically |
| O30 | Success sampling | Rate within limit |
| O31 | Error sampling | Fault payload still redacted |
| O32 | External correlation ID | Length/format sanitized |
| O33 | Trace ID and WS-A MessageID | Properly linked, distinct meanings kept |
| O34 | HTTP Authorization | Credentials not logged |
| O35 | Content-Type/action metadata | Allowlisted metadata only |
| O36 | Concurrent SOAP calls | Payloads not mixed |
| O37 | Logging increases latency | Overhead measured/bounded |
| O38 | Audit event | Does not use raw Envelope |
| O39 | Retention expiry | Expired data deleted |
| O40 | Access audit | Access to diagnostic payload recorded |

## 22. Diagnosing Missing Log Information or Data Exposure

| Symptom | Possible Cause | Investigation |
| --- | --- | --- |
| Body present but Action missing | Payload-only logger | Add limited metadata/header capture |
| Envelope misses HTTP SOAPAction | Logger is at message layer | Add transport instrumentation |
| Attachments not visible | Logger only serializes Envelope | Check MIME capture |
| Token appears in logs | Redaction missing security nodes | Disable capture, run credential incident, fix policy |
| Different prefix breaks masking | Regex/string matching | Namespace-aware parser |
| Malformed XML logs | Mutating original message/serialization bug | Redact a copy |
| Payload logging causes timeouts | Synchronous IO/serialization | Async bounded logger, size limit |
| SOAP calls fail when backend down | Logging exception propagates | Isolate diagnostic path |
| Cannot correlate request/response | ID not propagated | Trace/MessageID/client interceptor |
| Long-term DEBUG in production | Missing expiry guardrail | Diagnostic flag TTL |
| Metric cardinality spikes | ID/URL placed in tags | Normalize/aggregate |
| Audit lacks evidence | Diagnostic log used as audit | Dedicated audit event |

Investigation procedure:
1. Determine whether the logger captures transport, Envelope, Header, or Body.
2. Record operation/version before dumping raw XML.
3. Check WS-Addressing and correlation metadata.
4. Capture a synthetic fixture through the exact logger.
5. Verify redaction using canary values.
6. Check backend/queue/latency and sampling.
7. Identify the attachment capture layer.
8. Disable or restrict capture if secrets are detected.
9. Fix policy and add regression tests.
10. Audit retention/access logs after the incident.

## 23. Exercise: Investigating an Action Error Without Leaking WS-Security Tokens

**Context:** A partner reports that GetOrder is not being routed. Payload-only logs show the Body has the right QName, but Action is missing. The team enabled full Envelope DEBUG in production and discovered the logs contained UsernameToken and BinarySecurityToken.

**Task:** Propose an observability plan to investigate without continuing to store secrets.

**Solution:**
1. Disable uncontrolled full Envelope capture and verify no logger writes raw security Headers.
2. Retain metadata events for operation, SOAP version, Content-Type, HTTP SOAPAction, WS-Addressing Action, destination, status, and correlation ID.
3. If Header XML inspection is necessary, produce a redacted copy using a namespace-aware parser; mask UsernameToken, BinarySecurityToken, SignatureValue, DigestValue, and sensitive custom headers.
4. Capture a synthetic request to verify the logger writes only within scope.
5. Compare SOAPAction, the `action` parameter if SOAP 1.2, `wsa:Action`, and Body QName against WSDL/endpoint mappings.
6. Assert no business side effects occur on action mismatch.
7. Check that proxies do not drop/rewrite Content-Type/action.
8. If tokens were likely exposed in broad logs, handle under the credential/certificate incident procedure.
9. Scope the diagnostic flag by operation/correlation, expiry, and sampling.
10. Disable capture after investigation; verify access/retention.

**Acceptance criteria:** Action mismatch is identified; token/certificate material does not appear; diagnostic events suffice to link request/response; logging does not alter SOAP processing.

## 24. Checklist for Implementing Safe SOAP Logging

1. **Distinguish payload, Envelope, transport headers, and MIME attachments** in loggers/events.
2. **Prioritize metadata-first** for production.
3. **Enable payload/Envelope capture only with clear purpose, scope, and expiry**.
4. **Never log WS-Security tokens, passwords, signature values, or private keys**.
5. **Redact XML on a copy**, never mutate the message being processed.
6. **Use a namespace-aware parser**, not simple regex for XML security fields.
7. **Apply policy to Body, Header, Fault, attributes, and attachment metadata**.
8. **Use an allowlist for production fields**; review on new schemas/versions.
9. **Limit payload size, sampling, and retention**.
10. **Never dump binary attachments into application logs**.
11. **Sanitize correlation IDs and action URIs** from external input.
12. **Separate audit, diagnostic, security events, and metrics**.
13. **Drop payload on redaction failure**; logging failures must never fail SOAP requests.
14. **Use bounded async logging**, never block indefinitely.
15. **Test canary secrets** across the entire interceptor/logger chain.
16. **Verify production profiles do not enable broad DEBUG/message tracing**.
17. **Protect log stores with least privilege, encryption, and access audits**.
18. **Enforce retention/deletion policies**.
19. **Monitor logging overhead and queue saturation**.
20. **Separate HTTP SOAPAction from WS-Addressing Action** when investigating routing.
21. **Capture raw wire data only during controlled diagnostic windows**.
22. **Synchronize redaction policies with WSDL/contract versions**.
23. **Record payload capture status/truncated/redaction policy version**.
24. **After an incident, disable flags and verify expired data cleanup**.

**Conclusion:** Payload logging answers questions about operation content; full Envelope logging adds SOAP Headers to investigate actions, addressing, and WS-Security. However, the Envelope can contain tokens, certificates, signatures, and sensitive metadata, while the Body also holds PII/business data. With Spring-WS, start from metadata/correlation, use redacted payload capture when needed, and open Envelope capture only within a time-bounded scope. Redaction must be based on XML structure, applied to a copy, with size/sampling/retention controls and fail-safe behavior. Operations teams get sufficient diagnostic signals without turning logs into an uncontrolled copy of SOAP traffic.
