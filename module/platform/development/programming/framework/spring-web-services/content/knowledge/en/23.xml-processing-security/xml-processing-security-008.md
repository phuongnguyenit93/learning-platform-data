# Bounding SOAP, Multipart, and Post-Decompression Sizes

## Learning Objectives

In the **XML Processing Security** chapter of module **SPRING_WEB_SERVICES**, this lesson shows how to place resource limits across **multiple boundaries** when deploying contract-first Spring Web Services (Spring-WS). Enterprise SOAP services may receive XML over HTTP, MIME `multipart/related` with SwA/MTOM, payloads compressed with HTTP `Content-Encoding`, or attachments such as ZIP/PDF/Office files that business logic decompresses. **A 10 MB request limit does not mean all data created in memory is capped at 10 MB.**

This lesson focuses on three questions: *where bytes are counted*, *who must reject before allocating resources*, and *how to verify that a small compressed payload cannot balloon into hundreds of MB or millions of XML nodes*. This complements XSD/WSDL design, JAXB, interceptors, SOAP Faults, TLS, WS-Security, and partner interoperability testing rather than replacing them.

After completing this lesson, you will be able to:

1. Distinguish the sizes of **HTTP wire bodies**, **post-`Content-Encoding` representations**, **the full MIME package**, **SOAP Envelope XML**, **decoded attachments**, **XML Infoset/DOM**, and **data extracted from files inside attachments**.
2. Explain why a valid `Content-Length`, `Transfer-Encoding: chunked`, HTTP/2 `DATA` frames, and a small SOAP Body are all **insufficient** to determine total processing cost.
3. Set independent budgets for requests, multipart, part counts, individual parts, XML depth/nodes/attributes, post-decompression data, timeouts, heap/temp disk, and concurrency.
4. Distinguish HTTP **413 Content Too Large**, parser/protocol errors, SOAP Faults, and business errors; recognize stages where **no SOAP Envelope exists yet** to carry a Fault.
5. Configure early limits at the reverse proxy/API gateway and verify no bypass path reaches the Spring-WS backend directly.
6. Understand **CVE-2026-59349 (published November 19, 2026)** and the difference between Spring-WS 4.1.4 and patched releases regarding `maxMessageSize`.
7. Avoid confusing `spring.servlet.multipart.max-request-size` for Servlet/Spring MVC multipart uploads with automatic limits for SOAP MTOM/SwA `multipart/related`.
8. Write Java helpers to read/copy streams within byte budgets, decompress gzip with bounds on **both input and output bytes**, and prevent ZIP bombs when unpacking archives.
9. Apply safe XML parser settings: block DTD/XXE and cap entity expansion, XML depth, element/attribute counts, and text size.
10. Test pre-/post-decompression size limits, SOAP 1.1/1.2, MTOM multipart, chunked encoding, Faults, mTLS/WS-Security, and compatibility across library upgrades.

## 1. The Problem: Small on the Wire, Huge in Memory

Suppose a system exposes `UploadInvoice`: a client sends a SOAP Body containing metadata plus a compressed accounting file. Seeing only a 2 MiB payload, the gateway lets it through; downstream code unpacks 200 MiB of PDF/CSV/ZIP data or builds millions of XML nodes. The server can suffer:

- `OutOfMemoryError` when the message factory/SAAJ builds a DOM or buffers.
- High CPU from XML entity expansion or nested decompression.
- Full temporary disk from MIME parts, ZIP entries, or scanning/quarantine data.
- Request threads held too long, exhausting connection pools.
- Oversized SOAP responses returned to a SOAP client exhausting the caller's heap.
- Timeouts/502 errors occurring before `@Endpoint` or `EndpointExceptionResolver` can respond.

None of this requires the XSD/WSDL to be broken. **An XML contract describes data semantics, not resource budgets across every transport, parser, decompression, and storage layer.**

### 1.1. Three Scenarios That Slip Past Naive Limits

| Scenario | Seemingly Sufficient Limit | Remaining Gap |
| --- | --- | --- |
| 50 KiB SOAP XML with DTD creating many entities | 1 MiB HTTP body | Entity expansion makes the parser allocate vastly larger data. |
| 1 MiB gzip HTTP request unpacking to 80 MiB | Gateway blocks requests over 10 MiB | Gateway may count only **compressed** bytes while the app processes decompressed bytes. |
| 4 KiB SOAP Body with `xop:Include` and 100 MiB attachment | XSD `maxLength` on XML metadata | Binary attachments are not bounded by `documentId`'s `maxLength`. |

Another risk: 20 concurrent 10 MiB requests can consume far more memory than a single 100 MiB request when parsers retain multiple copies of XML, MIME, and JAXB objects simultaneously.

## 2. The Data Chain Where Limits Must Be Counted

```mermaid
flowchart TD
    Client["SOAP client / sender"] --> Net["TLS, HTTP framing: Content-Length / chunked / HTTP/2"]
    Net --> Gateway["Gateway: body size, timeout, concurrency"]
    Gateway --> Decode["Content-Encoding decoder if enabled: gzip / deflate"]
    Decode --> Mime["MIME multipart/related: part count, header/part sizes"]
    Mime --> Envelope["SOAP Envelope XML: bytes + depth + attributes + nodes"]
    Mime --> Attach["Attachment bytes: per-part + total"]
    Envelope --> Sec["WS-Security, schema validation, JAXB"]
    Sec --> Endpoint["@Endpoint / application service"]
    Attach --> Endpoint
    Endpoint --> Expand["Extract ZIP/PDF/Office if required by business"]
    Expand --> Sink["Quarantine / scan / storage + resource budget"]
```

The arrows show a **control-boundary model**, not a claim that every stack decompresses, parses MIME, and checks WS-Security in one fixed order. For instance, a gateway might decompress before forwarding; SAAJ might materialize the entire message before interceptors; or some clients might invoke over JMS without HTTP.

### 2.1. Naming Each Quantity Separately

| Quantity | Unit | When Measured | Why It Differs from the Others |
| --- | --- | --- | --- |
| `B_http` | bytes | HTTP content reaching the limit layer; may still be `gzip`-encoded | Excludes HTTP chunk delimiters; exact visibility depends on layer. |
| `B_decoded` | bytes | After stripping `Content-Encoding` if present | Can be many times larger than `B_http`. |
| `B_mime` | bytes | Full MIME body including root, MIME headers, boundaries, and attachments | SOAP Envelope is only one part. |
| `N_parts` | integer | After MIME parser identifies parts | Many small parts still cause CPU/metadata overhead. |
| `B_part_i` | bytes | Decoded bytes of attachment part `i` | Separate from root XML size. |
| `B_xml` | bytes | Serialized SOAP Envelope XML after MIME/content decoding | Does not reflect Java object count after DOM/JAXB. |
| `N_nodes`, `D_xml` | integers | Inside the XML parser | Small XML can still produce excessive nodes/depth under entity expansion. |
| `B_extracted` | bytes | After unpacking ZIP/gzip contents inside attachments | Can multiply size a second time. |
| `C_inflight` | requests | In gateway/server | Multiplies average per-request resource usage. |

**Never add or subtract numbers from different layers as if they measured the same byte stream.** For example, `B_mime` may be measured after HTTP content decoding, whereas `B_http` may be measured before gzip decompression.

### 2.2. `Content-Length` Is Not the Final XML Size

In HTTP/1.1, `Content-Length` counts HTTP content octets under HTTP framing when `Transfer-Encoding` is absent. It is not:

- The character count `String.length()` of the SOAP XML.
- The byte size of only the business element inside the Body.
- The total bytes after decoding `Content-Encoding: gzip`.
- The size of PDF/ZIP data once unpacked by the application.
- The heap memory DOM, JAXB, and WS-Security will allocate.

Moreover, `Content-Length` may be absent when HTTP/1.1 uses chunked encoding or HTTP/2 uses frame-level sizing. **Enforce real byte counting**, not just `request.getContentLengthLong() > limit`.

## 3. Designing a Contract-Aligned Resource Budget

No single default fits every SOAP service. Categorize operations:

- `GetOrder` lookup exchanging only small XML.
- `SubmitDocument` carrying MTOM/PDF.
- `ImportBatch` carrying a ZIP with multiple files.
- Internal SOAP clients receiving responses from partially untrusted downstream services.
- Admin-only imports with higher quotas that still **never bypass baseline safety limits**.

### 3.1. Illustrative Budget Example

**These are lesson examples, not Spring-WS or Spring Boot defaults.**

| Boundary | Example Cap | Purpose |
| --- | ---: | --- |
| HTTP request content at gateway | 12 MiB | Stop oversized inputs ahead of Spring-WS. |
| Full body after `Content-Encoding` | 20 MiB | Stop gzip/deflate inflation at the decoder layer. |
| Serialized SOAP Envelope XML | 2 MiB | Prevent overly large XML parses. |
| MIME part count | 4 | Bound MIME parts and metadata overhead. |
| Single attachment | 8 MiB | Cap each uploaded file. |
| Total attachment bytes | 16 MiB | Prevent many individually valid parts from summing past quota. |
| XML nesting depth | 64 | Prevent overly deep XML trees. |
| XML element count | 100,000 | Prevent excessive node counts. |
| Aggregate text nodes | 2 million chars | Stop abnormal text volume; does not replace byte limits. |
| Archive entries | 100 | Stop ZIPs with excessive files. |
| Single extracted entry | 8 MiB | Keep one entry from expanding unbounded. |
| Total extracted archive bytes | 32 MiB | Stop ZIP bombs. |
| Concurrent upload connections | 8 | Cap aggregate memory/temp disk and bandwidth. |

**Threshold note:** if a contract genuinely needs 100 MiB PDFs, do not simply raise `B_http` to 100 MiB and assume safety. Tune total multipart limits, streaming, disk quotas, malware scanning, proxy timeouts, and memory budgets together.

### 3.2. Distinguish MiB from MB

- `1 MiB = 1,048,576 bytes`.
- `1 MB = 1,000,000 bytes` in SI.

Settings in Nginx, Spring Boot, and message factories may accept `m`, `MB`, or raw `long` bytes with different conventions. Check product documentation and test **right at the boundary** rather than assuming every `"10M"` means the exact same byte count.

### 3.3. Account for Consumption Under Concurrency

Suppose 8 concurrent requests each bring a 12 MiB body, and the pipeline holds an average of three equivalent copies/representations. A rough estimate of concurrent in-memory data is:

```text
8 * 12 MiB * 3 = 288 MiB
```

This is only a **rough estimate**: DOM/JAXB objects and Java metadata can take more, whereas disk-backed streaming can take less. Size caps do not replace stress testing across **concurrency, heap size, GC, temporary disk, and latency**.

## 4. HTTP Framing: `Content-Length`, Chunked, and HTTP/2

### 4.1. Fixed-Length HTTP/1.1

```http
POST /ws/orders HTTP/1.1
Host: api.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"
Content-Length: 842

[842 bytes of HTTP request content per framing]
```

If headers are valid and the client behaves properly, `Content-Length` lets the gateway reject over-limit requests early. Still, never treat it as sole proof: handle chunked traffic and enforce byte counting at the reading layer.

### 4.2. Chunked HTTP/1.1

```http
POST /ws/orders HTTP/1.1
Host: api.example.test
Content-Type: text/xml; charset=utf-8
Transfer-Encoding: chunked
SOAPAction: "urn:example:orders:v1/GetOrder"

[hex chunk sizes, chunk data, terminating 0 chunk]
```

Chunked encoding is **valid** framing. Lacking `Content-Length` does not mean the body cannot be bounded: gateways/containers still count total decoded bytes and abort once the threshold is crossed.

### 4.3. Sending Both CL and TE Is a Framing Error

RFC 9112 states a sender **must not** send both `Content-Length` and `Transfer-Encoding` in HTTP/1.1. Receivers apply defensive rules, yet ambiguous framing remains invalid. This touches **HTTP request smuggling** if a proxy and backend disagree on message boundaries.

**Never send malformed requests to test unauthorized external systems.** Run negative framing tests only in controlled environments using standard HTTP parser libraries.

### 4.4. HTTP/2

HTTP/2 uses `DATA` frames rather than HTTP/1.1 `Transfer-Encoding: chunked`. When a gateway downgrades HTTP/2 to HTTP/1.1, it must emit valid HTTP/1.1 framing and enforce size limits along the actual content-processing path.

### 4.5. What HTTP Status Should Be Returned?

Per RFC 9110, **413 Content Too Large** fits when request content exceeds capacity or policy. The server may close the connection; the client **does not necessarily receive a SOAP Fault** because the SOAP parser or dispatcher may never have run.

For oversized requests, **failing early and closing cleanly** is safer than buffering the entire body just to craft a polished SOAP Fault.

## 5. Enforcing Ingress Limits Ahead of Spring-WS

### 5.1. Nginx Reverse Proxy Example

Abbreviated example for an environment with Nginx at ingress:

```nginx
server {
    listen 443 ssl;
    server_name soap.example.test;

    # ssl_certificate / ssl_certificate_key: real TLS configuration.
    # Illustrates upload caps only; not a complete Nginx config.

    location /ws/ {
        client_max_body_size 12m;
        proxy_request_buffering on;

        proxy_pass http://soap_backend;
    }
}
```

`client_max_body_size` rejects over-limit HTTP request bodies at the reverse proxy. `proxy_request_buffering on` lets the proxy receive/buffer the request before forwarding upstream; it may use temp disk and affect latency. Tune it to your streaming needs and temp disk limits rather than **enabling it unconditionally everywhere**.

**Do not assume this Nginx snippet protects gzip decompression:** if the proxy counts only compressed bytes and the backend decompresses, post-decompression payloads can still blow budgets. Add a decoded-size limit right where decoding happens.

### 5.2. No Backend Bypass Paths

Limits work only if all untrusted clients pass through the gateway. Verify:

- The backend does not expose a separate public service port.
- Network policies/security groups block unintended direct access.
- Internal clients, job queues, and test environments have aligned policies.
- Proxy tiers do not relax limits or apply different configs to SOAP paths.
- HTTP/2, chunked HTTP/1.1, compressed content, and multipart requests are all tested.
- Health-check/metrics endpoints do not inadvertently accept unbounded request bodies.

### 5.3. HTTP Header and Timing Limits Are Also Necessary

A small-body request can still exhaust resources via huge headers, excessive header counts, slowloris uploads, or long-lived connections. Ingress/connector config should enforce:

- Maximum header count / header bytes.
- Request header/body read timeouts and idle timeouts.
- Connection limits and per-caller/tenant rate limits.
- Concurrent upload slots and queue policies.
- Temp disk quotas if the proxy buffers requests.
- Retry bounds so downstream load is not amplified.

## 6. Spring Boot Warning: `multipart/form-data` Is Not SOAP `multipart/related`

A common Spring Boot configuration:

```properties
spring.servlet.multipart.max-file-size=10MB
spring.servlet.multipart.max-request-size=12MB
```

These properties govern **Servlet multipart request handling**, typically HTML/form-data uploads via `MultipartResolver` and Servlet `Part` APIs.

Meanwhile, SOAP SwA/MTOM typically uses:

```http
Content-Type: multipart/related; type="application/xop+xml"; boundary="..."
```

and is processed by the **SOAP/MIME message factory**, not necessarily the controller form-data multipart pipeline.

**Never claim those two properties protect all SOAP MTOM/SwA traffic.** Verify whether your Servlet container, filters, and MIME message factory actually enforce limits on that exact HTTP path, part parser, and message content.

### 6.1. Two Tomcat Properties Also Commonly Misunderstood

- `server.tomcat.max-http-form-post-size` applies to parsing **HTTP form data**, not a reliable blanket cap for SOAP XML/MTOM bodies.
- `server.tomcat.max-swallow-size` controls how much request body Tomcat *swallows* on error/aborted requests, **not** a SOAP Envelope size quota.

Instead of assuming any property named `max` guards every layer, send large `text/xml`, `application/soap+xml`, and `multipart/related` SOAP requests to the real endpoint URL and verify they are blocked **before the message factory**.

### 6.2. Is a Servlet Filter Enough?

A filter can check `getContentLengthLong()` early. Yet that **does not block** chunked requests lacking `Content-Length`, spoofed headers, or content decoded elsewhere.

To bound a byte stream in a filter, you must implement a **Servlet-contract-compliant `ServletInputStream` wrapper**, handling non-blocking APIs, request lifecycles, and error semantics. Reading the whole body in a filter and letting Spring-WS read again leaves an empty stream for the SOAP parser. Because of that complexity and pre-buffering risk, prefer **enforcing byte caps at the gateway/connector ahead of the parser**, adding a thoroughly tested filter only when needed.

## 7. Critical Version Note: CVE-2026-59349

**According to Spring's official security advisory published November 19, 2026 (scope updated November 25, 2026):**

[Spring Security Advisory — CVE-2026-59349: Memory Consumption via Oversized Incoming Messages](https://spring.io/security/cve-2026-59349/)

The advisory states that `SaajSoapMessageFactory`, `AxiomSoapMessageFactory`, and `DomPoxMessageFactory` in affected versions **did not bound incoming message size by default** when parsing input. If an untrusted HTTP caller can send an oversized body without a proxy/gateway cap, the service can allocate memory proportional to the payload and hit OOM.

### 7.1. Affected Version Ranges Reported by Spring

| Spring-WS | Advisory Status | Published Fix |
| --- | --- | --- |
| 5.0.0 – 5.0.3 | Affected | **5.0.4** (OSS) or 5.0.3.1 (Enterprise support). |
| 4.1.0 – 4.1.4 | Affected | **4.1.5** (Enterprise support). |
| 4.0.0 – 4.0.19 | Affected | **4.0.20** (Enterprise support). |
| 3.1.9 and older | Affected per advisory scope | **3.1.10** (Enterprise support) for the corresponding line. |

Spring's patched releases introduce a **default 10 MB limit for incoming messages** on message factories; adjust the factory's `maxMessageSize` if legitimate SOAP messages exceed that.

### 7.2. Do Not Copy `maxMessageSize` Configuration into Spring-WS 4.1.4

**A very common mistake:** reading the advisory for patched versions and trying to call a `maxMessageSize` setter on a **4.1.4** factory. That property applies to **patched releases**; never assume it exists or functions in 4.1.4.

On affected versions:

1. Prioritize upgrading to a **patched release matching your support and compatibility policy**.
2. Until upgraded, enforce **request body limits at ingress/gateway ahead of the message factory**.
3. Never rely on `@EndpointInterceptor` or `PayloadValidatingInterceptor` running *after* parsing to prevent OOM inside the message factory.
4. Test HTTP requests lacking `Content-Length` or carrying `Content-Encoding`.
5. For JMS/Mail/XMPP transports, enforce size limits in the broker/client transport before Spring-WS parses.
6. On the client side, cap **SOAP responses** when calling external servers that could be compromised.

### 7.3. After Upgrading to a Patched Release with the 10 MB Default

If your service legitimately receives 30 MB MTOM requests, the new 10 MB default can break uploads after upgrading. Handle it properly:

- Measure the actual size of the **entire message** per the patched message factory.
- Raise `maxMessageSize` deliberately **on the patched version** and **only alongside matching upstream/temp-disk/memory quotas**.
- Never disable it or raise it to unlimited just to pass regression tests.
- Test small SOAP XML, large valid MTOM, malformed multipart, oversized requests, and gzip cases.
- Inspect memory profiles and verify exact exceptions/statuses when thresholds are exceeded.

**The CVE advisory addresses only message factory bounds.** It does not automatically bound **archive extraction, post-entity-expansion XML nodes, business-unpacked file sizes, or concurrent requests**. Defense-in-depth remains mandatory.

## 8. The SOAP Envelope Can Exceed the XSD "XML Payload"

In SOAP 1.1/1.2, a message comprises Envelope, Header, and Body. The XSD for business elements covers only a fraction of the message.

Example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <!-- WS-Security Signature, token, timestamp,
             certificates, WS-Addressing headers... -->
    </soap:Header>
    <soap:Body>
        <ord:SubmitDocumentRequest>
            <ord:documentId>DOC-2026-42</ord:documentId>
        </ord:SubmitDocumentRequest>
    </soap:Body>
</soap:Envelope>
```

`xs:maxLength` on `documentId` does not prevent a client from sending millions of characters in another SOAP Header, excessive namespace declarations, or deeply nested XML before the schema validator ever runs.

### 8.1. The XML Cost Model Is More Than Byte Count

Factors driving cost:

- **Depth:** thousands of nested elements causing stack/CPU pressure.
- **Width:** huge numbers of sibling elements and attributes.
- **Text:** a single element holding massive text.
- **Namespace declarations:** large counts causing QName overhead.
- **DTD/entity expansion:** compact XML producing a huge Infoset.
- **XPath/XSLT:** complex expressions consuming heavy CPU even on moderate XML.
- **DOM/JAXB object graphs:** per-node/per-field overhead not 1:1 with wire bytes.
- **XML Signature:** canonicalization, transforms, and references adding compute cost.

### 8.2. Do Not Substitute XSD for Resource Limits

`xs:maxLength`, `xs:maxOccurs`, and `xs:pattern` constrain values/elements **once schema validation executes**. Yet validation may run **after** the SOAP parser built the XML tree, and may not cover SOAP Headers or non-payload MIME parts.

**Protect early:** enforce ingress byte budgets, safe XML parser settings, and depth/attribute/entity caps before schema validation and authorization.

## 9. DTDs, XXE, and Entity Expansion

An XML document can make a parser open external DTDs/entities or expand internal entities far beyond input bytes. This risk class is separate from gzip/ZIP bombs.

### 9.1. Core Risks

- **External entities/DTDs:** reading local files or URLs, causing SSRF and potential data disclosure.
- **Internal entity expansion:** amplifying text, causing CPU/heap exhaustion.
- **Deep/wide XML:** excessive XML structure even without DTDs.
- **External schemas/XSLT:** compilers/validators/transformers fetching external resources if unrestricted.
- **Signature processing ambiguity:** duplicate nodes/IDs causing mismatches between security validators and application parsers.

### 9.2. Configuration Principles

Per OWASP XML Security / XXE Prevention guidance:

1. **Reject DTDs** on untrusted XML when the contract does not require them.
2. Disable external entity resolution and external DTD loading; never block only the network while leaving unbounded internal entity expansion open.
3. Restrict XInclude, external schemas/stylesheets, and URI resolvers.
4. Enable secure processing and **configure explicit processing limits** where supported by the parser.
5. **Fail closed if any mandatory security setting is rejected**, never swallowing exceptions and continuing to parse.
6. Bound **bytes, depth, attributes, and node counts** independently of entity expansion limits.
7. Apply policies to **every auxiliary parser** created in endpoints/interceptors, not just the SOAP message factory.

### 9.3. Java JAXP Has Distinct Configuration Surfaces

| API | Primary Controls |
| --- | --- |
| `DocumentBuilderFactory` (DOM) | Disallow DOCTYPE, disable XInclude, enable secure processing, block external access. |
| `SAXParserFactory` / `XMLReader` | Disallow DOCTYPE, block external entities, set parser limits. |
| `XMLInputFactory` (StAX) | `SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, rejecting external resolvers. |
| `SchemaFactory` / `Validator` | `ACCESS_EXTERNAL_DTD=""`, `ACCESS_EXTERNAL_SCHEMA=""`, trusted local resolver/catalog. |
| `TransformerFactory` (XSLT) | `ACCESS_EXTERNAL_DTD=""`, `ACCESS_EXTERNAL_STYLESHEET=""`; never run untrusted stylesheets. |
| JAXB `Unmarshaller` | Pass hardened readers or use API/security controls verified on your stack. |

**Caution:** `FEATURE_SECURE_PROCESSING` is not a magic toggle stopping all XXE/DoS. Defaults and caps vary by JDK, XML provider, and version; verify behavior with negative tests.

## 10. Java Example: Hardening a StAX Parser

When an application service must parse an auxiliary XML attachment outside the SOAP Envelope, use an application-configured parser. In Java 17+, `javax.xml.stream.*` remains the JDK API (not `jakarta.xml.stream`).

**`SecureStaxReaderFactory.java`**:

```java
package com.example.soap.security;

import java.io.InputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class SecureStaxReaderFactory {

    private SecureStaxReaderFactory() {
    }

    public static XMLStreamReader open(InputStream input)
            throws XMLStreamException {

        XMLInputFactory factory =
                XMLInputFactory.newDefaultFactory();

        // If the provider rejects these security settings,
        // treat it as a configuration error rather than ignoring.
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
                false);

        factory.setXMLResolver(
                (publicId, systemId, baseUri, namespace) -> {
                    throw new XMLStreamException(
                            "External XML resolution is forbidden");
                });

        return factory.createXMLStreamReader(input);
    }
}
```

This performs **initial XML parser hardening only**, without size/depth caps. Pass a **byte-bounded stream** and pair it with event-counting code like the next section to bound nodes and depth while reading events.

### 10.1. Streaming Parsers Save Memory but Do Not Cap CPU Alone

StAX reads sequentially without building a full DOM, yet a request with a million nodes can still consume heavy CPU time. Bound:

- Maximum depth.
- Total `START_ELEMENT` events.
- Attributes per element.
- Total text characters.
- Processing time and concurrent parses.

Also never re-read the SOAP Envelope from `ServletInputStream` inside an `@Endpoint` already parsed by Spring-WS: that easily breaks the pipeline. Place guards on the **actual ingress parser** or normalize the architecture ahead of the parser.

## 11. Java Code: Counting Depth, Nodes, and Attributes While Streaming XML

This example targets a **standalone XML attachment** or application-owned XML stream—*not* an interceptor running after SAAJ while claiming to have protected the SOAP Envelope from the start.

**`XmlEventBudget.java`**:

```java
package com.example.soap.security;

import java.io.InputStream;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamReader;

public final class XmlEventBudget {

    private static final int MAX_DEPTH = 64;
    private static final int MAX_ELEMENTS = 100_000;
    private static final int MAX_ATTRIBUTES_PER_ELEMENT = 64;
    private static final long MAX_TEXT_CHARS = 2_000_000;

    private XmlEventBudget() {
    }

    public static void inspect(InputStream boundedInput)
            throws Exception {

        XMLStreamReader reader =
                SecureStaxReaderFactory.open(boundedInput);

        int depth = 0;
        int elementCount = 0;
        long textChars = 0;

        try {
            while (reader.hasNext()) {
                int event = reader.next();

                if (event == XMLStreamConstants.START_ELEMENT) {
                    depth++;
                    elementCount++;

                    if (depth > MAX_DEPTH
                            || elementCount > MAX_ELEMENTS
                            || reader.getAttributeCount()
                                    > MAX_ATTRIBUTES_PER_ELEMENT) {
                        throw new IllegalArgumentException(
                                "XML complexity budget exceeded");
                    }
                } else if (event
                        == XMLStreamConstants.END_ELEMENT) {
                    depth--;
                } else if (event
                        == XMLStreamConstants.CHARACTERS
                        || event == XMLStreamConstants.CDATA) {

                    textChars += reader.getTextLength();

                    if (textChars > MAX_TEXT_CHARS) {
                        throw new IllegalArgumentException(
                                "XML text budget exceeded");
                    }
                } else if (event
                        == XMLStreamConstants.DTD) {
                    throw new IllegalArgumentException(
                            "DTD is prohibited");
                }
            }
        } finally {
            reader.close();
        }
    }
}
```

**Illustrative limitations:**

- `SUPPORT_DTD=false` may handle DOCTYPE differently across providers; to **strictly reject DTDs**, verify your parser/provider with negative tests.
- Accumulating `textChars` is overflow-safe here only because `MAX_TEXT_CHARS` is small; use overflow-safe checks for larger budgets.
- `reader.close()` is not guaranteed to close the underlying `InputStream`; the caller owns and closes the stream.
- In production, also bound namespace counts and comment/processing-instruction lengths if required by workload.
- When runtime XML parsing enforces policy, **never turn parse errors into successful responses**; emit structured limit errors and clean up resources.

## 12. MIME `multipart/related` and MTOM: Count the Whole Entity, Not Just the SOAP Body

In SOAP with Attachments (SwA) or MTOM/XOP, the HTTP body may be:

```http
Content-Type: multipart/related;
    boundary="MIME_42";
    type="application/xop+xml";
    start="<soap-root@example.test>";
    start-info="application/soap+xml"
```

The actual body holds the SOAP root part, MIME headers/boundaries, and attachment parts. Example:

```mime
--MIME_42
Content-ID: <soap-root@example.test>
Content-Type: application/xop+xml; type="application/soap+xml"

<env:Envelope ...>
  <env:Body>
    <d:SubmitDocumentRequest>
      <d:content>
        <xop:Include href="cid:pdf-42@example.test"/>
      </d:content>
    </d:SubmitDocumentRequest>
  </env:Body>
</env:Envelope>

--MIME_42
Content-ID: <pdf-42@example.test>
Content-Type: application/pdf
Content-Transfer-Encoding: binary

[Binary PDF bytes]
--MIME_42--
```

**This is an annotated illustration, not a wire-valid MIME byte stream** (missing real namespaces, CRLFs, and binary bytes). In MTOM, `d:content`'s logical XML type is `xs:base64Binary`; `xop:Include` optimizes wire representation.

### 12.1. Enforce at Least Five Limits

1. **Total HTTP/MIME entity bytes** — including boundaries, MIME headers, and binary parts.
2. **Part count** — many tiny parts still create metadata DoS.
3. **Per-part size** — blocks oversized individual files.
4. **Aggregate attachment bytes** — blocks many individually valid parts exceeding the combined quota.
5. **Root SOAP XML size** — bounded separately from binary attachment budgets.

Also consider **per-part header byte caps**, `Content-ID` length caps, multipart nesting restrictions, MIME parameter counts, and total temp disk bytes.

### 12.2. XSD `maxLength` Does Not Cap Binary Attachments

A SOAP Body containing:

```xml
<xop:Include href="cid:pdf-42@example.test"
             xmlns:xop="http://www.w3.org/2004/08/xop/include"/>
```

is tiny, yet the `pdf-42@example.test` part can be hundreds of MB. XSD validation on JAXB `byte[]` or metadata strings may run **after** the MIME parser already buffered the huge part.

Place limits ahead of MIME parsing and on the live attachment stream. `@PayloadRoot` only dispatches by QName; it is not a size guard.

### 12.3. MIME Headers Are Untrusted Input

- `Content-Type: application/pdf` can be spoofed.
- `Content-ID` can be duplicated, overly long, or percent-encoded.
- `filename` can contain traversal paths.
- Multipart boundaries can be malformed or nested deeply.
- An attachment can be a ZIP bomb even if labeled `application/octet-stream`.

Never dereference external URLs just because a MIME part is missing; `cid:` refers to **a part inside the message**, not a network resource.

## 13. HTTP `Content-Encoding`: Decompression Layer Outside SOAP

Consider a request:

```http
POST /ws/documents HTTP/1.1
Host: api.example.test
Content-Type: multipart/related; boundary="MIME_42"; type="application/xop+xml"
Content-Encoding: gzip
Content-Length: 1258291
```

Here `Content-Length` measures the **encoded HTTP content**, yet with `Content-Encoding: gzip` the receiver must decode the representation to obtain the MIME package. `Content-Encoding` differs from `Transfer-Encoding: chunked` and from per-part MIME `Content-Transfer-Encoding`.

### 13.1. Upstream Size Limits May Measure Compressed Bytes

Suppose:

```text
HTTP content after gzip = 1 MiB
After Content-Encoding decode = 18 MiB
SOAP root XML = 1 MiB
Total attachments = 16 MiB
After application unpacks ZIP attachment = 200 MiB
```

A gateway enforcing only `"request body < 12 MiB"` on compressed HTTP bytes still forwards this request to the backend; the application must enforce **decoded-size** and **archive extraction** budgets.

**Never open a `GZIPInputStream` inside an endpoint if the Servlet/gateway already decoded `Content-Encoding`**: that causes double-decompression or parse failures. Clarify **which component owns receiving and decoding `Content-Encoding`**.

### 13.2. Simple Policy When Compressed SOAP Is Unneeded

For many SOAP services, the safest choice is **rejecting HTTP requests with `Content-Encoding` other than `identity`** unless explicitly required by contract. Never silently accept gzip/deflate without post-decompression size caps, hardened decoders, and compatibility tests.

If compression is required, explicitly define:

- Supported algorithms.
- Which layer owns decoding.
- Maximum compressed bytes.
- Maximum decoded bytes.
- Policy-defined maximum expansion ratio.
- Timeout and CPU budgets.
- Failure behavior on corrupt gzip streams, bad CRCs, truncated data, or nested gzip.

### 13.3. Expansion Ratios Do Not Replace Absolute Caps

Compression ratio:

```text
ratio = decodedBytes / max(1, compressedBytes)
```

If the ratio cap is 30 but a 100 MiB input has ratio 1, output is still 100 MiB. Therefore, **enforce absolute post-decompression byte caps while streaming**; treat ratios only as a secondary guard.

Conversely, very small legitimate compressed files can exhibit high ratios; tune ratio limits to real workloads with tests to avoid false positives. Never assume every request with `ratio > 10` is an attack.

## 14. Java: Bounding Bytes When Reading or Copying Streams

The utility below is **pure Java**, for places where you **directly own the `InputStream`**—such as reading attachments or ZIPs after MIME parsing or an application-managed HTTP decoder. It **does not protect Spring-WS's message factory if the factory already buffered the body before calling the utility**.

**`BoundedStreamCopy.java`**:

```java
package com.example.soap.security;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class BoundedStreamCopy {

    private BoundedStreamCopy() {
    }

    public static long copyAtMost(
            InputStream input,
            OutputStream output,
            long maxBytes) throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException(
                    "maxBytes must be non-negative");
        }

        byte[] buffer = new byte[64 * 1024];
        long total = 0;

        int n;
        while ((n = input.read(buffer)) != -1) {
            if (n == 0) {
                continue;
            }

            if (n > maxBytes - total) {
                throw new IOException(
                        "RESOURCE_LIMIT_EXCEEDED");
            }

            output.write(buffer, 0, n);
            total += n;
        }

        return total;
    }
}
```

### 14.1. Why Check Before Calling `write`?

Writing a chunk before checking lets files or quarantine storage grow past the budget. Checking `n > maxBytes - total` prevents integer overflow and **aborts before writing an over-limit chunk**.

Even so, bytes written by earlier iterations remain in the temporary file. Callers must clean up/roll back on exception and **never commit a partial file** as a valid document.

### 14.2. Why Not Use `readAllBytes()`?

`readAllBytes()` can allocate an enormous array before code ever sees the size; using it on untrusted input risks OOM. Bounded streaming copy caps output at this layer; pair it with early ingestion caps, timeouts, and quotas for resilience.

### 14.3. Bounding a Single Stream Is Not Enough

This helper tracks `maxBytes` for **one input stream**. With 100 attachments, you still need an external **shared aggregate budget** and part-count limit. When input is gzip-compressed, you also need a **decoded output budget** post-decompression.

These limits also perform no file-type/malware scanning, authentication, or WS-Security; they only stop one class of resource exhaustion.
## 15. Java: Bounding Both Gzip Input and Decompressed Output

When an application directly manages a `gzip` stream (e.g., unpacking an attachment into quarantine), enforce two limits:

- `maxEncodedBytes`: compressed gzip bytes the decoder may consume.
- `maxDecodedBytes`: uncompressed bytes the decoder may emit.

Beyond those two **absolute** caps, you can check `maxExpansionRatio` to flag extreme compression anomalies. Ratios must never replace the decoded-size cap.

### 15.1. Wrapping the Compressed Stream with a Bounded Counter

**`LimitedCountingInputStream.java`**:

```java
package com.example.soap.security;

import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

public final class LimitedCountingInputStream
        extends FilterInputStream {

    private final long limit;
    private long bytesRead;

    public LimitedCountingInputStream(InputStream delegate, long limit) {
        super(delegate);
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be >= 0");
        }
        this.limit = limit;
    }

    public long bytesRead() {
        return bytesRead;
    }

    @Override
    public int read() throws IOException {
        int value = super.read();
        if (value == -1) {
            return -1;
        }
        if (bytesRead >= limit) {
            throw new IOException("ENCODED_SIZE_LIMIT_EXCEEDED");
        }
        bytesRead++;
        return value;
    }

    @Override
    public int read(byte[] bytes, int offset, int length)
            throws IOException {

        Objects.requireNonNull(bytes);
        Objects.checkFromIndexSize(offset, length, bytes.length);

        if (length == 0) {
            return 0;
        }

        // Read at most remaining allowed bytes + 1,
        // so over-limit streams fail instead of faking EOF.
        long remaining = limit - bytesRead;
        int requested = remaining >= length
                ? length
                : (int) (remaining + 1);

        int count = in.read(bytes, offset, requested);

        if (count == -1) {
            return -1;
        }
        if (count > remaining) {
            throw new IOException("ENCODED_SIZE_LIMIT_EXCEEDED");
        }
        bytesRead += count;
        return count;
    }
}
```

**Warning when using this utility:** this educational example targets **blocking** streams only; `FilterInputStream` is not a `ServletInputStream` and cannot drop directly into async servlet wrappers. It uses `Objects.checkFromIndexSize` (Java 9+) for bounds checks, yet should not be treated as a battle-tested library under arbitrary I/O edge cases.

Also, reading one extra byte to detect overflow consumes that offending byte before throwing. For untrusted streams that is standard and still guarantees **no over-budget bytes reach the downstream decoder**. If protocol rules forbid reading the extra byte, design protocol-level framing instead.

### 15.2. Decompress to a Temp File, Not an In-Heap Buffer

**`SafeGzipDecoder.java`**:

```java
package com.example.soap.security;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.zip.GZIPInputStream;

public final class SafeGzipDecoder {

    private SafeGzipDecoder() {
    }

    public static Path decompressToQuarantine(
            InputStream compressedSource,
            Path quarantineDir,
            long maxEncodedBytes,
            long maxDecodedBytes,
            long maxRatio) throws IOException {

        if (maxEncodedBytes <= 0
                || maxDecodedBytes < 0
                || maxRatio <= 0
                || maxEncodedBytes > Long.MAX_VALUE / maxRatio) {
            throw new IllegalArgumentException(
                    "Invalid gzip resource budget");
        }

        // Directory must be server-managed, never caller-chosen.
        Path temp = Files.createTempFile(
                quarantineDir, "soap-gzip-", ".part");

        try {
            try (LimitedCountingInputStream boundedEncoded =
                         new LimitedCountingInputStream(
                                 compressedSource, maxEncodedBytes);
                 GZIPInputStream decoded =
                         new GZIPInputStream(boundedEncoded);
                 OutputStream file = Files.newOutputStream(
                         temp, StandardOpenOption.WRITE)) {

                long decodedBytes = BoundedStreamCopy.copyAtMost(
                        decoded, file, maxDecodedBytes);

                long encodedBytes = boundedEncoded.bytesRead();
                if (encodedBytes == 0
                        || decodedBytes > encodedBytes * maxRatio) {
                    throw new IOException(
                            "GZIP_EXPANSION_RATIO_EXCEEDED");
                }
            }

            return temp; // Only a quarantined file, not yet validated.
        } catch (IOException | RuntimeException problem) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                problem.addSuppressed(cleanupFailure);
            }
            throw problem;
        }
    }
}
```

This is a **sample for an application-managed file decompression step**. Callers must enforce permissions on `quarantineDir`, temp disk quotas, malware scanning/hashing, expiry cleanup, and atomic promotion after validation.

### 15.3. Limitations of This Example

- Reading gzip still burns CPU; add request/extraction timeouts and concurrency limits.
- `maxDecodedBytes` is checked **during copying**, avoiding allocating a 100 MiB buffer just to measure size.
- The ratio is checked after decoding finishes, whereas **absolute caps** protect during streaming. Thus ratio checks cannot save a request if absolute caps are omitted.
- `GZIPInputStream` must reach the end to verify checksums/trailers where checked by the implementation; never treat partial output as valid.
- If a client sends **multiple gzip files**, individually valid files can still exceed an **aggregate quota**; maintain a shared outer budget.
- Never apply this decoder to the entire SOAP request if the gateway already decoded `Content-Encoding`; assign **a single layer** to own decoding.
- For nested gzip or multi-layer archives, never reset aggregate budgets or nesting depth when opening inner files.

## 16. ZIP Bombs and Compressed Attachment Structures

SOAP MTOM can carry a 3 MiB ZIP containing tens of thousands of entries or hundreds of MB unpacked. A server checking only `Attachment.getSize()` before processing the ZIP **misses** post-extraction cost.

### 16.1. Minimum Limits When Reading ZIPs

| Limit | What It Catches | Why Needed |
| --- | --- | --- |
| Encoded ZIP bytes | Archive upload past quota | Rejects oversized archives at ingress/attachment reader. |
| Number of entries | ZIP with too many files | Caps CPU, file descriptors, and metadata overhead. |
| Per-entry uncompressed bytes | Single entry expanding huge | Stops single-file extraction bombs. |
| Aggregate uncompressed bytes | Many small entries summing huge | Stops "many files" ZIP bombs. |
| Nesting depth | ZIP inside ZIP inside ZIP | Stops recursive multi-layer amplification. |
| Extraction time | Decoder spinning too long | Stops CPU exhaustion. |
| Path/filename policy | `../`, absolute paths, symlinks, reserved names | Prevents path traversal and arbitrary overwrites. |
| Temp storage quota | Temp files filling disk | Prevents disk exhaustion even with spare heap. |

### 16.2. Java Example: **Read and Count Only**, Without Extracting to Filesystem

**`ZipBudgetInspector.java`**:

```java
package com.example.soap.security;

import java.io.IOException;
import java.io.InputStream;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public final class ZipBudgetInspector {

    private static final int MAX_ENTRIES = 100;
    private static final long MAX_ENTRY_BYTES = 8L * 1024 * 1024;
    private static final long MAX_TOTAL_BYTES = 32L * 1024 * 1024;

    private ZipBudgetInspector() {
    }

    public static void inspect(InputStream boundedArchive)
            throws IOException {

        byte[] buffer = new byte[64 * 1024];
        int entries = 0;
        long total = 0;

        try (ZipInputStream zip =
                     new ZipInputStream(boundedArchive)) {

            ZipEntry entry;
            while ((entry = zip.getNextEntry()) != null) {
                entries++;
                if (entries > MAX_ENTRIES) {
                    throw new IOException(
                            "ARCHIVE_ENTRY_LIMIT_EXCEEDED");
                }

                String name = entry.getName().replace('\\', '/');
                if (name.startsWith("/")
                        || name.matches("^[A-Za-z]:.*")
                        || name.equals("..")
                        || name.startsWith("../")
                        || name.contains("/../")) {
                    throw new IOException(
                            "UNSAFE_ARCHIVE_ENTRY_PATH");
                }

                long entryBytes = 0;
                int n;

                while ((n = zip.read(buffer)) != -1) {
                    if (n == 0) {
                        continue;
                    }
                    if (n > MAX_ENTRY_BYTES - entryBytes
                            || n > MAX_TOTAL_BYTES - total) {
                        throw new IOException(
                                "ARCHIVE_DECODED_LIMIT_EXCEEDED");
                    }
                    entryBytes += n;
                    total += n;
                }

                zip.closeEntry();
            }
        }
    }
}
```

**Scope:** this class creates no files, so it cannot cause path traversal via file writes itself. If the application actually **extracts** entries, also guard against symlinks/hardlinks, normalize paths, enforce extension allowlists, handle races, and move atomically into safe storage. `ZipEntry.getSize()` metadata can be missing or forged; this code counts **actual decompressed bytes** rather than trusting size headers.

### 16.3. Watch Out for Nested Archives

The snippet above inspects **one ZIP level**. If an inner entry is itself a ZIP/GZIP, deeper extraction must share **one aggregate budget** (aggregate bytes), maximum depth, and timeout. Never call `inspect` again with counters reset to 0 and assume safety.

Office OOXML files (DOCX/XLSX/PPTX) are also ZIP archives. Office libraries may offer zip-entry inflation ratio caps or temp-file policies; configure your exact API/version while keeping **per-request budgets** at the application boundary.

## 17. Multipart Limits Must Apply Before or Inside the MIME Parser

In Spring-WS, SwA/MTOM multipart payloads are typically handled by a SOAP/MIME message factory such as SAAJ. If the entire HTTP entity is already buffered and parsed into an object graph before `@Endpoint` runs, endpoint code checking `if (attachment.getSize() > limit)` is **too late to protect initial parsing**.

### 17.1. Three Complementary Limit Layers

```text
Gateway/connector
   └─ total HTTP request bytes + timeout + concurrency
        └─ MIME parser / message factory
             ├─ total message bytes
             ├─ part-count + header-count + boundary constraints
             ├─ SOAP root XML size
             └─ attachment bytes + total attachment sum
                  └─ application stream scanner
                       ├─ per-file actual bytes
                       ├─ extracted bytes / entry count / nesting
                       └─ malware validation and storage quota
```

Not every message factory exposes **all** these knobs. Where a limit cannot be configured inside the parser, enforce protection at the preceding layer, cap concurrent clients, and consider upgrading libraries or redesigning ingestion.

### 17.2. Small MIME Root, Huge Attachment

Suppose the SOAP Envelope is just 4 KiB:

```xml
<doc:SubmitBinaryRequest
    xmlns:doc="urn:example:documents:v1"
    xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <doc:content>
    <xop:Include href="cid:pdf-42@example.test"/>
  </doc:content>
</doc:SubmitBinaryRequest>
```

Yet MIME part `pdf-42@example.test` is 100 MiB. A DOM XML node-count limit will miss it; you need a **total request/part bytes quota**. Conversely, a giant SOAP XML with zero attachments can still trigger OOM—you need both.

### 17.3. `Content-ID` Does Not Make a File Trustworthy

`Content-ID` merely links a part to a reference. It does not prove:

- Binary bytes belong to the authenticated customer.
- The file extension or MIME type is genuine.
- The attachment was not swapped after the SOAP Body was signed.
- The caller is authorized to upload documents to the tenant.
- The file is safe to parse, scan, or extract.

Enforce authentication/authorization, content verification, and integrity checks per contract.

## 18. WS-Security and Size: Defend Before Expensive Crypto Operations

A SOAP request with a valid WS-Security signature can still be huge. Before the security layer finishes verifying, the parser has already read part of the XML, created nodes, and run canonicalization. Without size bounds, signatures or certificates cannot save heap memory.

### 18.1. General Rules

1. **Bound bytes** before expensive SOAP parsing and signature verification.
2. Cap XML complexity and the number of WS-Security header blocks.
3. Configure WS-Security tokens, signatures, and encryption per a maintained security profile.
4. Never verify a signature on part of the SOAP Body and assume attachments have integrity.
5. Bound data **after decryption/decompression**, since plaintext can be larger than ciphertext/compressed bytes.
6. Check replay, timestamps, nonces, and principals per security policy; **never** use message size as authentication evidence.
7. Prevent security-oracle leakage through verbose Faults, errors, or logs.

### 18.2. Signing the SOAP Body Does Not Automatically Sign Attachment Bytes

If the signed Body contains only `cid:pdf-42@example.test`, the signature protects the reference string, not the PDF bytes. When the contract requires end-to-end binary integrity, enforce an **attachment signature policy** or a signed hash verified against actual bytes per your WS-Security profile.

### 18.3. Never Authorize Only After Storing the File

Safer flow:

```text
request body limits
  → safe SOAP/MIME parsing
  → WS-Security validation / authenticated principal
  → authorization operation + tenant + resource
  → attachment byte scan/extraction within budgets
  → quarantine and storage commit
  → SOAP response / Fault
```

Exact ordering among MIME parsing, security, and application logic varies by stack; what is mandatory is **never committing or exposing resources before all required checks pass**.

### 18.4. Why TLS/mTLS Is Still Necessary

TLS/mTLS protects the channel and authenticates the peer at the TLS hop, yet imposes no heap/CPU limits after TLS termination. An authenticated partner can **still send malformed payloads by accident** or become an attack vector if compromised.

## 19. SOAP Clients Also Need Response Size Limits

This lesson does not apply only to SOAP servers. `WebServiceTemplate` may call a partner service that returns an oversized or malicious response.

### 19.1. Risks to the Client

- A compromised server returns a massive SOAP Envelope.
- A `Content-Encoding: gzip` response looks tiny on the wire yet expands past client budgets.
- A SOAP Fault carries an absurdly long reason/detail.
- An MTOM response includes more attachments than permitted by contract.
- Unwanted HTTP redirects lead to another endpoint.
- Automatic retries multiply network and memory costs.

**Cap response size before the client message factory receives/parses the response**, or use a patched factory with proper bounds; never rely solely on checking `GetOrderResponse` after `marshalSendAndReceive(...)` already unmarshalled everything.

### 19.2. `WebServiceTemplate` Is Not a Size Firewall

`WebServiceTemplate` orchestrates SOAP send/receive, JAXB, and Faults, but does not guarantee every HTTP sender enforces bounded response/decoded sizes. Audit policies across:

- The HTTP client / message sender.
- Transport-layer response interception.
- The Spring-WS message factory in your version.
- Any gateway/egress proxy.
- Compression decoders.
- XML parsers and MTOM attachment consumers.

On Spring-WS 4.1.4, do not assume limits from patched releases exist. On 5.0.4/enterprise-fixed releases, verify `maxMessageSize` and valid response sizes per that release's docs.

### 19.3. Timeouts Are Not Size Limits

Connect timeouts, read timeouts, and overall deadlines stop sockets from hanging indefinitely, yet a server can stream 1 GiB very quickly before timeout. Therefore **timeouts, byte quotas, concurrency limits, and parser budgets** must work together.

## 20. System-Wide Memory and Concurrency Limits

Setting `maxBodySize=12MiB` while allowing 2,000 concurrent uploads lacks an overall capacity budget.

### 20.1. Calculate Capacity by Layer

Account for:

- How much request data the proxy buffers in RAM/disk.
- Whether the SOAP parser builds a full DOM or streams.
- Whether WS-Security allocates copies or canonicalization buffers.
- Whether JAXB materializes `byte[]` or `DataHandler`.
- Whether the MIME implementation spools attachments to disk or holds them in RAM.
- Whether ZIP/Office/PDF decoders build object graphs or temp files.
- Whether responses buffer in memory before sending.
- Maximum concurrent requests and queued tasks.

### 20.2. Use Queues, Semaphores, and Capacity Caps

Operational protections can include:

- Total concurrency caps and dedicated upload slot caps.
- Per-tenant quotas and rate limits.
- Bounded queues and overload shedding (HTTP 429/503 per policy).
- Maximum temp disk size and scheduled cleanup jobs.
- Backpressure when storage or scanners slow down.
- Per-request deadlines; never run unbounded extractions.
- Heap alerting, GC monitoring, and memory-pressure thresholds.

**Never build a global `ThreadLocal`/Map retaining full SOAP attachments** as a per-request cache. Sensitive data and memory can leak across requests.

## 21. Error Responses: 413, SOAP Fault, or Security Error?

Size limits trip at different layers, so responses differ.

| Detection Point | Possible Response | SOAP Fault Present? |
| --- | --- | --- |
| Gateway/HTTP connector before SOAP parse | HTTP **413 Content Too Large**, may close connection. | Not by default. |
| TLS/mTLS handshake | TLS/network error. | No SOAP Envelope. |
| Message factory blocks oversized SOAP | Transport/SOAP parse error per implementation. | Not guaranteed. |
| XML parser rejects DTD/entity/depth | Parser/protocol exception. | Only if framework later constructs an appropriate Fault. |
| MIME parser rejects boundary/part count | MIME/protocol failure. | Not guaranteed. |
| Endpoint reads attachment and exceeds quota | Domain/application validation exception. | May map to typed SOAP Fault if dispatcher/resolver runs. |
| Invalid WS-Security | Security fault/rejection per security profile. | Stack-dependent; do not map to business size error. |
| SOAP client receives oversized response | Client transport/message parse exception. | Not necessarily a SOAP Fault to decode. |

### 21.1. Never Catch Errors and Return SOAP 200

Never write:

```java
catch (Exception ignored) {
    return new UploadDocumentResponse(true);
}
```

That hides limit violations, corrupts business state, triggers client retries or duplicate saves, and breaks audit trails.

If a request is rejected after partially writing a file to quarantine, **roll back/clean up** before returning an error. If side effects already committed, handle uncertainty via idempotency/reconciliation; a SOAP Fault does not undo committed transactions.

### 21.2. Watch Public Error Details

Fault reasons should stay stable like `Attachment exceeds allowed size` or `Invalid document` per contract. Never return:

- Temp file paths or mount names.
- Stack traces, SQL hosts, tokens, or private keys.
- Antivirus engine names or unnecessary internal rule details.
- Lists of other tenants' resources.
- Full XML payloads or corrupt ZIP bytes.

Server logs may record the tripped limit type and correlation ID while enforcing minimization, masking, and retention.

## 22. Observability: Measure Every Threshold, Not Just HTTP Status

To verify defense-in-depth works, emit metrics per layer.

### 22.1. Minimal Log Fields

```text
requestId=3ed3...
operation=SubmitDocument
route=/ws/documents
boundary=gateway
result=REJECTED
limitKind=HTTP_BODY_BYTES
observedBytes=12582913
configuredLimitBytes=12582912
httpStatus=413
```

Another example:

```text
requestId=3ed3...
boundary=attachment_decoder
result=REJECTED
limitKind=EXTRACTED_BYTES
contentType=application/zip
attachmentOrdinal=2
configuredLimitBytes=33554432
```

This is an **illustrative format**. Never log raw attachments, WS-Security headers, authentication tokens, full filenames, or unnecessary tenant/user IDs.

### 22.2. Useful Metrics

| Metric | Purpose |
| --- | --- |
| `soap_http_body_rejected_total` | Requests blocked early at HTTP/gateway. |
| `soap_mime_part_limit_rejected_total` | Messages with too many parts or oversized parts. |
| `soap_xml_complexity_rejected_total` | Depth/node/entity/text budget violations. |
| `soap_decode_limit_rejected_total` | Gzip/ZIP/extracted data exceeding quotas. |
| `soap_message_factory_rejected_total` | Message factory rejecting oversized messages where supported. |
| `soap_inflight_requests` | Concurrency visibility. |
| `soap_temp_disk_bytes` | Spool/quarantine disk pressure detection. |
| `soap_request_duration_seconds` | Timeout and CPU-under-load analysis. |

Keep metric labels **low-cardinality** (normalized operation, limit kind, result). Never use raw `Content-ID`, filename, exception message, or request UUID as labels.

## 23. Unit Testing Byte Limits with JUnit 5

Test `BoundedStreamCopy` independently without needing a SOAP server.

**`BoundedStreamCopyTest.java`**:

```java
package com.example.soap.security;

import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;

class BoundedStreamCopyTest {

    @Test
    void acceptsExactlyAtLimit() throws Exception {
        byte[] payload = "hello"
                .getBytes(StandardCharsets.UTF_8);

        ByteArrayOutputStream output = new ByteArrayOutputStream();

        long copied = BoundedStreamCopy.copyAtMost(
                new ByteArrayInputStream(payload),
                output,
                payload.length);

        assertEquals(payload.length, copied);
        assertArrayEquals(payload, output.toByteArray());
    }

    @Test
    void rejectsOneByteOverLimit() {
        byte[] payload = "abcdef"
                .getBytes(StandardCharsets.UTF_8);

        ByteArrayOutputStream output = new ByteArrayOutputStream();

        assertThrows(IOException.class, () ->
                BoundedStreamCopy.copyAtMost(
                        new ByteArrayInputStream(payload),
                        output, 5));

        // Output must never be committed when copy fails.
        // This example uses an in-memory buffer solely for testing.
    }

    @Test
    void rejectsNegativeLimit() {
        assertThrows(IllegalArgumentException.class, () ->
                BoundedStreamCopy.copyAtMost(
                        new ByteArrayInputStream(new byte[0]),
                        new ByteArrayOutputStream(),
                        -1));
    }
}
```

### 23.1. Boundary Value Testing

For a limit `L`, test:

- `L - 1` bytes: accepted.
- `L` bytes: accepted.
- `L + 1` bytes: rejected.
- Empty stream and zero limit.
- Streams returning 1 byte or small chunks at a time.
- Mid-stream I/O exceptions and temp-file cleanup.
- Concurrent threads sharing the utility with zero shared mutable request state.

**Never use this test to conclude the gateway bounds raw requests.** This only unit-tests code where the application already owns the stream.

### 23.2. Testing Gzip: Post-Decompression Threshold

Use **small, finite** test datasets; no gigabyte ZIP bombs needed.

```java
@Test
void rejectsExpandedGzipOverBudget() throws Exception {
    byte[] plain = new byte[64 * 1024];
    java.util.Arrays.fill(plain, (byte) 'A');

    ByteArrayOutputStream encoded = new ByteArrayOutputStream();
    try (java.util.zip.GZIPOutputStream gzip =
                 new java.util.zip.GZIPOutputStream(encoded)) {
        gzip.write(plain);
    }

    // Even though encoded bytes are tiny, decoded budget is only 4 KiB.
    Path dir = Files.createTempDirectory("gzip-limits-test-");
    try {
        assertThrows(IOException.class, () ->
                SafeGzipDecoder.decompressToQuarantine(
                        new ByteArrayInputStream(encoded.toByteArray()),
                        dir,
                        1L * 1024 * 1024,
                        4L * 1024,
                        100));
    } finally {
        try (var files = Files.list(dir)) {
            assertEquals(0L, files.count());
        }
        Files.delete(dir);
    }
}
```

This is an **additional method** for the previous test class; add imports `java.nio.file.Path`, `java.nio.file.Files`, and `java.io.ByteArrayOutputStream`. It proves **the output budget aborts before writing a complete file**, though it does not yet test the SOAP service's HTTP `Content-Encoding` path.

## 24. Integration Testing Over Real HTTP/SOAP

`MockWebServiceClient` and `MockWebServiceServer` are useful for QNames, XSDs, JAXB, SOAP Faults, and message callbacks. Yet they **do not verify** ingress body limits, HTTP chunking, MIME wire boundaries, compression proxies, or mTLS.

### 24.1. Scenarios Requiring a Local / Authorized Test Server

1. Small valid SOAP 1.1 HTTP request → operation runs and returns WSDL-compliant response.
2. Payload **exactly at limit** → accepted when contract allows.
3. Payload one byte over limit → HTTP 413 or exception at configured guard.
4. Chunked request lacking `Content-Length` → still blocked once bytes exceed limit.
5. SOAP 1.2 `application/soap+xml` → limits enforce identically to SOAP 1.1.
6. Small `Content-Encoding: gzip` whose decoded body exceeds limit → rejected at decoder boundary.
7. `multipart/related` with MTOM attachment exceeding per-part/total cap → rejected before business side effects.
8. Many tiny attachments exceeding `N_parts` → rejected by part count.
9. Deep XML or untrusted DTD/entity payload → rejected by parser/security without OOM.
10. ZIP exceeding entry count or total extracted bytes → quarantined and cleaned up.
11. Valid WS-Security signature yet oversized file → size guard still rejects.
12. Invalid signature yet valid size → security policy rejects.
13. Downstream service returning oversized compressed SOAP response → client bounds response.
14. 10–20 concurrent requests near threshold → heap/temp disk/latency stay within capacity.
15. Gateway → backend enforce aligned policies with zero bypass paths.

**Note:** exact HTTP statuses can vary depending on whether rejection happens before or after the SOAP parser. Tests must verify **the expected boundary** and that endpoints/application services **cause zero side effects**, rather than checking a single status code alone.

### 24.2. Cases Where No SOAP Fault Exists

If the gateway returns 413 before the request reaches `MessageDispatcherServlet`, the client receives an HTTP response containing no SOAP Envelope. A Spring-WS SOAP client must distinguish:

```text
HTTP 413 / network termination
  != contract SOAP Fault
  != SOAP validation exception
  != UploadDocument business error
```

Do not write a mock test expecting a typed SOAP Fault for errors blocked **ahead of** the SOAP message factory.

### 24.3. Testing Wire-Level Multipart

Verify HTTP `Content-Type`, `boundary`, `start`, root `Content-ID`, MIME part counts, per-part headers, and bytes. Use a proper MIME parser; never `String.split("--boundary")` on binary data. When outer `Content-Encoding` is gzip, confirm decoding occurs **before** the MIME parser per policy and both limit layers work.

## 25. Security and Regression Test Matrix

| ID | Input / Condition | Expected Outcome |
| --- | --- | --- |
| T01 | Small SOAP Body, no attachments | Valid response per XSD/WSDL. |
| T02 | SOAP request `L_http + 1` bytes with `Content-Length` | Rejected early, never parsed or stored. |
| T03 | Chunked SOAP request exceeding body quota | Rejected even without `Content-Length`. |
| T04 | Large HTTP/2 request downgraded to H1 | Gateway enforces limit with valid framing. |
| T05 | Compressed 1 MiB, decoded 18 MiB > `L_decoded` | Rejected at decoded-size boundary. |
| T06 | Truncated gzip missing trailer or invalid CRC | Rejected, temp file cleaned up. |
| T07 | 5 KiB MIME root, 20 MiB attachment > per-part limit | Whole request rejected, nothing saved. |
| T08 | 20 small MIME parts | Blocked by part-count limit. |
| T09 | Malformed `multipart/related` boundary | Safely rejected by MIME parser. |
| T10 | `xop:Include` pointing to missing `Content-ID` | Rejected, never dereferences URL. |
| T11 | Two MIME parts sharing the same `Content-ID` | Ambiguity rejected per profile. |
| T12 | SOAP XML with DTD/external entity | Rejected by XML security layer; zero file/network fetches. |
| T13 | SOAP XML depth 65 against policy depth 64 | Blocked by complexity guard before business logic. |
| T14 | SOAP XML with excessive attributes/nodes | Blocked by budget without OOM. |
| T15 | 2 MiB archive unpacking to 40 MiB > 32 MiB | Extraction aborted and cleaned up. |
| T16 | Archive with 101 entries (limit 100) | Blocked by entry-count budget. |
| T17 | Archive entry with `../secret` | Never written outside quarantine; safe error returned. |
| T18 | `Content-Type` claims PDF, bytes are ZIP | Rejected or handled strictly per file-type policy. |
| T19 | Valid WS-Security signature, size over limit | Still rejected by size guard; zero business side effects. |
| T20 | Invalid WS-Security signature, size under limit | Rejected by security layer. |
| T21 | SOAP client receives huge Fault XML | Response size guard stops it without OOM. |
| T22 | SOAP request missing authenticated principal | Never writes files even if size is valid. |
| T23 | Request writes temp file then hits `IOException` | Temp file cleaned up, nothing committed. |
| T24 | Retry `SubmitDocument` after timeout | Idempotency policy prevents duplicate side effects. |
| T25 | Spring-WS 4.1.4 behind ingress gateway | Upstream body limit protects ahead of message factory. |
| T26 | Patched Spring-WS, message > default 10 MB | Factory rejects or `maxMessageSize` tuned deliberately. |
| T27 | Multipart payload sent via gateway-bypass route | Blocked by network policy/connector or unreachable. |
| T28 | 8 concurrent uploads near threshold | Concurrency/temp-disk budgets keep system stable. |

**Scope note:** these test cases are specifications, **not executed test results** in this lesson. Negative tests on HTTP framing/XML should run in sandboxes or controlled environments; never send DoS-like payloads to partners or production.

## 26. Diagnosing Failures by Exceeded Boundary

| Symptom | Suspected Boundary | Investigation Direction |
| --- | --- | --- |
| HTTP 413 before app logs operation | Gateway/connector body limit. | Request size, route, proxy logs; do not expect a SOAP Fault. |
| SOAP parser OOM on large XML | Message factory missing limit or limit too high. | Check Spring-WS version/CVE, ingress size cap, heap profile. |
| 1 MiB request causes backend OOM | Gzip/entity expansion/archive bomb or concurrency. | Compare encoded/decoded/extracted budgets and parser settings. |
| Chunked over-limit request slips through | Checked only `Content-Length`. | Count actual bytes read and test chunked requests. |
| 100 MiB MTOM passes despite 4 KiB SOAP Body | Bounded only XML root/XSD facets. | Add total multipart/per-part limits before MIME buffering. |
| Spring Boot multipart props have no effect | SOAP `multipart/related` skips form-data multipart parser. | Inspect actual Servlet/SAAJ MIME path and ingress. |
| After Spring-WS upgrade, uploads > 10 MB fail | Patched message factory enforces new default bound. | Adjust `maxMessageSize` alongside upstream/temp quotas. |
| XML parse fails immediately on DOCTYPE | DTD policy rejecting. | Expected behavior for untrusted XML. |
| ZIP scan hangs CPU | Missing extracted bytes/entries/nesting/time limits. | Enforce bounded streams, deadlines, entry counts. |
| Temp disk fills despite 8 MiB attachment cap | Many parts/concurrency or orphaned temp files. | Aggregate budget + cleanup + temp disk quotas. |
| Signed XML Body valid yet file tampered | Attachment bytes never integrity-checked. | Enforce attachment signatures or signed hash verification. |
| SOAP client OOMs on response | Client-side response factory/sender unbounded. | Enforce size guards before unmarshalling; check version/upgrade. |
| `MockWebServiceClient` passes, HTTP runtime fails | Mock skips gateway/wire transport parser. | Run HTTP/HTTPS/multipart/`Content-Encoding` integration tests. |
| HTTP 502 after upstream aborts | Proxy/connector handling oversized body or connection reset. | Check logs on both hops, framing, retries/idempotency. |
| File saved even though upload was rejected | Side effects ran before validation/commit. | Enforce quarantine, authorization, transaction boundaries. |

### 26.1. Systematic Investigation Flow

```text
1. Where did the request enter? HTTP / JMS / scheduled / downstream client?
2. Is there a gateway/body limit ahead of the message factory?
3. What HTTP framing is used: Content-Length / chunked / HTTP/2?
4. Where is Content-Encoding decoded, if anywhere?
5. Are MIME root, part count, per-part size, and total size checked?
6. Does the SOAP parser enforce byte, depth, DTD, and entity expansion caps?
7. Do WS-Security and JAXB add significant memory/CPU overhead?
8. Are file attachments unpacked/scanned within budgets?
9. Did any side effect occur before the error was detected?
10. What HTTP 413 / SOAP Fault / transport exception reached the client?
11. Did concurrency, memory, temp disk, or latency metrics spike?
12. Is there a regression test covering that exact stack/version boundary?
```

## 27. Anti-Patterns to Avoid

### 27.1. "Content-Length <= 10 MB Means It's Definitely Safe"

False: chunked bodies may lack CL, gzip expands on decode, and MIME/ZIP/XML parsing can amplify size. Nor does CL measure Java object graphs.

### 27.2. "XSD `maxLength` Blocks Oversized SOAP Requests"

XSD enforces facets only on defined XML values/structure **once schema validation runs**. HTTP, MIME, WS-Security Headers, and pre-validation parsing need independent caps.

### 27.3. "`spring.servlet.multipart.max-request-size` Protects MTOM"

Do not assume that. SOAP `multipart/related` follows a different parser path than form-data uploads. Test the real endpoint and bound ahead of the SOAP message factory.

### 27.4. "Using `PayloadValidatingInterceptor` Prevents OOM"

Interceptors usually run after the message factory parsed the SOAP message; if OOM happens earlier, they cannot help. Upgrade and enforce ingress limits upfront.

### 27.5. "Enabling WS-Security Stops XML Bombs"

Signatures add CPU/canonicalization cost; size and parser limits must run ahead of expensive crypto, and authentication never replaces size quotas.

### 27.6. "Measuring Gzip Output at the End Is Enough"

False: unbounded decompression before measuring causes OOM or disk exhaustion. Enforce output budgets **while reading**, using ratios only as secondary guards.

### 27.7. "Skip Checking When `Attachment.getSize() == -1`"

Size metadata can be unknown. Count actual bytes while streaming, paired with ingress caps to avoid pre-endpoint materialization.

### 27.8. "Each ZIP Entry < 8 MiB Means the Total Is Safe"

Many small entries exceed aggregate budgets. Enforce per-entry, aggregate, count, and nesting caps; never extract straight to the target filesystem.

### 27.9. "Set `maxMessageSize` to Unlimited to Support MTOM"

That negates the protection introduced in patched releases and risks capacity collapse. Set finite limits aligned with contracts and test valid workloads.

### 27.10. "Mock Tests Verified HTTP Limits"

Mock SOAP dispatchers do not replicate sockets, gateways, HTTP decompressors, or wire MIME serialization. Add HTTP-level integration tests.

### 27.11. "Return a 200 SOAP Fault and Continue on Quota Exceeded"

That misleads clients, masks security rejections, and risks inconsistent side effects. Reject early with HTTP 413 at transport boundaries, or typed Faults inside the SOAP pipeline.

### 27.12. "Per-Request Limits Eliminate the Need for Concurrency Limits"

Concurrent valid requests can still exhaust heap, temp disk, and CPU. Enforce system-wide capacity budgets.

## 28. Practice Exercises and Answers

### Exercise 1 — Identifying Counting Units

A SOAP Envelope carries a short `contentRef` and a 40 MiB MTOM PDF. The XSD only bounds `documentId` length. Can the request be considered small?

**Answer:** No. The HTTP/MIME message includes the full PDF part; you need total HTTP bytes, per-part size, and aggregate attachment budgets. XSD facets on `documentId` do not cap attachments.

### Exercise 2 — Chunked Body

Ingress checks only `Content-Length > 12 MiB`. A client sends a 20 MiB chunked body with no `Content-Length`. Is the limit sufficient?

**Answer:** No. Enforce actual bytes received across HTTP/1.1 chunked and HTTP/2 framing, paired with timeouts and concurrency limits.

### Exercise 3 — Gzip Inflation

A 1 MiB gzip HTTP request unpacks to 30 MiB; gateway cap is 12 MiB, decoded cap is 20 MiB. How should this behave?

**Answer:** The gateway may forward the compressed body; the decoder must **abort as soon as decoded bytes cross 20 MiB**, clean up temp data, and skip business logic. Never wait until all 30 MiB decompress before checking.

### Exercise 4 — ZIP Bomb

A 2 MiB ZIP holds 500 entries totaling only 10 MiB unpacked. Limits are 100 entries and 32 MiB total. Is it accepted?

**Answer:** No. The entry-count limit is independent of aggregate uncompressed bytes; 500 > 100.

### Exercise 5 — Spring Boot Multipart

Why might `spring.servlet.multipart.max-request-size=10MB` fail to block a 100 MiB SOAP `multipart/related` MTOM upload?

**Answer:** That property typically governs Servlet multipart form-data handling, whereas MTOM/SwA is handled by the SOAP message factory/MIME parser. Inspect the real path and set limits at gateway/transport or supporting factories.

### Exercise 6 — Vulnerable Version CVE

Spring-WS 4.1.4 runs without an HTTP request cap at the gateway. Can you rely on the message factory to block oversized SOAP?

**Answer:** No. Per Spring's CVE-2026-59349 advisory, 4.1.4 is affected. Upgrade to a patched release and enforce early request body caps; do not assume `maxMessageSize` from patched versions exists in 4.1.4.

### Exercise 7 — Patched Version

After upgrading Spring-WS to a patched release, valid 15 MB uploads suddenly fail. Should the limit be removed completely?

**Answer:** No. Account for the factory's 10 MB default, set `maxMessageSize` deliberately to match the contract, and align ingress, multipart, memory/temp-disk caps, and tests.

### Exercise 8 — XML Entities

A 50 KiB SOAP request contains a DTD with massive entity expansion. Is a 1 MiB HTTP body cap enough?

**Answer:** No. Reject DTDs on untrusted XML, block external access, and bound entity expansion/depth/nodes. Small HTTP bytes do not reflect post-expansion logical XML size.

### Exercise 9 — `BoundedStreamCopy`

Why check `n > maxBytes - total` before `output.write(...)` rather than `total += n; if (total > maxBytes)`?

**Answer:** It avoids integer overflow on addition and prevents writing an over-limit chunk to output. Still clean up partial output if the copy fails.

### Exercise 10 — SOAP Fault or HTTP 413?

The gateway rejects an oversized request with HTTP 413 before SOAP parsing. A SOAP client expects `OrderTooLargeFault` inside an Envelope. Is that expectation valid?

**Answer:** It cannot be guaranteed because the dispatcher has no SOAP message yet. Clients must handle HTTP/transport errors separately; typed Faults apply to errors handled inside the SOAP pipeline per contract.

### Exercise 11 — Authenticated Caller

A partner with a valid mTLS certificate sends a small compressed file that unpacks to 200 MiB. Should it pass because the caller is authenticated?

**Answer:** No. Authentication does not replace size/resource quotas; keep enforcing decoded-size, archive-entry, time, and concurrency limits alongside business authorization.

### Exercise 12 — MTOM and WS-Security

A signed SOAP Body holds an `xop:Include` referencing a PDF. Can you assume the signature verifies the PDF bytes too?

**Answer:** No. Check signed parts, attachment signature policies, or signed hashes matched against actual bytes; never infer attachment integrity merely because the CID sits inside the SOAP Body.

### Exercise 13 — Multiple Valid Requests

Each upload is legitimately under 12 MiB, yet 100 concurrent uploads cause OOM. Which additional limits are needed?

**Answer:** Concurrent requests/upload slots, bounded queues, memory/temp-disk quotas, timeouts, and monitoring. Per-request byte limits do not cap aggregate resources.

### Exercise 14 — Client-Side Oversized Response

`WebServiceTemplate` calls a partner and receives a 50 MiB SOAP Fault. Is checking Fault details after unmarshalling enough?

**Answer:** No. Once unmarshalling completes, the parser has already allocated excessive memory. Cap response bytes / message factory limits **before parsing**, then validate contents per contract.

### Exercise 15 — When Validators Run

Why is `PayloadValidatingInterceptor` not an early defense against oversized SOAP in SAAJ?

**Answer:** It runs in the SOAP dispatcher pipeline after the message factory already parsed the request. If the parser OOMs beforehand, the validator never runs.

### Exercise 16 — Safe Testing

Should you send ZIP-bomb-like payloads or malformed HTTP requests directly to a partner's production SOAP server to test resilience?

**Answer:** No. Test only in authorized environments with finite synthetic data, bounded resources, observability, and rollback plans. Production relies on reviewed hardening and controls.

## 29. Pre-Deployment Checklist for SOAP Endpoints and Clients

- [ ] Identified which operations are XML-only vs SwA/MTOM vs archive-carrying.
- [ ] Enforced ingress body-size limits **ahead of the Spring-WS message factory** with zero bypass routes.
- [ ] Enforced byte limits even when `Content-Length` is absent (chunked/H2).
- [ ] Blocked HTTP/1.1 senders from combining `Content-Length` and `Transfer-Encoding`.
- [ ] Distinguished HTTP `Content-Encoding`, `Transfer-Encoding`, and MIME `Content-Transfer-Encoding`.
- [ ] Identified the gzip/deflate decoding layer and enforced both compressed and decoded absolute caps.
- [ ] Treated ratio limits solely as a supplement to decoded byte caps.
- [ ] Configured request header size/count limits, read timeouts, concurrent connection caps, and rate limits.
- [ ] Avoided treating `spring.servlet.multipart.*` as automatic MTOM/SwA protection.
- [ ] Avoided treating `server.tomcat.max-http-form-post-size` or `max-swallow-size` as universal SOAP byte caps.
- [ ] Assessed CVE-2026-59349 against your **exact version**; upgraded to a patched version or applied early mitigations.
- [ ] On patched versions, configured finite `maxMessageSize` aligned with contracts and upstream quotas.
- [ ] Bounded SOAP XML bytes, depth, attributes, nodes, and total text for the workload.
- [ ] Blocked DTD/XXE/external schema/XSLT loading when not permitted.
- [ ] Never swallowed exceptions when parsers reject mandatory security features.
- [ ] Bounded MIME part count, per-part size, aggregate size, and root XML size.
- [ ] Handled duplicate CIDs, orphan parts, and malformed MIME boundaries fail-closed.
- [ ] Never skipped actual byte counting just because `Attachment.getSize() == -1`.
- [ ] Enforced per-entry/aggregate decoded bytes, entry count, nesting, and timeout limits on ZIP/Office files.
- [ ] Stored temp files in quarantine with guaranteed cleanup even on exceptions/timeouts.
- [ ] Never used caller-supplied filenames in storage paths.
- [ ] Enforced scanning/validation/hashing and WS-Security attachment integrity policies where required.
- [ ] Checked authentication and operation/tenant/resource authorization before committing.
- [ ] Configured response size limits on SOAP clients calling untrusted downstream services.
- [ ] Distinguished HTTP 413/transport errors from business SOAP Faults and WS-Security errors.
- [ ] Tested `L-1`/`L`/`L+1`, gzip, ZIP, MIME, XML entities, chunked/H2, and SOAP 1.1/1.2.
- [ ] Added HTTP integration tests beyond `MockWebServiceClient`/`MockWebServiceServer`.
- [ ] Tested concurrency/load for heap, CPU, temp disk, and deadlines in authorized environments.
- [ ] Emitted quota-type metrics without leaking tokens, SOAP Bodies, or PII.
- [ ] Re-ran regressions and re-checked default limits whenever swapping Spring-WS/JAXB/SAAJ/HTTP senders.
- [ ] Implemented idempotency/reconciliation on write retries instead of relying on Fault delivery alone.

## 30. Official References

Use the following references to verify and update policies for your exact stack versions. Spring-WS examples here reflect **November 27, 2026**, after Spring published fixes for oversized incoming messages.

1. [Spring — CVE-2026-59349: Spring Web Services Memory Consumption via Oversized Incoming Messages](https://spring.io/security/cve-2026-59349/) — affected versions, fixed versions, 10 MB default, and `maxMessageSize` on patched releases; published November 19, 2026.
2. [Spring — Spring Web Services 5.0.4 available now, 19/11/2026](https://spring.io/blog/2026/11/19/spring-ws-5-0-4-available-now/) — OSS 5.0.4 release and addressed CVEs.
3. [Spring Web Services 4.1.4 Reference](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — message factories, SAAJ/AXIOM, SOAP endpoints/interceptors, clients, and testing.
4. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — `Content-Encoding`, `413 Content Too Large`, and HTTP semantics.
5. [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html) — message framing, `Content-Length`, `Transfer-Encoding`, and request smuggling risks.
6. [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) — `DATA` frame semantics and HTTP/2 headers.
7. [OWASP — XML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_Security_Cheat_Sheet.html) — jumbo XML payloads, depth/width attacks, entities, and resource limits.
8. [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) — JAXP DOM/SAX/StAX/`SchemaFactory`/`TransformerFactory` hardening.
9. [Oracle — Java JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html) — `entityExpansionLimit`, `totalEntitySizeLimit`, `maxElementDepthLimit`, external-access restrictions, and secure processing.
10. [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html) — Servlet multipart/form-data and Tomcat form settings; do not extrapolate to SOAP MTOM.
11. [RFC 2387 — MIME Multipart/Related](https://www.rfc-editor.org/rfc/rfc2387.html) — `type`, `boundary`, `start`, and root parts.
12. [RFC 2392 — Content-ID and Message-ID URLs](https://www.rfc-editor.org/rfc/rfc2392.html) — `Content-ID` and `cid:` URIs.
13. [W3C — MTOM](https://www.w3.org/TR/soap12-mtom/) and [XOP](https://www.w3.org/TR/xop10/) — base64 optimization via binary MIME parts.
14. [OpenJDK Javadoc — GZIPInputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/GZIPInputStream.html) and [ZipInputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/ZipInputStream.html) — Java streaming decompression.
15. [Spring Security Reference](https://docs.spring.io/spring-security/reference/) — authentication/authorization; does not replace resource budgets.
16. [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl11/) and [XML Schema 1.1](https://www.w3.org/TR/xmlschema11-1/) — XML/operation contracts; schema constraints are not HTTP resource limits.

**Scope of this lesson:** Java code blocks focus on illustrating techniques and require full project setup, dependencies, and imports to run; they **have not been executed** in a workspace. STEP 6 tooling validates technical content and stack applicability. Thresholds like 12 MiB, 20 MiB, 32 MiB, and part/node counts are **architectural examples**, not library defaults or universal recommendations.

## Summary

To protect a Spring-WS SOAP service, **you cannot rely on a single "request size" cap and call it done**. Limits must be enforced wherever data changes shape: HTTP framing, `Content-Encoding` decoding, MIME multipart/MTOM, XML/SAAJ/JAXB parsing, WS-Security, and business archive extraction. **Wire bytes, decoded bytes, XML node counts, and aggregate concurrent costs are distinct dimensions.**

**CVE-2026-59349** underscores this: on Spring-WS 4.1.4 and affected lines, protect **ahead of the message factory** and upgrade to patched versions; on patched versions with the 10 MB default limit, still size `maxMessageSize` alongside MIME part, archive extraction, CPU, and temp-disk budgets. In every case, prioritize **failing early, bounded reads, cleanup, security validation, contract tests, and HTTP integration tests**, never sacrificing WS-Security, authorization, or WSDL compatibility to work around an overload bug.
