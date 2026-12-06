# Impact of Interceptors on Streaming, Signatures, and Sensitive Data

> **Chapter:** Interceptors  
> **Scope:** SPRING_WEB_SERVICES — contract-first SOAP service development with Spring Web Services (Spring-WS), spanning XSD/WSDL, JAXB/OXM, endpoints and SOAP clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise integration testing.

## 1. Objective: Observing Messages Without Breaking the Contract

A SOAP interceptor can inspect, record, or transform messages on endpoint ingress/egress. This makes it valuable for validation, security, tracing, and cross-cutting policies. However, seemingly harmless actions—"reading the SOAP Body to log it," "grabbing the XML string to measure size," "tweaking a header for easier debugging"—can break **streaming**, invalidate **XML signatures**, or expose **sensitive data**.

In Spring-WS, distinguish at least three concerns:

1. **Streaming:** is the message already buffered in memory, or are parts still read/written via streams? Does the interceptor force materialization into a DOM or byte array?
2. **Integrity and security:** is the message signed, encrypted, and verified per WS-Security? Does an alteration to Body/Header prevent the recipient from verifying signatures?
3. **Privacy and operational security:** do loggers, tracers, metrics, or exception handlers accidentally capture tokens, customer records, personal data, attachments, or private keys?

After this lesson, you will be able to:

- Understand where `EndpointInterceptor` and `ClientInterceptor` sit in the pipeline.
- Distinguish "can read `Source`" from "can read multiple times without breaking streaming."
- Understand why SOAP Signatures/XML Encryption must follow strict ordering and agreed policies.
- Write an interceptor that collects **safe metadata** without logging the SOAP Body.
- Design logging/redaction, resource limits, and tests covering MTOM/XOP and WS-Security.
- Prove via tests that an interceptor never corrupts SOAP responses, signatures, or client interoperability.

**General principle:** the closer an interceptor gets to SOAP contents, the stricter the contract it needs regarding **execution timing, authentication state, memory cost, and permitted retention**.

## 2. Position of Interceptors in Spring-WS

Spring-WS receives SOAP over transport, typically `MessageDispatcherServlet` over HTTP, then uses `MessageDispatcher` to locate an endpoint and process it. `EndpointInterceptor` applies around endpoint invocation according to the mapping/interceptor chain configuration.

~~~mermaid
flowchart TD
    Client["SOAP client"]
    Http["HTTP / TLS / proxy"]
    Factory["SOAP message factory / parsing"]
    Mapping["EndpointMapping: payload QName / action"]
    Chain["EndpointInterceptor chain"]
    Adapter["EndpointAdapter / JAXB-OXM"]
    Endpoint["&#64;Endpoint"]
    Business["Business service"]
    Client --> Http --> Factory --> Mapping --> Chain --> Adapter --> Endpoint --> Business
    Business --> Endpoint --> Adapter --> Chain --> Factory --> Http --> Client
    Factory -. "Error before mapping" .-> Fault["Protocol/transport Fault or HTTP error"]
    Chain -. "Validation / security Fault" .-> Fault
~~~

This diagram illustrates responsibilities, not a guaranteed internal order across all Spring-WS/message factory versions. In particular, non-well-formed XML or unsupported SOAP versions may be rejected **before endpoint interceptors run**.

### 2.1. Key Callbacks

With `org.springframework.ws.server.EndpointInterceptor`, standard steps include:

| Callback | Contract-Level Meaning | Things to Keep in Mind |
|---|---|---|
| `handleRequest(MessageContext, Object endpoint)` | Before invoking the mapped endpoint | Returning `false` stops continuing the chain/invoking endpoint |
| `handleResponse(MessageContext, Object endpoint)` | Runs when a normal SOAP response exists | Not guaranteed on error/no-response paths |
| `handleFault(MessageContext, Object endpoint)` | Runs when the response is a SOAP Fault | Not all parser/transport errors reach here |
| `afterCompletion(MessageContext, Object endpoint, Exception ex)` | Cleanup/logging after endpoint processing per framework contract | Do not treat as a substitute for closing streams/resources at every layer |

Some versions offer adapters with default methods or convenience classes, so check the Javadoc for **your exact version** of `EndpointInterceptor`. Methods can throw `Exception` and should not blindly swallow errors.

On the client side, Spring-WS provides `ClientInterceptor` in `WebServiceTemplate`, though its **lifecycle and callback parameters are not identical** to server interceptors. Never copy a server class verbatim to the client.

### 2.2. Interceptors Differ from Servlet Filters

| Mechanism | Processing Layer | What Data Does It Usually See? |
|---|---|---|
| Servlet filter | HTTP transport | URL, headers, content length, raw body if explicitly read |
| SOAP message factory | SOAP message construction | SOAP Envelope and MIME/MTOM per implementation |
| Endpoint mapping | Spring-WS dispatch | Payload root QName, SOAPAction, or WS-Addressing Action |
| Endpoint interceptor | Wraps handler after mapping | `MessageContext` and `WebServiceMessage` |
| JAXB/OXM adapter | Converts XML payload ↔ Java | Object model derived from XSD |
| Business service | Business logic | Controlled DTOs/domain models |
| Client interceptor | `WebServiceTemplate` side | Outbound/inbound SOAP messages during marshalling/send/receive |

A filter reading the raw request body to log it can consume `ServletInputStream` before the Spring-WS parser receives it. An `EndpointInterceptor` reading a parsed `SoapMessage` can still trigger buffering, serialization, or attachment reads. **No layer is automatically safe for logging full payloads.**

## 3. Streaming: Not Every Message Can Be Read Multiple Times

### 3.1. Concept of Streaming

**Streaming** means processing data sequentially without forcing the entire content into memory simultaneously. In SOAP, distinguish:

- HTTP request/response streams from transport.
- XML parsers/serializers (SAX, StAX, DOM, or intermediate trees).
- SOAP message implementations, which may build a full model or stream on demand.
- MIME attachments/MTOM, which may stream, spool to disk, or sit in RAM.
- Interceptors/adapters requiring conversion of the entire message into an XML string, DOM, or byte array.

Never claim "using `Source` = streaming" or "enabling MTOM = zero-copy." `Source` is only a JAXP abstraction; `DOMSource` already holds a DOM tree, while `StreamSource` may wrap a single-read stream. Actual behavior depends on the SOAP message factory and execution path.

### 3.2. Anti-Pattern: Serializing the Entire Message Just for Debugging

The following example **must not be deployed** in production:

~~~java
// Dangerous example: shown solely to illustrate what NOT to do.
ByteArrayOutputStream buffer = new ByteArrayOutputStream();
messageContext.getRequest().writeTo(buffer);
String xml = buffer.toString(StandardCharsets.UTF_8);
logger.info("SOAP request: {}", xml);
~~~

Risks:

1. `writeTo(...)` can force the entire message to be serialized or materialized.
2. `ByteArrayOutputStream` holds an extra byte copy on the heap; converting to `String` creates another copy, often larger.
3. With SOAP attachments, serializing can alter MIME part reading/writing behavior or add heavy I/O; re-readability depends on the implementation.
4. Tokens, signatures, personal data, and sensitive XML all end up in logs.
5. Under large requests, memory pressure, GC pauses, and OOM risks spike sharply.

Even when a message factory allows repeated serialization, **the cost remains**. If streams/attachments are single-read, debug reads can leave the endpoint or client with an incomplete message.

### 3.3. Decision Table

| Interceptor Action | Likely to Break Streaming? | Can Expose Sensitive Data? |
|---|---|---|
| Log fixed operation name, outcome, and duration | Low, if payload is untouched | Lower; still bound metadata |
| Read payload as full DOM | Can materialize entire XML | Yes if logged or retained long |
| Call `writeTo(ByteArrayOutputStream)` | Can spike memory/serialization I/O | Very high if buffer is logged |
| Hash raw SOAP payload | May require reading or buffering every byte | May expose fingerprints/correlation depending on goal |
| Read MIME attachment to detect file type | May consume stream or spool extra files | Yes if filenames or MIME parts are logged |
| Add new header unrelated to signatures | May require mutating SOAP model | Integrity/policy risk if unagreed |
| Read HTTP content length (if present) via trusted transport | Usually skips reading body | Metadata only; length is not decoded size |

**Takeaway:** collect only essential metadata. When payloads must be read for validation/security, use dedicated components and verify exact parsing/streaming behavior.

## 4. Interceptors and Memory: Why One Read Can Become Many Copies

Suppose a SOAP request contains 20 MiB of Base64-encoded XML. On the wire, Base64 adds roughly 33% overhead over raw bytes before counting XML tags. When logging raw payloads:

~~~text
HTTP/MIME bytes
      ↓
SOAP parser/model
      ↓
serialization into byte[]
      ↓
String for logger
      ↓
async logging queue / log encoder
      ↓
log storage / indexing
~~~

Multiple copies can coexist in memory simultaneously. In Java `String`s, actual footprint depends on characters/JVM; avoid citing one fixed multiplier. In principle, however, **large copies accumulate across layers**, and concurrency multiplies the impact.

### 4.1. A Problem Operators Often Overlook

Suppose a server receives 100 concurrent requests, each carrying a large binary document. If an interceptor buffers the entire body to compare request/response or log on errors, memory spikes dramatically even if the business service reads only one field.

Verify:

- Peak concurrent request rate and p95/p99 payload sizes.
- Heap/direct memory/spool files and disk limits.
- Multipart limits, MIME part counts, and decoded Base64 sizes.
- How many times XML is parsed/serialized/canonicalized when WS-Security and validation run.
- Logging queues/backpressure; async loggers do not eliminate initial string allocation cost.
- GC pauses, allocation rate, latency, and stream hold times.

Quantitative behavior depends on implementation and workload; benchmark the **real execution path** instead of assuming "streaming" from a class name.

## 5. MTOM/XOP: Attachments Can Lose Streaming Benefits Because of Interceptors

### 5.1. Inline Base64 vs. MTOM on the Wire

In contract-first XSDs, binary elements are often declared as:

~~~xml
<xs:element name="signedDocument"
            type="xs:base64Binary"
            minOccurs="0"
            xmlns:xs="http://www.w3.org/2001/XMLSchema"/>
~~~

Sent inline, the XML Body carries Base64 text. When both sides support **MTOM/XOP**, binary bytes are packaged as MIME parts while SOAP XML references them with `xop:Include`:

~~~xml
<d:signedDocument
    xmlns:d="urn:example:documents:v1"
    xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <xop:Include href="cid:attachment-001@example.test"/>
</d:signedDocument>
~~~

This is an **XML fragment of an MTOM-optimized SOAP package**, not a standalone SOAP request sendable with `Content-Type: text/xml`. Real wire transport includes MIME boundaries, root parts, and binary parts.

An interceptor can disrupt MTOM by:

- Calling methods that write/serialize the entire message to a byte array for observation.
- Manipulating XML as strings or replacing `xop:Include` without understanding MIME packaging.
- Reading a `DataHandler` or attachment `InputStream` to hash it when **it cannot be re-read**.
- Copying the SOAP message while dropping MIME attachments or Content-IDs.
- Touching `Content-Type`/boundaries inconsistently with the message factory.

Even `DataHandler` or `byte[]` in a JAXB model does not guarantee end-to-end streaming. Runtimes can materialize bytes during marshalling, signing, encryption, validation, or logging.

### 5.2. Checklist for Interceptors Encountering Binaries

| Item | Verification Question |
|---|---|
| Original bytes | Do received bytes match sent bytes? Verify checksums in tests |
| MIME | Are parts, Content-IDs, Content-Types, and boundaries still valid? |
| MTOM optimization | Do binaries still travel as attachments or get inlined? Is that permitted by contract/policy? |
| Streaming | Does peak memory avoid scaling linearly with attachment sizes due to interceptors? |
| Cleanup | Are temp files/streams closed, deleted, and cleaned up on errors? |
| Security | Do signatures, encryption, and attachment protection profiles stay intact? |
| Limits | Does the server reject oversized attachments even when raw XML is tiny? |

Never log caller-supplied filenames unvalidated: filenames can carry personal data, control characters, newlines, or sensitive info. For observability, record **bucketed size**, part count, and safety check outcomes—never raw contents.

### 5.3. SOAP Contract Integration Example

Suppose an endpoint accepts:

~~~xml
<d:UploadDocumentRequest xmlns:d="urn:example:documents:v1">
  <d:documentId>DOC-1001</d:documentId>
  <d:content>...</d:content>
</d:UploadDocumentRequest>
~~~

On the wire, `content` can be inline Base64 or MTOM-optimized if binding and stack support it. An interceptor checking `documentId` does not necessarily need to read `content`. When `content` is large, a lower-impact approach is:

1. Configure XSD validation, authentication, authorization, and size limits per policy.
2. Capture only system-**permitted** metadata for metrics/tracing.
3. Delegate byte/file-type/hash checks to a stream-aware component with strict limits and cleanup.
4. Test directly against real MTOM requests rather than treating small XML string tests as proof.

## 6. XML Signatures: Integrity Depends on Signed Content

### 6.1. An XML Signature Is Not Decorative Metadata

WS-Security uses **XML Signatures** to sign the SOAP Body, selected SOAP Headers, and references per security policy. Signatures hold `SignedInfo`, `Reference URI`, digests, transforms/canonicalization, algorithms, and `SignatureValue`.

Illustrative SOAP Header fragment—**not a valid usable signature**:

~~~xml
<wsse:Security
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <ds:Signature>
    <ds:SignedInfo>
      <!-- Canonicalization, SignatureMethod, and References -->
    </ds:SignedInfo>
    <!-- SignatureValue and KeyInfo -->
  </ds:Signature>
</wsse:Security>
~~~

This is only a structural outline: real signatures need valid `SignedInfo`, `SignatureValue`, and references generated/verified by a configured **WS-Security/XML Signature library**, never hand-crafted XML.

### 6.2. How Can an Interceptor Break a Signature?

A SOAP interceptor can:

- Add/remove elements or attributes inside **signed sections**.
- Alter namespace declarations, prefixes, or whitespace significant to the canonicalization/transform.
- Re-serialize the message in a way that alters the representation covered by reference digests.
- Change `wsu:Id`, `Id`, or reference identifiers locating signed elements.
- Strip `wsse:Security`, `ds:Signature`, or signed SOAP Headers.
- Touch signed attachments, changing bytes or MIME part references.
- Relocate elements so reference/ID verification no longer resolves the right node.

The typical result is a **digest mismatch** or failed Signature verification—though not **every** textual XML difference breaks a signature. XML Signatures apply canonicalization and transforms; edits outside referenced subtrees or excluded by transforms might not alter digests. **Inspect your actual policy, reference list, and canonicalization rules.**

### 6.3. "Log Then Re-Serialize Plain XML" Is Not Guaranteed Harmless

Suppose an interceptor receives signed XML, parses a DOM, normalizes whitespace, and re-serializes. Even though the developer "did not change business values," signed nodes, namespaces, or whitespace may change.

Illustrative example:

~~~xml
<ord:amount xmlns:ord="urn:example:orders:v1">100.00</ord:amount>
~~~

You cannot arbitrarily turn it into:

~~~xml
<ord:amount xmlns:ord="urn:example:orders:v1">100</ord:amount>
~~~

claiming it is "the same decimal value." Under XSD, both represent the same number; under XML Signature, changing text nodes changes the digest. Likewise, rewriting `dateTime` from `+07:00` to `Z` preserves the instant yet **changes signed bytes**.

**This is the distinction between semantic equality of business data and integrity of signed XML.** JAXB adapters, normalization interceptors, or "XML sanitizers" must sit at the right stage and never arbitrarily rewrite messages after signing.

### 6.4. Canonicalization Does Not Permit Arbitrary XML Edits

Canonical XML normalizes only aspects specified by the standard; it does **not** make signatures "immune to arbitrary DOM edits." For example:

- Editing text in a referenced node changes its digest.
- Adding child elements to a signed Body changes its digest.
- Changing namespace contexts affects inclusive vs. exclusive canonicalization differently depending on references.
- Reordering siblings alters the canonical representation.
- Adding a header **outside** signed references may leave the Body digest intact, yet violate WS-SecurityPolicy or break business handling.

Never write a general "post-verify XML fixer interceptor." Whenever messages must be transformed, determine exact **message state** (unsigned, signed, encrypted, verified, decrypted) and policy first.

## 7. WS-Security: Ordering of Security, Validation, and Logging Matters

### 7.1. Verifying a Signature Differs from Reading a Header

A SOAP Header containing `wsse:Security` does not prove the message is secure. Sender-supplied `UsernameToken`, certificate references, and `SignatureValue` must be **verified** by WSS4J/the WS-Security stack against key/trust policies before being trusted.

In Spring-WS, WSS4J and security interceptors handle:

- Signatures: verifying integrity of referenced parts, algorithms, and key material.
- Encryption: decrypting elements/attachments per profile.
- Timestamps: enforcing expiration and skew tolerances, plus replay protection if needed.
- Tokens: verifying identity, certificates, and trust policies.
- Signatures over selected Headers/Body and security element canonicalization.

However, **there is no single "verify → decrypt → validate" order valid for every WS-SecurityPolicy**. Depending on sign-before-encrypt vs. encrypt-before-sign, message parts, and policy, steps vary. Let the security stack follow the **exact policy** instead of hand-decrypting or checking signatures via XPath.

### 7.2. Questions to Answer When Placing Interceptors

| Interceptor / Function | Clarify Explicitly |
|---|---|
| Authentication / WS-Security | When is the message considered verified? Which parts are signed/encrypted? |
| Schema validation | Does it validate decrypted XML? Does the schema cover the payload type? |
| Logging / tracing | Does it read **plaintext** prior to auth? Does it filter PII and tokens? |
| XML transformation | Does it alter nodes inside signed references? Does it run before or after signing? |
| Business authorization | Is the caller authenticated and authorized for the target resource? |
| Error handling | Do signature/cert errors log raw payloads or return secret-leaking Faults? |

A classic mistake is placing a full SOAP request logger **before security validation**. Not only does it leak sensitive payloads, it also opens **log injection** via unauthenticated input.

### 7.3. Never Turn List Order into an Unverified Security Assumption

`WsConfigurer#addInterceptors(...)` registers multiple interceptors. Request/response/fault callback order affects execution, yet **actual execution order must be tested on your active version and configuration**, including exception branches.

Conceptual configuration example:

~~~java
@Override
public void addInterceptors(
        List<EndpointInterceptor> interceptors) {
    interceptors.add(securityInterceptor);
    interceptors.add(schemaValidator);
    interceptors.add(metadataAuditInterceptor);
}
~~~

`securityInterceptor`, `schemaValidator`, and `metadataAuditInterceptor` are hypothetical beans here. This snippet **does not claim** this is the optimal order for every WS-SecurityPolicy, since some interceptors may require pre/post-decryption data or apply only to specific endpoint mappings. In particular, response security (signing/encryption) and response validation may require a different ordering from inbound requests.

**Operational rule:** test a suite of valid and negative requests (valid/invalid signatures, missing tokens, invalid XSD, other endpoints) to verify which callbacks execute and what data is accessible at each stage.

## 8. Sensitive Data Can Leak in Many Places

Enterprise SOAP messages frequently carry protected data:

- `UsernameToken`, password digests, auth tokens, and session identifiers.
- Customer records, account numbers, documents, tax IDs, addresses, and phone numbers.
- Binary document contents, digital signatures, and certificate identifiers.
- Business metadata sharable with a partner yet **prohibited** in centralized logs.
- Even certain request IDs or correlation IDs that identify users or reveal transaction links.

Leak paths extend beyond `logger.info(...)`. Data can enter:

~~~mermaid
flowchart TB
  SOAP["SOAP Body + Header + attachments"]
  SOAP --> A["Interceptor logs or traces"]
  SOAP --> B["Exception messages / stack traces"]
  SOAP --> C["Metric labels / tracing attributes"]
  SOAP --> D["APM auto-instrumentation"]
  SOAP --> E["Async log queues"]
  SOAP --> F["Support dumps / debug artifacts"]
  A --> G["Log aggregation / SIEM"]
  B --> G
  C --> G
  D --> G
  E --> G
  F --> G
~~~

Log/trace stores often retain records longer than transactional databases and grant broader read access. Enforce **data minimization** at the source rather than hoping downstream redaction catches everything.

### 8.1. Logging Decision Table

| Data | Recommendation |
|---|---|
| Allowlisted operation name, success/Fault status | Safe to log after sensitivity review |
| Latency, payload size bucket, attachment count | Safe if cardinality is bounded and business secrets stay hidden |
| Correlation ID generated by trusted gateway | Safe if free of PII/tokens; still bound and sanitize |
| Raw SOAP Header | Do not log by default; may contain WS-Security |
| Raw SOAP Body | Do not log by default; contains business data and PII |
| Base64/MTOM binary bytes | Never log |
| Full certificates, private keys, shared secrets | Never log; log only policy-permitted metadata |
| Exception messages from XML parsers/client inputs | Never forward verbatim into uncontrolled logs/metrics |
| Payload hashes or filenames | Only after privacy/threat review; hashes can still act as sensitive fingerprints |

### 8.2. "Only Masking the Password Tag" Is Insufficient

A string filter like:

~~~text
replace("<Password>...</Password>", "<Password>***</Password>")
~~~

is easily bypassed by XML prefixes, namespaces, casing, attribute order changes, line breaks, CDATA, SOAP faults, or binary parts. Even a `notes` field can contain unexpected tokens or passwords.

Better alternatives:

1. **Do not log payloads at all** in default operational logs.
2. When business values must be audited, extract **allowlisted fields** after validation and authorization, then mask/hash per policy.
3. Audit events should use their own structured schema—e.g., `operationCode`, `resultCode`, `durationMs`, `trustedTraceId`—and **never** take a SOAP XML string.
4. When packet capture is needed for an incident, follow a controlled workflow: approved purpose, time limits, encrypted storage, RBAC, TTL/deletion, and formal approval.
5. Test redaction against varying prefixes, default namespaces, nested elements, XML comments, SOAP faults, and attachments.

Never attach raw requests/responses as exception details just for easier debugging; SOAP Faults are also an external data channel.

## 9. Spring-WS Example: A Metadata-Only Audit Interceptor

A sound tracing design **avoids touching the SOAP Body or attachments unnecessarily**. The example below logs endpoint outcome and latency without calling `writeTo(...)`, converting `Source` to strings, or touching `wsse:Security`.

### 9.1. Implementing EndpointInterceptor

~~~java
package com.example.orders.audit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public final class SafeSoapAuditInterceptor
        implements EndpointInterceptor {

    private static final Logger LOG =
            LoggerFactory.getLogger(SafeSoapAuditInterceptor.class);

    private static final String START =
            SafeSoapAuditInterceptor.class.getName() + ".start";
    private static final String OUTCOME =
            SafeSoapAuditInterceptor.class.getName() + ".outcome";

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {
        context.setProperty(START, System.nanoTime());
        context.setProperty(OUTCOME, "not_completed");
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        context.setProperty(OUTCOME, "response");
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        context.setProperty(OUTCOME, "soap_fault");
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        Object startValue = context.getProperty(START);
        long durationMs = -1;

        if (startValue instanceof Long startNanos) {
            durationMs =
                    (System.nanoTime() - startNanos) / 1_000_000L;
        }

        Object statusValue = context.getProperty(OUTCOME);
        String status = statusValue instanceof String s
                ? s : "unknown";

        if (ex != null) {
            status = "exception";
        }

        // "orders" is a server-predefined operation group code.
        // Never place payloads, tokens, certificates, or user input in logs.
        LOG.info("soap_audit group={} outcome={} duration_ms={}",
                "orders", status, durationMs);
    }
}
~~~

**Designed properties:**

- `MessageContext` stores metadata for a **single exchange**; never store request-specific state in singleton interceptor fields.
- `System.nanoTime()` is a monotonic clock useful for elapsed duration within one JVM, not a business timestamp.
- `group` is a **server-defined constant**, never an arbitrary `invoiceId`, SOAPAction, or client-sent URI.
- `handleResponse` and `handleFault` record distinct outcomes; `afterCompletion` emits the audit event once when the framework completes the callback path.
- Any failure **prior to the interceptor** (parser, transport, external authentication layer) needs observability at its own layer; never claim this event covers 100% of requests.
- Authentication is not verified here; logs do not assert `authenticated=true` merely because the request reached this method.
- Never put high-cardinality duration labels in metrics; use histogram buckets and operation enums.

`afterCompletion` runs per the lifecycle of participating interceptors; if an earlier interceptor blocks the request or an error happens prior to the chain, this audit will not run. Verify exact behavior with integration tests rather than treating this code as an unmissable "system-wide audit."

### 9.2. Registering via WsConfigurer

~~~java
package com.example.orders.audit;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class SoapInterceptorsConfig implements WsConfigurer {

    @Bean
    public SafeSoapAuditInterceptor safeSoapAuditInterceptor() {
        return new SafeSoapAuditInterceptor();
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(safeSoapAuditInterceptor());
    }
}
~~~

This illustrates **one configuration approach** in the application context. If the project already has `@EnableWs`, integrate `WsConfigurer` into the primary config without duplicating infrastructure. When WS-Security or schema validators exist, verify their **order and scope** relative to the audit interceptor rather than assuming this runs after authentication.

### 9.3. When Multiple Operation Codes Are Needed

Never pass free-form XML values straight into log labels. Approaches:

- Map server-registered endpoint methods/classes to an **operation code allowlist** such as `GET_ORDER`, `CANCEL_ORDER`.
- Attach the operation code to the context via trusted infrastructure rather than extracting it from unverified SOAP payloads.
- Use `UNKNOWN` when no endpoint was resolved rather than logging raw action URIs.
- Keep cardinality low: service, operation, outcome, bounded duration bucket.
- If auditing requires a request ID, accept only IDs **sanitized/verified at a trust boundary**, enforce character/length limits, and protect them as transaction-linking data.

## 10. Anti-Patterns and Safer Alternatives

| Anti-Pattern | Why It Is Dangerous | Better Alternative |
|---|---|---|
| Calling `message.writeTo(buffer)` in `handleRequest` | Buffers whole request, leaks SOAP Body/Header/attachments | Log predefined events without serializing payloads |
| Reading `payloadSource` → string then re-parsing | Raises I/O/memory, may consume streams or shift canonicalization | Read minimally via proper APIs; avoid unnecessary XML copies |
| Editing `wsu:Id` or SOAP Body namespaces after signing | Breaks digests/reference resolution | Never mutate signed parts; let security stack enforce policy |
| Adding arbitrary SOAP Headers after signing | Can violate policy or break signatures if headers are signed | Add headers in a planned pre-signing stage |
| Redacting with regex on raw SOAP strings | Leaks PII via prefixes, CDATA, nested XML, and MIME | Stop logging payloads; use allowlisted structured audits |
| Logging every `SoapFault` detail | Details may contain user inputs or internal info | Log controlled fault categories/codes |
| Loading entire attachments into `byte[]` to "quick scan" | Inflates heap, breaks streaming, risks OOM | Stream scanning with limits/quarantine and I/O testing |
| Adding WS-Security interceptor without verifying order | Messages may be consumed before verification or replies left unsigned | Test negative signatures, expired tokens, and real policies |
| Disabling XSD validation to cut overhead | Lets invalid XML reach business services | Measure first, cache compiled schemas, bound contracts |
| Leaving DEBUG logging on long-term in production | Payload leakage/retention and operational cost | Safe sampling, metadata level, strictly bounded windows |

### 10.1. XML Transformation: Before or After Signing?

When business needs require normalizing a SOAP request—such as converting a legacy field to a newer format—the safe pattern is **not** mutating the message at an arbitrary spot.

A cleaner architectural approach:

1. Preserve the signed SOAP message per contract and verify it according to policy.
2. After verification, map **trusted data** into domain DTOs/commands in the business layer without rewriting signed wire XML.
3. If the server must respond in a new format, build the JAXB/DOM response per XSD and apply security signing/encryption at the right stage per policy.
4. If SOAP Body transformation before/after security is truly unavoidable, explicitly document trust boundaries, signatures, reference scopes, and run end-to-end partner tests.

Transforming at the **domain layer** carries far less risk than an interceptor directly mutating signed XML. In gateway integrations performing transform-and-resign, that must be a trusted service with independent key/trust policies and audits—never treat it as a simple logging interceptor.

## 11. Combining Validation, Marshalling, and Data Classification

### 11.1. Schema Validation Adds Processing Cost

`PayloadValidatingInterceptor` validates payloads against XSD, checking `xs:pattern`, `xs:sequence`, dates, decimals, and imported namespaces via `xs:import`. Keep in mind:

- XML must be read/checked by the validator; cost scales with payload size and schema complexity.
- If JAXB unmarshalling or business logic re-parses XML afterward, redundant overhead can occur.
- Complex schemas/regexes and large payloads can incur high cost; enforce resource caps and boundary tests.
- XSD validation **does not** prove valid signatures, detect malware in binaries, or authorize access.
- If schemas import external URLs, resolution policies must block XXE/SSRF and untrusted network dependencies.

Never skip validation out of unmeasured performance fear; compile schemas properly, configure them once per lifecycle, and select an optimal message factory/adapter after benchmarking.

### 11.2. JAXB/OXM and Signatures

When `@RequestPayload` is unmarshalled by JAXB into Java objects:

- Java objects can lose original lexical XML formatting (e.g., `125.00` vs. `125`, or timezone offsets).
- Re-marshalling the object to XML can produce different prefixes, whitespace, or namespace declaration order.
- Never treat "JAXB round-tripped an equivalent object" as proof that an XML Signature on the original SOAP Body still validates after re-serialization.
- Especially for `xs:base64Binary`, inline Base64 and MTOM/XOP representations must be handled by the security stack per profile.

**XSD-valid != identical bytes/signature.** Validation, marshalling, and signature verification check distinct notions of correctness.

### 11.3. Classify Data Before Deciding What to Log

A simple classification table for SOAP design:

| Data Category | Examples | Default Policy |
|---|---|---|
| Public contract metadata | Allowlisted operation names, SOAP version | Permitted at minimal level |
| Internal operational metadata | Latency, outcome, server-generated trace ID | Permitted with bounded retention and access control |
| Business-sensitive | Order ID, invoice ID, price, payment status | Do not log by default; audit policy only |
| Personal/sensitive | Full name, national ID, health info, document contents | Never log |
| Secret/security material | Tokens, passwords, private keys, session cookies, raw signature inputs | Never log |
| Binary content | PDFs, XML attachments, Base64 bodies | Never log; process via dedicated services |

Even an `orderId` can be sensitive business data; never deem it "harmless" just because it lacks a person's name. Even a caller-supplied `traceId` can be abused for newline log injection or unbounded-cardinality metrics.

## 12. SOAP Fault and Response Logging Must Not Leak Details

Not every exception should become the same SOAP Fault.

| Error | Likely Origin | What to Ensure |
|---|---|---|
| Non-well-formed XML | Parser/message factory | Never echo raw XML; enforce resource limits |
| Request misses `@PayloadRoot` | Dispatcher/mapping | Appropriate Fault or HTTP error without leaking internal endpoints |
| XSD violation | Validation interceptor | Contract-compliant fault code/detail; never dump full input |
| Invalid signature or cert | Security interceptor | Never expose internal private keys/truststores or raw tokens |
| Authorization failure | Business security | Never disclose details of denied resources |
| Response marshalling failure | Adapter/serializer | Never send raw Java exceptions/stack traces |
| Client connection dropped | Transport | Do not treat as an endpoint SOAP Fault if no response was built |

Spring-WS provides `EndpointExceptionResolver`s and SOAP Fault mapping facilities; some errors occur before they are invoked. For logging interceptors, **`handleFault` only runs on paths where a SOAP Fault is visible to the chain**; it cannot capture TLS handshake failures or proxy-blocked requests.

A SOAP Fault carries `faultstring`/`Reason`/`Detail`; never copy those verbatim into logs or metric labels. Normalize them to predefined **fault categories/operation codes** and keep detailed diagnostics restricted to authorized layers.

## 13. `ClientInterceptor`: Same Risks on Outbound and Inbound SOAP

`WebServiceTemplate` uses `ClientInterceptor`; it can add tracing/security, yet can also break messages:

- **Request:** after JAXB marshalling, interceptors run before HTTP transport; reading/serializing the full request can buffer Body and attachments.
- **Outbound signature:** if a message is already signed, a later interceptor editing signed parts invalidates the signature.
- **Inbound response:** an interceptor logging raw responses before validation/security exposes partner data and untrusted inputs.
- **Fault:** fault details can carry partner- or attacker-controlled strings; never copy them blindly into logs.
- **Retry:** each attempt can write duplicate logs carrying identical data, multiplying leak risk; side-effecting SOAP operations need idempotency.

| Aspect | Server `EndpointInterceptor` | Client `ClientInterceptor` |
|---|---|---|
| Integration point | `MessageDispatcher` around endpoint | `WebServiceTemplate` |
| Request | Inbound from caller | Outbound from our system |
| Response/Fault | Outbound from server | Inbound from partner |
| XML logging risk | Exposes caller data, buffering | Exposes both sides' data, buffering |
| Signing risk | Modifies signed Body/Header inbound/outbound | Modifies request post-sign or response pre/post-verify |
| Errors outside callbacks | Proxy, TLS, early parser | DNS, TCP/TLS handshake, timeout |

**Never copy a server interceptor straight to the client just because callback names look alike.** Signatures take different arguments, and ordering/security profiles must be tested with a real `WebServiceTemplate`.

### 13.1. Defining Per-Attempt Observability Clearly

An attempt log might contain:

~~~text
service=orders
operation=GET_ORDER
attempt=2
outcome=timeout
duration_ms=1200
~~~

These are **bounded labels**. Trace IDs should be generated by trusted infrastructure, input-validated, and governed by retention policies. Never use `orderId`, `invoiceId`, arbitrary SOAPActions, or exception messages as metric labels.

## 14. Testing Interceptors Without Accessing SOAP Payloads

### 14.1. Example Unit Test with Mockito

For `SafeSoapAuditInterceptor` in section 9, verify that the interceptor only accesses `MessageContext` properties and never fetches `WebServiceMessage`:

~~~java
import static org.mockito.Mockito.*;
import org.junit.jupiter.api.Test;
import org.springframework.ws.context.MessageContext;

class SafeSoapAuditInterceptorTest {
    private final SafeSoapAuditInterceptor interceptor =
            new SafeSoapAuditInterceptor();

    @Test
    void successAuditDoesNotAccessMessage() throws Exception {
        MessageContext context = mock(MessageContext.class);
        Object endpoint = new Object();

        interceptor.handleRequest(context, endpoint);
        interceptor.handleResponse(context, endpoint);
        interceptor.afterCompletion(context, endpoint, null);

        verify(context, never()).getRequest();
        verify(context, never()).getResponse();
    }

    @Test
    void faultAuditDoesNotAccessMessage() throws Exception {
        MessageContext context = mock(MessageContext.class);
        Object endpoint = new Object();

        interceptor.handleRequest(context, endpoint);
        interceptor.handleFault(context, endpoint);
        interceptor.afterCompletion(context, endpoint, null);

        verify(context, never()).getRequest();
        verify(context, never()).getResponse();
    }
}
~~~

This requires JUnit/Mockito and Spring-WS on the test classpath. `mock(MessageContext.class)` here **does not persist properties** between `setProperty` and `getProperty`, so this test only proves "never touches the SOAP message," not that duration/outcome values logged accurately. To assert logged values, use a property-retaining test context and a controlled log appender.

Also, this interceptor skipping the Body **does not mean the whole stack** is streaming: parsers, validators, JAXB, WSS4J, or message factories may still materialize payloads.

### 14.2. Testing That Sensitive Data Never Leaks to Logs/Traces

Use synthetic canary strings in fixtures:

~~~text
SYNTHETIC_SECRET_DO_NOT_LOG_987
SYNTHETIC_CUSTOMER_00000000
SYNTHETIC_ATTACHMENT_CONTENT
~~~

During tests, capture all configured log/trace/metric sinks in the test environment and assert:

1. None of the three strings appear on success, SOAP Fault, or exception paths.
2. No raw `wsse:Security`, tokens, or Base64 attachments appear.
3. No full request/response XML strings appear in logs.
4. Only allowlisted fields like operation code, result code, and duration appear.
5. Test alternative prefixes, CDATA, XML whitespace, parse failures, and signature failures.
6. Test failure branches prior to/outside endpoint interceptors so transport-layer logging does not leak data either.

A logger that **never reads payloads** is far easier to prove safe than regex XML maskers that miss edge cases. Beyond custom interceptors, inspect APM auto-capture, proxy access logs, and exception loggers.

### 14.3. Concurrent Requests and State

In singleton interceptors, never store `currentRequest`, `lastToken`, `ByteArrayOutputStream`, or mutable DOMs in instance fields. `MessageContext` is the right place for per-request state **within the interceptor lifecycle**, yet still test:

- Responses/Faults are never misattributed to another request.
- Durations never bleed across concurrent calls.
- Early-failure paths still produce observability even when callbacks do not run.
- Log queues enforce backpressure without retaining large payloads.
- Metadata labels have bounded cardinality and never carry arbitrary caller-supplied strings.

## 15. Test Matrix for Signatures, MTOM, and Streaming

You cannot validate security by inserting a fake `<ds:Signature>` tag into SOAP. Generate and verify signatures using the real security stack, **test** keys/certificates, and the agreed profile.

| Scenario | Required Outcome |
|---|---|
| Small unsigned SOAP XML | Audit logs metadata only; endpoint/response succeed |
| Request with valid signature | Security verification passes; endpoint runs after policy checks |
| Request with modified signed text node | Signature verification fails; business service does not run |
| Request with invalid/expired token | Rejected; token is never logged |
| Request invalid per XSD yet validly signed | Validation rejects per profile without echoing sensitive XML |
| Response requiring signature | Client verifies response signature successfully |
| Response tampered after signing | Client verification fails |
| 10 KiB MTOM attachment | Valid MIME package; unchanged bytes |
| Large MTOM attachment | Zero OOM, zero binary logging, proper cleanup |
| Tampered MTOM attachment protected by signature | Verification fails per security profile |
| Corrupt multipart Content-ID | Rejected cleanly |
| Request exceeds quota | Blocked at transport/parser before business layer |
| SOAP Fault with sensitive detail | Raw detail never copied to logs or metrics |
| Traffic via TLS reverse proxy | Security and endpoint URLs work per contract |

### 15.1. Verifying Attachment Integrity

Tests can compare SHA-256 digests of **original bytes** vs. **decoded received bytes** instead of comparing XML strings or MIME boundaries:

~~~java
import java.security.MessageDigest;
import java.util.Arrays;

byte[] before = readFixtureBytes(); // Test helper.
byte[] after = readReceivedBytes(); // Test helper.

byte[] expected =
        MessageDigest.getInstance("SHA-256").digest(before);
byte[] actual =
        MessageDigest.getInstance("SHA-256").digest(after);

if (!Arrays.equals(expected, actual)) {
    throw new AssertionError("Attachment bytes changed");
}
~~~

This is an illustrative snippet, not a standalone Java program; both helpers must be provided by your test suite. For large files, compute digests **via streaming** in tests rather than loading entire files into memory. SHA-256 here checks data equality—it does **not** replace WS-Security signatures or sender authentication.

### 15.2. Measuring Memory, Disk, and Throughput

A meaningful benchmark compares:

- No audit interceptor.
- Metadata-only audit interceptor alone.
- Real configuration: audit + schema validation + WS-Security.
- Real configuration with boundary-sized MTOM attachments.
- Unsafe logging **strictly on synthetic fixtures in an isolated environment**, if needed to quantify overhead.

Measure peak heap, allocation rate, GC pauses, temporary disk, p95/p99 latency, throughput, and errors across multiple payload sizes and concurrency levels. Never claim "streaming works efficiently" from a single 2 KB XML test.

## 16. Real-World Scenario: "Debug" Interceptor Breaks Signed SOAP Uploads

### 16.1. Background

An e-invoicing exchange between a seller and a partner archive system:

- Document/literal WSDL 1.1, input `{urn:example:invoice:v1}SubmitInvoiceRequest`.
- XSD defines `invoiceId`, `issuedAt`, `amount`, and `document` (`xs:base64Binary`).
- Java client uses JAXB/OXM and MTOM for large documents.
- WS-Security requires signing the SOAP Body and Timestamp with the sender's certificate.
- Spring-WS server runs a WSS4J security interceptor, schema validation interceptor, and document storage endpoint.

A developer adds a "debug" interceptor:

~~~java
// Shown solely to identify the anti-pattern; NEVER use in production.
ByteArrayOutputStream copy = new ByteArrayOutputStream();
messageContext.getRequest().writeTo(copy);
log.debug("incoming soap={}", copy.toString("UTF-8"));
~~~

Immediately afterward, three symptom groups appear:

1. With DEBUG enabled, memory spikes sharply and 50 MiB uploads occasionally time out or throw `OutOfMemoryError`.
2. Some MTOM requests fail to pass smoothly; transport/attachment handlers error or have to re-read streams.
3. Tokens and customer documents appear in centralized logs. Some partners simultaneously report signature verification errors after other pipeline edits.

Never claim **a single `writeTo(...)` line definitely breaks every signature**. Signature failures may stem from another interceptor mutating the Body or how the serializer/message factory behaves. Analyze each axis: buffering, replayability, canonicalization, signed references, and security configuration.

### 16.2. Layered Diagnosis

| Step | Evidence to Gather | What to Determine |
|---|---|---|
| 1. Turn off raw body logging in test environment | Compare latency/memory and success rate | Is overhead caused by full payload logging/copying? |
| 2. Test small and large payloads | Heap, GC, temp disk, network | Threshold where streaming/spooling breaks down |
| 3. Send real MTOM | MIME parts and byte checksums | Are Content-IDs lost, attachments altered, or streams read twice? |
| 4. Send validly signed request | WS-Security validation result | Does baseline config pass signature verification? |
| 5. Send controlled tampered signature | Invalid request must be rejected | Is the security interceptor active or bypassed? |
| 6. Observe callback order | State pre/post security and validation | Which interceptor reads/mutates unverified messages? |
| 7. Inspect log output | Zero synthetic tokens/PII appear | Eliminate leak channels |
| 8. Run regression with independent client | WSDL/XSD/Fault/WS-Security interoperability | Ensure fixes hold beyond a single Java client |

### 16.3. Redesign

A sound plan:

1. **Remove raw payload logging** from regular interceptors; replace with structured events (`operationCode`, `outcome`, `durationMs`, controlled internal error code).
2. **Never re-parse/re-serialize SOAP** inside interceptors solely for logging. Use properly configured XSD/JAXB/DOM for business validation without redundant data copies.
3. **Delegate WS-Security to the security stack**, never slicing `wsse:Security` manually or altering signed XML.
4. **Handle binaries at the right layer** with streaming policies, MIME part limits, and business file checks—never dump binaries into logs.
5. **Design an approval-gated incident capture path** if packet capture is genuinely required: sandbox/test only or emergency production workflow with RBAC, encryption, TTL, and redaction.
6. **Re-test request and response signatures**, verifying no custom interceptor alters signed parts at invalid stages.
7. **Enforce resource limits** at gateway/container/message parser to stop giant requests before endpoints.

### 16.4. Separating Three Conclusions

- "No more OOMs after removing debug logging" proves **logging caused memory pressure**, not that MTOM achieves optimal streaming.
- "SOAP request succeeded" does not prove **signatures were verified** unless tampered/unsigned requests were tested.
- "No tokens appear in application logs" is insufficient if gateways, APM agents, reverse proxies, or trace exporters still capture raw messages.

Collect **separate evidence** for performance, integrity/security, and privacy.

## 17. Self-Study Exercises with Answers

### Exercise 1 — Is a Read-Only Interceptor Always Safe?

An interceptor only calls `message.writeTo(ByteArrayOutputStream)` without mutating any objects. Can you claim it has zero impact on streaming?

**Answer:** No. Logically "read-only" does not mean zero materialization, copying, I/O, or single-use stream consumption. It can also leak sensitive data if the buffer is logged. Inspect the message factory, attachment semantics, and memory usage.

### Exercise 2 — Same Decimal Value, Still Valid Signature?

A client signs XML:

~~~xml
<o:amount xmlns:o="urn:example:orders:v1">100.00</o:amount>
~~~

An interceptor changes the text node to `100` after signing, and the server verifies the signature. Can this be dismissed as harmless since both numbers are equal?

**Answer:** No. XSD `xs:decimal` treats both as equal, whereas XML Signature verifies digests over signed transforms/canonicalization. Changing the text node of a referenced element typically causes a digest mismatch.

### Exercise 3 — Adding a SOAP Header After Signing

An interceptor inserts `<m:traceId>...` into the Header after signing. Will the signature definitely fail in every case?

**Answer:** You cannot say "every case" without knowing the references and policy. A new header outside signed references might not change existing digests, **yet** it can still violate WS-SecurityPolicy, alter namespace contexts/serialization, or break interop. Place tracing headers at a designed pre-signing stage and test signatures/policies.

### Exercise 4 — What Is Wrong with Logging Before Verification?

A request carries `wsse:Security` and `CustomerAccount` in the Body. A logging interceptor runs before WS-Security validation and logs the full XML. Why is this a double risk?

**Answer:** Unverified Body/Tokens enter logs—creating both data leakage and log injection from untrusted input. The interceptor may also buffer the message before verification. Log minimal metadata, enforce security per policy, and prohibit raw payload logs.

### Exercise 5 — Does MTOM Always Stream?

A client enables MTOM and the server receives a `DataHandler`. Can you conclude a 100 MiB file never enters the heap?

**Answer:** No. The runtime may buffer/spool, and JAXB/validation/security may materialize bytes. Measure actual heap/temp files and test real attachment bytes.

### Exercise 6 — Which Failure Paths Bypass `handleFault`?

A request fails TLS handshake or sends non-well-formed SOAP Envelope XML during parsing. Can you rely on `EndpointInterceptor#handleFault` to always audit those errors?

**Answer:** No. Failures occurring prior to endpoint mapping/interceptor chains may never invoke `handleFault`. Observe at the transport/parser/security layers without logging sensitive data.

### Exercise 7 — Regex Redaction

A SOAP logger replaces `<Password>abc</Password>`, while a client sends:

~~~xml
<wsse:Password
    xmlns:wsse="urn:demo:security">abc</wsse:Password>
~~~

Can the logger be trusted to mask passwords?

**Answer:** No. Regexes tied to fixed tag names miss prefixes/namespaces, whitespace, and other XML variants. Prefer never logging Body/Header; when auditing is mandatory, extract allowlisted structured fields and apply tested redaction policies.

### Exercise 8 — Retries and Sensitive Data

A SOAP client sends a payment, hits a timeout, and automatically retries three times; an interceptor logs the entire SOAP Body each time. What problems arise?

**Answer:** Multiple PII copies in logs, higher memory/log cost, risk of duplicate payments without idempotency, and lack of proof whether the first attempt succeeded on the server. Enforce retry policies, correlation, request IDs, and metadata-only auditing.

### Exercise 9 — Signing/Encryption Order

Can you hardcode a rule "always verify before decrypting" for every WS-SecurityPolicy?

**Answer:** No. Signing/encryption order, references, and both parties' security profiles dictate processing order. Use a compatible security stack, configure the exact policy, and run integration tests with real messages.

### Exercise 10 — Which Tests Prove Safety?

A PR converts an interceptor from raw-body logging to metadata-only logging. Which test suites must be updated?

**Answer:** Unit tests proving zero message access; canary tests confirming zero synthetic secrets in logs/traces; signed/tampered message tests; MTOM checksum/memory benchmarks; SOAP Fault and negative security tests; and regression tests with an independent client matching policy.

## 18. Pre-Deployment Checklist for Interceptors

### Design and Execution Flow

- [ ] Distinguished `EndpointInterceptor` from `ClientInterceptor` and servlet filters.
- [ ] Know exactly which interceptors run on request, response, fault, and completion.
- [ ] Do not assume pre-mapping/transport errors always pass through endpoint callbacks.
- [ ] Clearly defined trust boundaries: is data authenticated/decrypted at this stage yet?
- [ ] No per-request state stored in singleton interceptor fields.
- [ ] Interceptor order verified by observed runtime behavior, not just Java list order.

### Streaming and MTOM

- [ ] Never serialize entire SOAP requests/responses solely for logging/tracing.
- [ ] Never read an attachment stream assuming it can be re-read.
- [ ] Tested inline Base64, MTOM/XOP packages, MIME Content-IDs, and byte checksums.
- [ ] Enforced HTTP/MIME/body size limits, decoded byte caps, timeouts, and temp disk quotas.
- [ ] Measured peak memory/GC/disk and p95/p99 latency with security + validation enabled.
- [ ] Large-file processing uses streaming/spooling components with clear cleanup and backpressure.

### Signatures and WS-Security

- [ ] Never edit signed content without understanding references/transforms/canonicalization.
- [ ] Never alter `wsu:Id`/SOAP Headers/Body after signing.
- [ ] Signing, encryption, verification, and decryption follow agreed policies rather than hardcoding one order for all partners.
- [ ] Tested validly signed requests and tampered/unsigned requests.
- [ ] Tested signed outbound SOAP responses verified by clients.
- [ ] Tested attachment security if required by WS-SecurityPolicy.
- [ ] TLS, keystores/truststores, certificates, and business authorization verified independently.

### Sensitive Data and Operations

- [ ] Logging/metrics use only allowlisted fields, never raw SOAP Bodies/Headers.
- [ ] Never log passwords, tokens, private keys, raw signed XML, PII, or MIME attachments.
- [ ] Tracing IDs/operation labels are normalized with bounded cardinality.
- [ ] Log retention, access control, encryption at rest, and incident workflows are defined.
- [ ] SOAP Faults never echo exception stack traces, raw XML, or security material.
- [ ] Unit/integration tests scan for synthetic secrets across logs, traces, metrics, and fault responses.
- [ ] Tested layers outside endpoints: HTTP filters, proxies/APM, and transport errors.
- [ ] Maintained regression tests with a Spring-WS client and at least one independent client against published WSDL/XSD.

**Key Takeaway:** Interceptors in Spring Web Services are powerful extension points, yet **they are not neutral** with respect to processing cost, XML integrity, or data safety. Reading or serializing payloads can break streaming; editing XML after signing can break SOAP Signatures; logging Bodies/Headers can leak PII, tokens, and attachments. Prefer **metadata-only observability**, delegate WS-Security to dedicated stacks, keep XSD/WSDL contracts stable, and verify with performance, signature, MTOM, and zero-leakage tests.
