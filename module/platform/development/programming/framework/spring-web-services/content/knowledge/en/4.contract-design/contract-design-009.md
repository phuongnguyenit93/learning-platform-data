# Defining Data Limits, Message Sizes, and Security Requirements

## Learning Objectives

After this lesson, you will be able to:

1. Design **data limits** in XML Schema (XSD) contracts: data types, lengths, value ranges, element counts, requiredness, and formats.
2. Distinguish limits on **business values**, **XML structure**, **SOAP Envelopes**, **HTTP requests/responses**, and **MTOM attachments**.
3. Build a realistic **size budget** accounting for Base64 encoding, namespaces, SOAP Headers, signatures, encryption, MIME multipart, and decompression.
4. Clearly specify requirements for **TLS, authentication, authorization, WS-Security, signatures, timestamps, certificates**, and XML attack defenses right from contract-first design.
5. Understand what XSD/WSDL can express vs. what must be configured, enforced, and tested in **Spring Web Services (Spring-WS)**, SOAP clients, interceptors, gateways, and infrastructure.
6. Design test cases for boundaries, large payloads, security errors, and cross-system enterprise compatibility.

## 1. Why Define Limits During SOAP Contract Design?

In **contract-first** SOAP development with `SPRING_WEB_SERVICES`, teams create XSDs for business data, use WSDL to describe operations and messages, map XML via JAXB, and implement endpoints and SOAP clients. Parties exchange data under a **versioned contract**, so limits must be agreed upon before writing processing logic.

Consider a document intake service with a `SubmitDocuments` operation. If the contract merely says "submit a list of documents," many questions remain unanswered:

- How many documents can one request carry? How long can each document title be?
- Are empty documents, blank IDs, or negative amounts allowed?
- Does a 2 MiB limit apply to XML, HTTP bytes, or decoded binary bytes after Base64?
- Do security SOAP Headers count toward the size limit?
- Can a sender declare deeply nested elements or DTDs to exhaust parser resources?
- Who authenticates messages, verifies signatures, authorizes operations, and returns SOAP Faults on failure?

Without clear answers, a client might send a message valid under one interpretation only to be blocked by a gateway or cause server memory exhaustion. Clear limits protect **compatibility**, **data integrity**, **availability**, and **integration security**.

### 1.1. Three Categories of Constraints

| Category | Core Question | Where Typically Specified/Enforced |
| --- | --- | --- |
| **Data limits** | What data is valid in name, type, value, length, and count? | XSD; business rules in endpoints/domain services. |
| **Message/resource limits** | Maximum bytes, XML depth, elements, files, and processing time accepted? | Integration profile, gateway/HTTP server, SOAP stack, XML parser, infrastructure, application. |
| **Security requirements** | Who may call, how messages are trusted, how verification/replay protection works? | TLS/mTLS, WS-Security, security policies, interceptors, keystores/truststores, authorization logic. |

**One rule may need multi-layer defense.** For example, XSD caps each document's binary payload at 256 KiB, while the HTTP layer still blocks requests over 2 MiB before letting JAXB or the endpoint parse them.

## 2. Distinguishing Contract, Runtime Configuration, and Integration Policy

### 2.1. What Does XSD State?

XSD defines the **shape and values of XML**: elements, ordering, structure, data types, attributes, occurrences, value bounds, and length limits. It lets clients and servers verify that payloads conform to the agreed contract.

However, XSD **cannot by itself limit** total HTTP request bytes, XML parsing cost, decompressed byte totals, concurrent request counts, or XPath execution time. XML can conform to XSD while the full SOAP message, HTTP headers, and MIME attachments still blow past resource budgets.

### 2.2. What Does WSDL State?

WSDL 1.1 describes operations, messages, bindings, service endpoints, and SOAP headers at the contract level. It tells tools and developers **which operation receives the data**.

**Plain WSDL 1.1 has no standard universal attribute telling every SOAP stack `maxMessageSize=2MiB`.** Infrastructure limits are usually published in integration profiles or mutually supported policy mechanisms. Security policies can be attached via **WS-Policy/WS-SecurityPolicy** in compatible environments, though actual client and server support and enforcement must be verified.

### 2.3. Who Enforces What?

```mermaid
flowchart LR
    C[SOAP client] --> G[Gateway / reverse proxy]
    G --> T[HTTP transport / SOAP stack]
    T --> X[XML parser + XSD validation]
    X --> S[Security interceptor]
    S --> E[Spring-WS endpoint]
    E --> B[Business service]
    G -. Byte & connection limits .-> G
    X -. Structure, types, lengths .-> X
    S -. Signatures, tokens, timestamps .-> S
    B -. Authorization, business rules .-> B
```

This is a conceptual responsibility map; the **exact order** among parsing, validation, interceptors, and security checks depends on the SOAP stack and configuration. You cannot avoid XML parsing entirely before every check, so size limits and hardened parsers must be placed as early as possible at layers capable of enforcing them.

## 3. Designing Data Limits in XSD

### 3.1. Common Constraint Constructs

| XSD Construct/Facet | Meaning | When to Use |
| --- | --- | --- |
| `xs:string`, `xs:integer`, `xs:decimal`, `xs:dateTime`, `xs:boolean` | Defines XML Schema type | Codes, quantities, money, timestamps, status flags. |
| `xs:minLength` / `xs:maxLength` | Bounds value length per data type | Transaction IDs, names, descriptions; for `xs:base64Binary`, measured in decoded octets. |
| `xs:pattern` | Constrains lexical format via XSD regex syntax | Codes with uppercase letters, digits, and hyphens. |
| `xs:enumeration` | Restricts allowed value list | `NEW`, `APPROVED`, `REJECTED`. |
| `xs:minInclusive` / `xs:maxInclusive` | Inclusive value bounds | Maximum quantities or monetary limits. |
| `xs:minExclusive` / `xs:maxExclusive` | Exclusive value bounds | Accepting only values strictly greater than 0. |
| `xs:totalDigits` / `xs:fractionDigits` | Digit constraints on `xs:decimal` | Currency amounts with at most two decimal places. |
| `minOccurs` / `maxOccurs` | Bounds occurrences of an **element** | 1–3 documents per request. |
| `use="required"`, `use="optional"` | Constrains presence of an **attribute** | Version/data-type attribute on an element. |
| `xs:sequence` / `xs:choice` | Enforces child element ordering or choice | Payloads needing ordered fields or one of two variants. |
| `nillable`, `default`, `fixed` | Nil, default, or fixed value rules | Absence, nil, and fixed-value conventions. |

Facets must match the **base type**. For instance, `maxLength` on `xs:string` caps string length, not total SOAP message bytes. `maxOccurs` applies to repeated elements, not requests per second.

Cross-field business rules such as "`endDate` must follow `startDate`" or "line totals must equal `total`" normally require application logic under **XSD 1.0**. XSD 1.1 offers advanced assertions like `xs:assert`, yet do not assume Java/Spring-WS schema validators support XSD 1.1; check your actual parser's capabilities.

### 3.2. Complete XSD for a Document Submission Request

Suppose we agree on these requirements:

- `requestId` has 8–40 characters, uppercase ASCII letters, digits, and `-` only.
- Each request contains **1 to 3 documents**.
- Document title length is **1 to 120 characters**.
- Document status belongs to a fixed set.
- Each document has an `amount` from **0.01 to 9,999,999.99**, with at most 2 fractional digits.
- Decoded Base64 binary content is at most **256 KiB (262,144 bytes)**.
- Business elements use namespace `urn:example:documents:v1`.

This can be expressed in XSD 1.0:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:documents:v1"
    targetNamespace="urn:example:documents:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="RequestIdType">
        <xs:restriction base="xs:string">
            <xs:minLength value="8"/>
            <xs:maxLength value="40"/>
            <xs:pattern value="[A-Z0-9-]+"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="TitleType">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
            <xs:maxLength value="120"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="DocumentStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="NEW"/>
            <xs:enumeration value="APPROVED"/>
            <xs:enumeration value="REJECTED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="MoneyType">
        <xs:restriction base="xs:decimal">
            <xs:totalDigits value="9"/>
            <xs:fractionDigits value="2"/>
            <xs:minInclusive value="0.01"/>
            <xs:maxInclusive value="9999999.99"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="DocumentContentType">
        <xs:restriction base="xs:base64Binary">
            <xs:maxLength value="262144"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="DocumentType">
        <xs:sequence>
            <xs:element name="title" type="tns:TitleType"/>
            <xs:element name="status" type="tns:DocumentStatusType"/>
            <xs:element name="amount" type="tns:MoneyType"/>
            <xs:element name="content" type="tns:DocumentContentType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="SubmitDocumentsRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId" type="tns:RequestIdType"/>
                <xs:element name="document"
                            type="tns:DocumentType"
                            minOccurs="1"
                            maxOccurs="3"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

</xs:schema>
```

Key takeaways from the example:

1. `targetNamespace` and `elementFormDefault="qualified"` establish exact namespaces for payload elements, especially during JAXB marshalling/unmarshalling via WSDL.
2. `xs:sequence` requires `title`, `status`, `amount`, and `content` to appear in that exact order in each `document`.
3. `requestId` is checked **against string content**. XSD patterns use XML Schema regex syntax; they do not automatically become Java regexes, and matching applies to lexical values per schema rules.
4. Limits on `xs:base64Binary` measure **decoded binary octets**. Base64 text inside XML is longer than the raw binary bytes, so this facet **does not replace** total request size limits.
5. Designing a schema alone does not guarantee the application runs validation. Enable an appropriate validator and test boundary cases.

### 3.3. An XSD-Compliant Payload

```xml
<doc:SubmitDocumentsRequest
    xmlns:doc="urn:example:documents:v1">
    <doc:requestId>DOC-2026-0001</doc:requestId>
    <doc:document>
        <doc:title>Handover minutes</doc:title>
        <doc:status>NEW</doc:status>
        <doc:amount>1250.00</doc:amount>
        <doc:content>SGVsbG8=</doc:content>
    </doc:document>
</doc:SubmitDocumentsRequest>
```

`SGVsbG8=` is the Base64 encoding of the ASCII byte sequence `Hello`, used as a minimal example rather than a real file. The payload has one `document`, title within limits, status in the enum, and amount within bounds.

### 3.4. Two Well-Formed Payloads That Violate the Contract

**Case 1: invalid data**

```xml
<doc:SubmitDocumentsRequest
    xmlns:doc="urn:example:documents:v1">
    <doc:requestId>abc</doc:requestId>
    <doc:document>
        <doc:title>Contract</doc:title>
        <doc:status>ARCHIVED</doc:status>
        <doc:amount>-10.00</doc:amount>
        <doc:content>SGVsbG8=</doc:content>
    </doc:document>
</doc:SubmitDocumentsRequest>
```

This XML is syntactically well-formed yet violates **at least three XSD constraints**: `requestId` fails format/length, `status` is not in the enumeration, and `amount` is below the minimum.

**Case 2: too many elements**

```xml
<doc:SubmitDocumentsRequest
    xmlns:doc="urn:example:documents:v1">
    <doc:requestId>DOC-2026-0001</doc:requestId>
    <!-- If four valid document elements were added here:
         still well-formed, yet maxOccurs="3" would fail -->
</doc:SubmitDocumentsRequest>
```

The snippet above is **also invalid** under the XSD because it omits the required `document` element; it merely illustrates the four-element scenario. To properly test a `maxOccurs` violation, construct **four complete `document` elements** per the schema while keeping all other fields valid.

### 3.5. Decisions to Separate from XSD

Beyond schema validation, designers should explicitly specify:

- **Units of measurement:** "120 characters" differs from "120 UTF-8 bytes," especially with accented Unicode characters. XSD string length counts schema characters; HTTP/gateways count actual wire bytes.
- **Missing values:** `minOccurs="0"` (element omitted) differs from an empty element (`<title/>`) and `xsi:nil="true"` when `nillable="true"`; never substitute one for another unless the contract allows it.
- **Application limits:** cross-field constraints, per-account quotas, document viewing permissions, and file checksum/format checks must be handled by business or specialized components.
- **Versioning:** raising `maxOccurs=3` to `maxOccurs=10` can increase load; tightening `maxLength` from 120 to 40 can break older clients. Evaluate compatibility and versioning plans for any change.

## 4. Defining Message Size: Be Explicit About What Is Measured

A SOAP message passes through multiple representations:

```text
Java objects / business values
       |
       v
XML Payload + SOAP Header + SOAP Envelope
       |
       +---- If inline Base64 attachment: binary data expands ~4/3x
       |
       +---- If MTOM/XOP: MIME multipart + XML part + binary parts
       |
       v
HTTP request/response (headers, body, possibly chunked)
       |
       v
TLS, proxy, gateway, server container, and SOAP stack
```

**There is no single "message size" unit** applicable to every system. Clearly publish which layer each limit measures.

### 4.1. Commonly Confused Size Measurements

| Limit Type | What Is Measured | Why They Differ |
| --- | --- | --- |
| XML field value | String length, element counts, binary octets per XSD | Reflects contract data, not transmission overhead. |
| XML Payload | Business element inside SOAP Body | Excludes SOAP Envelope/Headers and framing overhead. |
| SOAP Envelope XML | Full serialized XML including Header and Body | Namespaces, security headers, signatures, and encryption add size. |
| HTTP entity body | Body bytes sent over HTTP (XML or MIME multipart) | Differs from SOAP Envelope with attachments or content coding. |
| Decompressed/decoded data | XML, text, files, and structures after decompression/decoding | Can far exceed wire bytes. |
| Total HTTP request | Request line, HTTP headers, and body | Reverse proxies/containers may enforce separate per-part limits. |
| In-memory footprint | Object trees, DOM, JAXB objects, buffers, temporary data | Often far larger than input bytes; never infer directly from Content-Length. |

For instance, "max 2 MiB" must be stated concretely: "**HTTP request body at most 2,097,152 bytes after applying agreed Content-Encoding rules**," alongside a separate compressed-input cap if compression is allowed. Both parties must know when and where measurement happens.

### 4.2. How Much Does Base64 Expand Size?

When sending binary inline as Base64 inside XML, the raw Base64 string length (excluding whitespace, XML tags, and SOAP Headers) is:

```text
base64EncodedLength(n) = 4 * ceil(n / 3)
```

where `n` is input binary bytes. For 262,144 bytes (256 KiB), standard Base64 is **349,528 ASCII characters**, roughly **341.34 KiB** in UTF-8 without line breaks.

**Budget example:** 3 documents × 256 KiB = 768 KiB binary. Inline Base64 alone for 3 documents reaches roughly **1 MiB** before adding tags, namespaces, Headers, signatures, and metadata. Thus, "256 KiB per file" does not imply a 768 KiB total request limit.

Using **MTOM/XOP** transmits binaries in MIME parts instead of inline Base64 expansion, yet files still count toward total request limits and still require limits on attachment count, per-part size, and content types.

### 4.3. Illustrative Budget for `SubmitDocuments`

Suppose the architecture accepts small files and sets conservative caps:

| Illustrative Rule | Value | Where Enforced |
| --- | --- | --- |
| Documents per request | 1–3 | XSD `minOccurs/maxOccurs`, endpoint tests. |
| Binary per document | Max 256 KiB after Base64 decode | XSD `maxLength` on `base64Binary` when inline; runtime attachment/binary checks. |
| Total document binary | Max 768 KiB | Endpoint/attachment handler and resource quotas; derived from 3 files × 256 KiB. |
| HTTP request body | Max 2 MiB (2,097,152 bytes) | Gateway, HTTP server, streaming reader; specify pre/post-decompression clearly. |
| Decompressed SOAP Envelope XML | Max 2 MiB | Layer able to cap XML post-decompression before full processing. |
| XML tree depth | Max 32 levels | Parser/application limits where supported by platform. |
| XML element count per message | Max 10,000 | Parser/streaming filter/application limits where supported by platform. |
| Request processing time | Per system SLA | Gateway, HTTP timeouts, thread pools, downstream calls. |
| Concurrent requests / quota | Per capacity and client policy | Gateway, rate limiter, admission control. |

**This is a design example, not a Spring-WS or SOAP default.** Numbers must be tuned from real load tests, file profiles, security overhead, and SLAs. If MTOM is enabled, add caps for **each MIME part**, total parts, total MIME body, and overhead; if only plain XML is allowed, explicitly reject unsupported content types.

### 4.4. Common Pitfalls When Enforcing Byte Limits

1. **Do not rely solely on `Content-Length`.** Requests may use chunked transfer encoding or pass through modifying proxies; enforce limits on bytes actually read.
2. **Compression:** small compressed HTTP bodies can balloon once decompressed. Cap both compressed and decompressed sizes, or disallow unsupported content codings.
3. **Signed/encrypted XML:** signatures, keys, timestamps, and encryption expand message size; size budgets for secured messages need headroom.
4. **Unicode:** non-ASCII characters (such as Vietnamese diacritics) take multiple UTF-8 bytes; XSD `xs:maxLength` on strings is not a byte limit.
5. **DOM/JAXB:** loading entire XML trees or files into memory consumes far more RAM than raw wire bytes. A 2 MiB request does not consume only 2 MiB of RAM.
6. **Both requests and responses:** enforce limits on inbound requests and outbound responses, including SOAP Faults and large lists.
7. **Multi-hop paths:** clients, reverse proxies, SOAP gateways, endpoints, and partners must agree on the effective limit; the lowest limit along the path dictates what passes.

## 5. Defining Security Requirements Right in Contract-First Design

### 5.1. Minimal Threat Model

| Risk | Example | Contract/Operational Mitigation |
| --- | --- | --- |
| Eavesdropping in transit | Third party reads contract contents inside SOAP body | Properly configured TLS; when end-to-end confidentiality across intermediaries is needed, use message encryption. |
| Client spoofing | Unauthorized app calls `SubmitDocuments` | mTLS, tokens, or supported authentication verified at the receiver. |
| Payload or header tampering | Amounts or privileges modified in flight | Message signatures covering explicit parts, integrity verification, and identity binding. |
| Message replay | Attacker replays a previously signed command | Timestamps, nonces/message IDs, validity windows, replay caches, business idempotency. |
| Unauthorized access | Valid client reads/submits another customer's documents | Authorization scoped by tenant, user, operation, and business object. |
| XML parser attacks | DTD/XXE, entity expansion, deeply nested payloads | Disable external entities/DTDs unless required; hardened parser and resource caps. |
| Resource exhaustion | Giant payloads, excessive files, connection floods | Byte limits, part limits, concurrency quotas, timeouts, rate limits, monitoring. |
| Leakage in faults/logs | Faults or logs contain tokens, documents, or keys | Redact sensitive data, control logging, never return stack traces to clients. |

These controls complement one another: **XML Schema does not enforce authorization**, **TLS does not protect data past a TLS-terminating gateway**, and **WS-Security does not replace resource limits**.

### 5.2. TLS and mTLS: Protecting the Transport Channel

- **TLS** encrypts and authenticates the connection between two endpoints of a hop; verify server certificates and configure versions/ciphers per current policy.
- **mTLS** adds client certificates to authenticate the connecting party. Define trusted CAs, certificate chains, validity periods, revocation checks, renewal lifecycles, and how certificate identities map to application permissions.
- In a `client → gateway → backend` path where the gateway terminates TLS, the first hop's TLS security **does not automatically extend past the gateway**. Secure subsequent hops with TLS and evaluate whether **message-level** signatures/encryption are needed.

Integration contracts should state HTTPS endpoints, one-way vs. mutual TLS, accepted client identities, and certificate issuance/rotation policies; never store passwords or private keys inside WSDL/XSD.

### 5.3. WS-Security: Protecting at the SOAP Message Level

WS-Security specifies how security elements sit inside the **SOAP Header** so parties can exchange and verify tokens, signatures, or encrypted content under compatible profiles.

Requirements to agree upon:

1. **Authentication mechanism?** Policy-approved tokens or X.509 certificates; who issues and who trusts them.
2. **Which parts are signed?** Signing only the Body may leave routing info or critical headers unprotected. Explicitly specify signed parts, IDs, and defenses against signature wrapping.
3. **Encrypt fields or entire message?** If yes, who can decrypt, which algorithms are allowed, and which intermediaries must inspect content?
4. **Clocks/timestamps:** clock skew tolerance, validity window, stale-message handling, and time synchronization.
5. **Replay protection:** duplicate detection via `MessageId`/nonce/signature or business idempotency, state retention window, scoped per client.
6. **Key management:** keystores/truststores, certificate aliases, rotation, revocation, and private key access controls.
7. **Algorithms:** signature, digest, encryption, and canonicalization suites supported by both sides and compliant with organizational policy.
8. **Failures:** SOAP Faults and error info sufficient for client handling without leaking tokens, full signatures, private keys, or internals.

*Abbreviated positional illustration* of a WS-Security header:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:doc="urn:example:documents:v1">
    <soap:Header>
        <wsse:Security soap:mustUnderstand="1">
            <wsu:Timestamp wsu:Id="TS-1">
                <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
                <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
            </wsu:Timestamp>
            <!-- In real messages, tokens, Signature,
                 EncryptedData, and references are required per security profile. -->
        </wsse:Security>
    </soap:Header>
    <soap:Body>
        <!-- SubmitDocumentsRequest payload per contract XSD. -->
    </soap:Body>
</soap:Envelope>
```

**This is neither an authenticated message nor a validly signed one:** the sample Timestamp only shows placement and does not prove replay protection. Production systems must generate and verify the full standard structures required by WS-Security policy. `mustUnderstand="1"` only tells a matching receiving node it must process the header's semantics; it **does not verify signatures by itself**.

### 5.4. XML Security: Hardening the Parser Before Data Becomes Java Objects

Because SOAP uses XML, it faces specific risks:

- **XXE (XML External Entity):** parsers access external resources, read local files, or make network calls if DTDs/external entities are enabled.
- **Entity expansion / billion laughs:** expanding nested entities creates huge payloads from tiny inputs.
- **Extreme depth and node counts:** syntactically valid XML that spikes CPU and RAM.
- **XPath/XSLT and complex XML steps:** restrict features and resources in the tools used.
- **XML Signature Wrapping:** an application verifies a signature on one element while business logic processes a different element with the same semantic name; bind verification directly to the exact processed element.

Configure parsers safely: **disable DTDs/external entities unless strictly required**, block arbitrary external schema fetches, enable secure processing, and cap size and depth; inspect every XML parser along the path, including gateways, security libraries, JAXB, and XML transformers.

Never implement XML Signature verification by comparing raw XML strings. Use maintained WS-Security/crypto libraries configured to verify exact signed elements and digests.

### 5.5. Authentication Is Not Authorization

A request with a valid signature only proves that authentication and integrity checks passed per policy. **It does not prove the client is authorized to invoke the operation or act on that `documentId`.**

Example business verification sequence:

```text
1. Authenticate client identity / certificate / token.
2. Verify signature, timestamp, and replay protection.
3. Resolve client's tenant and business role.
4. Check SubmitDocuments permission for that specific tenant.
5. Check requestId/idempotency and business data rules.
6. Only then persist data or trigger business side effects.
```

Exact ordering depends on architecture, yet all checks must pass before mutating business state.

## 6. Capturing Constraints in the Contract Documentation Bundle

A complete contract typically spans multiple artifacts:

| Artifact | Recommended Contents |
| --- | --- |
| **XSD** | Data types, min/max bounds, patterns, enums, element counts, namespaces, absence/nil rules. |
| **WSDL** | Operations, requests/responses, SOAP 1.1/1.2 bindings, and headers defined for exchanges. |
| **WS-Policy / WS-SecurityPolicy** (when compatible) | Security assertions mutually understood and enforced by both sides' tooling. |
| **Integration profile / supplemental API contract** | Which layer byte limits measure, MIME/MTOM rules, timeouts, rate limits, compression, encoding, and rules XSD/WSDL cannot express. |
| **Security profile** | TLS/mTLS, trusted identities/certificates, signed parts, header security, algorithms, timestamps, replay protection, key rotation, error handling. |
| **Conformance test cases** | Positive/negative cases, byte boundaries, binary payloads, signatures, Faults, and cross-version behavior. |

Example integration summary (numbers are illustrative):

```yaml
# Example contract profile, not a directly runnable Spring-WS config file.
operation: SubmitDocuments
soapVersion: "1.1"
encoding: UTF-8
input:
  namespace: "urn:example:documents:v1"
  schema: "documents-v1.xsd"
  minDocuments: 1
  maxDocuments: 3
  binaryBytesPerDocumentMax: 262144
transport:
  allowedContentTypes:
    - "text/xml"
  requestBodyBytesMax: 2097152
  responseBodyBytesMax: 2097152
  contentEncoding: identity
  mtomEnabled: false
security:
  tlsRequired: true
  mutualTlsRequired: true
  wsSecuritySignatureRequired: true
  signedParts:
    - "SOAP Body"
    - "WS-Security Timestamp"
  timestampToleranceSeconds: 300
  replayProtectionRequired: true
```

This sample profile **does not replace** XSD or WS-SecurityPolicy. Systems must translate it into real configurations for gateways, HTTP servers, Spring-WS, WSS4J, clients, and operational policies. The example assumes **inline XML only**; enabling MTOM requires adjusting `allowedContentTypes`, MIME limits, and byte measurement rules.

`signedParts` here only expresses intent; exact WS-Security signing targets depend on the policy and library used.

## 7. Implementing Controls in Spring Web Services

### 7.1. XSD Validation at the Endpoint Layer

Spring-WS provides schema validation interceptors such as `PayloadValidatingInterceptor`. Below is a **partial Java configuration** illustrating request and response validation against the designed XSD:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

public class ValidationConfiguration {

    @Bean
    public PayloadValidatingInterceptor payloadValidatingInterceptor() {
        PayloadValidatingInterceptor interceptor =
                new PayloadValidatingInterceptor();

        interceptor.setXsdSchema(
                new ClassPathResource("xsd/documents-v1.xsd"));
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);
        return interceptor;
    }
}
```

This assumes `xsd/documents-v1.xsd` is on the classpath and the interceptor is **registered into the Spring-WS endpoint interceptor chain** per your configuration. Declaring the bean alone **does not guarantee it runs on requests** without proper interceptor registration.

XSD validation only enforces schema rules. Input byte limits, parser hardening, WS-Security checks, authorization, and replay protection must all be added separately.

**Version note:** exact APIs and registration mechanisms vary across Spring-WS/Spring Boot versions. Verify against your project's dependencies and official documentation before production use.

### 7.2. Enforce Size Limits Before Building Huge Objects

Suppose an endpoint uses JAXB to receive data:

```java
@Endpoint
public class DocumentEndpoint {

    private static final String NS = "urn:example:documents:v1";

    @PayloadRoot(
        namespace = NS,
        localPart = "SubmitDocumentsRequest")
    @ResponsePayload
    public SubmitDocumentsResponse submit(
            @RequestPayload SubmitDocumentsRequest request) {
        // Assumes JAXB classes are generated or defined from the XSD.
        // Enforce authorization, replay protection, and business logic at appropriate layers.
        return documentService.submit(request);
    }
}
```

This is only an **illustrative skeleton**, not a standalone compilable Java class: JAXB classes, `documentService`, imports, and wiring are supplied by the application.

HTTP body and XML size limits **must be enforced before the endpoint constructs or holds huge object trees**. If you wait until inside `submit(...)` to check a 100 MiB request, the system has already spent resources parsing and unmarshalling it. Therefore:

1. **Gateway/reverse proxy** rejects oversized requests and enforces timeouts, connection limits, and rate limits.
2. **HTTP servlet container / transport layer** enforces body caps, streaming limits, and connection rules where supported.
3. **SOAP parser/message factory** applies hardened XML settings, restricting DTDs/external entities, entity expansion, depth, and element counts where supported.
4. **Schema validation interceptor** validates payloads against XSD.
5. **Security interceptor** enforces WS-Security requirements and raises appropriate errors on failures.
6. **Endpoint/domain** enforces authorization, cross-field consistency, idempotency, and per-principal quotas.

Never assume every limit is exposed as a single built-in Spring-WS property. Many limits live in the server/container, gateway, or XML parser library; verify configurations against your actual stack.

### 7.3. WS-Security and WSS4J

Spring-WS integrates with WSS4J to create or verify WS-Security elements. Example checks needed in a system requiring signatures and timestamps:

```text
Inbound SOAP message
  |
  +-- Select SOAP role/actor and required header policy
  |
  +-- Verify WS-Security Timestamp (validity window)
  |
  +-- Verify signature over required parts
  |     +-- Certificate trust / identity / chain
  |     +-- Verify exact elements actually covered by signature
  |
  +-- Replay protection / idempotency check
  |
  +-- Map identity and authorize operation
  |
  +-- Process payload per XSD and business rules
```

The diagram shows **required checks**, not a rigid framework interceptor execution order.

Agree with clients on all WSS4J/WS-Security inputs: token types, signatures, algorithms, truststores, aliases, signed parts, timestamps, and Faults. Never put test certificates or hardcoded passwords in contract docs or production code.

### 7.4. SOAP Faults vs. HTTP Errors

When limits are violated, specify the **error response channel**:

| Error | Typical Detection Layer | Usually Appropriate Response |
| --- | --- | --- |
| HTTP body exceeds gateway limit | Gateway/reverse proxy | HTTP `413 Content Too Large` (or matching gateway behavior); may lack SOAP Fault since SOAP was never parsed. |
| Malformed XML / unreadable Envelope | SOAP parser/stack | SOAP Fault if the stack parsed enough to respond; HTTP error if rejected at HTTP layer. |
| XSD-invalid payload | Validation interceptor | SOAP Fault matching SOAP version and app conventions. |
| Required `mustUnderstand` header unrecognized | Target SOAP node for that actor/role | SOAP Fault with `MustUnderstand` code. |
| Invalid signature, token, or timestamp | Security interceptor | Security error/Fault per WS-Security and policy. |
| Caller unauthorized to submit documents | Authorization layer | Safe authorization error without exposing internal rules. |
| Quota exceeded or too many requests | Gateway/rate limiter/app | Consistent throttling/error with retry guidance where appropriate. |

SOAP 1.1 and SOAP 1.2 have different Fault formats. **Never** claim "every error returns HTTP 500 with the exact same Fault," because gateways can reject traffic before SOAP parsing, and transport bindings have their own rules.

## 8. Protecting Compatibility When Limits Change

### 8.1. Tightening Limits Can Break Existing Clients

Suppose `documents-v1.xsd` initially allows `maxOccurs=10`, and later the service reduces it to `maxOccurs=3`. Although both are valid XSDs, clients sending 5 documents start failing. That is a **breaking change** for those clients.

Coordinate contract versioning, advance partner notice, transition periods, and conformance tests. Never silently tighten infrastructure caps and leave clients hitting unexpected failures.

### 8.2. Relaxing XSD Can Create Resource Exhaustion

If `maxOccurs` rises from 3 to 100 while each document remains capped at 256 KiB, binary data alone reaches **25 MiB**, far exceeding the illustrative 2 MiB HTTP body cap. Therefore, changes to **schemas, sizes, infrastructure, and SLAs must be evaluated together**.

Even when a relaxation looks "backward-compatible," it can still impact memory, timeouts, concurrency, and signature/decryption overhead.

### 8.3. Security Changes Require Coordination

Rotating certificates, changing algorithms, altering WS-Security Header structure, or changing signed-parts policies can prevent client and server from talking even when payloads still pass XSD validation.

A compatibility plan should define:

- Dual-running old and new certificates during rollover windows, plus old-certificate revocation.
- Lead time for partners to upgrade security configurations.
- Behavior when headers are missing, roles mismatch, signatures are missing, or timestamps expire.
- Non-sensitive metrics/logs to detect clients still using old security configs.
- Pre-production testing gates before allowing production traffic.

## 9. Testing Limits: Measure the Right Boundary at the Right Layer

Test suites must cover the **happy path**, near-boundary values, over-boundary values, and adversarial payloads. Suggestions for `SubmitDocuments`:

| Test | Input | Expected |
| --- | --- | --- |
| Minimum document count | 1 valid `document` | Accepted by XSD. |
| Maximum document count | 3 valid `document`s | Accepted by XSD. |
| Over document limit | 4 valid `document`s | Rejected by `maxOccurs`. |
| ID too short | `requestId="ABC"` | Rejected by `minLength`/pattern. |
| Title at exact boundary | Valid 120-character `title` | Accepted by XSD. |
| Title over boundary | 121-character `title` | Rejected by XSD. |
| Minimum amount | `0.01` | Accepted by XSD. |
| Below minimum amount | `0.00` or `-1` | Rejected by XSD. |
| Too many decimal digits | `1.234` | Rejected by `fractionDigits=2`. |
| Exact file size limit | Binary value exactly 262,144 bytes | Satisfies `maxLength` facet if other conditions hold. |
| Oversized file | Binary value 262,145 bytes | Rejected by XSD `maxLength` when validated. |
| HTTP body at exact threshold | 2,097,152-byte HTTP entity body | Passes byte limit; still subject to schema, policy, and content checks. |
| HTTP body over threshold | 2,097,153-byte HTTP entity body | Rejected by gateway/container per configuration. |
| Decompression bomb | Small HTTP body expanding past limit | Rejected at decompressed cap or due to unsupported `Content-Encoding`. |
| XML with external entity | Payload attempting DTD/XXE | Hardened parser blocks dangerous resolution. |
| Deep/high-node-count XML | Near/over depth and element caps | Rejected before exhausting resources. |
| Security header missing signature | XSD-valid request body | Rejected by WS-Security policy. |
| Expired timestamp or replay | Replayed message | Rejected by security/anti-replay policy. |
| Unauthorized operation | Valid signature, wrong tenant | Rejected at authorization layer. |
| Client on older schema | Differing v1/v2 requests | Behaves per backward-compatibility policy. |

**Separate two test goals:** validating XSD with standalone payloads, and integration testing full SOAP Envelopes over HTTP/gateway. Calling the Java endpoint method directly in unit tests bypasses transport byte limits and SOAP Header handling.

### 9.1. Using CLI Tools to Validate Payloads Against XSD

If `xmllint` is available with the XSD saved as `documents-v1.xsd` and XML payload as `request.xml`:

```bash
# Confirm XML is well-formed
xmllint --noout request.xml

# Validate standalone payload against XSD
xmllint --noout --schema documents-v1.xsd request.xml
```

This checks the **standalone payload**, not the full SOAP Envelope. To validate a full SOAP Envelope, use a SOAP-aware tool or extract the Body payload against the corresponding schema.

### 9.2. Integration Testing and Observability

In production systems, track blocked requests by cause: body limit exceeded, schema violation, security failure, timeout, and rate limit. Log **request ID**, endpoint, SOAP version, body size, error category, and detection hop; never log raw SOAP bodies, Authorization headers, passwords, or private keys by default.

Combine controlled small-scale load tests, under/at/over-threshold boundary tests, and CPU/RAM/signature-verification benchmarks to pick realistic limits. Avoid running destructive load tests directly against production.

## 10. Hands-On Exercises

### Exercise 1: Classify Constraints

Given these rules:

1. `orderId` is 8–40 characters.
2. SOAP request is at most 2 MiB over HTTP.
3. Each request has at most 3 documents.
4. Clients must use an enterprise-trusted certificate.
5. One client sends at most 100 requests/minute.

Choose where each is primarily specified and enforced.

**Suggested answer:** (1) and (3) in XSD; (2) published in the integration profile and enforced at the gateway/HTTP server; (4) security profile and TLS/mTLS/truststore; (5) rate limiter/gateway and application quotas. Every rule needs integration testing, though not every rule can be expressed in XSD.

### Exercise 2: Base64 and Message Size Budgets

A request carries 3 files of 256 KiB each. If sent as inline Base64, roughly how many UTF-8 bytes does the raw Base64 text alone occupy?

**Answer:** Each 262,144-byte file becomes `4 × ceil(262144/3) = 349528` Base64 characters. Three files yield `1,048,584` ASCII/Base64 bytes (~1 MiB) before XML/SOAP tags and WS-Security. Even though the raw binary data totals 768 KiB, the request cannot use 768 KiB as its wire byte limit.

### Exercise 3: Understanding What XSD Protects

XSD specifies `xs:maxLength=262144` on `xs:base64Binary`. Can you drop the HTTP body limit altogether?

**Answer:** No. XSD only caps the decoded **binary value** (when validation runs). SOAP Headers, other XML elements, multiple files, MTOM parts, malicious payloads, or parsing overhead can still exhaust resources. You need limits at transport, parser, and application layers alike.

### Exercise 4: Evaluating Security Responses

A client sends a schema-valid request missing the mandatory WS-Security signature. May the server process business data simply because JAXB unmarshalling succeeded?

**Answer:** No. Schema validation and unmarshalling do not substitute for security verification. The server must enforce authentication/integrity/timestamp/authorization policies before allowing business side effects and return an appropriate error when the signature is missing.

### Exercise 5: Contract Changes

Version v1 allows 1–3 files, max 256 KiB each, and a 2 MiB HTTP body. Version v2 wants to raise this to 1–20 files. What must be reviewed?

**Suggested answer:** Update `maxOccurs` and XSD/WSDL compatibility plans; recalculate total binary bytes and Base64/MTOM overhead; deliberately adjust or retain the HTTP body cap; review CPU/RAM, timeouts, concurrency, quotas, signing/encryption, and error behavior; test client/server/gateway at and past the new boundary. Never edit `maxOccurs` in isolation while ignoring load budgets.

## 11. Pre-Handoff Contract Design Checklist

- [ ] Every key business element has appropriate data types, requiredness, and bounds in XSD.
- [ ] `minOccurs`/`maxOccurs`, `minLength`/`maxLength`, formats, and numeric constraints are boundary-tested.
- [ ] Rules for nil, empty elements, default values, and optional fields are explicitly specified.
- [ ] HTTP body limits are defined **in bytes**, distinguishing pre- vs. post-decompression and chunked streaming.
- [ ] Post-decompression XML limits, depth, node counts, timeouts, and parser limits are defined where supported.
- [ ] If files are included: per-file limits, total file limits, MIME part counts, content types, content inspection, and inline Base64 vs. MTOM choice are specified.
- [ ] Client and server agree on SOAP version, namespaces, schemas, and SOAP Fault conventions.
- [ ] TLS/mTLS, trusted certificates, signatures, signed parts, timestamps, replay protection, and authorization policies are agreed upon.
- [ ] XML parsers and security verifiers are hardened against XXE, entity expansion, and signature wrapping.
- [ ] Test suites cover contracts/XSD through gateway, Spring-WS endpoints, SOAP clients, and WS-Security interceptors.
- [ ] Plans exist for version/limit changes, certificate rollover, and metrics/logs that never leak sensitive data.

## Summary

A solid SOAP contract answers simultaneously **what data is valid**, **how much resource the system accepts**, and **who may send/process messages under what security conditions**. XSD defines shape and value constraints; WSDL describes SOAP operations; security policies and integration profiles supply requirements outside XSD. Spring-WS, SOAP clients, interceptors, XML parsers, gateways, and infrastructure must **faithfully enforce what was agreed**.

In contract-first Spring Web Services development, never treat `schema-valid`, `small enough`, and `trusted enough` as the same property. They are distinct conditions, and only by combining boundary testing, certificate management, Fault handling, and multi-layer resource controls can a SOAP service integrate reliably in enterprise environments.
