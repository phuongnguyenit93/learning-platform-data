# Binary Data in XML and the Cost of Base64 Representation

## 1. Why Must a SOAP Service Transmit Binary Data?

In enterprise systems, SOAP does not only transmit text fields such as order IDs, statuses, or amounts. An operation may need to send **PDF document files, delivery confirmation photos, scanned data, digital signatures as bytes, report archives, or a binary blob**.

XML is designed as a character-based markup language. If arbitrary bytes are stuffed directly into an XML element, you may encounter invalid XML characters, encoding mismatches, control characters, and special characters like `<` or `&`. Therefore, a common approach is to **encode binary into characters from the base64 alphabet** and place them inside an element of type `xs:base64Binary`.

This allows data to pass through XML parsers and JAXB/OXM, but it is not free: the base64 portion is typically about **33.33%** longer than the original bytes, not counting the XML Envelope, DOM, in-memory copies, and encoding/decoding CPU cost.

This lesson belongs to the **Attachments** chapter of the **SPRING_WEB_SERVICES** module: developing **contract-first** SOAP services using XSD/WSDL, JAXB, Spring-WS endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing. The focus here is **binary representation using base64 and its real-world costs**, from which you understand why MTOM/XOP and MIME attachments exist.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why arbitrary bytes cannot be placed verbatim as text in XML.
2. Accurately calculate the number of base64 characters from the number of binary bytes using the formula `4 × ceil(n / 3)`.
3. Distinguish between **binary values**, **base64 characters in XML**, and **MIME binary parts** at the transport layer.
4. Design `xs:base64Binary` in XSD and upload/download operations in WSDL.
5. Understand JAXB `byte[]`, `DataHandler`, and their impact on heap/streaming.
6. Distinguish **inline base64**, **MTOM/XOP**, **SOAP with Attachments (SwA)**, and out-of-band file transfer mechanisms outside SOAP.
7. Configure `Jaxb2Marshaller.setMtomEnabled(true)` properly in a Spring-WS context.
8. Identify `MimeMessage`/`Attachment` APIs for manual MIME attachments, without confusing them with automatic MTOM.
9. Design size limits, content type validation, checksums, XML/WS-Security, and protection against malicious file uploads.
10. Build benchmarks, contract tests, and interoperability tests instead of inferring performance solely from input size.

## 2. Distinguishing Binary, Base64, and XML

Suppose a user wants to send the exact five ASCII bytes of the word `Hello`:

```text
Bytes in hex:      48 65 6C 6C 6F
Byte count:        5
Base64:            SGVsbG8=
Base64 characters: 8
```

In XML:

```xml
<doc:content
    xmlns:doc="urn:example:document:v1">SGVsbG8=</doc:content>
```

**The file data itself** is still the original five bytes. The string `SGVsbG8=` is only the **text representation** of those five bytes. The receiver must base64-decode it to recover the exact bytes.

A base64 string does **not** provide security encryption, digital signatures, compression, or proof that the file is safe. Anyone who can read the SOAP message XML can still decode the string.

### 2.1. Why Not Use XML CDATA to Hold Files?

CDATA only avoids escaping certain XML characters, such as `<` and `&`; it is still constrained by XML encoding and the allowed XML character set. Arbitrary binary bytes cannot be placed intact into CDATA. Furthermore, CDATA does not allow the closing sequence `]]>` to appear arbitrarily inside the data.

For arbitrary files, you need a representation like base64/hex or to move the binary into a separate MIME packaging/transport mechanism.

### 2.2. Base64 vs. Hex

| Representation | Bits per character | Basic expansion overhead | Notes |
| --- | --- | --- | --- |
| Base64 | 6 | ~33.33% for large data | Common in `xs:base64Binary` |
| Hex | 4 | 100% | Two hex characters represent one byte |
| MIME binary part | Binary octets | No 4:3 overhead from base64 | Still has boundaries and MIME headers |
| External binary file outside SOAP | Binary octets | Depends on HTTP/storage protocol | Requires additional URL, auth, lifecycle |

`xs:hexBinary` is a valid XSD type, but when transferring multiple megabytes, hex doubles the text length and is usually unsuitable.

## 3. How Does Base64 Work?

Base64 takes **groups of three bytes** (24 bits), splits them into **four 6-bit groups**, and maps each group to a character in the base64 alphabet. If the final group has fewer than three bytes, `=` padding characters are appended so that the total character count is a multiple of four.

Examples:

```text
"ABC"    -> QUJD
"AB"     -> QUI=
"A"      -> QQ==
"Hello"  -> SGVsbG8=
```

`ABC` has exactly three bytes, so it encodes to four characters. `AB` has two bytes, so it produces four characters with one padding character. `A` has one byte, so it also produces four characters with two padding characters.

### 3.1. Exact Formula

Let `n` be the number of input data bytes, with `n >= 0`.

\[
L_{\text{base64}}(n) = 4\left\lceil\frac{n}{3}\right\rceil
\]

Where:

- `L_base64` is the **number of base64 characters**, including padding when using the standard padded form.
- `ceil` rounds up to the nearest integer.
- For an XML document using UTF-8 and standard ASCII base64 characters, each character occupies **one byte on the wire**, before considering compression, line breaks, and headers.

The absolute increase is:

\[
\Delta(n) = 4\left\lceil\frac{n}{3}\right\rceil - n
\]

The expansion ratio for `n > 0`:

\[
R(n) = \frac{L_{\text{base64}}(n)}{n}
\]

When `n` is sufficiently large, `R(n)` approaches `4/3 ≈ 1.3333`, corresponding to an increase of approximately **33.33%**.

### 3.2. Table of Exact Calculations

| Original data | Byte count `n` | Base64 characters `L(n)` | Increase |
| --- | ---: | ---: | ---: |
| Empty | 0 | 0 | 0 |
| 1 byte | 1 | 4 | +3 bytes/chars |
| 2 bytes | 2 | 4 | +2 |
| 3 bytes | 3 | 4 | +1 |
| 4 bytes | 4 | 8 | +4 |
| 1 KiB | 1,024 | 1,368 | +344 |
| 100 KiB | 102,400 | 136,536 | +34,136 |
| 1 MiB | 1,048,576 | 1,398,104 | +349,528 |
| 10 MiB | 10,485,760 | 13,981,016 | +3,495,256 |

**KiB = 1,024 bytes**, **MiB = 1,048,576 bytes**. The values in the third column do not include XML tags, SOAP Envelope, HTTP headers, whitespace, or MIME packaging.

For very small files, the percentage increase can be **higher than 33%** due to padding: one byte becoming four characters is a 300% increase. Thus 33.33% is the asymptotic limit for large data, not the exact result for every size.

## 4. Raw Bytes and HTTP Size Are Not Completely Identical

You should not make an absolute statement that "a SOAP request with base64 is always larger by exactly 33.33%". The formula in section 3 applies to the **base64 data portion**, assuming no extra wrapping or re-encoding.

A real SOAP message also contains:

```text
HTTP request line + headers
SOAP Envelope
SOAP Header (correlation ID, security, WS-Addressing...)
SOAP Body
  <UploadEvidenceRequest>
    metadata, requestId, fileName, contentType...
    <content>...base64...</content>
  </UploadEvidenceRequest>
HTTP framing / network transport
```

Size also depends on:

- **XML encoding:** UTF-8 keeps ASCII base64 characters at one byte each; other encodings may differ.
- **Whitespace/line breaks:** some serializers insert line breaks or whitespace.
- **HTTP compression:** if client, server, and gateway negotiate compression, the byte count on the wire changes. Base64 of already-compressed data (JPEG/PDF/ZIP) does not necessarily benefit as much as plain XML text.
- **TLS framing and HTTP protocol:** introduce their own overhead.
- **SOAP Header security:** signatures/certificates lengthen the Envelope.
- **MIME/MTOM:** binary avoids base64 overhead but adds MIME headers and boundaries.

For a fair comparison, measure **actual HTTP entity bytes** and CPU/heap/latency costs under the same configuration, not just `String.length()`.

### 4.1. Size Example

A 10 MiB PDF becomes **13,981,016 base64 characters**. This data portion alone is 3,495,256 bytes larger than the original file when represented as uncompressed UTF-8.

If XML is held in a Java `String`, you cannot use network byte count as proof of exact heap byte count: the JVM has its own string representation and intermediate copies. Even so, when simultaneously holding the original `byte[]`, the base64 string, DOM nodes, and body buffers, peak heap can be significantly larger than both the original file and the final XML.

## 5. CPU, GC, and Memory Costs on the Java Side

With inline base64, the processing path typically involves these steps:

```mermaid
flowchart LR
    A[File / InputStream] --> B[byte[] or buffer]
    B --> C[Base64 encode]
    C --> D[XML character content]
    D --> E[SOAP serialize]
    E --> F[HTTP/TLS transport]
    F --> G[XML parse]
    G --> H[Base64 decode]
    H --> I[Binary validation/storage]
```

Some libraries may combine or stream several steps, but you should not assume every stack does so.

### 5.1. Common Allocation Hotspots

- `Files.readAllBytes(...)` loads the **entire file** into a `byte[]`.
- `Base64.getEncoder().encodeToString(...)` allocates the base64 character string.
- JAXB marshalling may create intermediate buffers.
- DOM-based SOAP message factories may hold the XML structure in memory.
- The transport layer may buffer the payload to compute `Content-Length` or support retries.
- The receiver parses the XML again and decodes into a new `byte[]`.
- File validation/antivirus scanning may create copies or spool to disk.

There is no universal formula like "peak heap = 1.33 × file size" that applies to every system. You must profile based on message factory, parser, MTOM support, HTTP client, concurrent requests, and GC.

### 5.2. Java Base64 Example for Small Data

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Arrays;

public final class Base64Example {
    public static void main(String[] args) {
        byte[] raw = "Hello".getBytes(StandardCharsets.UTF_8);
        String text = Base64.getEncoder().encodeToString(raw);
        byte[] decoded = Base64.getDecoder().decode(text);

        System.out.println(text); // SGVsbG8=
        System.out.println(Arrays.equals(raw, decoded)); // true
    }
}
```

`java.util.Base64` does **not** attach MIME headers, build a SOAP Envelope, or validate an XSD. It only converts bytes ↔ base64.

### 5.3. Do Not Convert Large Files to Strings Just for Debugging

An anti-pattern:

```java
String hugeLogLine =
    Base64.getEncoder().encodeToString(
        java.nio.file.Files.readAllBytes(documentPath));

log.info("Request content={}", hugeLogLine);
```

This snippet reads the entire file into memory, builds a huge string, and risks leaking binary data into logs. Do not log raw base64. Log non-sensitive metadata such as byte count, verified content type, checksum, or correlation ID according to policy.

## 6. Streaming Base64 Does Not Completely Eliminate Overhead

The JDK supports a streaming encoder:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.util.Base64;

public final class Base64Streams {
    public static void encode(
            InputStream input,
            OutputStream destination) throws java.io.IOException {
        try (OutputStream encoded =
                Base64.getEncoder().wrap(destination)) {
            input.transferTo(encoded);
        }
    }
}
```

This is an example of **streaming bytes into a Base64 text output**; it does not write XML tags, SOAP envelopes, or handle a SOAP message factory. When `encoded` is closed, the underlying destination stream is also closed; **do not** plug this snippet directly into a framework-managed SOAP message output stream without understanding its lifecycle.

Streaming avoids holding the entire file in a `byte[]` and a base64 string simultaneously, however:

- The base64 size transmitted over the wire is still nearly 4/3 of the file size.
- The XML serializer must properly handle characters and namespaces.
- The HTTP sender or SAAJ/DOM pipeline may still buffer downstream.
- End-to-end streaming requires checking each layer and all interceptor/security steps in practice.

## 7. XSD: Using xs:base64Binary for Binary Contracts

In contract-first design, a SOAP operation should declare **explicit binary types** rather than placing files into a generic `xs:string`.

Example `document-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:doc="urn:example:document:v1"
    targetNamespace="urn:example:document:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="RequestIdType">
    <xs:restriction base="xs:token">
      <xs:minLength value="1"/>
      <xs:maxLength value="64"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="BinaryContentType">
    <xs:restriction base="xs:base64Binary">
      <xs:maxLength value="10485760"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="UploadEvidenceRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="doc:RequestIdType"/>
        <xs:element name="fileName" type="xs:token"/>
        <xs:element name="mediaType" type="xs:token"/>
        <xs:element name="content" type="doc:BinaryContentType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="UploadEvidenceResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="doc:RequestIdType"/>
        <xs:element name="documentId" type="xs:string"/>
        <xs:element name="state" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Meaning:

1. `content` must represent a **binary value** via an `xs:base64Binary`-compatible lexical form when sent as XML text.
2. `xs:maxLength value="10485760"` sets a limit of **10 MiB for the decoded binary value** according to the datatype, not 10 million base64 characters. Verify how your XSD validator enforces facets.
3. `fileName` and `mediaType` are client-declared metadata and are **not trustworthy** for determining the actual file format or storage path.
4. `requestId` can be used for idempotency if the operation defines the appropriate semantics; XSD does not enforce uniqueness on its own.
5. Schema validation still needs to run on the server; successful JAXB unmarshalling does not imply full XSD validation is enabled by default.

### 7.1. Should You Declare maxLength in XSD?

Yes, if the contract has a stable size limit that all partners can follow. However, the server must still enforce limits on **HTTP entity size, MIME part size, attachment count, decoded bytes, and disk/heap usage** before or during parsing. You cannot wait until a gigantic upload is completely decoded before checking `xs:maxLength`.

### 7.2. Do Not Confuse Absent, Empty, and Nil

- `content` absent: invalid in this example because `minOccurs` defaults to 1.
- `<content/>`: represents a zero-length base64 value; it may be schema-valid yet **rejected by business policy** if a file must contain at least one byte.
- `<content xsi:nil="true"/>`: invalid in this example because `nillable="true"` is not declared.

The contract and use case must agree on whether empty file uploads are permitted. Never assume "element present" means "file has data".

## 8. Contract-Compliant Inline Base64 SOAP Request

To see valid XML, suppose the binary payload is just the five bytes `Hello`, with media type `application/octet-stream`:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:doc="urn:example:document:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <doc:UploadEvidenceRequest>
      <doc:requestId>REQ-UP-1042</doc:requestId>
      <doc:fileName>hello.bin</doc:fileName>
      <doc:mediaType>application/octet-stream</doc:mediaType>
      <doc:content>SGVsbG8=</doc:content>
    </doc:UploadEvidenceRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

After decoding, the file content is `Hello`. This is a small example for readability; real PDF/JPEG/ZIP files contain other binary bytes and much longer Base64 text.

An illustrative response:

```xml
<doc:UploadEvidenceResponse
    xmlns:doc="urn:example:document:v1">
  <doc:requestId>REQ-UP-1042</doc:requestId>
  <doc:documentId>DOC-51042</doc:documentId>
  <doc:state>ACCEPTED</doc:state>
</doc:UploadEvidenceResponse>
```

`ACCEPTED` may simply mean received for asynchronous processing. Do not assume it means the file is safe, virus-scanned, or durably stored unless the contract defines that.

## 9. WSDL: Do Not Confuse Binary Fields with Attachment Bindings

XSD defines elements; WSDL defines operations, messages, bindings, SOAPAction, and Faults.

A WSDL 1.1 document/literal fragment:

```xml
<wsdl:message name="UploadEvidenceInput">
  <wsdl:part name="parameters"
             element="tns:UploadEvidenceRequest"/>
</wsdl:message>

<wsdl:message name="UploadEvidenceOutput">
  <wsdl:part name="parameters"
             element="tns:UploadEvidenceResponse"/>
</wsdl:message>

<wsdl:portType name="DocumentPortType">
  <wsdl:operation name="UploadEvidence">
    <wsdl:input message="tns:UploadEvidenceInput"/>
    <wsdl:output message="tns:UploadEvidenceOutput"/>
  </wsdl:operation>
</wsdl:portType>
```

This is a **fragment**, not a standalone WSDL. A complete WSDL must include `definitions`, the `wsdl` namespace, `tns=urn:example:document:v1`, `types` importing the XSD, a document/literal `binding`, and `service`/`soap:address`.

**Merely declaring `xs:base64Binary` does not prove that the HTTP message will use MTOM.** The sender may inline base64 in the SOAP XML or use wire-level optimization when both sides, the SOAP message factory, and the binding/policy support it. If a partner requires MIME/MTOM, this must be published and tested in the binding/policy and integration contract.

## 10. JAXB/OXM: byte[] Is the Most Common Mapping

In JAXB, `xs:base64Binary` is typically represented as `byte[]` in the generated Java model (unless bindings, XML MIME metadata, or generator customizations produce another type).

```java
// Simulated snippet of a JAXB-generated property:
// Do not edit classes generated from XSD.
private byte[] content;
```

Advantages:

- Easy to use in Java APIs, persist, or compute checksums.
- JAXB handles base64 conversion automatically during marshalling/unmarshalling.
- Minimal direct XML handling code.

Trade-offs:

- `byte[]` holds the entire file content on the heap.
- Creating an additional base64 `String` for logging or inspection increases peak memory even more.
- With 50 concurrent 10 MiB upload requests, the byte arrays alone occupy around 500 MiB, not counting SOAP messages, DOM, transport buffers, and copies.

Do not assume that JAXB `byte[]` **automatically enables MTOM**. Even if the server receives `byte[]`, the SOAP message may still contain inline base64 text if optimization is not configured or the provider chooses to keep it inline.

### 10.1. When Is byte[] Still Reasonable?

- Files are small and strictly bounded.
- The system needs to inspect all bytes immediately in an algorithm.
- Concurrent upload volume is low and heap usage has been evaluated.
- The contract and client stacks do not support MIME/MTOM.
- The implementation cost of streaming outweighs the practical benefit.

Do not adopt MTOM simply because "binary must always be separated"; for a few dozen bytes, MIME boundaries can cost more than base64.

## 11. Cost When Base64 Meets DOM and SOAP Envelope

For a 10 MiB upload, do not compare only **10 MiB vs. 13.33 MiB**. An application may simultaneously hold:

```text
Input file resource / FileDataSource
        |
        v
JAXB byte[]                     ~10 MiB (if read fully)
        |
        v
Base64 XML characters            ~13.33 MiB UTF-8 wire
        |
        v
SAAJ/DOM message buffer          implementation-dependent
        |
        v
HTTP output buffer/TLS records   sender/pool-dependent
```

The receiver may buffer the SOAP XML and decode it into another `byte[]`. When dozens of requests arrive concurrently, memory pressure and GC pauses can matter more than network overhead.

### 11.1. Do Not Infer Memory Footprint from String.length

`String.length()` returns UTF-16 code units in the Java API, not actual XML bytes on the network. The JVM uses compact strings and specific serialization paths; DOM nodes also carry metadata/object overhead. To measure effectively, profile **live heap set, allocation rate, GC pauses, and peak RSS** under realistic workloads.

### 11.2. Attachments Can Also Be Buffered

Using MIME attachments does not automatically guarantee zero-copy or O(1) memory. Some SAAJ/HTTP implementations still buffer to calculate `Content-Length`, support retries, or serialize multipart payloads. WS-Security interceptors that read/sign/encrypt content can also increase intermediate storage. Inspect your implementation and benchmark end-to-end.

## 12. What Were MTOM/XOP Designed to Solve?

**MTOM (SOAP Message Transmission Optimization Mechanism)** describes how to optimize transmitting binary values in SOAP messages, while **XOP (XML-binary Optimized Packaging)** describes how to package an XML Infoset with extracted binary parts.

In terms of **XML semantics**, the application still has a `content` element with an `xs:base64Binary` value. On the **wire format**, the runtime can:

1. Extract the binary portion into a MIME part as raw octets.
2. In the XML root part, replace the base64 text with an `xop:Include` reference pointing to the MIME Content-ID.
3. Send `multipart/related` over HTTP.
4. On the receiving side, reconstruct the **equivalent XML Infoset** or expose the binary value directly via API.

```mermaid
flowchart TD
    A["SOAP Infoset: content has binary value"] --> B{Wire serialization}
    B -->|Inline XML| C["content = Base64 characters"]
    B -->|MTOM/XOP| D["XML root part: xop:Include href=cid"]
    D --> E["MIME binary part: original octets"]
    C --> F[Receiver reconstructs value]
    E --> F
    F --> G["Same logical xs:base64Binary content"]
```

MTOM **does not change element semantics** and does not create a different business operation. It is a transport serialization optimization, not a way to change the schema from `xs:base64Binary` to `xs:string`.

### 12.1. An Important XOP Limitation

XOP/MTOM optimizes content that corresponds to the **canonical lexical representation** of `xs:base64Binary` per the specification. Lexical forms with arbitrary whitespace cannot be modified arbitrarily because doing so would alter the XML Infoset. The runtime may keep content inline if it cannot optimize or chooses not to per policy.

**Do not assume enabling MTOM means every base64 field immediately becomes a MIME part.** Payload size, JAXB binding type, provider, thresholds, and SOAP stack support all affect the outcome.

## 13. Anatomy of an MTOM/XOP Multipart Message

An optimized SOAP 1.2 request can be packaged as follows:

```http
POST /ws/documents HTTP/1.1
Host: soap.example.invalid
Content-Type: multipart/related;
  boundary="MIME_BOUNDARY";
  type="application/xop+xml";
  start="<rootpart@example.invalid>";
  start-info="application/soap+xml"
```

Illustrative MIME body (line-wrapped for readability; not a literal byte-for-byte capture from the wire):

```text
--MIME_BOUNDARY
Content-Type: application/xop+xml; charset=UTF-8;
  type="application/soap+xml"
Content-Transfer-Encoding: 8bit
Content-ID: <rootpart@example.invalid>

<env:Envelope
  xmlns:env="http://www.w3.org/2003/05/soap-envelope"
  xmlns:doc="urn:example:document:v1"
  xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <env:Body>
    <doc:UploadEvidenceRequest>
      <doc:requestId>REQ-UP-1042</doc:requestId>
      <doc:fileName>hello.bin</doc:fileName>
      <doc:mediaType>application/octet-stream</doc:mediaType>
      <doc:content>
        <xop:Include href="cid:evidence-1@example.invalid"/>
      </doc:content>
    </doc:UploadEvidenceRequest>
  </env:Body>
</env:Envelope>

--MIME_BOUNDARY
Content-Type: application/octet-stream
Content-Transfer-Encoding: binary
Content-ID: <evidence-1@example.invalid>

Hello
--MIME_BOUNDARY--
```

The MIME binary part value is the exact five bytes `Hello` (a readable sample). For real PDF/JPEG files, the section after the MIME headers contains non-printable binary bytes. Do not use this example as a manual MIME serializer: headers, boundaries, CRLF, and Content-IDs must be generated by standard libraries.

### 13.1. Meaning of Content-ID and the cid URI

- The MIME part carries `Content-ID: <evidence-1@example.invalid>`.
- In the XML root part, `xop:Include href="cid:evidence-1@example.invalid"` references that part.
- The receiver must resolve the Content-ID properly and check for duplicates or dangling references.
- Actual Content-ID values may require escaping according to `cid:` URI rules if they contain special characters.

Do not construct a Content-ID from an unvalidated filename or assume `cid:` is an HTTP URL to fetch from the Internet. It is a **reference inside the MIME package**, not an arbitrary web link.

### 13.2. Literal XML with xop:Include Differs from the Reconstructed Infoset

If you take the XML root part containing `xop:Include` by itself and pass it directly to an XSD validator expecting `content type=xs:base64Binary`, the validator may report a type error. The MTOM receiver must process XOP packaging and reconstruct the data properly before validating against the logical SOAP Infoset.

Do not manually replace `<xop:Include .../>` with the string `cid:...`: that is not valid base64 file content.

## 14. What Does MTOM Optimize and What Does It Not?

| Aspect | Does MTOM help? | Explanation |
| --- | --- | --- |
| Base64 overhead for large binary | Usually yes | Sends octets instead of base64 characters in a MIME part |
| Preserving logical `xs:base64Binary` | Yes | Logical XML Infoset is preserved |
| Long XML SOAP headers | Not directly | Headers remain XML unless separately and validly optimized |
| Metadata `fileName`, `mediaType` | No | Still regular XML text |
| HTTP/TLS framing overhead | No | Transport overhead remains |
| MIME headers/boundaries | Adds overhead | For small files, may cost more than inline |
| End-to-end heap/CPU | Stack-dependent | If every layer still buffers, benefit is limited |
| File compression | Not automatic | MTOM is not ZIP/GZIP |
| Confidentiality/integrity | No | Requires TLS/WS-Security and access control |
| Antivirus/file type detection | No | Requires inspecting actual binary bytes |
| Business idempotency | No | Requires request ID/transactions/unique constraints |

**The biggest benefit** is avoiding converting large binaries into a block of base64 characters on the wire. However, you must measure with your specific SOAP stack, gateways, and partners. An MTOM client cannot force a server that lacks XOP support to understand a MIME multipart response.

## 15. How Does SOAP with Attachments (SwA) Differ from MTOM?

Both can use MIME multipart, but their meaning at the contract layer differs.

| Criterion | Inline base64 | MTOM/XOP | Manual SOAP with Attachments |
| --- | --- | --- | --- |
| Binary content in XML Infoset | Yes, as base64 text | **Yes logically**, optimized on wire | Usually a link/metadata to an independent part |
| Wire format | Single SOAP XML | Multipart/related + XOP | Multipart/related + attachments |
| XSD field | `xs:base64Binary` | Still `xs:base64Binary` | May use URI/`swaRef` or custom model |
| Application mapping | `byte[]`/text | JAXB `byte[]`/`DataHandler` with MTOM | Application reads `MimeMessage` attachments |
| Partner support | Standard SOAP XML | Must support MTOM/XOP | Must support SwA/agreed protocol |
| Reference to binary | Element content | `xop:Include href="cid:..."` in root part | Often uses `cid:...` per contract |
| Risks | Base64 cost | MIME/XOP interoperability | Custom CID mapping and business semantics |

### 15.1. Two Error-Prone Misconceptions

- **Adding a MIME attachment manually ≠ enabling MTOM.** If the JAXB Body still contains base64 and you also add the file to `MimeMessage`, you may accidentally send **two copies of the same data**.
- **Enabling MTOM ≠ application code can look up every attachment via a custom CID field.** The MTOM runtime manages XOP references and attachment parts based on the binding; it is not equivalent to a custom SwA schema.

During integration, clarify specifically whether the partner means MTOM/XOP, SwA, `swaRef`, or a proprietary mechanism. Simply calling it "SOAP attachments" in partner docs is often insufficient to identify the wire protocol.

## 16. Spring-WS: Configuring the JAXB Marshaller for MTOM

Spring Framework's `Jaxb2Marshaller` provides `setMtomEnabled(boolean)`, which defaults to `false`. Enabling it is **one part** of supporting MTOM.

Configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class DocumentSoapClientConfig {

    @Bean
    public Jaxb2Marshaller documentMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath(
            "com.example.document.contract.v1");
        marshaller.setMtomEnabled(true);
        return marshaller;
    }

    @Bean
    public SaajSoapMessageFactory documentMessageFactory() {
        return new SaajSoapMessageFactory();
    }

    @Bean
    public WebServiceTemplate documentWebServiceTemplate(
            SaajSoapMessageFactory documentMessageFactory,
            Jaxb2Marshaller documentMarshaller) {

        WebServiceTemplate template =
                new WebServiceTemplate(documentMessageFactory);

        template.setDefaultUri(
            "https://soap.example.invalid/ws/documents");
        template.setMarshaller(documentMarshaller);
        template.setUnmarshaller(documentMarshaller);
        return template;
    }
}
```

This example uses modern Spring-WS/Jakarta and the SAAJ message factory. It is a **skeleton**, without an HTTP sender, TLS/mTLS, WS-Security interceptor, timeouts, Fault resolver, or SOAPAction. The `example.invalid` address is for illustration only.

### 16.1. Is Calling setMtomEnabled(true) Alone Enough?

Not necessarily. You must also verify:

1. The JAXB model field can supply binary data for MTOM (for example, `DataHandler` with appropriate MIME metadata), not a pre-base64-encoded text value.
2. The message factory actually supports MIME/XOP packaging.
3. The HTTP sender does not corrupt multipart headers/boundaries.
4. The partner supports MTOM/XOP and the matching SOAP version/binding.
5. File size and provider optimization policies actually trigger MTOM rather than keeping it inline.
6. The security policy for the SOAP Body and attachment parts is agreed upon.
7. Test **HTTP wire bytes**, not just asserting the Java property `mtomEnabled=true`.

Do not pass a base64 String into a JAXB property declared as binary and expect the runtime to decode and re-encode it into an optimized attachment automatically.

## 17. JAXB DataHandler vs. byte[]

When working with large binaries, JAXB can use `jakarta.activation.DataHandler` instead of `byte[]` when bindings and MIME metadata allow. `DataHandler` represents content through a data source, enabling stream access rather than forcing all bytes into a single array.

A manual JAXB class *illustrating the annotation mechanism*:

```java
import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlMimeType;
import jakarta.xml.bind.annotation.XmlRootElement;

@XmlRootElement(
    name = "BinaryContent",
    namespace = "urn:example:document:v1")
@XmlAccessorType(XmlAccessType.FIELD)
public class BinaryContent {

    @XmlElement(
        name = "content",
        namespace = "urn:example:document:v1")
    @XmlMimeType("application/octet-stream")
    private DataHandler content;

    public DataHandler getContent() {
        return content;
    }

    public void setContent(DataHandler content) {
        this.content = content;
    }
}
```

This class only demonstrates the annotation and type; it is **not the generated class from the XSD in section 7** and must not replace `UploadEvidenceRequest` without aligning the contract. `@XmlMimeType` is binding/MIME metadata that informs JAXB of the expected media type; it does not make a file safe or replace authorization.

With XJC, `xs:base64Binary` typically generates `byte[]`, while generating `DataHandler` depends on schema XML MIME metadata, binding customizations, and toolchain settings. **Inspect the actual generated code** before designing memory/streaming behavior.

### 17.1. DataHandler Also Has a Lifecycle

A `DataHandler` may be backed by a `FileDataSource`, an in-memory data source, or a custom stream. The data source must remain alive until the SOAP message has been fully serialized; deleting a temporary file too early can cause MTOM serialization to fail.

Do not pass an already-consumed `InputStream` into a `DataHandler` and expect the HTTP client to rewind it automatically. Some implementations may re-read the source on retries or to determine size; the data source must have a clear stream-opening and cleanup policy.

## 18. XML MIME Content Type: Making the Contract Clearer

The W3C note **Describing Media Content of Binary Data in XML** defines the `xmime:expectedContentTypes` annotation and `xmime:contentType` metadata for binary elements.

An element in XSD can be declared as:

```xml
<xs:element
    name="content"
    type="xs:base64Binary"
    xmime:expectedContentTypes="application/pdf"/>
```

This assumes `xs` is declared as `http://www.w3.org/2001/XMLSchema` and `xmime` as `http://www.w3.org/2005/05/xmlmime`. This is a **schema excerpt** that can be placed inside the complex type of `UploadEvidenceRequest` when designing a real contract.

Notes:

- `xmime:expectedContentTypes` is a **schema annotation**, not proof that the payload is actually a PDF.
- Not every XJC version, JAXB runtime, or .NET stack generates the exact same property type from this annotation.
- If the XSD already uses a custom `BinaryContentType` as in section 7, update the exact declaration or apply annotations according to your verified schema design—do not paste two duplicate `content` declarations.
- You may keep a separate `mediaType` metadata field in the contract if required by business logic; keep values consistent between XML metadata and the MIME `Content-Type`.

### 18.1. MIME Content-Type Can Be Spoofed

A client can declare `application/pdf` while sending actual bytes that are a ZIP, HTML, or executable. The server must check **magic bytes, actual file structure, media policy, malware scanning, and parser limits**, rather than trusting the client-supplied filename, extension, or `Content-Type`.

In particular, never render uploaded files directly in a browser using a client-declared `Content-Type` without controlling content sniffing, download headers, and isolation.

## 19. Adding Manual MIME Attachments with Spring-WS

Spring-WS provides the `org.springframework.ws.mime.MimeMessage` interface with the API:

```java
Attachment addAttachment(
    String contentId,
    org.springframework.core.io.InputStreamSource source,
    String contentType);
```

There are also overloads accepting `File` or `jakarta.activation.DataHandler`.

Example of a **request callback**:

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.ws.client.core.WebServiceMessageCallback;

import java.nio.file.Path;

public final class EvidenceAttachmentCallback {

    public static WebServiceMessageCallback addFile(
            Path path) {

        return message -> {
            if (!(message instanceof MimeMessage mime)) {
                throw new IllegalStateException(
                    "SOAP message factory does not support attachments");
            }

            mime.addAttachment(
                "evidence-1@example.invalid",
                new FileSystemResource(path),
                "application/octet-stream");
        };
    }
}
```

This is a **manual attachment example** and does not imply MTOM. The **SOAP Body must follow the contract** and include an appropriate reference to the Content-ID if using an SwA mechanism; if you merely add a MIME part without the Body knowing about it, the receiver may have no idea which business context the part belongs to.

### 19.1. InputStreamSource Must Open a Fresh Stream

The Spring-WS Javadoc explicitly states that `MimeMessage.addAttachment(contentId, InputStreamSource, contentType)` may invoke `InputStreamSource.getInputStream()` **multiple times**.

Therefore:

- `FileSystemResource` is usually suitable if the file already exists and remains available for the duration of sending.
- `ByteArrayResource` suits small data already in memory, though you should not preload huge files just to construct it.
- An `InputStreamResource` wrapping a single-use stream may fail if the runtime reads it more than once.
- If you must upload dynamically generated streams, design a re-creatable data source or verify that the sender/provider supports one-shot streaming with no silent retries.

### 19.2. Content-ID Must Tie Back to the Contract

In custom SwA designs, the Body might contain `<doc:attachmentHref>cid:evidence-1@example.invalid</doc:attachmentHref>`. However, **only use this pattern when the partner's XSD/WSDL explicitly specifies it**.

Framework-managed MTOM `xop:Include` does not mean the application should manually write an `attachmentHref` into the request Body.

## 20. Reading MIME Attachments on the Server Side

When a handler needs to process manual attachments, it can obtain `MimeMessage` from the Spring-WS `MessageContext` (within the SOAP adapter layer) and look up or iterate over parts.

Illustrative example:

```java
import java.io.IOException;
import java.io.InputStream;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.mime.MimeMessage;

public final class EvidenceAttachmentReader {

    public Attachment requireAttachment(
            MessageContext context, String contentId) {

        if (!(context.getRequest() instanceof MimeMessage mime)) {
            throw new InvalidAttachmentException(
                    "MIME attachments not supported");
        }

        Attachment attachment = mime.getAttachment(contentId);

        if (attachment == null) {
            throw new InvalidAttachmentException(
                    "Missing required attachment");
        }

        return attachment;
    }
}
```

`InvalidAttachmentException` is an application-defined exception. This method fetches a part by Content-ID; it is **not sufficient on its own** to guarantee no duplicate IDs, valid content type, size within limits, or valid binary content.

In an MTOM + JAXB flow, the application normally receives binary data via the JAXB property/`DataHandler` without manually calling `getAttachment()`. If both mechanisms are used in the same service, clearly distinguish which style each operation uses.

### 20.1. Reading InputStream with a Size Limit

`Attachment.getInputStream()` reads the bytes. Always enforce an actual byte limit, **never rely solely on `Attachment.getSize()`** or the HTTP `Content-Length`.

A bounded copy helper:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class LimitedBinaryCopy {

    public static long copy(
            InputStream source,
            OutputStream target,
            long maxBytes) throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("Invalid limit");
        }

        byte[] buffer = new byte[8192];
        long count = 0;
        int read;

        while ((read = source.read(buffer)) != -1) {
            if (read > maxBytes - count) {
                throw new AttachmentTooLargeException();
            }
            target.write(buffer, 0, read);
            count += read;
        }

        return count;
    }
}
```

`AttachmentTooLargeException` is an application exception not declared here. The caller must manage `try-with-resources` for input/output streams according to ownership, and delete temporary files or roll back transactions on failure.

**Do not continue buffering the request body** after detecting a quota violation if the HTTP parser needs to drain or close the connection; handle according to policy and avoid resource leaks.

## 21. Sometimes the Biggest Optimization Is Keeping Files Out of SOAP

Some systems should separate **metadata/commands** from file data:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as SOAP service
    participant O as Object storage
    C->>S: RequestUpload(requestId, metadata)
    S-->>C: Upload ticket / scoped URL
    C->>O: HTTPS upload binary
    O-->>C: Receipt / checksum
    C->>S: ConfirmUpload(requestId, objectKey)
    S-->>C: Accepted / Processing status
```

Potential benefits:

- Large files are never held inside SOAP messages or DOM trees.
- Enables resumable/multipart uploads or direct-to-storage transfers when storage supports them.
- SOAP still orchestrates authorization, metadata, state, and business processing.
- Simplifies applying separate quotas and file lifecycles.

However, this approach is **not free either**: it adds multi-step transaction flows, expiring signed URLs, object access permissions, cleanup of unconfirmed files, replay protection, consistency handling, and auditing.

Choose this option only if partners, security, and infrastructure permit it. When a signed WSDL requires MTOM, do not switch to URL-based upload without versioning the contract.

## 22. When Does MTOM Outperform Inline Base64?

You can conceptualize it as:

\[
S_{\text{inline}} \approx E + 4\left\lceil n/3\right\rceil
\]

\[
S_{\text{MTOM}} \approx E' + n + H_{\text{MIME}}
\]

Where:

- `E`: inline SOAP Envelope and metadata.
- `E'`: XML root part containing `xop:Include` instead of base64 content.
- `H_MIME`: MIME headers, boundaries, Content-ID, and framing.
- `n`: number of original binary bytes.

This is an **uncompressed approximation model**. For small files, `H_MIME` can exceed the base64 savings. For large files, the savings of roughly `n/3` grow linearly with `n`, whereas MIME overhead remains relatively small.

### 22.1. An Illustrative Threshold for Learning Only

Suppose total extra MIME/XOP overhead compared to inline is about **2 KiB**, ignoring differences in CPU, compression, security, and memory:

\[
n/3 \gtrsim 2048 \Rightarrow n \gtrsim 6144\ \text{bytes}
\]

This suggests MTOM might save network bytes for files above roughly 6 KiB **in this hypothetical model**.

**Do not treat 6 KiB as an official threshold recommended by Spring-WS, JAXB, or W3C.** The real threshold depends on MIME headers, provider behavior, batching, network RTT, TLS, compression, streaming, message security, and memory.

### 22.2. Small Does Not Guarantee Inline Is Better, Large Does Not Guarantee Streaming Works

A 1 KiB file only adds 344 base64 characters, while multipart boundaries/headers can match or exceed that. A 50 MiB file can save significant network bytes under MTOM, yet if SAAJ or the HTTP sender buffers the whole message, peak heap remains high.

Decisions must be based on **end-to-end benchmarks and partner contracts**, not just flipping a flag.

## 23. Does HTTP Compression Eliminate MTOM's Advantage?

Some argue that HTTP gzip can compress base64 down near the original binary byte count, making MTOM unnecessary. Reality is more nuanced:

- Base64 introduces structured character patterns, so compression can recover part of the expansion overhead.
- JPEG/PNG/ZIP/PDF files are often **already compressed or contain compressed segments**, so further compression behaves differently from compressing plain text.
- Compression consumes CPU and may introduce buffering.
- SOAP intermediaries or security policies may restrict transparent content compression.
- Binary attachments may declare `Content-Transfer-Encoding: binary`, and multipart packages are not always HTTP-gzipped by default.

Therefore, benchmark all four combinations in the same test suite:

1. Inline base64, no HTTP compression.
2. Inline base64, with compression if supported by both sides.
3. MTOM/XOP, no HTTP compression.
4. MTOM/XOP, with compression if allowed by policy and stack.

Do not blindly enable compression on sensitive data when side-channel risks exist or attacker-controlled text shares a compression context with secrets; evaluate the threat model.

## 24. Security: Binary Files Do Not Become Safe Because They Are in SOAP

### 24.1. Checks Before Storing or Processing

Each attachment requires explicit policies:

| Control | Purpose |
| --- | --- |
| Total HTTP request quota | Reject oversized request bodies before consuming excessive resources |
| MIME part count/depth limit | Prevent attachment flooding and multipart complexity attacks |
| Decoded byte limit | Block oversized payloads even when `Content-Length` is missing or spoofed |
| Media type allowlist | Accept only file formats permitted by the contract |
| File signature/magic bytes | Detect mismatched `Content-Type` or file extension |
| Malware scanning | Reduce the risk of malicious files |
| Safe storage key | Prevent path traversal via `fileName` |
| SHA-256/length verification | Detect corruption or content mismatch |
| Authorization | Only authorized callers may upload/download |
| Retention/cleanup | Do not keep temporary files indefinitely |
| Per-tenant rate limiting/quota | Prevent storage and processing exhaustion |

`fileName="../../secret.txt"` must never be concatenated directly into a file storage path. Storage should assign a server-managed object key; the original name is only sanitized metadata.

### 24.2. XML Parser Security Still Matters

The MTOM root part is still XML. The server must defend against:

- DTDs/external entities and XXE/SSRF.
- Entity expansion causing CPU/memory exhaustion.
- Excessively deep XML or too many elements.
- Namespace confusion and malformed MIME boundaries.
- Duplicate/missing Content-IDs and invalid `cid:` references.

Never disable XML validation or SOAP Envelope parser hardening just because the binary part travels outside XML text.

### 24.3. Limits Must Be Enforced at Multiple Layers

`xs:maxLength` checks the binary value per schema when validation is enabled. It **does not replace** reverse proxy request-size limits, servlet/container multipart quotas, heap limits, storage quotas, or streaming read limits.

If an oversized request is blocked at the gateway, the client may receive **HTTP 413** or a transport error without a SOAP Fault. Do not assume every upload error returns a typed SOAP Fault.

## 25. TLS, WS-Security, and Signing Attachments

A SOAP service may require:

- HTTPS/TLS for transport protection.
- mTLS for client workload authentication.
- WS-Security UsernameToken/X.509 signature/timestamp for the SOAP message.
- Signing/encryption policies for **binary attachments** when data requires message-level integrity/confidentiality across intermediaries.

**Do not assume signing the SOAP Body automatically protects manually added MIME parts.** SOAP XML Signature, MTOM/XOP, and WS-Security attachment security profiles have distinct processing and canonicalization requirements that both sides must support correctly.

### 25.1. Signing and XML Transformation Pitfalls

If a SOAP Body is signed and an intermediary alters XML prefixes/whitespace in a way that breaks canonicalization, or modifies binary parts/references outside the profile, verification may fail. Do not manually alter `xop:Include` or re-serialize a signed SOAP message without checking your WS-Security stack.

For sensitive data:

1. Define precisely **which parts must be signed and encrypted** per policy.
2. Use a standard interceptor/stack that supports that profile, such as WSS4J integration where appropriate.
3. Verify MIME attachment references and content integrity.
4. Confirm the Java client and partner (.NET/ESB) agree on algorithms and canonicalization rules.
5. Never write private keys, tokens, raw attachments, or full SOAP XML into logs.

### 25.2. Transport Authentication Is Not File Authorization

A caller authenticated via mTLS sending schema-valid SOAP is not automatically authorized to download another tenant's file. The application service must verify permissions against the specific document ID, owner, or resource—never blindly trust `documentId` or `tenantCode` from the SOAP Body or Header.

## 26. SOAP Faults and Binary Upload Errors

A service must distinguish contract, business, technical, and security errors:

| Error | Detection layer | Suggested contract response |
| --- | --- | --- |
| Non-base64 text | XML/XSD/JAXB | SOAP Client/Sender Fault if handled at SOAP layer |
| Valid base64 but empty file disallowed | Business validation | Typed business Fault or `REJECTED` |
| File exceeds `xs:maxLength` | XSD validation | Contract Fault if it reaches the SOAP layer |
| HTTP entity exceeds gateway limit | Reverse proxy/HTTP | Possibly HTTP 413 with no SOAP Envelope |
| Missing/duplicate MIME part Content-ID | MIME/XOP processing | Protocol/contract rejection, no business processing |
| Declared Content-Type mismatches bytes | File policy | Typed business/security rejection |
| File contains malware | Security scan | Quarantine/rejected state per workflow |
| Attachment unsigned per policy | WS-Security | Security rejection; do not store file |
| Storage unavailable | Infrastructure | Server/Receiver Fault or async failure |
| Timeout after server saved the file | Transport/unknown outcome | Client must query status by request ID |

A client should not retry an upload with a brand-new `requestId` on every timeout: the data may already have been persisted, causing duplicate documents or storage leaks.

### 26.1. Fault Details Must Have a Contract

If clients need to read codes such as `FILE_TOO_LARGE`, `CONTENT_TYPE_UNSUPPORTED`, or `CHECKSUM_MISMATCH`, publish a typed `ShipmentFaultDetail`/`DocumentFaultDetail` in the XSD/WSDL instead of placing Java exception names into `faultstring`.

In request-response WSDL operations, you can declare `wsdl:fault`/`soap:fault`; SOAP 1.1 and SOAP 1.2 use different Fault formats. When failures happen before the SOAP stack (TLS/gateway limits), there is no guarantee the client will receive a typed Fault.

## 27. Testing the Right Things: Decoded Bytes, Not Just XML Strings

### 27.1. Base64 Unit Test

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Base64;
import org.junit.jupiter.api.Test;

class Base64SizeTest {

    @Test
    void usesFourCharactersPerThreeBytes() {
        byte[] raw = new byte[] {
            0, 1, 2, (byte) 0xFF
        };

        String encoded =
                Base64.getEncoder().encodeToString(raw);

        assertEquals("AAEC/w==", encoded);
        assertArrayEquals(
                raw, Base64.getDecoder().decode(encoded));

        long expectedLength =
                4L * ((raw.length + 2L) / 3L);

        assertEquals(expectedLength, encoded.length());
    }
}
```

This test proves the formula and round-trip behavior on small data. For large sizes, use `long` to avoid overflow when computing `n + 2`; do not allocate a massive `byte[]` just to test the formula.

### 27.2. Contract Tests with XSD

Use fixtures such as:

- `content = SGVsbG8=`: decodes to five bytes.
- Invalid base64 (out-of-alphabet characters or malformed padding).
- `<content/>`: zero-length binary per policy.
- XML violating `xs:sequence` order.
- Empty fileName/mediaType.
- Content > `xs:maxLength` once decoded.
- Wrong QName namespace (v1 vs. v2).
- Schema-valid `documentId` in response.

Verify **byte equality**, length, and checksum, rather than just comparing XML text or asserting `contains("SGVsbG8=")`.

### 27.3. MTOM Wire Tests

Asserting `marshaller.isMtomEnabled()` or `content instanceof DataHandler` is not enough. Tests over an actual HTTP/SOAP sender and receiver should verify:

1. HTTP `Content-Type` is `multipart/related` when the message is optimized.
2. The root MIME part has `application/xop+xml` matching the binding.
3. The XML root part contains the proper `xop:Include href="cid:..."`.
4. The MIME part has a matching Content-ID and accurate byte count.
5. The receiver obtains the exact original bytes regardless of inline or MTOM serialization.
6. No duplicate inline base64 copy **and** MIME binary part are sent together.
7. Signatures/security policies and SOAP Fault behavior work properly.
8. Both the Java client and partner stacks can read the same contract.

Note that runtimes are permitted to keep small payloads inline; tests must clearly specify when MTOM is expected instead of assuming every file is optimized.

### 27.4. Testing Manual Attachments

When using `MimeMessage.addAttachment`, verify:

- `getAttachment(contentId)` resolves the right part without confusing ID with filename.
- `getAttachments()` contains the exact expected part count and no orphan parts.
- `getContentType()` aligns with policy and actual data.
- `getInputStream()` yields the exact bytes.
- `InputStreamSource` supplies a **fresh stream** if the runtime reads it multiple times.
- Duplicate/missing Content-IDs are handled properly.
- Temporary files survive until transmission completes and are cleaned up even on error.
- WS-Security protection on attachments matches the required profile if applicable.

### 27.5. Security Tests

Test scenarios including:

- Zip bombs or files with spoofed MIME types.
- Path traversal in `fileName`.
- Malformed MIME multipart boundaries or abnormally high part counts.
- XML containing DTD/XXE.
- Tampered WS-Security signatures on the Body or attachment.
- Unauthorized caller accessing another document/tenant.
- Upload size limits enforced before exhausting heap or disk.
- Timeouts after commit do not create duplicate documents on retry.

## 28. Benchmarking: Comparing Inline and MTOM Under Identical Conditions

A practical benchmark plan:

| Variable | Illustrative values |
| --- | --- |
| File size | 1 KiB, 16 KiB, 256 KiB, 1 MiB, 8 MiB |
| Data | Random bytes, JPEG/PNG, PDF, compressed/uncompressed text |
| Transmission mode | Inline base64, MTOM/XOP |
| SOAP version | SOAP 1.1 or 1.2 per binding |
| Security | HTTPS, WS-Security enabled/disabled per allowed profile |
| Concurrency | 1, 5, 20 requests |
| Metrics | HTTP entity bytes, p50/p95/p99, CPU, heap, GC, peak RSS |
| Functional checks | Checksums, exact bytes, Faults, retry behavior |

### 28.1. Measuring the Right Metrics

- **File size**: original byte count.
- **Base64 characters**: `4 × ceil(n/3)`, excluding XML tags.
- **HTTP entity bytes**: SOAP XML or multipart binary, explicitly noting before or after compression.
- **Total bytes on wire**: includes HTTP/TLS framing if measurable by your tooling; do not equate with entity bytes.
- **Latency**: measured from before serialization until receiving and processing the response.
- **Server heap**: measure peak concurrent memory, not just averages.
- **CPU/GC**: compare encoding/decoding/parsing overhead and object allocation rates.

Measurements are not comparable if one path uses TLS + WS-Security while the other disables security to run faster. Ensure identical trust and authorization policies.

### 28.2. Do Not Optimize Solely for Network Bytes

Sometimes MTOM reduces wire bytes but increases MIME parsing time on legacy receivers. Sometimes inline + gzip is smaller than MTOM for highly compressible data. Sometimes SAAJ buffering makes heap the bottleneck even when network traffic drops. Production decisions must rely on **SLAs, hardware limits, and partner interoperability**.

## 29. A Safe SOAP File Upload Implementation Workflow

1. **Review WSDL/XSD and security policy**: confirm `xs:base64Binary`, SOAP version, MIME/MTOM/SwA requirements, and Faults.
2. **Finalize the data model**: file size limit, media type allowlist, checksum, filename policy, retention, and request ID.
3. **Choose the wire format**: inline base64 for small files; MTOM/XOP when partners support it and benchmarks prove benefit; SwA only when the contract requires it.
4. **Generate JAXB** from XSD and verify whether the generated binary field is `byte[]` or `DataHandler`.
5. **Configure Spring OXM**: enable `setMtomEnabled(true)` if using MTOM and select a MIME-capable message factory.
6. **Configure HTTP/TLS**: timeouts, connection pooling, proxy, authentication, truststore/mTLS certificates.
7. **Configure WS-Security**: confirm which parts must be signed/encrypted; test attachment profiles if needed.
8. **Enforce multi-layer limits**: gateway/container, MIME part count, decoded bytes, disk quota, thread concurrency.
9. **Inspect actual data**: format, checksum, malware, authorization, storage path safety.
10. **Design transactions/idempotency**: retrying with the same request ID does not create duplicate objects after a timeout.
11. **Return SOAP Faults/responses** per WSDL, distinguishing rejected/pending/accepted states.
12. **Test XML, MIME, binary equality, security, and interoperability** against real client stacks.
13. **Benchmark and observe**: entity bytes, CPU, heap, latency, connection counts, and upload errors.
14. **Operations/cleanup**: temporary files, orphan MIME uploads, storage retention, credential/certificate rotation.

## 30. Practice Exercises

### Exercise 1 — Calculate Exact Overhead

Compute `L(n)` and `Δ(n)` for `n = 0, 1, 2, 3, 4, 1024, 1048576`. Explain why a 1-byte file expands by 300%, whereas large files approach a 33.33% increase.

### Exercise 2 — Inline Upload Against XSD

Using the XSD from section 7 and a JAXB client, send `Hello` via `xs:base64Binary`. Verify the SOAP Body contains `SGVsbG8=`, and on the server verify the decoded bytes are `48 65 6C 6C 6F`. Test an empty file and malformed base64 padding.

### Exercise 3 — Switch JAXB to DataHandler/MTOM

Design bindings/MIME annotations so the model uses `DataHandler` instead of `byte[]` if your toolchain supports it, enable `Jaxb2Marshaller.setMtomEnabled(true)`, and send a 1 MiB file. Capture the HTTP `Content-Type` and MIME parts; **do not merely assert the flag**.

### Exercise 4 — Distinguish MTOM from Manual Attachments

Create a `MimeMessage.addAttachment(...)` call and a SOAP Body referencing the Content-ID using a custom SwA contract. Compare this with MTOM/XOP: who creates `xop:Include`, how the binary appears in the XML Infoset, and when the body can suffer from orphaned or duplicate parts.

### Exercise 5 — Test Limits and Security

Send uploads with a spoofed media type, filename `../secret.txt`, a file exceeding quota, duplicate MIME Content-IDs, and an unauthorized client. Ensure requests are blocked without exhausting heap/disk and without leaking sensitive data in Faults.

### Exercise 6 — Sign a SOAP Message with Attachments

Configure a WS-Security policy requiring signatures on both the SOAP part and the binary attachment using a supported profile. Modify one byte of the attachment after signing: verify the receiver rejects it and does not store the file. Contrast this with using TLS alone without message-level signatures.

### Exercise 7 — Empirical Benchmark

Measure inline base64 and MTOM/XOP with 1 KiB, 256 KiB, 1 MiB, and 8 MiB files. Compare entity bytes, p95, CPU, allocation rate, and GC. Explain cases where MIME overhead makes small files less efficient or DOM buffering prevents MTOM from reducing heap.

## 31. Pre-Release Checklist

- [ ] File content is declared as `xs:base64Binary` or an equivalent binary contract per XSD/WSDL.
- [ ] Base64 sizing `4 × ceil(n/3)`, padding, and XML encoding/compression effects are understood.
- [ ] Sensitive base64 strings or raw bytes never appear in logs.
- [ ] Limits are enforced for HTTP requests, MIME parts, decoded bytes, storage quotas, and concurrency.
- [ ] Schema validation is properly enabled; `xs:maxLength` is not the sole line of defense.
- [ ] Absent/empty/nil and 0-byte file policies are clearly defined.
- [ ] JAXB `byte[]` or `DataHandler` matches generated classes and expected payload sizes.
- [ ] If using MTOM, `Jaxb2Marshaller.setMtomEnabled(true)`, the SOAP message factory, and the HTTP sender have been tested.
- [ ] Manual MIME attachment addition is not treated as synonymous with MTOM.
- [ ] MIME Content-ID/`cid:` references are accurate, with no missing, duplicate, or orphan parts.
- [ ] `InputStreamSource` can open a fresh stream if the library re-reads; resources remain alive until transmission completes.
- [ ] MIME `Content-Type`, filename, extension, and actual file contents are validated independently.
- [ ] Safe storage keys, malware scanning, checksums, cleanup, and retention are in place.
- [ ] The XOP logical Infoset is reconstructed and validated properly instead of treating `xop:Include` as literal base64.
- [ ] SOAP 1.1/1.2 bindings and MTOM interoperability have been tested with partners.
- [ ] TLS/mTLS and WS-Security sign/encrypt the required parts per policy, including attachments when needed.
- [ ] Authorization checks caller/resource ownership rather than trusting client-supplied `documentId` or tenant values.
- [ ] WSDL-defined SOAP Faults or business rejections are returned, distinct from HTTP 413/transport errors.
- [ ] Timeouts after commit use an idempotency key/status query and do not create duplicates.
- [ ] Unit tests cover Base64, XSD/contract, MTOM wire format, MIME attachments, and security.
- [ ] Benchmarks document original bytes, entity bytes, p95, CPU, heap/GC, and concurrency.
- [ ] MTOM is not enabled blindly just because data is binary; decisions rely on measured thresholds, compatibility, and SLAs.

## 32. References

- [W3C — XML Schema Datatypes](https://www.w3.org/TR/xmlschema-2/): `xs:base64Binary`, `xs:hexBinary`, lexical/value spaces, and facets.
- [W3C — SOAP Message Transmission Optimization Mechanism (MTOM)](https://www.w3.org/TR/soap12-mtom/): optimizing SOAP Infoset and wire format.
- [W3C — XML-binary Optimized Packaging (XOP)](https://www.w3.org/TR/xop10/): `xop:Include`, MIME packaging, and Infoset reconstruction.
- [W3C — Describing Media Content of Binary Data in XML](https://www.w3.org/TR/xml-media-types/): `xmime:expectedContentTypes` and `xmime:contentType`.
- [Spring Framework — Jaxb2Marshaller Javadoc](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html): `setMtomEnabled`, JAXB/OXM, and schema options.
- [Spring Web Services — MimeMessage Javadoc](https://docs.spring.io/spring-ws/docs/4.0.6/api/org/springframework/ws/mime/MimeMessage.html): APIs to add, find, and iterate attachments.
- [Spring Web Services — Attachment Javadoc](https://docs.spring.io/spring-ws/docs/4.0.0-M2/api/org/springframework/ws/mime/Attachment.html): `getContentId`, `getContentType`, `getInputStream`, and `getSize`.
- [Spring Web Services — SaajSoapMessage Javadoc](https://docs.spring.io/spring-ws/docs/4.0.9/api/org/springframework/ws/soap/saaj/SaajSoapMessage.html): SOAP message implementation with MIME/XOP support.
- [Microsoft — WCF Large Data and Streaming](https://learn.microsoft.com/en-us/dotnet/framework/wcf/feature-details/large-data-and-streaming): base64 overhead and cross-platform streaming/MTOM considerations.
- [OWASP — Unrestricted File Upload](https://owasp.org/www-community/vulnerabilities/Unrestricted_File_Upload): input file validation, content inspection, and safe storage.

These references support protocol and API verification. Production configurations must match your **Spring-WS/JAXB/Jakarta versions, SOAP message factory, security profile, and partner WSDL/MTOM policies**. Exercises should use test/sandbox environments, never production files or credentials.

## 33. Summary

**Base64 solves embedding binary data in XML using valid characters, at the cost of roughly 4/3 payload expansion and potentially higher CPU, heap, GC, and latency overhead.** The exact formula is `4 × ceil(n/3)` characters for `n` bytes. The 33.33% figure is the asymptotic expansion of the base64 segment, **not the exact increase of every HTTP SOAP message**.

For small files, inline `xs:base64Binary` is typically simple and highly compatible. For large files, **MTOM/XOP** optimizes the wire format with MIME binary parts while preserving the logical XML Infoset. Manual **SOAP with Attachments** is a separate mechanism requiring its own contract/Content-ID mapping; do not mix the two or send duplicate files.

In **contract-first Spring Web Services**, design the XSD/WSDL cleanly, choose JAXB `byte[]` or `DataHandler` based on payload characteristics, configure `Jaxb2Marshaller.setMtomEnabled(true)` and a suitable message factory when using MTOM, and **verify actual multipart wire output**. Finally, XML security, TLS/mTLS, WS-Security for attachments, size limits, malicious file checks, Faults, idempotency, and interoperability with .NET/ESB are just as critical as saving base64 bytes. The goal is a SOAP integration that is **contract-compliant, secure, and measured for performance**, not merely getting a file to "go through".
